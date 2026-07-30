import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import { getEventHistory } from '../../services/reportsApi'
import { getErrorMessage } from '../../services/apiClient'

export default function EventHistory() {
  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    getEventHistory()
      .then((data) => !cancelled && setEvents(data))
      .catch((err) => !cancelled && setError(getErrorMessage(err, 'Could not load event history.')))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [])

  if (loading) return <LoadingSpinner label="Loading event history…" />

  return (
    <div>
      <PageHeader
        eyebrow="Past Results"
        title="Event History"
        description="Completed events — results are read-only from here on."
      />

      {error && (
        <p className="mb-6 rounded-lg border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</p>
      )}

      {events.length === 0 ? (
        <Card className="text-center text-slate-400">No completed events yet.</Card>
      ) : (
        <div className="space-y-3">
          {events.map((event) => (
            <Card key={event.id} className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h3 className="font-semibold text-white">{event.name}</h3>
                <p className="mt-1 text-xs text-slate-500">
                  {event.department} · {event.event_date}
                  {event.quiz_title ? ` · ${event.quiz_title}` : ''}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {event.team_count} team(s)
                  {event.completed_at ? ` · completed ${new Date(event.completed_at).toLocaleString()}` : ''}
                </p>
              </div>
              <Button as={Link} to={`/admin/events/${event.id}/analytics`} className="!px-4 !py-2 text-xs">
                View analytics
              </Button>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
