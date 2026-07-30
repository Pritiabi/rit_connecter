import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import BarChart from '../../components/charts/BarChart'
import { getTeamReport } from '../../services/reportsApi'
import { getErrorMessage } from '../../services/apiClient'

export default function TeamReport() {
  const { eventId, teamId } = useParams()
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    getTeamReport(eventId, teamId)
      .then((data) => !cancelled && setReport(data))
      .catch((err) => !cancelled && setError(getErrorMessage(err, 'Could not load this team report.')))
      .finally(() => !cancelled && setLoading(false))
    return () => {
      cancelled = true
    }
  }, [eventId, teamId])

  if (loading) return <LoadingSpinner label="Loading team report…" />
  if (error) return <Card className="border-red-900 text-center text-red-300">{error}</Card>

  const responseTimeData = report.questions
    .filter((q) => q.response_time_ms !== null)
    .map((q, index) => ({ label: `Q${index + 1}`, value: q.response_time_ms }))

  return (
    <div>
      <PageHeader
        eyebrow="Team Report"
        title={report.team_name}
        actions={
          <Button as={Link} to={`/admin/events/${eventId}/analytics`} variant="secondary" className="!px-4 !py-2 text-xs">
            ← Back to analytics
          </Button>
        }
      />

      <div className="mb-6 grid grid-cols-2 gap-4 sm:grid-cols-5">
        <Card className="text-center">
          <p className="text-2xl font-bold text-brand-300">#{report.final_rank ?? '—'}</p>
          <p className="text-xs text-slate-500">Final rank</p>
        </Card>
        <Card className="text-center">
          <p className="text-2xl font-bold text-white">{report.total_score}</p>
          <p className="text-xs text-slate-500">Total score</p>
        </Card>
        <Card className="text-center">
          <p className="text-2xl font-bold text-emerald-400">{report.correct_answers}</p>
          <p className="text-xs text-slate-500">Correct</p>
        </Card>
        <Card className="text-center">
          <p className="text-2xl font-bold text-red-400">{report.wrong_answers}</p>
          <p className="text-xs text-slate-500">Wrong</p>
        </Card>
        <Card className="text-center">
          <p className="text-2xl font-bold text-slate-400">{report.unanswered_questions}</p>
          <p className="text-xs text-slate-500">Unanswered</p>
        </Card>
      </div>

      <Card className="mb-6">
        <h3 className="mb-4 font-semibold text-white">Response times</h3>
        <BarChart data={responseTimeData} valueFormatter={(v) => `${v} ms`} emptyMessage="No answers submitted." />
      </Card>

      <Card>
        <h3 className="mb-4 font-semibold text-white">Question-by-question</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase tracking-wider text-slate-500">
              <tr>
                <th className="px-3 py-2">#</th>
                <th className="px-3 py-2">Question</th>
                <th className="px-3 py-2">Picked</th>
                <th className="px-3 py-2">Correct</th>
                <th className="px-3 py-2">Result</th>
                <th className="px-3 py-2">Score</th>
                <th className="px-3 py-2">Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {report.questions.map((q, index) => (
                <tr key={q.question_id}>
                  <td className="px-3 py-2 text-slate-500">{index + 1}</td>
                  <td className="px-3 py-2 text-slate-200">{q.question_text}</td>
                  <td className="px-3 py-2">{q.selected_option ?? '—'}</td>
                  <td className="px-3 py-2 text-emerald-400">{q.correct_option}</td>
                  <td className="px-3 py-2">
                    {q.is_correct === null ? (
                      <span className="text-slate-500">Unanswered</span>
                    ) : q.is_correct ? (
                      <span className="text-emerald-400">Correct</span>
                    ) : (
                      <span className="text-red-400">Wrong</span>
                    )}
                  </td>
                  <td className="px-3 py-2 font-medium text-white">{q.final_score}</td>
                  <td className="px-3 py-2 text-slate-400">{q.response_time_ms !== null ? `${q.response_time_ms} ms` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
