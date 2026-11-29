# Agentius Tokenius League — Work Split

Team: **Akezhan**, **Shamil**, **Batyr**

Based on [`atl-plan-draft.md`](atl-plan-draft.md). Tasks are cut small (about ½–3 days each) so everyone can work across every area: the fork, the plan pipeline, the website, and ops.

## Owners

| Phases | Owner |
|---|---|
| 1 Engine fork, 2 Plan protocol | **Akezhan** |
| 3 LLM pipeline, 4 Replays & media | **Shamil** |
| 5 Website, 6 Ops & first card | **Batyr** |
| 0 Spike, F1 fixture | shared — per the Phase 0 tracks |

## How to pick

1. Pick any task whose **Depends on** tasks are done (or that has none).
2. Write your name in **Owner** and set **Status** to `in progress`. Commit or edit the doc so the others see it.
3. When it's done, set **Status** to `done` and link the PR in **Notes**.
4. Keep the assigned track through the first internal fight. Rotate reviewers, then revisit ownership after the milestone.
5. Tasks marked 🔸 depend on a **TBD** decision in the plan (Q14, Q15, Q33–Q36). They can be picked, but settle the decision first.

Status values: `todo` · `in progress` · `review` · `done` · `blocked`

---

## Phase 0 — Spike: does OpenRA work for us? (≈1 week) 🔸 Q33

Goal: prove headless runs, deterministic replays, and a scripted plan executing before committing to OpenRA.

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| S1 | Build OpenRA `bleed` + Mod SDK locally; run a stock Red Alert skirmish | – | Akezhan | done | bleed `b70cab2` + Mod SDK repointed to the same commit; .NET 10 (`brew install dotnet@10`). Run `./utility.sh --update-mod release-20250330 --apply --yes` on the SDK. Notes: `openra-spike/S1-notes.md` |
| S2 | Run an AI-vs-AI skirmish on a dedicated server, no graphics | S1 | Akezhan | done | Stock engine, no code changes: dedicated server + Python lobby driver + one spectator client as bot controller (`Server.EnableSingleplayer=True`). Server has no graphics, but the client still opens a window until S3's Null platform. Seed not settable via lobby (S8). Server replay usable for S9. Notes + scripts: `openra-spike/S2-notes.md`, `openra-spike/S2/` |
| S3 | Port the Null platform from `yxc20089/OpenRA` so the game runs fully headless | S1 | Akezhan | done | `Game.Platform=Null`: no SDL/GL/OpenAL/FreeType loaded. Added `Launch.Bots`, `Launch.MaxTicks`, `Launch.ExitOnGameOver` + `launch-headless.sh`. Branch `headless-null-platform` @ `7ae02fdfc6` (local worktree `openra-spike/OpenRA-headless`, not pushed). Runs at real-time speed; natural GameOver path untested until S4. Notes: `openra-spike/S3-notes.md` |
| S4 | Patch the tick loop to run uncapped (target >2× real time) | S3 | Akezhan | done | `Launch.Uncapped` (headless only): ≈120–130× real time, a full ~32-min bot game in ~19 s. Capped vs uncapped give identical sync hashes with seeds pinned. Natural GameOver tested: winner printed, exit 0, replay has `FinalGameTick` + `Outcome`. Branch `s4-uncapped` @ `ad95daed33` (local only). Notes: `openra-spike/S4-notes.md` |
| S5 | Dockerfile for the headless runner (.NET 10 + Lua — bleed targets net10.0) | S3 | Akezhan | done | Multi-stage .NET 10 image (SDK build → runtime), no SDL/GL/OpenAL/FreeType; Lua 5.1 ships via NuGet. RA freeware content downloaded at build time, SHA1-checked. linux/arm64 native + linux/amd64 (emulated) both exit 0 with finalized replay. ~106 MB compressed / 404 MB unpacked; per-arch digest stable. Runtime: colima. Branch `s5-docker` @ `6fd30cf7f6` (local only; needs rebase onto S4). Follow-ups for R4: pin base images by digest, cache the content zip with SHA-256. Notes: `openra-spike/S5-notes.md` |
| S6 | Hand-write a Lua script: 4 squads move to waypoints and attack on stock RA units | S1 | Akezhan | done | Lua map script on stock build (no engine edits): `PLAN` data table (4 squads × waypoint legs: move / attack_move / hunt / hold) + generic executor polling in `Tick()`, legs wait for slowest unit, `SquadStrength` helper, `Hooks.OnSquadTick` ready for S7. Squads win in 2 GUI runs (log-verified). Two runs diverged (unseeded `RandomSeed`) — S8 must pin the seed. Notes: `openra-spike/S6-notes.md` |
| S7 | Add one trigger to the S6 script: squad below 40% strength retreats | S6 | Akezhan | done | Trigger is data: `triggers=[{id, when={strength_below=0.40}, do={kind='move', to='Rally'}}]` (1:1 with JSON). Fires once, takes the squad over (Stop → do-order), state active → triggered → holding. Verified in 2 GUI runs: alpha broke in an 8-man Defend-stance ambush at 0.38 → retreated → held at Rally while others won. Gotcha: Lua Tick output stops when the win objective completes. Tick-exact repeat needs S8's seed. Notes: `openra-spike/S7-notes.md` |
| S8 | Run the S7 fixture twice with the same seed in Docker. Verify the trigger fires, compare results and sync hashes, and measure >2× real-time speed | S4, S5, S7 | Akezhan | done | PASS on all 5 criteria. S7 retreat fixture headless in Docker (`openra-headless:int`, `--network none`): Seed=12345 ×2 Docker + host → exit tick 2553, sync hash 587868520, all 36 `[S7]` lines byte-identical, 0/851 replay frames differ. Seed=999 differs; host == Docker. 31–39× real time in Docker (engine), ~8.5 s per battle end-to-end. Notes: `openra-spike/S8-notes.md` |
| S9 | Prototype MP4 rendering with a known-good replay, then render the S8 replay | S8 for acceptance | Akezhan | done | PASS. Docker (Xvfb + Mesa + ffmpeg) renders replays to MP4 unattended with a `ReplayDirector` auto-camera (`Launch.ReplaySpeed/Camera/Zoom/ExitDelay`, sim-neutral). Acceptance: S8 seed-12345 replay → 720p MP4 at ~3.75×, 851/851 frames, no desync, `[S7]` lines identical to S8, retreat visible on screen at 00:50; 7.3 MB, 35 s render. Full 31.7-min game at 8× → 240 s. Notes: `openra-spike/S9-notes.md`, `S9-acceptance-notes.md` |
| S10 | Spike write-up: pass/fail on each criterion + go/no-go on OpenRA | S5, S7, S8, S9 | Akezhan | done | **GO on OpenRA.** All 3 exit criteria PASS. Report: [`spike-report.md`](spike-report.md). All spike engine work consolidated on branch `spike-final` @ `3e86d04777` (local, not pushed yet). |

