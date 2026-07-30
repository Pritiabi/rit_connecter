/** Per-option answer distribution for one question, admin-only — counts and
 * percentages, never which team picked what. `question` is optional and only
 * used to label options / highlight the correct one when available. */
export default function QuestionResultSummary({ question, distribution }) {
  if (!distribution) return null

  const total =
    distribution.option_a + distribution.option_b + distribution.option_c + distribution.option_d + distribution.unanswered

  const rows = [
    ['A', question?.option_a, distribution.option_a],
    ['B', question?.option_b, distribution.option_b],
    ['C', question?.option_c, distribution.option_c],
    ['D', question?.option_d, distribution.option_d],
  ].filter(([, , count]) => count !== undefined)

  return (
    <div className="space-y-3">
      {rows.map(([letter, text, count]) => {
        const pct = total > 0 ? Math.round((count / total) * 100) : 0
        const isCorrect = question?.correct_option === letter
        return (
          <div key={letter}>
            <div className="mb-1 flex items-center justify-between text-xs text-slate-400">
              <span>
                {letter}
                {text ? `. ${text}` : ''}
                {isCorrect && <span className="ml-1 text-emerald-400">✓</span>}
              </span>
              <span>
                {count} ({pct}%)
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-800">
              <div
                className={`h-2 rounded-full ${isCorrect ? 'bg-emerald-400' : 'bg-brand-500'}`}
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        )
      })}
      <p className="pt-1 text-xs text-slate-500">{distribution.unanswered} team(s) didn't answer</p>
    </div>
  )
}
