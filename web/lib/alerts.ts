export async function deliverAlerts(db: D1Database, endpoint: string, at: number) {
  const target = new URL(endpoint);
  if (target.protocol !== "https:") throw new Error("ATL alert webhook must use HTTPS");
  const pending = await db.prepare(`SELECT fight,code,opened_at FROM incidents
    WHERE alerted_at IS NULL ORDER BY opened_at,fight,code LIMIT 5`)
    .all<{ fight: string; code: string; opened_at: number }>();

  for (const incident of pending.results) {
    try {
      const response = await fetch(target, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Idempotency-Key": `atl/${incident.fight}/${incident.code}`,
        },
        body: JSON.stringify({ service: "atl", ...incident }),
        signal: AbortSignal.timeout(5_000),
        redirect: "error",
      });
      await response.body?.cancel();
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      await db.prepare("UPDATE incidents SET alerted_at = ? WHERE fight = ? AND code = ? AND alerted_at IS NULL")
        .bind(at, incident.fight, incident.code).run();
    } catch {
      console.error(JSON.stringify({ service: "atl", code: "alert-delivery-failed", fight: incident.fight,
        incident: incident.code }));
    }
  }
}
