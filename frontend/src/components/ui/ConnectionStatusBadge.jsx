import { CONNECTION_STATUS } from '../../services/socket'

const STYLES = {
  [CONNECTION_STATUS.OPEN]: { dot: 'bg-emerald-400', label: 'Connected' },
  [CONNECTION_STATUS.CONNECTING]: { dot: 'bg-amber-400 animate-pulse', label: 'Connecting…' },
  [CONNECTION_STATUS.CLOSED]: { dot: 'bg-slate-500', label: 'Disconnected' },
  [CONNECTION_STATUS.ERROR]: { dot: 'bg-red-500', label: 'Connection error' },
  [CONNECTION_STATUS.IDLE]: { dot: 'bg-slate-600', label: 'Idle' },
}

export default function ConnectionStatusBadge({ status = CONNECTION_STATUS.IDLE }) {
  const style = STYLES[status] ?? STYLES[CONNECTION_STATUS.IDLE]
  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-slate-800 bg-slate-900/80 px-3 py-1 text-xs font-medium text-slate-300">
      <span className={`h-2 w-2 rounded-full ${style.dot}`} />
      {style.label}
    </span>
  )
}
