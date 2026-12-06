"""Render, overlay, and optionally stage media for an existing ATL battle job."""

import argparse
import math
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

from .battle_job import _read_json, _verified_result, _write_json
from .replay_overlay import write_overlay
from .replay_upload import upload_replay


def _mount(path: Path, destination: str, *, readonly: bool = False) -> str:
    if "," in str(path):
        raise ValueError("Docker bind paths must not contain commas")
    return f"type=bind,source={path},target={destination}" + (",readonly" if readonly else "")


def prepare_media(job: Path, *, image: str, model_names: dict[str, str],
                  startup_seconds: float = 0, upload_url: str | None = None) -> Path:
    if not math.isfinite(startup_seconds) or startup_seconds < 0:
        raise ValueError("Startup trim must be a finite, nonnegative number of seconds")
    job = job.resolve()
    artifacts = job / "artifacts"
    request = _read_json(job / "request.json")
    result = _verified_result(artifacts, request)
    if upload_url and not request["fight"]:
        raise ValueError("Staging a replay requires a website battle claim ID")
    telemetry = _read_json(artifacts / "strengths.json")
    output = job / "replay.mp4"
    if output.exists():
        raise ValueError("Replay MP4 already exists; use the saved file to retry staging")
    with TemporaryDirectory(dir=job, prefix=".render-") as scratch:
        staging = Path(scratch)
        overlay = staging / "overlay.ass"
        write_overlay(result, telemetry, model_names, overlay)
        docker = ["docker", "run", "--rm", "--init", "--network", "none",
                  "--mount", _mount(staging, "/video")]
        subprocess.run([*docker, "--env", "ATL_REPLAY_CAMERA", "--mount",
                        _mount(artifacts, "/battle", readonly=True), image], check=True)
        subprocess.run([*docker, "--entrypoint", "ffmpeg", image, "-nostdin", "-v", "error",
                        "-ss", str(startup_seconds), "-i", "/video/replay.mp4", "-vf", "ass=/video/overlay.ass",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "/video/final.mp4"],
                       check=True)
        video = staging / "final.mp4"
        if not video.stat().st_size:
            raise ValueError("Overlay encoder produced an empty MP4")
        os.link(video, output)
    if upload_url:
        stage_replay(job, upload_url)
    return output


def stage_replay(job: Path, upload_url: str) -> Path:
    """Stage an existing MP4 and produce the website's battle submission body."""
    request = _read_json(job / "request.json")
    result = _verified_result(job / "artifacts", request)
    fight = request["fight"]
    if not fight:
        raise ValueError("Staging a replay requires a website battle claim ID")
    replay_key = f"replays/{fight}.mp4"
    if not unquote(urlsplit(upload_url).path).endswith(f"/{replay_key}"):
        raise ValueError("The upload URL must target the battle's private replay key")
    axis, allies = (request["sides"][side] for side in ("axis", "allies"))
    winner = "draw" if result["draw"] else "axis" if result["winner"] == axis else "allies"
    payload = {"fight": fight, "phase": "battle", "winner": winner,
               "axis_remaining": result["sides"][axis]["remaining_pct"],
               "allies_remaining": result["sides"][allies]["remaining_pct"],
               "duration_s": max(1, math.ceil(result["duration"]["seconds"])),
               "replay_key": replay_key}
    upload_replay(job / "replay.mp4", upload_url)
    output = job / "premiere.json"
    _write_json(output, payload)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("--image", help="Matching graphical renderer image")
    parser.add_argument("--models", type=Path, help="JSON mapping from faction ID to display name")
    parser.add_argument("--startup-seconds", type=float, default=0, help="Trim startup frames before tick zero")
    parser.add_argument("--stage", action="store_true", help="Upload using ATL_REPLAY_UPLOAD_URL")
    args = parser.parse_args()
    if bool(args.image) != bool(args.models) or not (args.image or args.stage):
        parser.error("Provide --image and --models to render, or --stage to upload a saved MP4")
    url = os.environ.get("ATL_REPLAY_UPLOAD_URL") if args.stage else None
    if args.stage and not url:
        parser.error("Set ATL_REPLAY_UPLOAD_URL to the private replay object's presigned PUT URL")
    try:
        if args.image:
            path = prepare_media(args.job, image=args.image, model_names=_read_json(args.models),
                                 startup_seconds=args.startup_seconds, upload_url=url)
        else:
            path = stage_replay(args.job, url)
        print(path)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
