/**
 * The New menu's Agent harness rows (`session_harness` preview).
 *
 * Pinned here: the rows show only while the preview is on and list only harnesses
 * the gateway reports as selectable and installed; a pick names the harness in its
 * policy spelling; and the create sends it to `POST /api/chat/slots`.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, screen } from '@testing-library/react'
import { DropdownMenu, DropdownMenuContent, DropdownMenuTrigger } from '../components/ui/dropdown-menu'
import { HarnessCreateMenu, startableHarnesses } from '../pages/chat-sidebar/HarnessCreateMenu'
import type { AcpBackendProbe } from '../api/client/config'
import { api } from '../api/client'
import { createSlot } from '../store/chatSlice'
import { PREVIEW_SESSION_HARNESS, cachePreviewFlag } from '../utils/previewFlags'
import { createTestStore, renderWithProviders } from './helpers'

vi.mock('../api/client')

function probe(id: string, over: Partial<AcpBackendProbe> = {}): AcpBackendProbe {
  return {
    id,
    policy_id: id,
    selectable: true,
    independent_setup: true,
    installed: 'installed',
    missing_components: [],
    install_command: '',
    restart_required: false,
    ...over,
  } as AcpBackendProbe
}

const BACKENDS = [
  probe('kas'),
  probe('claude'),
  probe('codex', { installed: 'missing', missing_components: ['codex-acp'] }),
  probe('pi', { selectable: false }),
  probe('goose', { restart_required: true }),
]

function renderMenu(onPick = vi.fn()) {
  renderWithProviders(
    <DropdownMenu open>
      <DropdownMenuTrigger>New</DropdownMenuTrigger>
      <DropdownMenuContent>
        <HarnessCreateMenu connected gatewayConnecting={false} disabled={false} isMobile onPick={onPick} />
      </DropdownMenuContent>
    </DropdownMenu>,
  )
  return onPick
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(api.acpBackends).mockResolvedValue({ backends: BACKENDS })
  vi.mocked(api.createChatSlot).mockResolvedValue({ key: 'created' } as never)
})

afterEach(() => {
  cleanup()
  cachePreviewFlag(PREVIEW_SESSION_HARNESS, false)
})

describe('startableHarnesses', () => {
  it('keeps only selectable, installed harnesses', () => {
    expect(startableHarnesses(BACKENDS).map(b => b.id)).toEqual(['kas', 'claude'])
    expect(startableHarnesses(undefined)).toEqual([])
  })
})

describe('HarnessCreateMenu', () => {
  it('shows nothing and asks nothing while the preview is off', () => {
    cachePreviewFlag(PREVIEW_SESSION_HARNESS, false)
    renderMenu()
    expect(screen.queryByTestId('new-chat-harness-claude')).toBeNull()
    expect(api.acpBackends).not.toHaveBeenCalled()
  })

  it('lists the startable harnesses and picks one by its policy id', async () => {
    cachePreviewFlag(PREVIEW_SESSION_HARNESS, true)
    const onPick = renderMenu()
    fireEvent.click(await screen.findByTestId('new-chat-harness-claude'))
    expect(onPick).toHaveBeenCalledWith('claude')
    expect(screen.getByTestId('new-chat-harness-kas')).toBeTruthy()
    expect(screen.queryByTestId('new-chat-harness-codex')).toBeNull()
    expect(screen.queryByTestId('new-chat-harness-pi')).toBeNull()
    expect(screen.queryByTestId('new-chat-harness-goose')).toBeNull()
  })
})

describe('createSlot with a harness', () => {
  it('sends the harness on the create', async () => {
    const store = createTestStore()
    await store.dispatch(createSlot({ memory_mode: 'persistent', backend: 'claude' }))
    expect(vi.mocked(api.createChatSlot).mock.calls[0][17]).toBe('claude')
  })

  it('sends no harness when none was picked', async () => {
    const store = createTestStore()
    await store.dispatch(createSlot({ memory_mode: 'persistent' }))
    expect(vi.mocked(api.createChatSlot).mock.calls[0][17]).toBeUndefined()
  })
})
