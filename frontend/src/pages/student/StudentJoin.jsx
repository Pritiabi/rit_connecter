import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import { getEventByCode } from '../../services/eventsApi'
import { getErrorMessage } from '../../services/apiClient'

export default function StudentJoin() {
  const { joinCode: joinCodeFromQr } = useParams()
  const navigate = useNavigate()
  const [joinCode, setJoinCode] = useState(joinCodeFromQr || '')
  const [error, setError] = useState('')
  const [checking, setChecking] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    if (joinCode.length !== 6) {
      setError('Enter the 6-digit event code.')
      return
    }
    setChecking(true)
    setError('')
    try {
      const found = await getEventByCode(joinCode)
      if (found.status !== 'registration_open') {
        setError(
          found.status === 'draft'
            ? 'Registration hasn’t opened for this event yet.'
            : 'This event is no longer accepting new teams.',
        )
        return
      }
      if (found.max_teams !== null && found.registered_team_count >= found.max_teams) {
        setError('This event has reached its maximum number of teams.')
        return
      }
      navigate(`/join/${joinCode}/register`)
    } catch (err) {
      setError(getErrorMessage(err, 'No event found for that code.'))
    } finally {
      setChecking(false)
    }
  }

  return (
    <Card className="animate-slide-up text-center">
      <h1 className="text-2xl font-bold text-white">Join an event</h1>
      <p className="mt-2 text-sm text-slate-400">
        Scan the event QR code, or enter the 6-digit code shown on screen.
      </p>

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        <input
          inputMode="numeric"
          maxLength={6}
          className="input-field text-center font-mono text-2xl tracking-[0.4em]"
          placeholder="000000"
          value={joinCode}
          onChange={(e) => setJoinCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
        />

        {error && (
          <p className="rounded-lg border border-red-900 bg-red-950/50 px-3 py-2 text-sm text-red-300">
            {error}
          </p>
        )}

        <Button type="submit" disabled={checking} className="w-full">
          {checking ? 'Checking…' : 'Continue'}
        </Button>
      </form>
    </Card>
  )
}
