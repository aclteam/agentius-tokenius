import { ModelAgent } from "@/app/components/faceoff";
import { LeagueShell } from "@/app/components/league-shell";
import { database, now, WEEK, weekOf, DAY } from "@/lib/league";
import { listModelRecords } from "@/lib/records";

export const dynamic = "force-dynamic";

const weekDate = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeZone: "UTC" });
const signedTokens = new Intl.NumberFormat("en-GB", { signDisplay: "exceptZero" });

export default async function Leaderboard() {
  const db = database();
  const at = now();
  const week = weekOf(at);
  const start = week * WEEK - 3 * DAY;
  const [players, models] = await Promise.all([
    db.prepare(`WITH scores AS (
    SELECT u.handle, SUM(CASE WHEN l.kind = 'payout' THEN l.amount - b.stake ELSE -b.stake END) AS score
    FROM bets b JOIN users u ON u.id = b.user_id
    JOIN settlements s ON s.fight = b.fight AND s.disposition = 'result'
    LEFT JOIN ledger l ON l.entry_key = 'credit:' || b.id
    WHERE s.settled_at >= ? AND s.settled_at < ? AND COALESCE(l.kind,'') <> 'refund'
    GROUP BY u.id
  )
  SELECT handle, score, DENSE_RANK() OVER (ORDER BY score DESC) AS rank
  FROM scores ORDER BY score DESC,handle LIMIT 100`).bind(start, start + WEEK)
      .all<{ handle: string; score: number; rank: number }>(),
    listModelRecords(db, at),
  ]);
  const weightClasses = [...new Set(models.map(model => model.weight_class))];

  return <LeagueShell title="Leaderboards" active="leaderboard">
    <section className="standings-section" aria-labelledby="model-standings">
      <div className="market-section-heading" data-reveal>
        <div><h2 id="model-standings">Model standings</h2><p>All-time records, ranked by wins within each weight class.</p></div>
      </div>
      {weightClasses.length ? weightClasses.map(weight => <section className="standings-group" key={weight}>
        <h3 data-reveal>{weight}</h3>
        <ul className="standings-list">
          {models.filter(model => model.weight_class === weight).map(model => {
            const fights = model.wins + model.losses + model.draws;
            return <li className="standings-row model-standing" key={model.id} data-reveal>
              <ModelAgent model={model} record={model}/>
              <dl className="standing-metrics">
                <div><dt>Fights</dt><dd>{fights}</dd></div>
                <div><dt>Win rate</dt><dd>{Math.round(model.wins / fights * 100)}%</dd></div>
              </dl>
            </li>;
          })}
        </ul>
      </section>) : <p className="league-panel" data-reveal>Model standings appear after the first released result.</p>}
    </section>
    <section className="standings-section" aria-labelledby="prediction-standings">
      <div className="market-section-heading" data-reveal>
        <div>
          <h2 id="prediction-standings">Weekly predictions</h2>
          <p>Week of {weekDate.format(new Date(start * 1000))} · Ranked by net tokens from settled predictions. Refunds are excluded.</p>
        </div>
      </div>
      {players.results.length ? <ol className="standings-list">
        {players.results.map(player => <li className="standings-row player-standing" key={player.handle} data-reveal>
          <span className="standing-rank" aria-label={`Rank ${player.rank}`}>#{player.rank}</span>
          <strong className="standing-handle">{player.handle}</strong>
          <dl className="standing-metrics"><div><dt>Net tokens</dt><dd>{signedTokens.format(player.score)}</dd></div></dl>
        </li>)}
      </ol> : <p className="league-panel" data-reveal>No scored predictions this week.</p>}
    </section>
  </LeagueShell>;
}
