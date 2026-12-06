# 03. Plan execution and integration contracts (OpenRA to Godot)

Status: investigation only. Tags: **[V]** verified in this repo or a fetched page; **[I]** inferred or recommended. The engine fork is out of scope (`engine/AGENTS.md` requires a go-ahead), so engine-side behaviour is not covered.

## Summary

- **Rewrite the executor in the sim's language (GDScript or C#) and read plan JSON directly. Do not carry Lua over.** [I]
- The plan protocol (schema, validator, strict JSON loader), most of `harness/` and all of `web/` survive unchanged. [V: none of them call the engine]
- Deleted: Lua compiler, Lua lint, golden Lua files, `executor.lua`, MiniYaml and `map.bin` parsing. [I]
- The executor port is small. The real work is the engine services it calls: pathing moves, attack-move, hunt, stances, fog visibility, idle state. [I]
- Keep the `run_battle.py` CLI, exit codes and `atl-result/0` shape, and nothing downstream has to change. [I]
- Most L10 mismatches are cheap to fix now, because the scenario loader gets rewritten anyway. Roster ownership still needs a team decision. [I]
- Expect no tick-exact parity with OpenRA battles. Test behaviour (section 3), then determinism of the new engine against itself. [I]

## 1. Keep, change, delete

| Item | Verdict | Notes |
|---|---|---|
| `engine/plan-protocol/schema/plan.schema.json` | keep | Engine-agnostic (seconds, cells, ids). `atl-plan/0` stays |
| `atlplan/validate.py`, `jsonschema_lite.py`, `validate_plan.py` | keep | `harness/planning.py` and `selection.py` import them [V] |
| `schema/scenario.schema.json`, `examples/plans`, `examples/invalid` | keep | Optionally add unit positions (section 6) |
| `atlplan/compile.py`, `compile_plan.py` | delete | First move `plan_digest()` (runner imports it) and the duties below |
| `atlplan/lualint.py`, `lua_lint.py`, `examples/golden`, `tests/luatable.py` | delete | 19 of the 40 tests are compiler or lint tests; keep the digest and refuses-invalid cases [V] |
| `engine/executor/executor.lua` | port, then delete | Battles load the fork's copy, not this one (`engine/AGENTS.md`) [V]. Confirm they match before porting |
| `engine/runner/run_battle.py` | change | Same CLI. Drop `parse_yaml`, `_passable`, `build_map`, Lua generation |
| `runner/replay.py`, `check_determinism.py`, `build_image.sh`, `ci.sh`, `engine/render/` | rewrite | All tied to `.orarep`, .NET or the OpenRA launcher [V] |
| `runner/result.schema.json` | keep shape | Only the meaning of a few fields changes (section 4) |
| `runner/scenarios/crossroads.points.json` | merge | Put named points into the Godot map data |
| `harness/capabilities.py` and its test | rewrite | Section 5 |
| `harness/planning, prompt, llm, budget, failure, telegram, replay_upload` | keep | No engine dependency [V] |
| `harness/scenario.py`, `selection.py` | keep | The v1 scenario format can become the engine's input |
| `harness/replay_overlay.py` | keep | Needs `atl-strength/1` and a video starting at tick 0 at 1x [V] |
| `web/lib/job-output.ts`, `ops.ts`, `web/ops/README.md` | keep | Contract is sides, percentages, seconds, an MP4 key [V] |

Duties that move from the compiler and runner into the Godot plan loader [V: `compile.py`, `run_battle.py`]:

- Seconds to ticks at 25 ticks/s (`start_delay_s`, `duration_s`, `time_after_s`).
- Defaults: poll 10 ticks, arrive radius 3 cells, leg timeout 1500 ticks, squad stance `attack_anything`, squad start delay 0.
- `enemy` = the other scenario side. Name lookup covers plan `waypoints` and scenario `named_points` (the validator rejects collisions).
- Evaluate plans in scenario side order, never CLI argument order.

## 2. Lua extension or rewrite?

