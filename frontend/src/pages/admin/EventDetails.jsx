import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import ConnectionStatusBadge from '../../components/ui/ConnectionStatusBadge'
import {
  closeRegistration,
  deleteEvent,
  getEvent,
  listEventTeams,
  openRegistration,
  updateEvent,
} from '../../services/eventsApi'
import { getErrorMessage } from '../../services/apiClient'
import { useEventSocket } from '../../hooks/useEventSocket'
import QuizList from './QuizList'

const STATUS_LABELS = {
  draft: 'Draft',
  registration_open: 'Registration Open',
  live: 'Live',
  completed: 'Completed',
}

const QUIZ_MODE_LABELS = {
  one_by_one: 'One-by-One Live',
  show_all: 'Show All Questions',
}

const EDITABLE_STATUSES = new Set(['draft', 'registration_open'])

function toEditForm(event) {
  return {
    name: event.name,
    description: event.description || '',
    department: event.department,
    event_date: event.event_date,
    start_time: event.start_time?.slice(0, 5) ?? '',
    max_teams: event.max_teams ?? '',
    max_team_size: event.max_team_size ?? '',
    quiz_mode: event.quiz_mode,
  }
}

export default function EventDetails() {
  const { eventId } = useParams()
  const navigate = useNavigate()

  const [event, setEvent] = useState(null)
  const [teams, setTeams] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [actionLoading, setActionLoading] = useState(false)

  const [editing, setEditing] = useState(false)
  const [editForm, setEditForm] = useState(null)
  const [savingEdit, setSavingEdit] = useState(false)

  const adminToken = useMemo(() => localStorage.getItem('admin_token'), [])
  const { status: wsStatus, on } = useEventSocket(eventId, adminToken)

  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const [eventData, teamsData] = await Promise.all([
          getEvent(eventId),
          listEventTeams(eventId),
        ])
        if (cancelled) return
        setEvent(eventData)
        setTeams(teamsData)
      } catch (err) {
        if (!cancelled) setError(getErrorMessage(err, 'Could not load this event.'))
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => {
      cancelled = true
    }
  }, [eventId])

  useEffect(() => {
    const unsubscribe = on('team_joined', (payload) => {
      setTeams((prev) => {
        if (prev.some((t) => t.id === payload.team.id)) return prev
        return [...prev, payload.team]
      })
      setEvent((prev) => (prev ? { ...prev, team_count: payload.total_teams } : prev))
    })
    return () => unsubscribe?.()
  }, [on])

  async function handleOpenRegistration() {
    if (!window.confirm('Open registration? Students will be able to join with the event code.')) {
      return
    }
    setActionLoading(true)
    setActionError('')
    try {
      setEvent(await openRegistration(eventId))
    } catch (err) {
      setActionError(getErrorMessage(err))
    } finally {
      setActionLoading(false)
    }
  }

  async function handleCloseRegistration() {
    if (!window.confirm('Close registration? No new teams will be able to join.')) return
    setActionLoading(true)
    setActionError('')
    try {
      setEvent(await closeRegistration(eventId))
    } catch (err) {
      setActionError(getErrorMessage(err))
    } finally {
      setActionLoading(false)
    }
  }

  async function handleDelete() {
    if (!window.confirm(`Delete "${event.name}"? This cannot be undone.`)) return
    setActionLoading(true)
    setActionError('')
    try {
      await deleteEvent(eventId)
      navigate('/admin/dashboard', { replace: true })
    } catch (err) {
      setActionError(getErrorMessage(err))
      setActionLoading(false)
    }
  }

  function startEditing() {
    setEditForm(toEditForm(event))
    setEditing(true)
  }

  function handleEditChange(field, value) {
    setEditForm((prev) => ({ ...prev, [field]: value }))
  }

  async function handleEditSubmit(e) {
    e.preventDefault()
    setSavingEdit(true)
    setActionError('')
    try {
      const updated = await updateEvent(eventId, {
        ...editForm,
        max_teams: editForm.max_teams === '' ? null : Number(editForm.max_teams),
        max_team_size: editForm.max_team_size === '' ? null : Number(editForm.max_team_size),
      })
      setEvent(updated)
      setEditing(false)
    } catch (err) {
      setActionError(getErrorMessage(err))
    } finally {
      setSavingEdit(false)
    }
  }

  if (loading) return <LoadingSpinner label="Loading event…" />
  if (error) {
    return (
      <Card className="border-red-900 text-center text-red-300">{error}</Card>
    )
  }

  const canEdit = EDITABLE_STATUSES.has(event.status)

  return (
    <div>
      <PageHeader
        eyebrow="Event Details"
        title={event.name}
        description={`${event.department} · ${event.event_date} · ${event.start_time?.slice(0, 5)}`}
        actions={
          <>
            <ConnectionStatusBadge status={wsStatus} />
            <span className="rounded-full bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-300">
              {STATUS_LABELS[event.status] ?? event.status}
            </span>
          </>
        }
      />

      {actionError && (
        <p className="mb-6 rounded-lg border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">
          {actionError}
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          {editing ? (
            <form onSubmit={handleEditSubmit} className="space-y-4">
              <div>
                <label htmlFor="edit-event-name" className="mb-1.5 block text-xs font-medium text-slate-400">Event name</label>
                <input
                  id="edit-event-name"
                  className="input-field"
                  value={editForm.name}
                  onChange={(e) => handleEditChange('name', e.target.value)}
                  required
                />
              </div>
              <div>
                <label htmlFor="edit-event-description" className="mb-1.5 block text-xs font-medium text-slate-400">Description</label>
                <textarea
                  id="edit-event-description"
                  className="input-field"
                  rows={3}
                  value={editForm.description}
                  onChange={(e) => handleEditChange('description', e.target.value)}
                />
              </div>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="edit-event-department" className="mb-1.5 block text-xs font-medium text-slate-400">Department</label>
                  <input
                    id="edit-event-department"
                    className="input-field"
                    value={editForm.department}
                    onChange={(e) => handleEditChange('department', e.target.value)}
                    required
                  />
                </div>
                <div>
                  <label htmlFor="edit-event-quiz-mode" className="mb-1.5 block text-xs font-medium text-slate-400">Quiz mode</label>
                  <select
                    id="edit-event-quiz-mode"
                    className="input-field"
                    value={editForm.quiz_mode}
                    onChange={(e) => handleEditChange('quiz_mode', e.target.value)}
                  >
                    <option value="one_by_one">One-by-One Live</option>
                    <option value="show_all">Show All Questions</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="edit-event-date" className="mb-1.5 block text-xs font-medium text-slate-400">Date</label>
                  <input
                    id="edit-event-date"
                    type="date"
                    className="input-field"
                    value={editForm.event_date}
                    onChange={(e) => handleEditChange('event_date', e.target.value)}
                    required
                  />
                </div>
                <div>
                  <label htmlFor="edit-event-start-time" className="mb-1.5 block text-xs font-medium text-slate-400">Start time</label>
                  <input
                    id="edit-event-start-time"
                    type="time"
                    className="input-field"
                    value={editForm.start_time}
                    onChange={(e) => handleEditChange('start_time', e.target.value)}
                    required
                  />
                </div>
              </div>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="edit-event-max-teams" className="mb-1.5 block text-xs font-medium text-slate-400">Max teams</label>
                  <input
                    id="edit-event-max-teams"
                    type="number"
                    min="1"
                    className="input-field"
                    value={editForm.max_teams}
                    onChange={(e) => handleEditChange('max_teams', e.target.value)}
                  />
                </div>
                <div>
                  <label htmlFor="edit-event-max-team-size" className="mb-1.5 block text-xs font-medium text-slate-400">
                    Max team size
                  </label>
                  <input
                    id="edit-event-max-team-size"
                    type="number"
                    min="1"
                    max="4"
                    className="input-field"
                    value={editForm.max_team_size}
                    onChange={(e) => handleEditChange('max_team_size', e.target.value)}
                  />
                </div>
              </div>
              <div className="flex justify-end gap-3 pt-2">
                <Button type="button" variant="secondary" onClick={() => setEditing(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={savingEdit}>
                  {savingEdit ? 'Saving…' : 'Save changes'}
                </Button>
              </div>
            </form>
          ) : (
            <>
              <p className="text-sm text-slate-400">
                {event.description || 'No description provided.'}
              </p>
              <dl className="mt-6 grid grid-cols-2 gap-4 text-sm sm:grid-cols-3">
                <div>
                  <dt className="text-xs text-slate-500">Join code</dt>
                  <dd className="font-mono font-semibold text-brand-300">{event.join_code}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Quiz mode</dt>
                  <dd className="text-slate-200">{QUIZ_MODE_LABELS[event.quiz_mode]}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Max teams</dt>
                  <dd className="text-slate-200">{event.max_teams ?? 'No limit'}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Max team size</dt>
                  <dd className="text-slate-200">{event.max_team_size ?? 'No limit'}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Registered teams</dt>
                  <dd className="text-slate-200">{event.team_count}</dd>
                </div>
              </dl>

              <div className="mt-8 flex flex-wrap gap-3">
                {canEdit && (
                  <Button variant="secondary" onClick={startEditing} disabled={actionLoading}>
                    Edit event
                  </Button>
                )}
                {event.status === 'draft' && (
                  <Button onClick={handleOpenRegistration} disabled={actionLoading}>
                    Open registration
                  </Button>
                )}
                {event.status === 'registration_open' && (
                  <Button onClick={handleCloseRegistration} disabled={actionLoading}>
                    Close registration
                  </Button>
                )}
                <Button as={Link} to={`/admin/events/${eventId}/qr`} variant="secondary">
                  Show QR code
                </Button>
                {event.status === 'completed' ? (
                  <Button as={Link} to={`/admin/events/${eventId}/analytics`}>
                    View analytics
                  </Button>
                ) : (
                  <Button as={Link} to={`/admin/events/${eventId}/live`}>
                    Go live
                  </Button>
                )}
                {canEdit && (
                  <Button variant="secondary" onClick={handleDelete} disabled={actionLoading}>
                    Delete event
                  </Button>
                )}
              </div>
            </>
          )}
        </Card>

        <Card>
          <div className="mb-4 flex items-center justify-between">
            <h3 className="font-semibold text-white">Registered teams ({teams.length})</h3>
          </div>
          {teams.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">
              Waiting for teams to scan the QR code and register…
            </p>
          ) : (
            <ul className="max-h-96 space-y-3 overflow-y-auto">
              {teams.map((team) => (
                <li key={team.id} className="rounded-lg border border-slate-800 px-4 py-3">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-slate-200">{team.team_name}</span>
                    <span className="text-xs text-slate-500">{team.members.length} member(s)</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    {team.department} · Year {team.year}
                    {team.college_name ? ` · ${team.college_name}` : ''}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <div className="mt-10">
        <h2 className="mb-4 text-lg font-semibold text-white">Quizzes</h2>
        <QuizList eventId={eventId} />
      </div>
    </div>
  )
}
