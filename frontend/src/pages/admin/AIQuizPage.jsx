import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'

import TopicQuizForm from './TopicQuizForm'
import DocumentUpload from './DocumentUpload'

const METHODS = [
  { id: 'topic', label: 'Topic Based', description: 'Generate from a topic you type in.' },
  { id: 'document', label: 'Document Based', description: 'Generate only from an uploaded file.' },
  { id: 'mixed', label: 'Mixed Mode', description: 'Document first, topic fills the gaps.' },
]

export default function AIQuizPage() {
  const { eventId, quizId } = useParams()
  const navigate = useNavigate()
  const [method, setMethod] = useState('topic')

  function handleGenerated(response, context) {
    navigate(`/admin/events/${eventId}/quizzes/${quizId}/generate/review`, {
      state: { generation: response, context },
    })
  }

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader
        eyebrow="AI Quiz Generation"
        title="Generate questions with Gemini"
        description="Nothing is saved until you review and approve each question."
      />

      <div className="mb-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
        {METHODS.map((m) => (
          <button
            key={m.id}
            type="button"
            aria-pressed={method === m.id}
            onClick={() => setMethod(m.id)}
            className={`card-surface text-left transition ${
              method === m.id ? 'border-brand-400 ring-2 ring-brand-500/30' : 'hover:border-slate-600'
            }`}
          >
            <h3 className="font-semibold text-white">{m.label}</h3>
            <p className="mt-1 text-xs text-slate-400">{m.description}</p>
          </button>
        ))}
      </div>

      <Card>
        {method === 'topic' && <TopicQuizForm onGenerated={handleGenerated} />}
        {method === 'document' && <DocumentUpload mode="document" onGenerated={handleGenerated} />}
        {method === 'mixed' && <DocumentUpload mode="mixed" onGenerated={handleGenerated} />}
      </Card>
    </div>
  )
}
