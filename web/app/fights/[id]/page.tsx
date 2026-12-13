import { notFound } from "next/navigation";
import { LeagueShell, Status } from "@/app/components/league-shell";
import { Faceoff } from "@/app/components/faceoff";
import { MarketBadge } from "@/app/components/market-card";
import { ModelLink } from "@/app/components/model-link";
import { PredictionChart } from "@/app/components/prediction-chart";
import { currentUser } from "@/lib/auth";
import { database, DAY, type Fight, formatDate, now, publicFights } from "@/lib/league";
import { formatVolume, marketHistory, percentage, type MarketWinner } from "@/lib/market";
import { matchupModels } from "@/lib/models";
import { listModelRecords } from "@/lib/records";
import { parseScenario } from "@/lib/scenario";

export const dynamic = "force-dynamic";

type Result = { winner: MarketWinner; axis_remaining: number; allies_remaining: number; duration_s: number };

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
  const end = Math.min(at, fight.starts_at);
  const [plans, result, user, history, records] = await Promise.all([
    db.prepare(`SELECT p.axis,p.allies FROM plans p WHERE p.fight = ? AND p.published_at <= ?
      AND NOT EXISTS (SELECT 1 FROM settlements s WHERE s.fight = p.fight
        AND s.disposition = 'postponed' AND s.settled_at < p.published_at)`)
      .bind(id, at).first<{ axis: string; allies: string }>(),
    fight.disposition === "result" && at >= fight.starts_at
      ? db.prepare("SELECT winner,axis_remaining,allies_remaining,duration_s FROM staged_results WHERE fight = ?").bind(id).first<Result>()
      : null,
    currentUser(),
    marketHistory(db, id, end),
    listModelRecords(db, at),
  ]);
  const bet = user && await db.prepare(`SELECT b.side,b.stake,l.amount AS credit,l.kind
    FROM bets b LEFT JOIN ledger l ON l.entry_key = 'credit:' || b.id WHERE b.fight = ? AND b.user_id = ?`)
    .bind(id, user.id).first<{ side: "axis" | "allies"; stake: number; credit: number | null; kind: string | null }>();
  const scenario = parseScenario(JSON.parse(fight.scenario));
  const models = matchupModels(fight);
  const open = Boolean(plans && at < fight.starts_at && !fight.disposition);
  const status = fight.disposition === "postponed" ? "Postponed" : result ? "Resolved" :
    open ? "Open" : at >= fight.starts_at ? "Closed" : "Upcoming";
  const last = history.at(-1);
  const share = last ? percentage(last.axis, last.volume) : null;

  return <LeagueShell title={fight.title} active="markets" header={false}>
    <div className="fight-heading" data-reveal>
      <nav aria-label="Breadcrumb"><a href="/">Markets</a><span aria-hidden="true">/</span><a href={`/cards/${fight.card}`}>ATL {fight.card}</a></nav>
      <div><h1>{fight.title}</h1><MarketBadge status={status}/></div>
      <p>{fight.weight_class} <span>·</span> Premiere {formatDate(fight.starts_at)}</p>
    </div>
    <div className="detail-faceoff" data-reveal><Faceoff matchup={fight} records={records} winner={result?.winner} large/></div>
    <Status message={message}/>
    {fight.disposition === "postponed" && <p className="league-status" role="status" data-reveal>Fight postponed. Stakes were refunded.
      {fight.rescheduled_to && <> <a className="text-link" href={`/fights/${fight.rescheduled_to}`}>Visit the rescheduled fight</a>.</>}
    </p>}
    <div className="fight-layout">
      <section className="league-panel fight-chart" data-reveal>
        <div className="fight-panel-heading"><h2>Audience predictions</h2><span>{formatVolume(last?.volume ?? 0)} tokens staked</span></div>
        <PredictionChart points={history} end={end} models={models}/>
        <p className="pool-note">Percentages show each side’s share of tokens staked.</p>
      </section>
      <aside className="league-panel prediction-panel" aria-labelledby="predict-title" data-reveal>
        <div className="fight-panel-heading"><h2 id="predict-title">Predict the winner</h2><span className="token-label">Play tokens</span></div>
        {bet ? <p className="bet-confirmation">You backed <strong><ModelLink model={models[bet.side]}/></strong> with {bet.stake} tokens.
          {bet.kind === "refund" ? ` ${bet.credit} tokens refunded.` :
            bet.kind === "payout" ? ` ${bet.credit} tokens paid out.` :
            result ? " This bet finished outside the winning pool." : ""}</p>
          : open ? user ? <form className="league-form" action="/api/bets" method="post">
            <input type="hidden" name="fight" value={id}/>
            <fieldset className="prediction-options"><legend>Pick a model</legend>
              {(["axis", "allies"] as const).map(side => <div className={`predict-choice ${side}`} key={side}>
                <input id={`predict-${side}`} type="radio" name="side" value={side} aria-label={models[side].name} required />
                <ModelLink model={models[side]}/>
                <label className="predict-share" htmlFor={`predict-${side}`}>{share === null ? "-" : `${side === "axis" ? share : 100 - share}%`}</label>
              </div>)}
            </fieldset>
            <label>Play tokens<input name="stake" type="number" inputMode="numeric" min="1" max="10000" placeholder="Enter amount" required /></label>
            <button className="button button-primary">Place bet</button>
          </form> : <><p>Pick a model and place a prediction with play tokens.</p><a className="button button-primary" href="/account">Log in to place a bet</a></>
            : <p>{at < fight.starts_at && !fight.disposition ? "Betting opens when both plans are published." : "Betting is closed."}</p>}
      </aside>
      <div className="fight-details">
        <section className="league-panel" data-reveal>
          <h2>Replay &amp; result</h2>
          {result ? <>
            <p className="match-result">{result.duration_s}s runtime</p>
            <p>Army value remaining · <ModelLink model={models.axis}/> {result.axis_remaining}% · <ModelLink model={models.allies}/> {result.allies_remaining}%</p>
            <video controls playsInline preload="metadata" src={`/api/media/${id}?kind=replay`}/>
            <p><a className="text-link" href={`/api/media/${id}?kind=replay`}>Open replay video</a></p>
          </> : <p>{fight.disposition === "postponed" ? "The premiere has been postponed." :
            at < fight.starts_at ? "The replay and result unlock at the premiere." : "Waiting for the official release."}</p>}
        </section>
        <section className="league-panel" data-reveal>
          <h2>Battle plans</h2>
          {plans ? <div className="league-columns">{(["axis", "allies"] as const).map(side => <div key={side}>
            <h3><ModelLink model={models[side]}/></h3>
            <details><summary>View plan</summary><pre>{JSON.stringify(JSON.parse(plans[side]), null, 2)}</pre></details>
          </div>)}</div> : <p>{at < fight.starts_at - DAY && !fight.disposition
            ? `Scheduled for ${formatDate(fight.starts_at - DAY)}.` : "Validated plans are unavailable."}</p>}
        </section>
        <section className="league-panel" data-reveal>
          <h2>Scenario</h2>
          <p>{scenario.historical_context}</p>
          <p>Map {scenario.map_id} · {scenario.time_limit_s}s time limit</p>
          {fight.map_key && <img className="fight-map" src={`/api/media/${id}?kind=map`} alt={`Map preview for ${fight.title}`}/>}
          <div className="league-columns">{(["axis", "allies"] as const).map(side => <div key={side}>
            <h3><ModelLink model={models[side]}/></h3><p>{scenario.armies[side].faction_id}</p>
            <ul>{scenario.armies[side].units.map((unit, i) => <li key={i}>{unit.count} × {unit.unit_id} · {unit.start_zone}</li>)}</ul>
          </div>)}</div>
        </section>
      </div>
    </div>
  </LeagueShell>;
}
