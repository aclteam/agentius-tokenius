# Godot migration: ecosystem, licensing, effort, risk and plan

_Date: 2026-12-06. Investigator 5 of 5. "Verified" = read on a public page or in this repo today. "Inferred" = my judgement. Not legal advice._

## Recommendation

1. **Migrate behind gates, not as a cutover.** OpenRA stays the official runner until Godot passes parity (P5). Do not make the first fight card wait for it.
2. **Fix the reason first.** "We are using old OpenRA" does not hold as a maintenance claim (section 1). Good reasons would be visuals and camera control, a web replay viewer, a codebase we fully own, or licensing freedom. Pick which one; it changes the plan.
3. **Build our own small simulation; do not adopt a Godot RTS template.** None checked offers a deterministic battle core (section 3).
4. **Suggested shape (inferred):** simulation as a plain C# library with integer maths and no Godot types; Godot only draws a state/event log, with the viewer in GDScript. Battles then run under `dotnet`, and the viewer can still export to web.
5. **Spend one week on a spike before committing** (P1). Rough total to parity: **10–15 focused weeks** for the Phase 1–2 owner with coding agents (low confidence).

## 1. Premise check: is OpenRA old?

Verified:

| Fact | Value | Source |
|---|---|---|
| Project age | repo created 2010 | [GitHub API](https://api.github.com/repos/OpenRA/OpenRA) |
| Activity | last push 2026-11-22; 328 commits by 33 author names in the past 12 months; not archived | [commits](https://github.com/OpenRA/OpenRA/commits/bleed) |
| Releases | stable `release-20250330`; playtests 2026-10-11 and 2026-10-26 | [releases](https://github.com/OpenRA/OpenRA/releases) |
| Our pin | `b70cab2` is still the head of `bleed` (0 ahead, 0 behind) | [compare](https://github.com/OpenRA/OpenRA/compare/b70cab2...bleed) |
| Runtime | `net10.0` | [Directory.Build.props](https://github.com/OpenRA/OpenRA/blob/bleed/Directory.Build.props) |
| Godot | MIT; 4.7.2 stable (2026-08-18), 4.8 rc2 (2026-12-04) | [archive](https://godotengine.org/download/archive/) |

So the code and toolchain are current. What is dated (inferred) is the lineage: a 1990s-style, cell-based 2D RTS engine with its own YAML, sprite and replay formats, built around human lockstep play.

One real friction, verified: upstream's [`AGENTS.md`](https://github.com/OpenRA/OpenRA/blob/bleed/AGENTS.md) says automated agents may not modify, analyze or generate contributions for that repository. [`openra-fit.md`](../docs/engine-research/openra-fit.md) records this as a bar on upstreaming. Our team works mostly through agents, so the team should decide how it treats that file in its fork, whatever happens with Godot.

### Gain and lose

| Gain with Godot | Lose with Godot |
|---|---|
| MIT engine; our code can carry any licence if written independently | Ready pathfinding, combat, armour tables, turrets, ballistics, fog, suppression conditions |
| Modern editor, 2D lighting and particles ([features](https://docs.godotengine.org/en/stable/about/list_of_features.html)) | Proven determinism (S8: identical sync hash on host and Docker, [spike](../docs/engine-research/spike-writeup.md)) |
| Built-in `--headless` ([docs](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_dedicated_servers.html)), so no Null-platform patch | Seeded replay files and playback for free |
| Built-in [Movie Maker](https://docs.godotengine.org/en/stable/tutorials/animation/creating_movies.html) (`--write-movie`, fixed FPS) | A working Lua mission API that our executor already uses |
| Web viewer becomes possible (GDScript only: [C# cannot export to web](https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_web.html)) | Finished work: mod, executor, runner, determinism checks (Phases 0–2) |
| No engine fork to rebase | Years of upstream bug fixes in the sim; we own every unit-behaviour bug |

Inferred: Movie Maker still needs a renderer, so video in Docker will likely still need a virtual display or GPU; `--headless` draws nothing. The spike must check this.

## 2. Licensing

**Verified**

- Godot is MIT; shipping it requires its copyright and licence notice, and it places no terms on what you make with it ([godotengine.org/license](https://godotengine.org/license/)).
- OpenRA is GPL-3.0. The Mod SDK requires engine-loaded code (DLLs, Lua) to be GPL-compatible, while data files may use other terms ([Mod SDK](https://github.com/OpenRA/OpenRAModSDK), quoted in `openra-fit.md` §1.1).
- A translation of GPL code into another language stays GPL ([FAQ: TranslateCode](https://www.gnu.org/licenses/gpl-faq.html#TranslateCode)).
- Modified GPL software used internally or on our own servers need not be released ([FAQ](https://www.gnu.org/licenses/gpl-faq.html#UnreleasedMods)). Handing copies to others is distribution.
- Program output such as video is generally not covered, but GPL art shown in it is ([FAQ](https://www.gnu.org/licenses/gpl-faq.html#WhatCaseIsOutputGPL)).
- This repo has no root licence file.

**What can go into a private or MIT Godot project (inferred)**

| Material | Copy or port? |
|---|---|
| OpenRA C#, including line-by-line translation to C# or GDScript (pathfinder, `Locomotor`, armaments, fog, activities) | **No** |
| Null platform (ported from a third-party GPL fork), spike engine patches | **No** (not needed in Godot anyway) |
| Our C# traits (`AtlBattle`, suppression) | Treat as GPL: rewrite from a behaviour spec |
| YAML copied or adapted from OpenRA or WW3MOD (M9 suggested WW3MOD for suppression) | **No** for the files; re-enter our own numbers in our own format and check where each came from |
| C&C / Red Alert assets, and any fork art or fonts of unknown origin | **No** until the origin is checked |
| `executor.lua`, plan protocol, validator, harness, web | **Yes** if wholly our own writing; the authors can license their own work as they choose |
| Behaviour, formulas, ideas, balance numbers we chose | **Yes**, re-implemented independently |

- **Process if we want non-GPL:** write behaviour specs from our docs and black-box runs; agents writing the new sim get no OpenRA source in context or workspace; record this. A model may still reproduce familiar GPL code from training, so review for it.
- **Alternative:** keep the Godot sim GPL-3.0. Porting is then allowed and cheaper; the only loss is licensing freedom.
- Today's practical exposure is small: a hosted league that ships only video distributes no GPL code. It matters when we ship a client or viewer, or give an image or the fork to outsiders.

## 3. Ecosystem (verified on each repo; dates = last commit)

| Project | Licence | Godot | Last commit | Use for us (inferred) |
|---|---|---|---|---|
| [Open RTS](https://github.com/lampe-games/godot-open-rts) (3D, 1.15k stars) | MIT | 4.3 | 2025-01 | Reference only; quiet for 23 months |
| [Ironbound](https://github.com/destinjones/godot-open-rts), fork of Open RTS | MIT | 4.7 | 2026-10 | Reference for replays and test harness. Its [harness doc](https://github.com/destinjones/godot-open-rts/blob/HEAD/docs/testing/play-harness.md) says same-seed runs are "close, not identical" |
| [rts-framework](https://github.com/rluders/rts-framework) | MIT | 4.4 | 2025-05 | Player-input architecture; little we need |
| [godot-rts-kit](https://github.com/jhaney0214-sys/godot-rts-kit) | MIT | 4.7 | 2026-10 | Ideas for grid paths, fog; 8 commits, 1 author |
| [Klotho](https://github.com/xpTURN/Klotho) deterministic C# framework: 32.32 fixed-point, RNG, ECS, replays | Apache-2.0 | 4.4+ .NET | 2026-12 | **Best candidate to evaluate.** Young (Apr 2026), 4 contributors; navmesh, not grid; much of it is netcode we do not need |
| [SG Physics 2D](https://gitlab.com/snopek-games/sg-physics-2d) fixed-point physics | MIT | 4.x (not re-checked) | 2024-04 | Probably unnecessary: a battle needs no physics engine |
| [Godot Rollback Netcode](https://gitlab.com/snopek-games/godot-rollback-netcode) | MIT | not checked | 2026-06 | Not needed: no live inputs |
| [VectorFieldNavigation](https://github.com/D2klaas/Godot-4-VectorFieldNavigation) | MIT | 4 | 2024-05 | Idea source; determinism unproven |
| [godot-tilemap-flowfields](https://github.com/arnemileswinter/godot-tilemap-flowfields), [GodotFlowField](https://github.com/TheFamousRat/GodotFlowField) | non-standard | old | 2022, 2021 | Skip |
| [godot-visibility](https://github.com/Sebeb/godot-visibility), [fog-of-war demo](https://github.com/TABmk/godot-4-fog-of-war) | MIT | 4 / 4.2 | 2026-09, 2023-12 | Visual fog in the viewer only |
| [fog-of-war-plugin](https://github.com/Jummit/fog-of-war-plugin) | none found | 3-era (inferred) | 2021 | Do not use |
| [Phantom Camera](https://github.com/ramokz/phantom-camera) | MIT | 4 (not re-checked) | 2026-12 | Viewer auto-camera |
| [Lua GDExtension](https://github.com/gilzoide/lua-gdextension) | MIT | 4.5+ | 2026-11 | Could host `executor.lua` (Lua 5.4 or LuaJIT, ours is written for 5.1) if the sim stays in Godot |

Not found: an OpenRA port to Godot (one web search, so not conclusive), or a maintained 2D deterministic Godot RTS base.

Determinism notes: Godot's built-in [`AStarGrid2D`](https://docs.godotengine.org/en/stable/classes/class_astargrid2d.html) and physics are not documented as cross-platform deterministic, and [`RandomNumberGenerator`](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html) says its algorithm should not be depended upon. Inferred: write our own integer pathfinding and RNG. `Dictionary` does preserve insertion order ([docs](https://docs.godotengine.org/en/stable/classes/class_dictionary.html)).

## 4. What survives and what is rebuilt (repo-based)

| Keep | Adapt | Rebuild |
|---|---|---|
| `engine/plan-protocol` schema, validator, examples; LLM client, budget, prompt, approval flow; `web/`; replay upload | `result.schema.json` (`sync_hash`, `map.uid`, `engine_commit` change meaning); `run_battle.py`; `check_determinism.py`; `replay_overlay.py` (keep 25 ticks/s) | Simulation (movement, paths, combat, armour, artillery, suppression, fog, judge); `executor.lua` (648 lines) and the Lua compiler/lint if the sim is not Lua-hosted; `harness/capabilities.py` (parses OpenRA rules); `engine/render/`; replay format; mod data and map |

## 5. Phased plan with exit gates

OpenRA keeps running battles through P5. Both engines take the same plan JSON and write the same result contract.

| Phase | Work | Exit gate (all must pass) | Weeks |
|---|---|---|---|
| **P0 Safety and baseline** | Push the OpenRA fork to a private team remote (`atl-engine-explained.md` §9: it is on one laptop). Write the behaviour spec. Freeze 20–50 reference battles (plans, seeds, results, videos). Name the migration's goal. | Fork recoverable from a second machine; spec reviewed; goal and licence choice recorded | 0.5–1 |
| **P1 Spike** | One map, 2 unit types, move/attack, one trigger; integer sim; headless in Docker; viewer plus MP4 | Same inputs give the same state hash on macOS arm64, linux arm64 and linux amd64, 100 runs; over 2× real time; MP4 produced unattended in Docker; team prefers the look. **Fail: stop, stay on OpenRA** | 1–1.5 |
| **P2 Sim core** | Grid, terrain, unit movement, pathfinding, blocking, squad cohesion | Reference maps crossed with no stuck units across 200 seeded runs; per-tick hash check in CI | 2–3 |
| **P3 Rules** | 12 unit types, weapons, armour, artillery, suppression, fog, win rule | Rule tests from the spec pass; `result.json` validates; mirror matches show no side or iteration-order bias | 2–3 |
| **P4 Plans and runner** | Executor for all orders and 5 trigger conditions, fog-honest; runner CLI; Docker; capabilities generator | Every example plan runs; each trigger has a test; harness L10 works against either runner by a flag | 1.5–2 |
| **P5 Presentation and parity** | Viewer, auto-camera, overlay data, MP4, placeholder art; soak and tuning | Reference set: no crashes or stuck battles, behaviour matches the spec, winner differences explained; humans watch at least 10 videos and accept; one full internal fight end to end | 3–4.5 |
| **P6 Cutover** | Switch the default between fight cards; retire OpenRA | One card run on Godot; OpenRA images and replays archived; rollback flag kept for 2 cards | under 0.5 |

**Parity does not mean identical outcomes.** A different simulation will pick different winners from the same plans. Parity means same contract, same rules as specified, same determinism, equal or better watchability. Never switch engines between plan publication and the premiere.

## 6. Effort

| Who | Focused weeks | Scope |
|---|---|---|
| Phase 1–2 owner with coding agents | 10–15 | P0–P6 above |
| Phase 3–4 owner | 1–2 | Capabilities generator, L10 switch, overlay and render handoff |
| Phase 5–6 owner | under 0.5 | Result-contract check; nothing if the schema stays compatible |
| Extra, optional | +2–4 | Web replay viewer |
| Extra, optional | +4–8 or outsourced | Production art (`openra-fit.md` §3.3; needed on either engine) |

Assumptions: feature parity with today's battle only (one 80×64 map, 16 vs 18 units, no economy); placeholder art; one person full-time (half-time roughly doubles calendar time); agents write most code, humans review behaviour and watch videos; protocol frozen during the port.

Confidence is **low**. Git history shows Phases 0–2 took about a week of calendar time with agents, but OpenRA supplied movement, combat and fog. Those are what must now be built, and their tuning is limited by human watching, not by code generation. Re-estimate after P2.

## 7. Top risks

| # | Risk | Mitigation |
|---|---|---|
| 1 | Units move badly (jams, bridges, stragglers); the show looks worse than today | Gate P2 on it; simple maps; keep OpenRA until humans accept |
| 2 | Nondeterminism across arm64/amd64 | Integers only in the sim, own RNG, stable iteration, no Godot physics or navigation, 3-platform hash CI from P1 |
| 3 | Migration delays the first card | Launch on OpenRA; migration is a parallel track with a stop gate |
| 4 | Two engines to maintain; rules drift | Freeze OpenRA to bug fixes at P1; spec is the source of truth |
| 5 | GPL contamination of a "clean" codebase | Section 2 process, or choose GPL openly |
| 6 | Owner bottleneck (one person, one laptop) | Remote and CI in P0; a second reviewer per gate |
| 7 | Replays and benchmark records are not comparable across engines | Stamp engine and ruleset version on each result; start a new season at cutover |
| 8 | Third-party addon abandoned | Keep the sim dependency-free; addons only in the viewer |

## 8. Open decisions for the team

1. What is the migration for: visuals, web replay, ownership/licensing, or developer experience? What result of P1 would make us stay?
2. Licence for the new sim: independent (private/MIT) or GPL-3.0 with porting allowed?
3. Simulation language and home: C# library (recommended), C# inside Godot, or GDScript (simplest web story, speed unmeasured)?
4. Plans as JSON read directly by a typed executor, or keep the Lua executor through an addon?
5. Does the first card ship on OpenRA? (Recommended: yes.)
6. Is an MP4 enough for v1 (Q35), or is a web viewer a migration goal?
7. Pin Godot 4.7.2, or wait for 4.8 stable? (Suggested: 4.7.2, one version per season.)
8. How do agents treat upstream's `AGENTS.md` in the existing fork while we still maintain it?

## Not checked

- Nothing was installed or run: no Godot speed, determinism or movie-export test.
- Addons were judged from repository metadata and READMEs, not code review.
- The OpenRA fork itself was left out of this report.
- The other four reports in `migration/` were not read; reconcile estimates and architecture with them.