### Running Phase 0 with three people

Assign one person to each track on day one. Keep these owners through the first internal fight and rotate reviewers.

| Track | Spike week | After the spike |
|---|---|---|
| A | Pin the OpenRA build and document setup (S1), then own headless, speed, and Docker (S3–S5) | Engine, mod, map, and runner |
| B | Own the shared fixture (F1) and develop the scripted demo and trigger on the graphical build (S6–S7) | Plan protocol, executor, validation, and LLM pipeline |
| C | Start MP4 rendering with a known-good replay (S9), explore the dedicated server (S2), and prototype the fight page with fixture data | Replay publishing, website, and card operations |

**F1, day one.** B drafts a versioned fixture with a scenario, two plans, a result that supports draws, and replay metadata with artifact references. A and C review it. C can start the website prototype once F1 and the web scaffold are ready.

**Midweek checkpoint.** Check whether S3 will unblock the Docker run in time. If it slips, C helps A after the render prototype works. A and B run S8 together once the Docker image and trigger script are ready, then C renders that run’s replay for S9. All three review the evidence for the day-five S10 decision.

## Phase 1 — Game engine fork (WW2 mod)

### 1A. Mod setup & rules 🔸 Q15

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| M1 | Create the mod from the Mod SDK; pin the engine version | S10 | Akezhan | todo | |
| M2 | Strip economy, production and base building from the mod | M1 | Akezhan | todo | |
| M3 | Spawn armies in deploy zones from a scenario file (points-budget roster) | M2 | Akezhan | todo | |
| M4 | Germany faction: infantry units in YAML (rifle squad, MG team, AT team) | M1 | Akezhan | todo | |
| M5 | Germany faction: vehicles and artillery in YAML (medium tank, heavy tank, howitzer) | M1 | Akezhan | todo | |
| M6 | USA faction: infantry units in YAML | M1 | Akezhan | todo | |
| M7 | USA faction: vehicles and artillery in YAML | M1 | Akezhan | todo | |
| M8 | Weapons, armour types and damage table (`Versus`) | M4–M7 | Akezhan | todo | |
| M9 | Suppression / morale via conditions (crib from WW3MOD) | M4, M6 | Akezhan | todo | |
| M10 | Per-unit **point value** (used for balance and for the win condition) | M4–M7 | Akezhan | todo | |
| M11 | Win condition: time limit → side with the lower % of starting army value loses | M10 | Akezhan | todo | |
| M12 | Fog of war during the battle (line of sight only) 🔸 Q34 | M1 | Akezhan | todo | |

