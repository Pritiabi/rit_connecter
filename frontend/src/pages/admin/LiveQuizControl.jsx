import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import ConnectionStatusBadge from '../../components/ui/ConnectionStatusBadge'
import {
  closeQuestion,
  completeSession,
  getAnswerSummary,
  getSession,
  openNextQuestion,
  pauseSession,
  reopenQuestion,
  resumeSession,
  revealQuestion,
  showAllQuestions,
  skipQuestion,
  startSession,
  updateScoreSettings,
} from '../../services/sessionsApi'
import { getErrorMessage } from '../../services/apiClient'
import { useEventSocket } from '../../hooks/useEventSocket'
import AdminQuestionControl from './AdminQuestionControl'
import ScoreSettingsForm from './ScoreSettingsForm'

const STATUS_STYLES = {
  waiting: 'bg-slate-800 text-slate-300',
  live: 'bg-emerald-500/10 text-emerald-300',
  paused: 'bg-amber-500/10 text-amber-300',
  completed: 'bg-slate-800 text-slate-400',
}

const REFRESH_EVENTS = new Set([
  'question_opened',
  'question_closed',
  'question_auto_closed',
  'answer_revealed',
  'question_skipped',
  'answer_count_updated',
  'quiz_paused',
  'quiz_resumed',
  'quiz_completed',
])

export default function LiveQuizControl() {
  const { eventId, sessionId } = useParams()

  const [session, setSession] = useState(null)
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState(false)

  const adminToken = useMemo(() => localStorage.getItem('admin_token'), [])
  const { status: wsStatus, on } = useEventSocket(eventId, adminToken)

  const refresh = useCallback(async () => {
    try {
      const fresh = await getSession(sessionId)
      setSession(fresh)
      if (fresh.current_question) {
        getAnswerSummary(sessionId, fresh.current_question.id)
          .then(setSummary)
          .catch(() => {})
      } else {
        setSummary(null)
      }
    } catch (err) {
      setLoadError(getErrorMessage(err, 'Could not load this session.'))
    }
  }, [sessionId])

  useEffect(() => {
    refresh().finally(() => setLoading(false))
  }, [refresh])

  useEffect(() => {
    const unsubscribers = [...REFRESH_EVENTS].map((eventType) => on(eventType, refresh))
    return () => unsubscribers.forEach((unsub) => unsub?.())
  }, [on, refresh])

  async function runAction(action, confirmMessage) {
    if (confirmMessage && !window.confirm(confirmMessage)) return
    setBusy(true)
    setActionError('')
    try {
      setSession(await action())
    } catch (err) {
      setActionError(getErrorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <LoadingSpinner label="Loading session…" />
  if (loadError) return <Card className="border-red-900 text-center text-red-300">{loadError}</Card>

  return (
    <div>
      <PageHeader
        eyebrow="Live Quiz Control"
        title={session.quiz_title}
        actions={
          <>
            <ConnectionStatusBadge status={wsStatus} />
            <span className={`rounded-full px-3 py-1.5 text-xs font-medium ${STATUS_STYLES[session.status]}`}>
              {session.status}
            </span>
            <Button
              as={Link}
              to={`/admin/events/${eventId}/sessions/${sessionId}/leaderboard`}
              variant="secondary"
              className="!px-4 !py-2 text-xs"
            >
              Leaderboard
            </Button>
            <Button as={Link} to={`/admin/events/${eventId}`} variant="secondary" className="!px-4 !py-2 text-xs">
              ← Back to event
            </Button>
          </>
        }
      />

      {actionError && (
        <p className="mb-6 rounded-lg border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">
          {actionError}
        </p>
      )}

      {session.status === 'waiting' && (
        <div className="space-y-6">
          <Card className="text-center">
            <p className="text-slate-300">
              {session.team_count} team(s) are waiting in the lobby for {session.quiz_title}.
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Mode: {session.mode === 'one_by_one' ? 'One-by-One Live' : 'Show All Questions'}
            </p>
            <Button
              className="mt-6"
              disabled={busy}
              onClick={() =>
                runAction(
                  () => startSession(sessionId),
                  'Start the quiz now? Every connected team will be moved to the quiz screen immediately.',
                )
              }
            >
              {busy ? 'Starting…' : 'Start quiz'}
            </Button>
          </Card>

          <Card>
            <h3 className="mb-4 font-semibold text-white">Scoring settings</h3>
            <p className="mb-4 text-xs text-slate-500">
              These are locked in once the quiz starts — changes here only affect this session.
            </p>
            <ScoreSettingsForm
              session={session}
              disabled={busy}
              onSave={(payload) => runAction(() => updateScoreSettings(sessionId, payload))}
            />
          </Card>
        </div>
      )}

      {(session.status === 'live' || session.status === 'paused') && (
        <div className="space-y-6">
          {session.status === 'paused' && (
            <Card className="border-amber-900 bg-amber-950/20 text-center text-amber-300">
              Quiz paused — teams cannot submit answers until you resume.
            </Card>
          )}

          <Card>
            {session.mode === 'one_by_one' ? (
              <AdminQuestionControl
                session={session}
                summary={summary}
                busy={busy || session.status === 'paused'}
                onOpenNext={() => runAction(() => openNextQuestion(sessionId))}
                onReopen={() => runAction(() => reopenQuestion(sessionId, session.current_question.id))}
                onClose={() => runAction(() => closeQuestion(sessionId, session.current_question.id))}
                onReveal={() => runAction(() => revealQuestion(sessionId, session.current_question.id))}
                onSkip={() => runAction(() => skipQuestion(sessionId, session.current_question.id))}
              />
            ) : (
              <div className="text-center">
                <p className="mb-4 text-sm text-slate-400">
                  {session.total_questions} question(s) ready. Showing them all releases every question to every
                  team at once.
                </p>
                <Button disabled={busy || session.status === 'paused'} onClick={() => runAction(() => showAllQuestions(sessionId))}>
                  Show all questions
                </Button>
              </div>
            )}
          </Card>

          <div className="flex flex-wrap justify-center gap-3">
            {session.status === 'live' ? (
              <Button variant="secondary" disabled={busy} onClick={() => runAction(() => pauseSession(sessionId))}>
                Pause quiz
              </Button>
            ) : (
              <Button disabled={busy} onClick={() => runAction(() => resumeSession(sessionId))}>
                Resume quiz
              </Button>
            )}
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() =>
                runAction(
                  () => completeSession(sessionId),
                  'End this quiz for everyone? Teams will see the quiz as completed.',
                )
              }
            >
              Complete quiz
            </Button>
          </div>
        </div>
      )}

      {session.status === 'completed' && (
        <Card className="text-center">
          <p className="text-lg font-semibold text-white">Quiz completed</p>
          <p className="mt-1 text-sm text-slate-400">
            {session.quiz_title} has ended. {session.team_count} team(s) took part.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Button as={Link} to={`/admin/events/${eventId}/sessions/${sessionId}/winners`}>
              Winner screen
            </Button>
            <Button as={Link} to={`/admin/events/${eventId}/analytics`} variant="secondary">
              View analytics
            </Button>
            <Button as={Link} to={`/admin/events/${eventId}`} variant="secondary">
              Back to event
            </Button>
          </div>
        </Card>
      )}
    </div>
  )
}
