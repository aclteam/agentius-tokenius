# Bugs in `engine/render/` (and the overlay flow around it)

Reproduced on 2026-12-06: macOS, colima (linux/arm64), engine fork `OpenRA-release` at `c059326`,
a 50 s battle from `run_battle.py --engine .../OpenRA-release` (germany/usa plans, seed 7).
Nothing in `engine/render/` or `harness/` was changed. Until these are fixed, use `demo/render.sh BATTLE_DIR`,
which runs the fork's `docker-render/` instead.

For bugs 1, 3 and 4 the image was built on a graphical base, because of bug 2:

```sh
# openra-render:atl-c059326dbe30 is the image demo/render.sh builds from the fork
docker build --build-arg RUNNER_IMAGE=openra-render:atl-c059326dbe30 -t atl-render-graphical engine/render
```

## 1. The documented command hangs on "Incompatible Replay"

Run `atl-render-graphical` exactly as the README says, with `/battle` mounted `readonly`
(`harness/battle_media.py` also mounts it read-only).

- Seen: the screen shows a dialog, "Incompatible Replay / Replay metadata could not be read.", and waits for a click
  until `ATL_RENDER_TIMEOUT` (default 7200 s). The only error is then `Replay did not complete in sync`.
- Cause: OpenRA opens replays read-write, and `render.sh` passes `$input/replay.orarep` directly.
  With a writable `/battle` the same image renders fine.
- Fix: `cp "$input/replay.orarep" "$support/replay.orarep"` and launch that copy.

## 2. The documented base image cannot draw

`docker build --build-arg RUNNER_IMAGE=atl-runner -t atl-render engine/render` builds, but the run exits with
`Renderer initialization failed` / `Failed to initialize platform-integration library`.

- Cause: `atl-runner` is headless on purpose. It has only `OpenRA.Platforms.Null.dll`; `docker/atl.Dockerfile`
  does not build the Default platform and deletes SDL2 and FreeType.
- Fix: base the renderer on a graphical build (the fork's `docker-render/Dockerfile`), from the same engine commit
  as the battle.

## 3. The engine HUD and the harness overlay draw over each other

Rendered with `render.sh`, then burned in `harness/replay_overlay.py` output as `battle_media.py` does.

- Seen: the model names sit on top of the engine's strength bars, the overlay clock covers the engine's
  "TIME LEFT" clock, and a second pair of bars hangs below the engine bar.
- Fix (tested on a scratch copy): add `Launch.ReplayHud=False` to the launch arguments in `render.sh`.
  Only the overlay remains. The `[ATL]: ...` trigger messages near the bottom still show.

## 4. The overlay runs ahead of the game (about 3 s here, about 2 s in an earlier run)

- Seen: engine clock vs. overlay clock at the same video time: 0:43 vs 00:40 at 10 s, 0:33 vs 00:30 at 20 s,
  0:08 vs 00:05 at 45 s. The overlay clock is already counting down over a black loading screen.
- Cause: `render.sh` starts ffmpeg before the engine, so startup is recorded. The overlay assumes video time 0 is
  tick 0, and `battle_media.py --startup-seconds` defaults to 0. The delay depends on the machine, so a fixed
  trim is fragile.
- Fix: start ffmpeg only once the playback log prints `ReplayDirector: playing replay`, as the fork's
  `docker-render/render-replay.sh` does. Check the alignment again afterwards: this was not tested with `render.sh`.

## Related, outside `engine/render/`: the default host engine does not match the renderer

`run_battle.py` without `--engine` uses `openra-spike/OpenRA-runner` (`dbf4804`). Its replay, played on the
`c059326` renderer, goes `OUT OF SYNC at world tick 2`. Run battles that will be rendered with
`--engine .../OpenRA-release`, or move the default. The local `atl-runner:latest` image is also a different
commit (`28429a2`); its replays were not tried. `atl-runner:release` is labelled `c059326`.
