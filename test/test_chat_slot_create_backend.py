"""``POST /api/chat/slots`` with ``backend``: a person's New chat picks its harness.

The pick is judged by the session-control create's own checks (the ``session_harness``
preview, then ``messaging._requested_backend``), stored on the slot and in the pick
table every allocation reads, and taken only when the create mints a fresh chat.
"""

from __future__ import annotations

import pytest
from aiohttp.test_utils import TestClient, TestServer
from chat_test_helpers import _make_app_with_agent_routes
from dashboard_owner_helpers import as_owner
from test_chat_agent_selection import _turn_state

from kiro_crew import members, session_harness_preview
from kiro_crew.dashboard import create_rate_limit
from kiro_crew.members_parts import member_sessions


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    create_rate_limit.reset_for_tests()
    monkeypatch.setattr(member_sessions, "_SESSION_BACKEND_PICKS", {})
    yield
    create_rate_limit.reset_for_tests()


@pytest.fixture
def preview(monkeypatch):
    def _set(on: bool) -> None:
        monkeypatch.setattr(session_harness_preview, "session_harness_enabled", lambda: on)

    return _set


@pytest.fixture(autouse=True)
def selectable(monkeypatch):
    """KAS and Claude are allowed and installed; Pi is allowed but missing."""
    from kiro_crew import acp_backends
    from kiro_crew.agent_sdk import backend_install
    from kiro_crew.agent_sdk.backend_install import INSTALLED, MISSING, BackendInstallState

    installs = {"kas": INSTALLED, "claude": INSTALLED, "pi": MISSING}
    monkeypatch.setattr(acp_backends, "selectable_backend_values", lambda: sorted(installs))
    monkeypatch.setattr(
        backend_install,
        "probe_backend",
        lambda b: BackendInstallState(
            b,
            b or "kiro",
            installs[b],
            missing_components=("pi-acp",) if installs[b] == MISSING else (),
        ),
    )


async def _post(state, body, *, owner: bool = True):
    app = _make_app_with_agent_routes(state)
    async with TestClient(TestServer(as_owner(app) if owner else app)) as client:
        response = await client.post("/api/chat/slots", json=body)
        return response.status, await response.json()


@pytest.mark.asyncio
async def test_the_pick_is_the_new_chats_harness(tmp_path, monkeypatch, preview):
    preview(True)
    state = _turn_state(tmp_path, monkeypatch)
    status, body = await _post(state, {"backend": "claude"})
    assert status == 200, body
    slot = state._slots[body["key"]]
    assert slot.backend == "claude"
    assert members.session_backend_pick(slot.key) == "claude"


@pytest.mark.asyncio
async def test_no_pick_creates_the_chat_as_before(tmp_path, monkeypatch, preview):
    preview(True)
    state = _turn_state(tmp_path, monkeypatch)
    status, body = await _post(state, {"backend": ""})
    assert status == 200, body
    slot = state._slots[body["key"]]
    assert slot.backend == ""
    assert members.session_backend_pick(slot.key) is None


@pytest.mark.asyncio
async def test_preview_off_refuses_the_pick_and_creates_nothing(tmp_path, monkeypatch, preview):
    preview(False)
    state = _turn_state(tmp_path, monkeypatch)
    before = set(state._slots)
    status, body = await _post(state, {"backend": "claude"})
    assert (status, body.get("code")) == (403, "session_harness_preview_off")
    assert set(state._slots) == before


@pytest.mark.parametrize(
    ("raw", "status", "code"),
    [
        ("nope", 400, "unknown_backend"),
        ("pi", 400, "backend_not_installed"),
        (7, 400, "invalid_field_type"),
    ],
)
@pytest.mark.asyncio
async def test_a_pick_that_cannot_start_creates_nothing(
    tmp_path, monkeypatch, preview, raw, status, code
):
    preview(True)
    state = _turn_state(tmp_path, monkeypatch)
    before = set(state._slots)
    got, body = await _post(state, {"backend": raw})
    assert (got, body.get("code")) == (status, code)
    assert set(state._slots) == before


@pytest.mark.asyncio
async def test_only_the_owner_picks(tmp_path, monkeypatch, preview):
    preview(True)
    state = _turn_state(tmp_path, monkeypatch)
    before = set(state._slots)
    status, body = await _post(state, {"backend": "claude"}, owner=False)
    assert (status, body.get("code")) == (403, "backend_owner_only")
    assert set(state._slots) == before


@pytest.mark.asyncio
async def test_an_existing_chat_keeps_its_harness(tmp_path, monkeypatch, preview):
    preview(True)
    state = _turn_state(tmp_path, monkeypatch)
    status, body = await _post(state, {"name": "kept"})
    assert status == 200, body
    status, body = await _post(state, {"name": "kept", "backend": "claude"})
    assert (status, body.get("code")) == (409, "backend_slot_exists")
    slot = state._slots["kept"]
    assert slot.backend == ""
    assert members.session_backend_pick(slot.key) is None


@pytest.mark.asyncio
async def test_guards_the_harness_does_not_run_are_said_in_the_new_chat(
    tmp_path, monkeypatch, preview
):
    from kiro_crew import subagent_backend_guards as guards
    from kiro_crew.dashboard.session_control_parts import session_create_guards

    preview(True)
    said = []

    async def _say(line, caller_key, state, slot):
        said.append((line, caller_key, slot.key))

    monkeypatch.setattr(
        guards, "start_guards", lambda backend, folder, agent=None: ("helper", (guards.GUARD_HOOK,))
    )
    monkeypatch.setattr(session_create_guards, "say_create_line", _say)
    state = _turn_state(tmp_path, monkeypatch)
    status, body = await _post(state, {"backend": "claude"})
    assert status == 200, body
    assert said == [(("helper", "claude", (guards.GUARD_HOOK,)), body["key"], body["key"])]