### 1B. Map & art 🔸 Q36

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| A1 | Minimal tileset: grass, road, forest, river/bridge, village (placeholder) | M1 | Akezhan | todo | |
| A2 | First map (~64–96 cells) with deploy zones for both sides 🔸 Q15 | A1 | Akezhan | todo | |
| A3 | Placeholder sprites: German units | M1 | Akezhan | todo | |
| A4 | Placeholder sprites: USA units | M1 | Akezhan | todo | |
| A5 | Sprite spec doc (facings, frames, sizes) for future production art | A3 | Akezhan | todo | |

### 1C. Headless battle runner

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| R1 | Battle entry point: load map + 2 plans + seed, start with no lobby | S10 | Akezhan | todo | |
| R2 | On game over, write a result JSON (winner, army value % per side, duration) and exit | R1, M11 | Akezhan | todo | |
| R3 | Save replay file + map alongside the result | R1 | Akezhan | todo | |
| R4 | Production Docker image (.NET 10) for the runner, with the image digest stored per battle | R1, S5 | Akezhan | todo | |
| R5 | Determinism CI: run the same inputs twice on every change, compare hashes | R3 | Akezhan | todo | |

## Phase 2 — Plan protocol & executor 🔸 Q14

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| P1 | Plan protocol v0: JSON Schema (squads, waypoints, orders, stances) | – | Akezhan | todo | |
| P2 | Add conditional triggers to the schema (strength %, enemy spotted, area taken, timer) | P1 | Akezhan | todo | |
| P3 | 3–5 hand-written example plans that cover every feature | P2 | Akezhan | todo | |
| P4 | Validator: schema check + semantic checks (unknown units, off-map points, bad squad refs) | P2 | Akezhan | todo | |
| P5 | Compiler: validated JSON plan → Lua | P4 | Akezhan | todo | |
| P6 | `executor.lua`: squads + move/attack/hold orders | P5, S6 | Akezhan | todo | |
| P7 | `executor.lua`: squad regroup / leash logic (no formations in OpenRA) | P6 | Akezhan | todo | |
| P8 | `executor.lua`: trigger engine evaluating conditions each tick | P6 | Akezhan | todo | |
| P9 | Fog-honest condition primitives (only what the side can see) | P8, M12 | Akezhan | todo | |
| P10 | Lua determinism lint (no `pairs` over actors, no unsynced randomness) | P6 | Akezhan | todo | |
| P11 | End-to-end: example plans run in the runner and produce a replay | P8, R2 | Akezhan | todo | |

