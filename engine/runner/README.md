# ATL headless battle runner (Phase 1C: R1-R5)

Map + 2 plans + seed in, `result.json` + replay + battle map out. No lobby, no LLM calls.

This folder holds only our wrapper scripts and data. The engine, mod, plan executor and Dockerfile live in the local
OpenRA fork (branch `p1-runner`, worktree `openra-spike/OpenRA-runner`; backed up to the private `akezhanmussa/openra-atl`).

## Run a battle

```sh
cd engine/runner
colima start                      # macOS, docker only
./build_image.sh                  # -> image atl-runner (needs network at build time only)
python3 -I run_battle.py PLAN_A.json PLAN_B.json --seed 12345 --image atl-runner --out ~/atl-battles/001
```

Without docker, on a built engine tree: replace `--image atl-runner` with nothing (default engine:
`../../../openra-spike/OpenRA-runner`) or `--engine DIR`. Build it with
`dotnet build -c Release -p:TargetPlatform=osx-arm64`.

| Flag | Meaning |
|---|---|
| `--seed N` | 32-bit integer |
| `--out DIR` | new or empty. With docker on colima it must be under `$HOME` (only that is shared with containers) |
| `--map` | base map under `mods/atl/maps` (default `crossroads`; also needs `scenarios/<map>.points.json` here) |
| `--time-limit S` | seconds of game time; default is the map's `scenario.yaml` (crossroads: 50 s, a placeholder) |
| `--platform` | e.g. `linux/amd64` for a non-native image |
| `--timeout S` | wall-clock kill switch (default 600) |
| `--keep-work` | keep the engine support dir (logs) in `OUT/work` (always kept on failure) |

Exit codes: 0 `result.json` written; 1 battle failed (`OUT/error.json`, `OUT/engine.log`); 2 invalid plan or usage
(nothing was run; validator messages on stderr, no auto-repair).

## Writing plans

`python3 -I run_battle.py --print-scenario [--image atl-runner]` prints the scenario context (unit ids, types, points,
named points, time limit) that plans are validated against. Format: [`../plan-protocol`](../plan-protocol/README.md).
Unit ids are `G`/`U` + `Rifle|Mg|At|Med|Heavy|How` + number. Examples: `examples/germany.json`, `examples/usa.json`.

## Output

| File | Content |
|---|---|
| `result.json` | schema: `result.schema.json`. Winner or draw, reason, army value % per side, duration, seed, sync hash, plan hashes, map UID/hash, image digest, engine commit |
| `replay.orarep` | engine replay (stock format, Q35 undecided) |
| `map.oramap` | the exact map that ran: terrain, both armies, compiled plans, executor. Needed to play the replay |
| `inputs/` | the two plan files and the scenario context |
| `engine.log` | engine stdout, including executor trigger lines |
| `events.json` | change-only telemetry for destroyed roster units, squad health, and occupancy control within areas referenced by `area_taken` plan triggers |
| `strengths.json` | timed surviving point values in permille for replay overlays, ending at the authoritative result |

If telemetry extraction fails, the official result and replay are still saved.
Inspect `telemetry-error.json` and `engine.log` before preparing the video.

To play a replay elsewhere, put `map.oramap` in `<support dir>/maps/atl/{DEV_VERSION}/` (literal braces) first.

`image_digest` is the local docker image ID. Nothing is pushed to a registry, so keep the image (or `docker save` it)
for as long as a battle must stay re-runnable; rebuilding the same commit does not give the same ID.

## How a battle is put together

1. Read the base map, `scenario.yaml`, rules and `executor.lua` (from the image in `--image` mode).
2. Validate and compile both plans (`../plan-protocol`).
3. Write `map.oramap`: the armies become **named map actors** (the executor looks units up by name at load, before the
   mod's tick-0 spawner would create them). The layout copies the spawner's; the budget is checked here.
4. Run headless (`Game.Platform=Null`, `Launch.Seed`, `Launch.Uncapped`). Bots `scripted` only fill the slots.
5. **The only judge is the mod's `AtlBattle` trait** (lower % of starting army value loses). The executor runs with
   `ATL_CONFIG.judge = false`: no objectives, no end of match.

## Determinism check (R5)

```sh
./ci.sh                 # build engine + image, then check host and docker; ATL_NO_DOCKER=1 for host only
python3 -I check_determinism.py --image atl-runner [--seed N] [--time-limit S] [PLAN_A PLAN_B]
```

**CI is on for the engine fork.** `.github/workflows/atl-determinism.yml` on `p1-runner` runs `ci.sh` on
`ubuntu-24.04` (amd64) in the private `akezhanmussa/openra-atl`
([first run](https://github.com/akezhanmussa/openra-atl/actions/runs/47697258450),
[second run](https://github.com/akezhanmussa/openra-atl/actions/runs/47697619017), both passed).

* It reads this repo's default branch with a read-only deploy key; the private half is the fork repo's secret
  `AT_DEPLOY_KEY`.
* **A change in this repo alone does not trigger it**, and the workflow is not on the fork's default branch, so GitHub
  offers no "Run workflow" button. Re-run the latest run (it checks out this repo's `main` again) or run `ci.sh` by
  hand. `hooks/pre-push` is a sample that is not installed.
* **Other fork branches have no determinism check and still carry upstream's workflows**, which could not be disabled
  in GitHub's settings because it has never registered them. They are deleted on `p1-runner` only. Before pushing
  code to another branch (e.g. `atl-release`), delete `ci.yml` there: it runs on code pushes and has a Windows job.
  Release-style tags (`release-*`, `playtest-*`, `devtest-*`) on such a branch would start upstream packaging.

Harness integration (L10): [`HANDOVER-L10.md`](HANDOVER-L10.md).

## Not decided here (placeholders kept)

* Q14 stack, Q15 battle scale (rosters, budgets, time limit, map size, named points), Q35 replay format, Q36 art.
* Q34 fog: the mod's stock setting (on) is kept. Trigger conditions respect fog; the `hunt` order does not (engine
  `Hunt` ignores visibility). The scenario context gives plan authors both armies.
