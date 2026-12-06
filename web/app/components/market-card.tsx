import { formatDate } from "@/lib/league";
import { formatVolume, marketOutcome, marketStatus, percentage, type Market } from "@/lib/market";

export function MarketBadge({ status }: { status: string }) {
  return <span className={`market-badge ${status.toLowerCase()}`}><i aria-hidden="true"/>{status}</span>;
}

export function MarketCard({ market, at }: { market: Market; at: number }) {
  const share = percentage(market.axis_tokens, market.volume);
  const outcome = marketOutcome(market);
  return <article className="market-card">
    <div className="market-card-top">
      <span className="market-card-kicker">ATL {market.card} <i/> {market.slot === 0 ? "Main event" : "Prelim"}</span>
      <MarketBadge status={marketStatus(market, at)}/>
    </div>
    <h3><a className="market-card-title" href={`/fights/${market.id}`}>{market.title}</a></h3>
    {outcome && <div className="market-outcome"><span>Final result</span><strong>{outcome}</strong></div>}
    <div className="market-outcomes">
      <div><span><i className="axis-dot"/>{market.axis_model}</span><strong>{share === null ? "—" : `${share}%`}</strong></div>
      <div><span><i className="allies-dot"/>{market.allies_model}</span><strong>{share === null ? "—" : `${100 - share}%`}</strong></div>
      {share !== null && <div className="pool-meter" aria-hidden="true"><span style={{ width: `${share}%` }}/></div>}
    </div>
    <div className="market-card-foot"><span>{formatVolume(market.volume)} tokens staked</span><time dateTime={new Date(market.starts_at * 1000).toISOString()}>{formatDate(market.starts_at).split(",")[0]}</time></div>
  </article>;
}
