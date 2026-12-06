# Godot migration 02: game-logic parity

_2026-12-06. Investigator 2 of 5._

## Read this first: the inventory is incomplete

[`engine/AGENTS.md`](../engine/AGENTS.md) says to get the user's own go-ahead before touching the OpenRA fork, and that a task mentioning the fork is not one. The fork's upstream `AGENTS.md` bars automated analysis.

- I opened fork files (mod traits, rules, weapons, map, notes, some OpenRA common source) **before** finding that rule. I changed nothing and built or ran nothing there.
- I stopped on finding it. **Nothing below is sourced from those reads.** It rests on files in this repo, two web searches and general knowledge.
- The per-unit trait and weapon check that was asked for is therefore **not done** here. Rows marked **U** need it.
- To finish: the user gives an explicit go-ahead for read-only analysis of the fork.

Tags: **V** = verified in this repo's files. **I** = inferred (general OpenRA/Godot knowledge or deduction). **U** = unchecked, needs the fork.

Effort: **S** up to 2 days, **M** about 1 week, **L** 2 weeks or more (one engineer, all **I**).

## Summary

- **The plan side carries over well.** Schema, validator, win-rule outputs and the executor's behaviour are all readable in this repo (V).
- **The combat sim does not carry over.** Movement, pathfinding, targeting, projectiles, damage and fog come from OpenRA (V, beginner's guide §3) and must be rewritten (I). This is most of the work.
- **Do not build the sim on Godot physics or navigation.** Write it as plain code with integer maths and a fixed 25 Hz tick; use Godot nodes only to draw it (I).
- **Outcomes will differ.** Same plans and seed will not give the same winner as today, and old replays will not play (I).
- **Rough size: 10 to 15 engineer-weeks** for sim, executor and parity testing, excluding art, video and web (I, low confidence).

## 1. What the project wrote

| Behaviour | Where | What it does | Godot rebuild | Effort |
|---|---|---|---|---|
| Spawning | [`run_battle.py`](../engine/runner/run_battle.py) `Scenario` | V: per side a zone, facing, front edge, spacing (default 2). Front column first, rows top to bottom, only cells every locomotor can enter. Budget check. Ids `GRifle1`, `UMed2`. | Own code; port the Python logic | S |
| Referee (`AtlBattle`) | fork; described in [guide](../docs/learning/atl-engine-explained.md) §6, [`result.schema.json`](../engine/runner/result.schema.json) | V: wiped side loses at once; at time limit the smaller share of starting points loses; reasons `annihilation`, `mutual_annihilation`, `time_limit`, `time_limit_tiebreak_value`, `time_limit_draw`. I: equal shares fall back to absolute points, then draw. | Own code, integer per-mille | S |
| Points | rules `Valued.Cost` | V: see table in §4. A unit counts in full until it dies (I: no partial credit for damage). | Data field | S |
| Suppression | fork mod | V (guide): infantry under fire slow down and shoot worse; heavier fire stops movement. U: thresholds, durations, radii, multipliers, stacking cap, which weapons cause it. | Own code: per-unit list of expiring tokens, two thresholds | S |
| Fog for triggers | [`executor.lua`](../engine/executor/executor.lua), runner README | V: side-wide vision, no memory of lost enemies; `area_taken` ignores unseen enemies; `hunt` sees through fog. | Own code on top of the vision grid (§3) | S |
| Plan executor | `engine/executor/executor.lua` (about 650 lines) | V: see §2. Note `engine/AGENTS.md`: battles load the fork's copy, not this one (U: whether they differ). | Port to GDScript or C# | M |
| Plan validator and compiler | [`plan-protocol/`](../engine/plan-protocol/README.md) | V: engine-agnostic JSON; compiler emits Lua. | Keep validator. Drop Lua output; read the JSON, or emit compiled JSON | S |
| Runner contract | `run_battle.py` | V: two plans + seed to `result.json`, replay, battle map; exit codes 0/1/2; Docker with no network. | Keep the contract; replace the engine call, replay parsing and sync hash | M |
| Determinism check | [`check_determinism.py`](../engine/runner/check_determinism.py) | V: same seed must match, other seed must differ, host must equal Docker. | Keep; emit a per-tick state hash from the new sim | S |

## 2. Executor: the interface the new sim must offer

All **V** from `engine/executor/executor.lua`.

**Calls it makes on the engine:** `Move(cell, closeEnough)`, `AttackMove(cell, closeEnough)`, `Hunt()`, `Stop()`, set `Stance`, read `Location`, `Health`, `IsDead`, `IsIdle`, `CanBeViewedByPlayer(player)`, list a side's armed mobile units, game tick.

**Behaviour to reproduce:**

- Squads run on a poll every 10 ticks, after an optional start delay.
- Orders run in sequence: `move`, `attack_move`, `hunt` (never ends), `hold` (timed or forever).
- A move leg ends when every live unit is within 3 cells or idle, or after 1500 ticks.
- Regroup: a unit more than 10 cells ahead of the slowest stops and waits; resumes at 5; gives up after 300 ticks.
- Hold leash: an idle unit more than 6 cells from the anchor walks back.
- Triggers: `strength_below` (live HP / start HP), `tick_after`, `enemy_spotted`, `area_taken`, `squad_destroyed`. List order; each fires once; the first one takes the squad over for good.
- Stances: `hold_fire`, `return_fire`, `defend` (shoot in range, never chase), `attack_anything`.

**Port notes (I):** `IsIdle` is the subtle one. It drives leg completion and the leash, so the new unit state machine must define "idle" the same way (for example, is a unit that is auto-firing idle?). Distances use `sqrt` and strength uses division; compare squared integers instead.

## 3. What OpenRA provides for free

The guide (V) names walking, path finding, shooting and fog; [`openra-fit.md`](../docs/engine-research/openra-fit.md) adds armour `Versus`, ballistic artillery, turrets and conditions. The behaviour column below is **I** (how stock OpenRA works in general). Whether each of the 12 units uses it, and with what numbers, is **U**.

| Behaviour | Typical OpenRA source | What it does | Godot rebuild | Effort |
|---|---|---|---|---|
| Tick loop and update order | `World` | Fixed step, stable actor order | Own loop; never rely on node `_process` order | S |
| Seeded randomness | `World.SharedRandom` | One synced stream for scatter, scan timing, waits | One own PRNG owned by the sim | S |
| Grid, terrain, bounds | tileset, map | Cell type decides passability | Own arrays; `TileMapLayer` only to draw | S |
| Path finding | `PathFinder`, `Locomotor` | Weighted search per movement class, avoids other units, repaths | `AStarGrid2D` supports per-cell weights; own integer A* is safer | M |
| Terrain speed (road, rough, bridge) | `Locomotor.TerrainSpeeds` | Per-class speed percent; V: runner reads this table to find passable cells | Data table in own movement | S |
| Movement and turning | `Mobile`, `Move` | Cell-to-cell motion, turn rate | Own code | M |
| Blocking, waiting, nudging | `Mobile`, `Move` | Units queue at chokepoints, push idle friends aside | Own code. **Highest parity risk**: two bridges on this map | L |
| Several infantry per cell | sub-cells | Infantry share cells | Own slot model | M |
| Crushing | `Crushable`, locomotor `Crushes` | Vehicles run over infantry (U: whether enabled) | Own code | S |
| Water and bridges | terrain types | River blocks, bridge cells pass. V: two bridges. U: whether destructible | Static terrain types | S |
| Forests and villages | terrain types | U: block, slow or give cover | Terrain types | S |
| Auto-targeting | `AutoTarget`, `AutoTargetPriority` | Periodic scan in a radius, pick by priority then distance | Own code with a spatial hash | M |
| Stances and return fire | `AutoTarget` | Governs firing, chasing, reaction to damage | Own state machine | M |
| Attack-move and hunt | `AttackMove`, `Hunt` | Engage on the way, then resume; hunt seeks any enemy | Own code | M |
| Range, reload, burst | `Armament` | Min and max range, reload ticks, burst delays | Own timers | S |
| Facing before firing, turrets | `AttackFrontal` or `AttackTurreted` | Body or turret must rotate onto target. U: which units have turrets | Own angle steps in integers | M |
| Projectiles and scatter | `Bullet` | Travel time, random miss offset, arcing shells | Own integer lerp and arc | M |
| Splash and falloff | `SpreadDamage`, `HitShape` | Damage falls with distance from the hit shape. U: friendly fire | Own radius query and falloff table | M |
| Armour classes | `Armor`, `Versus` | Percent multiplier per armour type | Lookup table; copy the rounding order | S |
| Health and death | `Health` | HP, removal | Own code | S |
| Conditions and modifiers | conditions, speed and firepower multipliers | Toggle suppression effects | Hard-code the few needed | S |
| Vision and fog | `Shroud`, reveal range, hide under fog | Per-side visible cells | Own per-side grid | M |
| Line of sight | | Stock OpenRA mostly uses radius vision and does not block shots by terrain, unless blockers are defined (U) | Start with radius only; adding true LOS changes the game | S |
| Idle behaviour and order queue | activities | New orders queue unless stopped (V: spike write-up) | Own activity queue | M |

Formations: OpenRA has none (V, `engine/AGENTS.md`); regroup and leash in the executor stand in. Do not add Godot formation or avoidance features.

### Built-in Godot features: use or avoid

| Feature | Verdict | Reason |
|---|---|---|
| Physics bodies, `Area2D`, Jolt | Avoid in the sim | Floating point; no determinism promise found. Jolt's plugin README warns not to rely on it |
| `NavigationServer`, agent avoidance | Avoid | Float based; found no determinism statement either way (I) |
| `AStarGrid2D` | Possible | Has cell weights and diagonal modes. Tie-breaking and cross-platform stability untested |
| `RandomNumberGenerator` | Avoid for outcomes | Could not check a stability guarantee across versions; own PRNG is a few lines |
| `Timer`, `await`, signals for game logic | Avoid | Frame-time and ordering dependence (I) |
| `TileMapLayer`, `AnimationPlayer`, particles, camera | Use | Presentation only, never read back by the sim |
| `--headless` | Use | Replaces the project's Null platform (I) |

**Determinism rules (I):** integers only (for example 1024 units per cell), integer angle table instead of `sin`/`atan2`, arrays in unit-id order, no sorting with unstable ties, one PRNG, rendering reads state and never writes it. C# gives fixed-width integers and a better fit for porting; GDScript is fine too but slower. Today speed is far above need (V: spike, 31 to 130 times real time), so re-measure it.

## 4. Data: what converts automatically

| Data | Source | Convert? | Notes |
|---|---|---|---|
| Unit stats (12 types) | `mods/atl/rules/*.yaml` | **Mostly** (I) | `run_battle.py` already has a MiniYaml parser (V). Inheritance must be resolved: `HANDOVER-L10.md` (V) shows `utility.sh atl --resolved-rules` and `--resolved-weapons` |
| Weapons and armour table | `mods/atl/weapons/*.yaml` | **Mostly** (I) | Numbers convert; the meaning of each field must be coded |
| Defaults not written in YAML | OpenRA C# | **No** (I) | Falloff, scan intervals, turn speeds and the like may be implicit. A converter that reads only YAML will silently miss them |
| Terrain | `map.bin` + tileset | **Yes** | V: `run_battle.py` already decodes both (3 bytes per cell, column order) |
| Rosters, zones, time limit | `scenario.yaml` | **Yes** | V: already parsed |
| Named points | [`crossroads.points.json`](../engine/runner/scenarios/crossroads.points.json) | **As is** | |
| Plans | `atl-plan/0` JSON | **As is** | |
| Behaviour (traits to code) | C# | **No** | Hand-written |
| `.orarep` replays, sync hashes | | **No** | New formats |

Known values (V, from `HANDOVER-L10.md`, guide, points file): map 80x64; zones Germany `4,18,12,28`, USA `64,18,12,28`; 25 ticks per second; time limit 50 s (placeholder).

| Unit | Germany count x points | USA count x points |
|---|---|---|
| Rifle | 6 x 60 | 7 x 60 |
| MG | 3 x 100 | 3 x 100 |
| Anti-tank | 2 x 90 | 3 x 90 |
| Medium tank | 3 x 250 | 3 x 220 |
| Heavy tank | 1 x 500 | 1 x 400 |
| Howitzer | 1 x 300 | 1 x 300 |

HP, speed, range, damage, reload, armour percentages: **U**.

## 5. What will not be reproduced exactly

All **I**. Any one of these can flip a close battle.

| Source of difference | Why |
|---|---|
| Random sequence | Draw order depends on every trait that consumes it |
| Path choice and tie-breaks | Search details, caching and costs |
| Traffic at bridges and chokepoints | Waiting, repathing and nudging are intricate |
| Order of updates within a tick | Decides who dies first and mutual kills |
| Target choice among equals | Depends on spatial query order |
| Integer rounding | Damage modifiers, speeds, angles, interpolation |
| Unwritten engine defaults | Easy to miss |

**So define parity as behaviour, not equality.** Suggested acceptance:

1. Unit tests per rule with hand-computed values (damage per armour class, reload, range, suppression thresholds).
2. Small duels (one unit type against another, open ground): compare time to kill and survivors over many seeds.
3. Full battles: compare win rate and army share left over about 100 seeds, old engine against new, with the same plans.
4. New determinism check: same inputs give identical per-tick hashes on macOS arm64 and Linux Docker.

Balance numbers are placeholders (V, guide §9), so matching today's winners has little value. Tune after the port.

## 6. Order of work and open questions

1. Get the fork go-ahead, then fill every **U** row and write a behaviour spec.
2. Export resolved rules, weapons, map and golden duel results from the current engine while it still builds. The fork exists only on one laptop (V); back it up first.
3. Sim core: grid, movement, pathfinding, traffic.
4. Combat: targeting, projectiles, damage, suppression, fog.
5. Executor port, referee, runner, determinism check.
6. Statistical comparison, then rendering and replay video (other areas).

Decisions for the team:

- **Licence.** Translating OpenRA C# into Godot is likely a GPL-3.0 derivative work. If leaving GPL is a goal, implement from a written behaviour spec, not from the source (I; not legal advice).
- **GDScript or C#** for the sim.
- **Keep or fix known quirks**, such as `hunt` ignoring fog (V).

## Web sources

- [Godot Jolt](https://github.com/godot-jolt/godot-jolt), [Godot Rapier determinism notes](https://godot.rapier.rs/docs/documentation/determinism) (a third-party plugin that claims cross-platform determinism; not needed with own maths)
- [GDQuest: deterministic simulation](https://www.gdquest.com/library/glossary/deterministic_simulation)
- [AStarGrid2D reference](https://docs.godotengine.org/en/stable/classes/class_astargrid2d.html)
