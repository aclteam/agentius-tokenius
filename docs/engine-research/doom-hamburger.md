# Engine research: Doom ecosystem, "Hamburger Hill", lightweight engines for an LLM Fight League

Goal: a real-time 2D battle sim where LLM "generals" send high-level orders (move, attack, hold, flank, retreat) to armies of many units. Key needs: many units, headless/fast mode, a scripting/API layer an LLM agent loop can call, deterministic replays.

## 1. Doom engines and the AI frameworks around them

| Option | License | Scriptability | Real-time | Deterministic replays |
|---|---|---|---|---|
| id Software Doom source (1997 release, later GPL) | GPL-2.0 | C only, no scripting layer | Yes, fixed 35 Hz tic | Yes: demo (.lmp) files are input recordings; the sim is fixed-point and lockstep |
| Chocolate Doom / Crispy Doom | GPL-2.0 | Same as vanilla (C) | Yes | Yes, demo-compatible with vanilla |
| GZDoom / UZDoom | GPL-3.0 (parts BSD-like) | ZScript, ACS, DECORATE: real actor scripting, custom AI states | Yes | Weak: hardware renderer, floats, and multiplayer desyncs. Vanilla-style demos are not reliable for mods |
| Odamex / Zandronum | GPL | ACS (Zandronum); built for multiplayer | Yes, client/server | Server-authoritative netdemos |
| ViZDoom (Farama Foundation) | MIT (wrapper); engine is ZDoom-based, GPL | Python/C++/Lua API: step(), get_state(), make_action(); ACS for scenarios | Sync (step-based) or async real-time; headless, about 7,000+ FPS at low res | Episode recording and replay supported; seeds settable |
| Sample Factory / ViZDoom Gymnasium env | MIT | Python RL wrappers | Training-oriented | Via ViZDoom |

**Fit for army-vs-army with LLM commanders: poor.**
- Doom is first-person and per-agent. ViZDoom gives one player (agent) per process. Multi-agent means multiplayer: one process per agent over a network, practical up to about 8–16 players, not hundreds of units.
- Monsters have hard-coded chase/attack AI (A_Chase, A_Look). Commanding them as squads (formation, hold, flank) means writing a custom AI layer in ZScript, which is a niche language with poor tooling for an external Python LLM loop. The only bridge is ACS scripts plus ViZDoom's game variables.
- The 2.5D BSP maps and the renderer are overhead you don't need for a top-down 2D sim. Doom has no squad, formation, or pathfinding concepts (monsters "walk toward the target and try a different direction").
- What's worth borrowing: (a) the **fixed-tic, input-recording demo model**, which is the right replay design for us; (b) ViZDoom's **sync vs. async mode** split (step-locked for evaluation, real-time for spectating); (c) the existing LLM-plays-Doom work as precedent for vision-free state-to-text observations.
- Spectacle-only option: render our sim's outcome as Doom monster fights in GZDoom for fun. That is not a foundation.

## 2. "Hamburger Hill" (YouTube zyphYfNdghY)

