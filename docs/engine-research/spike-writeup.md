# Phase 0 spike write-up: OpenRA go/no-go (S10)

_Date: 2026-11-29. Prepared for Akezhan's review. Engine: OpenRA `bleed` @ `b70cab2`, .NET 10. Hosts tested: macOS arm64 directly, plus Docker on linux/arm64 (native) and linux/amd64 (emulated) via colima._

## Recommendation (Akezhan to confirm): **GO. Build the league on an OpenRA fork.**

> **Status: recommendation, not a final decision.** S10 stays **in review** until Akezhan confirms it in [`../atl-work-split.md`](../atl-work-split.md). See "Open risks and gaps": the human visual checks are not done yet, and the branches exist only on Akezhan's laptop.

All three exit criteria from [`openra-fit.md` §3.5](openra-fit.md) passed with evidence from logs, hashes and replay diffs. The riskiest assumption in the design held bit-for-bit: a conditional battle plan, run headless, plays out exactly the same for a given seed, both on a laptop and in a Linux container. No result points to the own-sim fallback.

## Exit criteria

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Headless run in Docker at more than 2× real time | **PASS** | The Null platform (`Game.Platform=Null`) loads no SDL, GL, audio or fonts (S3). With `Launch.Uncapped`, bot games ran at **~120–130×** real time on the host, and a full ~32-min game took ~19 s (S4). The scripted S7 battle ran at **31–39×** (engine-measured) in Docker and 48–50× on the host. End to end, including container start and map load, that is **~8.5 s per battle** (~12×) (S8). The image works on linux/arm64 and linux/amd64 and is ~106 MB compressed (S5). |
| 2 | Same plan + seed gives an identical replay hash twice | **PASS** | S7 fixture with `Seed=12345`, run twice in Docker and once on the host: every run ended at **tick 2553** with **sync hash 587868520**, all 36 `[S7]` lines were byte-identical, and **0 of 851 replay frames** differed. `Seed=999` gave a different game (tick 2628, hash -1105391976). Host and Docker matched for both seeds (S8). |
| 3 | A 4-squad hand-written plan with one "below 40% → retreat" trigger visibly executes in the rendered replay | **PASS** (*agent-verified; human viewing pending*) | The trigger fired in **7/7** headless runs (S8) and in 2 GUI runs (S7). The S8 seed-12345 replay rendered unattended to a **720p MP4** at ~3.75×: 851/851 frames, no desync, the 36 `[S7]` lines identical to S8, 7.26 MB, 35 s to render. In a frame extracted at **00:50**, the on-screen log shows `alpha: retreat40 -> move Rally` with the camera on the ambush, and the last frame shows "s8 (Won)" (S9 acceptance). |

### Per-task results

| Task | Result | Key evidence | Where |
|---|---|---|---|
| S1 | PASS | `bleed` `b70cab2` and the Mod SDK build on **.NET 10**, and a stock RA skirmish runs | `openra-spike/OpenRA`, `OpenRAModSDK`; `S1-notes.md` |
| S2 | PASS | A bots-only game on a dedicated server with a stock engine and a scripted lobby. The server only relays orders, so a client must control the bots. | `openra-spike/S2/`; `S2-notes.md` |
| S3 | PASS | Null platform ported from `yxc20089/OpenRA` (GPL-3.0), plus `Launch.Bots/MaxTicks/ExitOnGameOver` | branch `headless-null-platform` @ `7ae02fdfc6`; `S3-notes.md` |
| S4 | PASS | `Launch.Uncapped`: ~120–130× real time. Capped and uncapped runs give the **same sync hashes** with seeds pinned. Natural GameOver works: the winner is printed, the exit code is 0, and the replay has `FinalGameTick` and `Outcome`. | branch `s4-uncapped` @ `ad95daed33`; `S4-notes.md` |
| S5 | PASS | Multi-stage .NET 10 image with no SDL, GL, OpenAL or FreeType. Lua 5.1 comes from NuGet. Both arm64 and amd64 exit 0 with a finalized replay. Per-arch digest is stable (arm64 manifest `sha256:e10d1fe8…`). 106 MB compressed / 404 MB unpacked. | branch `s5-docker` @ `6fd30cf7f6`; `S5-notes.md` |
| INT | PASS | S4 and S5 merged cleanly. Added **`Launch.Seed`**, which seeds the lobby `RandomSeed` and `World.LocalRandom`, and a **deterministic game-over exit**. Same-seed bot games match on hash 329108149 at tick 18852 across all 6,284 frames, host and Docker. | branch `spike-integration` @ `e78ad85be6`, image `openra-headless:int` (`sha256:edb3256e…`); `INT-notes.md` |
| S6 | PASS (logs) | Lua `PLAN` data table with 4 squads × waypoint legs (move, attack_move, hunt, hold) and a generic `Tick()` executor on stock units. Squads win in 2 GUI runs. | `openra-spike/S6/`; `S6-notes.md` |
| S7 | PASS (logs) | The trigger is data, `{when:{strength_below:0.40}, do:{kind:"move",to:"Rally"}}`, and maps 1:1 to JSON. It fires once, then the squad goes Stop → move → hold. Alpha broke at 0.38 in the ambush and held at Rally. | `openra-spike/S7/`; `S7-notes.md` |
| S8 | PASS (5/5) | The trigger fires, same seed gives an identical game, a different seed gives a different game, host matches Docker, and speed is over 2× (see criteria 1–2) | `openra-spike/S8/`; `S8-notes.md` |
| S9 | PASS | Docker with Xvfb, Mesa llvmpipe and ffmpeg renders replays to MP4 unattended, using a `ReplayDirector` auto-camera (`Launch.ReplaySpeed/Camera/Zoom/ExitDelay`) that doesn't touch the simulation. A 31.7-min game at 8× renders in 240 s. The S8 replay also plays correctly on stock `b70cab2` with only the S9 patch. | `openra-spike/S9/`, `S9-acc/`; `S9-notes.md`, `S9-acceptance-notes.md` |

