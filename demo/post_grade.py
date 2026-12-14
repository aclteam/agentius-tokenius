#!/usr/bin/env python3
"""Color-grade a rendered ATL replay MP4 with ffmpeg (stdlib only).

    python3 demo/post_grade.py IN.mp4 OUT.mp4 [--preset gritty|clean] [--letterbox]
        [--fade-in S] [--fade-out S] [--music FILE] [--dry-run]

Never changes frame rate, frame count or duration: no trim, no -r, no speed
filters; video frames are passed through one-to-one. See demo/POST-GRADE.md.
Music is user-supplied; nothing is downloaded or bundled.
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

# eq: contrast/saturation/gamma; vignette angle in radians; bloom = blurred
# copy screen-blended at `bloom` opacity; grain = temporal noise strength.
PRESETS = {
    "gritty": {"contrast": 1.12, "saturation": 0.85, "gamma": 0.95, "vignette": 0.55, "bloom": 0.25, "grain": 14},
    "clean": {"contrast": 1.04, "saturation": 1.05, "gamma": 1.0, "vignette": 0.2, "bloom": 0.0, "grain": 0},
}
LETTERBOX_RATIO = 2.39


def letterbox_bar(height: int, ratio: float = LETTERBOX_RATIO, width: int | None = None) -> int:
    """Height of each black bar for a frame of this size (even number)."""
    width = width or round(height * 16 / 9)
    visible = round(width / ratio)
    return max(0, (height - visible) // 2 // 2 * 2)


def build_video_filter(preset: dict, *, letterbox: bool, fade_in: float, fade_out: float,
                       duration: float, height: int = 720) -> str:
    """Return a -filter_complex graph taking [0:v] and producing [v]."""
    chain = [f"[0:v]eq=contrast={preset['contrast']}:saturation={preset['saturation']}:gamma={preset['gamma']}"]
    if preset["vignette"]:
        chain[0] += f",vignette=angle={preset['vignette']}:mode=forward"
    if preset["grain"]:
        chain[0] += f",noise=alls={preset['grain']}:allf=t"
    graph = []
    if preset["bloom"]:
        graph.append(chain[0] + ",split[a][b]")
        graph.append(f"[b]gblur=sigma=12,eq=brightness=-0.05[bl]")
        graph.append(f"[a][bl]blend=all_mode=screen:all_opacity={preset['bloom']}[g]")
        last = "g"
    else:
        graph.append(chain[0] + "[g]")
        last = "g"
    post = []
    if letterbox:
        bar = letterbox_bar(height)
        post += [f"drawbox=x=0:y=0:w=iw:h={bar}:color=black:t=fill",
                 f"drawbox=x=0:y=ih-{bar}:w=iw:h={bar}:color=black:t=fill"]
    if fade_in > 0:
        post.append(f"fade=t=in:st=0:d={fade_in}")
    if fade_out > 0:
        post.append(f"fade=t=out:st={max(0.0, duration - fade_out):.3f}:d={fade_out}")
    post.append("format=yuv420p")
    graph.append(f"[{last}]" + ",".join(post) + "[v]")
    return ";".join(graph)


def build_audio_filter(*, duration: float, fade_in: float, fade_out: float, music_volume: float,
                       has_source_audio: bool) -> str:
    """Music is input 1. Loop it, cut to video length, fade, and duck under source audio if any."""
    music = (f"[1:a]aloop=loop=-1:size=2147483647,atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,"
             f"volume={music_volume},afade=t=in:st=0:d={max(fade_in, 1.0)},"
             f"afade=t=out:st={max(0.0, duration - max(fade_out, 1.0)):.3f}:d={max(fade_out, 1.0)}")
    if not has_source_audio:
        return music + "[a]"
    return (music + "[m];[0:a]asplit[s1][s2];[m][s1]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=400[d];"
            "[d][s2]amix=inputs=2:duration=first:normalize=0[a]")


def build_command(src: Path, dst: Path, *, preset: str, letterbox: bool, fade_in: float, fade_out: float,
                  music: Path | None, music_volume: float, duration: float, has_source_audio: bool,
                  height: int = 720, crf: int = 16) -> list[str]:
    graph = build_video_filter(PRESETS[preset], letterbox=letterbox, fade_in=fade_in, fade_out=fade_out,
                               duration=duration, height=height)
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src)]
    if music:
        cmd += ["-i", str(music)]
        graph += ";" + build_audio_filter(duration=duration, fade_in=fade_in, fade_out=fade_out,
                                          music_volume=music_volume, has_source_audio=has_source_audio)
    cmd += ["-filter_complex", graph, "-map", "[v]"]
    if music:
        cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
    elif has_source_audio:
        cmd += ["-map", "0:a", "-c:a", "copy"]
    # passthrough keeps every input frame at its original timestamp (no dup/drop).
    cmd += ["-fps_mode", "passthrough", "-c:v", "libx264", "-crf", str(crf), "-preset", "medium",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)]
    return cmd


def probe(src: Path) -> dict:
    """Return duration (s), height and whether an audio stream exists, via ffprobe."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,height",
                          "-of", "json", str(src)], check=True, capture_output=True, text=True).stdout
    data = json.loads(out)
    kinds = [s.get("codec_type") for s in data.get("streams", [])]
    height = next((s["height"] for s in data["streams"] if s.get("codec_type") == "video"), 720)
    return {"duration": float(data["format"]["duration"]), "height": int(height), "audio": "audio" in kinds}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--preset", choices=sorted(PRESETS), default="gritty")
    p.add_argument("--letterbox", action="store_true", help="2.39:1 black bars (frame size unchanged)")
    p.add_argument("--has-overlay", action="store_true",
                   help="input already has the HUD burned in; refuses --letterbox, which would cover it")
    p.add_argument("--fade-in", type=float, default=0.0, metavar="SEC")
    p.add_argument("--fade-out", type=float, default=0.0, metavar="SEC")
    p.add_argument("--music", type=Path, help="your own audio file (looped/trimmed to video length)")
    p.add_argument("--music-volume", type=float, default=0.6)
    p.add_argument("--duration", type=float, help="skip ffprobe and use this duration (seconds)")
    p.add_argument("--dry-run", action="store_true", help="print the ffmpeg command and exit")
    a = p.parse_args(argv)
    if a.letterbox and a.has_overlay:
        p.error("--letterbox would cover the burned-in HUD (top 22-70px); grade before the overlay or drop --letterbox")
    if min(a.fade_in, a.fade_out) < 0 or not 0 < a.music_volume <= 2:
        p.error("fades must be >= 0 and --music-volume in (0, 2]")
    if a.music and not a.dry_run and not a.music.is_file():
        p.error(f"music file not found: {a.music}")
    if a.input.resolve() == a.output.resolve():
        p.error("output must differ from input")
    info = {"duration": a.duration, "height": 720, "audio": False}
    if not (a.dry_run and a.duration):
        if shutil.which("ffprobe") is None:
            if not a.dry_run:
                p.error("ffprobe/ffmpeg not found on PATH")
            info["duration"] = info["duration"] or 10.0
            print("# ffprobe missing: using placeholder duration 10.0 (pass --duration)", file=sys.stderr)
        else:
            try:
                probed = probe(a.input)
            except (OSError, subprocess.CalledProcessError, KeyError, ValueError) as e:
                p.error(f"cannot probe {a.input}: {e}")
            info.update({k: v for k, v in probed.items() if k != "duration"})
            info["duration"] = a.duration or probed["duration"]
    if a.fade_in + a.fade_out > info["duration"]:
        p.error("fades are longer than the video")
    cmd = build_command(a.input, a.output, preset=a.preset, letterbox=a.letterbox, fade_in=a.fade_in,
                        fade_out=a.fade_out, music=a.music, music_volume=a.music_volume,
                        duration=info["duration"], has_source_audio=info["audio"], height=info["height"])
    if a.dry_run:
        print(" ".join(__import__("shlex").quote(c) for c in cmd))
        return 0
    if shutil.which("ffmpeg") is None:
        p.error("ffmpeg not found on PATH")
    tmp = a.output.with_name(a.output.name + ".partial.mp4")
    cmd[-1] = str(tmp)
    try:
        subprocess.run(cmd, check=True)
        if not tmp.stat().st_size:
            raise ValueError("ffmpeg produced an empty file")
        tmp.replace(a.output)
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        tmp.unlink(missing_ok=True)
        print(f"post_grade failed: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
