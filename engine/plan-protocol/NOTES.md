# PROTO track notes (Phase 2: P1, P2, P3, P4, P5, P10)

Status: all six done and tested locally (`./run_tests.sh`, 40 tests, stdlib only, `python3 -I`). Not pushed. Spec: `README.md`.

| Task | Result |
|---|---|
| P1 | `schema/plan.schema.json`: squads, named waypoints, orders `move/attack_move/hunt/hold`, stances, start delay |
| P2 | triggers per squad: conditions `strength_below`, `time_after_s`, `enemy_spotted`, `area_taken`, `squad_destroyed`; actions move/attack_move/hunt/hold (+stance); S7 semantics (fires once, takes the squad over) |
| P3 | `examples/plans/00..04` (Germany ×3, USA ×2); a test asserts together they use every order kind, condition, action, stance and optional field |
| P4 | `validate_plan.py` (schema + 14 error / 8 warning semantic codes, `--scenario`, `--json`, `--strict`) |
| P5 | `compile_plan.py`: deterministic Lua `PLAN`; golden files in `examples/golden`; round-trip test through an independent Lua-table parser (no Lua interpreter on this machine) |
| P10 | `lua_lint.py`: L001–L008; the S7 spike executor and all compiled plans lint clean |

## For the executor track (P6–P8) — what the compiled PLAN needs from it
See README "Compiled Lua". Short: `waypoints` table lookup before `Map.NamedActor`; `side`/`enemy` ids not engine owner names; all times in ticks; new condition kinds (`tick_after`, `enemy_spotted`, `area_taken`, `squad_destroyed`) and per-order/trigger `stance`, timed `hold` (`ticks`) need executor support; `enemy_spotted`/`area_taken` must be fog-honest (P9).

## Decisions I made (mine to defend, easy to change)
* Plan time unit is **seconds**, compiled to ticks (engine-agnostic); `ticks_per_second` default 25 comes from the S7 comment, not verified against the final mod speed.
* One condition per trigger (no `all/any` combinators), triggers per squad only (no global triggers), one-shot, takeover semantics. Add combinators in v1 if needed.
* Strict JSON loader rejects duplicate keys and NaN/Infinity (LLMs emit these; last-wins would silently change a plan).
* Hand-written subset validator instead of the `jsonschema` package (stdlib-only rule); it raises on unknown schema keywords so no constraint is silently ignored. The schema file is still plain JSON Schema 2020-12 and works with any off-the-shelf validator.
* Validation errors never include scenario/internal paths beyond JSON pointers; messages are written to be pasted back to an LLM, but **no auto-repair** (Q26).

## TODO-TBD (placeholders, NOT decided)
* **Q15 battle scale / scenario format:** `examples/scenario.json` and `schema/scenario.schema.json` are placeholders (80×80 map, 12 units per side, 900 s limit, made-up point values and named points). The real scenario owner must supply the projection the validator needs: map size, unit ids→type/side, named points, `mobile` flag, time limit.
* **Q14 stack:** only affects the Lua compile target; the JSON protocol does not depend on it.
* **Q34 fog:** `enemy_spotted`/`area_taken` are defined as "visible enemy"; if fog is dropped they would mean "any enemy" (executor decision).
* Q35/Q36: not touched.

## Open issues / known gaps
* No walkability/pathing, deploy-zone, or unit-ability checks (needs engine/map data). The validator cannot say a waypoint is on water.
* `legTimeout`, `arriveRadius`, `pollInterval` are compile options with S7 values; tune with the real map.
* Lint is token-level only (see README limits). No real Lua parser/interpreter was available (no `lua`/`luac` on the machine; I did not install one), so "compiled Lua is syntactically valid" is verified by the lint's bracket/block balance plus the round-trip parser, not by a Lua VM. Worth running once through OpenRA's Lua when P6 exists.
* Scenario `units` ids are assumed to match Lua `Map.NamedActor` names (as in S7).
* `examples/` plan 02's `hold_fire` ambush relies on executor applying stance changes from `do.stance`; verify in P6/P8.
* No engine, Docker or server processes were started by this track.
