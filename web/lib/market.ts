import { env } from "cloudflare:workers";
import { publicFights, type Fight } from "./league";

export type Market = Pick<Fight, "id" | "card" | "slot" | "title" | "starts_at" | "axis_model" | "allies_model" | "weight_class" | "disposition"> & {
  plans_at: number | null;
  winner: "axis" | "allies" | "draw" | null;
  axis_tokens: number;
  volume: number;
};

export type Point = { at: number; axis: number; volume: number };

export function isDemo() {
  return env.ATL_DEMO === "1";
}

export function percentage(axis: number, volume: number) {
  return volume ? Math.round(100 * axis / volume) : null;
}

export function marketStatus(market: Market, at: number) {
  if (market.disposition === "result") return "Resolved";
  if (market.disposition === "postponed") return "Postponed";
  if (at >= market.starts_at) return "Closed";
  return market.plans_at !== null && market.plans_at <= at ? "Open" : "Upcoming";
}

export function marketOutcome(market: Market) {
  if (market.winner === null) return null;
  if (market.winner === "draw") return "Draw";
  return `${market.winner === "axis" ? market.axis_model : market.allies_model} wins`;
}

export async function listMarkets(db: D1Database, at: number, card?: number) {
  // Bound the home feed before looking up the pool for each listed fight.
  const listing = `WITH selected AS (${publicFights}
    ${card === undefined ? `ORDER BY CASE WHEN s.disposition IS NULL AND f.starts_at > ?1 THEN 0 ELSE 1 END,
      CASE WHEN s.disposition IS NULL AND f.starts_at > ?1 THEN f.starts_at END,
      f.starts_at DESC, f.slot LIMIT 30` : "AND f.card = ?2 ORDER BY f.slot"})
    SELECT s.id,s.card,s.slot,s.title,s.starts_at,s.axis_model,s.allies_model,s.weight_class,s.disposition,
      p.published_at AS plans_at, r.winner,
      COALESCE(SUM(CASE WHEN b.side = 'axis' THEN b.stake END), 0) AS axis_tokens,
      COALESCE(SUM(b.stake), 0) AS volume
    FROM selected s LEFT JOIN plans p ON p.fight = s.id
    LEFT JOIN staged_results r ON r.fight = s.id AND s.disposition = 'result' AND s.starts_at <= ?1
    LEFT JOIN bets b ON b.fight = s.id AND b.placed_at <= ?1
    GROUP BY s.id
    ORDER BY ${card === undefined ? `CASE WHEN s.disposition IS NULL AND s.starts_at > ?1 THEN 0 ELSE 1 END,
      CASE WHEN s.disposition IS NULL AND s.starts_at > ?1 THEN s.starts_at END, s.starts_at DESC,` : ""} s.slot`;
  const query = db.prepare(listing);
  return (await (card === undefined ? query.bind(at) : query.bind(at, card)).all<Market>()).results;
}

export async function marketHistory(db: D1Database, fight: string, at: number) {
  const rows = await db.prepare(`SELECT MAX(placed_at) AS at, SUM(stake) AS volume,
    SUM(CASE WHEN side = 'axis' THEN stake ELSE 0 END) AS axis
    FROM bets WHERE fight = ? AND placed_at <= ? GROUP BY placed_at / 300 ORDER BY at`)
    .bind(fight, at).all<Point>();
  let axis = 0;
  let volume = 0;
  return rows.results.map(row => {
    axis += row.axis;
    volume += row.volume;
    return { at: row.at, axis, volume };
  });
}

export function formatVolume(amount: number) {
  return new Intl.NumberFormat("en-US", { notation: amount >= 10_000 ? "compact" : "standard",
    maximumFractionDigits: 1 }).format(amount);
}
