# 04. Rendering and assets (Godot migration)

Scope: replay playback, MP4 render, camera, overlay, art (V1-V5). Tags: **[V]** stated in a repo file or a cited page. **[I]** inferred, not tested. Nothing was installed or run in Godot.

**Limit:** sources are this repo and public web pages only. The engine fork, which holds the camera, art and effects code, was not assessed for this report: `engine/AGENTS.md` requires the user's go-ahead first.

## Recommendation

1. **Stay 2D.** Godot 4.7.2, top-down `Node2D` + `Camera2D`, **Compatibility** renderer. No 2.5D/3D for the migration.
2. **Make the renderer a pure viewer.** The headless sim writes a versioned battle log (unit state + events). The render project plays that log and never re-runs the sim. (Needs agreement with the sim investigator.)
3. **Render with Movie Maker** (`--write-movie --fixed-fps`) under **Xvfb + Mesa llvmpipe** in Docker, then transcode to H.264. `--headless` cannot be used for rendering.
4. **Draw the overlay in engine** (`CanvasLayer`). Retire the ASS overlay after parity.
5. **Decide art after a licence and provenance check.** Current art is placeholder; whether to reuse it needs the fork go-ahead.
6. **Keep V5 and the website unchanged:** `harness/replay_upload.py` and the private `replays/<fight>.mp4` object.
7. **First task: a 1-2 day render spike** that measures seconds per frame on llvmpipe. This is the biggest unknown.

## What exists today

| Row (`docs/atl-work-split.md`) | Status | In the repo |
|---|---|---|
| V1 render | in progress | [V] `engine/render/`: Dockerfile + `render.sh` (Xvfb 1280x720, x11grab 30 fps, playback at 1x, desync check, ffprobe check, no overwrite). Not yet run on a real battle (`docs/learning/atl-engine-explained.md`) |
| V2 camera | in progress | [V] The wrapper only passes `Launch.ReplayCamera` through; the algorithm is in the fork (`engine/render/README.md`) |
| V3 event log | todo | [V] The runner writes only final strength (`README.md`) |
| V4 overlay | in progress | [V] `harness/replay_overlay.py` writes `.ass` (names, strength bars, countdown); `README.md` gives a manual ffmpeg burn-in step |
| V5 upload | review | [V] Presigned HTTPS PUT, engine-independent. The site serves the MP4 with byte ranges after the fight starts (`web/app/api/media/[id]/route.ts`) |

Baseline from the OpenRA Phase 0 spike, as recorded in `docs/engine-research/spike-writeup.md` [V]:

- Docker + Xvfb + llvmpipe + ffmpeg rendered replays to MP4 unattended, with an auto-camera that does not touch the sim.
- 31.7 min game at 8x: 240 s render. About 8x real time is the CPU-bound rate on 4 vCPU at 720p/1080p.
- A short scripted battle: 720p, 7.26 MB, 35 s to render.
- No human had watched the video end to end when the writeup was made. The camera is a heuristic that can miss fights.

## Playback model

| Option | Pros | Cons |
|---|---|---|
| **A. Log-driven viewer (recommended)** | No desync; renderer can change without invalidating old battles; camera can look ahead; smooth interpolation; covers V3 | New log schema; file grows with unit count and battle length |
| B. Re-simulate from orders (as OpenRA does) | Small replay file; closest to today's flow | [V] Today every sim change must also ship in the render image or replays desync (`spike-writeup.md`). [I] Same constraint would apply in Godot |

- [V] `docs/engine-research/openra-fit.md` already proposed this shape for a web viewer: dump per-tick unit state and events to JSON and redraw them.
- [I] Suggested log: header (schema, map, seed, sides), unit state per tick or every N ticks (id, type, x, y, facing, hp), events (fire, hit, death, trigger, zone change), final result equal to `result.json`.
- [I] The check "video ends on the official result" replaces today's desync grep.

## MP4 rendering in Godot

Facts:

