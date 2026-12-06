# Godot migration: work plan and split

_2026-12-06, based on `main` at `7b2c753`. Merged from two planners: one for the simulation (`GS` tasks), one for viewer, integration and cutover (`GP` tasks). Estimates are **low confidence**: nothing has been built, run or measured._

## At a glance

| Person | Mainly | Days |
|---|---|---|
| **Akezhan** | Decisions, simulation core, combat, executor orders | 39.5 |
| **Shamil** | Data format, viewer, executor triggers, harness and runner switch | 30 |
| **Batyr** | CI, tests, fog, referee, video render, camera, parity, cutover | 33 |
| **Total** | before contingency | **102.5** |

- With 25–50% contingency, expect about **130–155 person-days**. This is well above report 05's 10–15 weeks (50–75 days).
- The longest chain runs through Akezhan: about 10 weeks to a working simulation if full time, 13–15 with league work. Parity and cutover follow.
- The first fight card ships on OpenRA. OpenRA stays official until parity.

## Assumptions (none is decided)

1. The simulation is our own integer-only C# library in `engine/sim/` (.NET 10, no Godot types).
2. Godot 4.7.2 only draws and renders a battle log. This drops report 01's headless Godot parity host.
3. A typed executor reads `atl-plan/0` JSON. The protocol is frozen during the port and today's quirks are kept.
4. Scope is today's battle: `crossroads`, 12 unit types, placeholder balance, `atl-result/0`, a 2D 720p MP4.
5. Agents get no access to the OpenRA fork. **HUMAN** tasks are done by a person by hand. If access is approved, re-plan GS14, GS21, GS22, GP4 and GP7.

## Rules

- League work wins every conflict. O6 and O7 do not wait for the migration.
- Until O7, Shamil and Batyr spend at most about 2 days a week on this.
- Do not break `engine/runner`, the Lua compiler or the plan protocol before cutover. The fork's CI checks out this repo's `main`.
- Never switch engines between a fight's plan publication and its premiere.

## Gates

| Gate | Passes when | If it fails |
|---|---|---|
| **G0 Go** | Goal, licence, fork access, rosters and a time cap are recorded; the fork restores on a second machine | Do not start |
| **G1 Look** | A real OpenRA battle is drawn in Godot, and the team decides it still needs a rewrite | If drawing is enough: **stop, keep the OpenRA simulation** |
| **G2 Spike** | Identical hashes and log bytes on macOS arm64, Linux arm64 and amd64; no permanent bridge deadlock; at least 2x real time; unattended MP4 in Docker | Stop, stay on OpenRA |
| **G3 Movement** | No stuck units in 200 seeded crossings | Stop after 5 extra days |
| **G4 Combat** | Rule tests pass; 1000 mirrored battles show no side bias (45–55%); battle log v1 frozen | Stop if the re-estimate exceeds the cap |
| **G5 Runner** | Example plans run end to end; 200 seeds with no crash or undecided battle | No parity testing yet |
| **G6 Parity** | One battle goes from job claim to staging settlement; parity report and 10 videos accepted; rollback drill passed | Stay on OpenRA |
| **G7 Cutover** | One public card on Godot, then two more with rollback available | Roll back |

Parity means the same contract, the specified rules, self-determinism and equal or better watchability. It does **not** mean the same winners.

## Tasks

### G0: decisions and safety

| ID | Task | Depends on | Owner | Days | Done when |
|---|---|---|---|---|---|
| GS1 | Decide what the move is for, what would keep us on OpenRA, and the time cap (all three attend) | – | Akezhan | 0.5 | Written in `migration/` |
| GS2 | **HUMAN** Decide licence (independent or GPL-3.0), clean-room rule and fork access | GS1 | Akezhan | 0.5 | Recorded |
| GS3 | **HUMAN** Restore the fork on a second machine, run one battle, save runner and render images | – | Batyr | 1 | Battle runs there; images stored off the laptop |
| GS4 | Decide roster ownership, unit ids, result schema version and file names (all three attend) | GS1 | Shamil | 0.5 | Recorded; L10 handover updated |

### G1: can Godot just draw today's battles?

| ID | Task | Depends on | Owner | Days | Done when |
|---|---|---|---|---|---|
| GS5 | Battle log v0 draft with a hand-written sample | GS1 | Akezhan | 1 | Viewer work can start |
| GP2 | Co-write the log format; generator for a fake 18 v 18 log | GS5 | Shamil | 1 | Fixture validates |
| GP3 | Minimal viewer: shapes, 25 ticks/s to 30 fps, no simulation code | GP2 | Shamil | 2 | Plays a log; a human sees the retreat |
| GS6 | Opt-in position and HP trace in `engine/runner/telemetry.lua`, converted to log v0. A **HUMAN** runs it; building a new image needs fork approval | GS5 | Shamil | 1.5 | A real battle plays in GP3; outputs unchanged with the trace off |
| GP1 | Render spike: Godot, Xvfb and software GL in Docker, about 100 units with effects | – | Batyr | 2 | A 900 s battle renders in under 60 min on 4 vCPU; 20 runs without a hang |
| GP4 | **HUMAN** Freeze OpenRA reference results: at least 5 plan pairs x 100 seeds and 5 videos | GS2 | Akezhan | 1 | Stored outside the fork with the image digest |
| GP5 | Move `plan_digest()` out of `compile.py`, keeping the old import | – | Shamil | 0.5 | Tests pass; digests and determinism CI unchanged |

