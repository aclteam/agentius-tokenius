import { DAY, grantWeeklyAllowance, WEEK } from "./league";

// Each transition is monotonic. A claimed job needs an operator to reconcile
// ambiguous failures before anyone can request another provider call or run.
export async function tick(db: D1Database, at: number) {
  await grantWeeklyAllowance(db, at);
  const changes = await db.batch<Record<string, unknown>>([
    db.prepare("DELETE FROM sessions WHERE expires_at <= ?").bind(at),
    db.prepare("DELETE FROM auth_attempts WHERE window < ?").bind(Math.floor(at / 300) - 1),
    db.prepare(`INSERT OR IGNORE INTO jobs (fight,phase,queued_at)
      SELECT f.id,'plans',?1 FROM fights f JOIN cards c ON c.number = f.card
      WHERE c.published = 1 AND f.approved_at IS NOT NULL
      AND ?1 >= f.starts_at - ?2 AND ?1 <= f.starts_at - ?3
      AND NOT EXISTS (SELECT 1 FROM settlements s WHERE s.fight = f.id)`).bind(at, 2 * DAY, DAY),
    db.prepare(`INSERT OR IGNORE INTO jobs (fight,phase,queued_at)
      SELECT f.id,'battle',?1 FROM fights f JOIN cards c ON c.number = f.card
      JOIN plans p ON p.fight = f.id
      WHERE c.published = 1 AND p.published_at <= ?1 AND ?1 < f.starts_at
      AND NOT EXISTS (SELECT 1 FROM settlements s WHERE s.fight = f.id)`).bind(at),
    db.prepare(`INSERT INTO settlements
      SELECT r.fight,'result',?1 FROM staged_results r JOIN fights f ON f.id = r.fight
      WHERE r.staged_at <= f.starts_at AND f.starts_at <= ?1
      AND NOT EXISTS (SELECT 1 FROM settlements s WHERE s.fight = r.fight)`).bind(at),
    db.prepare(`INSERT OR IGNORE INTO incidents (fight,code,opened_at)
      SELECT f.id, CASE WHEN p.fight IS NULL THEN 'plans-missed' ELSE 'premiere-missed' END, ?1
      FROM fights f JOIN cards c ON c.number = f.card LEFT JOIN plans p ON p.fight = f.id
      WHERE c.published = 1 AND f.starts_at <= ?1
      AND NOT EXISTS (SELECT 1 FROM settlements s WHERE s.fight = f.id)
      RETURNING fight,code`).bind(at),
    db.prepare(`INSERT INTO settlements
      SELECT DISTINCT i.fight,'postponed',?1 FROM incidents i
      WHERE i.code IN ('plans-missed', 'premiere-missed')
      AND NOT EXISTS (SELECT 1 FROM settlements s WHERE s.fight = i.fight)`).bind(at),
    db.prepare(`INSERT OR IGNORE INTO incidents (fight,code,opened_at)
      SELECT j.fight,j.phase || '-stalled',?1 FROM jobs j
      WHERE j.claimed_at <= ?1 - 3600 AND j.finished_at IS NULL AND j.failed_at IS NULL
      AND NOT EXISTS (SELECT 1 FROM settlements s WHERE s.fight = j.fight)
      RETURNING fight,code`).bind(at),
  ]);
  for (const index of [5, 7]) {
    for (const incident of changes[index].results) console.error(JSON.stringify({ service: "atl", ...incident }));
  }
  await reschedule(db, at);
}

