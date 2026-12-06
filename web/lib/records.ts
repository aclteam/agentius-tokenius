import { publicFights } from "./league";

export type ModelRecord = { wins: number; losses: number; draws: number };
export type RankedModel = ModelRecord & { model: string; weight_class: string };

export async function listModelRecords(db: D1Database, at: number) {
  const rows = await db.prepare(`WITH released AS (
      SELECT f.axis_model,f.allies_model,f.weight_class,r.winner FROM (${publicFights}) f
      JOIN staged_results r ON r.fight = f.id WHERE f.disposition = 'result' AND f.starts_at <= ?
    ), appearances AS (
      SELECT axis_model AS model,weight_class,winner,'axis' AS side FROM released
      UNION ALL
      SELECT allies_model,weight_class,winner,'allies' FROM released
    )
    SELECT model,weight_class,SUM(winner = side) AS wins,
      SUM(winner <> side AND winner <> 'draw') AS losses,SUM(winner = 'draw') AS draws
    FROM appearances GROUP BY model,weight_class ORDER BY weight_class,wins DESC,model`).bind(at).all<RankedModel>();
  return rows.results;
}

export function recordFor(records: RankedModel[], model: string, weight: string): ModelRecord {
  return records.find(record => record.model === model && record.weight_class === weight) ??
    { wins: 0, losses: 0, draws: 0 };
}
