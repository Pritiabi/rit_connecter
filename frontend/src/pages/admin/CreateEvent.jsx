import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import { createEvent } from '../../services/eventsApi'
import { getErrorMessage } from '../../services/apiClient'

const initialForm = {
  name: '',
  description: '',
  event_date: '',
  start_time: '',
  department: '',
  max_teams: '',
  max_team_size: '4',
  quiz_mode: 'one_by_one',
}

export default function CreateEvent() {
  const navigate = useNavigate()
  const [form, setForm] = useState(initialForm)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  function handleChange(event) {
    setForm((prev) => ({ ...prev, [event.target.name]: event.target.value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      const created = await createEvent({
        name: form.name,
        description: form.description || null,
        department: form.department,
        event_date: form.event_date,
        start_time: form.start_time,
        max_teams: form.max_teams === '' ? null : Number(form.max_teams),
        max_team_size: form.max_team_size === '' ? null : Number(form.max_team_size),
        quiz_mode: form.quiz_mode,
      })
      navigate(`/admin/events/${created.id}`)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not create this event.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader
        eyebrow="Admin"
        title="Create Event"
        description="A unique 6-digit join code and QR code are generated automatically once you save."
      />

      <Card>
        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label htmlFor="event-name" className="mb-1.5 block text-xs font-medium text-slate-400">Event name</label>
            <input
              id="event-name"
              name="name"
              required
              minLength={2}
              className="input-field"
              placeholder="Tech Fiesta 2026 — Quiz Night"
              value={form.name}
              onChange={handleChange}
            />
          </div>

          <div>
            <label htmlFor="event-description" className="mb-1.5 block text-xs font-medium text-slate-400">
              Description <span className="text-slate-500">(optional)</span>
            </label>
            <textarea
              id="event-description"
              name="description"
              rows={3}
              className="input-field"
              placeholder="A short blurb students will see before joining."
              value={form.description}
              onChange={handleChange}
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="event-date" className="mb-1.5 block text-xs font-medium text-slate-400">Date</label>
              <input
                id="event-date"
                type="date"
                name="event_date"
                required
                className="input-field"
                value={form.event_date}
                onChange={handleChange}
              />
            </div>
            <div>
              <label htmlFor="event-start-time" className="mb-1.5 block text-xs font-medium text-slate-400">Start time</label>
              <input
                id="event-start-time"
                type="time"
                name="start_time"
                required
                className="input-field"
                value={form.start_time}
                onChange={handleChange}
              />
            </div>
          </div>

          <div>
            <label htmlFor="event-department" className="mb-1.5 block text-xs font-medium text-slate-400">Department</label>
            <input
              id="event-department"
              name="department"
              required
              className="input-field"
              placeholder="Computer Science"
              value={form.department}
              onChange={handleChange}
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="event-max-teams" className="mb-1.5 block text-xs font-medium text-slate-400">
                Max teams (optional)
              </label>
              <input
                id="event-max-teams"
                type="number"
                min="1"
                name="max_teams"
                className="input-field"
                placeholder="No limit"
                value={form.max_teams}
                onChange={handleChange}
              />
            </div>
            <div>
              <label htmlFor="event-max-team-size" className="mb-1.5 block text-xs font-medium text-slate-400">
                Max members per team
              </label>
              <input
                id="event-max-team-size"
                type="number"
                min="1"
                max="4"
                name="max_team_size"
                className="input-field"
                value={form.max_team_size}
                onChange={handleChange}
              />
            </div>
          </div>

          <div>
            <label htmlFor="event-quiz-mode" className="mb-1.5 block text-xs font-medium text-slate-400">Quiz mode</label>
            <select
              id="event-quiz-mode"
              name="quiz_mode"
              className="input-field"
              value={form.quiz_mode}
              onChange={handleChange}
            >
              <option value="one_by_one">One-by-One Live</option>
              <option value="show_all">Show All Questions</option>
            </select>
          </div>

          {error && (
            <p className="rounded-lg border border-red-900 bg-red-950/50 px-3 py-2 text-sm text-red-300">
              {error}
            </p>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <Button type="button" variant="secondary" onClick={() => navigate(-1)}>
              Cancel
            </Button>
            <Button type="submit" disabled={submitting}>
              {submitting ? 'Creating…' : 'Create event'}
            </Button>
          </div>
        </form>
      </Card>
    </div>
  )
}
