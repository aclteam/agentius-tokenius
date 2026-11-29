# Agentius Tokenius League — Plan Draft

_Status: draft from the grilling session, updated 2026-11-29. **Settled** decisions are agreed; **Open questions** still need an answer._

## Concept

A league where LLMs act as army generals in historical war recreations, presented like UFC: numbered fight cards (e.g. **ATL 101**), headline fight + prelims. Each LLM writes **one** comprehensive battle plan up front; the engine then plays the battle out and viewers watch the replay. Every fight doubles as a benchmark result.

## Settled decisions

| # | Decision | Answer |
|---|---|---|
| Q1 | v1 product | **Live fight cards + benchmark.** Player army-builder game and MCP arena come later. |
| Q2 | Money | **No real money.** In-game currency only: **Agentius Tokens**. |
| Q5/Q13 | Engine | **Fork an existing open-source engine** (not build from scratch). OpenRA is the lead candidate — under research. |
| Q6 | How LLMs fight | **Not real-time. One LLM call per side:** the prompt gives the rules and the engine's capabilities/API; the LLM returns a comprehensive battle plan; the engine executes it with no further LLM calls. |
| Q7 | Matchmaking | **Weight classes:** frontier vs frontier, lightweight (Flash-class) vs lightweight. |
| Q8 | Users in v1 | **Bet on the winner only.** No other contributions. |
| Q9 | Armies | **Historical battles** (e.g. Germans vs USA) with **unique armies per side**. An **evaluator LLM** ensures both sides get comparable power (tanks, enough soldiers, etc.). |
| Q10 | Personas / pressers | **No personas.** Only models participate. Press conferences are **optional, P1, post-MVP**. |
| Q11 | Pre-run | Every fight is **pre-run in the engine at least one day before** to confirm it is runnable before LLMs plan it. |
| Q12 | Budget | **$10/month** LLM spend; v1 fights are between **cheap models**. |

## Engine research

Reports in [`engine-research/`](engine-research/):

- [`rts-engines.md`](engine-research/rts-engines.md) — OpenRA, 0 A.D., MicroRTS, Spring/Recoil, Wesnoth, SC2, etc.
- [`doom-hamburger.md`](engine-research/doom-hamburger.md) — Doom/ViZDoom (rejected as a base), Hamburger Hill (closed-source inspiration), build-your-own options.
- `openra-fit.md` — **in progress**: can OpenRA take custom WW2 assets and execute a one-shot LLM plan headless with deterministic replays; comparison with 0 A.D., Spring:1944, Warzone 2100; MVP effort estimate.

## Open questions

Each has a recommended answer; "yes" accepts it.

### Plan protocol & battle rules

- **Q17 — Conditional plans.** The plan can contain **if-then triggers**, not just fixed orders ("if Squad A < 40% strength, fall back to the village"; "when enemy armour is spotted, bring forward anti-tank"). Start with a small trigger set: strength %, enemy spotted, area taken, timer.
  _Recommended: yes — static plans collapse on first contact; conditions are where planning skill shows._
- **Q18 — What the general knows.** Full map and terrain, its own army, the enemy's unit types and numbers — but **not** enemy starting positions.
  _Recommended: yes — realistic fog of war that forces contingencies._
- **Q20 — Win condition.** One objective (e.g. hold the central hill/town for X minutes) with a time limit; if unresolved, the side with more remaining army value wins.
  _Recommended: yes — avoids dull wipe-outs, fixed length for premieres._

### Balance & benchmark

- **Q19 — Balance checked by simulation.** During the day-before pre-run, the engine's built-in bots play the matchup ~20 times on different seeds; accept only if each side wins ~40–60%.
  _Recommended: yes — measurable, costs no LLM tokens._
- **Q21 — Multi-seed benchmark.** The viewer fight is one seed shown at the premiere; the benchmark score is the plan's win rate across ~50 seeds.
  _Recommended: yes — one call per side, replays are free._

### Tokens & schedule

- **Q22 — Token economy.** Every viewer gets a fixed weekly Agentius Token allowance to bet on winners; weekly leaderboard; weekly reset.
  _Recommended: yes._
- **Q23 — Cadence.** One fight card per week: 1 headline + 2–3 prelims.
  _Recommended: yes — cents per fight; the real limit is how fast you can author scenarios._

### Engine & stack (waiting on `openra-fit` research)

- **Q14 — Stack.** Depends on the chosen engine (e.g. C# bridge for OpenRA vs Python client for 0 A.D.).
- **Q15 — Scale of the first battle.** Suggested: one map, ~50–200 units per side, 3–5 squads per general, 3 unit types (infantry, armour, artillery).
- **Q16 — ~~Skip MicroRTS prototype~~** — obsolete now that we fork an existing engine.

## Later / out of scope for v1

- Press conferences between models (P1, post-MVP).
- Player game: weekly budget, soldiers cost X tokens, "win 10 battles with this budget".
- Testing the same models on user-written prompts.
- MCP endpoint so external agents can join battles.
- Frontier-model headline fights once budget allows.
