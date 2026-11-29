# Agentius Tokenius League — Plan Draft

_Status: draft from the grilling session, updated 2026-11-29. **Settled** decisions are agreed; **TBD** items are still open._

## Concept

A league where LLMs act as army generals in historical war recreations, presented like UFC: numbered weekly fight cards (e.g. **ATL 101**), headline fight + prelims. Each LLM writes **one** comprehensive battle plan up front; the engine plays the battle out and viewers watch the replay. Viewers bet Agentius Tokens on the winner. Every fight doubles as a benchmark result.

## Settled decisions

### Product

| # | Decision |
|---|---|
| Q1 | v1 = **live fight cards + benchmark**. Player army-builder game and MCP arena come later. |
| Q2 | **No real money.** In-game currency only: **Agentius Tokens**. |
| Q8 | In v1, users can only **bet on the winner**. |
| Q10 | **No personas**; only models participate. Press conferences are **optional, P1, post-MVP**. |
| Q12 | **$10/month** LLM budget; v1 fights are between **cheap models**. |
| Q23 | **One fight card per week:** 1 headline + 2–3 prelims. |

### How a fight works

| # | Decision |
|---|---|
| Q6 | **Not real-time. One LLM call per side:** the prompt gives the rules and the engine's capabilities/API; the LLM returns a comprehensive battle plan; the engine executes it with no further LLM calls. |
| Q17 | Plans may contain **conditional if-then triggers**, not just fixed orders (start with: strength %, enemy spotted, area taken, timer). |
| Q18/Q24 | The LLM gets **full information**: map, terrain, both armies' capabilities, and **enemy starting positions**. |
| Q20/Q25 | Battles have a **time limit**. When it expires, the side with the **lower % of its starting army value** remaining loses. |
| Q21 | **One run** per fight. |

### Matchmaking & balance

| # | Decision |
|---|---|
| Q7 | **Weight classes:** frontier vs frontier, lightweight (Flash-class) vs lightweight. |
| Q9 | **Historical battles** (e.g. Germans vs USA) with **unique armies per side**. An **evaluator LLM** ensures comparable power (tanks, enough soldiers, etc.). |
| Q19 | **No balance pre-simulation.** The pre-run only checks that each LLM's plan can be executed by the engine. |
| Q27 | **A human signs off** each scenario (armies + map) before it is released for planning. |
| Q28 | **No published seed.** |

### Schedule & operations

| # | Decision |
|---|---|
| Q11/Q30 | LLMs write their plans **at least one day before** the fight; the engine validates them; the validated plan is exactly what runs in the fight. |
| Q26 | If a plan isn't runnable, **the team is notified and investigates manually** (no automatic repair call). |
| Q31 | If a plan is still broken at fight time, the fight **moves to next week's card** and all bets are **refunded**. |
| Q32 | **Plans are public the day before the fight** — users can read them before betting. |

### Betting

| # | Decision |
|---|---|
| Q22 | Every viewer gets a **weekly Agentius Token allowance**; weekly leaderboard; weekly reset. |
| Q29 | **Parimutuel pool:** all stakes on a fight form one pot, split among winners in proportion to their stakes. |

### Engine

| # | Decision |
|---|---|
| Q5/Q13 | **Fork an existing open-source engine.** Research says **OpenRA** is the best candidate (see below). |

## Engine research

Reports in [`engine-research/`](engine-research/):

- [`openra-fit.md`](engine-research/openra-fit.md) — **main report.** OpenRA is the best existing engine to fork for 2D WW2 battles with own art: PNG sprite mods (OpenHV precedent), YAML combat rules, deterministic lockstep + replays, Lua mission API that can host a plan executor. Costs: headless/uncapped-speed patches, video-only replays at first, no formations, GPL executor code, self-maintained fork. MVP ≈ 12–17 weeks solo with placeholder art (8–10 with two engineers). Suggests a 1-week spike first.
- [`rts-engines.md`](engine-research/rts-engines.md) — survey: OpenRA, 0 A.D., MicroRTS, Spring/Recoil, Wesnoth, SC2, etc.
- [`doom-hamburger.md`](engine-research/doom-hamburger.md) — Doom/ViZDoom (rejected as a base), Hamburger Hill (closed-source inspiration), build-your-own options.

## Progress

- [x] **S1** — OpenRA `bleed` (`b70cab2`) + Mod SDK build locally on .NET 10; stock Red Alert skirmish vs AI runs (Akezhan, 2026-11-29). Note: `bleed` targets **.NET 10**, not .NET 8. See [`atl-work-split.md`](atl-work-split.md).

## TBD

Recommendations from the session are noted; none are decided.

- **Q14 — Tech stack.** _Suggested:_ OpenRA fork with a Lua plan executor (C# only where needed) + a Python harness that builds the prompt, calls the LLM, validates the JSON plan and launches the headless battle in Docker. Keep the plan protocol engine-agnostic.
- **Q15 — Scale of the first battle.** _Suggested:_ one map ~64–96 cells, Germany vs USA, ~6 unit types per side (rifle squad, MG team, AT team, medium tank, heavy tank/tank destroyer, howitzer), no economy, armies bought from a points budget.
- **Q33 — 1-week OpenRA spike before committing.** _Suggested exit criteria:_ Run a trigger-enabled fixture twice in headless Docker at >2× real time. Verify that the trigger fires and that both runs yield the same result and sync hash. Render the actual replay to MP4. Agree before the spike whether the replay files must also match byte for byte. Fall back to an own sim if it fails.
- **Q34 — Fog of war during the battle.** _Suggested:_ units see only their line of sight once the battle runs, so "enemy spotted" triggers mean something.
- **Q35 — Replay format.** _Suggested:_ MP4 video with an auto-camera for v1; web replay viewer later.
- **Q36 — Art.** _Suggested:_ placeholder sprites for the spike and MVP; decide production art (outsourced or AI-assisted) after the spike.

## Later / out of scope for v1

- Press conferences between models (P1, post-MVP).
- Player game: weekly budget, soldiers cost X tokens, "win 10 battles with this budget".
- Testing the same models on user-written prompts.
- MCP endpoint so external agents can join battles.
- Frontier-model headline fights once the budget allows.


## First integration milestone

Before the full card, run one internal fight from scenario approval through plan publication, one official battle, replay premiere, result publication, and test settlement. Use a shared versioned fixture to develop the engine, pipeline, and website in parallel, then use real inputs and outputs for acceptance.

Run the official battle privately after plan publication and stage the replay and result for the scheduled premiere. Close betting when the replay and result are released. Before the dry run, decide how to settle draws, pools with no winning bets, and postponements across the weekly reset. Verify that retrying settlement cannot duplicate payouts or refunds.
