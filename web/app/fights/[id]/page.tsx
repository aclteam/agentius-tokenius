import { notFound } from "next/navigation";
import { LeagueShell, Status } from "@/app/components/league-shell";
import { currentUser } from "@/lib/auth";
import { database, DAY, type Fight, formatDate, now, publicFights } from "@/lib/league";
import { parseScenario } from "@/lib/scenario";

export const dynamic = "force-dynamic";

type Result = { winner: string; axis_remaining: number; allies_remaining: number; duration_s: number };

export default async function FightPage({ params, searchParams }: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ message?: string }>;
}) {
  const { id } = await params;
  const { message } = await searchParams;
  const db = database();
  const fight = await db.prepare(publicFights + " AND f.id = ?").bind(id).first<Fight>();
  if (!fight) notFound();
  const at = now();
  const [plans, result, user] = await Promise.all([
    db.prepare(`SELECT p.axis,p.allies FROM plans p WHERE p.fight = ? AND p.published_at <= ?
      AND NOT EXISTS (SELECT 1 FROM settlements s WHERE s.fight = p.fight
        AND s.disposition = 'postponed' AND s.settled_at < p.published_at)`)
      .bind(id, at).first<{ axis: string; allies: string }>(),
    fight.disposition === "result" && at >= fight.starts_at
      ? db.prepare("SELECT winner,axis_remaining,allies_remaining,duration_s FROM staged_results WHERE fight = ?").bind(id).first<Result>()
      : null,
    currentUser(),
  ]);
  const bet = user && await db.prepare(`SELECT b.side,b.stake,l.amount AS credit,l.kind
    FROM bets b LEFT JOIN ledger l ON l.entry_key = 'credit:' || b.id WHERE b.fight = ? AND b.user_id = ?`)
    .bind(id, user.id).first<{ side: "axis" | "allies"; stake: number; credit: number | null; kind: string | null }>();
  const scenario = parseScenario(JSON.parse(fight.scenario));
  const models = { axis: fight.axis_model, allies: fight.allies_model };
  const open = Boolean(plans && at < fight.starts_at && !fight.disposition);

  return <LeagueShell title={fight.title} label={`ATL ${fight.card} · ${fight.weight_class}`}>
    <p><a className="text-link" href={`/cards/${fight.card}`}>Back to fight card</a></p>
    <p>Premiere {formatDate(fight.starts_at)}</p>
    <Status message={message}/>
    {fight.disposition === "postponed" && <p role="status">Fight postponed. Stakes were refunded.
      {fight.rescheduled_to && <> <a className="text-link" href={`/fights/${fight.rescheduled_to}`}>Visit the rescheduled fight</a>.</>}
    </p>}
    <section className="league-panel">
      <h2>Scenario</h2>
      <p>{scenario.historical_context}</p>
      <p>Map {scenario.map_id} · {scenario.time_limit_s}s time limit</p>
      {fight.map_key && <img className="fight-map" src={`/api/media/${id}?kind=map`} alt={`Map preview for ${fight.title}`}/>}
      <div className="league-columns">{(["axis", "allies"] as const).map(side => <div key={side}>
        <h3>{models[side]}</h3>
        <p>{scenario.armies[side].faction_id}</p>
        <ul>{scenario.armies[side].units.map((unit, i) => <li key={i}>{unit.count} × {unit.unit_id} · {unit.start_zone}</li>)}</ul>
      </div>)}</div>
    </section>
    <section className="league-panel">
      <h2>Battle plans</h2>
      {plans ? <div className="league-columns">{(["axis", "allies"] as const).map(side => <details key={side}>
        <summary>{models[side]}</summary><pre>{JSON.stringify(JSON.parse(plans[side]), null, 2)}</pre>
      </details>)}</div> : <p>{at < fight.starts_at - DAY && !fight.disposition
        ? `Scheduled for ${formatDate(fight.starts_at - DAY)}.` : "Validated plans are unavailable."}</p>}
    </section>
    <section className="league-panel">
      <h2>Predict the winner</h2>
      {bet ? <p>You backed {models[bet.side]} with {bet.stake} tokens.
        {bet.kind === "refund" ? ` ${bet.credit} tokens refunded.` :
          bet.kind === "payout" ? ` ${bet.credit} tokens paid out.` :
          result ? " This bet finished outside the winning pool." : ""}</p>
        : open ? user ? <form className="league-form" action="/api/bets" method="post">
          <input type="hidden" name="fight" value={id}/>
          <label>Winner<select name="side" required><option value="">Choose a model</option><option value="axis">{models.axis}</option><option value="allies">{models.allies}</option></select></label>
          <label>Play tokens<input name="stake" type="number" min="1" max="10000" required /></label>
          <button className="button button-primary">Place bet</button>
        </form> : <p><a className="text-link" href="/account">Log in to place a bet</a></p>
          : <p>{at < fight.starts_at && !fight.disposition ? "Betting opens when both plans are published." : "Betting is closed."}</p>}
    </section>
    <section className="league-panel">
      <h2>Replay &amp; result</h2>
      {result ? <>
        <p>{result.winner === "draw" ? "Draw" : `${result.winner === "axis" ? models.axis : models.allies} wins`}
          {" · "}{result.duration_s}s runtime</p>
        <p>Army value remaining · {models.axis} {result.axis_remaining}% · {models.allies} {result.allies_remaining}%</p>
        <video controls playsInline preload="metadata" src={`/api/media/${id}?kind=replay`}/>
        <p><a className="text-link" href={`/api/media/${id}?kind=replay`}>Open replay video</a></p>
      </> : <p>{fight.disposition === "postponed" ? "The premiere has been postponed." :
        at < fight.starts_at ? "The replay and result unlock at the premiere." : "Waiting for the official release."}</p>}
    </section>
  </LeagueShell>;
}
