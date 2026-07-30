import { useState } from 'react'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import { generateFromTopic } from '../../services/aiApi'
import { getErrorMessage } from '../../services/apiClient'

const DIFFICULTIES = ['mixed', 'easy', 'medium', 'hard']
const QUESTION_TYPES = [
  { value: 'mcq', label: 'Multiple Choice (4 options)' },
  { value: 'true_false', label: 'True / False' },
]

/** Method 1 — Topic Based Quiz. Self-contained: calls the API itself and
 * reports the result up via `onGenerated`/`onError`. */
export default function TopicQuizForm({ onGenerated, onError }) {
  const [topic, setTopic] = useState('')
  const [questionCount, setQuestionCount] = useState(5)
  const [difficulty, setDifficulty] = useState('mixed')
  const [questionType, setQuestionType] = useState('mcq')
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(e) {
    e.preventDefault()
    setGenerating(true)
    setError('')
    onError?.('')
    try {
      const response = await generateFromTopic({
        topic,
        question_count: Number(questionCount),
        difficulty,
        question_type: questionType,
      })
      onGenerated(response, { method: 'topic', topic, difficulty, question_type: questionType })
    } catch (err) {
      const message = getErrorMessage(err, 'Could not generate questions. Please try again.')
      setError(message)
      onError?.(message)
    } finally {
      setGenerating(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div>
        <label htmlFor="topic-quiz-topic" className="mb-1.5 block text-xs font-medium text-slate-400">Topic</label>
        <input
          id="topic-quiz-topic"
          className="input-field"
          placeholder="World Capitals, Data Structures, 90s Bollywood…"
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
          required
          minLength={2}
        />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label htmlFor="topic-quiz-count" className="mb-1.5 block text-xs font-medium text-slate-400">Number of questions</label>
          <input
            id="topic-quiz-count"
            type="number"
            min="1"
            max="20"
            className="input-field"
            value={questionCount}
            onChange={(e) => setQuestionCount(e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="topic-quiz-difficulty" className="mb-1.5 block text-xs font-medium text-slate-400">Difficulty</label>
          <select id="topic-quiz-difficulty" className="input-field" value={difficulty} onChange={(e) => setDifficulty(e.target.value)}>
            {DIFFICULTIES.map((d) => (
              <option key={d} value={d}>
                {d[0].toUpperCase() + d.slice(1)}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div>
        <label htmlFor="topic-quiz-type" className="mb-1.5 block text-xs font-medium text-slate-400">Question type</label>
        <select id="topic-quiz-type" className="input-field" value={questionType} onChange={(e) => setQuestionType(e.target.value)}>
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

      <Button type="submit" disabled={generating || topic.trim().length < 2} className="w-full">
        {generating ? 'Generating…' : 'Generate with Gemini'}
      </Button>
      {generating && <LoadingSpinner label="Gemini is drafting your questions…" />}
    </form>
  )
}
