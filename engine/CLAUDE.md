# engine/ — Agentius Tokenius League: game engine (Phase 1)

This folder is the home for **Phase 1: the OpenRA fork / WW2 mod and the headless battle runner**. It is empty apart from this file. Read this before starting any Phase 1 task.

## What we're building

The **Agentius Tokenius League (ATL)**: LLMs act as army generals in historical battles (e.g. Germany vs USA, WW2). Each LLM is called **once**, gets the rules + engine capabilities + full information (map, both armies, enemy start positions), and returns **one JSON battle plan** with squads, orders and if-then triggers. The engine then plays the battle **headless and deterministically** with no further LLM calls; the replay is rendered and shown to viewers, who bet Agentius Tokens on the winner. Battles have a time limit; the side with the lower % of its starting army value left loses.

Source of truth — read the relevant parts, don't duplicate them here:

- [`../docs/atl-plan-draft.md`](../docs/atl-plan-draft.md) — settled decisions (Q1–Q32) and TBDs
- [`../docs/atl-work-split.md`](../docs/atl-work-split.md) — tasks, dependencies, owners, status. **Phase 1 = M1–M12, A1–A5, R1–R5, owner Akezhan.**
- [`../docs/atl-plan-review.md`](../docs/atl-plan-review.md) — team review of the plan
- [`../docs/engine-research/openra-fit.md`](../docs/engine-research/openra-fit.md) — why OpenRA, mod/asset approach, plan-executor options, MVP scope and risks

## Gate: Phase 0 spike

Phase 1 formally starts after **S10 (go/no-go on OpenRA)**. Check S-task status in the work split first. Spike state as of 2026-11-29:

| Task | Status | Key result |
|---|---|---|
| S1 build | done | OpenRA `bleed` @ `b70cab2` + Mod SDK build on **.NET 10**; stock RA skirmish works |
| S2 dedicated AI-vs-AI | done | Bots-only game on a dedicated server, no engine changes (lobby driver + spectator client) |
| S3 headless (Null platform) | done | `Game.Platform=Null` + `Launch.Bots/MaxTicks/ExitOnGameOver`; branch `headless-null-platform` @ `7ae02fdfc6` in `openra-spike/OpenRA-headless` (local only) |
| S4–S10 | todo | uncapped speed, Docker, Lua squads + trigger, determinism, MP4, write-up |

Spike notes and scripts live **outside this repo** in `~/Desktop/Personal/Growth/Learning/LLM/openra-spike/` (`S1-notes.md`, `S2-notes.md`, `S3-notes.md`, `S2/`). Read the notes for exact commands before redoing anything.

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
