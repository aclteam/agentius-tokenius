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
| S4 | Patch the tick loop to run uncapped (target >2× real time) | S3 | Akezhan | done | PASS. `Launch.Uncapped` (headless only): ≈120–130× real time, full ~32-min bot game in ~19 s; capped vs uncapped give identical sync hashes; natural GameOver exits 0 with finalized replay. Branch `s4-uncapped` @ `ad95daed33` (local only, in `spike-final`). Notes: `openra-spike/S4-notes.md` |
| S5 | Dockerfile for the headless runner (.NET 10 + Lua — bleed targets net10.0) | S3 | Akezhan | done | PASS. Multi-stage .NET 10 image, no SDL/GL/OpenAL/FreeType, Lua 5.1 via NuGet; linux/arm64 + amd64 exit 0 with finalized replay; ~106 MB compressed, per-arch digest stable. Branch `s5-docker` @ `6fd30cf7f6` (local only; merged into `spike-integration` with S4). R4 follow-ups: pin base images by digest, SHA-256 the content zip. Notes: `openra-spike/S5-notes.md` |
| S6 | Hand-write a Lua script: 4 squads move to waypoints and attack on stock RA units | S1 | Akezhan | done | PASS (log-verified; human visual check pending). Stock build, no engine edits: `PLAN` data table (4 squads × waypoint legs) + generic `Tick()` executor; squads win in 2 GUI runs. No branch — `openra-spike/S6/`. Unseeded runs diverge → fixed by `Launch.Seed` (INT). Notes: `openra-spike/S6-notes.md` |
| S7 | Add one trigger to the S6 script: squad below 40% strength retreats | S6 | Akezhan | done | PASS (log-verified; human visual check pending). Data-driven trigger `{when:{strength_below:0.40}, do:{kind:'move',to:'Rally'}}` (1:1 with JSON); alpha broke at 0.38 → retreated → held at Rally in 2 GUI runs. No branch — `openra-spike/S7/src/s7-retreat.lua`. Notes: `openra-spike/S7-notes.md` |
| S8 | Run the S7 fixture twice with the same seed in Docker. Verify the trigger fires, compare results and sync hashes, and measure >2× real-time speed | S4, S5, S7 | Akezhan | done | PASS 5/5. Image `openra-headless:int` from `spike-integration` @ `e78ad85be6` (`Launch.Seed` + deterministic game-over exit), `--network none`: Seed=12345 ×2 Docker + host → tick 2553, hash 587868520, 36 `[S7]` lines identical, 0/851 replay frames differ; Seed=999 differs; host == Docker; 31–39× in Docker, ~8.5 s/battle. Notes: `openra-spike/S8-notes.md`, `INT-notes.md` |
| S9 | Prototype MP4 rendering with a known-good replay, then render the S8 replay | S8 for acceptance | Akezhan | done | PASS. `ReplayDirector` auto-camera + `docker-render/` (Xvfb + Mesa + ffmpeg) on branch `spike-final` @ `3e86d04777` (local only). S8 seed-12345 replay → 720p MP4, 851/851 frames, no desync, `[S7]` lines identical, retreat on screen at 00:50 (agent-checked frames; human viewing pending); 7.3 MB in 35 s. Notes: `openra-spike/S9-notes.md`, `S9-acceptance-notes.md` |
| S10 | Spike write-up: pass/fail on each criterion + go/no-go on OpenRA | S5, S7, S8, S9 | Akezhan | done | **Recommendation: GO on OpenRA** — all 3 exit criteria PASS; GO accepted by Akezhan on 2026-12-06. `spike-final` is pushed to the private `akezhanmussa/openra-atl`. Write-up: [`engine-research/spike-writeup.md`](engine-research/spike-writeup.md) |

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
| M1 | Create the mod from the Mod SDK; pin the engine version | S10 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| M2 | Strip economy, production and base building from the mod | M1 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| M3 | Spawn armies in deploy zones from a scenario file (points-budget roster) | M2 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| M4 | Germany faction: infantry units in YAML (rifle squad, MG team, AT team) | M1 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| M5 | Germany faction: vehicles and artillery in YAML (medium tank, heavy tank, howitzer) | M1 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| M6 | USA faction: infantry units in YAML | M1 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| M7 | USA faction: vehicles and artillery in YAML | M1 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| M8 | Weapons, armour types and damage table (`Versus`) | M4–M7 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| M9 | Suppression / morale via conditions (crib from WW3MOD) | M4, M6 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| M10 | Per-unit **point value** (used for balance and for the win condition) | M4–M7 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| M11 | Win condition: time limit → side with the lower % of starting army value loses | M10 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| M12 | Fog of war during the battle (line of sight only) 🔸 Q34 | M1 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |

