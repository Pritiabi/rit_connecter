import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'

import GeneratedQuestionCard from './GeneratedQuestionCard'
import RegenerateDialog from './RegenerateDialog'
import QuestionEditor from './QuestionEditor'
import QuestionPreview from './QuestionPreview'

import { regenerate as regenerateApi } from '../../services/aiApi'
import { createQuestion } from '../../services/questionsApi'
import { getErrorMessage } from '../../services/apiClient'

function toEditorShape(draft) {
  return {
    question_text: draft.question,
    option_a: draft.option_a,
    option_b: draft.option_b,
    option_c: draft.option_c,
    option_d: draft.option_d,
    correct_option: draft.correct_option,
    explanation: draft.explanation,
    marks: draft.marks,
    time_limit_seconds: draft.estimated_answer_time_seconds,
  }
}

function fromEditorPayload(payload, original) {
  return {
    temp_id: original?.temp_id ?? crypto.randomUUID(),
    question: payload.question_text,
    option_a: payload.option_a,
    option_b: payload.option_b,
    option_c: payload.option_c,
    option_d: payload.option_d,
    correct_option: payload.correct_option,
    explanation: payload.explanation,
    marks: payload.marks,
    estimated_answer_time_seconds: payload.time_limit_seconds,
    difficulty: original?.difficulty ?? 'medium',
  }
}

