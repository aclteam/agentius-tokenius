import { notFound } from "next/navigation";
import { LeagueShell } from "@/app/components/league-shell";
import { ModelLink } from "@/app/components/model-link";
import { currentUser } from "@/lib/auth";
import { database, formatDate, now } from "@/lib/league";
import { matchupModels, type ModelIdentity } from "@/lib/models";
import { listModelFights, listModelRecords } from "@/lib/records";

export const dynamic = "force-dynamic";

export default async function ModelProfile({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const db = database();
  const model = await db.prepare("SELECT id,slug,name,description FROM models WHERE slug = ?")
    .bind(slug).first<ModelIdentity & { description: string | null }>();
  if (!model) notFound();

  const at = now();
  const [records, fights] = await Promise.all([listModelRecords(db, at, model.id), listModelFights(db, model.id, at)]);
  if (!fights.length && (await currentUser())?.role !== "admin") notFound();
  const totals = records.reduce((total, row) => ({
    wins: total.wins + row.wins, losses: total.losses + row.losses, draws: total.draws + row.draws,
  }), { wins: 0, losses: 0, draws: 0 });
  const completed = totals.wins + totals.losses + totals.draws;
  const stats = [
    ["Completed fights", completed], ["Wins", totals.wins], ["Losses", totals.losses], ["Draws", totals.draws],
    ["Win rate", completed ? `${Math.round(totals.wins / completed * 100)}%` : "—"],
  ] as const;

  return <LeagueShell title={model.name} label="Model profile">
    {model.description && <p className="page-subtitle" data-reveal>{model.description}</p>}
    <section className="league-panel" data-reveal aria-labelledby="model-record">
      <h2 id="model-record">League record</h2>
      <dl className="model-stats">
        {stats.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
      </dl>
      {records.length > 0 && <div className="league-table"><table>
        <thead><tr><th scope="col">Weight class</th><th scope="col">Wins</th><th scope="col">Losses</th><th scope="col">Draws</th></tr></thead>
        <tbody>{records.map(record => <tr key={record.weight_class}>
          <th scope="row">{record.weight_class}</th><td>{record.wins}</td><td>{record.losses}</td><td>{record.draws}</td>
        </tr>)}</tbody>
      </table></div>}
    </section>
    <section className="league-panel" aria-labelledby="model-history">
      <h2 id="model-history" data-reveal>Fight history</h2>
      {fights.length ? <ul className="league-list">{fights.map(fight => {
        const matchup = matchupModels(fight);
        const opponent = matchup.axis.id === model.id ? matchup.allies : matchup.axis;
        return <li className="model-fight" key={fight.id} data-reveal>
          <div>
            <p className="eyebrow">ATL {fight.card} · {fight.weight_class}</p>
            <h3><a className="text-link" href={`/fights/${fight.id}`}>{fight.title}</a></h3>
            <p>vs <ModelLink model={opponent}/> · <time dateTime={new Date(fight.starts_at * 1000).toISOString()}>{formatDate(fight.starts_at)}</time></p>
          </div>
          <div>
            <strong>{fight.outcome}</strong>
            {fight.remaining !== null && <p>{fight.remaining}% army value left · {fight.duration_s}s runtime</p>}
          </div>
        </li>;
      })}</ul> : <p data-reveal>No public fights yet.</p>}
    </section>
  </LeagueShell>;
}
