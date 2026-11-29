# Agentius Tokenius League — Work Split

Team: **Akezhan**, **Shamil**, **Batyr**

Based on [`atl-plan-draft.md`](atl-plan-draft.md). Tasks are cut small (about ½–3 days each) so everyone can work across every area: the fork, the plan pipeline, the website, and ops.

## How to pick

1. Pick any task whose **Depends on** tasks are done (or that has none).
2. Write your name in **Owner** and set **Status** to `in progress`. Commit or edit the doc so the others see it.
3. When it's done, set **Status** to `done` and link the PR in **Notes**.
4. Try to rotate areas: if your last task was in the fork, consider the website or the pipeline next.
5. Tasks marked 🔸 depend on a **TBD** decision in the plan (Q14, Q15, Q33–Q36). They can be picked, but settle the decision first.

Status values: `todo` · `in progress` · `review` · `done` · `blocked`

---

## Phase 0 — Spike: does OpenRA work for us? (≈1 week) 🔸 Q33

Goal: prove headless runs, deterministic replays, and a scripted plan executing before committing to OpenRA.

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| S1 | Build OpenRA `bleed` + Mod SDK locally; run a stock Red Alert skirmish | – | Akezhan | done | bleed `b70cab2` + Mod SDK repointed to the same commit; .NET 10 (`brew install dotnet@10`). Run `./utility.sh --update-mod release-20250330 --apply --yes` on the SDK. Notes: `openra-spike/S1-notes.md` |
| S2 | Run an AI-vs-AI skirmish on a dedicated server, no graphics | S1 | | todo | |
| S3 | Port the Null platform from `yxc20089/OpenRA` so the game runs fully headless | S1 | | todo | |
| S4 | Patch the tick loop to run uncapped (target >2× real time) | S3 | | todo | |
| S5 | Dockerfile for the headless runner (.NET 10 + Lua — bleed targets net10.0) | S3 | | todo | |
| S6 | Hand-write a Lua script: 4 squads move to waypoints and attack on stock RA units | S1 | | todo | |
| S7 | Add one trigger to the S6 script: squad below 40% strength retreats | S6 | | todo | |
| S8 | Determinism check: same script + seed run twice gives an identical replay/sync hash | S4, S6 | | todo | |
| S9 | Render one replay to MP4 (Xvfb + ffmpeg) to see the result | S2 | | todo | |
| S10 | Spike write-up: pass/fail on each criterion + go/no-go on OpenRA | S5, S7, S8, S9 | | todo | |

### Running Phase 0 with three people

**S1 is the bottleneck**: everything depends on it, and everyone needs a working build anyway. All three do **S1 on day 1**, each on their own machine, helping each other through setup issues. Then split into three independent tracks and pick one each:

| Track | Tasks | Proves | Fits | Days |
|---|---|---|---|---|
| **A — Headless & speed** | S3 → S4 → S5 | Runs with no graphics, faster than real time, in Docker | C# / infra | 2–4 |
| **B — Plan scripting** | S6 → S7 | A Lua script moves squads and fires a "below 40% → retreat" trigger | Lua / game logic | 2–4 |
| **C — Server & video** | S2 → S9 | AI-vs-AI on a dedicated server; replay renders to MP4 | tooling / video | 2–3 |

Track B develops on the normal graphical build, so it doesn't wait for Track A.

**Converge:**
- **S8 (≈ day 4):** A and B pair up — needs A's uncapped runner (S4) and B's script (S6). Same script + seed twice → compare hashes.
- **S10 (day 5):** all three. C starts drafting early, since C's track finishes first.

```
Day 1      S1 ×3 (everyone builds)
Day 2–3    A: S3→S4   B: S6→S7   C: S2→S9
Day 4      A: S5  +  A&B: S8   C: helps the slowest track
Day 5      S10 together → go / no-go
```

