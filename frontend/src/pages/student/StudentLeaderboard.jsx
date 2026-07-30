import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import ConnectionStatusBadge from '../../components/ui/ConnectionStatusBadge'
import LeaderboardTable from '../../components/leaderboard/LeaderboardTable'
import RankMovementBadge from '../../components/leaderboard/RankMovementBadge'
import { getMyLiveState } from '../../services/sessionsApi'
import { getLeaderboardTop, getMyRank } from '../../services/leaderboardApi'
import { getTeamToken } from '../../services/teamSession'
import { getErrorMessage } from '../../services/apiClient'
import { useEventSocket } from '../../hooks/useEventSocket'

const REFRESH_EVENTS = ['leaderboard_updated', 'final_leaderboard', 'winner_announced']

export default function StudentLeaderboard() {
  const { sessionId } = useParams()
  const navigate = useNavigate()
  const teamToken = getTeamToken()

  const [eventId, setEventId] = useState(null)
  const [myRank, setMyRank] = useState(null)
  const [topEntries, setTopEntries] = useState(null)
  const [topHidden, setTopHidden] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const { status: wsStatus, on } = useEventSocket(eventId, teamToken)

  const refresh = useCallback(async () => {
    try {
      const [rankResult, topResult] = await Promise.allSettled([
        getMyRank(sessionId),
        getLeaderboardTop(sessionId, 5),
      ])
      setMyRank(rankResult.status === 'fulfilled' ? rankResult.value : null)
      if (topResult.status === 'fulfilled') {
        setTopEntries(topResult.value.entries)
        setTopHidden(false)
      } else {
        setTopEntries(null)
        setTopHidden(true)
      }
    } catch (err) {
      setError(getErrorMessage(err, 'Could not load the leaderboard.'))
    }
  }, [sessionId])

  useEffect(() => {
    if (!teamToken) {
      navigate('/join', { replace: true })
      return
    }
    let cancelled = false
    getMyLiveState()
      .then((state) => !cancelled && setEventId(state.event_id))
      .catch(() => {})
    refresh().finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId, teamToken])

  useEffect(() => {
    const unsubscribers = REFRESH_EVENTS.map((eventType) => on(eventType, refresh))
    return () => unsubscribers.forEach((unsub) => unsub?.())
  }, [on, refresh])

  if (loading) return <LoadingSpinner label="Loading leaderboard…" />

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <p className="text-sm font-semibold text-white">Leaderboard</p>
        <ConnectionStatusBadge status={wsStatus} />
      </div>

      {error && (
        <p className="mb-6 rounded-lg border border-red-900 bg-red-950/50 px-3 py-2 text-center text-sm text-red-300">
          {error}
        </p>
      )}

      <Card className="mb-6 text-center">
        {myRank ? (
          <>
            <p className="text-xs text-slate-500">Your rank</p>
            <div className="mt-1 flex items-center justify-center gap-3">
              <span className="text-4xl font-bold text-brand-300">#{myRank.rank}</span>
              <RankMovementBadge change={myRank.rank_change} />
            </div>
            <div className="mt-4 flex justify-center gap-8 text-sm text-slate-400">
              <div>
                <p className="text-lg font-semibold text-white">{myRank.total_score}</p>
                <p>points</p>
              </div>
              <div>
                <p className="text-lg font-semibold text-white">{myRank.correct_answers}</p>
                <p>correct</p>
              </div>
            </div>
          </>
        ) : (
          <p className="text-sm text-slate-400">You'll see your rank here once a question has been scored.</p>
        )}
      </Card>

      <h3 className="mb-3 text-sm font-semibold text-slate-300">Top teams</h3>
      {topHidden ? (
        <p className="py-8 text-center text-sm text-slate-500">
          The admin hasn't revealed the leaderboard yet — check back soon.
        </p>
      ) : (
        <LeaderboardTable entries={topEntries} highlightTeamId={myRank?.team_id} dense />
      )}

      <Button variant="secondary" className="mt-8 w-full" onClick={() => navigate(-1)}>
        Back to quiz
      </Button>
    </div>
  )
}