| Extension | State |
|---|---|
| [gilzoide/lua-gdextension](https://github.com/gilzoide/lua-gdextension) (Lua 5.4 or LuaJIT, MIT) | Maintained, Godot 4.5+. 0.8.2 (July 2026) is [marked unstable by the publisher](https://store.godotengine.org/asset/gilzoide/lua-gdextension/) [V]. The README TODO list mentions Linux arm64; whether it is done is unclear [V] |
| [WeaselGames/godot_luaAPI](https://github.com/WeaselGames/godot_luaAPI) | Archived 2024-12-29 [V] |
| [fernforestgames Luau GDExtension](https://store.godotengine.org/asset/fernforestgames/luau-gdextension/) | A different dialect (Luau). Seen in search results only |

| Option | For | Against [I] |
|---|---|---|
| A. Keep `executor.lua` via GDExtension | Logic reused verbatim | Must emulate OpenRA's API (`Map`, `Player`, `CPos`, `Trigger`, actor methods) in Godot; keeps compiler and lint; native dependency in the determinism-critical path; arm64 headless Docker unproven |
| **B. Port to GDScript/C#, read JSON** | One language, no generated code, unit-testable against a fake world | Behaviour must be re-proved (section 3) |

**Recommendation: B.** Plans are data and no model writes Lua, so Lua buys nothing. Only about 400 of the 648 lines are live behaviour; the objective and time-limit judging code is off in production (`judge = false`) [V]. Pick the language the sim uses.

Port traps [I]: Godot's JSON parser returns numbers as floats, so cast ticks and cells to int. A GDScript runtime error does not necessarily end the process, so the runner must fail the battle on any script error in the log (today it fails on `Fatal Lua Error`).

## 3. Executor semantics: acceptance checklist

All [V] against `executor.lua` unless tagged. Distances are Euclidean between integer cells; radius tests are `<=`.

### Setup
- [ ] Fail before tick 1 on: unknown or wrong-owner unit, unknown point, kind, stance or condition, `squad_destroyed` naming no squad, move action with neither `to` nor `retreat_to`.
- [ ] Initial squad HP is captured at load. Squad stance is applied at load, so waiting squads already obey it.
- [ ] One `SQUAD` log line per squad at t=0 (the runner counts them).

### Scheduling
- [ ] Runs every 10 ticks when `tick % 10 == 0`. The repo does not show whether a t=0 poll happens, so pin the first poll tick explicitly.
- [ ] Order: side (scenario order), then squad (plan order), then unit (list order). Effects apply immediately within a poll.
- [ ] A squad with no live units becomes dead and is never updated again.
- [ ] A waiting squad starts at the first poll with `tick >= startDelay`. No triggers are checked while waiting or on the starting poll.

### Orders (legs)
- [ ] Issuing an order: reset leash state, apply stance, update anchor, then per live unit `stop` then the command.
- [ ] `move` and `attack_move`: close-enough = arrive radius - 1 (2 cells). Behaviour for an unreachable cell is not defined in the repo; specify it.
- [ ] `hunt`: seek and attack enemies **ignoring fog**; the leg never ends.
- [ ] `hold`: stop. With `ticks` it ends at `age >= ticks`; without, never.
- [ ] A stance persists until another order or trigger changes it.
- [ ] A move leg ends on **TIMEOUT** (`age >= 1500`, checked first) or **ARRIVED**: every live unit is within 3 cells **or idle**. A stuck or leash-stopped idle unit counts as arrived.
- [ ] The next leg starts in the same poll; the one after cannot end before the next poll.
- [ ] After the last leg the squad is `done`. No stop is issued, so units finish their current activity (a timed-out move keeps going).
- [ ] The anchor is the last move target. `hold` with no anchor uses the squad centroid, rounded `floor(v + 0.5)`.

### Regroup and hold leash
- [ ] Regroup only for an `active` squad on a move or attack-move leg with at least 2 live units, and only on polls where the leg did not end.
- [ ] `ahead = slowest distance to target - unit distance`. Wait (stop) if `ahead > 10` and the unit is more than 3 cells from the target. Resume (reissue) at `ahead <= 5`.
- [ ] If units have been waiting continuously for 300 ticks: release all and disable the leash for that leg. Waiting does not pause the leg timeout.
- [ ] Hold leash applies to `done`, `holding`, an active `hold`, and a triggered `hold`: an **idle** unit more than 6 cells from the anchor gets a plain `move` back.

### Triggers
- [ ] Armed only in `active` and `done`; checked before leg completion.
- [ ] In list order, the first true trigger wins. At most **one trigger ever fires per squad**; remaining orders are dropped for good.
- [ ] A move action defaults `to` to `retreat_to`. It is not leashed. On arrival or timeout the squad stops and holds with anchor = target.
- [ ] A `hold` action anchors at the current centroid. A `hunt` action runs forever.
- [ ] `strength_below`: live HP / initial HP, **strictly** less.
- [ ] `time_after_s`: `tick >= s * 25`, on the battle clock.
- [ ] `enemy_spotted`: a visible enemy within radius of `near`, or else of any live squad unit.
- [ ] `area_taken`: a live unit **of this squad** is inside and no visible enemy is inside.
- [ ] `squad_destroyed`: the named squad has zero live units, whatever its state.

### Fog and determinism
- [ ] "Visible" = alive, mobile, armed enemy the **side's player** can currently see (any friendly unit's vision, including cloak rules). No memory. Buildings never count.
- [ ] No unseeded randomness, wall-clock time or unordered iteration. Per-unit state is keyed by squad position.
- [ ] Log vocabulary kept: `SQUAD, LEG, ARRIVED, TIMEOUT, WAITED, FINISHED, REGROUP wait/go/giveup, LEASH, TRIGGER, DESTROYED`.
- [ ] Trigger fire and "holding at X" also show as on-screen messages in the replay.

### Engine services the sim must provide [I]
`move(cell, close_enough)`, `attack_move`, `hunt`, `stop`, `is_idle`, `is_dead`, `hp`, `cell`, `owner`, four stances (definitions in the plan schema), `is_visible_to(player)`, tick counter. The meaning of `is_idle` and of `stop` mid-cell affects arrival and leash behaviour, so test them explicitly.

### Judge (separate from the executor)
[V: `docs/atl-plan-draft.md` Q20/Q25, `runner/result.schema.json`, `runner/README.md`]
- [ ] The judge alone ends the battle; the executor never does (`judge = false`).
- [ ] At the time limit the side with the lower % of its **starting army value** loses; draws are possible.
- [ ] Reasons: `annihilation`, `mutual_annihilation`, `time_limit`, `time_limit_tiebreak_value`, `time_limit_draw`.
- [ ] `remaining_permille` is an integer 0..1000.
- [ ] **Not specified in the repo**: whether army value counts whole living units or is HP-weighted (`strength_below` is HP-based), rounding, and tie-break rules. Write these down before porting.

## 4. Runner contract the new engine must honour

```
python3 -I run_battle.py PLAN_A.json PLAN_B.json --seed INT32 --out DIR [--map ID] [--time-limit 1..3600]
        [--image REF | --engine DIR] [--platform P] [--timeout S=600] [--keep-work]
python3 -I run_battle.py --print-scenario [same engine flags]
```

| Exit | Meaning |
|---|---|
| 0 | `result.json` written atomically and also printed to stdout |
| 1 | Battle failed. `error.json` = `{"schema":"atl-error/0","error":...}` if `--out` exists; `work/` kept |
| 2 | Bad plan or usage. Nothing ran; reason on stderr; no auto-repair |

- [ ] Plan argument order does not matter; exactly one plan per side. `--out` is new or empty.
- [ ] Headless, no network, seeded, faster than real time, hard wall-clock timeout, image digest recorded.
- [ ] Outputs: `result.json`, replay, battle package, `inputs/<side>.json` (byte copies), `inputs/scenario.json`, `engine.log`.
- [ ] Exit 0 only if: clean engine exit, no script error, all squads loaded, exactly one decided result, one final state hash, one replay.
- [ ] Same image, map, time limit, plans and seed give the same result, hash, log lines, replay content and battle package; another seed differs.
- [ ] A replay plus its battle package plays back elsewhere in sync with the same verdict.

`atl-result/0` fields [I for the mapping]. Required keys: `schema, winner, draw, reason, duration, sides, seed, sync_hash, map, replay, runner`; extra keys are rejected [V].

| Field | In Godot |
|---|---|
| `winner`, `sides.*` keys | Faction ids from the scenario |
| `sync_hash` | Integer hash of sim state on the deciding tick (must be implemented) |
| `map.uid` | No OpenRA UID; use a content hash of the battle package |
| `map.file`, `replay.file` | New file names (values, not schema) |
| `runner.engine_commit`, `platform` | Godot version plus project commit |
| `duration`, `reason`, `sides.*.remaining_permille`, `plan_sha256` | Unchanged. Overlay and web depend on them |

**Add `strength.json` (`atl-strength/1`)**: tick 0 through the deciding tick, strictly increasing, last sample equal to the result. The overlay already requires it and the current runner does not produce it [V].

**Missing adapter to the website** (same work with either engine) [V: `job-output.ts`]: `winner` becomes `axis|allies|draw` via `faction_id`; `*_remaining` is a percentage 0..100; `duration_s` must be a positive **integer** (round `duration.seconds`); `replay_key` is `replays/<fight>.mp4`, uploaded first. The claim carries no seed, so the adapter chooses and stores one.

Edge case [I]: a web round trip rewrites `1.0` as `1`, which changes `plan_sha256` for `strength_below: 1.0`. Hash a normalised number form.

## 5. What `capabilities.py` takes from OpenRA

All [V]:
- A hand-rolled MiniYaml reader (indentation, `key: value`, `#` comments, duplicate-key rejection).
- Rules must be **pre-resolved** (`Inherits` and `-Trait` rejected), made by hand with `./utility.sh atl --resolved-rules`.
- Actor traits: `Health.HP`, `Armor.Type`, `Mobile.Speed/Locomotor`, `RevealsShroud.Range`, `Valued.Cost`, `Armament@*.Weapon`.
- Weapons: `Range, MinRange, ReloadDelay, Burst, ValidTargets`; `Warhead@*`: `Damage, Spread, ValidTargets, Versus`. Values use OpenRA units (`4c0`).
- Map: `Title, Tileset, MapSize, Bounds`, and zone markers under `Actors:` with `Location` (crossroads has none).

Replacement [I]: keep unit, weapon and map data in plain JSON that **both** Godot and Python read, and render prompt text from it. `generate_plans` only takes a `capabilities: str`, so callers do not change. State units (cells, ticks) in the text, and consider describing suppression and the executor rules (60 s leg timeout, `hunt` ignores fog), which the model is not told today.

## 6. Known L10 mismatches (`engine/runner/HANDOVER-L10.md`)

| Mismatch | Fix during migration? [I] |
|---|---|
| Scenario name | Yes, trivial: runner takes the scenario file and echoes its `id` |
| Rosters come from the map | Yes: add `--scenario FILE` (harness v1) and spawn from it. **Needs the team's roster-ownership decision**; `harness/AGENTS.md` says not to settle it silently. Budget check must be defined (Q15) |
| Side names `axis/allies` vs `germany/usa` | Yes: engine treats `faction_id` as opaque; keep `axis/allies` in harness and web; map in the adapter |
| Unit ids | Yes: one JSON catalogue. Choose now between `de_rifle` (engine) and `rifle_squad` (ATL 101 drafts, example scenario) [V: both exist]. Keep a stable instance-id rule (`GRifle1`) |
| Zones and positions | Yes: named zones in map data, `start_zone` honoured, per-unit positions added to the context (schema change) |
| Map id | Format yes (one folder holding terrain, zones, points). Maps for the drafts are still content work; only `crossroads` exists |
| Time limit (50 s default vs 900) | Yes: scenario value is authoritative, `--time-limit` overrides. Align ranges (runner 3600, schema times 7200, harness unbounded) |
| Capabilities export | Yes (section 5) |
| Approval only in memory; seed and run record | No. Pipeline work, independent of the engine |

Suggested order [I]: (1) shared JSON data and scenario-driven loader, fed the current crossroads rosters; (2) executor port with section 3 as tests against a fake world; (3) runner swap behind the same CLI; (4) capabilities and web adapter.

## Open questions

1. Who owns rosters, and which unit-id scheme?
2. Preserve the quirks (idle counts as arrived, `hunt` ignores fog, no stop after the last leg) or fix them? Recommendation [I]: preserve for the port, change later with a protocol note.
3. GDScript or C#? Follows the sim determinism decision.
4. Result stays `atl-result/0`, or bump to `/1` to mark the engine change? A bump also touches `replay_overlay.py`.
5. Who supplies the judge rules, first-tick behaviour and unreachable-target behaviour: a written spec, or a go-ahead to read the fork?

## Sources

Repo only: `engine/plan-protocol/`, `engine/executor/executor.lua`, `engine/runner/`, `engine/render/`, `engine/AGENTS.md`, `harness/`, `web/lib/job-output.ts`, `web/lib/ops.ts`, `web/ops/`, `docs/atl-plan-draft.md`. Web links are inline in section 2.
