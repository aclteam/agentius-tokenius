import { LeagueShell } from "@/app/components/league-shell";
import { database, formatDate, now, WEEK, weekOf, DAY } from "@/lib/league";

export const dynamic = "force-dynamic";

export default async function Leaderboard() {
  const week = weekOf(now());
  const start = week * WEEK - 3 * DAY;
  const rows = await database().prepare(`WITH scores AS (
    SELECT u.handle, SUM(CASE WHEN l.kind = 'payout' THEN l.amount - b.stake ELSE -b.stake END) AS score
    FROM bets b JOIN users u ON u.id = b.user_id
    JOIN settlements s ON s.fight = b.fight AND s.disposition = 'result'
    LEFT JOIN ledger l ON l.entry_key = 'credit:' || b.id
    WHERE s.settled_at >= ? AND s.settled_at < ? AND COALESCE(l.kind,'') <> 'refund'
    GROUP BY u.id
  )
  SELECT handle, score, DENSE_RANK() OVER (ORDER BY score DESC) AS rank
  FROM scores ORDER BY score DESC,handle LIMIT 100`).bind(start, start + WEEK)
    .all<{ handle: string; score: number; rank: number }>();

  return <LeagueShell title="Prediction leaderboard" active="leaderboard" label={`Week of ${formatDate(start)}`}>
    <p>Ranked by net tokens from predictions settled this week. Refunded bets leave the score unchanged.</p>
    {rows.results.length ? <div className="league-table"><table>
      <thead><tr><th scope="col">Rank</th><th scope="col">Handle</th><th scope="col">Net tokens</th></tr></thead>
      <tbody>{rows.results.map(row => <tr key={row.handle}><td>{row.rank}</td><th scope="row">{row.handle}</th><td>{row.score}</td></tr>)}</tbody>
    </table></div> : <p>No scored predictions this week.</p>}
  </LeagueShell>;
}
