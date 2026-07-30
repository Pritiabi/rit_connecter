import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import Card from '../../components/ui/Card'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import ConnectionStatus from './ConnectionStatus'
import QuizWaitingState from './QuizWaitingState'
import QuizPausedState from './QuizPausedState'
import QuizCompletedState from './QuizCompletedState'
import { getMyLiveState, submitAnswer } from '../../services/sessionsApi'
import { getTeamToken } from '../../services/teamSession'
import { getErrorMessage } from '../../services/apiClient'
import { useEventSocket } from '../../hooks/useEventSocket'
import { clockOffsetFromServerTime, useCountdown } from '../../hooks/useCountdown'

const OPTION_STYLES = [
  'border-brand-500/40 hover:border-brand-400 hover:bg-brand-500/10',
  'border-accent-500/40 hover:border-accent-400 hover:bg-accent-500/10',
  'border-emerald-500/40 hover:border-emerald-400 hover:bg-emerald-500/10',
  'border-violet-500/40 hover:border-violet-400 hover:bg-violet-500/10',
]

const REFRESH_EVENTS = [
  'quiz_started',
  'quiz_paused',
  'quiz_resumed',
  'quiz_completed',
  'question_opened',
  'question_closed',
  'question_auto_closed',
  'answer_revealed',
  'question_skipped',
  'show_all_questions',
]

function QuestionCard({ question, clockOffsetMs, submitting, answerError, onSelect }) {
  const isOpen = question.state_status === 'open'
  const isRevealed = question.state_status === 'revealed'
  const isClosed = question.state_status === 'closed'
  const timedOut = (isClosed || isRevealed) && !question.already_answered
  const locked = !isOpen || question.already_answered || submitting === question.id

  const remainingSeconds = useCountdown(isOpen ? question.closes_at : null, clockOffsetMs)

  // Score/correctness are only ever populated once the session's reveal
  // policy is satisfied (closed or revealed, per admin settings) — never
  // computed here, only displayed from what the server already decided.
  const scoreKnown = question.revealed_final_score !== null && question.revealed_final_score !== undefined
  const correctnessKnown = question.revealed_is_correct !== null && question.revealed_is_correct !== undefined

  const options = [
    ['A', question.option_a],
    ['B', question.option_b],
    ['C', question.option_c],
    ['D', question.option_d],
  ].filter(([, text]) => Boolean(text))

  return (
    <div className="mb-8">
      <div className="mb-4 flex items-center justify-between text-xs text-slate-500">
        <span>{question.marks} pts</span>
        {isOpen ? (
          <span className="rounded-full bg-slate-900 px-4 py-1.5 font-mono text-lg font-bold text-brand-300">
            {remainingSeconds}s
          </span>
        ) : (
          <span>{question.time_limit_seconds}s</span>
        )}
      </div>

      <h2 className="mb-6 text-xl font-semibold leading-snug text-white sm:text-2xl">{question.question_text}</h2>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {options.map(([letter, text], index) => {
          const isMine = question.my_selected_option === letter
          const isCorrectOption = question.revealed_correct_option === letter
          let extraStyle = OPTION_STYLES[index]
          if (isCorrectOption) {
            extraStyle = 'border-emerald-400 bg-emerald-500/10 ring-2 ring-emerald-400'
          } else if (isMine && question.revealed_correct_option) {
            extraStyle = 'border-red-500/60 bg-red-500/10 ring-2 ring-red-400'
          } else if (isMine) {
            extraStyle = 'border-brand-400 bg-brand-500/10 ring-2 ring-brand-400'
          }

          return (
            <button
              key={letter}
              type="button"
              disabled={locked}
              onClick={() => onSelect(question.id, letter)}
              className={`rounded-2xl border-2 bg-slate-900/60 px-6 py-8 text-left text-lg font-medium text-slate-100 transition disabled:cursor-not-allowed disabled:opacity-60 ${extraStyle}`}
            >
              <span className="mr-3 font-bold text-slate-500">{letter}</span>
              {text}
              {isCorrectOption && <span className="ml-2 text-xs font-semibold text-emerald-400">✓ correct</span>}
              {isMine && !isCorrectOption && question.revealed_correct_option && (
                <span className="ml-2 text-xs font-semibold text-red-400">your pick</span>
              )}
              {isMine && !question.revealed_correct_option && (
                <span className="ml-2 text-xs font-semibold text-brand-300">your pick</span>
              )}
            </button>
          )
        })}
      </div>

      {answerError && (
        <p className="mt-4 rounded-lg border border-red-900 bg-red-950/50 px-3 py-2 text-center text-sm text-red-300">
          {answerError}
        </p>
      )}

      {submitting === question.id && (
        <p className="mt-6 text-center text-sm text-slate-400">Submitting…</p>
      )}
      {isOpen && question.already_answered && submitting !== question.id && (
        <p className="mt-6 text-center text-sm text-slate-400">Answer submitted. Waiting for the timer to end…</p>
      )}
      {timedOut && (
        <p className="mt-6 text-center text-sm text-amber-400">Time's up — you didn't submit an answer.</p>
      )}
      {isClosed && question.already_answered && (
        <p className="mt-6 text-center text-sm text-slate-400">Time's up. Waiting for the answer to be revealed…</p>
      )}

      {correctnessKnown && (
        <div
          className={`mt-6 rounded-lg border px-4 py-3 text-center text-sm font-semibold ${
            question.revealed_is_correct
              ? 'border-emerald-900 bg-emerald-950/40 text-emerald-300'
              : 'border-red-900 bg-red-950/40 text-red-300'
          }`}
        >
          {question.revealed_is_correct ? 'Correct!' : 'Incorrect'}
          {scoreKnown && <span className="ml-2 font-mono">+{question.revealed_final_score} pts</span>}
        </div>
      )}
      {isRevealed && question.revealed_explanation && (
        <p className="mt-4 rounded-lg border border-slate-800 bg-slate-900/40 px-4 py-3 text-sm text-slate-400">
          <span className="font-semibold text-slate-300">Explanation: </span>
          {question.revealed_explanation}
        </p>
      )}
    </div>
  )
}

