import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import ConnectionStatusBadge from '../../components/ui/ConnectionStatusBadge'
import Button from '../../components/ui/Button'
import FullPageLoader from '../../components/ui/FullPageLoader'
import RankMovementBadge from '../../components/leaderboard/RankMovementBadge'
import { getSession } from '../../services/sessionsApi'
import { getLeaderboard } from '../../services/leaderboardApi'
import { getErrorMessage } from '../../services/apiClient'
import { useEventSocket } from '../../hooks/useEventSocket'

const REFRESH_EVENTS = ['leaderboard_updated', 'question_results_ready', 'final_leaderboard', 'quiz_completed']

/** Projector-friendly, full-screen leaderboard — deliberately outside
 * AdminLayout's chrome (no nav bar, no side padding) so it reads well from
 * across a room. */
export default function FullscreenLeaderboard() {
  const { eventId, sessionId } = useParams()
  const [session, setSession] = useState(null)
  const [leaderboard, setLeaderboard] = useState(null)
  const [error, setError] = useState('')

  const adminToken = useMemo(() => localStorage.getItem('admin_token'), [])
  const { status: wsStatus, on } = useEventSocket(eventId, adminToken)

  const refresh = useCallback(async () => {
    try {
      const [freshSession, freshLeaderboard] = await Promise.all([getSession(sessionId), getLeaderboard(sessionId)])
      setSession(freshSession)
      setLeaderboard(freshLeaderboard)
      setError('')
    } catch (err) {
      // A projector screen may run unattended for the whole event — leave
      // whatever last loaded successfully on screen rather than blanking it,
      // but surface the problem so whoever's monitoring it notices.
      setError(getErrorMessage(err, 'Could not refresh the leaderboard.'))
    }
  }, [sessionId])

  useEffect(() => {
    refresh()
  }, [refresh])

  useEffect(() => {
    const unsubscribers = REFRESH_EVENTS.map((eventType) => on(eventType, refresh))
    return () => unsubscribers.forEach((unsub) => unsub?.())
  }, [on, refresh])

  if (!session || !leaderboard) {
    if (error) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-slate-950 px-6 text-center text-red-300">
          {error}
        </div>
      )
    }
    return <FullPageLoader label="Loading leaderboard…" />
  }

  return (
    <div className="min-h-screen bg-slate-950 px-10 py-10 text-slate-100">
      <div className="mb-10 flex items-center justify-between">
        <h1 className="text-4xl font-bold">
          Live <span className="text-brand-400">Leaderboard</span>
        </h1>
        <div className="flex items-center gap-4">
          <ConnectionStatusBadge status={wsStatus} />
          <Button as={Link} to={`/admin/events/${eventId}/sessions/${sessionId}/leaderboard`} variant="secondary">
            Exit full-screen
          </Button>
        </div>
      </div>

      {leaderboard.entries.length === 0 ? (
        <p className="py-24 text-center text-2xl text-slate-500">Scores will appear once the first question is scored.</p>
      ) : (
        <div className="space-y-3">
          {leaderboard.entries.map((row) => (
            <div
              key={row.team_id}
              className={`flex items-center justify-between rounded-2xl border px-8 py-5 ${
                row.rank <= 3 ? 'border-accent-500/40 bg-accent-500/5' : 'border-slate-800 bg-slate-900/60'
              }`}
            >
              <div className="flex items-center gap-6">
                <span className="w-12 text-3xl font-bold text-brand-300">#{row.rank}</span>
                <span className="text-2xl font-semibold text-white">{row.team_name}</span>
                <RankMovementBadge change={row.rank_change} />
              </div>
              <div className="flex items-center gap-8 text-lg text-slate-400">
                <span>{row.correct_answers} correct</span>
                <span>{row.average_response_time_ms} ms avg</span>
                <span className="text-3xl font-bold text-white">{row.total_score}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
