# OpenRA fit for a one-shot-plan "LLM War League"

_Research date: 2026-11-29. Sources were read live: OpenRA `bleed` source at commit `b70cab2` (2026-11-22), GitHub API metadata, project docs and wikis. URLs are at the end. Claims I could not verify are marked **(unverified)**._

## The requirement this report evaluates against

Each LLM general is called **once** before the battle. It gets the rules and the engine's capabilities and returns one structured plan (JSON: squads, waypoints, conditional triggers such as "if squad A is below 40% strength, retreat to X"). The engine then runs the battle **headless, deterministically, with no further LLM calls**, and produces a **replay** that viewers watch. Battles recreate historical wars (WW2 first) with **our own** soldiers, tanks and artillery (art and stats).

This changes what matters compared with the earlier [rts-engines.md](rts-engines.md) survey, which assumed LLMs issue orders during the battle:

- **An external real-time control API no longer matters.** The plan goes in once. What matters is how easily an *in-engine* executor can run a data-driven plan.
- **Determinism and replays are now central.** The same plan, seed and engine build must give the same battle, and the replay is the product.
- **Running faster than real time matters** for batch runs and evaluation. Latency does not.
- **Art and licensing matter more**, because we are replacing every unit.

---

## 1. OpenRA in depth

### 1.1 Project health and licence

