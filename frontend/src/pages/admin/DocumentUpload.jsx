import { useState } from 'react'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import { generateFromDocument, generateMixed } from '../../services/aiApi'
import { getErrorMessage } from '../../services/apiClient'

const ACCEPTED_TYPES = '.pdf,.docx,.txt'
const DIFFICULTIES = ['mixed', 'easy', 'medium', 'hard']
const QUESTION_TYPES = [
  { value: 'mcq', label: 'Multiple Choice (4 options)' },
  { value: 'true_false', label: 'True / False' },
]

/**
 * Method 2 (Document Based) and Method 3 (Mixed Mode) share this same form —
 * `mode` picks which endpoint gets called and whether the topic field shows.
 * Self-contained: calls the API itself and reports the result up via
 * `onGenerated`/`onError`, matching TopicQuizForm's contract.
 */
export default function DocumentUpload({ mode = 'document', onGenerated, onError }) {
  const [file, setFile] = useState(null)
  const [topic, setTopic] = useState('')
  const [questionCount, setQuestionCount] = useState(5)
  const [difficulty, setDifficulty] = useState('mixed')
  const [questionType, setQuestionType] = useState('mcq')
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState('')

  function handleFileChange(event) {
    const selected = event.target.files?.[0]
    setError('')
    if (selected && !/\.(pdf|docx|txt)$/i.test(selected.name)) {
      setError('Only PDF, DOCX or TXT files are supported.')
      return
    }
    setFile(selected ?? null)
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (!file) return
    setGenerating(true)
    setError('')
    onError?.('')
    try {
      const params = { question_count: Number(questionCount), difficulty, question_type: questionType }
      const response =
        mode === 'mixed' ? await generateMixed(file, { topic, ...params }) : await generateFromDocument(file, params)
      onGenerated(response, { method: mode, topic: mode === 'mixed' ? topic : undefined, difficulty, question_type: questionType })
    } catch (err) {
      const message = getErrorMessage(err, 'Could not process this document. Try a different file or use manual creation.')
      setError(message)
      onError?.(message)
    } finally {
      setGenerating(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <label
        htmlFor="document"
        className="flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed border-slate-700 px-6 py-10 text-center transition hover:border-brand-400"
      >
        <span className="text-sm font-medium text-slate-200">
          {file ? file.name : 'Click to choose a PDF, DOCX or TXT file'}
        </span>
        <span className="text-xs text-slate-500">Max 15 MB</span>
        <input id="document" type="file" accept={ACCEPTED_TYPES} className="hidden" onChange={handleFileChange} />
      </label>

      {mode === 'mixed' && (
        <div>
          <label htmlFor="doc-upload-topic" className="mb-1.5 block text-xs font-medium text-slate-400">
            Topic <span className="text-slate-500">(fills gaps the document doesn't cover)</span>
          </label>
          <input
            id="doc-upload-topic"
            className="input-field"
            placeholder="Cell Biology"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            required
            minLength={2}
          />
        </div>
      )}

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label htmlFor="doc-upload-count" className="mb-1.5 block text-xs font-medium text-slate-400">Number of questions</label>
          <input
            id="doc-upload-count"
            type="number"
            min="1"
            max="20"
            className="input-field"
            value={questionCount}
            onChange={(e) => setQuestionCount(e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="doc-upload-difficulty" className="mb-1.5 block text-xs font-medium text-slate-400">Difficulty</label>
          <select id="doc-upload-difficulty" className="input-field" value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
            {DIFFICULTIES.map((d) => (
              <option key={d} value={d}>
                {d[0].toUpperCase() + d.slice(1)}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div>
        <label htmlFor="doc-upload-type" className="mb-1.5 block text-xs font-medium text-slate-400">Question type</label>
        <select id="doc-upload-type" className="input-field" value={questionType} onChange={(e) => setQuestionType(e.target.value)}>
          {QUESTION_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <p className="rounded-lg border border-red-900 bg-red-950/50 px-3 py-2 text-sm text-red-300">{error}</p>
      )}

      <Button
        type="submit"
        disabled={!file || generating || (mode === 'mixed' && topic.trim().length < 2)}
        className="w-full"
      >
        {generating ? 'Processing…' : 'Upload & generate'}
      </Button>
      {generating && <LoadingSpinner label="Extracting text and generating questions…" />}
    </form>
  )
}