## Final branch: `spike-final` @ `3e86d04777`

Full SHA `3e86d0477791eb1265b135ac4ac1e7c827c60881`, in the local worktree `openra-spike/OpenRA-int`. The only remote is upstream `OpenRA/OpenRA`, and **the branch is not pushed anywhere**. History on top of `bleed` `b70cab2b43`:

| Commit | Content |
|---|---|
| `7ae02fdfc6` | S3: Null platform + `Launch.Bots`, `Launch.MaxTicks`, `Launch.ExitOnGameOver`, `launch-headless.sh` |
| `ad95daed33` | S4: `Launch.Uncapped` (only the wall-clock waits are removed; game speed and timestep are unchanged) |
| `6fd30cf7f6` | S5: `docker/` headless runner image (`Dockerfile`, `entrypoint.sh`, `fetch-ra-content.sh`), `.dockerignore` |
| `e838b6dd87` | Merge of `s5-docker` into `spike-integration` |
| `e78ad85be6` | INT: `Launch.Seed` + deterministic `ExitOnGameOver` (`Game.CheckLaunchExitConditions`) |
| `3e86d04777` | S9: `OpenRA.Game/Support/ReplayDirector.cs`, `Launch.Replay*` args, `docker-render/` (replay → MP4 image) |

`make` and `make check` both give 0 warnings and 0 errors on this commit. The arguments it adds are listed in [`../../engine/CLAUDE.md`](../../engine/CLAUDE.md).

**Not on the branch, only in `openra-spike/`:** the Lua executor and trigger (`S6/src/s6-squads.lua`, `S7/src/s7-retreat.lua`), map generators (`S6/tools/gen_map.py`, `ascii_map.py`), the S8 run script and replay diff (`S8/run-docker.sh`, `S8/tools/replay_diff.py`), the S2 lobby driver, and all spike notes.

## Things we learned that change the plan

1. **.NET 10, not .NET 8.** `bleed` targets `net10.0`.
2. **Stock OpenRA is not reproducible from a seed.** Bots draw from a clock-seeded `World.LocalRandom`, and the game ends 1.5 s of *wall-clock* time after the winner is decided, which is thousands of ticks when uncapped. Both issues are fixed on `spike-final`.
3. **The league doesn't need the built-in bots.** Plans run as Lua, and the sandbox already strips `math.random`, `os`, `io` and `require`. What the executor still has to avoid: `pairs` over actors, `DateTime.*`, and per-client `Media`/`Camera` calls driving orders. This is the job of P10.
4. **Units queue orders.** The executor must `Stop()` before re-ordering a unit.
5. **Lua `Tick` stops once the win objective completes,** so end-of-battle reporting must happen on the tick that decides the battle.
6. **Replays play back across builds** as long as the simulation code matches. Every simulation change must ship in the render image too, or replays desync.
7. **Video rendering is CPU-bound:** ~8× real time at 720p/1080p on 4 vCPU, so a 30-min battle takes ~4 min to render.
8. **Speed is not a constraint.** A full battle simulates in seconds.
9. **Compare replays frame by frame up to `FinalGameTick/3`, never byte for byte.** Headers carry the GameUid, timestamps and AuthToken, and an extra empty packet can race the exit.

## Open risks and gaps

