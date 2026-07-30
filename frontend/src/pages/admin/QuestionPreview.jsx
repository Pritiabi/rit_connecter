const OPTION_STYLES = [
  'border-brand-500/40',
  'border-accent-500/40',
  'border-emerald-500/40',
  'border-violet-500/40',
]

/** Read-only rendering of a question exactly as a team would see it live —
 * used as the "live preview" pane while the admin edits. */
export default function QuestionPreview({ question }) {
  if (!question || !question.question_text?.trim()) {
    return (
      <div className="flex h-full items-center justify-center rounded-2xl border border-dashed border-slate-800 p-8 text-center text-sm text-slate-500">
        Start typing to see a live preview.
      </div>
    )
  }

  const options = [
    ['A', question.option_a],
    ['B', question.option_b],
    ['C', question.option_c],
    ['D', question.option_d],
  ].filter(([, text]) => Boolean(text))

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-950 p-6">
      <div className="mb-4 flex items-center justify-between text-xs text-slate-500">
        <span>Live preview</span>
        <span className="flex gap-3">
          <span>{question.marks ?? 0} pts</span>
          <span>{question.time_limit_seconds ?? 0}s</span>
        </span>
      </div>

      <p className="mb-5 text-lg font-medium leading-snug text-white">{question.question_text}</p>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {options.map(([letter, text], index) => {
          const isCorrect = question.correct_option === letter
          return (
            <div
              key={letter}
              className={`rounded-xl border-2 px-4 py-3 text-sm ${OPTION_STYLES[index]} ${
                isCorrect ? 'bg-emerald-500/10 ring-2 ring-emerald-400' : 'bg-slate-900/60'
              }`}
            >
              <span className="mr-2 font-bold text-slate-500">{letter}</span>
              <span className="text-slate-100">{text}</span>
              {isCorrect && <span className="ml-2 text-xs font-semibold text-emerald-400">✓ correct</span>}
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
