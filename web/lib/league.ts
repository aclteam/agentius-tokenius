import { env } from "cloudflare:workers";
import { fightModelColumns, fightModelJoins, type Matchup } from "./models";

export const DAY = 86_400;
export const WEEK = 7 * DAY;
export const ALLOWANCE = 100;

export function now() {
  return Math.floor(Date.now() / 1000);
}

export function weekOf(at: number) {
  return Math.floor((at + 3 * DAY) / WEEK);
}

export function database() {
  if (!env.DB) throw new Error("Missing DB binding");
  return env.DB;
}

export function allowance(db: D1Database, user: string, at: number) {
  const week = weekOf(at);
  return db.prepare(`INSERT OR IGNORE INTO ledger (entry_key,user_id,week,kind,amount)
    VALUES (?, ?, ?, 'allowance', ?)`).bind(`allowance:${user}:${week}`, user, week, ALLOWANCE);
}

export async function grantWeeklyAllowance(db: D1Database, at: number) {
  const week = weekOf(at);
  await db.prepare("INSERT OR IGNORE INTO allowance_weeks VALUES (?, ?)").bind(week, ALLOWANCE).run();
}

export async function placeBet(db: D1Database, user: string, fight: string, side: string, stake: number, at: number) {
  await db.batch([
    allowance(db, user, at),
    db.prepare("INSERT INTO bets VALUES (?, ?, ?, ?, ?, ?)").bind(crypto.randomUUID(), fight, user, side, stake, at),
  ]);
}

export type Fight = Matchup & {
  id: string;
  card: number;
  slot: number;
  title: string;
  starts_at: number;
  scenario: string;
  map_key: string | null;
  weight_class: string;
  disposition: "result" | "postponed" | null;
  rescheduled_to: string | null;
};

export const publicFights = `SELECT f.*, ${fightModelColumns}, s.disposition,
  (SELECT next.id FROM fights next JOIN cards nc ON nc.number = next.card
   WHERE next.rescheduled_from = f.id AND nc.published = 1) AS rescheduled_to
    FROM fights f JOIN cards c ON c.number = f.card ${fightModelJoins}
  LEFT JOIN settlements s ON s.fight = f.id WHERE c.published = 1 AND f.approved_at IS NOT NULL`;

export function formatDate(at: number) {
  return new Intl.DateTimeFormat("en-GB", {
    dateStyle: "medium", timeStyle: "short", timeZone: "UTC",
  }).format(new Date(at * 1000)) + " UTC";
}
