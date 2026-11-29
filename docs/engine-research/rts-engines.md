# Open-source RTS / battle engines for an "LLM Fight League"

Goal: real-time 2D battles where LLMs act as generals issuing high-level orders (seconds-scale cadence), driven from Python/TS, with deterministic replays.

> Caveat: compiled from prior knowledge (no live web check this pass). Activity notes reflect the state as last known; verify the latest commit dates on GitHub before committing.

## Summary table

| Engine | License | Language | Headless / scripting API | Python/TS drive | Real-time | Deterministic replays | Activity |
|---|---|---|---|---|---|---|---|
| **MicroRTS** | GPL-3.0 | Java | Yes – full headless, socket/JSON AI protocol | Easy: **Gym-µRTS** (Python, JPype) | Real-time + turn modes | Yes (deterministic sim, trace files) | Moderate; research-maintained (Santi Ontañón, Vwxyzjn) |
| **python-sc2 (BurnySc2) / PySC2** | MIT (libs); SC2 binary proprietary (Blizzard EULA, AI/ML use permitted) | Python over protobuf API | Headless Linux build (4.10, old); raw + feature-layer APIs | Native Python | Real-time or step mode | Yes (.SC2Replay, same version required) | Libs semi-active; **Blizzard no longer updates Linux builds** |
| **OpenRA** | GPL-3.0 | C# (.NET 6+) | Dedicated server headless; bots are in-process C# (traits/YAML); Lua mission scripting | Medium-hard: need custom C# bot trait bridging to IPC (socket/gRPC) | Yes (lockstep tick) | Yes (lockstep, .orarep) | Very active |
| **0 A.D. (Pyrogenesis)** | GPL-2.0+ (code), CC-BY-SA (art) | C++ engine, JS AI/sim | Non-visual autostart; **RL interface** (`--rl-interface`, HTTP) + `zero_ad` Python client | Good: official Python package `zero_ad` | Yes (also steppable) | Yes (commands.txt replays, deterministic sim) | Active (alpha 27 "Agni" 2025) — 3D though |
| **Spring / Recoil** (BAR, Zero-K) | GPL-2.0+ | C++, Lua gadgets/widgets | Headless & dedicated builds; Skirmish AI interface (C/Java/…), Lua | Medium: write Lua/C AI that talks to IPC; community Python wrappers exist but stale | Yes | Yes (demo files, sync-checked) | Recoil very active (Beyond All Reason) — 3D |
| **Battle for Wesnoth** | GPL-2.0+ | C++, Lua AI | `--nogui`, `--multiplayer` AI-vs-AI, Lua AI API | Medium: Lua bridge to IPC | **Turn-based** only | Yes (replays) | Active |
| **Freeciv** | GPL-2.0+ | C | Server headless; client protocol; Freeciv-web JSON | Medium (CivRealm/freeciv-bot Python envs exist) | Turn-based, 4X | Savegames, partial | Active-ish; not tactical battles |
| **Mindustry** | GPL-3.0 | Java | Headless server, JS plugins | Medium | Yes | No real replays | Active; tower defense/RTS hybrid |
| **Warzone 2100** | GPL-2.0+ | C++, JS AI | Headless autogame mode, JS AI API | Medium | Yes | Replays (since 4.x) | Active — 3D |
| **Stratagus / Wargus** | GPL-2.0 | C++, Lua | Lua scripting, partial headless | Hard | Yes | Replays | Low activity |
| **Lux AI / Halite / Kaggle-env style** | Apache-2.0 / MIT | Python/TS | Fully headless, JSON step API | Trivial | Simultaneous-turn, fast | Yes (seeded) | Lux S3 2024–25; good template not engine |
| **ELF (Facebook MiniRTS)** | BSD | C++/Python | Headless | Easy | Yes | Yes | **Archived** |
| **Neural MMO / SMAC(v2)** | MIT | Python (SMAC needs SC2) | Headless | Easy | Step-based | Seeded | NMMO slow; SMACv2 research-maintained |
| **Custom (Phaser/PixiJS/Pygame + own sim)** | your choice | TS/Python | Whatever you build | Trivial | Yes | Easy if fixed-step + seeded RNG | n/a |

## Notes per engine