### G2: simulation spike (8 working days, invented numbers)

| ID | Task | Depends on | Owner | Days | Done when |
|---|---|---|---|---|---|
| GS7 | `engine/sim` skeleton: fixed-point maths, own random generator, banned-call checks | G1 | Akezhan | 1.5 | A banned call fails the build |
| GS8 | Data JSON v0 for units, weapons, armour, map, zones, points | GS4 | Shamil | 1.5 | C# and Python load the same files |
| GS9 | Grid, integer pathfinding, blocking, direct fire, three orders, one retreat trigger | GS7, GS8 | Akezhan | 3 | 18 v 18 reaches a result |
| GS10 | Per-tick state hash, log writer, console host | GS5, GS9 | Akezhan | 1.5 | Same inputs give identical bytes |
| GS11 | CI: 100 seeds on three platforms, plus a changed-seed control | GS10 | Batyr | 1.5 | One run shows all comparisons |
| GS12 | Bridge deadlock test; measure speed, memory, log size | GS9 | Batyr | 1 | Numbers recorded |
| GP27 | Render the spike log to MP4 in Docker | GP1, GP3, GS10 | Batyr | 0.5 | Unattended MP4 |
| GS13 | Go or no-go review (all three attend) | GS11, GS12, GP27 | Akezhan | 0.5 | Recorded |

### G3: movement

| ID | Task | Depends on | Owner | Days | Done when |
|---|---|---|---|---|---|
| GS14 | Terrain converter; a **HUMAN** runs it on `crossroads`, keeping unit ids and named points | GS13 | Akezhan | 1 | Map passes the schema |
| GS15 | Pathfinding: terrain costs, tie-breaks, unreachable targets | GS14 | Akezhan | 2 | Tests pass |
| GS16 | Movement, turning, stopping, definition of "idle" | GS15 | Akezhan | 2 | Tests pass |
| GS17 | Traffic: reservation, waiting, repath, nudging | GS16 | Akezhan | 3 | A full army crosses both bridges |
| GS18 | Several infantry per cell | GS16 | Akezhan | 1.5 | Tests pass |
| GS19 | Soak tool: 200 seeds and a stuck-unit detector | GS16 | Batyr | 1.5 | One command |
| GS20 | Fix jams; gate review | GS17, GS18, GS19 | Akezhan | 2 | G3 passes |

### G4: combat and referee

Start GS21 and GS22 during G2. They need no code, and left late they add 4 days to the longest chain.

| ID | Task | Depends on | Owner | Days | Done when |
|---|---|---|---|---|---|
| GS21 | **HUMAN** Type unit, weapon, armour and vision values, including engine defaults | GS2, GS8 | Akezhan | 2.5 | 12 units load; second person spot-checks |
| GS22 | **HUMAN** Behaviour spec: suppression, referee rounding and tie-breaks, target priority; check the fork's executor matches ours | GS2 | Akezhan | 1.5 | Committed |
| GS23 | Rule tests from the spec | GS21, GS22 | Batyr | 2 | Fail before the code exists |
| GS24 | Targeting and four stances | GS20, GS22 | Akezhan | 2.5 | Tests pass |
| GS25 | Range, reload, burst, turrets | GS21, GS24 | Akezhan | 2 | Tests pass |
| GS26 | Projectiles, splash, armour table, damage order | GS25 | Akezhan | 2.5 | Tests pass |
| GS27 | Attack-move and hunt | GS24 | Akezhan | 1.5 | Tests pass |
| GS28 | Fog of war | GS16, GS22 | Batyr | 1.5 | Tests pass |
| GS29 | Suppression | GS26 | Shamil | 1.5 | Tests pass |
| GS30 | Referee with all five end reasons | GS10, GS22 | Batyr | 1 | A test per reason |
| GS31 | Fairness run, freeze log v1, re-estimate | GS23, GS26–GS30 | Akezhan | 1.5 | G4 passes |

### G5: executor, runner, determinism

