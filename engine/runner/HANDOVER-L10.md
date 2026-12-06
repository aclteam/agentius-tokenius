# L10 handover: calling the battle runner from the harness

The manual handoff below documents the original runner interface and remaining asset mismatches.
[`harness.battle_job`](../../README.md#running-a-saved-battle-job) now implements the battle invocation and
artifact checks for an approved scenario with matching runner rosters. Live acceptance and roster ownership
remain open. The original interface was checked on 2026-12-06 against AT `f9af33a` and fork
`p1-runner` (`8d4cf2db59`, same engine code as `28429a2818`), by reading the code and by running `generate_plans` with a
mocked LLM against the runner's real scenario context.

## Call sequence

1. Get the context from the runner, with the **same image and `--time-limit`** you will fight with. Do not hand-build it.
   `python3 -I engine/runner/run_battle.py --print-scenario --image atl-runner --map crossroads --time-limit S`
2. Set `context["scenario"] = scenario.scenario_id` (see mismatch 1), then call `generate_plans(..., context=context)`.
3. `plans.json` is `{"axis": plan, "allies": plan}`. The runner takes **one file per side**, so write each value to its
   own new file. Passing the combined file exits 2 (`missing required property 'protocol'`).
4. Run it as a subprocess (do not import it: it loads `atlplan` as a top-level module, the harness loads it as
   `engine.plan-protocol.atlplan`):

```python
p = subprocess.run(
    [sys.executable, "-I", "engine/runner/run_battle.py", str(germany_json), str(usa_json),
     "--seed", str(seed), "--time-limit", str(scenario.time_limit_s), "--map", scenario.map_id,
     "--image", "atl-runner", "--out", str(out_dir)],
    capture_output=True, text=True)
```

5. Handle the exit code, then read `out_dir/result.json` (schema: `result.schema.json`).

| Exit | Meaning | L10 should |
|---|---|---|
| 0 | `result.json` written | store the whole `out_dir` (result, replay, `map.oramap`, inputs, log) |
| 1 | battle failed; `out_dir/error.json`, `engine.log` | report it; retry only into a new directory |
| 2 | bad plan or usage, nothing ran; reason on stderr | report it; no auto-repair |

* `--out` must be new or empty. With docker on colima it must be under `$HOME`.
* Nothing in the harness has a **seed**. L10 must choose a 32-bit integer and store it (it is also in `result.json`).
* `--timeout` defaults to 600 s wall clock. Python 3.12+ is the safe choice for both sides.
* Build the image first with `build_image.sh`. It is local only; keep it for as long as battles must be re-runnable.

## Mismatches

1. **Scenario name.** `generate_plans` requires `context["scenario"] == scenario.scenario_id`. The runner returns the
   map's display name, `"Crossroads placeholder"`. Unmodified, it raises `Plan context does not match the approved
   scenario and armies`. Overriding that one field works.
2. **Rosters come from the map, not the harness.** The runner reads `mods/atl/maps/<map>/scenario.yaml` and has no
   option to take armies. `generate_plans` requires per-side type counts to match exactly, so today the harness
   `Scenario` must copy the map's rosters. A different roster from `propose_scenario` (L8) cannot be fought.
   Crossroads (the budget cap in the yaml is 2400 per side):

   | | rifle | mg | at | medium | heavy | howitzer |
   |---|---|---|---|---|---|---|
   | `de_*` | 6 | 3 | 2 | 3 | 1 | 1 |
   | `us_*` | 7 | 3 | 3 | 3 | 1 | 1 |

3. **Side names.** Harness keys are `axis` / `allies` (`Scenario`, `models`, `plans.json`, `InvalidPlanNotice.side`).
   The engine knows only `germany` / `usa`: `plan["side"]`, `context["sides"]`, `result["winner"]`, `result["sides"]`.
   `faction_id` must be exactly those two lowercase strings. Map results back with `scenario.axis.faction_id`. The map
   fixes who is where, so no other faction pairing runs.
4. **Unit ids.** `UnitGroup.unit_id` is a *type* and must be the engine actor id (`de_rifle`, `de_mg`, `de_at`,
   `de_medium`, `de_heavy`, `de_howitzer`, and `us_*`). Plans use *instance* ids from the context: `G`/`U` +
   `Rifle|Mg|At|Med|Heavy|How` + number (`GRifle1`, `UMed2`). The fixture's `grenadier_squad` / `rifle_squad` do not
   exist.
5. **Zones and positions.** `start_zone` (`zone:north_woods`) has no counterpart: each side has one rectangle in
   `scenario.yaml` (Germany `4,18,12,28`, USA `64,18,12,28`) and the runner ignores `start_zone`. `generate_plans`
   does not check it either, but the prompt shows it to the model. Plans can target only the context's `named_points`
   (`GerStart`, `UsaStart`, `GerRally`, `UsaRally`, `Bridge`, `NorthBridge`, `WestVillage`, `EastVillage`) or their
   own `waypoints`. **The context carries no per-unit positions**, so the prompt does not fully meet "enemy start
   positions".
6. **Map id.** `map_id` must be a folder under `mods/atl/maps` that also has `engine/runner/scenarios/<map>.points.json`.
   Only `crossroads` has both. The fixture's `normandy-training-map` does not exist. `hedgerow-village` (on `p2-demo`)
   has no points file.
7. **Time limit.** The runner defaults to the map's 50 s and the harness fixture says 900. Always pass `--time-limit`.
   The runner accepts 1..3600; `parse_scenario` accepts any positive integer.
8. **Capabilities input (L1 → L3).** `build_capabilities` needs one resolved MiniYaml file keyed by actor.
   `./utility.sh atl --resolved-rules ACTOR` (and `--resolved-weapons NAME`) prints one entry **without** its name, so
   add `ACTOR:` and indent by one tab, then concatenate. Done that way, all 12 units and their weapons rendered. Zones
   need marker actors in `map.yaml`, and crossroads has none (`Actors:` is empty in the base map).

## Not covered by either side

* `ScenarioApproval` lives only in memory, and `plans.json` records no scenario id, digest, models or seed. If L10 runs
  in a later process, it needs its own record tying approval, plans and result together
  (`result.sides.<side>.plan_sha256` identifies the plan that ran).
* The runner does not check approval.

## Roster ownership decision

Who owns the rosters: the harness builds its `Scenario` from the map (works now), or the runner gains an option to
take the approved armies (runner change, needed for L8 to have any effect). Related: Q15 in the plan.
