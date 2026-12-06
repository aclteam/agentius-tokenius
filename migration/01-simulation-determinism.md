# 01. Godot as a headless, deterministic simulation runtime

_Date: 2026-12-06. Nobody ran Godot for this report. **[V]** = verified in a cited page or repo file. **[I]** = inference or design proposal, to be tested by the spike._

## Recommendation

1. **Write the sim as a plain C# class library with integer-only math and no `using Godot`.** Godot's physics, navigation, scene tree, signals, timers and RNG stay out of it. [I]
2. **Run official battles with a small `dotnet` console host**, not with the Godot binary. Keep a `godot --headless` host over the same library as a parity check in CI. [I]
3. **Use Godot for what it is good at: the viewer and video.** It plays a recorded state stream and never re-simulates. [I]
4. **Pin Godot 4.7.2-stable.** Do not start on 4.8, which is still a release candidate. [V]
5. **Go/no-go: a 5-day spike** (criteria at the end).

Be clear with the team about what this means: **Godot gives us no deterministic simulation.** Movement, pathfinding, combat, fog and suppression, which OpenRA provides today, must be written by us. The migration is "own sim + Godot front end". That is a much bigger job than swapping engines, and it is the fallback that `docs/engine-research/spike-writeup.md` found no reason to take. [I]

## What we have today (the bar to match)

| Property | Today | Source |
|---|---|---|
| Tick rate | 25 ticks/s of game time | `engine/runner/run_battle.py` (`TICKS_PER_SECOND`) |
| Inputs | scenario/map + 2 plans + 32-bit seed | `engine/runner/README.md` |
| Same seed | same result, sync hash, replay frames, game log; host equals Docker | `engine/runner/check_determinism.py` |
| Control | a different seed must differ | same |
| Speed | 31-39x real time in Docker, ~8.5 s per battle end to end (spike fixture) | `docs/engine-research/spike-writeup.md` |
| Arch | arm64 native, amd64 emulated; image ~106 MB compressed | spike write-up |
| CI | **not running**; fork has no remote | `engine/runner/README.md`, `ci.sh` |
| Scale | 16 and 18 units per side in the example plans | `engine/runner/examples/` |

## Version and platform facts

- Latest stable is **4.7.2** (18 Aug 2026), with standard and .NET builds for Linux x86_64 and arm64. [V] <https://godotengine.org/download/linux/>
- Latest preview is **4.8-rc2** (4 Dec 2026). [V] <https://godotengine.org/download/preview/>
- Release assets include `mono_linux_arm64` and `mono_linux_x86_64` zips (~106 MB each), export templates and `SHA512-SUMS.txt`. [V] <https://github.com/godotengine/godot-builds/releases/tag/4.7.2-stable>
- C# needs .NET 8 or later (the page quotes 4.5). **C# projects cannot be exported to the web** in Godot 4. [V] <https://docs.godotengine.org/en/stable/tutorials/scripting/c_sharp/c_sharp_basics.html>

## Headless mode and command line

From <https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html> [V]:

| Arg | Meaning |
|---|---|
| `--headless` | headless display driver + dummy audio; any binary can do it |
| `--script <res://...>` | run a script from the project |
| `--fixed-fps N` | fixed frame rate, **disables real-time synchronization** |
| `--disable-render-loop` | render only when asked from script |
| `--quit`, `--quit-after N` | stop after 1 or N main-loop iterations |
| `--` / `++` | everything after is for our code |
| `--log-file`, `--no-header` | log control |

For servers, the docs recommend an export template over the editor binary, with an optional "dedicated server" export that strips visuals. [V] <https://docs.godotengine.org/en/stable/tutorials/export/exporting_for_dedicated_servers.html>

Parity-host shape [I]:

```sh
godot --headless --path game -- --scenario s.json --plan a.json --plan b.json --seed 12345 --out /out
```

The main scene reads `OS.get_cmdline_user_args()`, runs the sim to completion, writes the files and quits with an exit code.

## Fixed tick and running uncapped

