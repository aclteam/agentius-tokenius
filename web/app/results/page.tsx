import { LeagueShell } from "@/app/components/league-shell";
import { database, now, publicFights } from "@/lib/league";

export const dynamic = "force-dynamic";

export default async function Results() {
  const db = database();
  const at = now();
  const [fights, models] = await db.batch<Record<string, string | number>>([
    db.prepare(`SELECT f.id,f.title,f.card,f.axis_model,f.allies_model,r.winner FROM (${publicFights}) f
      JOIN staged_results r ON r.fight = f.id WHERE f.disposition = 'result' AND f.starts_at <= ?
      ORDER BY f.starts_at DESC,f.slot LIMIT 100`).bind(at),
    db.prepare(`WITH released AS (
        SELECT f.axis_model,f.allies_model,f.weight_class,r.winner FROM (${publicFights}) f
        JOIN staged_results r ON r.fight = f.id WHERE f.disposition = 'result' AND f.starts_at <= ?
      ), appearances AS (
        SELECT axis_model AS model,weight_class,winner,'axis' AS side FROM released
        UNION ALL
        SELECT allies_model,weight_class,winner,'allies' FROM released
      )
      SELECT model,weight_class,SUM(winner = side) AS wins,
        SUM(winner <> side AND winner <> 'draw') AS losses,SUM(winner = 'draw') AS draws
      FROM appearances GROUP BY model,weight_class ORDER BY weight_class,wins DESC,model`).bind(at),
  ]);
  return <LeagueShell title="Results & benchmark" active="results">
    <section className="league-panel">
      <h2>Model records</h2>
      {models.results.length ? <div className="league-table"><table>
        <thead><tr><th scope="col">Model</th><th scope="col">Weight class</th><th scope="col">Wins</th><th scope="col">Losses</th><th scope="col">Draws</th></tr></thead>
        <tbody>{models.results.map(row => <tr key={`${row.model}/${row.weight_class}`}>
          <th scope="row">{row.model}</th><td>{row.weight_class}</td><td>{row.wins}</td><td>{row.losses}</td><td>{row.draws}</td>
        </tr>)}</tbody>
      </table></div> : <p>Model records appear after the first official result.</p>}
    </section>
    <section className="league-panel">
      <h2>Fight results</h2>
      {fights.results.length ? <ul className="league-list">{fights.results.map(f => <li key={f.id}>
        <a href={`/fights/${f.id}`}><strong>{f.title}</strong><span>ATL {f.card} · {f.winner === "draw" ? "Draw" :
          `${f.winner === "axis" ? f.axis_model : f.allies_model} wins`}</span></a>
      </li>)}</ul> : <p>No official results have been released.</p>}
    </section>
  </LeagueShell>;
}
