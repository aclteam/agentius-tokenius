import { Faceoff } from "@/app/components/faceoff";
import { LeagueShell } from "@/app/components/league-shell";
import { ModelLink } from "@/app/components/model-link";
import { database, now, publicFights } from "@/lib/league";
import type { MarketWinner } from "@/lib/market";
import type { Matchup } from "@/lib/models";
import { listModelRecords } from "@/lib/records";

export const dynamic = "force-dynamic";

export default async function Results() {
  const db = database();
  const at = now();
  const [fights, models] = await Promise.all([
    db.prepare(`SELECT f.id,f.title,f.card,f.axis_model,f.axis_slug,f.axis_name,
      f.allies_model,f.allies_slug,f.allies_name,f.weight_class,r.winner FROM (${publicFights}) f
      JOIN staged_results r ON r.fight = f.id WHERE f.disposition = 'result' AND f.starts_at <= ?
      ORDER BY f.starts_at DESC,f.slot LIMIT 100`).bind(at)
      .all<Matchup & { id: string; title: string; card: number; weight_class: string; winner: MarketWinner }>(),
    listModelRecords(db, at),
  ]);
  return <LeagueShell title="Results & benchmark" active="results">
    <section className="league-panel">
      <h2 data-reveal>Model records</h2>
      {models.length ? <div className="league-table" data-reveal><table>
        <thead><tr><th scope="col">Model</th><th scope="col">Weight class</th><th scope="col">Wins</th><th scope="col">Losses</th><th scope="col">Draws</th></tr></thead>
        <tbody>{models.map(row => <tr key={`${row.id}/${row.weight_class}`}>
          <th scope="row"><ModelLink model={row}/></th><td>{row.weight_class}</td><td>{row.wins}</td><td>{row.losses}</td><td>{row.draws}</td>
        </tr>)}</tbody>
      </table></div> : <p data-reveal>Model records appear after the first official result.</p>}
    </section>
    <section className="league-panel">
      <h2 data-reveal>Fight results</h2>
      {fights.results.length ? <div className="event-list">{fights.results.map(f => <article className="event-row" key={f.id} data-reveal>
        <div className="event-meta"><p className="eyebrow">ATL {f.card}</p><h3>{f.title}</h3></div>
        <Faceoff matchup={f} records={models} winner={f.winner}/>
        <a className="button button-secondary event-link" href={`/fights/${f.id}`}>View result <span aria-hidden="true">↗</span></a>
      </article>)}</div> : <p data-reveal>No official results have been released.</p>}
    </section>
  </LeagueShell>;
}
