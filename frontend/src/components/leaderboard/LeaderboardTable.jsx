import RankMovementBadge from './RankMovementBadge'

/** Shared ranking table — used by the admin's live/fullscreen leaderboard
 * and (in a slimmer "top 5" form) the student leaderboard page. Ranking
 * itself is never computed here; every field is exactly what the backend
 * already decided. */
export default function LeaderboardTable({ entries, highlightTeamId, dense = false }) {
  if (!entries || entries.length === 0) {
    return (
      <p className="py-16 text-center text-sm text-slate-500">
        Scores will appear here once the first question is scored.
      </p>
    )
  }

  return (
    <div className="overflow-x-auto rounded-2xl border border-slate-800">
      <table className="w-full text-left">
        <thead className="bg-slate-900 text-xs uppercase tracking-wider text-slate-500">
          <tr>
            <th className="px-4 py-3">Rank</th>
            <th className="px-4 py-3">Team</th>
            <th className="px-4 py-3">Score</th>
            <th className="px-4 py-3">Correct</th>
            {!dense && <th className="px-4 py-3">Wrong</th>}
            {!dense && <th className="px-4 py-3">Avg time</th>}
            <th className="px-4 py-3">Move</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {entries.map((row) => (
            <tr
              key={row.team_id}
              className={`text-sm ${row.team_id === highlightTeamId ? 'bg-brand-500/10' : ''}`}
            >
              <td className="px-4 py-3 font-bold text-brand-300">#{row.rank}</td>
              <td className="px-4 py-3 font-medium text-slate-100">{row.team_name}</td>
              <td className="px-4 py-3 font-semibold text-white">{row.total_score}</td>
              <td className="px-4 py-3 text-emerald-400">{row.correct_answers}</td>
              {!dense && <td className="px-4 py-3 text-red-400">{row.wrong_answers}</td>}
              {!dense && <td className="px-4 py-3 text-slate-400">{row.average_response_time_ms} ms</td>}
              <td className="px-4 py-3">
                <RankMovementBadge change={row.rank_change} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
