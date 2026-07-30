const STYLES = {
  up: { icon: '▲', className: 'text-emerald-400', label: 'Up' },
  down: { icon: '▼', className: 'text-red-400', label: 'Down' },
  same: { icon: '—', className: 'text-slate-500', label: 'No change' },
  new: { icon: '★', className: 'text-brand-300', label: 'New' },
}

export default function RankMovementBadge({ change }) {
  const style = STYLES[change] ?? STYLES.same
  return (
    <span className={`inline-flex items-center gap-1 text-xs font-semibold ${style.className}`} title={style.label}>
      <span aria-hidden="true">{style.icon}</span>
      <span className="hidden sm:inline">{style.label}</span>
    </span>
  )
}
