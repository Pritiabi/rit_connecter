import { clockOffsetFromServerTime, useCountdown } from '../../hooks/useCountdown'

const STATE_STYLES = {
  hidden: 'bg-slate-800 text-slate-400',
  open: 'bg-emerald-500/10 text-emerald-300',
  closed: 'bg-amber-500/10 text-amber-300',
  revealed: 'bg-brand-500/10 text-brand-300',
}

/** Admin's own view of the current question — unlike everything sent to
 * students, this legitimately shows the correct answer (the admin authored
 * the quiz and is the one who reveals it). `summary` (total/submitted/
 * remaining teams + per-option distribution) is fetched separately by the
 * parent since it comes from a distinct admin-only endpoint. */
export default function LiveQuestionPreview({ question, serverTime, summary }) {
  const clockOffsetMs = clockOffsetFromServerTime(serverTime)
  const remainingSeconds = useCountdown(question?.state_status === 'open' ? question.closes_at : null, clockOffsetMs)

  if (!question) {
    return (
      <div className="flex h-full items-center justify-center rounded-2xl border border-dashed border-slate-800 p-8 text-center text-sm text-slate-500">
        No question opened yet.
      </div>
    )
  }

  const options = [
    ['A', question.option_a],
    ['B', question.option_b],
    ['C', question.option_c],
    ['D', question.option_d],
  ].filter(([, text]) => Boolean(text))

  const showDistribution = summary?.distribution && (question.state_status === 'closed' || question.state_status === 'revealed')

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-950 p-6">
      <div className="mb-4 flex items-center justify-between text-xs">
        <span className={`rounded-full px-2.5 py-1 font-medium ${STATE_STYLES[question.state_status]}`}>
          {question.state_status}
        </span>
        <span className="flex items-center gap-3 text-slate-500">
          <span>{question.marks} pts</span>
          {question.state_status === 'open' ? (
            <span className="rounded-full bg-slate-900 px-3 py-1 font-mono text-sm font-bold text-brand-300">
              {remainingSeconds}s
            </span>
          ) : (
            <span>{question.time_limit_seconds}s</span>
          )}
          <span>
            {summary ? `${summary.submitted_count}/${summary.total_teams}` : question.response_count} answered
          </span>
        </span>
      </div>

      <p className="mb-5 text-lg font-medium leading-snug text-white">{question.question_text}</p>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {options.map(([letter, text]) => {
          const isCorrect = question.correct_option === letter
          const count = showDistribution ? summary.distribution[letter] ?? 0 : null
          return (
            <div
              key={letter}
              className={`rounded-xl border-2 px-4 py-3 text-sm ${
                isCorrect
                  ? 'border-emerald-400 bg-emerald-500/10 ring-2 ring-emerald-400'
                  : 'border-slate-700 bg-slate-900/60'
              }`}
            >
              <span className="mr-2 font-bold text-slate-500">{letter}</span>
              <span className="text-slate-100">{text}</span>
              {isCorrect && <span className="ml-2 text-xs font-semibold text-emerald-400">✓ correct</span>}
              {count !== null && <span className="ml-2 text-xs text-slate-500">({count})</span>}
            </div>
          )
        })}
      </div>

      {question.explanation && (
        <p className="mt-4 rounded-lg border border-slate-800 bg-slate-900/40 px-4 py-3 text-xs text-slate-400">
          <span className="font-semibold text-slate-300">Explanation: </span>
          {question.explanation}
        </p>
      )}
    </div>
  )
}
