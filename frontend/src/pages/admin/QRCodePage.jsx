import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { QRCodeSVG } from 'qrcode.react'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import { getEvent } from '../../services/eventsApi'
import { getErrorMessage } from '../../services/apiClient'

export default function QRCodePage() {
  const { eventId } = useParams()
  const [event, setEvent] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    getEvent(eventId)
      .then((data) => !cancelled && setEvent(data))
      .catch((err) => !cancelled && setError(getErrorMessage(err, 'Could not load this event.')))
    return () => {
      cancelled = true
    }
  }, [eventId])

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-950 px-6 py-12 text-center text-slate-100">
      <Link
        to={`/admin/events/${eventId}`}
        className="absolute left-6 top-6 text-sm font-medium text-slate-400 hover:text-slate-200"
      >
        ← Back to event
      </Link>

      {error && (
        <p className="rounded-lg border border-red-900 bg-red-950/50 px-3 py-2 text-sm text-red-300">{error}</p>
      )}

      {!error && !event && <LoadingSpinner label="Loading…" />}

      {event && (
        <>
          <p className="text-sm font-semibold uppercase tracking-wider text-brand-400">
            {event.name}
          </p>
          <h1 className="mt-2 text-2xl font-bold sm:text-3xl">Scan to join</h1>

          <div className="mt-8 rounded-3xl bg-white p-8 shadow-2xl">
            <QRCodeSVG value={event.join_url} size={320} />
          </div>

          <p className="mt-8 font-mono text-5xl font-bold tracking-[0.3em] text-brand-300">
            {event.join_code}
          </p>
          <p className="mt-3 max-w-md break-all text-sm text-slate-500">{event.join_url}</p>

          <Button as={Link} to={`/admin/events/${eventId}`} variant="secondary" className="mt-10">
            Done
          </Button>
        </>
      )}
    </div>
  )
}
