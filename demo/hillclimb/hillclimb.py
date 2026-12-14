#!/usr/bin/env python3
"""Cinematic hillclimb harness (stdlib only; needs ffmpeg/ffprobe for real videos).

  run LABEL      3 fixed battles -> demo/render.sh -> contact sheet -> proxy metrics -> results/LABEL/scores.json
  score LABEL    recompute sheets and metrics for the MP4s already in results/LABEL
  compare A B    print two labels' scores side by side

Metric functions work on plain lists of grayscale frames, so they are testable without ffmpeg or an engine.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.dirname(HERE)
REPO = os.path.dirname(DEMO)
RESULTS = os.path.join(HERE, "results")
SEEDS = (7, 11, 23)
DEFAULT_TIME_LIMIT = 90
DEFAULT_ENGINE = os.path.normpath(os.path.join(REPO, "..", "openra-spike", "OpenRA-release"))
PLANS = [os.path.join(REPO, "engine", "runner", "examples", n) for n in ("germany.json", "usa.json")]
RUN_BATTLE = os.path.join(REPO, "engine", "runner", "run_battle.py")
RENDER_SH = os.path.join(DEMO, "render.sh")

# Analysis grid and thresholds (see README). Frames are W x H bytes (0..255), sampled at METRIC_FPS.
W, H, METRIC_FPS = 64, 40, 4
BLOCK = 8
BLOCK_DIFF = 10          # a block "moves" if its mean abs diff exceeds this (0..255)
HIGH_MOTION_FRAC = 0.10  # frame is high-motion if this share of blocks move
BRIGHT_JUMP = 30         # |change of mean brightness| between frames counts as a brightness spike
BLOWN_FRAC = 0.15        # share of pixels >= 240 that counts as a flash
CUT_DIFF = 40            # mean abs diff between sampled frames that counts as a hard cut (cards, flashes)
DARK, BRIGHT, FLAT_STD = 20, 235, 10


# ---------- metrics (pure python) ----------

def _mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def _var(xs):
    m = _mean(xs)
    return _mean([(x - m) ** 2 for x in xs])


def frame_stats(frame):
    n = len(frame)
    mean = sum(frame) / n
    std = math.sqrt(sum((p - mean) ** 2 for p in frame) / n)
    blown = sum(1 for p in frame if p >= 240) / n
    return mean, std, blown


def block_motion(prev, cur):
    """(mean abs diff, share of 8x8 blocks that moved) between two frames."""
    total = sum(abs(a - b) for a, b in zip(prev, cur)) / len(cur)
    moved = blocks = 0
    for by in range(0, H, BLOCK):
        for bx in range(0, W, BLOCK):
            s = 0
            for y in range(by, by + BLOCK):
                row = y * W
                s += sum(abs(prev[row + x] - cur[row + x]) for x in range(bx, bx + BLOCK))
            blocks += 1
            if s / (BLOCK * BLOCK) > BLOCK_DIFF:
                moved += 1
    return total, moved / blocks


def compute_metrics(frames):
    """Proxy metrics from a list of W*H grayscale frames (all in 0..1 unless noted)."""
    if len(frames) < 2:
        return {"frames": len(frames), "error": "need at least 2 frames"}
    stats = [frame_stats(f) for f in frames]
    diffs, fracs = [], []
    for a, b in zip(frames, frames[1:]):
        d, fr = block_motion(a, b)
        diffs.append(d)
        fracs.append(fr)
    n = len(diffs)
    bright_jumps = [abs(stats[i + 1][0] - stats[i][0]) for i in range(n)]
    high_motion = sum(1 for f in fracs if f >= HIGH_MOTION_FRAC) / n
    spikes = sum(1 for i in range(n) if bright_jumps[i] >= BRIGHT_JUMP or stats[i + 1][2] >= BLOWN_FRAC) / n
    cuts = sum(1 for d in diffs if d >= CUT_DIFF)
    secs = n / METRIC_FPS
    # Shot variance: spread of motion energy over 2 s windows. Flat = boring, wild = chaotic; reported raw and normalised.
    win = max(1, 2 * METRIC_FPS)
    energy = [_mean(diffs[i:i + win]) / 255 for i in range(0, n, win)]
    shot_var = _var(energy)
    unreadable = sum(1 for m, s, _b in stats if m < DARK or m > BRIGHT or s < FLAT_STD) / len(stats)
    # Readability penalty also counts frames with near-total change (strobing makes text/units unreadable).
    strobe = sum(1 for f in fracs if f >= 0.8) / n
    readability_penalty = min(1.0, unreadable + strobe)
    # Composite 0..100: reward some motion and dynamics, penalise flashes and unreadable frames.
    action = 1 - abs(high_motion - 0.30) / 0.70                    # peak when ~30% of frames are high-motion
    dynamics = min(1.0, math.sqrt(shot_var) / 0.01)                 # saturates at energy std of 0.01
    spike_term = 1 - min(1.0, abs(spikes - 0.05) / 0.25)            # a few flashes are good, many are not
    score = 100 * max(0.0, (0.4 * action + 0.3 * dynamics + 0.3 * spike_term) * (1 - readability_penalty))
    return {
        "frames": len(frames), "seconds": round(secs, 2),
        "high_motion_share": round(high_motion, 4),
        "brightness_spike_share": round(spikes, 4),
        "hard_cuts_per_min": round(cuts / secs * 60, 2) if secs else 0,
        "shot_variance": round(shot_var, 6),
        "mean_brightness": round(_mean([s[0] for s in stats]), 2),
        "readability_penalty": round(readability_penalty, 4),
        "proxy_score": round(score, 2),
    }


def aggregate(per_battle):
    ok = [b["metrics"] for b in per_battle if "metrics" in b and "proxy_score" in b["metrics"]]
    if not ok:
        return {"battles_scored": 0}
    keys = [k for k in ok[0] if k not in ("frames", "seconds")]
    out = {k: round(_mean([m[k] for m in ok]), 4) for k in keys}
    out["battles_scored"] = len(ok)
    return out


# ---------- ffmpeg ----------

def need(tool):
    if not shutil.which(tool):
        sys.exit("hillclimb: %s not found on PATH (brew install ffmpeg)" % tool)


def video_duration(mp4):
    need("ffprobe")
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", mp4],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def read_frames(mp4):
    need("ffmpeg")
    cmd = ["ffmpeg", "-v", "error", "-i", mp4, "-vf", "fps=%d,scale=%d:%d,format=gray" % (METRIC_FPS, W, H),
           "-f", "rawvideo", "-"]
    data = subprocess.run(cmd, capture_output=True, check=True).stdout
    size = W * H
    return [list(data[i:i + size]) for i in range(0, len(data) - size + 1, size)]


def contact_sheet(mp4, out_png, every=2, cols=6, thumb_w=320):
    need("ffmpeg")
    dur = video_duration(mp4)
    count = max(1, math.ceil(dur / every))
    rows = math.ceil(count / cols)
    vf = "fps=1/%d,scale=%d:-1,tile=%dx%d:padding=4:margin=4:color=black" % (every, thumb_w, cols, rows)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-vf", vf, "-frames:v", "1", out_png], check=True)


# ---------- orchestration ----------

def label_dir(label):
    if not label or "/" in label or label.startswith("."):
        sys.exit("hillclimb: bad label %r (use a plain name)" % label)
    return os.path.join(RESULTS, label)


def host_env():
    env = dict(os.environ)
    brew = "/opt/homebrew/opt/dotnet@10"
    if "DOTNET_ROOT" not in env and os.path.isdir(brew):
        env["DOTNET_ROOT"] = brew + "/libexec"
        env["PATH"] = brew + "/bin:" + env["PATH"]
    return env


def sh(cmd, env, dry, log):
    log.append(" ".join(cmd))
    print("+", " ".join(cmd), flush=True)
    if dry:
        return 0
    return subprocess.run(cmd, env=env).returncode


def score_video(mp4, sheet):
    contact_sheet(mp4, sheet)
    return compute_metrics(read_frames(mp4))


def cmd_run(a):
    engine = os.path.abspath(a.engine)
    d = label_dir(a.label)
    if os.path.exists(d) and not a.reuse and not a.dry_run:
        sys.exit("hillclimb: %s exists (pick a new label, or --reuse to keep finished battles/renders)" % d)
    if not a.dry_run:
        os.makedirs(d, exist_ok=True)
        if not os.path.isdir(engine):
            sys.exit("hillclimb: engine worktree not found: %s" % engine)
    env = host_env()
    env["ATL_ENGINE_DIR"] = engine
    log, battles = [], []
    for seed in SEEDS:
        name = "seed%d" % seed
        bdir, mp4, sheet = (os.path.join(d, name), os.path.join(d, name + ".mp4"), os.path.join(d, name + "-sheet.png"))
        entry = {"seed": seed, "video": name + ".mp4", "sheet": name + "-sheet.png"}
        battles.append(entry)
        if not (a.reuse and os.path.isfile(os.path.join(bdir, "result.json"))):
            if os.path.isdir(bdir) and not a.dry_run:
                shutil.rmtree(bdir)
            rc = sh([sys.executable, "-I", RUN_BATTLE, *PLANS, "--seed", str(seed), "--engine", engine,
                     "--time-limit", str(a.time_limit), "--out", bdir], env, a.dry_run, log)
            if rc:
                entry["error"] = "run_battle exit %d" % rc
                continue
        if not (a.reuse and os.path.isfile(mp4)):
            rc = sh([RENDER_SH, bdir, mp4], env, a.dry_run, log)
            if rc:
                entry["error"] = "render exit %d" % rc
                continue
        if a.dry_run:
            print("+ (contact sheet + metrics for %s)" % mp4)
            continue
        try:
            entry["metrics"] = score_video(mp4, sheet)
        except (subprocess.CalledProcessError, OSError, SystemExit) as e:
            entry["error"] = "scoring failed: %s" % e
    if a.dry_run:
        print("dry run: nothing executed, nothing written")
        return 0
    write_scores(d, a.label, engine, a.time_limit, battles)
    return 0 if all("metrics" in b for b in battles) else 1


def cmd_score(a):
    d = label_dir(a.label)
    battles = []
    for seed in SEEDS:
        name = "seed%d" % seed
        mp4 = os.path.join(d, name + ".mp4")
        entry = {"seed": seed, "video": name + ".mp4", "sheet": name + "-sheet.png"}
        battles.append(entry)
        if not os.path.isfile(mp4):
            entry["error"] = "missing video"
            continue
        try:
            entry["metrics"] = score_video(mp4, os.path.join(d, entry["sheet"]))
        except (subprocess.CalledProcessError, OSError, SystemExit) as e:
            entry["error"] = "scoring failed: %s" % e
    write_scores(d, a.label, None, None, battles)
    return 0 if all("metrics" in b for b in battles) else 1


def write_scores(d, label, engine, time_limit, battles):
    doc = {"label": label, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "engine": engine, "time_limit": time_limit,
           "seeds": list(SEEDS), "battles": battles, "aggregate": aggregate(battles)}
    if engine and os.path.isdir(engine):
        r = subprocess.run(["git", "-C", engine, "rev-parse", "HEAD"], capture_output=True, text=True)
        doc["engine_commit"] = r.stdout.strip() or None
    with open(os.path.join(d, "scores.json"), "w") as f:
        json.dump(doc, f, indent=2)
    print(json.dumps(doc["aggregate"], indent=2))
    print("wrote", os.path.join(d, "scores.json"))


def format_compare(a, b):
    """Side-by-side table of two scores.json documents."""
    ka = a.get("aggregate", {})
    kb = b.get("aggregate", {})
    keys = [k for k in ka if k != "battles_scored" and k in kb]
    lines = ["%-26s %12s %12s %10s" % ("metric (mean of seeds)", a["label"][:12], b["label"][:12], "delta")]
    for k in keys:
        lines.append("%-26s %12.4g %12.4g %+10.4g" % (k, ka[k], kb[k], kb[k] - ka[k]))
    lines.append("%-26s %12s %12s" % ("battles scored", ka.get("battles_scored", 0), kb.get("battles_scored", 0)))
    bs = {x["seed"]: x for x in b.get("battles", [])}
    for x in a.get("battles", []):
        ma = x.get("metrics", {}).get("proxy_score")
        mb = bs.get(x["seed"], {}).get("metrics", {}).get("proxy_score")
        if ma is not None and mb is not None:
            lines.append("%-26s %12.2f %12.2f %+10.2f" % ("proxy_score seed %d" % x["seed"], ma, mb, mb - ma))
    lines.append("Proxies only guide the search. The final judge is a human A/B of the two videos.")
    return "\n".join(lines)


def cmd_compare(a):
    docs = []
    for label in (a.a, a.b):
        p = os.path.join(label_dir(label), "scores.json")
        if not os.path.isfile(p):
            sys.exit("hillclimb: no scores.json for %r (%s)" % (label, p))
        docs.append(json.load(open(p)))
    print(format_compare(*docs))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="hillclimb.sh", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("label")
    r.add_argument("--engine", default=DEFAULT_ENGINE)
    r.add_argument("--time-limit", type=int, default=DEFAULT_TIME_LIMIT)
    r.add_argument("--reuse", action="store_true", help="keep finished battle dirs and MP4s in an existing label")
    r.add_argument("--dry-run", action="store_true", help="print the commands, run nothing, write nothing")
    r.set_defaults(fn=cmd_run)
    s = sub.add_parser("score")
    s.add_argument("label")
    s.set_defaults(fn=cmd_score)
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    c.set_defaults(fn=cmd_compare)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
