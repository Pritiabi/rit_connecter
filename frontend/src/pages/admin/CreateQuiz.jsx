import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import { createQuiz } from '../../services/quizzesApi'
import { getErrorMessage } from '../../services/apiClient'

export default function CreateQuiz() {
  const { eventId } = useParams()
  const navigate = useNavigate()
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(e) {
    e.preventDefault()
    setSubmitting(true)
    setError('')
    try {
      const quiz = await createQuiz(eventId, { title, description: description || null })
      navigate(`/admin/events/${eventId}/quizzes/${quiz.id}/edit`)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not create this quiz.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader
        eyebrow="Admin"
        title="Create Quiz"
        description="Give it a title, then add questions on the next screen."
      />

      <Card>
        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label htmlFor="quiz-title" className="mb-1.5 block text-xs font-medium text-slate-400">Quiz title</label>
            <input
              id="quiz-title"
              className="input-field"
              placeholder="General Knowledge Round 1"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
              minLength={2}
            />
          </div>

          <div>
            <label htmlFor="quiz-description" className="mb-1.5 block text-xs font-medium text-slate-400">
              Description <span className="text-slate-500">(optional)</span>
            </label>
            <textarea
              id="quiz-description"
              className="input-field"
              rows={3}
              placeholder="What this round covers, house rules, etc."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>

          {error && (
            <p className="rounded-lg border border-red-900 bg-red-950/50 px-3 py-2 text-sm text-red-300">
              {error}
            </p>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <Button type="button" variant="secondary" onClick={() => navigate(-1)}>
              Cancel
            </Button>
            <Button type="submit" disabled={submitting || title.trim().length < 2}>
              {submitting ? 'Creating…' : 'Create quiz'}
            </Button>
          </div>
        </form>
      </Card>
    </div>
  )
}