**Main risk — S3** (porting the headless platform from `yxc20089/OpenRA`): least defined, and it blocks S4, S5 and S8. Give it to the strongest C# person. When C finishes S9, C helps Track A rather than starting Phase 1 — the go/no-go is still pending.

## Phase 1 — Game engine fork (WW2 mod)

### 1A. Mod setup & rules 🔸 Q15

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| M1 | Create the mod from the Mod SDK; pin the engine version | S10 | | todo | |
| M2 | Strip economy, production and base building from the mod | M1 | | todo | |
| M3 | Spawn armies in deploy zones from a scenario file (points-budget roster) | M2 | | todo | |
| M4 | Germany faction: infantry units in YAML (rifle squad, MG team, AT team) | M1 | | todo | |
| M5 | Germany faction: vehicles and artillery in YAML (medium tank, heavy tank, howitzer) | M1 | | todo | |
| M6 | USA faction: infantry units in YAML | M1 | | todo | |
| M7 | USA faction: vehicles and artillery in YAML | M1 | | todo | |
| M8 | Weapons, armour types and damage table (`Versus`) | M4–M7 | | todo | |
| M9 | Suppression / morale via conditions (crib from WW3MOD) | M4, M6 | | todo | |
| M10 | Per-unit **point value** (used for balance and for the win condition) | M4–M7 | | todo | |
| M11 | Win condition: time limit → side with the lower % of starting army value loses | M10 | | todo | |
| M12 | Fog of war during the battle (line of sight only) 🔸 Q34 | M1 | | todo | |

### 1B. Map & art 🔸 Q36

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| A1 | Minimal tileset: grass, road, forest, river/bridge, village (placeholder) | M1 | | todo | |
| A2 | First map (~64–96 cells) with deploy zones for both sides 🔸 Q15 | A1 | | todo | |
| A3 | Placeholder sprites: German units | M1 | | todo | |
| A4 | Placeholder sprites: USA units | M1 | | todo | |
| A5 | Sprite spec doc (facings, frames, sizes) for future production art | A3 | | todo | |

### 1C. Headless battle runner

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| R1 | Battle entry point: load map + 2 plans + seed, start with no lobby | S10 | | todo | |
| R2 | On game over, write a result JSON (winner, army value % per side, duration) and exit | R1, M11 | | todo | |
| R3 | Save replay file + map alongside the result | R1 | | todo | |
| R4 | Production Docker image (.NET 10) for the runner, with the image digest stored per battle | R1, S5 | | todo | |
| R5 | Determinism CI: run the same inputs twice on every change, compare hashes | R3 | | todo | |

## Phase 2 — Plan protocol & executor 🔸 Q14

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| P1 | Plan protocol v0: JSON Schema (squads, waypoints, orders, stances) | – | | todo | |
| P2 | Add conditional triggers to the schema (strength %, enemy spotted, area taken, timer) | P1 | | todo | |
| P3 | 3–5 hand-written example plans that cover every feature | P2 | | todo | |
| P4 | Validator: schema check + semantic checks (unknown units, off-map points, bad squad refs) | P2 | | todo | |
| P5 | Compiler: validated JSON plan → Lua | P4 | | todo | |
| P6 | `executor.lua`: squads + move/attack/hold orders | P5, S6 | | todo | |
| P7 | `executor.lua`: squad regroup / leash logic (no formations in OpenRA) | P6 | | todo | |
| P8 | `executor.lua`: trigger engine evaluating conditions each tick | P6 | | todo | |
| P9 | Fog-honest condition primitives (only what the side can see) | P8, M12 | | todo | |
| P10 | Lua determinism lint (no `pairs` over actors, no unsynced randomness) | P6 | | todo | |
| P11 | End-to-end: example plans run in the runner and produce a replay | P8, R2 | | todo | |