- The video is **"I Tried Surviving the Most Brutal Vietnam Game – Hamburger Hill"** by RazBora (title from YouTube's oEmbed).
- The game is most likely **Hamburger Hill by Wesware** on itch.io (https://weswaregames.itch.io/hamburger-hill): "Lead your squad through a gory retro war." It's a single-player retro FPS (tagged boomer-shooter, tactical) set in Granovia, a fictional Vietnam-like country. You pick battles on a campaign map, equip your squad, then fight in first person against large enemy forces (players report "just under 100 enemies" in one fight). It's in active development (v0.11.0) for Windows, macOS, and Linux, rated 4.7 from 99 ratings.
- **Open source: no.** It's a paid commercial download ($4.99, $2.49 on sale), with no repository or license on the page.
- **Engine: not stated.** The itch page has no "made with" tag, and the devlogs I checked don't name one. The retro FPS look suggests a modern engine such as Godot or Unity with a Doom-style aesthetic (the "boomer shooter" tag), but this is **unconfirmed**. Ask the developer or check the build files (for example, a `.pck` file means Godot, `UnityPlayer.dll` means Unity) if it matters.
- Not to be confused with: the 1987 film tie-in game *Hamburger Hill* (C64/DOS), the board wargames (Command Magazine 1990, Cadet Games 2021, Vassal module), the Men of War: Vietnam mod, or the Ludum Dare 38 game "Antagonistic: Hamburger Hill".
- **Relevance:** good inspiration for the *feel* (squad vs. horde, territory campaign map, morale and resources; players request "spend resources to launch larger attacks"). The campaign-map-plus-battles loop maps well onto an LLM league, but the code can't be used.

## 3. Lightweight options to build our own

| Option | License | Scriptability / LLM integration | Real-time | Deterministic replays | Notes |
|---|---|---|---|---|---|
| **Pure-Python sim + Pygame (or Arcade) renderer** | Pygame: LGPL-2.1. Arcade: MIT | Best: same language as the LLM SDKs. Orders are just function calls | Yes, fixed-step loop. Headless by skipping the renderer | Easy if the sim is integer/fixed-step with a seeded RNG; replay = seed + order log | Slow beyond about 1–2k units in pure Python. Use NumPy vectorization for physics and combat |
| **Godot 4 (headless `--headless`)** | MIT | GDScript/C#. External control via WebSocket/TCP, or Godot RL Agents (MIT) | Yes, `_physics_process` fixed tick | Medium: physics engine is float and not guaranteed deterministic across platforms. Write your own unit logic and avoid Godot physics | Great editor and visuals, export to web. Adds a second language and an IPC boundary |
| **Bevy (Rust ECS)** | MIT/Apache-2.0 | Rust. LLM loop via an HTTP/WebSocket plugin or PyO3 bindings | Yes, `FixedUpdate` schedule. Headless with MinimalPlugins | Good: ECS plus a fixed schedule. Deterministic math possible (fixed-point crates, ordered systems) | Scales to 10k+ units. Slower iteration, API churn between versions |
| **PixiJS (web renderer) + TS sim** | MIT | TS/JS. LLM calls from a Node server. The browser is just a spectator | Yes (render loop). Sim runs headless in Node | Good if the sim is pure TS with a seeded PRNG and integer math | Best for a public league site with live spectating and shareable replays in the browser. Pixi is rendering only, so you write the sim yourself |
| (also) LÖVE 2D | zlib | Lua | Yes | Your own fixed step | Lightweight, but the LLM SDKs aren't Lua-native |
| (also) Unity / Unreal | Proprietary | C# / C++ | Yes | Hard | Overkill, license friction |
| (also) MicroRTS / SC2 (PySC2) / OpenRA | GPL / proprietary / GPL | Java / Python / C#+Lua | Yes | Replays exist | Existing RTS bot platforms. PySC2 has been used for LLM agents. Useful benchmarks, but heavy, or not ours to customize |

## Recommendation

1. **Don't build on Doom/ViZDoom.** It's per-agent first-person, with hard-coded monster AI and no squad abstractions. Borrow its fixed-tic lockstep plus input-log demo design and the ViZDoom sync/async split.
2. **Hamburger Hill (Wesware) is closed-source design inspiration only**: the squad vs. horde, territory campaign, and morale/resources mechanics.
3. **Build our own, with the sim decoupled from the renderer:**
   - **Simulation core:** headless, fixed tick (for example 20 Hz), integer/fixed-point, seeded RNG, pure function `step(state, orders) -> state`. Write it in **Python + NumPy** to start, since the LLM tooling is native and iteration is fastest. Move it to **Rust/Bevy** (or a Rust core with PyO3) only if unit counts outgrow it.
   - **Commander interface:** every N ticks (or on events), serialize a fog-of-war text/JSON observation and accept structured orders (tool calls / JSON schema) per squad. In "real-time" mode the sim keeps ticking while the LLM thinks, so latency becomes part of the competition. In "turn-locked" mode the sim pauses for fair benchmarking. This is ViZDoom's async/sync split.
   - **Replays:** store the `(seed, config, version, [tick, side, order])` log. Replaying runs the sim deterministically without LLM calls.
   - **Viewer:** Pygame for local dev. A **PixiJS** web viewer that plays replay/state logs, for the public "fight league".
   - Pick **Godot** instead only if you want a polished editor and visuals early, and accept a second language and non-deterministic physics (keep unit logic out of Godot physics).

## Sources
- ViZDoom: https://github.com/Farama-Foundation/ViZDoom
- id Doom source: https://github.com/id-Software/DOOM · Chocolate Doom: https://github.com/chocolate-doom/chocolate-doom · GZDoom: https://github.com/ZDoom/gzdoom
- Video metadata: https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v=zyphYfNdghY
- Hamburger Hill (Wesware): https://weswaregames.itch.io/hamburger-hill · devlog 0.11.0: https://weswaregames.itch.io/hamburger-hill/devlog/1786957/hamburger-hill-0110-released · https://hamburgerhillgame.com/
- Other uses of the name: https://vassalengine.org/wiki/Module:Hamburger_Hill · https://www.gamepressure.com/download/men-of-war-vietnam-hamburger-hill-mod/zdddad · https://mikeykae.itch.io/antagonistic-hamburger-hill
- Engines: https://www.pygame.org · https://godotengine.org · https://github.com/edbeeching/godot_rl_agents · https://bevyengine.org · https://pixijs.com

Caveat: Doom/engine license and feature details come from prior knowledge and weren't re-fetched in this session. Hamburger Hill's details were verified from its itch.io page.
