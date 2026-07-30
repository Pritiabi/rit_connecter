import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import Card from '../../components/ui/Card'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import ConnectionStatusBadge from '../../components/ui/ConnectionStatusBadge'
import { fetchCurrentTeam } from '../../services/teamsApi'
import { getTeamToken } from '../../services/teamSession'
import { getErrorMessage } from '../../services/apiClient'
import { useEventSocket } from '../../hooks/useEventSocket'

export default function WaitingLobby() {
  const { joinCode } = useParams()
  const navigate = useNavigate()

  const [session, setSession] = useState(null)
  const [error, setError] = useState('')
  const teamToken = getTeamToken()

  const { status: wsStatus, on } = useEventSocket(session?.event.id, teamToken)

  useEffect(() => {
    if (!session) return undefined
    return on('quiz_started', () => navigate(`/play/${joinCode}/quiz`))
  }, [session, on, navigate, joinCode])

  useEffect(() => {
    if (!teamToken) {
      navigate(`/join/${joinCode}`, { replace: true })
      return
    }
    let cancelled = false
    fetchCurrentTeam()
      .then((data) => !cancelled && setSession(data))
      .catch((err) => {
        if (cancelled) return
        setError(getErrorMessage(err, 'Your session has expired. Please join again.'))
      })
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [joinCode, teamToken])

  if (error) {
    return <Card className="border-red-900 text-center text-red-300">{error}</Card>
  }

  if (!session) {
    return <LoadingSpinner label="Loading your team…" />
  }

  return (
    <Card className="animate-slide-up text-center">
      <div className="mx-auto mb-6 flex h-16 w-16 items-center justify-center">
        <span className="relative flex h-4 w-4">
          <span className="absolute inline-flex h-full w-full animate-pulse-ring rounded-full bg-brand-400" />
          <span className="relative inline-flex h-4 w-4 rounded-full bg-brand-500" />
        </span>
      </div>
      <h1 className="text-xl font-bold text-white">{session.team.team_name}, you're in!</h1>
      <p className="mt-1 text-sm text-slate-400">{session.event.name}</p>
      <p className="mt-4 rounded-lg border border-emerald-900 bg-emerald-950/40 px-4 py-2 text-sm text-emerald-300">
        Joined successfully — waiting for the admin to start the quiz.
      </p>
      <div className="mt-6 flex justify-center">
        <ConnectionStatusBadge status={wsStatus} />
      </div>
    </Card>
  )
}
