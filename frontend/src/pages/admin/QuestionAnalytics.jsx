import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import BarChart from '../../components/charts/BarChart'
import { getQuestionReport } from '../../services/reportsApi'
import { getErrorMessage } from '../../services/apiClient'
import { DIFFICULTY_STYLES } from '../../constants/difficulty'

export default function QuestionAnalytics() {
  const { eventId, questionId } = useParams()
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    getQuestionReport(eventId, questionId)
      .then((data) => !cancelled && setReport(data))
      .catch((err) => !cancelled && setError(getErrorMessage(err, 'Could not load this question report.')))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [eventId, questionId])

  if (loading) return <LoadingSpinner label="Loading question analytics…" />
  if (error) return <Card className="border-red-900 text-center text-red-300">{error}</Card>

  const distributionData = Object.entries(report.option_distribution)
    .filter(([, count]) => count > 0 || true)
    .map(([letter, count]) => ({ label: `Option ${letter}`, value: count }))

  const outcomeData = [
    { label: 'Correct', value: report.correct_count, colorClass: 'bg-emerald-400' },
    { label: 'Wrong', value: report.wrong_count, colorClass: 'bg-red-400' },
    { label: 'Unanswered', value: report.unanswered_count, colorClass: 'bg-slate-500' },
  ]

  return (
    <div>
      <PageHeader
        eyebrow="Question Analytics"
        title={report.question_text}
        actions={
          <>
            <span className={`rounded-full px-3 py-1.5 text-xs font-medium ${DIFFICULTY_STYLES[report.difficulty_estimation]}`}>
              {report.difficulty_estimation}
            </span>
            <Button as={Link} to={`/admin/events/${eventId}/analytics`} variant="secondary" className="!px-4 !py-2 text-xs">
              ← Back to analytics
            </Button>
          </>
        }
      />

      <div className="mb-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Card className="text-center">
          <p className="text-2xl font-bold text-emerald-400">{report.correct_count}</p>
          <p className="text-xs text-slate-500">Correct</p>
        </Card>
        <Card className="text-center">
          <p className="text-2xl font-bold text-red-400">{report.wrong_count}</p>
          <p className="text-xs text-slate-500">Wrong</p>
        </Card>
        <Card className="text-center">
          <p className="text-2xl font-bold text-slate-400">{report.unanswered_count}</p>
          <p className="text-xs text-slate-500">Unanswered</p>
        </Card>
        <Card className="text-center">
          <p className="text-2xl font-bold text-white">{report.average_response_time_ms} ms</p>
          <p className="text-xs text-slate-500">Avg response time</p>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h3 className="mb-4 font-semibold text-white">Option distribution</h3>
          <BarChart data={distributionData} />
        </Card>
        <Card>
          <h3 className="mb-4 font-semibold text-white">Correct vs Wrong vs Unanswered</h3>
          <BarChart data={outcomeData} />
        </Card>
      </div>
    </div>
  )
}
