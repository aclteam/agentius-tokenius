import type { MarketWinner } from "@/lib/market";
import { matchupModels, type Matchup, type ModelIdentity } from "@/lib/models";
import { recordFor, type ModelRecord, type RankedModel } from "@/lib/records";
import { ModelLink } from "./model-link";

// Keyed on the "vendor/model" id; other models keep the generic silhouette.
const logos = [["anthropic/claude", "claude"], ["google/gemini", "gemini"], ["mistralai/", "mistral"]] as const;

export function ModelAgent({ model, side, record, won }: {
  model: ModelIdentity;
  side?: "axis" | "allies";
  record: ModelRecord;
  won?: boolean;
}) {
  const { name } = model;
  const words = name.split(/[\s/_-]+/u).filter(Boolean);
  const initial = (words.at(-1) ?? name).slice(0, 2).toUpperCase();
  const { wins, losses, draws } = record;
  const logo = logos.find(([prefix]) => model.id.startsWith(prefix))?.[1];

  return <div className={side ? `agent agent-${side}` : "agent"}>
    <span className={`agent-avatar${won ? " agent-avatar-winner" : ""}`}>
      {logo ? <img className="agent-logo" src={`/brand/models/${logo}.svg`} alt=""/> : <>
        <span className="agent-silhouette" aria-hidden="true"/><span className="agent-initial" aria-hidden="true">{initial}</span>
      </>}
      {won && <span className="agent-win-mark" role="img" aria-label={`${name} won`}>✓</span>}
    </span>
    <div className="agent-info">
      <ModelLink className="agent-name" model={model}/>
      <span className="agent-record" aria-label={`Win-loss-draw record ${wins}-${losses}-${draws}`}>
        <span>{wins}–{losses}–{draws}</span><abbr title="Wins, losses, draws">W–L–D</abbr>
      </span>
    </div>
  </div>;
}

export function Faceoff({ matchup, records, winner, large = false }: {
  matchup: Matchup & { weight_class: string };
  records: RankedModel[];
  winner?: MarketWinner | null;
  large?: boolean;
}) {
  const { axis, allies } = matchupModels(matchup);
  return <div className={`faceoff${large ? " faceoff-large" : ""}`}>
    <ModelAgent model={axis} side="axis" record={recordFor(records, axis.id, matchup.weight_class)} won={winner === "axis"}/>
    {winner === "draw" ? <span className="faceoff-draw">Draw</span> : <span className="faceoff-vs" aria-label="versus">VS</span>}
    <ModelAgent model={allies} side="allies" record={recordFor(records, allies.id, matchup.weight_class)} won={winner === "allies"}/>
  </div>;
}
