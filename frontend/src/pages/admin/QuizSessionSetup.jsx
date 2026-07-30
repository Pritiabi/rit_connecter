import { useEffect, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import { listEventQuizzes } from '../../services/quizzesApi'
import { createSession, getActiveSession } from '../../services/sessionsApi'
import { getErrorMessage } from '../../services/apiClient'

export default function QuizSessionSetup() {
  const { eventId } = useParams()
  const navigate = useNavigate()
  const location = useLocation()

  const [loading, setLoading] = useState(true)
  const [quizzes, setQuizzes] = useState([])
  const [selectedQuizId, setSelectedQuizId] = useState(location.state?.quizId ?? '')
  const [mode, setMode] = useState('')
  const [error, setError] = useState('')
  const [creating, setCreating] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const active = await getActiveSession(eventId).catch((err) => {
          if (err.response?.status === 404) return null
          throw err
        })
        if (active) {
          if (!cancelled) navigate(`/admin/events/${eventId}/live/${active.id}`, { replace: true })
          return
        }
        const allQuizzes = await listEventQuizzes(eventId)
        if (cancelled) return
        const published = allQuizzes.filter((q) => q.status === 'published')
        setQuizzes(published)
        const preselected = published.find((q) => q.id === location.state?.quizId)
        if (preselected) {
          setSelectedQuizId(preselected.id)
          setMode(preselected.mode)
        } else if (published.length > 0) {
          setSelectedQuizId(published[0].id)
          setMode(published[0].mode)
        }
      } catch (err) {
        if (!cancelled) setError(getErrorMessage(err, 'Could not load this event.'))
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [eventId])

  function handleQuizChange(quizId) {
    setSelectedQuizId(quizId)
    const quiz = quizzes.find((q) => q.id === quizId)
    if (quiz) setMode(quiz.mode)
  }

  async function handleCreate() {
    setCreating(true)
    setError('')
    try {
      const session = await createSession(eventId, { quizId: selectedQuizId, mode })
      navigate(`/admin/events/${eventId}/live/${session.id}`)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not start a session for this quiz.'))
    } finally {
      setCreating(false)
    }
  }

  if (loading) return <LoadingSpinner label="Checking for an active session…" />

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader
        eyebrow="Go Live"
        title="Start a live quiz session"
        description="Pick a published quiz and a delivery mode to begin."
      />

      {error && (
        <p className="mb-6 rounded-lg border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</p>
      )}

      {quizzes.length === 0 ? (
        <Card className="text-center text-slate-400">
          No published quizzes yet. Publish a quiz before going live.
        </Card>
      ) : (
        <Card className="space-y-5">
          <div>
            <label htmlFor="session-quiz" className="mb-1.5 block text-xs font-medium text-slate-400">Quiz</label>
            <select
              id="session-quiz"
              className="input-field"
              value={selectedQuizId}
              onChange={(e) => handleQuizChange(e.target.value)}
            >
              {quizzes.map((quiz) => (
                <option key={quiz.id} value={quiz.id}>
                  {quiz.title} ({quiz.question_count} questions)
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="session-mode" className="mb-1.5 block text-xs font-medium text-slate-400">Mode</label>
            <select id="session-mode" className="input-field" value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="one_by_one">One-by-One Live</option>
              <option value="show_all">Show All Questions</option>
            </select>
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <Button type="button" variant="secondary" onClick={() => navigate(-1)}>
              Cancel
            </Button>
            <Button onClick={handleCreate} disabled={creating || !selectedQuizId}>
              {creating ? 'Starting…' : 'Create session'}
            </Button>
          </div>
        </Card>
      )}
    </div>
  )
}
