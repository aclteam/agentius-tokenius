import { recordFor, type ModelRecord, type RankedModel } from "@/lib/records";

type Matchup = { axis_model: string; allies_model: string; weight_class: string };

function Agent({ name, side, record }: { name: string; side: "axis" | "allies"; record: ModelRecord }) {
  const words = name.split(/[\s/_-]+/u).filter(Boolean);
  const initial = (words.at(-1) ?? name).slice(0, 2).toUpperCase();
  const { wins, losses, draws } = record;

  return <div className={`agent agent-${side}`}>
    <span className="agent-avatar" aria-hidden="true">
      <span className="agent-silhouette"/><span className="agent-initial">{initial}</span>
    </span>
    <div className="agent-info">
      <strong className="agent-name">{name}</strong>
      <span className="agent-record" aria-label={`Win-loss-draw record ${wins}-${losses}-${draws}`}>
        <span>{wins}–{losses}–{draws}</span><abbr title="Wins, losses, draws">W–L–D</abbr>
      </span>
    </div>
  </div>;
}

export function Faceoff({ matchup, records, large = false }: {
  matchup: Matchup;
  records: RankedModel[];
  large?: boolean;
}) {
  const { axis_model, allies_model, weight_class } = matchup;
  return <div className={`faceoff${large ? " faceoff-large" : ""}`}>
    <Agent name={axis_model} side="axis" record={recordFor(records, axis_model, weight_class)}/>
    <span className="faceoff-vs" aria-label="versus">VS</span>
    <Agent name={allies_model} side="allies" record={recordFor(records, allies_model, weight_class)}/>
  </div>;
}