- [V] Current stable is **4.7.2** (18 Aug 2026): https://godotengine.org/download/linux/ . 4.8 was in beta in October 2026: https://godotengine.org/blog/release
- [V] Movie Maker is non-real-time with a constant `delta`; output is the same on slow and fast hardware, only wall time differs: https://docs.godotengine.org/en/stable/tutorials/animation/creating_movies.html
- [V] Built-in writers: AVI (MJPEG, 4 GB max), PNG sequence + WAV (large, slow), OGV (editor binaries only, browsers do not play it): https://docs.godotengine.org/en/stable/classes/class_moviewriter.html
- [V] `--headless` means `--display-driver headless --audio-driver Dummy`: https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html . It disables rendering: https://docs.godotengine.org/en/stable/classes/class_renderingserver.html
- [V, third party] On 4.7.2, Movie Maker under `--headless` crashed (signal 11). `xvfb-run` + llvmpipe works in a plain Ubuntu container; one run in six hung at `xvfb-run`, so set a timeout: https://www.openredsoftware.com/blog/godot-screenshot-command-line/
- [V] Compatibility is the OpenGL renderer, the least demanding, and adequate for 2D (no 2D MSAA or 2D HDR): https://docs.godotengine.org/en/stable/tutorials/rendering/renderers.html

Proposed pipeline [I]:

```sh
timeout "$LIMIT" xvfb-run -a -s "-screen 0 1280x720x24" \
  godot --path /app --rendering-driver opengl3 --rendering-method gl_compatibility \
        --audio-driver Dummy --disable-vsync --fixed-fps 30 \
        --write-movie /tmp/raw.avi -- --battle /battle/log.json
ffmpeg -i /tmp/raw.avi -c:v libx264 -crf 23 -pix_fmt yuv420p -movflags +faststart -an replay.mp4
```

- Docker packages: `xvfb xauth libgl1 libgl1-mesa-dri libfontconfig1 libxcursor1 libxinerama1 libxrandr2 libxi6` (from the blog above) plus `ffmpeg`.
- The project quits itself with `get_tree().quit()` after the result screen.
- Keep the current safety rules: no network, timeout, ffprobe check, never overwrite `replay.mp4`.
- Gains over x11grab [I]: exact frame count, no dropped or startup frames, overlay aligned to ticks by construction.
- Fallback [I]: run Godot windowed under Xvfb and keep the current x11grab wrapper (real-time).

Render speed:

- **No trustworthy published number** for Godot 2D Movie Maker on llvmpipe was found. Do not plan around a guess, and do not assume the OpenRA rate carries over.
- [I] Wall time = video frames x seconds per frame + transcode. A 60 s video at 30 fps is 1,800 frames; 10 min is 18,000.
- [I] The job is weekly and offline, so slower than real time is acceptable.
- [I] AVI may approach the 4 GB cap on very long videos (the runner accepts time limits up to 3600 s). Use segmented PNG output, or speed up long battles.
- Spike must measure: s/frame at 720p with many units and effects, raw and final file size, and whether two runs give the same frames.

## 2D vs 2.5D vs 3D

| Option | Art cost [I] | CPU render [I] | Verdict |
|---|---|---|---|
| **2D top-down** | Lowest | Lightest | **Choose** |
| 2.5D (isometric 2D, or billboards with a tilted camera) | New terrain; units redrawn or re-rendered for the angle | Medium | Revisit after parity |
| Full 3D | Models, animation, materials | Heaviest; may need a GPU | No |

With log-driven playback, a later 3D viewer can replace the 2D one without touching the sim [I].

## Auto-camera

The goal stays V2: follow the biggest engagement. Proposed design [I]:

- Score fire, hit and death events with a time decay; target the densest cluster; stay on it until another is clearly stronger.
- Open wide on both armies, ease pans and zoom, pull back at the end.
- With the full log available, plan shots in a first pass: arrive before the fight, enforce a minimum shot length, cut instead of crossing empty map. [V] `spike-writeup.md` suggests the same offline pre-scan.
- Picture-in-picture for two simultaneous fights (`SubViewport`).
- Test the camera path headless, since it is a pure function of the log.