## Phase 3 — LLM pipeline (Python harness)

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| L1 | Capabilities doc generator: unit stats from YAML + map zones → text for the prompt | M8, A2 | Shamil | todo | |
| L2 | Scenario file format: armies, map, time limit, historical context | – | Shamil | todo | |
| L3 | Prompt builder: rules + capabilities + full info (map, both armies, enemy positions) | F1 to start; L1, L2, P2 for acceptance | Shamil | todo | |
| L4 | LLM client with model registry and weight classes (frontier / lightweight) | – | Shamil | todo | |
| L5 | Cost tracking + hard stop at $10/month | L4 | Shamil | todo | |
| L6 | Plan generation: one call per side → validator → store the plan | L3, L4, P4 | Shamil | todo | |
| L7 | Failure flow: invalid plan → notify the team (Slack/Telegram/email), no auto-repair | L6 | Shamil | todo | |
| L8 | Evaluator LLM: propose balanced armies for a historical matchup using point values | L4, M10 | Shamil | todo | |
| L9 | Human sign-off step for each scenario (armies + map) before planning opens | L8 | Shamil | todo | |
| L10 | Battle job: validated plans → runner → result + replay stored | L6, R4 | Shamil | todo | |

## Phase 4 — Replays & media 🔸 Q35

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| V1 | Replay → MP4 render in Docker (Xvfb + ffmpeg) | R3, S9 | Shamil | todo | |
| V2 | Auto-camera: follow the biggest engagement | V1 | Shamil | todo | |
| V3 | Event log from the battle (kills, squad strength, zone control) → JSON | R1 | Shamil | todo | |
| V4 | Overlay on the video: names of the two models, army value bars, timer | V1, V3 | Shamil | todo | |
| V5 | Upload the rendered video to storage / video host | V1 | Shamil | todo | |

## Phase 5 — Website

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| W1 | Pick the web stack + hosting; scaffold the repo | – | Batyr | todo | |
| W2 | Database schema: users, fights, cards, bets, token balances | W1 | Batyr | todo | |
| W3 | Auth (sign up / log in) | W1 | Batyr | todo | |
| W4 | Fight card page: ATL number, headline + prelims, models, weight class | W1, F1 to start; W2 for acceptance | Batyr | todo | |
| W5 | Fight page: scenario, both armies, map preview | W4 | Batyr | todo | |
| W6 | Show both LLM plans on the fight page the day before the fight | W5, F1 to start; L6 for acceptance | Batyr | todo | |
| W7 | Weekly Agentius Token allowance + weekly reset job | W2 | Batyr | todo | |
| W8 | Betting: place a bet on the winner, closes at fight time | W5, W7 | Batyr | todo | |
| W9 | Parimutuel payout after the result, with refunds for postponed fights | W8, F1 to start; L10 for acceptance | Batyr | todo | |
| W10 | Weekly prediction leaderboard | W9 | Batyr | todo | |
| W11 | Premiere: replay video unlocks at the scheduled fight time | W5, F1 to start; V5 for acceptance | Batyr | todo | |
| W12 | Results + benchmark table: model win/loss record by weight class | W1, F1 to start; L10 for acceptance | Batyr | todo | |
| W13 | Admin page: create cards, sign off scenarios, postpone a fight | W4, L9 | Batyr | todo | |
| W14 | Landing page explaining the league | W1 | Batyr | todo | |

## Phase 6 — Ops & first fight card

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| O1 | Weekly scheduler: day-before plan generation, validation, and publication → private official run and replay staging → close betting and release replay and result at fight time | L10, W11 | Batyr | todo | |
| O2 | Postpone flow: broken plan at fight time → move to next card, refund bets | O1, W9 | Batyr | todo | |
| O3 | Monitoring and alerts for failed runs | O1 | Batyr | todo | |
| O4 | Pick models for the first card (cheap models, matched weight classes) | L4 | Batyr | todo | |
| O5 | Write the first 3–4 historical scenarios (1 headline + prelims) | L2, L8 | Batyr | todo | |
| O6 | Dry-run one approved internal fight through plan publication, premiere, result, and test settlement | O1, O2, L9, W6, W9, W12 | Batyr | todo | |
| O7 | Dry-run the full card with internal bets, then launch ATL 101 🎉 | O6, O5 | Batyr | todo | |

---

## First internal fight

Keep the workstreams moving in parallel with F1. Use real upstream outputs for integration acceptance. Before O6, agree on draw settlement, empty winning pools, and postponements across the weekly reset. Exercise those cases and verify that settlement retries cannot duplicate payouts or refunds. Once the fixture-backed site works, C can help with a bounded map or placeholder asset task if it is holding up integration.
