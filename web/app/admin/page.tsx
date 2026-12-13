import { notFound } from "next/navigation";
import { LeagueShell, Status } from "@/app/components/league-shell";
import { ModelLink } from "@/app/components/model-link";
import { currentUser } from "@/lib/auth";
import { database, formatDate } from "@/lib/league";
import { fightModelColumns, fightModelJoins, matchupModels, type Matchup } from "@/lib/models";

export const dynamic = "force-dynamic";

type Card = { number: number; starts_at: number; published: number };
type Fight = Matchup & { id: string; card: number; slot: number; title: string; approved_at: number | null; scenario: string;
  map_key: string; disposition: string | null; destination: number | null };
type Incident = { fight: string; title: string; code: string; opened_at: number; error: string | null };

export default async function Admin({ searchParams }: { searchParams: Promise<{ message?: string }> }) {
  if ((await currentUser())?.role !== "admin") notFound();
  const { message } = await searchParams;
  const db = database();
  const [cards, fights, incidents] = await Promise.all([
    db.prepare("SELECT * FROM cards ORDER BY starts_at DESC").all<Card>(),
    db.prepare(`SELECT f.*,${fightModelColumns},s.disposition,n.card AS destination FROM fights f ${fightModelJoins}
      LEFT JOIN settlements s ON s.fight = f.id LEFT JOIN fights n ON n.rescheduled_from = f.id
      ORDER BY f.card DESC,f.slot`).all<Fight>(),
    db.prepare(`SELECT i.*,f.title,j.error FROM incidents i JOIN fights f ON f.id = i.fight
      LEFT JOIN jobs j ON j.fight = i.fight AND i.code = j.phase || '-failed'
      ORDER BY i.opened_at DESC LIMIT 100`).all<Incident>(),
  ]);
  return <LeagueShell title="League administration">
    <Status message={message}/>
    <section className="league-panel" data-reveal>
      <h2>Create draft card</h2>
      <form className="league-form" action="/api/admin" method="post">
        <label>ATL number<input name="card" type="number" min="1" max="999999999" required /></label>
        <label>Premiere (UTC)<input name="starts" type="datetime-local" required /></label>
        <button className="button button-primary" name="action" value="card">Create card</button>
      </form>
    </section>
    {cards.results.map(card => <section key={card.number} className="league-panel" data-reveal>
      <h2>ATL {card.number}</h2>
      <p>{formatDate(card.starts_at)} · {card.published ? "Published" : "Draft"}</p>
      <ul className="league-list">{fights.results.filter(fight => fight.card === card.number).map(fight => <li key={fight.id}>
        <strong>{fight.slot === 0 ? "Headline" : "Prelim"} · {fight.title}</strong>
        <p><ModelLink model={matchupModels(fight).axis}/> vs <ModelLink model={matchupModels(fight).allies}/> · {fight.disposition ??
          (fight.approved_at ? "Approved" : "Awaiting sign-off")}{fight.destination && ` · Moved to ATL ${fight.destination}`}</p>
        <details><summary>Review scenario</summary>
          <p>Map preview object <code>{fight.map_key}</code></p>
          <img className="fight-map" src={`/api/admin/map?id=${fight.id}`} alt={`Map preview for ${fight.title}`}/>
          <pre>{JSON.stringify(JSON.parse(fight.scenario), null, 2)}</pre>
        </details>
        {!fight.disposition && <form className="league-form" action="/api/admin" method="post">
          <input type="hidden" name="card" value={card.number}/><input type="hidden" name="fight" value={fight.id}/>
          {!fight.approved_at && <><label className="league-checkbox"><input type="checkbox" name="confirm" value="yes"/>
            I reviewed the map and both evaluator-balanced armies.</label>
            <button className="button button-primary" name="action" value="approve">Sign off scenario</button></>}
          {card.published === 1 && <button className="button button-secondary" name="action" value="postpone">Postpone and refund</button>}
        </form>}
      </li>)}</ul>
      {card.published === 0 && <>
        <details><summary>Add fight</summary>
          <form className="league-form" action="/api/admin" method="post">
            <input type="hidden" name="card" value={card.number}/>
            <label>Slot<select name="slot"><option value="0">Headline</option><option value="1">Prelim 1</option>
              <option value="2">Prelim 2</option><option value="3">Prelim 3</option></select></label>
            <label>Title<input name="title" required /></label>
            <label>Axis model ID<input name="axis" required /></label>
            <label>Allies model ID<input name="allies" required /></label>
            <label>Weight class<select name="weight"><option>lightweight</option><option>frontier</option></select></label>
            <label>Scenario v1 JSON<textarea name="scenario" rows={8} required /></label>
            <button className="button button-secondary" name="action" value="fight">Add fight</button>
          </form>
        </details>
        <form action="/api/admin" method="post"><input type="hidden" name="card" value={card.number}/>
          <button className="button button-primary" name="action" value="publish">Publish card</button></form>
      </>}
    </section>)}
    <section className="league-panel" data-reveal><h2>Operations incidents</h2>
      {incidents.results.length ? <ul className="league-list">{incidents.results.map(incident =>
        <li key={`${incident.fight}/${incident.code}`}>
          <strong>{incident.title} · {incident.code}</strong><p>{formatDate(incident.opened_at)}</p>
          {incident.error && <p>{incident.error}</p>}
        </li>)}</ul> : <p>No incidents recorded.</p>}
    </section>
  </LeagueShell>;
}