Matching the existing camera shot for shot needs the fork source (go-ahead required).

## Overlay

| | In-engine `CanvasLayer` (recommended) | Current ffmpeg ASS |
|---|---|---|
| Timing | Reads the same tick as the picture | [V] Assumes the video starts at tick 0 at 1x, 25 ticks/s; speed changes or intro cards would break it |
| Passes | One render | Second encode (libass) |
| Layout | Animated bars, event ticker, cards | Text and rectangles |
| Changing it later | Needs a re-render | Can re-burn on the clean video |
| Testing | Needs a render or screenshot | [V] Pure Python with tests (`harness/test_replay_media.py`) |

- Parity list from `replay_overlay.py` [V]: two model names, two strength bars, countdown.
- Keep its input validation: samples cover tick zero to the deciding tick, and the last one equals `result.json`.
- [I] Add a `--no-hud` flag so a clean video can still be made.

## Art and assets

- [V] M1-M12 and A1-A5 are done with **placeholder art**; production art is undecided (Q36). It lives in the fork, with better art, camera and effects on separate local branches. No sprite files are tracked in this repo.
- [V] The current engine loads PNG sheets (`openra-fit.md` §1.2). [I] PNGs import into Godot, but frame slicing, facing order and animation timing must be redefined as Godot resources or JSON.
- [V] `openra-fit.md` suggests pre-rendering 3D models to sprite sheets (32 vehicle facings, 8 infantry facings). [I] That pipeline works for Godot too.
- [I] Move the chosen assets and their generators into a team-visible repo; do not leave them on one machine.

## Licences

| Item | Finding | Action |
|---|---|---|
| Existing sprites and fonts | Provenance not checked for this report | Audit every file before copying it |
| OpenRA code (camera, executor) | [V] GPL-3.0 (`spike-writeup.md`, `openra-fit.md`). [I] A close translation into GDScript is likely a derivative work | Decide: reimplement from behaviour, or accept GPL |
| Original C&C assets | [V] Not open-sourced (`openra-fit.md`) | Never reuse |
| Own art and data | [V] OpenRA's SDK terms leave mod artwork outside the GPL (`openra-fit.md`) | Record authorship and licence per file |
| HUD font | [V] `engine/render/Dockerfile` installs DejaVu | Ship it, or an OFL font, with its licence file |
| Godot | [V] MIT; include the notice when redistributing the engine: https://godotengine.org/license/ | Add notice to the image |
| Kenney packs | [V] CC0, commercial use allowed, no attribution: https://kenney.nl/support | Safe default for new art or sound |
| OpenGameArt | Licence is per asset (CC0, CC-BY, CC-BY-SA and others): https://app.cinevva.com/guides/game-asset-licenses (secondary source) | Prefer CC0; log source and licence |

## Work plan [I]

| Step | Work | Done when |
|---|---|---|
| 0 | Render spike: stand-in sprites, ~100 units, effects, in Docker | s/frame and file sizes measured; no hang over repeated runs |
| 1 | Agree the battle-log schema (also covers V3) | Sim writes it; schema validated |
| 2 | Viewer: map, units, animations, effects | One real battle plays and ends on `result.json` values |
| 3 | HUD and result screen | V4 acceptance |
| 4 | Camera | V2 acceptance on a real battle, watched by a human |
| 5 | Container and entrypoint replace `engine/render/` | One command: log in, `replay.mp4` out |
| 6 | Upload and website check | Existing V5 and W11 flow, unchanged |

Delete after parity: the OpenRA render wrapper, `harness/replay_overlay.py` and its overlay tests.

## Open questions

- Log-driven viewer or re-simulation? (Decides most of this document.)
- Does the user approve reading the fork, to assess art reuse and camera parity?
- Video length target: long battles need a speed-up rule.
- Sound: `render.sh` records none. Movie Maker records audio, so effects become possible [I].
- Render platform: measure on the target CPU architecture.
