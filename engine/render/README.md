# Render an ATL replay

Build from the matching Linux ATL runner image. It must contain the graphical
OpenRA platform, ATL content, and the S9 `ReplayDirector` patch. Use the same
simulation revision that produced the replay. The renderer adds Xvfb, software
OpenGL, and FFmpeg.

From the repository root:

```sh
docker build --build-arg RUNNER_IMAGE=atl-runner -t atl-render engine/render
docker run --rm --init --network none \
  --mount type=bind,src=/absolute/path/to/battle,dst=/battle,readonly \
  --mount type=bind,src=/absolute/path/to/video,dst=/video \
  atl-render
```

Mount the R3 output containing `replay.orarep` and its exact `map.oramap`. The
video directory must already exist. The renderer installs the map into a
temporary OpenRA support directory, plays the replay at 1×, and records the
720p display at 30 fps. It publishes `replay.mp4` only after OpenRA reports
replay completion without a desync and FFprobe identifies an H.264 stream.
Use `ATL_RENDER_TIMEOUT` to adjust the playback timeout in seconds.

`ATL_REPLAY_CAMERA` is passed through to `Launch.ReplayCamera`. The wrapper
defaults to `auto`. Set it to the automatic camera value supported by the
matching ReplayDirector build if its syntax differs. The camera algorithm is
implemented by that fork. Acceptance requires checking that the camera follows
the main engagement on a representative real replay.

The recording can include startup frames. Align the video to the first
simulation tick before burning in the V4 strength overlay.
