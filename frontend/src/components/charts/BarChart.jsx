/** A minimal, dependency-free horizontal bar chart — plain divs sized by
 * percentage, no charting library and no external images/assets. Reused
 * across analytics/report pages for correct-vs-wrong, option distribution,
 * team scores, response times, and question difficulty. */
export default function BarChart({ data, colorClass = 'bg-brand-500', valueFormatter = (v) => v, emptyMessage = 'No data yet.' }) {
  if (!data || data.length === 0) {
    return <p className="py-6 text-center text-sm text-slate-500">{emptyMessage}</p>
  }

  const max = Math.max(...data.map((d) => d.value), 1)

  return (
    <div className="space-y-3">
      {data.map((d) => (
        <div key={d.label}>
          <div className="mb-1 flex items-center justify-between text-xs text-slate-400">
            <span>{d.label}</span>
            <span className="font-medium text-slate-300">{valueFormatter(d.value)}</span>
          </div>
          <div className="h-2.5 overflow-hidden rounded-full bg-slate-800">
            <div
              className={`h-2.5 rounded-full ${d.colorClass || colorClass}`}
              style={{ width: `${max > 0 ? (d.value / max) * 100 : 0}%` }}
            />
          </div>
        </div>
      ))}
    </div>
  )
}
