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
| [`runner/`](runner/README.md) | Map + 2 plans + seed to `result.json`, replay and battle map; determinism check; Docker build script |
| [`render/`](render/README.md) | Replay to MP4 in Docker (Xvfb + FFmpeg), built on top of the runner image |
| `../harness/` | Python LLM pipeline (Phase 3) and replay overlay/upload (Phase 4) |

### Engine fork (`../../openra-spike/` from this folder, next to the repo)

One git repository with several worktrees, based on OpenRA `bleed` @ `b70cab2b43` (pinned; don't float). Remotes: `origin` is upstream OpenRA (never push ATL work there); `atl` is the private backup `akezhanmussa/openra-atl`, which is **still empty (push pending)**. All ATL engine work therefore exists only on Akezhan's laptop.

| Worktree | Branch @ tip | Holds |
|---|---|---|
| `OpenRA-runner` | `p1-runner` @ `28429a2818` | Current runner, mod and executor; default engine for `runner/` scripts; unrun determinism workflow |
| `OpenRA-release` | `atl-release` @ `c059326dbe` | Current release work, including ATL replay rendering fixes |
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
- Determinism check: `./ci.sh` (build + host + Docker; `ATL_NO_DOCKER=1` for host only). It is run by hand.
- Host builds need .NET 10:
  ```sh
  export DOTNET_ROOT=/opt/homebrew/opt/dotnet@10/libexec
  export PATH=/opt/homebrew/opt/dotnet@10/bin:$PATH
  ```

## Current status

| Area | State |
|---|---|
| Phase 0 spike (S1-S10) | done; GO accepted |
| Mod and rules, map and art (M1-M12, A1-A5) | done; placeholder art |
| Runner (R1-R4) | done; image is local only (no registry), native amd64 untested |
| Determinism CI (R5) | **review**: `ci.sh` passes by hand; the GitHub workflow has never run |
| Plan protocol and executor (P1-P11) | done |
| Harness to runner (L10) | **todo**; needs the roster decision below first |
| Replay media (V1-V5) | V1, V2, V4 in progress; V3 (event log) todo; V5 review. No live render accepted yet |

**Next for the fork:** push to `openra-atl`, then enable the R5 workflow (steps in `runner/README.md`; keep Actions disabled for the first push, disable upstream's `ci.yml`, add the `AT_DEPLOY_KEY` secret). The runner README's "the engine fork has no remote" predates the `atl` remote.

## Open decisions

Don't decide these silently; flag them and ask.

- **Roster ownership (before L10):** the runner takes armies from the map's `scenario.yaml`. Either the harness copies the map's rosters, or the runner learns to accept approved armies (needed for L8 to have any effect). Other harness/runner mismatches (side names, unit ids, zones, time limit) are listed in `HANDOVER-L10.md`.
- **Q14** stack: the code follows the suggested OpenRA + Lua + Python + Docker stack, but the plan still lists it as TBD.
- **Q15** battle scale (rosters, budgets, time limit, map size, named points).
- **Q34** fog: on; trigger conditions respect it, the `hunt` order does not.
- **Q35** replay format and **Q36** art.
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
