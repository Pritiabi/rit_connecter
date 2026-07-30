import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import PageHeader from '../../components/ui/PageHeader'
import Card from '../../components/ui/Card'
import Button from '../../components/ui/Button'
import LoadingSpinner from '../../components/ui/LoadingSpinner'
import BarChart from '../../components/charts/BarChart'
import { getEventAnalytics } from '../../services/reportsApi'
import { getSession } from '../../services/sessionsApi'
import { getLeaderboard } from '../../services/leaderboardApi'
import { listQuizQuestions } from '../../services/questionsApi'
import { getErrorMessage } from '../../services/apiClient'

export default function AnalyticsDashboard() {
  const { eventId } = useParams()

  const [analytics, setAnalytics] = useState(null)
  const [teams, setTeams] = useState([])
  const [questions, setQuestions] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const analyticsData = await getEventAnalytics(eventId)
        if (cancelled) return
        setAnalytics(analyticsData)

        const [session, board] = await Promise.all([
          getSession(analyticsData.session_id),
          getLeaderboard(analyticsData.session_id),
        ])
        if (cancelled) return
        setTeams(board.entries)

        const quizQuestions = await listQuizQuestions(session.quiz_id)
        if (!cancelled) setQuestions(quizQuestions)
      } catch (err) {
        if (!cancelled) setError(getErrorMessage(err, 'Could not load analytics for this event.'))
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => {
      cancelled = true
    }
  }, [eventId])

  if (loading) return <LoadingSpinner label="Loading analytics…" />
  if (error) return <Card className="border-red-900 text-center text-red-300">{error}</Card>

  const correctWrongData = [
    { label: 'Correct', value: analytics.correct_percentage, colorClass: 'bg-emerald-400' },
    { label: 'Wrong', value: analytics.wrong_percentage, colorClass: 'bg-red-400' },
    { label: 'Unanswered', value: analytics.unanswered_percentage, colorClass: 'bg-slate-500' },
  ]

  const teamScoreData = teams.map((t) => ({ label: t.team_name, value: t.total_score }))

  return (
    <div>
      <PageHeader
        eyebrow="Analytics"
        title={analytics.quiz_title}
        actions={
          <Button as={Link} to={`/admin/events/${eventId}/export`} className="!px-4 !py-2 text-xs">
            Export report
          </Button>
        }
      />

      <div className="mb-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Card className="text-center">
          <p className="text-2xl font-bold text-white">{analytics.total_teams}</p>
          <p className="text-xs text-slate-500">Teams</p>
        </Card>
        <Card className="text-center">
          <p className="text-2xl font-bold text-white">{analytics.total_questions}</p>
          <p className="text-xs text-slate-500">Questions</p>
        </Card>
        <Card className="text-center">
          <p className="text-2xl font-bold text-white">{analytics.average_response_time_ms} ms</p>
          <p className="text-xs text-slate-500">Avg response time</p>
        </Card>
        <Card className="text-center">
          <p className="text-2xl font-bold text-white">{analytics.correct_percentage}%</p>
          <p className="text-xs text-slate-500">Correct rate</p>
        </Card>
      </div>

      <div className="mb-6 grid gap-6 lg:grid-cols-2">
        <Card>
          <h3 className="mb-4 font-semibold text-white">Correct vs Wrong vs Unanswered</h3>
          <BarChart data={correctWrongData} valueFormatter={(v) => `${v}%`} />
        </Card>
        <Card>
          <h3 className="mb-4 font-semibold text-white">Team Scores</h3>
          <BarChart data={teamScoreData} />
        </Card>
      </div>

      <div className="mb-6 grid gap-6 sm:grid-cols-2">
        <Card>
          <h3 className="mb-2 text-sm font-semibold text-slate-300">Speed</h3>
          <p className="text-sm text-slate-400">
            Fastest: <span className="font-medium text-emerald-400">{analytics.fastest_team?.team_name ?? '—'}</span>
            {analytics.fastest_team && ` (${analytics.fastest_team.average_response_time_ms} ms avg)`}
          </p>
          <p className="mt-1 text-sm text-slate-400">
            Slowest: <span className="font-medium text-amber-400">{analytics.slowest_team?.team_name ?? '—'}</span>
            {analytics.slowest_team && ` (${analytics.slowest_team.average_response_time_ms} ms avg)`}
          </p>
        </Card>
        <Card>
          <h3 className="mb-2 text-sm font-semibold text-slate-300">Question difficulty</h3>
          <p className="text-sm text-slate-400">
            Highest scoring: <span className="font-medium text-emerald-400">{analytics.highest_scoring_question?.question_text ?? '—'}</span>
          </p>
          <p className="mt-1 text-sm text-slate-400">
            Lowest scoring: <span className="font-medium text-amber-400">{analytics.lowest_scoring_question?.question_text ?? '—'}</span>
          </p>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h3 className="mb-4 font-semibold text-white">Teams</h3>
          <ul className="max-h-80 space-y-2 overflow-y-auto">
            {teams.map((t) => (
              <li key={t.team_id}>
                <Link
                  to={`/admin/events/${eventId}/teams/${t.team_id}`}
                  className="flex items-center justify-between rounded-lg border border-slate-800 px-4 py-2.5 text-sm hover:border-brand-500/50"
                >
                  <span className="text-slate-200">
                    #{t.rank} {t.team_name}
                  </span>
                  <span className="font-semibold text-white">{t.total_score}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <h3 className="mb-4 font-semibold text-white">Questions</h3>
          <ul className="max-h-80 space-y-2 overflow-y-auto">
            {questions.map((q, index) => (
              <li key={q.id}>
                <Link
                  to={`/admin/events/${eventId}/questions/${q.id}`}
                  className="flex items-center justify-between rounded-lg border border-slate-800 px-4 py-2.5 text-sm hover:border-brand-500/50"
                >
                  <span className="text-slate-200">
                    Q{index + 1}. {q.question_text.length > 50 ? q.question_text.slice(0, 47) + '…' : q.question_text}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  )
}
