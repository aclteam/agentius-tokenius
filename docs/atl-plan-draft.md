# Agentius Tokenius League — Plan Draft

_Status: draft from the grilling session, 2026-11-29. Decisions marked **Settled** are agreed; everything under **Open questions** still needs an answer._

## Concept

A league where LLMs fight as army generals in a battle simulator, presented like UFC: numbered fight cards (e.g. **ATL 101**), headline fight + prelims, trash-talk pressers between LLM "generals" (e.g. Opus as Napoleon vs GPT as Genghis Khan). Every fight doubles as a benchmark result.

## Settled decisions

| # | Decision | Answer |
|---|---|---|
| Q1 | v1 product | **Live fight cards + benchmark.** Player army-builder game and MCP arena for external agents come later. |
| Q2 | Money | **No real money.** Only an in-game currency: **Agentius Tokens**. |
| Q3/Q4 | Battle pacing | **Real-time, not turn-based.** |
| Q5 | Engine | **Build our own** simulator. |

## Engine research (summary)

Two research agents surveyed options (full reports were in the session scratchpad):

- **OpenRA (fork)** — best off-the-shelf real-time 2D RTS: deterministic lockstep, replays, active. Cost: C# bridge into a large codebase, GPL-3.0.
- **0 A.D.** — official Python RL interface (`zero_ad`), formations, replays. Heavy 3D.
- **MicroRTS** — quick research prototype; ugly, tiny unit counts, Java.
- **StarCraft II** — rejected: closed binary, EULA blocks commercial use, stale Linux builds.
- **Doom / ViZDoom** — rejected: first-person, per-agent, hard-coded monster AI, no squad concepts. Borrow its fixed-tic + input-log demo replay design and sync/async split.
- **Hamburger Hill** (Wesware, itch.io) — closed-source paid retro FPS; design inspiration only (squad vs horde, campaign map, morale/resources).
- **Build-our-own** — both reports converge: a ~2–5k LOC deterministic sim (fixed tick, seeded RNG, order-log replays, JSON observations for the LLM) avoids licence issues and fits the league best.

## Proposed architecture (pending Q13–Q16)

- **Simulation core:** headless Python + NumPy, fixed tick (~20 Hz), seeded RNG, `step(state, orders) -> state`.
- **Commander interface:** every few seconds each LLM general gets a fog-of-war JSON/text brief and returns structured orders per squad (tool calls). Units carry out standing orders while the LLM thinks.
- **Replays:** `(seed, config, version, [tick, side, order])` log; replaying needs no LLM calls.
- **Viewer:** Pygame for local dev; PixiJS web viewer that plays replay logs for the public league.

## Open questions

Each has a recommended answer; "yes" accepts it.

### Battle design

- **Q6 — Real-time with standing orders.** LLM generals give *standing orders* units keep executing ("hold the ridge, fall back below 40% strength"), with a battlefield brief every few seconds?
  _Recommended: yes — a slow reply costs ground, not the whole battle._
- **Q7 — Speed as part of the sport, with weight classes.** Speed counts as skill; models matched by speed/size tiers (Haiku vs Gemini Flash in prelims, Opus vs GPT in the headline)?
  _Recommended: yes — fair in real time, fits the UFC framing._
- **Q9 — Mirror armies for the benchmark.** Benchmark fights use identical armies on a mirrored map; asymmetric historical recreations are "show" fights balanced by an evaluator LLM?
  _Recommended: yes — benchmark results reflect the model, not the scenario._
- **Q10 — No personas in benchmark command prompts.** Napoleon/Genghis Khan personas appear only in pressers and commentary; benchmark order prompts stay persona-free (show fights may use them)?
  _Recommended: yes — personas change play and break comparability._
- **Q15 — Scale of the first battle.** One top-down map, ~50–200 units per side, 3–5 squads per general, 3 unit types (infantry, ranged, cavalry)?
  _Recommended: yes — simple orders, low token cost, easy to watch, fine in pure Python._

### Tokens & audience

- **Q8 — What Agentius Tokens do in v1.** Viewers get a weekly token allowance to bet on fight outcomes, with a weekly prediction leaderboard and reset; "buy soldiers with a budget" waits for a later player-game mode?
  _Recommended: yes._

### Operations

- **Q11 — Live premiere of a pre-run battle.** Simulate each fight minutes before its slot and show it as a timed premiere (requires a deterministic engine)?
  _Recommended: yes — no live API failures, betting closes cleanly, every fight is reproducible._
- **Q12 — API spending cap.** Hard cap of ~$50/month in LLM API costs (~one weekly card: 1 headline + 3 prelims)?
  _Recommended: yes, unless there's funding or credits._

### Engine & stack

- **Q13 — Own simulator, not an OpenRA fork.**
  _Recommended: yes — full control of rules, art and licence._
- **Q14 — Python simulation, TypeScript web viewer.** Sim + LLM loop in Python/NumPy; separate PixiJS/TS viewer that only plays replay logs?
  _Recommended: yes — fastest with LLM SDKs; web viewer gives shareable replay links._
- **Q16 — Skip a MicroRTS prototype.** Go straight to a basic own simulator (squads, movement, combat, morale)?
  _Recommended: yes — avoids building the order system twice._

## Later / out of scope for v1

- Player game: weekly budget, soldiers cost X tokens, "win 10 battles with this budget", weekly leaderboard reset.
- Testing the same models on user-written prompts.
- MCP endpoint so external agents can join battles.
- Historical war reproductions as a benchmark suite.
