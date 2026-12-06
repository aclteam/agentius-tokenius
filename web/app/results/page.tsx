import { Faceoff } from "@/app/components/faceoff";
import { LeagueShell } from "@/app/components/league-shell";
import { database, now, publicFights } from "@/lib/league";
import type { MarketWinner } from "@/lib/market";
import { listModelRecords } from "@/lib/records";

export const dynamic = "force-dynamic";

export default async function Results() {
  const db = database();
  const at = now();
  const [fights, models] = await Promise.all([
    db.prepare(`SELECT f.id,f.title,f.card,f.axis_model,f.allies_model,f.weight_class,r.winner FROM (${publicFights}) f
      JOIN staged_results r ON r.fight = f.id WHERE f.disposition = 'result' AND f.starts_at <= ?
      ORDER BY f.starts_at DESC,f.slot LIMIT 100`).bind(at)
      .all<{ id: string; title: string; card: number; axis_model: string; allies_model: string; weight_class: string; winner: MarketWinner }>(),
    listModelRecords(db, at),
  ]);
  return <LeagueShell title="Results & benchmark" active="results">
    <section className="league-panel">
      <h2>Model records</h2>
      {models.length ? <div className="league-table"><table>
        <thead><tr><th scope="col">Model</th><th scope="col">Weight class</th><th scope="col">Wins</th><th scope="col">Losses</th><th scope="col">Draws</th></tr></thead>
        <tbody>{models.map(row => <tr key={`${row.model}/${row.weight_class}`}>
          <th scope="row">{row.model}</th><td>{row.weight_class}</td><td>{row.wins}</td><td>{row.losses}</td><td>{row.draws}</td>
        </tr>)}</tbody>
      </table></div> : <p>Model records appear after the first official result.</p>}
    </section>
    <section className="league-panel">
      <h2>Fight results</h2>
      {fights.results.length ? <div className="event-list">{fights.results.map(f => <article className="event-row" key={f.id}>
        <div className="event-meta"><p className="eyebrow">ATL {f.card}</p><h3>{f.title}</h3></div>
        <Faceoff matchup={f} records={models} winner={f.winner}/>
        <a className="button button-secondary event-link" href={`/fights/${f.id}`}>View result <span aria-hidden="true">↗</span></a>
      </article>)}</div> : <p>No official results have been released.</p>}
    </section>
  </LeagueShell>;
}
