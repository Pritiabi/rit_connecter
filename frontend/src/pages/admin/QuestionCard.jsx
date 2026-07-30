import { useSortable } from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'
import Button from '../../components/ui/Button'

/** One row in the question list. Reorder via drag handle (@dnd-kit, works
 * with mouse, touch, and keyboard) or the Up/Down buttons, which always work
 * regardless of pointer type — a deliberate accessible fallback, not a
 * conditional one. */
export default function QuestionCard({
  question,
  index,
  isFirst,
  isLast,
  onEdit,
  onDuplicate,
  onDelete,
  onMoveUp,
  onMoveDown,
  disabled,
}) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: question.id,
    disabled,
  })

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  }

  const filledOptionCount = [question.option_a, question.option_b, question.option_c, question.option_d].filter(
    Boolean,
  ).length

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={`flex items-center gap-3 rounded-xl border px-4 py-3 transition ${
        isDragging ? 'z-10 border-brand-400 bg-brand-500/5 shadow-lg' : 'border-slate-800 bg-slate-900/60'
      }`}
    >
      <button
        type="button"
        className={`select-none px-1 text-lg text-slate-600 ${disabled ? 'cursor-not-allowed' : 'cursor-grab touch-none hover:text-slate-400 active:cursor-grabbing'}`}
        aria-label="Drag to reorder"
        disabled={disabled}
        {...attributes}
        {...listeners}
      >
        ⠿
      </button>

      <div className="flex shrink-0 flex-col">
        <button
          type="button"
          onClick={() => onMoveUp(question)}
          disabled={disabled || isFirst}
          aria-label="Move up"
          className="text-slate-500 hover:text-slate-200 disabled:cursor-not-allowed disabled:opacity-30"
        >
          ▲
        </button>
        <button
          type="button"
          onClick={() => onMoveDown(question)}
          disabled={disabled || isLast}
          aria-label="Move down"
          className="text-slate-500 hover:text-slate-200 disabled:cursor-not-allowed disabled:opacity-30"
        >
          ▼
        </button>
      </div>

      <span className="w-6 shrink-0 text-sm font-semibold text-slate-500">{index + 1}</span>

      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-slate-100">{question.question_text}</p>
        <p className="mt-0.5 text-xs text-slate-500">
          {filledOptionCount} options · correct: {question.correct_option} · {question.marks} pts ·{' '}
          {question.time_limit_seconds}s
        </p>
      </div>

      <div className="flex shrink-0 gap-2">
        <Button variant="secondary" className="!px-3 !py-1.5 text-xs" onClick={() => onEdit(question)}>
          Edit
        </Button>
        <Button
          variant="secondary"
          className="!px-3 !py-1.5 text-xs"
          onClick={() => onDuplicate(question)}
          disabled={disabled}
        >
          Duplicate
        </Button>
        <Button
          variant="secondary"
          className="!px-3 !py-1.5 text-xs"
          onClick={() => onDelete(question)}
          disabled={disabled}
        >
          Delete
        </Button>
      </div>
    </div>
  )
}
