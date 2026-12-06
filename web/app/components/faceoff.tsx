import type { MarketWinner } from "@/lib/market";
import { recordFor, type ModelRecord, type RankedModel } from "@/lib/records";

type Matchup = { axis_model: string; allies_model: string; weight_class: string };

function Agent({ name, side, record, won }: { name: string; side: "axis" | "allies"; record: ModelRecord; won: boolean }) {
  const words = name.split(/[\s/_-]+/u).filter(Boolean);
  const initial = (words.at(-1) ?? name).slice(0, 2).toUpperCase();
  const { wins, losses, draws } = record;

  return <div className={`agent agent-${side}`}>
    <span className={`agent-avatar${won ? " agent-avatar-winner" : ""}`}>
      <span className="agent-silhouette" aria-hidden="true"/><span className="agent-initial" aria-hidden="true">{initial}</span>
      {won && <span className="agent-win-mark" role="img" aria-label={`${name} won`}>✓</span>}
    </span>
    <div className="agent-info">
      <strong className="agent-name">{name}</strong>
      <span className="agent-record" aria-label={`Win-loss-draw record ${wins}-${losses}-${draws}`}>
        <span>{wins}–{losses}–{draws}</span><abbr title="Wins, losses, draws">W–L–D</abbr>
      </span>
    </div>
  </div>;
}

export function Faceoff({ matchup, records, winner, large = false }: {
  matchup: Matchup;
  records: RankedModel[];
  winner?: MarketWinner | null;
  large?: boolean;
}) {
  const { axis_model, allies_model, weight_class } = matchup;
  return <div className={`faceoff${large ? " faceoff-large" : ""}`}>
    <Agent name={axis_model} side="axis" record={recordFor(records, axis_model, weight_class)} won={winner === "axis"}/>
    {winner === "draw" ? <span className="faceoff-draw">Draw</span> : <span className="faceoff-vs" aria-label="versus">VS</span>}
    <Agent name={allies_model} side="allies" record={recordFor(records, allies_model, weight_class)} won={winner === "allies"}/>
  </div>;
}
