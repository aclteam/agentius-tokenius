# engine/ — Agentius Tokenius League: game engine (Phase 1)

This folder is the home for **Phase 1: the OpenRA fork / WW2 mod and the headless battle runner**. It is empty apart from this file. Read this before starting any Phase 1 task.

## What we're building

The **Agentius Tokenius League (ATL)**: LLMs act as army generals in historical battles (e.g. Germany vs USA, WW2). Each LLM is called **once**, gets the rules + engine capabilities + full information (map, both armies, enemy start positions), and returns **one JSON battle plan** with squads, orders and if-then triggers. The engine then plays the battle **headless and deterministically** with no further LLM calls; the replay is rendered and shown to viewers, who bet Agentius Tokens on the winner. Battles have a time limit; the side with the lower % of its starting army value left loses.

Source of truth — read the relevant parts, don't duplicate them here:

- [`../docs/atl-plan-draft.md`](../docs/atl-plan-draft.md) — settled decisions (Q1–Q32) and TBDs
- [`../docs/atl-work-split.md`](../docs/atl-work-split.md) — tasks, dependencies, owners, status. **Phase 1 = M1–M12, A1–A5, R1–R5, owner Akezhan.**
- [`../docs/atl-plan-review.md`](../docs/atl-plan-review.md) — team review of the plan
- [`../docs/engine-research/openra-fit.md`](../docs/engine-research/openra-fit.md) — why OpenRA, mod/asset approach, plan-executor options, MVP scope and risks

## Phase 0 spike: in review — recommendation GO on OpenRA

Write-up: [`../docs/engine-research/spike-writeup.md`](../docs/engine-research/spike-writeup.md). All 3 exit criteria PASS; **GO is a recommendation pending Akezhan's confirmation** (S10 = in review).

| Task | Status | Result | Branch / location (all local, unpushed) |
|---|---|---|---|
| S1 | done | bleed `b70cab2` + Mod SDK on .NET 10 | `openra-spike/OpenRA`, `OpenRAModSDK` |
| S2 | done | bots-only game on a dedicated server, stock engine | `openra-spike/S2/` |
| S3 | done | Null platform + `Launch.Bots/MaxTicks/ExitOnGameOver` | `headless-null-platform` @ `7ae02fdfc6` |
| S4 | done | `Launch.Uncapped` ≈120–130× real time, hashes unchanged | `s4-uncapped` @ `ad95daed33` |
| S5 | done | .NET 10 Docker image, arm64 + amd64, ~106 MB | `s5-docker` @ `6fd30cf7f6` |
| INT | done | `Launch.Seed` + deterministic game-over exit | `spike-integration` @ `e78ad85be6` |
| S6 | done | Lua `PLAN` executor, 4 squads (log-verified; human visual check pending) | `openra-spike/S6/` |
| S7 | done | data-driven 40% retreat trigger (log-verified; human visual check pending) | `openra-spike/S7/` |
| S8 | done | Seed 12345 ×3: tick 2553, hash 587868520, 0/851 frames differ; host == Docker; 31–39× | `openra-spike/S8/` |
| S9 | done | replay → 720p MP4 unattended, retreat on screen at 00:50 (human viewing pending) | `spike-final` @ `3e86d04777` |
| S10 | in review | write-up + GO recommendation | `docs/engine-research/spike-writeup.md` |

**Start Phase 1 from branch `spike-final` @ `3e86d0477791eb1265b135ac4ac1e7c827c60881`** (S3 headless + S4 uncapped + S5 Docker + `Launch.Seed` + deterministic game-over exit + S9 replay director/MP4). ⚠️ It currently exists only in Akezhan's local worktree `openra-spike/OpenRA-int`; it must be pushed to a team-visible OpenRA fork before others can use it — check the work split / ask Akezhan for the URL.

Engine launch args added by the spike:

| Arg | Purpose |
|---|---|
| `Game.Platform=Null` | Fully headless (no SDL/GL/audio/fonts) |
| `Launch.Map=<name>` | Start a map directly (stock) |
| `Launch.Bots=Multi0:normal,...` | Bots in slots, host spectates |
| `Launch.Seed=N` | Fixes lobby `RandomSeed` and `World.LocalRandom` → reproducible games |
| `Launch.Uncapped=True` | Headless logic ticks as fast as the CPU allows (~120×) |
| `Launch.MaxTicks=N`, `Launch.ExitOnGameOver=True` | Exit at a tick cap or on the exact deciding tick; replay finalized |
| `Launch.Replay=<file>` + `Launch.ReplaySpeed/ReplayCamera/ReplayZoom/ReplayExitDelay` | Unattended replay playback with auto-camera (for MP4) |

