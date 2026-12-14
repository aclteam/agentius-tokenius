# Post-grading a replay (`post_grade.py`)

Optional polish for a rendered replay MP4: color grade, vignette, light bloom, film grain, 2.39:1 letterbox, fades and a music bed. Python standard library only; it shells out to `ffmpeg` and `ffprobe` (not bundled). It is not part of the harness and has no effect on results or betting.

```
python3 demo/post_grade.py IN.mp4 OUT.mp4 --preset gritty --fade-in 1 --fade-out 2 --music my_track.mp3
python3 demo/post_grade.py IN.mp4 OUT.mp4 --preset clean --dry-run --duration 90   # print the ffmpeg command only
python3 -B -m unittest discover -s demo -p 'test_post_grade.py'                    # tests, no ffmpeg needed
```

Presets: `gritty` (contrast up, desaturated, strong vignette, bloom, grain) and `clean` (near-neutral, light vignette, no bloom or grain). `--letterbox` draws 92 px black bars on a 720p frame (2.39:1 picture area); frame size is unchanged. `--music FILE` is your own file: it is looped or cut to the video length, faded in and out, and ducked (sidechain compression) under the replay's audio if the input has any. Nothing is downloaded; do not commit music you do not have rights to.

## Timing is preserved

No trim, speed change, `-r` or `fps` filter is used, and output uses `-fps_mode passthrough`, so every input frame keeps its timestamp. Fades are applied in place (they darken frames, they do not add or remove any). Audio is cut to the measured video duration. The HUD is keyed to video time (1 tick = 0.04 s), so a graded file stays aligned with it.

## Order: grade before or after the overlay?

Preferred: grade the raw render, then burn in the overlay. The HUD (white text, health bars) then stays crisp and in its true colors, instead of being desaturated, grained, vignetted and bloomed along with the battlefield. Letterbox only works this way too: the HUD sits in the top 22-70 px, which a 92 px bar would cover.

Today `harness/battle_media.py` renders and burns the overlay in one ffmpeg step inside the Docker image, so a grade between the two needs a change there (not made here). Until then, run `post_grade.py` on the finished `replay.mp4`:

- It is safe for alignment (see above) and the HUD stays readable at the `gritty` settings, but it gets the grain and a little bloom.
- Pass `--has-overlay` so `--letterbox` is refused, and do not use heavy bloom. Fades also fade the HUD, which is usually fine.
- Do not upload the graded file in place of the harness output without re-running whatever checks you use; `battle_media.py` refuses to overwrite an existing `replay.mp4`, so write graded output to a new name.

## Status

Unit tests mock `subprocess`. The ffmpeg graph was not run end to end on the machine that wrote it (no ffmpeg installed); run a short clip first, e.g. `ffmpeg -f lavfi -i testsrc2=s=1280x720:r=25:d=5 -pix_fmt yuv420p in.mp4`, grade it, and compare `ffprobe` duration and frame count.
