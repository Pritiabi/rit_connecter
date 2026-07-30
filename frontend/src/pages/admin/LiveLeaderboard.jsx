import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import ConnectionStatusBadge from '../../components/ui/ConnectionStatusBadge'
import LeaderboardTable from '../../components/leaderboard/LeaderboardTable'
import QuestionResultSummary from '../../components/leaderboard/QuestionResultSummary'
import { getSession } from '../../services/sessionsApi'
import {
  getDistribution,
  getLeaderboard,
  recalculateLeaderboard,
  revealLeaderboard,
} from '../../services/leaderboardApi'
import { getErrorMessage } from '../../services/apiClient'
import { useEventSocket } from '../../hooks/useEventSocket'

const REFRESH_EVENTS = ['leaderboard_updated', 'question_results_ready', 'final_leaderboard', 'quiz_completed']

export default function LiveLeaderboard() {
  const { eventId, sessionId } = useParams()

  const [session, setSession] = useState(null)
  const [leaderboard, setLeaderboard] = useState(null)
  const [distribution, setDistribution] = useState(null)
  const [showTopOnly, setShowTopOnly] = useState(false)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState(false)

  const adminToken = useMemo(() => localStorage.getItem('admin_token'), [])
  const { status: wsStatus, on } = useEventSocket(eventId, adminToken)

  const refresh = useCallback(async () => {
    try {
      const [freshSession, freshLeaderboard] = await Promise.all([getSession(sessionId), getLeaderboard(sessionId)])
      setSession(freshSession)
      setLeaderboard(freshLeaderboard)
      if (freshSession.current_question && freshSession.current_question.state_status !== 'open') {
        getDistribution(sessionId, freshSession.current_question.id)
          .then(setDistribution)
          .catch(() => setDistribution(null))
      } else {
        setDistribution(null)
      }
    } catch (err) {
      setLoadError(getErrorMessage(err, 'Could not load the leaderboard.'))
    }
  }, [sessionId])

  useEffect(() => {
    refresh().finally(() => setLoading(false))
  }, [refresh])

  useEffect(() => {
    const unsubscribers = REFRESH_EVENTS.map((eventType) => on(eventType, refresh))
    return () => unsubscribers.forEach((unsub) => unsub?.())
  }, [on, refresh])

  async function handleRecalculate() {
    setBusy(true)
    setActionError('')
    try {
      setLeaderboard(await recalculateLeaderboard(sessionId))
    } catch (err) {
      setActionError(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  async function handleToggleVisible() {
    setBusy(true)
    setActionError('')
    try {
      setSession(await revealLeaderboard(sessionId, !session.leaderboard_visible))
    } catch (err) {
      setActionError(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <LoadingSpinner label="Loading leaderboard…" />
  if (loadError) return <Card className="border-red-900 text-center text-red-300">{loadError}</Card>

  const displayedEntries = showTopOnly ? leaderboard.entries.slice(0, 3) : leaderboard.entries

  return (
    <div>
      <PageHeader
        eyebrow="Live Leaderboard"
        title={session.quiz_title}
        actions={
          <>
            <ConnectionStatusBadge status={wsStatus} />
            <Button as={Link} to={`/admin/events/${eventId}/live/${sessionId}`} variant="secondary" className="!px-4 !py-2 text-xs">
              ← Control room
            </Button>
          </>
        }
      />

      {actionError && (
        <p className="mb-6 rounded-lg border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">
          {actionError}
        </p>
      )}

      <div className="mb-6 flex flex-wrap items-center gap-3">
        <Button variant="secondary" onClick={() => setShowTopOnly((v) => !v)} className="!px-4 !py-2 text-xs">
          {showTopOnly ? 'Show full leaderboard' : 'Show top 3 only'}
        </Button>
        <Button variant="secondary" disabled={busy} onClick={handleToggleVisible} className="!px-4 !py-2 text-xs">
          {session.leaderboard_visible ? 'Hide from students' : 'Reveal to students'}
        </Button>
        <Button variant="secondary" disabled={busy} onClick={handleRecalculate} className="!px-4 !py-2 text-xs">
          Recalculate
        </Button>
        <Button as={Link} to={`/admin/events/${eventId}/sessions/${sessionId}/leaderboard/fullscreen`} className="!px-4 !py-2 text-xs">
          Full-screen (projector)
        </Button>
        {session.status === 'completed' && (
          <Button as={Link} to={`/admin/events/${eventId}/sessions/${sessionId}/winners`} className="!px-4 !py-2 text-xs">
            Winner screen
          </Button>
        )}
      </div>

      <p className="mb-4 text-xs text-slate-500">
        {session.leaderboard_visible
          ? 'Students can currently see this leaderboard.'
          : 'Hidden from students — they only see it once you reveal it.'}
      </p>

      <LeaderboardTable entries={displayedEntries} />

      {distribution && (
        <Card className="mt-6">
          <h3 className="mb-4 font-semibold text-white">Answer distribution — current question</h3>
          <QuestionResultSummary question={session.current_question} distribution={distribution} />
        </Card>
      )}
    </div>
  )
}
