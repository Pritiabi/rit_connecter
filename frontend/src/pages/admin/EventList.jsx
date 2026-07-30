import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import { listEvents } from '../../services/eventsApi'
import { getErrorMessage } from '../../services/apiClient'

const STATUS_STYLES = {
  draft: 'bg-slate-800 text-slate-300',
  registration_open: 'bg-brand-500/10 text-brand-300',
  live: 'bg-emerald-500/10 text-emerald-300',
  completed: 'bg-slate-800 text-slate-400',
}

const STATUS_LABELS = {
  draft: 'Draft',
  registration_open: 'Registration Open',
  live: 'Live',
  completed: 'Completed',
}

export default function EventList() {
  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const data = await listEvents()
        if (!cancelled) setEvents(data)
      } catch (err) {
        if (!cancelled) setError(getErrorMessage(err, 'Could not load your events.'))
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => {
      cancelled = true
    }
  }, [])

  if (loading) {
    return <LoadingSpinner label="Loading events…" />
  }

  if (error) {
    return (
      <Card className="border-red-900 text-center text-red-300">
        {error}
      </Card>
    )
  }

  if (events.length === 0) {
    return (
      <Card className="text-center">
        <p className="text-slate-300">No events yet.</p>
        <p className="mt-1 text-sm text-slate-500">
          Create your first event to generate a join code and QR for students.
        </p>
        <Button as={Link} to="/admin/events/new" className="mt-6">
          + Create Event
        </Button>
      </Card>
    )
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {events.map((event) => (
        <Card key={event.id} className="flex flex-col gap-3">
          <div className="flex items-start justify-between gap-2">
            <h3 className="font-semibold text-white">{event.name}</h3>
            <span
              className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-medium ${STATUS_STYLES[event.status]}`}
            >
              {STATUS_LABELS[event.status] ?? event.status}
            </span>
          </div>
          <p className="text-sm text-slate-400">
            {event.department} · {event.event_date}
          </p>
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span className="font-mono">Code: {event.join_code}</span>
            <span>{event.team_count} team{event.team_count === 1 ? '' : 's'}</span>
          </div>
          <Button as={Link} to={`/admin/events/${event.id}`} variant="secondary" className="mt-2">
            View event
          </Button>
        </Card>
      ))}
    </div>
  )
}
