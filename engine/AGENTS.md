# engine/: Agentius Tokenius League game engine

Plan protocol, plan executor, headless battle runner and replay renderer (Phases 1 and 2, plus the Phase 4 renderer). The engine itself and the WW2 mod live in a separate OpenRA fork, not in this repo. Status below is as of 2026-12-06; the work split is authoritative.

> **Before touching the engine fork (`openra-spike/`): get the user's go-ahead.** The fork carries upstream OpenRA's own `AGENTS.md`, which bars automated agents from modifying, analyzing or contributing to that repository. A task that mentions the fork is not a go-ahead by itself. This includes building from it (`build_image.sh`, `ci.sh`, host-mode battles). Do not edit that `AGENTS.md`.

## What we're building

In the **Agentius Tokenius League (ATL)**, LLMs act as army generals in historical battles. Each model is called **once**, gets the rules, engine capabilities and full information, and returns **one JSON battle plan** (squads, orders, if-then triggers). The engine plays it **headless and deterministically** with no further LLM calls. Viewers watch the replay and bet Agentius Tokens. At the time limit, the side with the lower % of its starting army value loses.

## Read first

- [`../docs/atl-plan-draft.md`](../docs/atl-plan-draft.md): settled decisions and TBDs (its Progress and Q33 entries are out of date)
- [`../docs/atl-work-split.md`](../docs/atl-work-split.md): tasks, owners, status
- [`runner/README.md`](runner/README.md) and [`runner/HANDOVER-L10.md`](runner/HANDOVER-L10.md): running battles, and how the harness should call the runner
- [`../docs/learning/atl-engine-explained.md`](../docs/learning/atl-engine-explained.md): beginner's guide to the engine
- [`../docs/engine-research/spike-writeup.md`](../docs/engine-research/spike-writeup.md): Phase 0 evidence (GO on OpenRA, accepted 2026-12-06)

## Layout