### 1B. Map & art 🔸 Q36

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| A1 | Minimal tileset: grass, road, forest, river/bridge, village (placeholder) | M1 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| A2 | First map (~64–96 cells) with deploy zones for both sides 🔸 Q15 | A1 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| A3 | Placeholder sprites: German units | M1 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| A4 | Placeholder sprites: USA units | M1 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |
| A5 | Sprite spec doc (facings, frames, sizes) for future production art | A3 | Akezhan | done | branch p1-mod (local) @ 4740377d55; see ATL-MOD-NOTES.md |

### 1C. Headless battle runner

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| R1 | Battle entry point: load map + 2 plans + seed, start with no lobby | S10 | Akezhan | done | fork `p1-runner` @ `8d4cf2db59` (local); `engine/runner/`. Map + 2 plans + seed, no lobby. |
| R2 | On game over, write a result JSON (winner, army value % per side, duration) and exit | R1, M11 | Akezhan | done | fork `p1-runner` @ `8d4cf2db59` (local); `engine/runner/`. `result.json` per `result.schema.json`; `AtlBattle` is the only judge. |
| R3 | Save replay file + map alongside the result | R1 | Akezhan | done | fork `p1-runner` @ `8d4cf2db59` (local); `engine/runner/`. Saves `replay.orarep` + `map.oramap`. |
| R4 | Production Docker image (.NET 10) for the runner, with the image digest stored per battle | R1, S5 | Akezhan | done | fork `p1-runner` @ `8d4cf2db59` (local); `engine/runner/`. Image digest stored per battle. Local image only, not in a registry; native amd64 untested. |
| R5 | Determinism CI: run the same inputs twice on every change, compare hashes | R3 | Akezhan | done | Passing CI [run](https://github.com/akezhanmussa/openra-atl/actions/runs/47697619017) in the private `akezhanmussa/openra-atl` (`p1-runner` @ `dbf4804b86`, Linux amd64, host + Docker). Triggers on fork pushes only: after changes in this repo, run `engine/runner/ci.sh` or re-run the workflow. |

## Phase 2 — Plan protocol & executor 🔸 Q14

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| P1 | Plan protocol v0: JSON Schema (squads, waypoints, orders, stances) | – | Akezhan | done | engine/plan-protocol, b59e6e9/b45f1b8 |
| P2 | Add conditional triggers to the schema (strength %, enemy spotted, area taken, timer) | P1 | Akezhan | done | engine/plan-protocol, b59e6e9/b45f1b8 |
| P3 | 3–5 hand-written example plans that cover every feature | P2 | Akezhan | done | engine/plan-protocol, b59e6e9/b45f1b8 |
| P4 | Validator: schema check + semantic checks (unknown units, off-map points, bad squad refs) | P2 | Akezhan | done | engine/plan-protocol, b59e6e9/b45f1b8 |
| P5 | Compiler: validated JSON plan → Lua | P4 | Akezhan | done | engine/plan-protocol, b59e6e9/b45f1b8 |
| P6 | `executor.lua`: squads + move/attack/hold orders | P5, S6 | Akezhan | done | engine/executor, 9b090f6; p1-exec @ 7c174ec7db (local) |
| P7 | `executor.lua`: squad regroup / leash logic (no formations in OpenRA) | P6 | Akezhan | done | engine/executor, 9b090f6; p1-exec @ 7c174ec7db (local) |
| P8 | `executor.lua`: trigger engine evaluating conditions each tick | P6 | Akezhan | done | engine/executor, 9b090f6; p1-exec @ 7c174ec7db (local) |
| P9 | Fog-honest condition primitives (only what the side can see) | P8, M12 | Akezhan | done | fork `p1-exec` @ `9daa8947f5` (local); `engine/executor`. Trigger conditions respect fog; the `hunt` order does not (Q34). |
| P10 | Lua determinism lint (no `pairs` over actors, no unsynced randomness) | P6 | Akezhan | done | engine/plan-protocol, b59e6e9/b45f1b8 |
| P11 | End-to-end: example plans run in the runner and produce a replay | P8, R2 | Akezhan | done | `engine/runner/examples` run to result + replay. The `plan-protocol` example plans use placeholder IDs and were not run. |

## Phase 3 — LLM pipeline (Python harness)

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| L1 | Capabilities doc generator: unit stats from YAML + map zones → text for the prompt | M8, A2 | Shamil | review | The generator reads resolved OpenRA actor and weapon rules and map markers. CLI and L3 prompt integration tests passed with representative fixtures. Verification against the M8 and A2 assets on `p1-mod` is pending. |
| L2 | Scenario file format: armies, map, time limit, historical context | – | Shamil | done | Version 1 JSON loader and example fixture with placeholder engine asset IDs ([`8bafcac`](https://github.com/akezhanmussa/agentius-tokenius/commit/8bafcac)). Seven automated loader tests passed (`d70b804`). |
| L3 | Prompt builder: rules + capabilities + full info (map, both armies, enemy positions) | L1, L2, P2 for acceptance | Shamil | review | L6 uses the prompt builder with the plan schema, scenario context, capabilities, and both armies' starting zones. Fixture tests passed. Verify both plans with a real ATL scenario and capabilities generated from its map and unit rules. |
| L4 | LLM client with model registry and weight classes (frontier / lightweight) | – | Shamil | done | One-shot OpenRouter client and explicit model registry for both weight classes. Mocked client tests passed. [Commit `53be755`](https://github.com/akezhanmussa/agentius-tokenius/commit/53be755) |
| L5 | Cost tracking + hard stop at $10/month | L4 | Shamil | done | Shared SQLite ledger reserves against the $10 UTC monthly cap and settles reported costs. Automated tests cover blocking, persistence, and missing billing data. A live OpenRouter billing check for L4 and L5 is deferred. [Commit `8bafcac`](https://github.com/akezhanmussa/agentius-tokenius/commit/8bafcac) |
| L6 | Plan generation: one call per side → validator → store the plan | L3, L4, P4 | Shamil | review | One call per side on the success path, with P4 validation and publication of both plans together. Tested with mock completions. |
| L7 | Failure flow: invalid plan → notify the team (Slack/Telegram/email), no auto-repair | L6 for integration | Shamil | review | L6 calls the notifier once and aborts a rejected attempt. The Telegram adapter is tested with mock delivery. Live group delivery is pending configuration. |
| L8 | Evaluator LLM: propose balanced armies for a historical matchup using point values | L4, M10 | Shamil | review | Proposes rosters from a supplied points catalog and checks factions, deployment zones, point budgets, and point difference. Tested with mock completions. |
| L9 | Human sign-off step for each scenario (armies + map) before planning opens | L8 | Shamil | review | Planning requires reviewer approval tied to the exact scenario. A change to the map or rosters requires fresh approval. |
| L10a | Saved or generated plans to a private MP4 | L6, L10, V1 | Shamil | review | [GitHub build fddf705](https://github.com/akezhanmussa/agentius-tokenius/commit/fddf705bfdca4b336a5009d301f3e30d843a0268) and [verified video run](https://github.com/akezhanmussa/agentius-tokenius/actions/runs/49405802191). Saved Crossroads plans matched GitLab sync hash 81309072. [Rerun guide](plan-video.md). Paid planning and official O6 remain unverified. |
| L10 | Battle job: validated plans → runner → result + replay stored | L6, R4 | Shamil | review | Saved battle claims run through the runner adapter with context checks, a single-run reservation, and verified artifacts. Mock runner tests passed. A live run needs the matching engine or image and an approved scenario. |

## Phase 4 — Replays & media 🔸 Q35

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| V1 | Replay → MP4 render in Docker (Xvfb + ffmpeg) | R3, S9 | Shamil | review | `engine/render/` adds Docker capture of R3 artifacts. The media command is tested with mocked Docker calls. Live acceptance with a graphical ATL image and real replay is deferred. |
| V2 | Auto-camera: follow the biggest engagement | V1 | Shamil | review | The wrapper forwards the camera setting to the fork's S9 ReplayDirector. Visual acceptance with the matching graphical build and a real replay is deferred. |
| V3 | Event log from the battle (kills, squad strength, zone control) → JSON | R1 | Shamil | review | Runner-generated maps record roster unit losses, squad strength, and occupancy for areas used by plan triggers. The runner exports event and strength JSON. Verify live telemetry and determinism with the ATL build. |
| V4 | Overlay on the video: names of the two models, army value bars, timer | V1, V3 | Shamil | review | Media command consumes runner strengths and burns the ASS overlay into the captured MP4 with FFmpeg. Docker orchestration tested with mocks. Verify tick-zero alignment on a real render. |
| V5 | Upload the rendered video to storage / video host | V1 | Shamil | review | Media command uploads to the battle's private replay key and writes the website staging payload. Mocked delivery passed. Verify with private storage and a rendered replay. |

### Phase 4b — Cinematic visuals

Optional polish for the demo video, not on the critical path. Plan: [`cinematic-round2-plan.md`](cinematic-round2-plan.md), results and limits: [`cinematic-fx.md`](cinematic-fx.md). Fork branches live in the private engine fork.

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| C1 | Hillclimb harness: render a battle, score and compare looks (`demo/hillclimb.sh`) | V1 | Akezhan | done | Unit tests pass (`demo/hillclimb/tests`). Human A/B stays the judge. |
| C2 | Post-grade script (`demo/post_grade.py`) | V1 | Akezhan | review | Unit tests pass. The ffmpeg filter graph has not been run: the host has no ffmpeg. |
| C3 | FX phase 1: explosions, wrecks, blood | R1 | Akezhan | done | Fork branch `atl-fx-cinematic` @ `af93ca78ba`. Determinism check passed (`sync_hash=226835676`); the Docker mode was not run. |
| C4 | Round 2 WP1: camera, post-process pass, stills | C3 | Akezhan | review | Fork `atl-r2-wp1` @ `735422be70`. Frames not accepted. |
| C5 | Round 2 WP2: town terrain and decor | C3 | Akezhan | review | Fork `atl-r2-wp2` @ `d4d702e361`, `e90ed16dde`. Frames not accepted. |
| C6 | Round 2 WP3: oblique unit art | C3 | Akezhan | review | Fork `atl-r2-wp3` @ `347a221401`. Frames not accepted. |
| C7 | Round 2 WP4: blood and FX variation | C3 | Akezhan | review | Fork `atl-r2-wp4` @ `a702adf17b`. Frames not accepted. |
| C8 | Round 2 integration | C4-C7 | Akezhan | in progress | Fork branch `atl-fx-round2` (worktree `OpenRA-r2int`). Needs determinism, `make check` and a render of the merged build. |
| C9 | Camera director (shot choice and framing) | C8 | Akezhan | todo | Not started. |

## Phase 5 — Website

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| W1a | Read-only public frontend on GitHub Pages | W1 | Batyr | blocked | [Build c6c5eb8](https://github.com/akezhanmussa/agentius-tokenius/commit/c6c5eb8db38f10daac99bc6660f5188ebbbfbbcc) passed. [Deploy](https://github.com/akezhanmussa/agentius-tokenius/actions/runs/49409156731) returned 404. A Pages manager must enable GitHub Actions as the source before rerunning. |
| W1 | Pick the web stack + hosting; scaffold the repo | – | Batyr | done | [c8439c0](https://github.com/akezhanmussa/agentius-tokenius/commit/c8439c0): React/TypeScript + Vinext scaffold in `web/`; Worker/Sites hosting target; type/build/health checks pass. [Stack decision](web-stack.md). Deployment pending. |
| W2 | Database schema: users, fights, cards, bets, token balances | W1 | Batyr | done | D1 migration for users/sessions, cards/fights, bets and an auditable weekly ledger. Local migration and Worker checks pass. |
| W3 | Auth (sign up / log in) | W1 | Batyr | done | Handle/passphrase signup, login and logout with hashed sessions and role checks. Local Worker checks pass. |
| W4 | Fight card page: ATL number, headline + prelims, models, weight class | W1, F1 to start; W2 for acceptance | Batyr | review | D1-backed headline/prelim cards tested. Confirm the team’s shared F1 handoff. |
| W5 | Fight page: scenario, both armies, map preview | W4 | Batyr | review | Scenario v1 armies and private-bucket map previews are implemented. Verify a real approved map and roster on the card. |
| W6 | Show both LLM plans on the fight page the day before the fight | W5, F1 to start; L6 for acceptance | Batyr | review | Both plans publish behind the 24-hour gate. Real L6 outputs pending. |
| W7 | Weekly Agentius Token allowance + weekly reset job | W2 | Batyr | done | 100-token Monday UTC allowance with one grant per account and a weekly ledger, checked locally. |
| W8 | Betting: place a bet on the winner, closes at fight time | W5, W7 | Batyr | review | Server-enforced betting window, one bet per user per fight, and transactional debits. Competing bets checked locally. |
| W9 | Parimutuel payout after the result, with refunds for postponed fights | W8, F1 to start; L10 for acceptance | Batyr | review | Parimutuel payouts and refunds are transactional and idempotent. Draws, empty winning pools and refunds crossing Monday verified locally. Real L10 result acceptance pending. |
| W10 | Weekly prediction leaderboard | W9 | Batyr | review | Weekly net prediction leaderboard verified with test settlement. Real settlement acceptance pending. |
| W11 | Premiere: replay video unlocks at the scheduled fight time | W5, F1 to start; V5 for acceptance | Batyr | review | Private R2 replay with release gate and byte-range serving. V5 replay acceptance pending. |
| W12 | Results + benchmark table: model win/loss record by weight class | W1, F1 to start; L10 for acceptance | Batyr | review | Results and model records include draws and group by weight class. Real L10 result acceptance pending. |
| W13 | Admin page: create cards, sign off scenarios, postpone a fight | W4, L9 | Batyr | review | Admin creates and publishes cards, signs off a map/roster and postpones fights. Team L9 handoff pending. |
| W14 | Landing page explaining the league | W1 | Batyr | done | [c8439c0](https://github.com/akezhanmussa/agentius-tokenius/commit/c8439c0): responsive landing page, illustrative order selector, format and rules. Verified desktop/400px mobile, order switching, anchor navigation, and keyboard rule activation. No invented F1 matches or live betting. |
| W15 | Reveal website UI elements as they enter the viewport | W1 | Batyr | done | [Viewport animation](../web/app/components/viewport-reveal.tsx) prepares page content before paint and keeps the shared header and footer outside the animation. Type check, production build, and League Worker checks passed. |
| W16 | Keep the theme icon in sync on page changes | W1 | Batyr | done | [Theme toggle](../web/app/components/theme-toggle.tsx) uses the page's theme before hydration. Initial markup, saved and system theme behavior, TypeScript, production build, and League Worker checks passed. |
| W17 | Add model entities and public profiles | W2 | Batyr | done | [Model profiles](../web/app/models/[slug]/page.tsx) link from matchups, chart legends, and results. The migration preserves existing fight IDs and model identifiers. Production build, migration, League Worker checks, and seeded preview passed. |
| W18 | Add model standings and refresh the leaderboard layout | W17 | Batyr | done | The [leaderboard](../web/app/leaderboard/page.tsx) shows model records by weight class alongside weekly player rankings. Type check, production build, League Worker checks, and seeded profile links passed. |
| W19 | Stagger viewport entrances from top to bottom | W15 | Batyr | done | The [shared animation](../web/app/components/viewport-reveal.tsx) staggers visible rows and caps the wait on long lists. Timing checks, type check, production build, and League Worker checks passed. |
| W20 | Reveal each page element only once | W19 | Batyr | done | The [shared animation](../web/app/components/viewport-reveal.tsx) stops watching elements once seen. Scroll re-entry, focus, reduced motion, type check, production build, and League Worker checks passed. |

## Phase 6 - Ops & first fight card

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| O1 | Weekly scheduler: day-before plan generation, validation, and publication → private official run and replay staging → close betting and release replay and result at fight time | L10, W11 | Batyr | review | Worker scheduler and authenticated pipeline contract exercise the full clocked flow locally. Connect L6/L10/V5 for official use. |
| O2 | Postpone flow: broken plan at fight time → move to next card, refund bets | O1, W9 | Batyr | review | Missed premieres and manual postponement refund the original bets and reserve a slot on the next draft card. Verify with upstream outputs. |
| O3 | Monitoring and alerts for failed runs | O1 | Batyr | review | Admin incidents, structured logs and optional webhook delivery are implemented. Set the team receiver and verify delivery in staging. |
| O4 | Pick models for the first card (cheap models, matched weight classes) | L4 | Batyr | done | Four low-cost lightweight model IDs selected and loaded by the existing registry. [ATL 101 proposal](../web/ops/atl-101/README.md). |
| O5 | Write the first 3–4 historical scenarios (1 headline + prelims) | L2, L8 | Batyr | review | Three L2-format historical drafts are ready. Resolve engine assets and obtain evaluator-balanced rosters via L8. [ATL 101 proposal](../web/ops/atl-101/README.md). |
| O6 | Dry-run one approved internal fight through plan publication, premiere, result, and test settlement | O1, O2, L9, W6, W9, W12 | Batyr | blocked | Isolated Worker dry run passed with fixture artifacts. Official one-fight acceptance requires the upstream jobs, an approved scenario and a published replay. |
| O7 | Dry-run the full card with internal bets, then launch ATL 101 🎉 | O6, O5 | Batyr | blocked | Isolated three-fight card exercised. Full official rehearsal and public launch wait on O6 and approved ATL 101 rosters. |

---

## First internal fight

Keep the workstreams moving in parallel with F1. Use real upstream outputs for integration acceptance. Before O6, agree on draw settlement, empty winning pools, and postponements across the weekly reset. Exercise those cases and verify that settlement retries cannot duplicate payouts or refunds. Once the fixture-backed site works, C can help with a bounded map or placeholder asset task if it is holding up integration.