| ID | Task | Depends on | Owner | Days | Done when |
|---|---|---|---|---|---|
| GS32 | C# plan loader | GP5, GS8 | Shamil | 1 | Example plans load |
| GS33 | Fake world and executor tests from report 03, section 3 | GS22 | Shamil | 2 | Checklist covered |
| GS34 | Executor: orders, regroup, hold leash | GS33, GS27 | Akezhan | 2.5 | Tests pass |
| GS35 | Executor: five triggers, fog-honest | GS34, GS28 | Shamil | 2 | A test per trigger |
| GS36 | Write `events.json` and `strengths.json` in today's formats | GS30, GS34 | Shamil | 1 | Overlay accepts them |
| GS37 | Console host: exit codes and outputs | GS30, GS32 | Batyr | 1.5 | Result validates |
| GS38 | `run_sim.py` with today's flags plus `--scenario`; publish a fixed-output stub early (after GS8) | GS32, GS37 | Shamil | 2 | Exit codes tested |
| GS39 | Runner Docker image | GS37 | Batyr | 1 | Digest in the result |
| GS40 | Determinism corpus of about 20 plan/seed pairs | GS35, GS38 | Batyr | 2 | Passes; control differs |
| GS41 | Corpus in CI on three platforms | GS11, GS39, GS40 | Batyr | 0.5 | Green on push |
| GS42 | Gate review and handover to parity (all three attend) | GS29, GS31, GS36, GS41 | Akezhan | 1 | G5 passes |

### Alongside G3–G5: viewer, video, harness

| ID | Task | Depends on | Owner | Days | Done when |
|---|---|---|---|---|---|
| GP6 | New placeholder art (CC0 or own) with a licence manifest | G2 | Batyr | 2 | 12 types distinguishable |
| GP7 | **HUMAN**, optional: provenance check if any fork art is reused | GS2 | Akezhan | 0.5 | Yes or no per asset set |
| GP8 | Viewer: terrain, units, facing, turrets, HP | GP3, GP6, GS8 | Shamil | 2.5 | All from data files |
| GP9 | Map preview PNG for the website | GS14 | Batyr | 0.5 | Admin page shows it |
| GP10 | Prompt capabilities and points catalog from data JSON | GS8, GS21 | Shamil | 1.5 | No OpenRA YAML needed |
| GP11 | Pass the approved scenario and rosters to the runner | GS4, GS38 stub | Shamil | 1.5 | A non-default roster runs on the stub |
| GP12 | Viewer effects: shots, arcs, deaths, suppression, triggers | GP8 | Shamil | 2 | Every event has a cue |
| GP13 | Auto-camera planned from the full log | GP8 | Batyr | 3 | No major fight off screen in 3 battles |
| GP14 | Render image: log in, `replay.mp4` out | GP1, GP8 | Batyr | 2 | One command |
| GP15 | Existing overlay on the new video | GP14 | Shamil | 1 | Bars and clock match the action |
| GP16 | Battle job switch between `openra` (default) and `atl` | GP5, GS38 | Shamil | 2 | Old jobs still verify |
| GP17 | Media step picks the matching renderer | GP14, GP16 | Shamil | 1 | One command for both |

### G6 and G7: parity and cutover

| ID | Task | Depends on | Owner | Days | Done when |
|---|---|---|---|---|---|
| GP18 | Staging end to end, including a forced failure | GP11, GP15, GP17, GS39 | Batyr | 1.5 | Bets settle; incident appears |
| GP19 | Comparison script against the reference set | GP4, GP16 | Batyr | 2 | A table per plan pair |
| GP20 | Run it and triage; agree thresholds first | GP19, GS42 | Batyr | 1.5 | No stuck battles; large gaps explained |
| GP21 | Website labels results by engine or season | GS4 | Batyr | 1.5 | Benchmarks never mix unlabelled |
| GP22 | Everyone watches 10 videos (0.5 day each) | GP13, GP15, GP20 | All | 1.5 | Accepted, or defects filed |
| GP23 | Cutover and rollback runbook | GP18 | Batyr | 1 | Images restore on a second machine |
| GP24 | Rollback drill on staging | GP23 | Shamil | 0.5 | Under 30 min, no code change |
| GP25 | First Godot card | G6, GP21, GP24 | Batyr | 0.5 | Card settles |
| GP26 | After two clean cards, remove the OpenRA adapters | GP25 | Shamil | 1 | Tests pass; old videos still play |

A failed render is re-rendered from the saved log. A failed simulation is never silently re-run on the other engine: postpone the fight.

## Effect on open league work

| Work | Advice |
|---|---|
| L3, L6, L7, L9, V4, V5, website and ops rows | Survive. Finish as planned |
| L1, L10, V1–V3 | Partly replaced at cutover. Accept them for the first card, add no features |
| Further OpenRA camera, effects or art polish | **Stop.** Likely wasted |
| New OpenRA maps for ATL 101 | **Avoid.** Use `crossroads` variants |

## Risks to the first card, migration or not

- No listed task covers the process that claims website jobs and posts results.
- The graphical render image is not yet accepted.
- Only `crossroads` runs, with fixed rosters, so three distinct fights need a decision.
- Runner images exist only locally.

## What the earlier reports now get wrong

Since reports 01–05: the fork has a private backup (restoring it is unproven), determinism CI runs there, the runner writes strength and event files, the battle job and media staging exist, and V1–V5 and L10 are in review.
