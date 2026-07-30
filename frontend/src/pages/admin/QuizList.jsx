import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import {
  deleteQuiz,
  listEventQuizzes,
  publishQuiz,
  unpublishQuiz,
} from '../../services/quizzesApi'
import { getErrorMessage } from '../../services/apiClient'

const STATUS_STYLES = {
  draft: 'bg-slate-800 text-slate-300',
  published: 'bg-emerald-500/10 text-emerald-300',
  live: 'bg-brand-500/10 text-brand-300',
  completed: 'bg-slate-800 text-slate-400',
}

export default function QuizList({ eventId }) {
  const [quizzes, setQuizzes] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busyId, setBusyId] = useState(null)

  useEffect(() => {
    let cancelled = false
    listEventQuizzes(eventId)
      .then((data) => !cancelled && setQuizzes(data))
      .catch((err) => !cancelled && setError(getErrorMessage(err, 'Could not load quizzes.')))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [eventId])

  async function handlePublish(quiz) {
    setBusyId(quiz.id)
    setError('')
    try {
      const updated = await publishQuiz(quiz.id)
      setQuizzes((prev) => prev.map((q) => (q.id === updated.id ? updated : q)))
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  async function handleUnpublish(quiz) {
    setBusyId(quiz.id)
    setError('')
    try {
      const updated = await unpublishQuiz(quiz.id)
      setQuizzes((prev) => prev.map((q) => (q.id === updated.id ? updated : q)))
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  async function handleDelete(quiz) {
    if (!window.confirm(`Delete "${quiz.title}"? This also deletes all of its questions.`)) return
    setBusyId(quiz.id)
    setError('')
    try {
      await deleteQuiz(quiz.id)
      setQuizzes((prev) => prev.filter((q) => q.id !== quiz.id))
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setBusyId(null)
    }
  }

  if (loading) return <LoadingSpinner label="Loading quizzes…" />

  return (
    <div>
      {error && (
        <p className="mb-4 rounded-lg border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">
          {error}
        </p>
      )}

      {quizzes.length === 0 ? (
        <Card className="text-center">
          <p className="text-slate-300">No quizzes yet.</p>
          <Button as={Link} to={`/admin/events/${eventId}/quizzes/new`} className="mt-6">
            + Create Quiz
          </Button>
        </Card>
      ) : (
        <div className="space-y-3">
          {quizzes.map((quiz) => (
            <Card key={quiz.id} className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="flex items-center gap-3">
                  <h3 className="font-semibold text-white">{quiz.title}</h3>
                  <span
                    className={`rounded-full px-2.5 py-1 text-xs font-medium ${STATUS_STYLES[quiz.status]}`}
                  >
                    {quiz.status}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {quiz.question_count} question{quiz.question_count === 1 ? '' : 's'}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  as={Link}
                  to={`/admin/events/${eventId}/quizzes/${quiz.id}/edit`}
                  variant="secondary"
                  className="!px-3 !py-2 text-xs"
                >
                  Edit
                </Button>
                {quiz.status === 'draft' && (
                  <Button
                    onClick={() => handlePublish(quiz)}
                    disabled={busyId === quiz.id}
                    className="!px-3 !py-2 text-xs"
                  >
                    Publish
                  </Button>
                )}
                {quiz.status === 'published' && (
                  <>
                    <Button
                      onClick={() => handleUnpublish(quiz)}
                      disabled={busyId === quiz.id}
                      variant="secondary"
                      className="!px-3 !py-2 text-xs"
                    >
                      Unpublish
                    </Button>
                    <Button
                      as={Link}
                      to={`/admin/events/${eventId}/live`}
                      state={{ quizId: quiz.id }}
                      className="!px-3 !py-2 text-xs"
                    >
                      Start live
                    </Button>
                  </>
                )}
                <Button
                  onClick={() => handleDelete(quiz)}
                  disabled={busyId === quiz.id}
                  variant="secondary"
                  className="!px-3 !py-2 text-xs"
                >
                  Delete
                </Button>
              </div>
            </Card>
          ))}
          <Button as={Link} to={`/admin/events/${eventId}/quizzes/new`} variant="secondary">
            + Create another quiz
          </Button>
        </div>
      )}
    </div>
  )
}
