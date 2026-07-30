import Button from '../../components/ui/Button'
import { DIFFICULTY_STYLES } from '../../constants/difficulty'

/** One row in the AI review list — a generated (unsaved) draft question,
 * with Edit / Delete / Regenerate-this-one actions. */
export default function GeneratedQuestionCard({ question, index, onEdit, onDelete, onRegenerate, regenerating }) {
  const filledOptionCount = [question.option_a, question.option_b, question.option_c, question.option_d].filter(
    Boolean,
  ).length

  return (
    <div className="flex items-center gap-4 rounded-xl border border-slate-800 bg-slate-900/60 px-4 py-3">
      <span className="w-6 shrink-0 text-sm font-semibold text-slate-500">{index + 1}</span>

      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-slate-100">{question.question}</p>
        <p className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <span
            className={`rounded-full px-2 py-0.5 font-medium ${DIFFICULTY_STYLES[question.difficulty] ?? 'bg-slate-800 text-slate-400'}`}
          >
            {question.difficulty}
          </span>
          <span>{filledOptionCount} options</span>
          <span>correct: {question.correct_option}</span>
          <span>{question.marks} pts</span>
          <span>{question.estimated_answer_time_seconds}s</span>
        </p>
      </div>

      <div className="flex shrink-0 gap-2">
        <Button variant="secondary" className="!px-3 !py-1.5 text-xs" onClick={() => onEdit(question)}>
          Edit
        </Button>
        <Button
          variant="secondary"
          className="!px-3 !py-1.5 text-xs"
          onClick={() => onRegenerate(question)}
          disabled={regenerating}
        >
          {regenerating ? 'Regenerating…' : 'Regenerate'}
        </Button>
        <Button variant="secondary" className="!px-3 !py-1.5 text-xs" onClick={() => onDelete(question)}>
          Delete
        </Button>
      </div>
    </div>
  )
}