export default function StudentQuiz() {
  const { joinCode } = useParams()
  const navigate = useNavigate()
  const teamToken = getTeamToken()

  const [liveState, setLiveState] = useState(null)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [submitting, setSubmitting] = useState(null)
  const [answerError, setAnswerError] = useState('')
  const submittingRef = useRef(false)

  const { status: wsStatus, on } = useEventSocket(liveState?.event_id, teamToken)

  const refresh = useCallback(async () => {
    try {
      setLiveState(await getMyLiveState())
    } catch (err) {
      setLoadError(getErrorMessage(err, 'Your session has expired. Please join again.'))
    }
  }, [])

  useEffect(() => {
    if (!teamToken) {
      navigate(`/join/${joinCode}`, { replace: true })
      return
    }
    refresh().finally(() => setLoading(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [joinCode, teamToken])

  useEffect(() => {
    const unsubscribers = REFRESH_EVENTS.map((eventType) => on(eventType, refresh))
    return () => unsubscribers.forEach((unsub) => unsub?.())
  }, [on, refresh])

  async function handleSelect(questionId, letter) {
    if (submittingRef.current) return
    submittingRef.current = true
    setSubmitting(questionId)
    setAnswerError('')
    try {
      await submitAnswer(liveState.session_id, questionId, letter)
      await refresh()
    } catch (err) {
      setAnswerError(getErrorMessage(err, 'Could not submit your answer.'))
    } finally {
      submittingRef.current = false
      setSubmitting(null)
    }
  }

  if (loading) return <LoadingSpinner label="Loading quiz…" />
  if (loadError) return <Card className="border-red-900 text-center text-red-300">{loadError}</Card>

  const {
    session_status: status,
    mode,
    quiz_title: quizTitle,
    team_name: teamName,
    current_question: currentQuestion,
    all_questions: allQuestions,
    server_time: serverTime,
  } = liveState
  const clockOffsetMs = clockOffsetFromServerTime(serverTime)

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <div>
          <p className="text-sm font-semibold text-white">{quizTitle || 'Live quiz'}</p>
          <p className="text-xs text-slate-500">{teamName}</p>
        </div>
        <div className="flex items-center gap-3">
          {liveState.session_id && (
            <Link
              to={`/student/session/${liveState.session_id}/leaderboard`}
              className="text-xs font-medium text-brand-300 hover:text-brand-200"
            >
              Leaderboard
            </Link>
          )}
          <ConnectionStatus status={wsStatus} />
        </div>
      </div>

      {status === 'waiting' && <QuizWaitingState message="Waiting for the quiz to start…" />}
      {status === 'completed' && (
        <QuizCompletedState quizTitle={quizTitle} teamName={teamName} sessionId={liveState.session_id} />
      )}
      {status === 'paused' && <QuizPausedState />}

      {status === 'live' && mode === 'one_by_one' && (
        currentQuestion ? (
          <QuestionCard
            question={currentQuestion}
            clockOffsetMs={clockOffsetMs}
            submitting={submitting}
            answerError={answerError}
            onSelect={handleSelect}
          />
        ) : (
          <QuizWaitingState />
        )
      )}

      {status === 'live' && mode === 'show_all' && (
        allQuestions && allQuestions.length > 0 ? (
          <div>
            <p className="mb-6 text-center text-xs text-slate-500">
              {allQuestions.filter((q) => q.already_answered).length} of {allQuestions.length} answered
            </p>
            <div className="space-y-10">
              {allQuestions.map((question) => (
                <QuestionCard
                  key={question.id}
                  question={question}
                  clockOffsetMs={clockOffsetMs}
                  submitting={submitting}
                  answerError={answerError}
                  onSelect={handleSelect}
                />
              ))}
            </div>
          </div>
        ) : (
          <QuizWaitingState message="Waiting for the admin to release the questions…" />
        )
      )}
    </div>
  )
}