| Path | What |
|---|---|
| [`plan-protocol/`](plan-protocol/README.md) | `atl-plan/0` schema, validator, plan-to-Lua compiler, Lua determinism lint, examples. Python stdlib only; `./run_tests.sh` (40 tests) |
| `executor/executor.lua` | Generic Lua executor: squads, orders, regroup/leash, fog-honest triggers. **Battles do not load this copy**: the runner takes `engine-lua/executor.lua` from the engine tree or image |
| [`runner/`](runner/README.md) | Map + 2 plans + seed to `result.json`, replay, battle map and telemetry JSON; determinism check; Docker build script |
| [`render/`](render/README.md) | Replay to MP4 in Docker (Xvfb + FFmpeg). **Does not work as documented**; see [`../demo/RENDER-BUGS.md`](../demo/RENDER-BUGS.md) and [Film a battle](#film-a-battle) |
| `../harness/` | Python LLM pipeline (Phase 3) and replay overlay/upload (Phase 4) |
| [`../demo/`](../demo/README.md) | Local end-to-end fight and the working renderer script |

### Engine fork (`../../openra-spike/` from this folder, next to the repo)

One git repository with several worktrees, based on OpenRA `bleed` @ `b70cab2b43` (pinned; don't float). Remotes: `origin` is upstream OpenRA (never push ATL work there); `atl` is the private backup `akezhanmussa/openra-atl` (13 branches pushed 2026-12-06; Actions enabled for the determinism check). Push after new engine commits, but read the warning about upstream workflows in `runner/README.md` before pushing any branch other than `p1-runner`.

| Worktree | Branch @ tip | Holds |
|---|---|---|
| `OpenRA-runner` | `p1-runner` @ `dbf4804b86` | Default engine for `runner/` scripts; determinism workflow. Its replays desync on the release renderer |
| `OpenRA-release` | `atl-release` @ `c059326dbe` | Release work, ATL replay rendering (`docker-render/`); default engine for `demo/`. No determinism CI |
| `OpenRA-mod`, `OpenRA-exec` | `p1-mod` @ `4740377d55`, `p1-exec` @ `9daa8947f5` | Mod/map/art (M, A; see `ATL-MOD-NOTES.md`) and executor (P6-P9) |
| `OpenRA-int` | `spike-final` @ `3e86d04777` | Phase 0 result: headless, uncapped, seeded runs, ReplayDirector |

Other spike and `p2-*` (art, camera, effects, demo) worktrees sit alongside.

## Run a battle

Needs the fork go-ahead above, unless an `atl-runner` image already exists. Docker on macOS means colima.

```sh
cd engine/runner
colima start
./build_image.sh        # image atl-runner, built from ../../../openra-spike/OpenRA-runner
python3 -I run_battle.py examples/germany.json examples/usa.json \
  --seed 12345 --image atl-runner --out ~/atl-battles/001
```

- `--out` must be new or empty, and under `$HOME` with colima.
- Output: `result.json`, `replay.orarep`, `map.oramap`, `inputs/`, `engine.log`. Exit 0 ok, 1 battle failed, 2 bad plan or usage.
- `--print-scenario --image atl-runner` prints the unit ids and named points plans must use. Only the `crossroads` map works. Its 50 s time limit is a placeholder, so pass `--time-limit`.
- Use `runner/examples/` plans. The `plan-protocol/examples` plans use placeholder ids.
- Determinism check: `./ci.sh` (build + host + Docker; `ATL_NO_DOCKER=1` for host only). CI runs it on fork pushes to `p1-runner`; after changes in this repo, run it by hand.
- Host builds need .NET 10:
  ```sh
  export DOTNET_ROOT=/opt/homebrew/opt/dotnet@10/libexec
  export PATH=/opt/homebrew/opt/dotnet@10/bin:$PATH
  ```

## Film a battle

Battle and renderer must run the same engine commit. A replay from the default `OpenRA-runner` engine goes out of sync on the `atl-release` renderer, so run battles to be filmed on `OpenRA-release` (needs the fork go-ahead; host build as above):

```sh
# from the repository root
python3 -I engine/runner/run_battle.py engine/runner/examples/germany.json engine/runner/examples/usa.json \
  --seed 7 --engine ../openra-spike/OpenRA-release --out ~/atl-battles/002
demo/render.sh ~/atl-battles/002   # writes replay.mp4 there; uses the fork's docker-render/
```

## Current status

| Area | State |
|---|---|
| Phase 0 spike (S1-S10) | done; GO accepted |
| Mod and rules, map and art (M1-M12, A1-A5) | done; placeholder art |
| Runner (R1-R4) | done; image is local only (no registry); native amd64 exercised by R5 CI |
| Determinism CI (R5) | done for fork pushes to `p1-runner`; changes in this repo alone do not trigger it |
| Plan protocol and executor (P1-P11) | done |
| Harness to runner (L10) | **review**; runs saved claims whose approved rosters match the selected map. Live acceptance is pending |
| Replay media (V1-V5) | **review**; `render/` has open bugs ([report](../demo/RENDER-BUGS.md)); live render, camera, telemetry, overlay and upload acceptance are pending |
| First LLM-vs-LLM fight | run locally on 2026-12-06, host mode on `OpenRA-release` ([record](../demo_run/run_one_Dec_6/README.md)); not an L10 or O6 acceptance |

## Open decisions

Don't decide these silently; flag them and ask.

- **Roster ownership:** the runner takes armies from the map's `scenario.yaml`. L10 checks that the approved rosters match. Accepting a different approved L8 roster requires a runner change. Other harness/runner mismatches (side names, unit IDs, zones, time limit) are listed in `runner/HANDOVER-L10.md`.
- **Q14** stack: the code follows the suggested OpenRA + Lua + Python + Docker stack, but the plan still lists it as TBD.
- **Q15** battle scale (rosters, budgets, time limit, map size, named points).
- **Q34** fog: on; trigger conditions respect it, the `hunt` order does not.
- **Q35** replay format and **Q36** art.
- **Godot migration:** investigated and planned in [`../migration/`](../migration/README.md), not decided. Until a cutover, don't break the runner, Lua compiler or plan protocol for it.
- **Public GPL source:** the fork backup is private; distributing the image or engine obliges us to publish the source.

## Rules

- Read the task row in the work split; set **Owner/Status** when starting and finishing, and link the PR/commit in **Notes**.
- Keep the **plan protocol engine-agnostic**; nothing in the mod or protocol should assume a specific LLM. No auto-repair of invalid plans.
- **Determinism first:** no unsynced randomness, no iteration over unordered collections in sim/Lua code, seeded RNG only. Lint Lua (`plan-protocol/lua_lint.py`) and run the determinism check after engine, mod, executor, compiler or runner changes.
- The mod's `AtlBattle` trait is the only judge of a battle.
- **Licensing:** code derived from OpenRA is GPL-3.0. Keep our art, balance data, plans and league backend separable.
- Don't commit OpenRA engine sources, build output or RA content into this repo.
- Coordinate via the docs: Akezhan (Phases 1-2), Shamil (3-4), Batyr (5-6).

## Engine gotchas

- Headless means `Game.Platform=Null`; SDL `offscreen`/`dummy` drivers don't work on macOS.
- Use an absolute `Engine.EngineDir` and a separate `Engine.SupportDir` (the Null platform setting persists). Missing game content there hangs silently.
- Exit via `Launch.MaxTicks`/`Launch.ExitOnGameOver`; a killed run leaves a replay without metadata.
- Reproducibility needs `Launch.Seed`; stock OpenRA is not seedable. Fix factions explicitly ("Random" is unseeded).
- OpenRA has no formations; the executor's regroup/leash logic stands in.
