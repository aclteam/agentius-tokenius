import { formatDate } from "@/lib/league";
import { formatVolume, marketOutcome, marketStatus, percentage, type Market } from "@/lib/market";
import type { RankedModel } from "@/lib/records";
import { Faceoff } from "./faceoff";

export function MarketBadge({ status }: { status: string }) {
  return <span className={`market-badge ${status.toLowerCase()}`}><i aria-hidden="true"/>{status}</span>;
}

export function FightRow({ market, at, records, showCard = true }: {
  market: Market; at: number; records: RankedModel[]; showCard?: boolean;
}) {
  const share = percentage(market.axis_tokens, market.volume);
  const outcome = marketOutcome(market);
  return <article className="fight-row">
    <div className="fight-row-meta">
      <span className="eyebrow">{showCard && `ATL ${market.card} / `}{market.slot === 0 ? "Main event" : "Prelim"}</span>
      <h3><a className="fight-row-link" href={`/fights/${market.id}`}>{market.title}</a></h3>
      <p>{market.weight_class} <span aria-hidden="true">·</span> {formatDate(market.starts_at).split(",")[0]}</p>
    </div>
    <Faceoff matchup={market} records={records}/>
    <div className="row-market">
      <div className="row-market-label"><span>Audience stakes</span><MarketBadge status={marketStatus(market, at)}/></div>
      {share === null ? <p>No predictions yet</p> : <div aria-label={`${market.axis_model} ${share} percent, ${market.allies_model} ${100 - share} percent`}>
        <div className="row-percentages" aria-hidden="true"><strong>{share}%</strong><strong>{100 - share}%</strong></div>
        <div className="pool-meter" aria-hidden="true"><span style={{ width: `${share}%` }}/></div>
      </div>}
      <div className="row-market-foot">{outcome ? <strong>{outcome}</strong> : <span>{formatVolume(market.volume)} tokens staked</span>}
        <span aria-hidden="true">↗</span>
      </div>
    </div>
  </article>;
}
