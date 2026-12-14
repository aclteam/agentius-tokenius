# Cinematic hillclimb

Tune the replay look (camera, slow motion, effects, cards, overlay) by changing the engine worktree, re-filming the same three battles, and comparing the scores. Everything here is free: no LLM or paid API calls. Plans are the fixed `engine/runner/examples/` germany and usa plans.

```sh
demo/hillclimb.sh run baseline                  # engine: ../openra-spike/OpenRA-release, 90 s game time
demo/hillclimb.sh run try1 --engine DIR         # another built worktree of the fork
demo/hillclimb.sh run try1 --reuse              # resume: keep finished battles and MP4s
demo/hillclimb.sh run x --dry-run               # print the commands only
demo/hillclimb.sh score try1                    # re-score the MP4s already in results/try1
demo/hillclimb.sh compare baseline try1         # side by side
python3 -B -m unittest discover -s demo/hillclimb/tests   # no engine, no ffmpeg needed
```

Needs: a built engine worktree and .NET 10 (the script adds the Homebrew `dotnet@10` to the environment if `DOTNET_ROOT` is unset), docker or colima for `demo/render.sh` (it starts and stops colima itself), and `ffmpeg` and `ffprobe` on the host for the contact sheet and metrics. See the go-ahead note in [`../../engine/AGENTS.md`](../../engine/AGENTS.md): the harness only builds, runs and reads the fork, it never edits it.

Per battle (seeds 7, 11, 23; `--time-limit` default 90 s) it runs `run_battle.py --engine`, then `render.sh`, a contact sheet (one frame every 2 s, 6 columns), and the proxy metrics. A rendering takes about as long as the battle plus the cards (about 2.5 minutes in all with a warm image; seed 7 filmed to a 109 s MP4). Output goes to `demo/hillclimb/results/LABEL/` (ignored by Git): `seedN/` (battle), `seedN.mp4`, `seedN-sheet.png`, `scores.json`. A failed step is recorded as `error` in `scores.json` and the other seeds still run; the exit code is 1.

## Rubric

Judge in this order. Earlier levels override later ones.

1. **Human A/B is the final judge.** Open the two labels' MP4s, and the contact sheets for a quick look, without knowing which is which if possible. Pick the one you would rather watch to the end. Proxies never overrule this.
2. **Readability penalty (hard).** A version that looks exciting but cannot be read is worse. Penalise: units or the HUD/overlay text hidden by effects, frames that are black, blown out or flat, strobing (nearly the whole frame changing between samples), a camera that loses the action. The script measures the cheap part (below); eyes check the rest.
3. **VLM rubric: optional, OFF by default.** Not implemented and must stay off unless the user turns it on; it would be a paid call. If ever added: sample the contact-sheet frames and ask for 1-5 scores for "is the action visible", "is the camera motivated", "does it feel cinematic", "are the cards and HUD legible". Keep it advisory, behind an explicit flag, with its own spending cap.
4. **Proxies (guide the search only).**

## Proxy metrics

Frames come from ffmpeg at 4 fps, scaled to 64x40 grayscale. Thresholds are constants at the top of `hillclimb.py`.

| Metric | Meaning |
|---|---|
| `high_motion_share` | share of sampled steps where at least 10 % of the 8x8 blocks changed by more than 10/255 (local motion: fights, big camera moves). Static filming is near 0 |
| `brightness_spike_share` | share of steps where mean brightness jumped by 30 or more, or 15 % of pixels are near white (flashes, explosions, cards) |
| `hard_cuts_per_min` | steps whose mean frame difference exceeds 40/255 (cuts, cards) |
| `shot_variance` | variance of motion energy over 2 s windows: a flat film scores 0, an uneven pace scores higher |
| `readability_penalty` | share of frames that are too dark (<20), too bright (>235) or flat (std <10), plus share of strobing steps (80 %+ of blocks changed). 0 is good, 1 is unwatchable |
| `proxy_score` | 0-100: 0.4 x action (best near 30 % high-motion frames), 0.3 x dynamics, 0.3 x spike term (a few flashes good, many bad), multiplied by (1 - readability_penalty). Mean of the three seeds in `aggregate` |

These were calibrated on one 109 s render (seed 7, `atl-release` c059326: `proxy_score` 65, `high_motion_share` 0.04, `readability_penalty` 0.06). Expect to retune the constants once there are more renders; the proxies are crude and a camera that sweeps constantly will score well even if it is nauseating. That is what rule 2 and rule 1 are for.

## Notes on `demo/render.sh` and RENDER-BUGS.md

`demo/render.sh` runs the fork's `docker-render/` pipeline, not `engine/render/` where [RENDER-BUGS.md](../RENDER-BUGS.md) found the bugs, so this harness did not change it:

- Bug 1 (read-only replay, "Incompatible Replay"): already avoided. `render.sh` copies the replay with `docker cp` into the container, so OpenRA opens a writable copy.
- Bug 4 (overlay ahead of the game): the ffmpeg start is inside the fork's `docker-render/render-replay.sh` (it waits for `ReplayDirector: playing replay`). Changing it means editing the fork, which is off limits here. The harness does not use the overlay, so it is not affected; check `render-replay.sh` before using `battle_media.py` on these MP4s.
- Bug 3 (HUD and overlay drawing over each other): `Launch.ReplayHud=False` is an engine launch argument set inside the fork's `render-replay.sh`; `render.sh` cannot add it from outside. Hillclimb videos keep the engine HUD, which is what the cinematic mode draws.

Also: renders on one commit must match the battles (`--engine` and the render image both come from `OpenRA-release`; `render.sh` warns on a mismatch). A dirty worktree rebuilds the render image on each run.