## Phase 3 — LLM pipeline (Python harness)

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| L1 | Capabilities doc generator: unit stats from YAML + map zones → text for the prompt | M8, A2 | | todo | |
| L2 | Scenario file format: armies, map, time limit, historical context | – | | todo | |
| L3 | Prompt builder: rules + capabilities + full info (map, both armies, enemy positions) | L1, L2, P2 | | todo | |
| L4 | LLM client with model registry and weight classes (frontier / lightweight) | – | | todo | |
| L5 | Cost tracking + hard stop at $10/month | L4 | | todo | |
| L6 | Plan generation: one call per side → validator → store the plan | L3, L4, P4 | | todo | |
| L7 | Failure flow: invalid plan → notify the team (Slack/Telegram/email), no auto-repair | L6 | | todo | |
| L8 | Evaluator LLM: propose balanced armies for a historical matchup using point values | L4, M10 | | todo | |
| L9 | Human sign-off step for each scenario (armies + map) before planning opens | L8 | | todo | |
| L10 | Battle job: validated plans → runner → result + replay stored | L6, R4 | | todo | |

## Phase 4 — Replays & media 🔸 Q35

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| V1 | Replay → MP4 render in Docker (Xvfb + ffmpeg) | R3, S9 | | todo | |
| V2 | Auto-camera: follow the biggest engagement | V1 | | todo | |
| V3 | Event log from the battle (kills, squad strength, zone control) → JSON | R1 | | todo | |
| V4 | Overlay on the video: names of the two models, army value bars, timer | V1, V3 | | todo | |
| V5 | Upload the rendered video to storage / video host | V1 | | todo | |

## Phase 5 — Website

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| W1 | Pick the web stack + hosting; scaffold the repo | – | | todo | |
| W2 | Database schema: users, fights, cards, bets, token balances | W1 | | todo | |
| W3 | Auth (sign up / log in) | W1 | | todo | |
| W4 | Fight card page: ATL number, headline + prelims, models, weight class | W2 | | todo | |
| W5 | Fight page: scenario, both armies, map preview | W4 | | todo | |
| W6 | Show both LLM plans on the fight page the day before the fight | W5, L6 | | todo | |
| W7 | Weekly Agentius Token allowance + weekly reset job | W2 | | todo | |
| W8 | Betting: place a bet on the winner, closes at fight time | W5, W7 | | todo | |
| W9 | Parimutuel payout after the result, with refunds for postponed fights | W8, L10 | | todo | |
| W10 | Weekly prediction leaderboard | W9 | | todo | |
| W11 | Premiere: replay video unlocks at the scheduled fight time | W5, V5 | | todo | |
| W12 | Results + benchmark table: model win/loss record by weight class | L10 | | todo | |
| W13 | Admin page: create cards, sign off scenarios, postpone a fight | W4, L9 | | todo | |
| W14 | Landing page explaining the league | W1 | | todo | |

## Phase 6 — Ops & first fight card

| ID | Task | Depends on | Owner | Status | Notes |
|---|---|---|---|---|---|
| O1 | Weekly scheduler: day-before planning run → validation → fight-time battle + premiere | L10, W11 | | todo | |
| O2 | Postpone flow: broken plan at fight time → move to next card, refund bets | O1, W9 | | todo | |
| O3 | Monitoring and alerts for failed runs | O1 | | todo | |
| O4 | Pick models for the first card (cheap models, matched weight classes) | L4 | | todo | |
| O5 | Write the first 3–4 historical scenarios (1 headline + prelims) | L2, L8 | | todo | |
| O6 | Dry-run full week with internal bets only | O1, O5 | | todo | |
| O7 | Launch ATL 101 🎉 | O6 | | todo | |

---

## Starting points (no dependencies)

Pick any of these on day one: **S1**, **P1**, **L2**, **L4**, **W1**.

Good parallel start for three people: one on the spike (**S1 → S6**), one on the plan protocol (**P1 → P4**), one on the website scaffold or the LLM client (**W1** or **L4**).
