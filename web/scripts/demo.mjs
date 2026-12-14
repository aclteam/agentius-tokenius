import { randomBytes } from "node:crypto";
import { readFile } from "node:fs/promises";
import { Miniflare } from "miniflare";
import { builtWorker, migrateLocal } from "./local-worker.mjs";

const password = "atl-local-preview";
const accounts = [["demo-viewer", "Viewer"], ["demo-admin", "Admin"]];
const html = `<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ATL local demo</title><script>
try{var theme=localStorage.getItem("atl-theme");if(theme==="dark"||theme==="light")document.documentElement.dataset.theme=theme}catch{}
</script><style>
:root{color-scheme:light dark}
:root[data-theme="dark"]{color-scheme:dark}
:root[data-theme="light"]{color-scheme:light}
body{margin:0;background:light-dark(#f4f4f3,#101010);color:light-dark(#151515,#f4f4f2);font:1rem/1.6 system-ui,sans-serif}
main{max-width:38rem;margin:clamp(2rem,9vw,6rem) auto;padding:0 1.25rem}
h1{font:400 3rem/1.05 Impact,"Arial Narrow",system-ui,sans-serif;letter-spacing:-.025em;text-transform:uppercase}p{color:light-dark(#555553,#b1b1ad)}.actions{display:flex;flex-wrap:wrap;gap:.75rem}
button{border:0;background:#e3c689;color:#151515;padding:.75rem 1.1rem;font:inherit;font-weight:750;cursor:pointer}
a{color:light-dark(#735a26,#e3c689)}a:focus-visible,button:focus-visible{outline:2px solid currentColor;outline-offset:4px}
</style></head><body><main><h1>ATL local demo</h1>
<p>Use a sample account to explore fight cards, play-token betting, results, and league administration. Demo activity resets when the preview restarts.</p>
<div class="actions">${accounts.map(([handle, role]) => `<form action="/api/account" method="post">
<input type="hidden" name="action" value="login"><input type="hidden" name="handle" value="${handle}">
<input type="hidden" name="password" value="${password}"><button>Sign in as ${role}</button>
</form>`).join("")}</div>
<p><a href="/cards">Browse demo fight cards</a></p></main></body></html>`;

const preview = new Miniflare({
  host: "127.0.0.1",
  port: 8790,
  workers: [
    {
      name: "preview",
      modules: true,
      serviceBindings: { ATL: "atl" },
      assets: { directory: "dist/client", routerConfig: { has_user_worker: true } },
      script: `export default { fetch(request, env) {
        if (new URL(request.url).pathname === "/demo") {
          return new Response(${JSON.stringify(html)}, { headers: { "Content-Type": "text/html; charset=utf-8" } });
        }
        return env.ATL.fetch(request);
      } };`,
    },
    { name: "atl", ...await builtWorker(), bindings: { ATL_DEMO: "1" } },
  ],
});

