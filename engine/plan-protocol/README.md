# ATL plan protocol v0 (`atl-plan/0`) — Phase 2, track PROTO

Tasks P1–P5, P10. Python 3 stdlib only (run with `python3 -I`). Engine- and LLM-agnostic: the plan names scenario units
and map cells, never OpenRA actors, Lua, or a model.

```sh
python3 -I validate_plan.py examples/plans/01-rush-with-retreat.json --scenario examples/scenario.json   # P4; --json, --strict
python3 -I compile_plan.py  examples/plans/01-rush-with-retreat.json --scenario examples/scenario.json -o plan.lua   # P5
python3 -I lua_lint.py plan.lua executor.lua                                                              # P10
./run_tests.sh                                                                                            # 40 tests
```
Exit codes: 0 ok, 1 invalid/lint errors, 2 usage or unreadable input.

## Layout
| Path | What |
|---|---|
| `schema/plan.schema.json` | P1+P2: the plan schema (hand-written JSON Schema 2020-12 subset) |
| `schema/scenario.schema.json` | scenario *context* the validator needs (map size, units, named points) — placeholder, see TBDs |
| `atlplan/jsonschema_lite.py` | stdlib validator for that subset; rejects unknown keywords; strict JSON loader (no duplicate keys / NaN) |
| `atlplan/validate.py` | P4 schema + semantic checks |
| `atlplan/compile.py` | P5 JSON → Lua `PLAN` |
| `atlplan/lualint.py` | P10 Lua determinism lint |
| `examples/plans/` | P3: 5 plans (3 Germany, 2 USA) covering every feature; `examples/golden/` compiled output; `examples/invalid/` broken plans |

## The plan
```json
{ "protocol": "atl-plan/0", "side": "germany", "title": "...", "summary": "public rationale",
  "retreat_to": "GerRally",
  "waypoints": { "Ford": {"x": 40, "y": 52} },
  "squads": [ { "id": "armour", "units": ["GMed1","GMed2"], "start_delay_s": 20, "stance": "defend",
      "orders":   [ {"kind":"move","to":"Ford"}, {"kind":"attack_move","to":"Village"}, {"kind":"hold","duration_s":60}, {"kind":"hunt"} ],
      "triggers": [ {"id":"retreat40","when":{"strength_below":0.4},"do":{"kind":"move"}} ] } ] }
```
* Units are scenario unit ids (armies are fixed by the scenario, Q27). A unit is in at most one squad. Time = seconds of game time, positions = integer cells.
* **Points** are named: `waypoints` (plan-defined) or the scenario's `named_points`. Orders/triggers reference names only.
* **Orders** (legs, run in sequence; a leg ends when all live units arrived or on timeout):
  `move` (ignore enemies) · `attack_move` (fight on the way) · `hunt` (seek any enemy; never ends) · `hold` (stay; with `duration_s` it is a wait, without it never ends).
  Each takes an optional `stance` that applies from that leg on.
* **Stances**: `hold_fire`, `return_fire`, `defend` (shoot in range, never chase), `attack_anything` (default).
* **Triggers** per squad: `{id, when: <exactly one condition>, do: <action>}`. Checked every executor poll, in list order, while the squad runs its plan. A trigger fires at most once; the first to fire **takes the squad over for good** (remaining orders dropped, units Stop(), then `do`; after a `move`/`attack_move` arrives the squad holds) — S7 semantics.
  * Conditions: `strength_below` (0,1] live HP / starting HP · `time_after_s` battle clock · `enemy_spotted {radius, near?}` a *visible* enemy within radius of waypoint `near` or of the squad · `area_taken {at, radius}` own live unit inside and no visible enemy inside · `squad_destroyed <squad id>`.
  * Actions: `move`/`attack_move` (`to` optional → plan `retreat_to`), `hunt`, `hold`; optional `stance`.
* `summary`/`title`/`name` are display text, never read by the engine.

## Semantic checks (P4) — `error` fails, `warning` passes (`--strict` fails on both)
Errors: `SCHEMA`, `SCENARIO` (bad context), `UNKNOWN-SIDE`, `UNKNOWN-UNIT`, `WRONG-SIDE`, `DUP-UNIT`, `DUP-SQUAD`, `DUP-TRIGGER`, `UNKNOWN-WAYPOINT`, `DUP-WAYPOINT` (collides with a scenario point), `OFF-MAP`, `BAD-SQUAD-REF`, `NO-TARGET` (move/attack_move action with no `to` and no `retreat_to`), `IMMOBILE`.
Warnings: `NO-SCENARIO`, `UNVERIFIED-WAYPOINT` (no scenario), `UNASSIGNED-UNIT`, `UNREACHABLE-ORDER`, `PARTLY-IMMOBILE`, `NEVER-STARTS`, `NEVER-FIRES`, `UNUSED-WAYPOINT`.
Not checked (needs engine data): walkability/pathing, whether waypoints sit inside enemy deploy zones, unit range/ability.

## Compiled Lua (P5)
Deterministic: same input → same bytes (sorted waypoints, fixed field order, no timestamps; header has the plan's canonical sha256). Refuses plans with validation errors, and self-lints its output.
Differences vs the S7 hand-written `PLAN` that the executor (P6/P8, not this track) must handle:
* `waypoints = { ["Name"] = {x,y} }` holds plan-defined points; `Waypoint(name)` must look there first, then `Map.NamedActor`. Bracketed keys because ids may be Lua keywords.
* Players are `side`/`enemy` ids (e.g. `germany`/`usa`), not engine owner names — the executor maps them.
* `startDelay`/`ticks`/`tick_after` are ticks (`--ticks-per-second`, default 25 = OpenRA "default" speed per S7); `pollInterval`, `arriveRadius`, `legTimeout` are compile options (S7 defaults 10/3/1500), not plan content.
* New fields: per-squad `stance`; order `stance`, `ticks` (timed hold); trigger conditions `tick_after`, `enemy_spotted`, `area_taken`, `squad_destroyed` (S7 only had `strength_below`). Trigger `do` may carry `stance`.
* Iteration: squads/orders/triggers/units are arrays (`ipairs`). `waypoints` is only ever indexed by name — never `pairs` it.

## Lua lint (P10)
Token-based (strings/comments/long brackets handled). Errors: `pairs()`/`next()` (L001), `math.random*` (L002), wall-clock `os.*`/`DateTime.Current*` (L004), host access/`require`/`load*`/`io`/`debug`/`collectgarbage` (L005), unbalanced blocks or unterminated strings (L008). Warnings: world-RNG calls `Utils.Random/Shuffle`, `Map.Random*` (L003), `_G`/metatables (L006), `table.sort` (L007). Suppress per line with `-- lint:allow L001 reason`.
Limits: no data-flow — it cannot see actor userdata used as table keys or ordering that comes from elsewhere.
The S7 spike executor lints clean (test `test_spike_executor_clean`; set `S7_LUA` to override the path).
