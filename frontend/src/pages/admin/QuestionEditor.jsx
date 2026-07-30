import { useEffect, useState } from 'react'
import Button from '../../components/ui/Button'

const BLANK_DRAFT = {
  question_text: '',
  option_a: '',
  option_b: '',
  option_c: '',
  option_d: '',
  correct_option: 'A',
  explanation: '',
  marks: 1000,
  time_limit_seconds: 30,
}

function toDraft(question) {
  if (!question) return { ...BLANK_DRAFT }
  return {
    question_text: question.question_text ?? '',
    option_a: question.option_a ?? '',
    option_b: question.option_b ?? '',
    option_c: question.option_c ?? '',
    option_d: question.option_d ?? '',
    correct_option: question.correct_option ?? 'A',
    explanation: question.explanation ?? '',
    marks: question.marks ?? 1000,
    time_limit_seconds: question.time_limit_seconds ?? 30,
  }
}

/** The large question-authoring form: text, up to 4 options, correct-answer
 * selector, explanation, marks and timer. Used for both "add question" and
 * "edit question" — pass `initialQuestion` for the latter. */
export default function QuestionEditor({ initialQuestion, onSave, onCancel, onDraftChange, saving }) {
  const [draft, setDraft] = useState(() => toDraft(initialQuestion))
  const [showOptionC, setShowOptionC] = useState(Boolean(initialQuestion?.option_c))
  const [showOptionD, setShowOptionD] = useState(Boolean(initialQuestion?.option_d))
  const [error, setError] = useState('')

  useEffect(() => {
    setDraft(toDraft(initialQuestion))
    setShowOptionC(Boolean(initialQuestion?.option_c))
    setShowOptionD(Boolean(initialQuestion?.option_d))
  }, [initialQuestion])

  useEffect(() => {
    onDraftChange?.(draft)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draft])

  function update(field, value) {
    setDraft((prev) => ({ ...prev, [field]: value }))
  }

  function removeOption(letter) {
    if (letter === 'C') {
      setShowOptionC(false)
      update('option_c', '')
      if (draft.correct_option === 'C') update('correct_option', 'A')
    } else {
      setShowOptionD(false)
      update('option_d', '')
      if (draft.correct_option === 'D') update('correct_option', 'A')
    }
  }

  function validate() {
    if (!draft.question_text.trim()) return 'Question text cannot be empty.'
    if (!draft.option_a.trim() || !draft.option_b.trim()) {
      return 'At least 2 options (A and B) are required.'
    }
    const filled = { A: draft.option_a, B: draft.option_b, C: draft.option_c, D: draft.option_d }
    if (!filled[draft.correct_option]?.trim()) {
      return `Correct answer is set to ${draft.correct_option}, but that option is empty.`
    }
    if (Number(draft.marks) <= 0) return 'Marks must be a positive number.'
    if (draft.time_limit_seconds < 5) return 'Timer must be at least 5 seconds.'
    return ''
  }

  function handleSubmit(e) {
    e.preventDefault()
    const validationError = validate()
    if (validationError) {
      setError(validationError)
      return
    }
    setError('')
    onSave({
      question_text: draft.question_text.trim(),
      option_a: draft.option_a.trim(),
      option_b: draft.option_b.trim(),
      option_c: showOptionC ? draft.option_c.trim() || null : null,
      option_d: showOptionD ? draft.option_d.trim() || null : null,
      correct_option: draft.correct_option,
      explanation: draft.explanation.trim() || null,
      marks: Number(draft.marks),
      time_limit_seconds: Number(draft.time_limit_seconds),
    })
  }

  const optionRows = [
    { letter: 'A', required: true, visible: true },
    { letter: 'B', required: true, visible: true },
    { letter: 'C', required: false, visible: showOptionC },
    { letter: 'D', required: false, visible: showOptionD },
  ]

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div>
        <label htmlFor="question-text" className="mb-1.5 block text-xs font-medium text-slate-400">Question</label>
        <textarea
          id="question-text"
          className="input-field"
          rows={3}
          placeholder="What is the capital of France?"
          value={draft.question_text}
          onChange={(e) => update('question_text', e.target.value)}
          autoFocus
        />
      </div>

      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <label className="text-xs font-medium text-slate-400">
            Options <span className="text-slate-500">(2–4, mark one as correct)</span>
          </label>
          <div className="flex gap-3 text-xs">
            {!showOptionC && (
              <button
                type="button"
                className="font-medium text-brand-400 hover:text-brand-300"
                onClick={() => setShowOptionC(true)}
              >
                + Add option C
              </button>
            )}
            {!showOptionD && showOptionC && (
              <button
                type="button"
                className="font-medium text-brand-400 hover:text-brand-300"
                onClick={() => setShowOptionD(true)}
              >
                + Add option D
              </button>
            )}
          </div>
        </div>

        {optionRows
          .filter((row) => row.visible)
          .map((row) => (
            <div key={row.letter} className="flex items-center gap-3">
              <label className="flex items-center gap-2">
                <input
                  type="radio"
                  name="correct_option"
                  checked={draft.correct_option === row.letter}
                  onChange={() => update('correct_option', row.letter)}
                  className="h-4 w-4 border-slate-600 text-brand-500"
                />
                <span className="w-4 text-sm font-bold text-slate-500">{row.letter}</span>
              </label>
              <input
                className="input-field"
                placeholder={`Option ${row.letter}`}
                value={draft[`option_${row.letter.toLowerCase()}`]}
                onChange={(e) => update(`option_${row.letter.toLowerCase()}`, e.target.value)}
              />
              {!row.required && (
                <button
                  type="button"
                  onClick={() => removeOption(row.letter)}
                  className="px-1 text-slate-500 hover:text-red-400"
                  aria-label={`Remove option ${row.letter}`}
                >
                  ✕
                </button>
              )}
            </div>
          ))}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label htmlFor="question-marks" className="mb-1.5 block text-xs font-medium text-slate-400">Marks</label>
          <input
            id="question-marks"
            type="number"
            min="1"
            className="input-field"
            value={draft.marks}
            onChange={(e) => update('marks', e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="question-timer" className="mb-1.5 block text-xs font-medium text-slate-400">Timer (seconds)</label>
          <input
            id="question-timer"
            type="number"
            min="5"
            className="input-field"
            value={draft.time_limit_seconds}
            onChange={(e) => update('time_limit_seconds', e.target.value)}
          />
        </div>
      </div>

      <div>
        <label htmlFor="question-explanation" className="mb-1.5 block text-xs font-medium text-slate-400">
          Explanation <span className="text-slate-500">(shown when the answer is revealed)</span>
        </label>
        <textarea
          id="question-explanation"
          className="input-field"
          rows={2}
          value={draft.explanation}
          onChange={(e) => update('explanation', e.target.value)}
        />
      </div>

      {error && (
        <p className="rounded-lg border border-red-900 bg-red-950/50 px-3 py-2 text-sm text-red-300">
          {error}
        </p>
      )}

      <div className="flex justify-end gap-3 pt-2">
        <Button type="button" variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={saving}>
          {saving ? 'Saving…' : 'Save question'}
        </Button>
      </div>
    </form>
  )
}
