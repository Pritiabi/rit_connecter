import { useState } from 'react'
import Button from '../../components/ui/Button'

function toForm(session) {
  return {
    base_score: session.base_score,
    max_time_bonus: session.max_time_bonus,
    negative_marking_enabled: session.negative_marking_enabled,
    negative_score: session.negative_score,
    auto_close_question: session.auto_close_question,
    reveal_score_after_question: session.reveal_score_after_question,
    reveal_correct_answer_after_question: session.reveal_correct_answer_after_question,
  }
}

/** Editable snapshot of a WAITING session's scoring/timer rules — see
 * PATCH /sessions/{id}/score-settings. Locked once the session starts, so
 * this form only ever renders while session.status === 'waiting'. */
export default function ScoreSettingsForm({ session, disabled, onSave }) {
  const [form, setForm] = useState(() => toForm(session))
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)

  function set(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }))
    setSaved(false)
  }

  async function handleSave() {
    setSaving(true)
    try {
      await onSave({
        ...form,
        base_score: Number(form.base_score),
        max_time_bonus: Number(form.max_time_bonus),
        negative_score: Number(form.negative_score),
      })
      setSaved(true)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="score-base-score" className="mb-1.5 block text-xs font-medium text-slate-400">Base score (correct answer)</label>
          <input
            id="score-base-score"
            type="number"
            min="1"
            className="input-field"
            value={form.base_score}
            onChange={(e) => set('base_score', e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="score-max-time-bonus" className="mb-1.5 block text-xs font-medium text-slate-400">Max time bonus</label>
          <input
            id="score-max-time-bonus"
            type="number"
            min="0"
            className="input-field"
            value={form.max_time_bonus}
            onChange={(e) => set('max_time_bonus', e.target.value)}
          />
        </div>
      </div>

      <label className="flex items-center gap-2 text-sm text-slate-300">
        <input
          type="checkbox"
          checked={form.negative_marking_enabled}
          onChange={(e) => set('negative_marking_enabled', e.target.checked)}
        />
        Enable negative marking
      </label>
      {form.negative_marking_enabled && (
        <div>
          <label htmlFor="score-negative-score" className="mb-1.5 block text-xs font-medium text-slate-400">Points deducted for a wrong answer</label>
          <input
            id="score-negative-score"
            type="number"
            min="0"
            className="input-field max-w-[10rem]"
            value={form.negative_score}
            onChange={(e) => set('negative_score', e.target.value)}
          />
        </div>
      )}

      <label className="flex items-center gap-2 text-sm text-slate-300">
        <input
          type="checkbox"
          checked={form.auto_close_question}
          onChange={(e) => set('auto_close_question', e.target.checked)}
        />
        Auto-close each question when its timer runs out
      </label>
      <label className="flex items-center gap-2 text-sm text-slate-300">
        <input
          type="checkbox"
          checked={form.reveal_score_after_question}
          onChange={(e) => set('reveal_score_after_question', e.target.checked)}
        />
        Show teams their score as soon as a question closes (otherwise, only after reveal)
      </label>
      <label className="flex items-center gap-2 text-sm text-slate-300">
        <input
          type="checkbox"
          checked={form.reveal_correct_answer_after_question}
          onChange={(e) => set('reveal_correct_answer_after_question', e.target.checked)}
        />
        Show teams the correct answer as soon as a question closes (otherwise, only after reveal)
      </label>

      <div className="flex items-center gap-3 pt-2">
        <Button type="button" disabled={disabled || saving} onClick={handleSave} variant="secondary">
          {saving ? 'Saving…' : 'Save settings'}
        </Button>
        {saved && <span className="text-xs text-emerald-400">Saved</span>}
      </div>
    </div>
  )
}
