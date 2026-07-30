import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  DndContext,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
} from '@dnd-kit/core'
import { SortableContext, arrayMove, verticalListSortingStrategy } from '@dnd-kit/sortable'

import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import { getErrorMessage } from '../../services/apiClient'
import { getQuiz, publishQuiz, unpublishQuiz, updateQuiz } from '../../services/quizzesApi'
import {
  createQuestion,
  deleteQuestion,
  duplicateQuestion,
  listQuizQuestions,
  reorderQuestions,
  updateQuestion,
} from '../../services/questionsApi'

import QuestionCard from './QuestionCard'
import QuestionEditor from './QuestionEditor'
import QuestionPreview from './QuestionPreview'
import QuizPublishDialog from './QuizPublishDialog'

const STATUS_STYLES = {
  draft: 'bg-slate-800 text-slate-300',
  published: 'bg-emerald-500/10 text-emerald-300',
  live: 'bg-brand-500/10 text-brand-300',
  completed: 'bg-slate-800 text-slate-400',
}

export default function EditQuiz() {
  const { eventId, quizId } = useParams()
  const navigate = useNavigate()

  const [quiz, setQuiz] = useState(null)
  const [questions, setQuestions] = useState([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')

  const [editorMode, setEditorMode] = useState(null) // null | 'new' | question object
  const [previewDraft, setPreviewDraft] = useState(null)
  const [savingQuestion, setSavingQuestion] = useState(false)
  const [isDirty, setIsDirty] = useState(false)
  const initialDraftRef = useRef(null)

  const [editingDetails, setEditingDetails] = useState(false)
  const [detailsForm, setDetailsForm] = useState({ title: '', description: '' })
  const [savingDetails, setSavingDetails] = useState(false)

  const [publishDialogMode, setPublishDialogMode] = useState(null) // null | 'publish' | 'unpublish'
  const [publishLoading, setPublishLoading] = useState(false)

  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 5 } }))

  useEffect(() => {
    let cancelled = false
    Promise.all([getQuiz(quizId), listQuizQuestions(quizId)])
      .then(([quizData, questionsData]) => {
        if (cancelled) return
        setQuiz(quizData)
        setQuestions(questionsData)
      })
      .catch((err) => !cancelled && setLoadError(getErrorMessage(err, 'Could not load this quiz.')))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [quizId])

  // Warn on tab close/refresh while a question edit is unsaved.
  useEffect(() => {
    function handler(e) {
      if (!isDirty) return
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', handler)
    return () => window.removeEventListener('beforeunload', handler)
  }, [isDirty])

  const canEditQuestions = quiz?.status === 'draft'

  function openEditorFor(question) {
    setEditorMode(question ?? 'new')
    setPreviewDraft(null)
    initialDraftRef.current = null
    setIsDirty(false)
  }

  function handleDraftChange(draft) {
    setPreviewDraft(draft)
    const snapshot = JSON.stringify(draft)
    if (initialDraftRef.current === null) {
      initialDraftRef.current = snapshot
      return
    }
    setIsDirty(snapshot !== initialDraftRef.current)
  }

  function closeEditor({ force = false } = {}) {
    if (!force && isDirty && !window.confirm('Discard unsaved changes to this question?')) {
      return
    }
    setEditorMode(null)
    setPreviewDraft(null)
    setIsDirty(false)
  }

  function guardedNavigateBack() {
    if (isDirty && !window.confirm('You have unsaved changes to a question. Leave anyway?')) {
      return
    }
    navigate(`/admin/events/${eventId}`)
  }

  async function handleSaveQuestion(payload) {
    setSavingQuestion(true)
    setActionError('')
    try {
      if (editorMode === 'new') {
        const created = await createQuestion(quizId, payload)
        setQuestions((prev) => [...prev, created])
      } else {
        const updated = await updateQuestion(editorMode.id, payload)
        setQuestions((prev) => prev.map((q) => (q.id === updated.id ? updated : q)))
      }
      closeEditor({ force: true })
    } catch (err) {
      setActionError(getErrorMessage(err, 'Could not save this question.'))
    } finally {
      setSavingQuestion(false)
    }
  }

  async function handleDuplicate(question) {
    setActionError('')
    try {
      const copy = await duplicateQuestion(question.id)
      setQuestions((prev) => [...prev, copy])
    } catch (err) {
      setActionError(getErrorMessage(err, 'Could not duplicate this question.'))
    }
  }

  async function handleDelete(question) {
    if (!window.confirm('Delete this question?')) return
    setActionError('')
    try {
      await deleteQuestion(question.id)
      setQuestions((prev) => prev.filter((q) => q.id !== question.id))
      if (editorMode !== 'new' && editorMode?.id === question.id) {
        closeEditor({ force: true })
      }
    } catch (err) {
      setActionError(getErrorMessage(err, 'Could not delete this question.'))
    }
  }

  async function persistReorder(reordered) {
    const previous = questions
    setQuestions(reordered) // optimistic
    try {
      const persisted = await reorderQuestions(quizId, reordered.map((q) => q.id))
      setQuestions(persisted)
    } catch (err) {
      setActionError(getErrorMessage(err, 'Could not save the new question order.'))
      setQuestions(previous)
    }
  }

  function handleDragEnd(event) {
    const { active, over } = event
    if (!over || active.id === over.id) return
    const oldIndex = questions.findIndex((q) => q.id === active.id)
    const newIndex = questions.findIndex((q) => q.id === over.id)
    persistReorder(arrayMove(questions, oldIndex, newIndex))
  }

  function handleMoveUp(question) {
    const index = questions.findIndex((q) => q.id === question.id)
    if (index <= 0) return
    persistReorder(arrayMove(questions, index, index - 1))
  }

  function handleMoveDown(question) {
    const index = questions.findIndex((q) => q.id === question.id)
    if (index === -1 || index >= questions.length - 1) return
    persistReorder(arrayMove(questions, index, index + 1))
  }

  function startEditingDetails() {
    setDetailsForm({
      title: quiz.title,
      description: quiz.description || '',
      base_score: quiz.base_score,
      max_time_bonus: quiz.max_time_bonus,
      negative_marking_enabled: quiz.negative_marking_enabled,
      negative_score: quiz.negative_score,
      auto_close_question: quiz.auto_close_question,
      reveal_score_after_question: quiz.reveal_score_after_question,
      reveal_correct_answer_after_question: quiz.reveal_correct_answer_after_question,
    })
    setEditingDetails(true)
  }

  async function handleDetailsSubmit(e) {
    e.preventDefault()
    setSavingDetails(true)
    setActionError('')
    try {
      const updated = await updateQuiz(quizId, {
        title: detailsForm.title,
        description: detailsForm.description || null,
        base_score: Number(detailsForm.base_score),
        max_time_bonus: Number(detailsForm.max_time_bonus),
        negative_marking_enabled: detailsForm.negative_marking_enabled,
        negative_score: Number(detailsForm.negative_score),
        auto_close_question: detailsForm.auto_close_question,
        reveal_score_after_question: detailsForm.reveal_score_after_question,
        reveal_correct_answer_after_question: detailsForm.reveal_correct_answer_after_question,
      })
      setQuiz(updated)
      setEditingDetails(false)
    } catch (err) {
      setActionError(getErrorMessage(err, 'Could not save quiz details.'))
    } finally {
      setSavingDetails(false)
    }
  }

  async function confirmPublishAction() {
    setPublishLoading(true)
    setActionError('')
    try {
      const updated =
        publishDialogMode === 'publish' ? await publishQuiz(quizId) : await unpublishQuiz(quizId)
      setQuiz(updated)
      setPublishDialogMode(null)
    } catch (err) {
      setActionError(getErrorMessage(err))
    } finally {
      setPublishLoading(false)
    }
  }

  if (loading) return <LoadingSpinner label="Loading quiz…" />
  if (loadError) return <Card className="border-red-900 text-center text-red-300">{loadError}</Card>

  return (
    <div>
      <PageHeader
        eyebrow="Edit Quiz"
        title={quiz.title}
        description={quiz.description || 'No description.'}
        actions={
          <>
            <span className={`rounded-full px-3 py-1.5 text-xs font-medium ${STATUS_STYLES[quiz.status]}`}>
              {quiz.status}
            </span>
            <Button variant="secondary" onClick={guardedNavigateBack} className="!px-4 !py-2 text-xs">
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

      <Card className="mb-6">
        {editingDetails ? (
          <form onSubmit={handleDetailsSubmit} className="space-y-4">
            <div>
              <label htmlFor="quiz-details-title" className="mb-1.5 block text-xs font-medium text-slate-400">Quiz title</label>
              <input
                id="quiz-details-title"
                className="input-field"
                required
                minLength={2}
                value={detailsForm.title}
                onChange={(e) => setDetailsForm((p) => ({ ...p, title: e.target.value }))}
              />
            </div>
            <div>
              <label htmlFor="quiz-details-description" className="mb-1.5 block text-xs font-medium text-slate-400">Description</label>
              <textarea
                id="quiz-details-description"
                className="input-field"
                rows={2}
                value={detailsForm.description}
                onChange={(e) => setDetailsForm((p) => ({ ...p, description: e.target.value }))}
              />
            </div>

            <div className="border-t border-slate-800 pt-4">
              <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Scoring defaults (used when a new live session is started)
              </p>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="quiz-details-base-score" className="mb-1.5 block text-xs font-medium text-slate-400">Base score</label>
                  <input
                    id="quiz-details-base-score"
                    type="number"
                    min="1"
                    className="input-field"
                    value={detailsForm.base_score}
                    onChange={(e) => setDetailsForm((p) => ({ ...p, base_score: e.target.value }))}
                  />
                </div>
                <div>
                  <label htmlFor="quiz-details-max-time-bonus" className="mb-1.5 block text-xs font-medium text-slate-400">Max time bonus</label>
                  <input
                    id="quiz-details-max-time-bonus"
                    type="number"
                    min="0"
                    className="input-field"
                    value={detailsForm.max_time_bonus}
                    onChange={(e) => setDetailsForm((p) => ({ ...p, max_time_bonus: e.target.value }))}
                  />
                </div>
              </div>

              <label className="mt-3 flex items-center gap-2 text-sm text-slate-300">
                <input
                  type="checkbox"
                  checked={detailsForm.negative_marking_enabled}
                  onChange={(e) => setDetailsForm((p) => ({ ...p, negative_marking_enabled: e.target.checked }))}
                />
                Enable negative marking
              </label>
              {detailsForm.negative_marking_enabled && (
                <div className="mt-2">
                  <label htmlFor="quiz-details-negative-score" className="mb-1.5 block text-xs font-medium text-slate-400">Points deducted for a wrong answer</label>
                  <input
                    id="quiz-details-negative-score"
                    type="number"
                    min="0"
                    className="input-field max-w-[10rem]"
                    value={detailsForm.negative_score}
                    onChange={(e) => setDetailsForm((p) => ({ ...p, negative_score: e.target.value }))}
                  />
                </div>
              )}

              <label className="mt-3 flex items-center gap-2 text-sm text-slate-300">
                <input
                  type="checkbox"
                  checked={detailsForm.auto_close_question}
                  onChange={(e) => setDetailsForm((p) => ({ ...p, auto_close_question: e.target.checked }))}
                />
                Auto-close each question when its timer runs out
              </label>
              <label className="mt-2 flex items-center gap-2 text-sm text-slate-300">
                <input
                  type="checkbox"
                  checked={detailsForm.reveal_score_after_question}
                  onChange={(e) => setDetailsForm((p) => ({ ...p, reveal_score_after_question: e.target.checked }))}
                />
                Show teams their score as soon as a question closes
              </label>
              <label className="mt-2 flex items-center gap-2 text-sm text-slate-300">
                <input
                  type="checkbox"
                  checked={detailsForm.reveal_correct_answer_after_question}
                  onChange={(e) =>
                    setDetailsForm((p) => ({ ...p, reveal_correct_answer_after_question: e.target.checked }))
                  }
                />
                Show teams the correct answer as soon as a question closes
              </label>
            </div>

            <div className="flex justify-end gap-3">
              <Button type="button" variant="secondary" onClick={() => setEditingDetails(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={savingDetails}>
                {savingDetails ? 'Saving…' : 'Save details'}
              </Button>
            </div>
          </form>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-slate-400">
              {questions.length} question{questions.length === 1 ? '' : 's'}
            </p>
            <div className="flex flex-wrap gap-3">
              {canEditQuestions && (
                <Button variant="secondary" onClick={startEditingDetails} className="!px-3 !py-2 text-xs">
                  Edit quiz details
                </Button>
              )}
              {quiz.status === 'draft' && (
                <Button onClick={() => setPublishDialogMode('publish')} className="!px-3 !py-2 text-xs">
                  Publish quiz
                </Button>
              )}
              {quiz.status === 'published' && (
                <Button
                  variant="secondary"
                  onClick={() => setPublishDialogMode('unpublish')}
                  className="!px-3 !py-2 text-xs"
                >
                  Unpublish quiz
                </Button>
              )}
            </div>
          </div>
        )}
      </Card>

      {!canEditQuestions && (
        <p className="mb-6 rounded-lg border border-slate-800 bg-slate-900/60 px-4 py-3 text-sm text-slate-400">
          This quiz is {quiz.status}. Unpublish it to add, edit, delete, or reorder questions.
        </p>
      )}

      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-lg font-semibold text-white">Questions</h2>
        {canEditQuestions && editorMode === null && (
          <div className="flex gap-3">
            <Button
              as={Link}
              to={`/admin/events/${eventId}/quizzes/${quizId}/generate`}
              variant="secondary"
            >
              Generate with AI
            </Button>
            <Button onClick={() => openEditorFor(null)}>+ Add question</Button>
          </div>
        )}
      </div>

      {questions.length === 0 ? (
        <Card className="mb-6 text-center text-slate-400">No questions yet.</Card>
      ) : (
        <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
          <SortableContext items={questions.map((q) => q.id)} strategy={verticalListSortingStrategy}>
            <div className="mb-6 space-y-2">
              {questions.map((question, index) => (
                <QuestionCard
                  key={question.id}
                  question={question}
                  index={index}
                  isFirst={index === 0}
                  isLast={index === questions.length - 1}
                  disabled={!canEditQuestions}
                  onEdit={openEditorFor}
                  onDuplicate={handleDuplicate}
                  onDelete={handleDelete}
                  onMoveUp={handleMoveUp}
                  onMoveDown={handleMoveDown}
                />
              ))}
            </div>
          </SortableContext>
        </DndContext>
      )}

      {editorMode !== null && (
        <Card>
          <h3 className="mb-4 font-semibold text-white">
            {editorMode === 'new' ? 'Add question' : 'Edit question'}
          </h3>
          <div className="grid gap-6 lg:grid-cols-2">
            <QuestionEditor
              initialQuestion={editorMode === 'new' ? null : editorMode}
              onSave={handleSaveQuestion}
              onCancel={() => closeEditor()}
              onDraftChange={handleDraftChange}
              saving={savingQuestion}
            />
            <QuestionPreview question={previewDraft} />
          </div>
        </Card>
      )}

      {publishDialogMode && (
        <QuizPublishDialog
          quiz={quiz}
          mode={publishDialogMode}
          onConfirm={confirmPublishAction}
          onCancel={() => setPublishDialogMode(null)}
          loading={publishLoading}
        />
      )}
    </div>
  )
}
