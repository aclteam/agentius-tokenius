import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { Miniflare } from "miniflare";
import { builtWorker, migrateLocal } from "./local-worker.mjs";

const worker = new Miniflare({
  ...await builtWorker(),
  bindings: { ATL_OPS_TOKEN: "integration-test-only" },
});
const day = 86_400;
const now = () => Math.floor(Date.now() / 1000);
const origin = "http://localhost";
const json = { "Content-Type": "application/json", Authorization: "Bearer integration-test-only" };

try {
  const db = await worker.getD1Database("DB");
  const bucket = await worker.getR2Bucket("BUCKET");
  await migrateLocal(db);
  const query = (sql, ...params) => db.prepare(sql).bind(...params);
  const get = async (path, cookie) => worker.dispatchFetch(origin + path, { headers: cookie ? { cookie } : {} });
  const form = (path, fields, cookie, sender = origin) => worker.dispatchFetch(origin + path, {
    method: "POST", redirect: "manual",
    headers: { Origin: sender, ...(cookie && { cookie }) },
    body: new URLSearchParams(fields),
  });
  const ops = (action = "", body) => worker.dispatchFetch(origin + "/api/ops" + action, {
    method: "POST", headers: json, ...(body && { body: JSON.stringify(body) }),
  });
  async function signup(handle) {
    const response = await form("/api/account", { action: "signup", handle, password: "test-passphrase-24" });
    assert.equal(response.status, 303, await response.clone().text());
    const session = response.headers.get("set-cookie");
    assert.ok(session?.includes("HttpOnly"));
    return session.split(";")[0];
  }

  assert.equal((await get("/")).status, 200);
  assert.match(await (await get("/cards")).text(), /No fight cards have been announced/);
  assert.equal((await get("/admin")).status, 404);
  assert.equal((await worker.dispatchFetch(origin + "/api/ops", { method: "POST" })).status, 401);
  assert.equal((await form("/api/account", { action: "logout" }, undefined, "https://foreign.invalid")).status, 403);

  await signup("operator");
  await query("UPDATE users SET role = 'admin' WHERE handle = 'operator'").run();
  const login = await form("/api/account", { action: "login", handle: "operator", password: "test-passphrase-24" });
  const admin = login.headers.get("set-cookie").split(";")[0];
  const first = await signup("first");
  const second = await signup("second");
  const third = await signup("third");
  assert.match(await (await get("/account", first)).text(), /100(?:<!-- -->)? play tokens/);
  assert.equal((await form("/api/admin", { action: "card" }, first)).status, 403);

  const scenario = JSON.parse(await readFile(new URL("../../harness/fixtures/scenario-v1.json", import.meta.url), "utf8"));
  await bucket.put(`maps/${scenario.map_id}.png`, new Uint8Array([137, 80, 78, 71]));
  const time = new Date((now() + day + 1200) * 1000).toISOString().slice(0, 16);
  const formAdmin = async fields => {
    const response = await form("/api/admin", { card: "999", ...fields }, admin);
    assert.equal(response.status, 303, await response.clone().text());
    return new URL(response.headers.get("location")).searchParams.get("message");
  };
  assert.equal(await formAdmin({ action: "card", starts: time }), "Draft card created.");
  for (const [slot, title] of ["Local test headline", "Local test prelim", "Local test undercard"].entries()) {
    assert.equal(await formAdmin({
      action: "fight", slot: String(slot), title, axis: "fixture/axis", allies: "fixture/allies",
      weight: "lightweight", scenario: JSON.stringify(scenario),
    }), "Fight added for review.");
  }
  const fights = (await query("SELECT id FROM fights ORDER BY slot").all()).results.map(row => row.id);
  const [headline, prelim, undercard] = fights;
  const axisModel = await query("SELECT slug FROM models WHERE id = ?", "fixture/axis").first();
  const alliesModel = await query("SELECT slug FROM models WHERE id = ?", "fixture/allies").first();
  const axisProfile = `/models/${axisModel.slug}`;
  const alliesProfile = `/models/${alliesModel.slug}`;
  assert.equal((await get("/models/unknown")).status, 404);
  assert.equal((await get(axisProfile)).status, 404);
  assert.equal((await get(axisProfile, admin)).status, 200);
  assert.equal((await get("/cards/999")).status, 404);
  for (const id of fights) {
    assert.equal(await formAdmin({ action: "approve", fight: id, confirm: "yes" }), "Scenario approved.");
  }
  assert.equal(await formAdmin({ action: "publish" }), "Card published.");
  assert.match(await (await get("/cards/999")).text(), /Local test headline/);
  const eventsPage = await (await get("/cards")).text();
  assert.match(eventsPage, /Local test headline/);
  assert.doesNotMatch(eventsPage, /Local test prelim/);
  assert.match(eventsPage, /Win-loss-draw record 0-0-0/);
  assert.ok(eventsPage.includes(`href="${axisProfile}"`));
  assert.ok(eventsPage.includes(`href="${alliesProfile}"`));

  const claimed = new Set();
  for (let i = 0; i < 3; i++) {
    const claim = await ops("?action=claim");
    const job = await claim.json();
    assert.equal(job.phase, "plans");
    assert.equal(claimed.has(job.id), false);
    claimed.add(job.id);
    assert.equal((await ops("", { fight: job.id, phase: "plans", axis: { orders: ["local marker"] }, allies: {} })).status, 200);
    assert.equal((await ops("", { fight: job.id, phase: "plans", axis: { orders: ["different"] }, allies: {} })).status, 409);
  }
  assert.match(await (await get(`/fights/${headline}`)).text(), /Scheduled for/);
  assert.equal((await get(`/api/media/${headline}?kind=map`)).status, 200);
  assert.equal((await get(`/api/media/${headline}?kind=replay`)).status, 404);

  // Move the fixture clock past plan publication without waiting a day.
  await query("UPDATE plans SET published_at = ?", now() - 1).run();
  await query("UPDATE fights SET starts_at = ?", now() + 600).run();
  const emptyMarket = await (await get(`/fights/${headline}`)).text();
  assert.match(emptyMarket, /local marker/);
  assert.match(emptyMarket, /Waiting for the first prediction/);
  assert.doesNotMatch(emptyMarket, /Simulated fights and play-token stakes/);
  const bet = async (fight, cookie, stake, side = "axis") => {
    const response = await form("/api/bets", { fight, stake: String(stake), side }, cookie);
    assert.equal(response.status, 303);
    return new URL(response.headers.get("location")).searchParams.get("message");
  };
  assert.equal(await bet(undercard, first, 1), "Bet placed.");
  const competing = await Promise.all([bet(headline, first, 70), bet(prelim, first, 70)]);
  assert.deepEqual(competing.sort(), ["Bet placed.", "You do not have enough tokens."]);
  assert.equal((await query("SELECT COUNT(*) AS count FROM ledger WHERE kind = 'allowance'").first()).count, 4);
  const winner = (await query("SELECT fight FROM bets WHERE stake = 70").first()).fight;
  assert.equal(await bet(winner, first, 1), "You already placed a bet on this fight.");
  assert.equal(await bet(winner, second, 7), "Bet placed.");
  assert.equal(await bet(winner, third, 2, "allies"), "Bet placed.");
  const activeMarket = await (await get(`/fights/${winner}`)).text();
  assert.match(activeMarket, /fixture\/axis 97 percent/);
  assert.match(activeMarket, /79(?:<!-- -->)? tokens staked/);
  const marketCards = await (await get("/?view=open")).text();
  assert.match(marketCards, /79(?:<!-- -->)? tokens staked/);

  for (let i = 0; i < 3; i++) {
    const job = await (await ops("?action=claim")).json();
    assert.equal(job.phase, "battle");
    if (job.id === undercard) {
      assert.equal((await ops("", { fight: job.id, phase: "battle", error: "fixture render failure" })).status, 200);
    } else {
      const replay_key = `replays/${job.id}.mp4`;
      const input = { fight: job.id, phase: "battle", winner: job.id === winner ? "axis" : "draw",
        axis_remaining: 60, allies_remaining: 40, duration_s: 10, replay_key };
      assert.equal((await ops("", input)).status, 409);
      // The bytes exercise the private media gate and HTTP range path only.
      await bucket.put(replay_key, "local media fixture");
      assert.equal((await ops("", input)).status, 200);
      assert.equal((await ops("", input)).status, 200);
      assert.equal((await ops("", { ...input, duration_s: 11 })).status, 409);
    }
  }
  const media = `/api/media/${winner}?kind=replay`;
  assert.equal((await get(media)).status, 404);
  assert.doesNotMatch(await (await get("/results")).text(), /fixture\/axis/);
  assert.doesNotMatch(await (await get("/")).text(), /agent-avatar-winner/);
  assert.doesNotMatch(await (await get("/cards/999")).text(), /agent-avatar-winner/);
  const unreleasedProfile = await (await get(axisProfile)).text();
  assert.match(unreleasedProfile, /<dt>Completed fights<\/dt><dd>0<\/dd>/);
  assert.doesNotMatch(unreleasedProfile, /army value left|s runtime/);
  const unreleasedStandings = await (await get("/leaderboard")).text();
  assert.match(unreleasedStandings, /Model standings appear after the first released result/);
  assert.ok(!unreleasedStandings.includes(`href="${axisProfile}"`));

  const stage = await query("SELECT MAX(staged_at) AS at FROM staged_results").first();
  while (now() <= stage.at) await new Promise(resolve => setTimeout(resolve, 100));
  await query("UPDATE fights SET starts_at = ?", stage.at).run();
  assert.equal(await bet(undercard, second, 1), "Betting is closed.");
  // Dispatch a genuine scheduled event to the production Worker entry point.
  // The local HTTP trigger targets the static assets router when assets are bound.
  const scheduled = await (await worker.getWorker()).scheduled({ cron: "* * * * *" });
  assert.equal(scheduled.outcome, "ok");
  await ops("?action=claim");
  assert.match(await (await get("/results")).text(), /fixture\/axis/);
  assert.match(await (await get("/")).text(), /aria-label="fixture\/axis won"/);
  const finishedCard = await (await get("/cards/999")).text();
  assert.match(finishedCard, /class="agent-avatar agent-avatar-winner"/);
  assert.match(finishedCard, /aria-label="fixture\/axis won"/);
  assert.match(finishedCard, /class="faceoff-draw">Draw/);
  assert.match(finishedCard, /Win-loss-draw record 1-0-1/);
  const releasedProfile = await (await get(axisProfile)).text();
  assert.match(releasedProfile, /<dt>Completed fights<\/dt><dd>2<\/dd>/);
  assert.match(releasedProfile, /<dt>Wins<\/dt><dd>1<\/dd>/);
  assert.match(releasedProfile, /<dt>Draws<\/dt><dd>1<\/dd>/);
  assert.match(releasedProfile, /<dt>Win rate<\/dt><dd>50%<\/dd>/);
  assert.ok(releasedProfile.includes(`href="${alliesProfile}"`));
  assert.ok(releasedProfile.includes(`href="/fights/${winner}"`));
  await query("UPDATE models SET name = ? WHERE id = ?", "Renamed fixture model", "fixture/axis").run();
  assert.match(await (await get(`/fights/${winner}`)).text(), /Renamed fixture model/);
  assert.match(await (await get(axisProfile)).text(), /Renamed fixture model/);
  await query("UPDATE models SET name = id WHERE id = ?", "fixture/axis").run();
  const standings = await (await get("/leaderboard")).text();
  assert.match(standings, /Model standings/);
  assert.match(standings, /Weekly predictions/);
  assert.match(standings, /Win-loss-draw record 1-0-1/);
  assert.ok(standings.includes(`href="${axisProfile}"`));
  assert.ok(standings.includes(`href="${alliesProfile}"`));
  assert.match(standings, /class="standing-handle">second</);
  assert.match(await (await get("/admin", admin)).text(), /fixture render failure/);
  assert.match(await (await get(`/fights/${undercard}`)).text(), /Fight postponed/);
  const range = await worker.dispatchFetch(origin + media, { headers: { range: "bytes=0-4" } });
  assert.equal(range.status, 206);
  assert.equal(await range.text(), "local");
  assert.deepEqual((await query("SELECT amount FROM ledger WHERE kind = 'payout' ORDER BY amount DESC").all()).results,
    [{ amount: 72 }, { amount: 7 }]);
  assert.equal((await query("SELECT COUNT(*) AS count FROM ledger WHERE entry_key LIKE 'credit:%'").first()).count, 3);
  assert.equal((await query("SELECT COUNT(*) AS count FROM fights WHERE rescheduled_from = ?", undercard).first()).count, 1);

  // Check separate draw and empty-winning-pool refunds across a Monday rollover.
  const start = (Math.floor((now() + 3 * day) / (7 * day)) + 1) * 7 * day - 3 * day;
  await query("INSERT INTO cards VALUES (998,?,1)", start).run();
  const user = (await query("SELECT id FROM users WHERE handle='first'").first()).id;
  for (const [slot, outcome] of ["draw", "allies", "postponed"].entries()) {
    const id = crypto.randomUUID();
    await query(`INSERT INTO fights (id,card,slot,title,starts_at,scenario,axis_model,allies_model,weight_class,approved_at)
      VALUES (?,998,?,'Rollover case',?,?,'a','b','lightweight',1)`, id, slot, start, JSON.stringify(scenario)).run();
    await query("INSERT INTO plans VALUES (?, '{}', '{}', ?)", id, start - day).run();
    await query("INSERT INTO bets VALUES (?, ?, ?, 'axis', 1, ?)", id, id, user, start - 1).run();
    if (outcome !== "postponed") {
      await query("INSERT INTO staged_results VALUES (?,?,0,0,1,'rollover',?)", id, outcome, start - 1).run();
    }
    await query("INSERT OR IGNORE INTO settlements VALUES (?,?,?)", id, outcome === "postponed" ? outcome : "result", start).run();
    await query("INSERT OR IGNORE INTO settlements VALUES (?,?,?)", id, outcome === "postponed" ? outcome : "result", start).run();
    assert.deepEqual(await query("SELECT week,kind,amount FROM ledger WHERE entry_key = ?", `credit:${id}`).first(),
      { week: (start + 3 * day) / (7 * day), kind: "refund", amount: 1 });
  }

  const cutoffFight = crypto.randomUUID();
  const startsAt = now() + 2 * day;
  const destination = await query("SELECT card FROM fights WHERE rescheduled_from = ?", undercard).first();
  await query("UPDATE cards SET published = 1 WHERE number = ?", destination.card).run();
  await query("INSERT INTO cards VALUES (997,?,0)", startsAt).run();
  await query(`INSERT INTO fights (id,card,slot,title,starts_at,scenario,axis_model,allies_model,weight_class,approved_at)
    VALUES (?,997,0,'Early cancellation',?,?,'a','b','lightweight',1)`, cutoffFight, startsAt, JSON.stringify(scenario)).run();
  await query("INSERT INTO plans VALUES (?, ?, '{}', ?)", cutoffFight, '{"private":"never released"}', startsAt - day).run();
  const earlyPostpone = { action: "postpone", card: "997", fight: cutoffFight };
  assert.match(await formAdmin(earlyPostpone), /unsettled, published fight/);
  await query("UPDATE cards SET published = 1 WHERE number = 997").run();
  assert.equal(await formAdmin(earlyPostpone), "Fight postponed and bets refunded.");
  const replacement = await query("SELECT card FROM fights WHERE rescheduled_from = ?", cutoffFight).first();
  assert.notEqual(replacement.card, destination.card);
  // Emulate time advancing beyond the old plan cutoff without altering its
  // ordering relative to the postponement.
  await query("UPDATE settlements SET settled_at = ? WHERE fight = ?", now() - 10, cutoffFight).run();
  await query("UPDATE plans SET published_at = ? WHERE fight = ?", now() - 1, cutoffFight).run();
  assert.doesNotMatch(await (await get(`/fights/${cutoffFight}`)).text(), /never released/);

  const logout = await form("/api/account", { action: "logout" }, first);
  assert.equal(logout.status, 303);
  assert.match(await (await get("/account", first)).text(), /League account/);
  console.log("League Worker checks passed");
} finally {
  await worker.dispose();
}