### MicroRTS (+ Gym-µRTS)
- Small, grid-based 2D RTS designed for AI research; fixed timestep, fully deterministic.
- `gym-microrts` gives Python envs, vectorized, thousands of FPS; also a socket protocol for any-language bots.
- Fits "generals" well: you can add a macro-order layer (attack region X, defend base, harvest) on top of unit actions, executed by built-in scripted AIs (WorkerRush, LightRush, etc. as sub-controllers).
- Downside: ugly visuals, tiny unit counts, GPL Java.

### StarCraft II (python-sc2 / PySC2 / SMAC)
- Richest game, existing LLM work (e.g. "TextStarCraft II", "SwarmBrain", LLM-PySC2) already proves the concept.
- Raw API + step mode lets LLM latency not matter; real-time mode exposes latency (interesting for a league).
- Problems: closed binary, EULA (not for commercial/broadcast product), Linux headless stuck at 4.10, replays tied to exact game version, heavy (GBs, Windows/mac for rendering). 3D but top-down.

### OpenRA
- Best "real 2D RTS" candidate: C&C RA/TD/Dune2000 mods, lockstep deterministic, replays, dedicated server, very active community.
- No external bot API: you'd fork and write an `IBot` trait that opens a socket/HTTP and translates high-level orders into OpenRA `Order`s. The existing ModularBot (squads, base builder) is a natural executor for "general" orders.
- C# required for the bridge; assets for original mods require owning/downloading the freeware C&C content (redistribution ok for freeware games but check).

### 0 A.D.
- Ships an official RL interface: run `pyrogenesis --rl-interface=127.0.0.1:6000 --autostart-nonvisual`, control from Python (`zero_ad` package): step, evaluate JS, issue commands (walk, attack, train). Deterministic sim, replays.
- Great unit-formation/army mechanics, historic armies -> nice "generals" flavour. 3D rendering though; heavy for a 2D product, but can be run non-visual and re-rendered in 2D from state.

### Spring / Recoil
- Powerful, deterministic, many units, Lua everywhere; BAR is the flagship. Headless binary exists.
- Integration effort high; 3D; tooling oriented to Lua/C++ AIs (BARb, CircuitAI).

### Wesnoth / Freeciv
- Turn-based — conflicts with "real-time" requirement, but trivially LLM-friendly (no latency issues). Could be a "slow league" variant. Freeciv is a 4X, not battles.

### Build-your-own
- For an LLM league, the most important properties are: fixed-step deterministic sim, seeded RNG, order-log replays, pause/step mode, and a clean JSON observation summary for the LLM. A ~2–5k LOC custom 2D sim (TS with PixiJS front-end, or Python with a TS viewer) delivers all of that and avoids GPL/EULA issues. Borrow design ideas from MicroRTS and Lux AI.

## Key considerations for LLM generals
1. **Latency**: LLM calls take 1–30 s. Need either step/pause mode or a "general" abstraction where low-level unit AI keeps playing between orders (OpenRA ModularBot squads, 0 A.D. formations, MicroRTS scripted AIs).
2. **Observation summarization**: engine must expose full state cheaply (0 A.D. RL interface, SC2 raw API, MicroRTS JSON) to build text/JSON briefs.
3. **Fairness**: determinism + seeded maps + order logs → reproducible matches and auditing.
4. **Licensing**: GPL fine for a server-side/hosted league (no distribution) but affects shipping a client; SC2 EULA blocks commercial use.
5. **Spectator value**: OpenRA and 0 A.D. look like real games; MicroRTS does not.

## Top-3 recommendation

1. **OpenRA (fork)** — the best fit for a *real-time 2D* spectator-friendly league: deterministic lockstep, native replays, dedicated server, very active, recognisable RTS feel. Cost: write a C# bridge trait exposing a JSON/WebSocket "general" API and reuse ModularBot squads as executors. GPL-3.0 is fine for a hosted league.
2. **0 A.D. via its RL interface** — fastest path to Python control with zero engine forking (`zero_ad` package), deterministic, replays, formations/armies match the "generals" theme. Downside: 3D/heavy; render a 2D spectator view from state or accept the 3D client for replays.
3. **MicroRTS / Gym-µRTS (prototype) → custom TS/Python 2D sim (product)** — use MicroRTS to prototype the order abstraction and LLM loop in days; if the league needs full control over rules, visuals, and licensing, graduate to a purpose-built deterministic 2D sim modelled on it.

Honourable mention: **python-sc2** for research/benchmarking (most prior LLM work) but not as the league's foundation due to EULA, closed binary and stale Linux builds.