export default function AIReviewPage() {
  const { eventId, quizId } = useParams()
  const navigate = useNavigate()
  const location = useLocation()

  const generation = location.state?.generation
  const context = location.state?.context ?? {}

  const [draftQuestions, setDraftQuestions] = useState(generation?.questions ?? [])
  const [editingQuestion, setEditingQuestion] = useState(null) // null | 'new' | question
  const [previewDraft, setPreviewDraft] = useState(null)

  const [regenerateDialog, setRegenerateDialog] = useState(null) // null | { scope, question? }
  const [regenerating, setRegenerating] = useState(false)

  const [saving, setSaving] = useState(false)
  const [saveProgress, setSaveProgress] = useState(0)
  const [error, setError] = useState('')

  useEffect(() => {
    function handler(e) {
      if (draftQuestions.length === 0) return
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', handler)
    return () => window.removeEventListener('beforeunload', handler)
  }, [draftQuestions.length])

  if (!generation) {
    return (
      <Card className="mx-auto max-w-lg text-center">
        <p className="text-slate-300">No AI generation in progress.</p>
        <p className="mt-1 text-sm text-slate-500">
          This page only works right after generating a quiz — start a new one.
        </p>
        <Button as={Link} to={`/admin/events/${eventId}/quizzes/${quizId}/generate`} className="mt-6">
          Generate with AI
        </Button>
      </Card>
    )
  }

  function openEditor(question) {
    setEditingQuestion(question ?? 'new')
    setPreviewDraft(question ? toEditorShape(question) : null)
  }

  function closeEditor() {
    setEditingQuestion(null)
    setPreviewDraft(null)
  }

  function handleDraftChange(draft) {
    setPreviewDraft(draft)
  }

  function handleSaveEditor(payload) {
    const updated = fromEditorPayload(payload, editingQuestion === 'new' ? null : editingQuestion)
    setDraftQuestions((prev) => {
      if (editingQuestion === 'new') return [...prev, updated]
      return prev.map((q) => (q.temp_id === updated.temp_id ? updated : q))
    })
    closeEditor()
  }

  function handleDelete(question) {
    if (!window.confirm('Remove this question from the draft?')) return
    setDraftQuestions((prev) => prev.filter((q) => q.temp_id !== question.temp_id))
  }

  async function runRegenerate({ scope, question }) {
    setRegenerating(true)
    setError('')
    try {
      const avoidQuestions = draftQuestions.map((q) => q.question)
      const response = await regenerateApi({
        method: context.method ?? 'topic',
        topic: context.topic,
        document_text: generation.document_text,
        question_count: scope === 'all' ? Math.max(draftQuestions.length, 1) : 1,
        difficulty: context.difficulty ?? 'mixed',
        question_type: context.question_type ?? 'mcq',
        avoid_questions: scope === 'single' ? avoidQuestions : [],
      })

      if (scope === 'all') {
        setDraftQuestions(response.questions)
      } else {
        const [replacement] = response.questions
        setDraftQuestions((prev) => prev.map((q) => (q.temp_id === question.temp_id ? replacement : q)))
      }
      setRegenerateDialog(null)
    } catch (err) {
      setError(getErrorMessage(err, 'Could not regenerate. Please try again.'))
    } finally {
      setRegenerating(false)
    }
  }

  async function handleSaveToQuiz() {
    setSaving(true)
    setError('')
    setSaveProgress(0)
    const remaining = [...draftQuestions]

    while (remaining.length > 0) {
      const draft = remaining[0]
      try {
        await createQuestion(quizId, {
          question_text: draft.question,
          option_a: draft.option_a,
          option_b: draft.option_b,
          option_c: draft.option_c,
          option_d: draft.option_d,
          correct_option: draft.correct_option,
          explanation: draft.explanation,
          marks: draft.marks,
          time_limit_seconds: draft.estimated_answer_time_seconds,
        })
        remaining.shift()
        setDraftQuestions((prev) => prev.filter((q) => q.temp_id !== draft.temp_id))
        setSaveProgress((prev) => prev + 1)
      } catch (err) {
        setError(
          getErrorMessage(err, `Could not save "${draft.question}". The rest were not saved either.`),
        )
        setSaving(false)
        return
      }
    }

    setSaving(false)
    navigate(`/admin/events/${eventId}/quizzes/${quizId}/edit`)
  }

  return (
    <div>
      <PageHeader
        eyebrow="AI Review"
        title="Review generated questions"
        description={generation.source_note}
        actions={
          <Button onClick={handleSaveToQuiz} disabled={saving || draftQuestions.length === 0}>
            {saving ? `Saving ${saveProgress}/${draftQuestions.length}…` : `Save ${draftQuestions.length} to quiz`}
          </Button>
        }
      />

      {generation.truncated && (
        <p className="mb-6 rounded-lg border border-amber-900 bg-amber-950/40 px-4 py-3 text-sm text-amber-300">
          The uploaded document was long — only the first portion was used for generation.
        </p>
      )}

      {error && (
        <p className="mb-6 rounded-lg border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</p>
      )}

      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-lg font-semibold text-white">
          Draft questions ({draftQuestions.length})
        </h2>
        <div className="flex gap-3">
          <Button variant="secondary" onClick={() => openEditor(null)} className="!px-3 !py-2 text-xs">
            + Add question
          </Button>
          <Button
            variant="secondary"
            onClick={() => setRegenerateDialog({ scope: 'all' })}
            disabled={draftQuestions.length === 0}
            className="!px-3 !py-2 text-xs"
          >
            Regenerate entire quiz
          </Button>
        </div>
      </div>

      {draftQuestions.length === 0 ? (
        <Card className="mb-6 text-center text-slate-400">
          All draft questions have been saved or removed.
        </Card>
      ) : (
        <div className="mb-6 space-y-2">
          {draftQuestions.map((question, index) => (
            <GeneratedQuestionCard
              key={question.temp_id}
              question={question}
              index={index}
              onEdit={openEditor}
              onDelete={handleDelete}
              onRegenerate={(q) => setRegenerateDialog({ scope: 'single', question: q })}
              regenerating={regenerating}
            />
          ))}
        </div>
      )}

      {editingQuestion !== null && (
        <Card>
          <h3 className="mb-4 font-semibold text-white">
            {editingQuestion === 'new' ? 'Add question' : 'Edit question'}
          </h3>
          <div className="grid gap-6 lg:grid-cols-2">
            <QuestionEditor
              initialQuestion={editingQuestion === 'new' ? null : toEditorShape(editingQuestion)}
              onSave={handleSaveEditor}
              onCancel={closeEditor}
              onDraftChange={handleDraftChange}
              saving={false}
            />
            <QuestionPreview question={previewDraft} />
          </div>
        </Card>
      )}

      {regenerateDialog && (
        <RegenerateDialog
          scope={regenerateDialog.scope}
          questionPreview={regenerateDialog.question?.question}
          onConfirm={() => runRegenerate(regenerateDialog)}
          onCancel={() => setRegenerateDialog(null)}
          loading={regenerating}
        />
      )}
    </div>
  )
}
