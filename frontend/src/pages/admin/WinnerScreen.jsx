import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import Button from '../../components/ui/Button'
import FullPageLoader from '../../components/ui/FullPageLoader'
import { getSession } from '../../services/sessionsApi'
import { announceWinner, getLeaderboard } from '../../services/leaderboardApi'
import { getErrorMessage } from '../../services/apiClient'

const CONFETTI_COLORS = ['#38bdf8', '#f472b6', '#facc15', '#4ade80', '#a78bfa']

/** Pure CSS confetti — no external libraries, images, or audio. A handful of
 * colored divs falling + spinning via a keyframe animation. */
function Confetti() {
  const pieces = useMemo(
    () =>
      Array.from({ length: 60 }, (_, i) => ({
        id: i,
        left: Math.random() * 100,
        delay: Math.random() * 2,
        duration: 3 + Math.random() * 2,
        color: CONFETTI_COLORS[i % CONFETTI_COLORS.length],
      })),
    [],
  )

  return (
    <div className="pointer-events-none fixed inset-0 overflow-hidden">
      <style>{`
        @keyframes confetti-fall {
          0% { transform: translateY(-10vh) rotate(0deg); opacity: 1; }
          100% { transform: translateY(110vh) rotate(720deg); opacity: 0.85; }
        }
      `}</style>
      {pieces.map((p) => (
        <span
          key={p.id}
          className="absolute top-0 h-3 w-2 rounded-sm"
          style={{
            left: `${p.left}%`,
            backgroundColor: p.color,
            animation: `confetti-fall ${p.duration}s linear ${p.delay}s infinite`,
          }}
        />
      ))}
    </div>
  )
}

const PODIUM_STYLES = [
  'order-2 h-56 border-brand-400 bg-brand-500/10',
  'order-1 h-44 border-slate-700 bg-slate-900/60',
  'order-3 h-36 border-amber-700/40 bg-amber-900/10',
]

export default function WinnerScreen() {
  const { eventId, sessionId } = useParams()
  const [session, setSession] = useState(null)
  const [topThree, setTopThree] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [announcing, setAnnouncing] = useState(false)

  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const [freshSession, leaderboard] = await Promise.all([getSession(sessionId), getLeaderboard(sessionId)])
        if (cancelled) return
        setSession(freshSession)
        setTopThree(leaderboard.entries.slice(0, 3))
      } catch (err) {
        if (!cancelled) setError(getErrorMessage(err, 'Could not load the winner screen.'))
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => {
      cancelled = true
    }
  }, [sessionId])

  async function handleAnnounce() {
    setAnnouncing(true)
    setError('')
    try {
      const result = await announceWinner(sessionId)
      setTopThree(result.top_three)
      setSession((prev) => (prev ? { ...prev, winner_announced: true } : prev))
    } catch (err) {
      setError(getErrorMessage(err, 'Could not announce the winner — is the quiz completed?'))
    } finally {
      setAnnouncing(false)
    }
  }

  if (loading) {
    return <FullPageLoader label="Loading winner screen…" />
  }

  const winner = topThree[0]

  return (
    <div className="relative min-h-screen overflow-hidden bg-slate-950 px-10 py-12 text-center text-slate-100">
      {session?.winner_announced && <Confetti />}

      <div className="mb-8 flex items-center justify-between">
        <span className="text-sm font-semibold uppercase tracking-wider text-brand-400">{session?.quiz_title}</span>
        <Button as={Link} to={`/admin/events/${eventId}/sessions/${sessionId}/leaderboard`} variant="secondary">
          Back to leaderboard
        </Button>
      </div>

      {error && (
        <p className="mb-6 rounded-lg border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">{error}</p>
      )}

      {topThree.length === 0 ? (
        <p className="py-24 text-xl text-slate-500">No teams have scored yet.</p>
      ) : (
        <>
          <h1 className="mb-2 text-2xl font-semibold text-slate-300">🏆 Winner</h1>
          <h2 className="mb-10 text-5xl font-extrabold text-white">{winner.team_name}</h2>

          <div className="mx-auto mb-12 flex max-w-3xl items-end justify-center gap-6">
            {topThree.map((entry, index) => (
              <div
                key={entry.team_id}
                className={`flex w-48 flex-col items-center justify-end rounded-t-2xl border-2 px-4 py-6 ${PODIUM_STYLES[index]}`}
              >
                <span className="text-3xl font-bold text-white">#{entry.rank}</span>
                <span className="mt-2 font-semibold text-slate-100">{entry.team_name}</span>
                <span className="mt-1 text-2xl font-bold text-brand-300">{entry.total_score}</span>
                <span className="mt-1 text-xs text-slate-400">
                  {entry.correct_answers} correct · {entry.average_response_time_ms} ms avg
                </span>
              </div>
            ))}
          </div>

          {!session?.winner_announced && (
            <Button disabled={announcing} onClick={handleAnnounce} className="mx-auto">
              {announcing ? 'Announcing…' : 'Announce winners'}
            </Button>
          )}
        </>
      )}
    </div>
  )
}
