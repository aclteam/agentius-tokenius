import { isDeepStrictEqual } from "node:util";
import { env } from "cloudflare:workers";
import { DAY } from "./league";
import { activeJob } from "./ops";

function isPlan(value: unknown) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

export async function actOnJob(db: D1Database, request: Request, at: number) {
  const payload = await request.json<Record<string, unknown>>().catch(() => null);
  if (!payload || typeof payload.fight !== "string" || (payload.phase !== "plans" && payload.phase !== "battle")) {
    return new Response("Expected a fight and phase", { status: 400 });
  }
  const { fight, phase } = payload;
  if (typeof payload.error === "string" && payload.error.trim()) {
    const result = await db.batch<Record<string, unknown>>([
      db.prepare(`UPDATE jobs AS j SET failed_at = ?, error = ? WHERE fight = ? AND phase = ?
        AND ${activeJob()} RETURNING fight`).bind(at, payload.error.slice(0, 500), fight, phase),
      db.prepare(`INSERT OR IGNORE INTO incidents (fight,code,opened_at) SELECT fight,phase || '-failed',failed_at
        FROM jobs WHERE fight = ? AND phase = ? AND failed_at IS NOT NULL RETURNING fight,code`)
        .bind(fight, phase),
    ]);
    if (result[1].results.length) console.error(JSON.stringify({ service: "atl", ...result[1].results[0] }));
    return Response.json({ recorded: Boolean(result[0].results.length) });
  }

  let insert: D1PreparedStatement;
  let source: string;
  let sameOutput: (stored: Record<string, unknown>) => boolean;
  if (phase === "plans") {
    if (!isPlan(payload.axis) || !isPlan(payload.allies)) {
      return new Response("Expected both validated plans", { status: 400 });
    }
    source = "plans";
    sameOutput = stored => isDeepStrictEqual(JSON.parse(String(stored.axis)), payload.axis) &&
      isDeepStrictEqual(JSON.parse(String(stored.allies)), payload.allies);
    insert = db.prepare(`INSERT OR IGNORE INTO plans
      SELECT f.id,?1,?2,f.starts_at - ?3 FROM fights f JOIN jobs j ON j.fight = f.id
      WHERE f.id = ?4 AND j.phase = 'plans' AND ?5 <= f.starts_at - ?3 AND ${activeJob()}`)
      .bind(JSON.stringify(payload.axis), JSON.stringify(payload.allies), DAY, fight, at);
  } else {
    const { winner, axis_remaining, allies_remaining, duration_s, replay_key } = payload;
    if ((winner !== "axis" && winner !== "allies" && winner !== "draw") ||
      ![axis_remaining, allies_remaining].every(v => typeof v === "number" && v >= 0 && v <= 100) ||
      typeof duration_s !== "number" || !Number.isSafeInteger(duration_s) || duration_s <= 0 || replay_key !== `replays/${fight}.mp4`) {
      return new Response("Invalid result or replay key", { status: 400 });
    }
    const replay = await env.BUCKET?.head(replay_key);
    if (!replay || replay.size === 0) return new Response("Replay is missing from private storage", { status: 409 });
    source = "staged_results";
    sameOutput = stored => stored.winner === winner && stored.axis_remaining === axis_remaining &&
      stored.allies_remaining === allies_remaining && stored.duration_s === duration_s && stored.replay_key === replay_key;
    insert = db.prepare(`INSERT OR IGNORE INTO staged_results
      SELECT f.id,?1,?2,?3,?4,?5,?6 FROM fights f JOIN jobs j ON j.fight = f.id
      WHERE f.id = ?7 AND j.phase = 'battle' AND ?6 <= f.starts_at AND ${activeJob()}`)
      .bind(winner, axis_remaining, allies_remaining, duration_s, replay_key, at, fight);
  }
  const done = await db.batch<Record<string, unknown>>([
    insert,
    db.prepare(`UPDATE jobs SET finished_at = ? WHERE fight = ? AND phase = ? AND finished_at IS NULL
      AND EXISTS (SELECT 1 FROM ${source} WHERE fight = ?) RETURNING fight`).bind(at, fight, phase, fight),
    db.prepare(`SELECT output.* FROM jobs j JOIN ${source} output ON j.fight = output.fight
      WHERE j.fight = ? AND j.phase = ? AND j.finished_at IS NOT NULL`).bind(fight, phase),
  ]);
  const stored = done[2].results[0];
  if (!stored) return new Response("Job is unavailable or its deadline passed", { status: 409 });
  if (!sameOutput(stored)) return new Response("Conflicting output was already recorded", { status: 409 });
  return Response.json({ recorded: true });
}
