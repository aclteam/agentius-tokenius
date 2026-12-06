import { env } from "cloudflare:workers";
import { currentUser } from "@/lib/auth";
import { field, redirectTo, sameOrigin } from "@/lib/forms";
import { database, DAY, now } from "@/lib/league";
import { postpone } from "@/lib/ops";
import { parseScenario } from "@/lib/scenario";

export async function POST(request: Request) {
  if (!sameOrigin(request)) return new Response("Forbidden", { status: 403 });
  const user = await currentUser();
  if (user?.role !== "admin") return new Response("Forbidden", { status: 403 });
  const form = await request.formData();
  const action = form.get("action");
  const db = database();
  const at = now();
  try {
    const rawCard = field(form, "card");
    if (!/^[1-9]\d{0,8}$/.test(rawCard)) throw new Error("Use a positive card number.");
    const card = Number(rawCard);
    if (action === "card") {
      const date = field(form, "starts");
      const start = Date.parse(date + "Z") / 1000;
      if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(date) || !Number.isFinite(start) || start < at + DAY ||
          new Date(start * 1000).toISOString().slice(0, 16) !== date) {
        throw new Error("Choose a UTC start at least 24 hours away.");
      }
      const created = await db.prepare("INSERT OR IGNORE INTO cards (number,starts_at) VALUES (?, ?) RETURNING number")
        .bind(card, start).first();
      if (!created) throw new Error("A card already uses that number or date.");
      return redirectTo(request, "/admin", "Draft card created.");
    }

    if (action === "fight") {
      const rawSlot = field(form, "slot");
      const title = field(form, "title");
      const axis = field(form, "axis");
      const allies = field(form, "allies");
      const weight = field(form, "weight");
      if (!/^[0-3]$/.test(rawSlot) || !title || !axis || !allies || axis === allies ||
          !["lightweight", "frontier"].includes(weight)) throw new Error("Check the slot, title, class and model IDs.");
      const scenario = parseScenario(JSON.parse(field(form, "scenario", 32_768)));
      if (!/^[a-zA-Z0-9_-]+$/.test(scenario.map_id)) throw new Error("Use an asset-safe map ID.");
      const key = `maps/${scenario.map_id}.png`;
      const created = await db.prepare(`INSERT OR IGNORE INTO fights
        (id,card,slot,title,starts_at,scenario,map_key,axis_model,allies_model,weight_class)
        SELECT ?,number,?,?,starts_at,?,?,?,?,? FROM cards WHERE number = ? AND published = 0
        RETURNING id`).bind(crypto.randomUUID(), Number(rawSlot), title, JSON.stringify(scenario), key,
          axis, allies, weight, card).first();
      if (!created) throw new Error("Choose an empty slot on a draft card.");
      return redirectTo(request, "/admin", "Fight added for review.");
    }

    if (action === "publish") {
      const internal = env.ATL_INTERNAL === "1";
      const published = await db.prepare(`UPDATE cards SET published = 1
        WHERE number = ? AND published = 0 AND starts_at >= ?
          AND EXISTS (SELECT 1 FROM fights WHERE card = cards.number AND slot = 0)
          AND (SELECT COUNT(*) FROM fights WHERE card = cards.number) BETWEEN ? AND 4
          AND NOT EXISTS (SELECT 1 FROM fights f WHERE f.card = cards.number AND
            (f.approved_at IS NULL OR EXISTS (SELECT 1 FROM settlements s WHERE s.fight = f.id)))
        RETURNING number`).bind(card, at + DAY + 60, internal ? 1 : 3).first();
      if (!published) throw new Error(internal
        ? "Publishing requires a future draft with an approved headline and sign-off for every fight."
        : "Publishing requires a future draft with an approved headline and two or three approved prelims.");
      return redirectTo(request, "/admin", "Card published.");
    }

    const id = field(form, "fight");
    const fight = await db.prepare("SELECT id,map_key FROM fights WHERE id = ? AND card = ?")
      .bind(id, card).first<{ id: string; map_key: string | null }>();
    if (!fight) throw new Error("Fight unavailable.");
    if (action === "approve") {
      if (form.get("confirm") !== "yes") throw new Error("Confirm that you reviewed the map and both armies.");
      const map = fight.map_key && await env.BUCKET?.head(fight.map_key);
      if (!map || !map.size) throw new Error("Upload the map preview to private storage before approval.");
      const approved = await db.prepare(`UPDATE fights SET approved_at = ?, approved_by = ?
        WHERE id = ? AND approved_at IS NULL RETURNING id`).bind(at, user.id, id).first();
      if (!approved) throw new Error("The scenario is already approved.");
      return redirectTo(request, "/admin", "Scenario approved.");
    }
    if (action === "postpone") {
      if (!await postpone(db, id, at)) throw new Error("Only an unsettled, published fight can be postponed before its official result is due.");
      return redirectTo(request, "/admin", "Fight postponed and bets refunded.");
    }
    throw new Error("Unsupported action.");
  } catch (error) {
    if (error instanceof SyntaxError) return redirectTo(request, "/admin", "Scenario must be valid JSON.");
    if (error instanceof Error && !/D1_|SQLITE/.test(error.message)) {
      return redirectTo(request, "/admin", error.message);
    }
    throw error;
  }
}