Docker: `docker/` = headless battle runner (env `Map`, `Bots`, `Seed`, `Uncapped`, `MaxTicks`, `ExitOnGameOver`); `docker-render/` = replay → MP4 (env `SPEED`, `CAMERA`, `RES`, ...). Run battles with `--network none`.

Reference implementations to build on (in `openra-spike/`): `S7/src/s7-retreat.lua` (Lua plan executor with data-driven triggers — the seed of P6–P8), `S8/run-docker.sh` (map mount + seeded run), `S8/tools/replay_diff.py` (frame-by-frame replay diff — the seed of R5).

## Environment (from S1)

- Engine: OpenRA `bleed` @ `b70cab2b43d831039b21528ac88f46180ae02b88`. Pin one engine commit; don't float on `bleed`.
- **.NET 10** (bleed targets `net10.0`). On macOS: `brew install dotnet@10` (keg-only), then in every shell:
  ```sh
  export DOTNET_ROOT=/opt/homebrew/opt/dotnet@10/libexec
  export PATH=/opt/homebrew/opt/dotnet@10/bin:$PATH
  ```
- Native libs (SDL2, Lua 5.1, FreeType, OpenAL) come from NuGet — no system installs on macOS.
- Mod SDK: set `ENGINE_VERSION` in `mod.config` to the pinned engine commit, then run `./utility.sh --update-mod release-20250330 --apply --yes` and `./utility.sh --check-yaml` (must be 0 errors). Repeat the update step on every engine bump.
- RA freeware content: installed via the in-game Quick Install into `~/Library/Application Support/OpenRA/Content/ra/`.

## Engine facts learned so far

- **Dedicated server only relays orders**; bots run inside a connected client (`BotControllerClientIndex`). Bots-only games need one client as bot controller (can be a spectator). Server needs `Server.EnableSingleplayer=True`.
- **Headless** = S3's Null platform (`Game.Platform=Null`). SDL `offscreen`/`dummy` drivers do not work on macOS.
- Headless runs: use absolute `Engine.EngineDir`, a **separate `Engine.SupportDir`** (settings.yaml persists `Game.Platform=Null`), and make sure RA content exists there (missing content = silent hang). Always exit via `Launch.MaxTicks`/`ExitOnGameOver`, never kill — killed runs leave replays without metadata.
- Unknown faction picks ("Random") are unseeded — fix factions explicitly in scenarios.
- **Seed:** `LobbyInfo.GlobalSettings.RandomSeed`, chosen by the server (`Server.cs`); not settable via lobby commands. Determinism (S8) needs a `Launch.Seed`-style arg — prefer an **in-process battle runner** (local server) that sets the seed and exits on GameOver (R1).
- Timing: `NetFrameInterval = 3` ticks/net frame; RA `fastest` ≈ 2× normal speed. Uncapping is S4.
- Server-side replays (`Server.RecordReplays=True`) are finalized cleanly; client replays need a clean exit.
- No formations in OpenRA — squads need regroup/leash logic (P7).

## Phase 1 scope (from the plan; details in the work split)

- **1A Mod & rules (M1–M12):** mod from Mod SDK; strip economy/production/base building; armies spawned in deploy zones from a scenario (points-budget roster); Germany + USA, ~6 unit types each (rifle squad, MG team, AT team, medium tank, heavy tank/TD, howitzer); weapons/armour/`Versus`; suppression/morale via conditions (crib from WW3MOD); per-unit point value; time-limit win condition on % army value; in-battle fog of war.
- **1B Map & art (A1–A5):** minimal placeholder tileset, one ~64–96-cell map with deploy zones, placeholder sprites, sprite spec doc.
- **1C Headless runner (R1–R5):** battle entry point (map + 2 plans + seed, no lobby), result JSON on game over, replay + map artifacts, .NET 10 Docker image with digest per battle, determinism CI.

Still **TBD** in the plan — don't silently decide them; flag and ask: Q14 stack, Q15 battle scale, Q34 in-battle fog, Q35 replay format, Q36 art.

## Rules for sessions working here

- Read the task row in `../docs/atl-work-split.md`; set **Owner/Status** when starting and finishing, and link the PR/commit in **Notes**.
- Keep the **plan protocol engine-agnostic** (Phase 2 owns it) — nothing in the mod should assume a specific LLM.
- **Determinism first:** no unsynced randomness, no iteration over unordered collections in sim/Lua code, seeded RNG only.
- **Licensing:** engine/executor/runner code derived from OpenRA is GPL-3.0. Keep our art, balance data, plans and league backend separable. Decide where the mod repo lives (this folder vs a separate public GPL repo) at M1 and record it here.
- Don't commit OpenRA engine sources, build output or RA content into this repo.
- Coordinate via the docs; the team is Akezhan (Phases 1–2), Shamil (3–4), Batyr (5–6).
