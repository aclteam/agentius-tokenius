# Godot migration investigation

_2026-12-06. Five investigators, one report each. Nobody installed or ran Godot, so everything about how it behaves comes from documentation or inference._

## Bottom line

- **Feasible, but it is a rewrite of the simulation, not an engine swap.** Godot has no deterministic battle simulation. Movement, pathfinding, combat, fog, suppression, replays and the plan executor would be ours to build.
- **Rough size: 10–15 focused weeks** to parity for one engineer with coding agents. Confidence is low.
- **"OpenRA is old" does not hold as a maintenance claim.** Our pin `b70cab2` is still the head of OpenRA's `bleed` branch, on .NET 10. Its design lineage is old. Better reasons to move would be visuals, camera control, a web replay viewer, ownership of the code or licensing freedom.
- **Outcomes will not match.** The same plans and seed can give a different winner, and old replays will not play.

## Recommended shape

| Part | Proposal |
|---|---|
| Simulation | Own C# library, integer maths, no Godot types, run by a `dotnet` host |
| Godot | 4.7.2, 2D, only draws a battle log and renders the MP4 |
| Plan executor | Rewrite and read plan JSON directly; drop the Lua compiler |
| Unchanged | Plan schema and validator, most of `harness/`, the `web/` job contract |
| Rollout | OpenRA stays the official runner until parity; the first fight card does not wait |

## Decide before any code

1. **What is the move for?** If it is only visuals or a web viewer, Godot might render a state log exported from the current OpenRA simulation, with no rewrite. This is untested; compare it first.
2. **Licence:** write the new simulation independently, or keep it GPL-3.0 and port OpenRA code.
3. **Who owns rosters**, and which unit-id scheme.
4. **Fork access:** whether agents may read the OpenRA fork (see below).

## Suggested next steps

Follow the [work plan and team split](06-work-plan.md). It starts with the decisions above and a restore check of the fork's backup. Its estimate is higher than the one above: about 102 person-days before contingency.

## Reports

Reports 01–05 predate the battle job, strength telemetry, determinism CI and fork backup now on `main`.

| Report | Covers |
|---|---|
| [06 Work plan and split](06-work-plan.md) | Tasks, owners, gates, effect on league work |
| [01 Simulation and determinism](01-simulation-determinism.md) | Headless runs, determinism rules, language, replay format, spike criteria |
| [02 Game-logic parity](02-game-logic-parity.md) | Behaviour to rebuild, data conversion. **Incomplete** |
| [03 Plan executor and contracts](03-plan-executor-and-contracts.md) | Keep, change, delete; executor acceptance checklist; runner contract |
| [04 Rendering and assets](04-rendering-and-assets.md) | Viewer, MP4, camera, overlay, art licences |
| [05 Ecosystem, effort and plan](05-ecosystem-effort-plan.md) | OpenRA vs Godot, licensing, reusable projects, phases, risks |

## Where the reports differ

| Topic | Difference | Suggested resolution |
|---|---|---|
| Spike | 01: 5 days, at least 60x real time. 05: 1–1.5 weeks, over 2x. 04 adds a 1–2 day render test | One spike; gate on determinism and MP4, record speed and render time |
| Result schema | 01 bumps to `atl-result/1`; 03 leaves it open | Decide with the replay format |
| ASS overlay | 03 keeps it; 04 retires it after parity | Keep until the in-engine overlay is accepted |

## Gap: the engine fork was not assessed

`engine/AGENTS.md` requires the user's go-ahead before touching the OpenRA fork, and the fork's upstream `AGENTS.md` bars automated agents from analysing it. No go-ahead was given.

The investigators were nevertheless pointed at the fork and read parts of it before being stopped. They reported making no changes there, and removed what they had learned from it.

As a result, unit and weapon stats, suppression values, judge rounding and tie-breaks, and the existing camera and art are **unchecked**.
