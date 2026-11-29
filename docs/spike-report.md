# Phase 0 Spike Report — OpenRA go/no-go (S10)

_Date: 2026-11-29. Owner: Akezhan. Engine: OpenRA `bleed` @ `b70cab2`, .NET 10, macOS arm64 host + Linux arm64/amd64 Docker._

## Verdict: **GO — build the league on an OpenRA fork.**

Every exit criterion from [`engine-research/openra-fit.md` §3.5](engine-research/openra-fit.md) passed. The riskiest assumption of the whole design — *an LLM's conditional battle plan, executed headless, gives the exact same battle every time for a given seed, on a laptop and on a Linux server* — held bit-for-bit.

## Exit criteria

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Headless in Docker at > 2× real time | **PASS** | Null platform loads no SDL/GL/audio/fonts. Uncapped: ~120–130× real time for bot games on the host; the scripted S7 battle runs 31–39× in Docker, **~8.5 s per battle end-to-end** including container start (S3, S4, S5, S8). |
| 2 | Same plan + seed → identical replay, twice | **PASS** | S7 fixture, Seed=12345: Docker ×2 and host all end at tick 2553, sync hash 587868520, all 36 `[S7]` log lines byte-identical, **0 of 851 replay frames differ**. Seed=999 gives a different game. macOS == Linux (S8). |
| 3 | A 4-squad plan with a "below 40% → retreat" trigger visibly executes in a rendered replay | **PASS** | Trigger fires in 7/7 headless runs (S7, S8). The S8 seed-12345 replay renders to a 720p MP4 unattended: 851/851 frames, no desync, all 36 `[S7]` lines identical to S8, "alpha: retreat40 -> move Rally" visible on screen at 00:50 while the other squads push on (S9 acceptance). |

## What the spike built (all local, not pushed)

| Task | Result | Where |
|---|---|---|
| S1 | OpenRA `bleed` + Mod SDK build on **.NET 10** (not .NET 8); stock RA skirmish works | `openra-spike/OpenRA`, `OpenRAModSDK` |
| S2 | Bots-only game on a dedicated server, stock engine, scripted lobby | `openra-spike/S2/` |
| S3 | **Null platform** (`Game.Platform=Null`) + `Launch.Bots/MaxTicks/ExitOnGameOver` | branch `headless-null-platform` @ `7ae02fdfc6` |
| S4 | **`Launch.Uncapped`** — removes wall-clock pacing only; results unchanged | branch `s4-uncapped` @ `ad95daed33` |
| S5 | Multi-stage .NET 10 Docker image, arm64 + amd64, ~106 MB | branch `s5-docker` @ `6fd30cf7f6` |
| INT | S3+S4+S5 merged + **`Launch.Seed`** (lobby seed + `World.LocalRandom`) + **deterministic game-over exit** | branch `spike-integration` @ `e78ad85be6`, image `openra-headless:int` |
| S6 | Lua plan executor: `PLAN` data table, squads × waypoint legs, generic `Tick()` executor | `openra-spike/S6/` |
| S7 | Data-driven trigger `{when:{strength_below:0.40}, do:{kind:"move",to:"Rally"}}` | `openra-spike/S7/` |
| S8 | Reproducibility proof (above) | `openra-spike/S8/` |
| S9 | Replay → MP4 in Docker (Xvfb + Mesa + ffmpeg), `ReplayDirector` auto-camera, `Launch.ReplaySpeed/Camera/Zoom/ExitDelay`; 31.7-min game → 4-min video in 240 s; S8 replay → 7.3 MB MP4 in 35 s | branch **`spike-final` @ `3e86d04777`** = everything above, plus `docker/` (headless runner) and `docker-render/` (MP4) |

## Things we learned that change the plan

1. **.NET 10, not .NET 8.** `bleed` targets `net10.0`. Updated in the work split (S5, R4).
2. **Stock OpenRA is not reproducible from a seed.** Two causes, both fixed on `spike-integration`:
   - bots draw from an unseeded `World.LocalRandom` (clock-seeded);
   - the game ends 1.5 s of *wall-clock* time after the winner is decided — thousands of ticks when uncapped. We now end on the exact deciding tick.
3. **Our league doesn't need the built-in bots.** Battles are Lua-scripted plans; the Lua sandbox already strips `math.random`, `os`, `io`, `require`. Remaining hazards for the plan executor: `pairs` over actors, wall-clock `DateTime.*`, per-client `Media`/`Camera` calls driving orders → **P10 determinism lint**.
4. **Units queue orders.** The executor must `Stop()` before re-ordering, or a retreat waits for the current attack to finish.
5. **Lua `Tick` stops when the win objective completes.** End-of-battle reporting must happen on the deciding tick (the engine now exits there).
6. **Replays play back across builds** as long as simulation code matches; pacing/headless/camera/seed patches don't break playback (the S8 replay plays identically on stock `b70cab2` + S9 and on `spike-final`). Every sim change must ship in the render image too, or replays desync.
7. **Video is CPU-bound:** ~8× real time at 720p/1080p on 4 vCPU, ~13× max. A 30-min battle ≈ 4 min to render at 8×. A static overview camera costs ~5× less storage than the auto-camera.
8. **Speed is not a constraint.** A full battle simulates in seconds; the multi-seed benchmark idea (rejected for v1 in Q21) is cheap if ever revisited.

## Risks carried into Phase 1

| Risk | Mitigation |
|---|---|
| All engine work lives in local, unpushed branches on one laptop | Push `spike-final` to a GitHub fork of OpenRA **before Phase 1 starts**; record the URL + commit in `engine/CLAUDE.md` |
| Fork drift from upstream `bleed` | Pin one engine commit per season; run `--update-mod` on every bump; determinism CI (R5) on every change |
| GPL-3.0 scope | Keep engine, executor and runner in the public GPL fork; keep plans, art, balance data and the league backend separate |
| Ported code from the third-party `yxc20089/OpenRA` fork (Null platform, `Launch.Bots`) | Review commit `7ae02fdfc6` before sharing with the team |
| Docker base images not pinned; RA content fetched from community mirrors (SHA1-checked) | R4: pin base images by digest; cache the content zip with a SHA-256 |
| Squad cohesion (no formations) | S6's "leg waits for the slowest unit" works on a small map; formal regroup/leash logic is P7 |
| Auto-camera is a heuristic | V2: pre-scan the replay headlessly (~120×) and plan shots offline — exact because replays are deterministic |

## Decisions now unblocked

These were TBD pending the spike; recommendations from the evidence:

- **Q33 — spike:** done → **GO**.
- **Q14 — stack:** OpenRA fork (C# only where needed) + Lua plan executor + Python harness + Docker runner. Confirmed workable.
- **Q34 — in-battle fog:** feasible either way; S6/S7 ran with fog off for watching. Decide with P9 (fog-honest conditions).
- **Q35 — replay format:** MP4 first is proven (S9). Web replay remains later.
- **Q15 / Q36 — scale and art:** not tested by the spike; still open.

## Next steps

1. ~~Finish S9 acceptance and consolidate on `spike-final`~~ — done (`3e86d04777`).
2. Push `spike-final` to a team-visible OpenRA fork; review the third-party-derived commit.
3. Move the spike notes into the repo (`engine/spike/`) so sessions on other machines have them.
4. Update `engine/CLAUDE.md` to point Phase 1 at `spike-final`, and start **M1** (create the WW2 mod) and **P1** (plan protocol v0, seeded by S7's trigger format).