- Very active: 17.9k stars, last push 2026-11-22. Latest stable is `release-20250330`, with playtests `playtest-20261011` and `playtest-20261026`. Each mod is pinned to one engine version (the Mod SDK warns that it is not backwards compatible).
- **Engine and SDK: GPL-3.0.** The Mod SDK README states that "any executable code developed by a mod and loaded by the engine (i.e. custom mod DLLs, lua scripts) must be released under a compatible license", **but** "your mod data files (artwork, sound files, yaml, etc) are not part of your mod's source code, so you are free to distribute these assets under different terms."
  - For us: the plan executor (C# or Lua) is GPL. Our sprites, sounds, YAML stats and the LLM-generated plans (data) can stay proprietary. Running a hosted league is not "distribution", but any downloadable client or replay viewer built on OpenRA must ship with its GPL source.
- **Original C&C assets:** EA made Red Alert freeware in 2008, and in Feb 2025 released the TD/RA/Renegade/Generals **source code** under GPL. **Assets and cinematics were not open-sourced.** OpenRA does not bundle them. It downloads them on first launch from freeware mirrors. Community WW2-flavoured OpenRA mods (Red Alert .5, World at War, "RA + WW2 Evolved") and WW3MOD all reuse these RA assets. **For a league that may become commercial or be broadcast, use none of them.** Ship 100% own assets, as OpenHV does (GPL-3.0 code plus its own PNG art, no C&C content).
- **Upstream contribution policy:** the OpenRA repo now carries an `AGENTS.md` that rejects contributions from automated/AI agents. If the fork is developed with AI coding tools, plan to maintain the patches in the fork rather than upstream them.

### 1.2 Replacing all assets (mod SDK, YAML rules, sprite formats)

- **Mod SDK** ([OpenRAModSDK](https://github.com/OpenRA/OpenRAModSDK)) is a template repo. `make` fetches the pinned engine, `launch-game.sh` / `launch-server.sh` / `utility.sh` run it, and `packaging/package-all.sh` builds installers and AppImages. The official guide recommends starting from a copy of a default mod and replacing rules piece by piece.
- **Sprites:** the engine ships a `PngSheet` sprite loader (`OpenRA.Mods.Common/SpriteLoaders/PngSheetLoader.cs`), plus TGA and DDS. OpenHV's `mod.yaml` proves a full game can run on `SpriteFormats: PngSheet`, `SoundFormats: Wav, Ogg`, `TerrainFormat: CustomTerrain`, with no Westwood formats at all.
  - Practical pipeline: model each vehicle in Blender, render 32 facings plus turret sheets (and death/husk frames) to PNG sheets. Infantry need stand/run/prone/shoot/die sequences × 8 facings. That is the standard "pre-rendered sprite" workflow.
- **Rules are YAML with inheritance** (`mods/ra/rules/{infantry,vehicles,defaults,…}.yaml` and weapons). Out of the box they cover what a WW2 tactical battle needs:
  - HP, armour classes, and `Versus` damage modifiers per armour type
  - turrets
  - projectile types, including ballistic artillery with inaccuracy
  - infantry sub-cells (several soldiers per cell) and taking cover / prone
  - veterancy
  - transports (halftracks)
  - vision and fog/shroud
  - a generic **conditions** system that toggles traits, usable for suppression, morale, ammo and similar states
- **WW3MOD** (GPL-3.0, active Oct 2026) is a strong precedent. It is a realism-focused OpenRA total conversion with two factions, **no base building**, infantry suppression, garrisoned buildings, and reinforcements called in from off-map. That is very close to "two historical armies on a battle map". It still uses RA assets.
- **Remaining asset work:**
  - a **terrain tileset** (grass, roads, forest, river, bocage, buildings), which is real work
  - UI chrome, cursors and fonts
  - the infantry animation set, which is the largest art cost
- **Where the time goes:** art takes far longer than YAML.

### 1.3 Running AI-vs-AI headless on a dedicated server

This is OpenRA's weakest point, and it needs to be understood correctly:

- **The OpenRA dedicated server does not simulate the game.** `OpenRA.Server` (`launch-dedicated.sh`) only relays orders. It can record `.orarep` with `Server.RecordReplays=True`, but the simulation runs **inside game clients** (lockstep). The `Game.Platform` setting has no built-in null renderer: `Game.Initialize` tries the configured platform, then `Default` (SDL2 + OpenGL), and fails if neither works.
- **Headless therefore means running a client without a GPU.** Two proven options:
  1. **Xvfb plus Mesa software GL.** The `openra-rl` Docker image installs Xvfb and Mesa and starts `Xvfb :99` before OpenRA. Clunky, but it works.
  2. **A Null platform.** The `openra-rl` fork (`yxc20089/OpenRA`, GPL-3.0) adds `OpenRA.Platforms.Null/NullPlatform.cs`, about 220 lines of no-op `IPlatform` / window / graphics / sound / font implementations. You run it with `dotnet OpenRA.dll Game.Mod=ra Game.Platform=Null Launch.Map=…`. **Adopt this.** It is tiny and self-contained.
- **Starting a bot-vs-bot match automatically.** `LaunchArguments` only offers `Launch.Map` (start a map), `Launch.Replay`, `Launch.Connect` and `Launch.Benchmark`. A **battle runner** is needed. It is a small C# entry point or patch that:
  - creates a local skirmish
  - assigns two bot or "plan" slots and makes the local client a spectator
  - sets `RandomSeed`
  - starts the game, waits for `GameOver`, writes a result JSON and exits
- **Speed.** The game loop sleeps to hold the timestep. RA's speeds run from `Timestep: 80` ms to `fastest: 20` ms (50 ticks/s, 2× normal). There is no "as fast as the CPU allows" mode for live games (replays have their own `ReplayTimestep`). Uncapping the loop for headless runs is a small patch to `Game.Loop` / `OrderManager.SuggestedTimestep`, but it is a patch you own.
- **Prior art:** **OpenRA-RL** (Hugging Face Space `openra-rl/openra-rl`, PyPI `openra-rl`) already runs a modified OpenRA headless at about 25 Hz. It adds an embedded gRPC bridge, a FastAPI layer and an MCP server with about 48 tools, so LLMs can play RA. It targets turn-by-turn agent control, the opposite of our one-shot model. Still, it shows the headless plumbing works on .NET 8 in Docker, and its replay-viewer script shows how to watch `.orarep` through Xvfb and noVNC. (A secondary write-up reports LLM agents there built economies but never fought. That is anecdotal, but it supports giving LLMs a plan abstraction instead of raw RTS controls.)

### 1.4 Deterministic replays

- OpenRA is lockstep and deterministic. `World.SharedRandom` is a Mersenne Twister seeded from the lobby's `RandomSeed`. `.orarep` files store the order stream plus metadata. Playback needs the **same engine build, mod version and map file**.
- **Important nuance for bots:** `ModularBot.Activate` returns immediately during replays, with the comment "Bot logic is not allowed to affect world state, and can only act by issuing orders… These orders are recorded in the replay." Bot ticks run inside `Sync.RunUnsynced` and use `world.LocalRandom`, which is **unseeded**. So:
  - A **bot-based executor** gives replays that are always exact, because its orders are recorded. But running the same plan again may diverge unless the executor avoids `LocalRandom` and other unsynced state.
  - A **synced executor** (map Lua, or a synced C# world trait) runs on every tick in every client **and again during replay playback**. The same plan, seed and build then give the same battle. The replay needs the map package that contains the plan.
- **Lua determinism gotcha:** OpenRA embeds Lua 5.1 (the `openra-rl` Dockerfile links `liblua5.1`). Never iterate `pairs()` over tables keyed by actors or other userdata, because their hash order depends on memory addresses. Use arrays, and never use `os.time` or `math.random`; use `Utils.RandomInteger`, which is synced.
- **Archive per battle:** `.oramap` (with plans), `.orarep`, engine commit, mod version and Docker image digest. Replays are version-locked, so keep old runner images for each season.
- **Viewers:** `.orarep` plays only inside the OpenRA client. Two options for a public league:
  1. **Video:** play the replay in a real or Xvfb client and capture it with ffmpeg (x11grab). Add an auto-camera ("director") that follows the fighting. **Recommended for the MVP.**
  2. **Web viewer:** a custom synced world trait dumps per-tick unit state and events to JSON, and a PixiJS viewer re-renders it with our sprites. More work, but it gives interactive, shareable replays and stats overlays.

### 1.5 How to inject an external plan: three options

| Option | How it works | Determinism / replay | Effort | Verdict |
|---|---|---|---|---|
| **A. Map Lua executor** | The plan JSON is compiled to a Lua table `PLAN_AXIS` / `PLAN_ALLIES` and written into a per-battle `.oramap` with `LuaScript: Scripts: executor.lua, plan_axis.lua, plan_allies.lua`. `executor.lua` runs a squad state machine using the Lua API | Synced, so same plan gives same battle. Replay needs that exact `.oramap` | **Lowest.** No C# beyond small API extensions | **MVP choice** |
| **B. Custom `IBot` trait (`PlanBot`)** | A C# `ModularBot`-style player trait reads plan JSON (path from a lobby option) and `QueueOrder`s `Order`s each tick. It can reuse `SquadManagerBotModule` code | Replay exact via recorded orders. Re-runs reproducible only if no `LocalRandom` or unsynced reads | Medium | Good if Lua hits limits |
| **C. Synced C# world trait** | Same as A but in C# (`ITick` world trait). The plan is loaded from a map-package file | Synced like A, typed, faster | Medium-high | Best long-term executor |

**Lua API available today** (from `OpenRA.Mods.Common/Scripting`; generated reference at docs.openra.net/en/release/lua):

- Actor movement and combat: `Move`, `AttackMove(cell, closeEnough)`, `Patrol`, `PatrolUntil(waypoints, fn)`, `Attack(actor, allowMove, forceAttack)`, `Hunt`, `Scatter`, `Stop`, `Wait`
- Actor state and transport: `Health` / `MaxHealth`, `IsDead`, `IsIdle`, `EnterTransport` / `UnloadPassengers`, tags, `GrantCondition` / `RevokeCondition`
- `Trigger.AfterDelay`, `OnDamaged`, `OnKilled`, `OnAllKilled`, `OnEnteredFootprint(cells)`, `OnEnteredProximityTrigger(pos, range)`
- `Map.ActorsInCircle` / `ActorsInBox`, `NamedActor`, `ActorsWithTag`, `LobbyOption`
- `Reinforcements.Reinforce` / `ReinforceWithTransport`
- `Utils.*`, including the synced `RandomInteger`

**Gaps that need small C# Lua extensions** (each roughly 20–100 lines, GPL):

1. **Attack-ground / area bombardment.** Lua `Attack` takes only an actor, so "artillery shells grid X for 60 s" needs a target-a-position call.
2. **Fog-honest queries.** No Lua method asks "can player P see actor/cell?" Without one, conditions like "if enemy enters zone Z" would cheat through the fog. Add `Player.CanSee(actor)` and `Player.IsVisibleCell(cell)`.
3. **Squad helpers** (optional in C#; easy in Lua too): centroid, strength %, "all within radius", nearest visible enemy.

**How hard is a plan executor?** It is a deterministic **interpreter of a small DSL**, not AI research:

- squad table (actor arrays), current phase, an order queue per squad
- a rule list evaluated every N ticks (for example every 25 ticks, about 1 s)
- order primitives mapped to Lua calls

Estimate: **about 1,000–1,800 lines of Lua** plus a Python/TS **validator and compiler** (JSON Schema → checked against the map's zones and the roster's unit types → Lua table). The hard parts are game-feel, not code:

- **Cohesion.** OpenRA units pathfind individually and have no formations. A squad "move" needs leash/regroup logic: move to the next leg, wait until 80% are within R cells, continue.
- **Engagement behaviour.** Attack-move vs move vs hold fire. A "hold" stance means `Stop` plus re-issuing guard when idle.
- **Order thrash.** Re-issue orders only on state change, not every evaluation.

### 1.6 Expressing squads and conditions: a protocol sketch

The engine publishes a **capabilities doc**, generated from the mod YAML and map, and the LLM returns:

```json
{
  "side": "axis",
  "squads": [
    {"id": "A", "units": {"panzer_iv": 4, "grenadier_squad": 2}, "deploy": "zone:north_woods"},
    {"id": "ART", "units": {"lefh18": 3}, "deploy": "zone:hill_112_rear"}
  ],
  "orders": {
    "A":   [{"do": "attack_move", "path": ["wp:bridge", "zone:village"], "stance": "aggressive", "regroup": true}],
    "ART": [{"do": "bombard", "target": "zone:village", "duration_s": 90, "start_s": 0}]
  },
  "triggers": [
    {"when": {"squad_strength_below": {"squad": "A", "pct": 40}}, "then": [{"squad": "A", "do": "retreat", "to": "zone:north_woods"}], "once": true},
    {"when": {"enemy_seen_in": "zone:bridge"}, "then": [{"squad": "ART", "do": "bombard", "target": "zone:bridge", "duration_s": 30}]},
    {"when": {"time_s_gte": 300, "and": {"zone_held": {"zone": "zone:village", "by": "self"}}}, "then": [{"squad": "A", "do": "hold", "at": "zone:village"}]}
  ]
}
```

How it maps onto OpenRA:

- **Zones and waypoints** are named map actors (waypoints and footprint cell sets).
- **Primitives:** `move`, `attack_move`, `hold`, `defend_area`, `bombard`, `retreat`, `regroup`, `follow`/`support <squad>`, `embark`/`disembark`.
- **Conditions:** time, squad strength %, squad arrived, enemy seen in zone (fog-honest), zone held/contested, casualty ratio, and other-squad state, combined with `and` / `or` / `not`.
- **Actions:** replace a squad's order list, append orders, or set a squad's stance.
- **Budget:** squads are bought from a per-scenario points budget, and the validator rejects plans over budget or with unknown zones.

The same protocol works unchanged on any engine below. **Keep it engine-agnostic.**

---

## 2. Alternatives under the same one-shot-plan requirements

| | **OpenRA (fork)** | **0 A.D. / Pyrogenesis** | **Spring:1944 on Spring/Recoil** | **Warzone 2100** | **OpenRA WW2 mods** |
|---|---|---|---|---|---|
| View | 2D sprites, top-down iso-ish | 3D | 3D | 3D | 2D |
| Engine licence | GPL-3.0 | GPL-2.0+ code, CC-BY-SA art | GPL-2.0+ engine | GPL (GitHub reports GPL-3.0) | GPL-3.0 code |
| Existing WW2 content | None usable (WW2-ish mods reuse RA assets) | None live (`pyrogenesis-1944` mod untouched since May 2020) | **Yes, full WW2 game:** GER/ITA/JPN/HUN/GBR/USSR/USA/SWE, infantry, towed and SP guns, artillery, tanks, aircraft | None (sci-fi, component-designed units) | RA.5, World at War, "RA+WW2 Evolved": alt-history RA, C&C assets |
| Asset licence trap | Avoid C&C assets | Art is CC-BY-SA (share-alike, commercial OK) | **S44 non-code assets are CC BY-NC 3.0** (non-commercial) | Own art needed | C&C assets (EA copyright) |
| Headless sim | Patch needed (Null platform from openra-rl, or Xvfb) | **Built in:** `-autostart-nonvisual` | **Built in:** Recoil headless binary ("only does the simulation… great for… AI vs AI") | `--autogame --skirmish=<json>` (reported 500× speed; **headless flag unverified**) | as OpenRA |
| Faster than real time | Patch needed | Yes (non-visual / RL stepping) | Yes (headless) | Yes (autogame) | as OpenRA |
| Deterministic replay | `.orarep` (lockstep) | `commands.txt` (lockstep) | demo files (input log, sync-checked) | `.wzrp` since 4.2 | as OpenRA |
| Plan-executor host | Map Lua / C# trait / IBot | **Python via RL interface (no fork)**, or JS AI / trigger scripts | Synced LuaRules gadget or LuaAI | JS AI / rules.js | as OpenRA |
| Formations / cohesion | None (build regroup logic) | **Native formations** | Unit-level; S44 has squads/suppression mechanics | None | — |
| Art cost to make our own | **Lowest:** 2D PNG sheets | High: 3D models + anims (PMD/DAE, actor XML) | High: 3D S3O models + anims | High: PIE models | — |
| Project activity | Very active | Active; **Release 28 "Boiorix" Feb 2026**, first non-alpha | Recoil very active (BAR). S44: 8 commits since 2025, last Aug 2026 | Active (4.6.x) | Hobby mods |

### 2.1 0 A.D.

- **Biggest advantage: no engine fork is needed to run a plan.** Since r23917 Pyrogenesis has an **RL interface**: `pyrogenesis -rl-interface=127.0.0.1:6000 -autostart-nonvisual …`, driven by the `zero_ad` Python client from the 0 A.D. repo. A Python plan executor can:
  - step the game
  - read state (and evaluate JS)
  - issue commands (walk, attack, formation moves)
  
  The engine records the commands in `commands.txt`, a deterministic lockstep replay whose first line is the game config. A Python executor is the easiest to write and test, and the replay does not depend on the executor.
- **Native formations** match "generals moving armies".
- **Against it:**
  - **No WW2 content.** It is an ancient-warfare game: melee, archers, siege. Gunfire, suppression, turreted tanks and indirect artillery would all be rebuilt in its JS simulation components.
  - **Every unit needs 3D models and animations.**
  - Delenda Est is an ancient-era overhaul, not WW2.
  - `pyrogenesis-1944` is a dormant WW2 tracking repo (last push 2020).
  - CC-BY-SA art is share-alike. Our own art is unaffected unless we derive from theirs.
- **Verdict:** excellent harness, wrong genre. Makes sense only if we accept building a 3D WW2 content set.

### 2.2 Spring / Recoil with Spring:1944

- **The only existing open-source WW2 RTS with real depth:**
  - many factions
  - towed guns, artillery, logistics and supply
  - infantry suppression
  - "thousands of units"
- **Engine (Recoil, the Spring fork behind Beyond All Reason):**
  - deterministic input-log demos
  - a **headless binary that only simulates**, explicitly meant for AI-vs-AI and for re-verifying games
  - a dedicated relay binary
  - `--background-window` for unattended rendering and capture
- **Executor:** a **synced LuaRules gadget** is the natural plan executor (deterministic, re-runs during demo playback).
- **Against it:**
  - **S44's non-code assets are CC BY-NC 3.0**, so the art cannot be used commercially. For a league that might monetise, the art must be replaced, which removes S44's main advantage.
  - It is 3D, so replacement art means S3O models.
  - The S44 wiki tells players to use **engine 105.0**. Whether current S44 runs cleanly on the latest Recoil is **(unverified)**, although 2026 commits (GL4 shaders, a Zero-K startbox merge) suggest maintenance continues.
- **Verdict:** fastest path to a WW2 **prototype or demo** if the league stays strictly non-commercial. Licence-blocked for a product.

### 2.3 Warzone 2100

- **Automation works:**
  - AI-vs-AI via `--skirmish=<json> --autogame`, which skips the menus, sets players to AI, runs at high speed and exits at game end
  - `.wzrp` replays since 4.2 (same version, map and mods required)
  - a JS scripting API that could host a plan executor
- **Against it:**
  - The game is built around base building, research and component-designed sci-fi units.
  - It is 3D, with no WW2 content.
  - A forum report says autogame sometimes ignored the JSON-specified AI (old, possibly fixed).
- **Verdict:** possible, but worse than OpenRA on content fit and art cost.

### 2.4 OpenRA-based WW2 mods

- No clean, open-licence WW2 OpenRA mod was found. **Red Alert .5** (1936-to-RA1 alternate history), **Red Alert: World at War**, **C&C Red Alert + WW2 Evolved**, and the WWI mod **The Great War** all depend on C&C/RA assets and alternate-history design.
- **WW3MOD** is the best *architecture* reference: no base building, suppression, off-map reinforcements, two factions, GPL-3.0. It is worth studying (its rules YAML, suppression traits) but not forking for art.

---

## 3. Recommendation

### 3.1 Answer to (1): is OpenRA the best engine to fork?

**Yes, among existing open-source engines, if we want a 2D, sprite-based, spectator-friendly WW2 battle with our own art.** It wins on:

- **Art cost.** 2D PNG sheets, which a Blender render-to-sprite pipeline produces cheaply.
- **Mature combat and pathfinding** driven by YAML (armour/`Versus`, ballistic artillery, turrets, cover, conditions for suppression and morale).
- **Lockstep determinism with seeded RNG and replays.**
- **A ready Lua mission API** that can host a plan executor without touching the C# simulation.
- **Precedents:** OpenHV (fully own-art total conversion), WW3MOD (battle-only realism mod), OpenRA-RL (headless Docker plus LLM control).

**The costs to accept:**

- GPL-3.0 executor code (our art and plan data can stay proprietary)
- headless and uncapped-speed patches
- a battle-runner entry point
- **no web replay**, so ship video first
- no formations (write regroup logic)
- a C# fork to rebase on each engine release
- upstream does not accept AI-agent contributions, so the fork is ours to maintain

**Where the alternatives win:** 0 A.D. wins on executor ergonomics (Python over the RL interface, no fork) and formations. Spring:1944 wins on existing WW2 depth. Both lose on 3D art cost, and S44 also on its NC licence.

**Versus the plan draft's "build our own sim" (Q5/Q13):** the one-shot-plan design **weakens** the main argument for our own sim. There is no live LLM loop to integrate, so OpenRA's lack of an external API stops mattering. What remains is a choice between buying mature pathfinding, combat, fog, rendering and replays (OpenRA) and buying full control and a web-native viewer (own sim). **Recommendation:** build the MVP on an OpenRA fork with a **synced Lua executor**, and keep the **plan protocol and capabilities doc engine-agnostic** so that moving later to a C# synced trait, or to our own sim, does not change the LLM side.

### 3.2 MVP scope

- One map, about 64×64 to 96×96 cells. Custom WW2 tileset kept minimal: grass, road, forest, river/bridge, village.
- Two factions (Germany, USA), each with about 6 unit types: rifle squad, MG team, AT gun or bazooka team, medium tank, tank destroyer/heavy tank, howitzer. Optionally halftracks.
- No economy and no base building. Armies are bought from a points budget and spawned in deploy zones.
- Plan protocol v0 as in §1.6, plus a validator/compiler, a Lua executor, and fog-honest conditions.
- A headless runner in Docker: plans + seed in, result JSON + `.oramap` + `.orarep` out. A determinism CI test runs the same inputs twice and compares world-hash/sync logs.
- Replay export: an MP4 rendered from the `.orarep` with an auto-camera, plus a per-tick event/stat JSON for commentary and overlays.

### 3.3 Effort estimate

One engineer comfortable with C#, Lua and Python, plus placeholder art. Ranges are calendar weeks of focused work.

| Workstream | Tasks | Estimate |
|---|---|---|
| 0. Spike / de-risk | Build `bleed` + Mod SDK; port the Null platform from `yxc20089/OpenRA`; run a stock-RA skirmish headless; hand-write a Lua plan on RA assets; confirm a re-run gives the same result | **1 wk** |
| 1. Headless battle runner | C# launch path (local skirmish, 2 plan slots, spectator host, seed, start, GameOver → result JSON, exit); uncapped tick loop; Dockerfile (.NET 8 + Lua 5.1); artifact bundling | **1.5–2.5 wks** |
| 2. WW2 mod (rules) | Fork Mod SDK; strip economy/production; 2 factions × ~6 units in YAML (weapons, armour, `Versus`, vision, turret, prone/cover); suppression/morale via conditions (crib from WW3MOD); win condition (annihilation / objective hold / time limit) | **2–3 wks** |
| 2b. WW2 art | Placeholder pass (simple renders, about 12 units + tileset + UI): **2 wks**. Production-quality sprites, infantry animations and tileset: **+4–8 wks or outsourced** (long pole, can run in parallel) | **2 wks (placeholder)** |
| 3. Plan protocol + executor | JSON Schema + capabilities-doc generator (from YAML + map zones); validator/compiler → Lua; `executor.lua` (squads, orders, regroup, stances, trigger engine); C# Lua extensions (attack-ground, fog-honest visibility, squad helpers) | **3–4 wks** |
| 4. Replay export | Xvfb + ffmpeg replay capture; simple auto-director (follow the biggest engagement); synced event-log trait (kills, squad strength, zone control) → JSON | **1.5–2.5 wks** |
| 5. Integration & QA | LLM prompt harness (rules + capabilities → plan), sample plans, determinism CI, balance sanity runs (mirror matches), docs | **1–2 wks** |
| **Total MVP** | | **≈ 12–17 weeks solo with placeholder art** (about 3–4 months). About 8–10 weeks with two engineers splitting {runner + replay} and {mod + executor}. Production art adds about 4–8 weeks unless outsourced in parallel. |

For comparison (rough, from the plan draft's own-sim path): a Python sim with a PixiJS viewer of similar scope is likely **10–14 weeks**. It would be weaker in pathfinding, fog and combat feel, but have a native web replay. The OpenRA path buys better-looking battles sooner and costs a GPL C# fork and video-only replays at first.

### 3.4 Key risks and mitigations

1. **Squads string out and look dumb.** Write regroup/leash logic early (spike week), and use simple maps with wide lanes.
2. **Lua determinism mistakes** (`pairs` over actor keys, unsynced randomness). Add a lint rule and run the CI double-run hash check on every executor change.
3. **Fog cheating through script queries.** Expose only fog-honest condition primitives to the plan DSL.
4. **Engine upgrades break the fork and replays.** Pin to one release per season, and archive the runner image digest with every battle.
5. **Art budget.** Lock the unit list and sprite specs (facings, frames, size) in week 1, and outsource early.
6. **GPL scope.** Keep the executor and runner GPL in a public repo. Keep plans, assets, balance YAML and the league backend separate.

### 3.5 Suggested next step

Run the **1-week spike** (workstream 0) before committing. Exit criteria:

- a headless run in Docker at more than 2× real time
- the same plan + seed giving an identical replay hash twice
- a 4-squad hand-written plan with one "below 40% retreat" trigger visibly executing in the rendered replay

If the spike fails on cohesion or determinism, fall back to the own-sim path in the plan draft. The plan protocol carries over unchanged.

---

## Sources

**OpenRA (primary)**
- OpenRA engine repo (`bleed`, read at `b70cab2`): https://github.com/OpenRA/OpenRA
  - `IBot` interface: https://github.com/OpenRA/OpenRA/blob/bleed/OpenRA.Game/Traits/TraitsInterfaces.cs
  - `ModularBot`: https://github.com/OpenRA/OpenRA/blob/bleed/OpenRA.Mods.Common/Traits/Player/ModularBot.cs
  - Squad bot modules: https://github.com/OpenRA/OpenRA/tree/bleed/OpenRA.Mods.Common/Traits/BotModules
  - Lua scripting API source: https://github.com/OpenRA/OpenRA/tree/bleed/OpenRA.Mods.Common/Scripting
  - Game loop / platform init: https://github.com/OpenRA/OpenRA/blob/bleed/OpenRA.Game/Game.cs
  - Launch arguments: https://github.com/OpenRA/OpenRA/blob/bleed/OpenRA.Game/Support/LaunchArguments.cs
  - Dedicated launch script: https://github.com/OpenRA/OpenRA/blob/bleed/launch-dedicated.sh
  - PNG sprite loader: https://github.com/OpenRA/OpenRA/blob/bleed/OpenRA.Mods.Common/SpriteLoaders/PngSheetLoader.cs
  - RA mod game speeds / formats: https://github.com/OpenRA/OpenRA/blob/bleed/mods/ra/mod.yaml
- Releases: https://github.com/OpenRA/OpenRA/releases
- Dedicated server wiki: https://github.com/OpenRA/OpenRA/wiki/Dedicated-Server
- Modding guide: https://github.com/OpenRA/OpenRA/wiki/Modding-Guide
- Map scripting wiki: https://github.com/OpenRA/OpenRA/wiki/Map-scripting
- Triggers wiki: https://github.com/OpenRA/OpenRA/wiki/Triggers
- Lua API reference: https://docs.openra.net/en/release/lua/
- Docs repo (generated trait reference): https://github.com/OpenRA/docs
- Mod SDK (licence terms for code vs data): https://github.com/OpenRA/OpenRAModSDK
- Mod SDK getting started: https://github.com/OpenRA/OpenRAModSDK/wiki/Getting-Started
- About OpenRA: https://www.openra.net/about/
- Forum, commercial standalone on the SDK: https://forum.openra.net/viewtopic.php?p=316871

**OpenRA ecosystem**
- OpenHV (own-art total conversion, PngSheet): https://github.com/OpenHV/OpenHV
- WW3MOD (battle-only realism conversion): https://github.com/WW3MOD/2023
- OpenRA-RL Space (README, Dockerfile, entrypoint, replay viewer): https://huggingface.co/spaces/openra-rl/openra-rl
- OpenRA-RL engine fork with Null platform: https://github.com/yxc20089/OpenRA
- OpenRA-Bench: https://huggingface.co/spaces/openra-rl/OpenRA-Bench
- OpenRA-RL LLM write-up (anecdotal "no combat" result): https://m.thepaper.cn/newsDetail_forward_33072909
- WW2-flavoured OpenRA mods:
  - https://www.moddb.com/mods/red-alert-5
  - https://www.moddb.com/mods/openra-red-alert-world-at-war
  - https://www.moddb.com/mods/cncraww2e
  - https://www.moddb.com/mods/openra-the-great-war-wwi-mod

**C&C asset status**
- EA Red Alert source (GPL, no assets): https://github.com/electronicarts/CnC_Red_Alert
- Coverage of the Feb 2025 source release: https://techpowerup.com/333300/ea-makes-command-conquer-source-code-public
- heise coverage: https://heise.de/-10302304

**0 A.D.**
- RL getting started (r23917, zero_ad, zero_ad_rl): https://trac.wildfiregames.com/wiki/GettingStartedReinforcementLearning
- `zero_ad` Python client (rl-interface, commands.txt): https://gitea.wildfiregames.com/Cayleb-Ordo/0ad/src/commit/f6348b9617180f66bc33efc424b9a01ab3d23d93/source/tools/rlclient/python
- Man page (`-autostart-nonvisual`, `-rl-interface`, replay flags): https://mankier.com/6/0ad
- Release 28 "Boiorix": https://play0ad.com/?p=5185
- Release 28 on Wikipedia: https://en.wikipedia.org/wiki/0_A.D._(video_game)
- Delenda Est (ModDB): https://www.moddb.com/mods/0-ad-delenda-est
- Delenda Est (GitHub): https://github.com/JustusAvramenko/delenda_est
- pyrogenesis-1944 (dormant WW2 mod): https://github.com/0ADMods/pyrogenesis-1944
- Forum, modern-era mods: https://wildfiregames.com/forum/topic/27760-modern-times-in-0ad/

**Spring / Recoil / Spring:1944**
- Recoil engine: https://github.com/beyond-all-reason/RecoilEngine
- Recoil headless & dedicated guide: https://github.com/beyond-all-reason/RecoilEngine/blob/master/doc/site/content/docs/guides/getting-started/headless-and-dedicated.md
- Recoil netcode overview: https://beyond-all-reason.github.io/spring/articles/netcode-overview
- Spring:1944 repo: https://github.com/spring1944/spring1944
- Spring:1944 licence (GPL Lua, CC BY-NC 3.0 other content): https://github.com/spring1944/spring1944/blob/master/docs/License.txt
- Spring:1944 wiki (engine 105.0): https://github.com/spring1944/spring1944/wiki

**Warzone 2100**
- Repo: https://github.com/Warzone2100/warzone2100
- Scripting doc: https://github.com/Warzone2100/warzone2100/blob/master/doc/Scripting.md
- Replays feature: https://wz2100.net/news/new-feature-replays/
- Forum, AI vs AI with `--skirmish` / `--autogame`: https://forums.wz2100.net/viewtopic.php?p=136591
- Forum, AI tournament script: https://forums.wz2100.net/viewtopic.php?p=141631
