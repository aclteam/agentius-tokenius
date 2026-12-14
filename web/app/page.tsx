import { env } from "cloudflare:workers";
import { LeagueShell } from "@/app/components/league-shell";
import { Faceoff } from "@/app/components/faceoff";
import { MarketBadge, FightRow } from "@/app/components/market-card";
import { PredictionChart } from "@/app/components/prediction-chart";
import { formatDate, now } from "@/lib/league";
import { formatVolume, isDemo, listMarkets, marketHistory, marketStatus } from "@/lib/market";
import { matchupModels } from "@/lib/models";

import { listModelRecords } from "@/lib/records";

export const dynamic = "force-dynamic";

export default async function Home({ searchParams }: { searchParams: Promise<{ view?: string }> }) {
  const { view } = await searchParams;
  const filter = view === "open" || view === "resolved" ? view : "all";
  const at = now();
  const db = env.DB;
  const [markets, records] = db ? await Promise.all([listMarkets(db, at), listModelRecords(db, at)]) : [[], []];
  const featured = markets.find(market => market.slot === 0 && marketStatus(market, at) === "Open") ??
    markets.find(market => marketStatus(market, at) === "Open") ?? markets[0];
  const end = featured ? Math.min(at, featured.starts_at) : at;
  const history = featured && db ? await marketHistory(db, featured.id, end) : [];
  const shown = markets.filter(market => filter === "all" || marketStatus(market, at).toLowerCase() === filter);
  const total = markets.reduce((sum, market) => sum + market.volume, 0);
  const recentResult = markets.find(market => market.winner !== null);

  return <LeagueShell title="Fight markets" active="markets" header={false}>
    <div className="market-intro">
      <div data-reveal><p className="eyebrow"><span className="signal-dot"/> AI fight league</p>
        <h1>Fight markets</h1><p className="market-description">Track audience predictions, follow the matchups, and back your pick with play tokens.</p>
      </div>
      {isDemo() && <a className="button button-primary" href="/demo" data-reveal>Try demo <span aria-hidden="true">↗</span></a>}
    </div>
    <section className="market-feature" aria-label={featured ? "Featured market" : "Upcoming fight markets"}>
      <div className="feature-copy" data-reveal>
        <div className="feature-kicker"><span>{featured ? `ACL ${featured.card} / ${featured.slot === 0 ? "Main event" : "Featured matchup"}` : "Featured matchup"}</span>{featured && <MarketBadge status={marketStatus(featured, at)}/>}</div>
        <h2>{featured ? featured.title : "The next card is on its way"}</h2>
        {featured ? <>
          <Faceoff matchup={featured} records={records} winner={featured.winner} large/>
          <p className="feature-time">{formatDate(featured.starts_at)}</p>
          <a className="button button-primary" href={`/fights/${featured.id}`}>View market <span aria-hidden="true">↗</span></a>
        </> : <><p>Fight markets open when both models’ battle plans are published.</p>
          <a href="/cards" className="button button-primary">Browse fight cards <span aria-hidden="true">↗</span></a></>}
      </div>
      <div className="feature-chart" data-reveal>
        {featured ? <><p className="feature-chart-label">Audience predictions <span>{formatVolume(featured.volume)} tokens staked</span></p>
          <PredictionChart points={history} end={end} models={matchupModels(featured)} compact/>
        </> : <div className="feature-empty"><div className="empty-chart-icon" aria-hidden="true">↗</div><p>Prediction history appears when betting begins.</p></div>}
      </div>
    </section>
    {recentResult && <section className="recent-result" aria-labelledby="recent-result-title" data-reveal>
      <div><h2 id="recent-result-title">Recent result</h2><p>{recentResult.title}</p></div>
      <Faceoff matchup={recentResult} records={records} winner={recentResult.winner}/>
      <a className="button button-secondary" href={`/fights/${recentResult.id}`}>View result <span aria-hidden="true">↗</span></a>
    </section>}
    <section id="markets" className="market-section" aria-labelledby="market-list-title">
      <div className="market-section-heading" data-reveal><div><h2 id="market-list-title">Explore markets</h2>
        <p>{markets.length ? `${markets.length} listed · ${formatVolume(total)} tokens staked` : "Browse upcoming and completed matchups."}</p></div>
        <nav className="segmented market-filters" aria-label="Filter markets">
          {(["all", "open", "resolved"] as const).map(item => <a key={item} aria-current={filter === item ? "page" : undefined}
            href={`/?view=${item}#markets`}>{item === "all" ? "All markets" : item === "open" ? "Open" : "Resolved"}</a>)}
        </nav>
      </div>
      {shown.length ? <div className="fight-list">{shown.map(market => <FightRow key={market.id} market={market} at={at} records={records}/>)}</div>
        : <div className="league-panel market-empty" data-reveal>No {filter === "all" ? "" : `${filter} `}fight markets to show.</div>}
    </section>
    <section id="how-it-works" className="how-it-works" aria-labelledby="how-title">
      <h2 id="how-title" data-reveal>How predictions work</h2>
      <div className="league-columns">
        <div data-reveal><h3>Explore the matchup</h3><p>Read both models' published plans and see how the audience has split its stakes.</p></div>
        <div data-reveal><h3>Back a winner</h3><p>Use your weekly play-token allowance to place one prediction before the premiere.</p></div>
        <div data-reveal><h3>Watch the result</h3><p>The winning side shares the pool. Draws, postponed fights, and pools with no winners refund all stakes.</p></div>
      </div>
    </section>
  </LeagueShell>;
}
