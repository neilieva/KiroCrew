"""The harness a new chat is created on: ``backend`` on ``POST /api/chat/slots`` (``chat_api/slot_create.py``).

A person's New chat may name one harness (``"claude"``, ``"codex"``, ...) in the
policy spelling the session-control create takes, and it is judged by that create's
own checks: the ``session_harness`` feature preview, then
``messaging._requested_backend`` (known, selectable, installed, restart state,
failover). Creation time only: a chat keeps its pick for its life, and a create that
names a chat which already exists is refused rather than switched.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiohttp import web

logger = logging.getLogger(__name__)


async def requested_backend(
    request: web.Request, body: dict[str, Any]
) -> tuple[str, str | None, web.Response | None]:
    """``(stored backend, failover_from, refusal)`` for *body*'s ``backend``.

    ``("", None, None)`` when it names none. *failover_from* is the name asked for
    when ``agent.acp_failover`` started another harness, as the session-control
    create reports it.
    """
    raw = body.get("backend")
    if raw is None or raw == "":
        return "", None, None
    from kiro_crew import session_harness_preview as harness_preview
    from kiro_crew.dashboard.handlers.source_providers import is_owner_dashboard_request

    if not await asyncio.to_thread(harness_preview.session_harness_enabled):
        return (
            "",
            None,
            web.json_response(
                {
                    "error": harness_preview.PREVIEW_OFF_MESSAGE,
                    "code": harness_preview.PREVIEW_OFF_CODE,
                },
                status=403,
            ),
        )
    if not isinstance(raw, str):
        return (
            "",
            None,
            web.json_response(
                {"error": "backend must be a string", "code": "invalid_field_type"}, status=400
            ),
        )
    if request.get("app") or not is_owner_dashboard_request(request):
        return (
            "",
            None,
            web.json_response(
                {"error": "only the owner picks a chat's harness", "code": "backend_owner_only"},
                status=403,
            ),
        )
    from kiro_crew.agent_sdk.backends import backend_to_stored
    from kiro_crew.dashboard.handlers import messaging

    backend, failover_from, refusal = await messaging._requested_backend(raw)
    if refusal is not None or backend is None:
        return "", None, refusal
    return backend_to_stored(backend), failover_from, None


def stamp_backend(slot: Any, stored: str, *, minted: bool) -> web.Response | None:
    """Pin *slot* to *stored* for its life, as ``create_session`` pins a worker.

    Refused when the create did not mint a fresh conversation (*minted* false): a
    named chat that already exists, or a tab joined to a live conversation, runs on
    the harness it already has.
    """
    if not minted:
        return web.json_response(
            {
                "error": "a chat's harness is picked when the chat is created",
                "code": "backend_slot_exists",
            },
            status=409,
        )
    from kiro_crew.members import note_session_backend_pick

    slot.backend = stored
    note_session_backend_pick(slot.key, stored)
    return None


async def say_lost_guards(state: Any, slot: Any) -> None:
    """Say once, in the new chat, which of its agent's guards its harness does not run.

    The line ``judge_create_backend`` says for a create on a backend configuration
    gives. A person's own pick is that configuration: the owner chose the harness for
    this chat, so it is never refused for its guards.
    """
    from kiro_crew import subagent_backend_guards as guards
    from kiro_crew.agent_sdk.backends import backend_from_stored
    from kiro_crew.dashboard.session_control_parts.session_create_guards import (
        say_create_line,
    )

    backend = backend_from_stored(slot.backend)
    if not isinstance(backend, str):
        return
    try:
        name, lost = await asyncio.to_thread(
            guards.start_guards, backend, slot.project or "", agent=slot.agent or None
        )
    except Exception:  # noqa: BLE001 - the chat is already created; the line is advisory
        logger.warning("guard line for slot %s not judged", slot.key, exc_info=True)
        return
    if lost:
        await say_create_line((name, backend, lost), slot.key, state, slot)