| Gap / risk | Impact | What to do |
|---|---|---|
| **No human has done the visual checks.** S6 and S7 were verified through logs only, because the agent's `screencapture` returned the wallpaper. Nobody has watched the S9 MP4 end to end; only frames extracted by the agent were inspected. | Criterion 3 says "visibly". The logs and frames are strong evidence but not a human viewing. | Akezhan: watch `openra-spike/S9-acc/out/final-4x/s8-12345.mp4` (retreat at ~00:50) and optionally `S7/run-s7.sh watch`. Confirm before closing S10. |
| **Every branch is local-only and unpushed** (`headless-null-platform`, `s4-uncapped`, `s5-docker`, `spike-integration`, `spike-final`). Images exist only in the local colima store. | Single point of failure on one laptop. Shamil and Batyr can't build on it. | Push `spike-final` to a team-visible OpenRA fork **before M1/R1 start**, and record the URL and commit in `engine/CLAUDE.md`. |
| **Spike scripts and notes live outside the repo** (`openra-spike/`) | Sessions on other machines can't see the executor seed, the replay diff or the gotchas | Copy them into the repo or the fork (e.g. `engine/spike/`) as part of M1/R1 |
| **Licensing: GPL-3.0.** The engine, the Null platform (ported from the third-party `yxc20089/OpenRA`) and anything derived from them are GPL-3.0. | Distributing the runner image or the fork obliges us to publish its source | Keep the engine, executor and runner in a public GPL fork. Keep plans, art, balance data and the league backend separable. Review `7ae02fdfc6` (attribution header in `NullPlatform.cs`) before sharing. Decide where the mod repo lives at M1. |
| **Docker base images aren't pinned; RA content comes from community mirrors** (SHA1-checked) | Image digest drifts when Microsoft republishes tags. A mirror could go away. | R4: pin `@sha256`, cache the content zip with a SHA-256 |
| **Fork drift from upstream `bleed`** | Rebase pain, and the risk of silent simulation changes | Pin one engine commit per season, run `--update-mod` on every bump, and run determinism CI (R5) on every change |
| **Only one fixture tested**: a small map, stock RA units, one player scripted against a passive defender, fog off | The real WW2 mod, two scripted sides, fog and larger battles are untested | The determinism lint (P10) and CI (R5) catch regressions. Q15 (scale), Q34 (fog) and Q36 (art) stay open. |
| **Squad cohesion**: OpenRA has no formations | Squads string out on bigger maps | "Leg waits for the slowest unit" works on the small map. Proper regroup/leash logic is P7. |
| **The auto-camera is a heuristic** | It can miss fights | V-track: pre-scan the replay headlessly and plan shots offline. This works exactly because replays are deterministic. |
| **The uncapped loop busy-spins** while it waits for the local server | ~1 core per battle | Fine for batch runs. Revisit only if we run many battles in parallel. |

## What Phase 1 should build on

**M1: create the mod.** Use the Mod SDK pinned to the same engine commit as `spike-final` (`b70cab2` plus the spike patches). Run `./utility.sh --update-mod release-20250330 --apply --yes` and `--check-yaml` with 0 errors. Decide and record the GPL repo location. M2 (strip economy and production) and M3 (scenario-driven spawns) replace the hand-placed actors from S6's `gen_map.py`.

**R1: battle entry point.** Start from `spike-final`: `Game.Platform=Null` + `Launch.Map` + `Launch.Seed` + `Launch.Uncapped` + `Launch.ExitOnGameOver` already give a lobby-less, seeded, fast run that exits on the deciding tick. Use an empty `Launch.Bots=` so no built-in bot plays (S8). R1 adds loading **two plans** (one per side, both Lua-driven) and drops the hard-coded bot and spectator path.
- R2 extends `CheckLaunchExitConditions` to write the result JSON, and M11 replaces the stock win objective with the % army value condition.
- R3 reuses the finalized replay plus the map mount from `S8/run-docker.sh`.
- R4 hardens `docker/`: pinned digests and a `RepoDigest` recorded per battle.
- R5 starts from `S8/tools/replay_diff.py`.
- V1 starts from `docker-render/`.

**Plan executor (P5–P10).** Seed it from `S7/src/s7-retreat.lua`. Its `PLAN`/`triggers` tables already mirror the JSON plan shape, which makes them the starting point for P1/P2's schema.

## Decisions this unblocks (for confirmation)

- **Q33, the spike:** recommend **GO** (this document).
- **Q14, stack:** an OpenRA fork (C# only where needed) + a Lua plan executor + a Python harness + a Docker runner. The spike showed this works.
- **Q35, replay format:** MP4 first is proven (S9). A web replay can come later.
- **Q34 (fog), Q15 (scale), Q36 (art):** not tested by the spike and still open.
