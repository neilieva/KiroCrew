/** The New menu's "Agent harness" rows: a new chat on a harness other than the
 *  default, behind the `session_harness` preview. */
import { useQuery } from '@tanstack/react-query'
import { ChevronRight, Cpu } from 'lucide-react'
import { api } from '../../api/client'
import { acpBackendName, acpProbeConfirmsUse } from '../../api/acpBackend'
import type { AcpBackendProbe } from '../../api/client/config'
import { DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuSub, DropdownMenuSubContent, DropdownMenuSubTrigger } from '../../components/ui/dropdown-menu'
import { usePreviewFlag } from '../../hooks/usePreviewFlag'
import { i18nT } from '../../i18n/t'
import { offlineMenuRow } from '../../utils/offline'
import { PREVIEW_SESSION_HARNESS } from '../../utils/previewFlags'

/** The harnesses a new chat can start on: selectable here and confirmed installed. */
export function startableHarnesses(backends: AcpBackendProbe[] | undefined): AcpBackendProbe[] {
  return (backends ?? []).filter(acpProbeConfirmsUse)
}

export function HarnessCreateMenu({ connected, gatewayConnecting, disabled, isMobile, onPick }: {
  connected: boolean
  gatewayConnecting: boolean
  disabled: boolean
  isMobile: boolean
  onPick: (backend: string) => void
}) {
  const on = usePreviewFlag(PREVIEW_SESSION_HARNESS)
  // The same key and reader as Settings > Agent Harness. A non-owner's 403 and an
  // older gateway's 404 are final answers, so neither is retried and no row shows.
  const { data } = useQuery<{ backends: AcpBackendProbe[] }>({
    queryKey: ['acpBackends'],
    queryFn: () => api.acpBackends(),
    retry: false,
    enabled: on,
  })
  const harnesses = on ? startableHarnesses(data?.backends) : []
  if (harnesses.length === 0) return null
  const label = i18nT('pages.membersPage.profile_harness')
  const rows = harnesses.map(b => {
    const name = acpBackendName(b)
    return (
      <DropdownMenuItem key={b.id} data-testid={`new-chat-harness-${b.id}`} disabled={disabled} {...offlineMenuRow(connected, i18nT('utils.offline.create_sessions'), name, () => { onPick(b.policy_id || b.id) }, gatewayConnecting)}>
        <Cpu size={14} className="text-muted" /> {name}
      </DropdownMenuItem>
    )
  })
  if (isMobile) {
    return (
      <>
        <DropdownMenuSeparator />
        <DropdownMenuLabel className="text-[11px] uppercase tracking-[.04em]">{label}</DropdownMenuLabel>
        {rows}
      </>
    )
  }
  return (
    <DropdownMenuSub>
      <DropdownMenuSubTrigger data-testid="new-chat-harness-menu" className="data-[disabled]:pointer-events-none data-[disabled]:opacity-50">
        <Cpu size={14} className="text-muted" /> {label}
        <ChevronRight size={13} className="ml-auto text-muted" />
      </DropdownMenuSubTrigger>
      <DropdownMenuSubContent>{rows}</DropdownMenuSubContent>
    </DropdownMenuSub>
  )
}
