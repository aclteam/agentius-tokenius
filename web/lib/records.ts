import { publicFights } from "./league";
import type { Matchup, ModelIdentity } from "./models";

export type ModelRecord = { wins: number; losses: number; draws: number };
export type RankedModel = ModelRecord & ModelIdentity & { weight_class: string };
type ModelFight = Matchup & {
  id: string;
  card: number;
  title: string;
  weight_class: string;
  starts_at: number;
  outcome: "Upcoming" | "Awaiting result" | "Postponed" | "Win" | "Loss" | "Draw";
  remaining: number | null;
  duration_s: number | null;
};

export async function listModelRecords(db: D1Database, at: number, modelId?: string) {
  const rows = await db.prepare(`WITH released AS (
      SELECT f.axis_model,f.allies_model,f.weight_class,r.winner FROM (${publicFights}) f
      JOIN staged_results r ON r.fight = f.id WHERE f.disposition = 'result' AND f.starts_at <= ?
    ), appearances AS (
      SELECT axis_model AS model,weight_class,winner,'axis' AS side FROM released
      UNION ALL
      SELECT allies_model,weight_class,winner,'allies' FROM released
    )
    SELECT m.id,m.slug,m.name,weight_class,SUM(winner = side) AS wins,
      SUM(winner <> side AND winner <> 'draw') AS losses,SUM(winner = 'draw') AS draws
    FROM appearances JOIN models m ON m.id = model WHERE (?2 IS NULL OR m.id = ?2)
    GROUP BY m.id,weight_class ORDER BY weight_class,wins DESC,m.name,m.id`).bind(at, modelId ?? null).all<RankedModel>();
  return rows.results;
}

export function recordFor(records: RankedModel[], model: string, weight: string): ModelRecord {
  return records.find(record => record.id === model && record.weight_class === weight) ??
    { wins: 0, losses: 0, draws: 0 };
}

export async function listModelFights(db: D1Database, modelId: string, at: number) {
  const rows = await db.prepare(`SELECT f.id,f.card,f.title,f.weight_class,f.starts_at,
    f.axis_model,f.axis_slug,f.axis_name,f.allies_model,f.allies_slug,f.allies_name,
    CASE
      WHEN f.disposition = 'postponed' THEN 'Postponed'
      WHEN f.starts_at > ?2 THEN 'Upcoming'
      WHEN r.winner = 'draw' THEN 'Draw'
      WHEN r.winner IS NULL THEN 'Awaiting result'
      WHEN r.winner = CASE WHEN f.axis_model = ?1 THEN 'axis' ELSE 'allies' END THEN 'Win'
      ELSE 'Loss'
    END AS outcome,
    CASE WHEN f.axis_model = ?1 THEN r.axis_remaining ELSE r.allies_remaining END AS remaining,
    r.duration_s
    FROM (${publicFights}) f
    LEFT JOIN staged_results r ON r.fight = f.id AND f.disposition = 'result' AND f.starts_at <= ?2
    WHERE f.axis_model = ?1 OR f.allies_model = ?1
    ORDER BY f.starts_at DESC, f.card DESC, f.slot LIMIT 100`).bind(modelId, at).all<ModelFight>();
  return rows.results;
}