async function reschedule(db: D1Database, at: number) {
  const pending = await db.prepare(`SELECT f.id, c.starts_at AS card_start FROM fights f
    JOIN cards c ON c.number = f.card JOIN settlements s ON s.fight = f.id
    WHERE s.disposition = 'postponed'
    AND NOT EXISTS (SELECT 1 FROM fights n WHERE n.rescheduled_from = f.id)
    ORDER BY s.settled_at, f.id`).all<{ id: string; card_start: number }>();
  const slots = `slots(slot) AS (VALUES (0),(1),(2),(3)),
    destination AS (
      SELECT c.number,c.starts_at,slots.slot FROM cards c CROSS JOIN slots
      WHERE c.published = 0 AND c.starts_at > ?2 AND c.starts_at >= ?3
        AND NOT EXISTS (SELECT 1 FROM fights f WHERE f.card = c.number AND f.slot = slots.slot)
      ORDER BY c.starts_at,slots.slot LIMIT 1
    )`;

  for (const fight of pending.results) {
    // Prefer the next available draft. If published or full cards occupy the
    // upcoming dates, open the first free weekly slot and flag it for review.
    const earliest = at + DAY + 60;
    const nextWeek = fight.card_start + Math.max(1, Math.ceil((earliest - fight.card_start) / WEEK)) * WEEK;
    const [, moved] = await db.batch([
      db.prepare(`WITH RECURSIVE ${slots}, dates(starts_at) AS (
        VALUES (?4) UNION ALL
        SELECT dates.starts_at + ?5 FROM dates JOIN cards ON cards.starts_at = dates.starts_at
      )
      INSERT OR IGNORE INTO cards (number,starts_at)
      SELECT (SELECT MAX(number) FROM cards) + 1, dates.starts_at FROM dates
      WHERE NOT EXISTS (SELECT 1 FROM destination)
        AND NOT EXISTS (SELECT 1 FROM fights WHERE rescheduled_from = ?1)
        AND NOT EXISTS (SELECT 1 FROM cards WHERE cards.starts_at = dates.starts_at)
      LIMIT 1`).bind(fight.id, fight.card_start, earliest, nextWeek, WEEK),
      db.prepare(`WITH ${slots}
      INSERT OR IGNORE INTO fights
        (id,card,slot,title,starts_at,scenario,map_key,axis_model,allies_model,weight_class,approved_at,approved_by,rescheduled_from)
      SELECT ?4,d.number,d.slot,f.title,d.starts_at,f.scenario,f.map_key,f.axis_model,f.allies_model,
        f.weight_class,f.approved_at,f.approved_by,f.id
      FROM destination d JOIN fights f ON f.id = ?1 RETURNING id`)
        .bind(fight.id, fight.card_start, earliest, crypto.randomUUID()),
    ]);
    if (!moved.results.length &&
      !await db.prepare("SELECT id FROM fights WHERE rescheduled_from = ?").bind(fight.id).first()) {
      const incident = await db.prepare(`INSERT OR IGNORE INTO incidents (fight,code,opened_at)
        VALUES (?, 'reschedule-pending', ?) RETURNING fight,code`).bind(fight.id, at).first();
      if (incident) console.error(JSON.stringify({ service: "atl", ...incident }));
    }
  }
}

export async function postpone(db: D1Database, id: string, at: number) {
  const written = await db.prepare(`INSERT INTO settlements
    SELECT f.id,'postponed',?1 FROM fights f JOIN cards c ON c.number = f.card
    WHERE f.id = ?2 AND c.published = 1 AND f.approved_at IS NOT NULL
      AND NOT EXISTS (
        SELECT 1 FROM staged_results r WHERE r.fight = f.id AND ?1 >= f.starts_at AND r.staged_at <= f.starts_at
      )
    ON CONFLICT(fight) DO NOTHING RETURNING fight`).bind(at, id).first();
  if (!written) return false;
  await reschedule(db, at);
  return true;
}

export async function claimJob(db: D1Database, at: number) {
  const claimed = await db.prepare(`UPDATE jobs SET claimed_at = ?1 WHERE (fight,phase) = (
    SELECT j.fight,j.phase FROM jobs j JOIN fights f ON f.id = j.fight
    WHERE j.claimed_at IS NULL AND NOT EXISTS (SELECT 1 FROM settlements s WHERE s.fight = f.id)
      AND ?1 < f.starts_at AND (j.phase = 'battle' OR ?1 < f.starts_at - ?2)
    ORDER BY f.starts_at,j.queued_at,f.id LIMIT 1
  ) RETURNING fight,phase`).bind(at, DAY).first<{ fight: string; phase: string }>();
  if (!claimed) return null;
  const fight = await db.prepare(`SELECT f.id,f.scenario,f.axis_model,f.allies_model,f.starts_at,
    p.axis,p.allies FROM fights f LEFT JOIN plans p ON p.fight = f.id WHERE f.id = ?`)
    .bind(claimed.fight).first();
  return { version: 1, ...fight, phase: claimed.phase };
}

export function activeJob() {
  return `j.claimed_at IS NOT NULL AND j.finished_at IS NULL AND j.failed_at IS NULL
    AND NOT EXISTS (SELECT 1 FROM settlements s WHERE s.fight = j.fight)`;
}