- **Do this [I]:** the sim owns its clock. `Step()` is one tick; the host runs `while (!sim.Over) sim.Step();`. 25 ticks/s is only a unit conversion. No delta time, no wall clock, no `await`. The game ends on the deciding tick (stock OpenRA's wall-clock exit delay was a real bug for us, see the spike write-up).
- **Avoid [I]:** driving the sim from `_physics_process`. `Engine.physics_ticks_per_second`, `max_physics_steps_per_frame`, `time_scale` and jitter fix all tie ticks to frames and real time. [V that these exist] <https://docs.godotengine.org/en/stable/classes/class_engine.html>
- Raising `time_scale` plus tick rate is a community workaround and is described as fragile (forum, not official). <https://forum.godotengine.org/t/handling-idle-and-physics-loops-for-faster-than-real-time-rl-simulations-in-godot/134517>
- `--fixed-fps 25` with 25 physics ticks should give one tick per iteration, uncapped. [I, untested; not needed with the loop above]

## Sources of nondeterminism

| Source | Finding | Rule for the sim |
|---|---|---|
| Built-in physics | Docs warn it is **not deterministic** with any engine. [V] <https://docs.godotengine.org/en/stable/tutorials/physics/physics_introduction.html> | No physics nodes or queries. Range and line of sight on our grid |
| Rapier add-on | Claims optional cross-platform determinism, and says the Godot side is not deterministic. [V, search excerpt] <https://godot.rapier.rs/docs/documentation/determinism/> | Not needed |
| NavigationServer | Changes are queued and applied at a sync phase; async map iterations and baking exist; the page says nothing about determinism. [V] <https://docs.godotengine.org/en/stable/classes/class_navigationserver2d.html> | Own grid A* with integer costs and a total tie-break (f, h, cell index). No avoidance |
| Floats, arm64 vs amd64 | Fused multiply-add, math libraries and float-to-int conversion can differ by arch. [I; search excerpts only, nothing Godot-specific: <https://github.com/dotnet/runtime/issues/61885>, <https://golang.org/issue/43219>] | **No `float`/`double`/`Vector2` in the sim.** Integers or fixed point (e.g. 1024 units per cell); integer sqrt; table-based facing |
| Threads | Navigation can run in the background (above) | Single-threaded sim. Parallelize across battles, not inside one |
| Node order, signals, deferred calls | Order depends on tree shape and engine timing [I] | No nodes in the sim. Units in an array sorted by stable id |
| Godot `Dictionary` | Preserves insertion order; `hash()` depends on it. [V] <https://docs.godotengine.org/en/stable/classes/class_dictionary.html> | Irrelevant in C#; do not hash with it |
| .NET `Dictionary` | Enumeration order is **undefined**. [V] <https://learn.microsoft.com/en-us/dotnet/api/system.collections.generic.dictionary-2?view=net-10.0> | Never iterate one in sim logic. Also no `GetHashCode()` for decisions |
| Sorting | Godot `sort()`/`sort_custom()` are unstable. [V] <https://docs.godotengine.org/en/stable/classes/class_array.html> `List.Sort` is too [I] | Every comparator ends on unit id |
| RNG | PCG32 today, but docs call it an implementation detail not to depend on. [V] <https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html> | Own ~20-line PCG32 in the repo, with test vectors. Not `System.Random` |
| Simultaneity | Update order can favor one side [I] | Two phases per tick: all units decide, then damage applies at once. Add a mirrored-armies fairness test |

## State hash and bit-identical results [I]

- After each tick, serialize all gameplay state in a fixed field order, little-endian (units, orders, plan-executor state, trigger flags, fog, suppression, **RNG state**).
- `h[t] = SHA-256(h[t-1] || state[t])`. Store every `h[t]` (32 B x 15,000 ticks for 10 minutes = 480 KB). The first differing tick is then found directly; dump state at that tick to debug.
- `h[0]` covers sim version, scenario, canonical plan hashes and seed.
- A debug flag logs RNG draws per tick.
- Enforce by tooling, not discipline: the sim project has no Godot reference, plus a lint/analyzer banning `float`, `double`, `Dictionary` iteration, `DateTime`, `Task`, `System.Random`.

## Language for the sim core

| | GDScript | **C# (recommended)** | GDExtension (C++/Rust) |
|---|---|---|---|
| Runs without Godot | no | **yes** (plain library) | only if we split the core from the bindings |
| Speed | slowest of the three | middle | fastest |
| Linux arm64 + amd64 | engine builds exist | .NET builds exist [V] | we compile and ship a binary per arch |
| Web export of the sim | yes | **no** [V] | possible, extra toolchain [I] |
| Team fit | new | fork and trait code are already C#/.NET | new native toolchain |
| Determinism control | typed arrays; easy to reach for floats | good: integer types, analyzers | good, but compiler flags matter for any float |

Speed ranking is [I]. I found no controlled benchmark; one vendor's figures (C++ ~15-20x faster on math stress, C# ~1.4x faster than GDScript) are weak evidence: <https://jenova-framework.github.io/docs/pages/Misc/Benchmark>. At our scale (~34 actors) C# should be far fast enough.

- The no-web limit does not hurt if the viewer is GDScript playing a state stream. MP4 is v1 anyway (`docs/atl-plan-draft.md`, Q35).
- Calling a C# library from the Godot parity host is straightforward [I]. The viewer should not need to.
- `executor.lua` (648 lines, `engine/executor/`) has no native home in Godot. Port it to C# and feed it plan JSON directly; the Lua compile step goes away. [I]
- Translating OpenRA code line by line would likely keep GPL-3.0 on our sim. Write from our own specs, or accept GPL. [I]

## Docker

| Option | Contents | Verdict |
|---|---|---|
| **A. .NET runtime + our DLL** | a `dotnet/runtime` base image pinned by digest | **Official runner.** Smallest option [I] |
| B. debian-slim + exported headless Godot (.NET) | export template + PCK + .NET assemblies; verify download against `SHA512-SUMS.txt` | Parity check, or the runner if the team insists on "Godot runs the battle" [I] |
| C. Community `godot-ci` images | build/export tooling; I found no arm64 tag evidence | Not a runtime image. <https://github.com/abarichello/godot-ci> |

I found no official Godot Docker image [I]. Keep today's hardening: `--network none`, `--read-only`, non-root, digest recorded per battle. Video rendering needs a rendering driver, so it should be a separate image (as `engine/render/` is now); headless is for the sim. [I]

## Replay format [I]

Godot has no built-in battle replay (none found; Movie Maker records video, <https://docs.godotengine.org/en/stable/tutorials/animation/creating_movies.html>). Proposed `replay.atlr`, versioned, compressed:

| Section | Content | Used by |
|---|---|---|
| Header | format version, sim version, tick rate, scenario hash, seed, plan hashes, unit table | all |
| Inputs | scenario (incl. map grid) + both plans | verifier (re-simulate) |
| Frames | per tick, changed units only: position, facing, HP, state, target; keyframe every N ticks | viewer |
| Events | shots, hits, deaths, trigger fired, result | viewer, auto-camera, overlay |
| Hashes | the `h[t]` chain | verifier |

- The viewer needs only header, frames and events. It interpolates between ticks and may use floats freely. Old replays keep playing after sim changes, which removes today's "render image must match sim code" problem (spike write-up, item 6).
- No timestamps or ids in the file, so **same inputs give identical bytes** and CI can compare hashes (today's `.orarep` cannot, see `engine/runner/replay.py`).
- Rough size for 10 minutes and 34 units: about 5 MB raw at 10 B per unit per tick, less with deltas and compression.

Runner contract changes (`engine/runner/result.schema.json`): keep CLI, exit codes and most of `result.json`; bump to `atl-result/1`. `sync_hash` becomes a hex string (final `h[t]`), `map.file/uid` change, and `runner.engine_commit` means our sim commit.

## CI determinism check [I]

Keep the shape of `check_determinism.py` and run it on every push to the sim:

1. Unit tests: PCG32 vectors, integer math, pathfinding tie-breaks, lint.
2. Matrix `ubuntu-24.04` + `ubuntu-24.04-arm` (arm64 standard runners work in private repos: <https://github.blog/changelog/2026-01-29-arm64-standard-runners-are-now-available-in-private-repositories>), plus macOS arm64 locally.
3. Each: fixed corpus (e.g. 20 plan/seed pairs, including every trigger type and an annihilation) run twice; compare `result.json` core and replay SHA-256.
4. A final job compares hashes **across** arches. This is native amd64, which today's setup only emulates.
5. Control: seed+1 must differ.
6. Golden hashes committed; a change requires bumping the sim version.
7. Godot parity host runs the corpus and must match the console host.
8. Viewer smoke test: load a replay, final unit states match `result.json`.

Because the sim lives in our repo, the "fork has no remote, CI never runs" blocker disappears.

## Go/no-go spike (5 working days, one engineer)

Scope: one map; 2 x 18 units; grid pathfinding with units blocking each other; direct fire with RNG; `move`, `attack_move`, `hold`; one `strength_below` retreat trigger; state hash; replay writer; console host; Godot parity host; a minimal viewer with colored shapes.

| # | Exit criterion | Pass |
|---|---|---|
| 1 | Same inputs, twice, on linux/arm64, linux/amd64 (native) and macOS arm64 | 100 seeds: identical hash chain and replay bytes everywhere |
| 2 | Console host vs `godot --headless` host (4.7.2 .NET, arm64 and amd64) | identical for the same 100 seeds |
| 3 | Seed control | different hash chain for seed+1 on every corpus pair |
| 4 | Speed, console host, 2 vCPU | 10 min of game time at 200 actors in <= 10 s (>= 60x); battle end to end <= 8.5 s at 36 actors |
| 5 | Footprint | image <= 106 MB compressed, peak RSS <= 512 MB, replay <= 10 MB |
| 6 | Viewer | Godot plays the replay with no sim code; the retreat is visible to a human |
| 7 | Movement quality | 18 units cross a narrow (2-cell) bridge with no permanent deadlock in all 100 seeds |

**Go:** 1, 2, 3, 6 and 7 all pass, and 4-5 pass or have a clear fix. **No-go (stay on the OpenRA fork):** any divergence not explained and fixed within one day, or criterion 7 fails.

The spike does **not** prove feature parity (fog, suppression, armour table, howitzers, regroup/leash, all five triggers) or balance. Estimate that rewrite separately before committing; it is the main cost and risk. [I]

## Open questions for the team

- Why Godot? If the goal is better visuals or a web viewer, Godot could render a state stream exported from the **current** OpenRA sim, with no sim rewrite. Compare this option before the spike. [I]
- Is "Godot runs the battle" a requirement? If yes, use Docker option B; the library design stays the same.
- Does the web viewer need to run the sim itself? If yes, C# is ruled out for that path.