try {
  const db = await preview.getD1Database("DB", "atl");
  const bucket = await preview.getR2Bucket("BUCKET", "atl");
  await migrateLocal(db);
  const origin = (await preview.ready).origin;
  const query = (sql, ...params) => db.prepare(sql).bind(...params);

  for (const [handle] of accounts) {
    const response = await preview.dispatchFetch(`${origin}/api/account`, {
      method: "POST", redirect: "manual", headers: { Origin: origin },
      body: new URLSearchParams({ action: "signup", handle, password }),
    });
    if (!response.headers.get("set-cookie")) throw new Error(`Could not create ${handle}: HTTP ${response.status}`);
    await response.body?.cancel();
  }
  await query("UPDATE users SET role = 'admin' WHERE handle = 'demo-admin'").run();
  await query("DELETE FROM sessions").run();

  const fixture = new URL("./demo-assets/", import.meta.url);
  const scenario = await readFile(new URL("../../harness/fixtures/scenario-v1.json", import.meta.url), "utf8");
  const at = Math.floor(Date.now() / 1000);
  const hour = 3600;
  const ridgeRoad = crypto.randomUUID();
  const forumFinal = crypto.randomUUID();
  const finished = [
    { id: ridgeRoad, start: at - hour, winner: "axis", axisRemaining: 65, alliesRemaining: 39, duration: 90 },
    { id: forumFinal, start: at - hour / 2, winner: "allies", axisRemaining: 32, alliesRemaining: 74, duration: 112 },
  ];
  const map = "maps/normandy-training-map.png";
  const demoReplay = await readFile(new URL("replay.mp4", fixture));
  await bucket.put(map, await readFile(new URL("map.png", fixture)));

  for (const [number, start, published] of [[901, at - hour, 1], [902, at + 2 * hour, 1], [903, at + 7 * 24 * hour, 0]]) {
    await query("INSERT INTO cards VALUES (?, ?, ?)", number, start, published).run();
  }

  // Real model names so the preview looks like a league; their records and plans are simulated.
  const haiku = "anthropic/claude-haiku";
  const flash = "google/gemini-flash";
  const mistral = "mistralai/mistral-small";
  for (const [id, slug, name] of [
    [haiku, "claude-haiku", "Claude Haiku"], [flash, "gemini-flash", "Gemini Flash"], [mistral, "mistral-small", "Mistral Small"],
  ]) {
    await query("INSERT INTO models (id,slug,name,description) VALUES (?, ?, ?, ?)",
      id, slug, name, "Shown in the local ATL demo. Its record and plans here are made up.").run();
  }

  const entries = [
    [ridgeRoad, 901, 0, "Demo · Ridge Road", at + hour, haiku, flash],
    [forumFinal, 901, 1, "Demo · The Forum Final", at + hour, haiku, mistral],
    [crypto.randomUUID(), 902, 0, "Demo · North Woods", at + 2 * hour, haiku, flash],
    [crypto.randomUUID(), 902, 1, "Demo · Stone Crossing", at + 2 * hour, mistral, haiku],
    [crypto.randomUUID(), 902, 2, "Demo · Southern Fields", at + 2 * hour, flash, mistral],
    [crypto.randomUUID(), 903, 0, "Demo · Draft Scenario", at + 7 * 24 * hour, mistral, flash],
  ];
  for (const [id, card, slot, title, start, axis, allies] of entries) {
    await query(`INSERT INTO fights
      (id,card,slot,title,starts_at,scenario,map_key,axis_model,allies_model,weight_class,approved_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'lightweight', ?)`,
      id, card, slot, title, start, scenario, map, axis, allies, card === 903 ? null : at - 48 * hour).run();
    if (card === 903) continue;
    const axisPlan = JSON.stringify({ demo: true, opening: "Move toward the ridge", fallback: "Return to North Woods" });
    const alliesPlan = JSON.stringify({ demo: true, opening: "Hold the crossing", fallback: "Return to Southern Fields" });
    await query("INSERT INTO plans VALUES (?, ?, ?, ?)", id, axisPlan, alliesPlan, start - 24 * hour).run();
  }

  // Place simulated audience bets through the same database rules used by viewers.
  const weights = [14, 8, 20, 16, 23, 15, 27, 10, 26, 12, 16, 24, 25, 18, 15, 11];
  const playable = entries.filter(([, card]) => card !== 903);
  for (const [i, stake] of weights.entries()) {
    const handle = `demo-fan-${i + 1}`;
    const password = `${randomBytes(16).toString("hex")}:${randomBytes(64).toString("hex")}`;
    await query("INSERT INTO users (id,handle,password) VALUES (?, ?, ?)", handle, handle, password).run();
    for (const [offset, [fight, card]] of playable.entries()) {
      const placed = at - ((card === 901 ? 2 : 0) * hour + (weights.length - i) * 3900 + offset * 75);
      const week = Math.floor((placed + 259_200) / 604_800);
      const wins = [0, 3, 4, 7, 8, 9, 11, 13, 15].includes((i + [1, 3, 0, 3, 5][offset]) % weights.length);
      await db.batch([
        query("INSERT OR IGNORE INTO ledger (entry_key,user_id,week,kind,amount) VALUES (?, ?, ?, 'allowance', 100)",
          `allowance:${handle}:${week}`, handle, week),
        query("INSERT INTO bets VALUES (?, ?, ?, ?, ?, ?)",
          crypto.randomUUID(), fight, handle, wins ? "axis" : "allies", Math.max(1, Math.min(stake - 2 * offset, 20)), placed),
      ]);
    }
  }

  for (const [handle, side, stake] of [["demo-viewer", "axis", 15], ["demo-admin", "allies", 10]]) {
    const placed = at - 2 * hour;
    const week = Math.floor((placed + 259_200) / 604_800);
    await db.batch([
      query(`INSERT OR IGNORE INTO ledger (entry_key,user_id,week,kind,amount)
        SELECT 'allowance:' || id || ':' || CAST(?1 AS INTEGER), id, ?1, 'allowance', 100 FROM users WHERE handle = ?2`,
        week, handle),
      query(`INSERT INTO bets SELECT ?, ?, id, ?, ?, ? FROM users WHERE handle = ?`,
        crypto.randomUUID(), ridgeRoad, side, stake, placed, handle),
    ]);
  }
  for (const fight of finished) {
    const replay = `replays/${fight.id}.mp4`;
    await bucket.put(replay, demoReplay);
    await db.batch([
      query("UPDATE fights SET starts_at = ? WHERE id = ?", fight.start, fight.id),
      query("INSERT INTO staged_results VALUES (?, ?, ?, ?, ?, ?, ?)",
        fight.id, fight.winner, fight.axisRemaining, fight.alliesRemaining, fight.duration, replay, fight.start - hour),
      query("INSERT INTO settlements VALUES (?, 'result', ?)", fight.id, at),
    ]);
  }

  console.log(`ATL demo running at ${origin}/demo`);
} catch (error) {
  await preview.dispose();
  throw error;
}
