#!/usr/bin/env python3
"""R5: same inputs twice must give the same battle. Exit 0 only if every comparison passes.

  python3 -I check_determinism.py [--image atl-runner] [--no-host] [--engine DIR] [--seed N] [--time-limit S]
                                  [PLAN_A PLAN_B]

For each selected mode (host engine, docker image): two runs with SEED, which must agree on result, sync hash, battle
map bytes, executor/judge log lines and every replay frame (orders + sync packets). With both modes, host must equal
docker. A control run with another seed must differ (proves the comparison can fail). With the host engine, the first
replay is also played back from result artifacts only (replay + map.oramap) and must stay in sync and agree.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import replay as replaylib  # noqa: E402
import run_battle as rb  # noqa: E402

failures = []


def check(ok, what):
    print("%s  %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        failures.append(what)


def run(argv, out):
    args = rb.parser().parse_args(argv + ["--out", out])
    args.engine = os.path.abspath(args.engine)
    return rb.battle(args)


def game_lines(out):
    with open(os.path.join(out, "engine.log"), encoding="utf-8", errors="replace") as f:
        return [l for l in f.read().splitlines() if l.startswith("[ATL]") or l.startswith("Lua debug: [ATL]")]


def core(result):
    return {k: v for k, v in result.items() if k not in ("runner", "replay")}


def compare(a, b, label):
    (out_a, res_a), (out_b, res_b) = a, b
    check(core(res_a) == core(res_b), "%s: same result and sync hash (%s vs %s)" % (label, res_a["sync_hash"], res_b["sync_hash"]))
    with open(os.path.join(out_a, "map.oramap"), "rb") as fa, open(os.path.join(out_b, "map.oramap"), "rb") as fb:
        check(fa.read() == fb.read(), label + ": byte-identical battle map")
    la, lb = game_lines(out_a), game_lines(out_b)
    check(la == lb and len(la) > 10, "%s: identical game log (%d vs %d lines)" % (label, len(la), len(lb)))
    for filename in ("events.json", "strengths.json"):
        paths = [os.path.join(out, filename) for out in (out_a, out_b)]
        identical = False
        if all(os.path.isfile(path) for path in paths):
            with open(paths[0], "rb") as fa, open(paths[1], "rb") as fb:
                identical = fa.read() == fb.read()
        check(identical, f"{label}: identical {filename} telemetry")
    d = replaylib.diff(os.path.join(out_a, "replay.orarep"), os.path.join(out_b, "replay.orarep"))
    check(d["identical"], "%s: replay frames 1..%d, %d sync packets, %d differing" % (label, d["frames"], d["sync_packets"], d["differing"]))


def playback(engine, out, result, tmp):
    support = os.path.join(tmp, "playback")
    maps = os.path.join(support, "maps", "atl", "{DEV_VERSION}")
    os.makedirs(maps)
    shutil.copyfile(os.path.join(out, "map.oramap"), os.path.join(maps, rb.BATTLE_MAP))
    env = dict(os.environ)
    brew = "/opt/homebrew/opt/dotnet@10"
    if os.path.isdir(brew):
        env.update(DOTNET_ROOT=brew + "/libexec", PATH=brew + "/bin:" + env["PATH"])
    p = subprocess.run(
        ["dotnet", os.path.join(engine, "bin", "OpenRA.dll"), "Engine.EngineDir=" + engine, "Engine.SupportDir=" + support,
         "Game.Mod=atl", "Game.Platform=Null", "Launch.Replay=" + os.path.abspath(os.path.join(out, "replay.orarep")),
         "Launch.ReplaySpeed=100", "Launch.ReplayExitDelay=1", "Debug.CheckVersion=False",
         "Debug.SendSystemInformation=False"], env=env, capture_output=True, text=True, timeout=300)
    lines = p.stdout.splitlines()
    verdicts = [json.loads(l[len("[ATL] RESULT "):]) for l in lines if l.startswith("[ATL] RESULT ")]
    ok = (p.returncode == 0 and "OUT OF SYNC" not in p.stdout and any("ReplayDirector: replay ended" in l for l in lines)
          and len(verdicts) == 1 and (verdicts[0]["winner"] or "").lower() == (result["winner"] or "")
          and all(verdicts[0]["sides"][s]["permille"] == result["sides"][s.lower()]["remaining_permille"]
                  for s in verdicts[0]["sides"]))
    check(ok, "playback of replay + map.oramap in a clean directory: in sync, same verdict")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plans", nargs="*", help="default: examples/germany.json examples/usa.json")
    ap.add_argument("--image", help="also (or only) check this docker image")
    ap.add_argument("--platform")
    ap.add_argument("--engine", default=rb.DEFAULT_ENGINE)
    ap.add_argument("--no-host", action="store_true")
    ap.add_argument("--seed", type=int, default=12345)
    ap.add_argument("--time-limit", type=int)
    ap.add_argument("--keep", help="keep all run artifacts in this new directory")
    a = ap.parse_args()
    plans = a.plans or [os.path.join(HERE, "examples", s + ".json") for s in ("germany", "usa")]
    modes = []
    if not a.no_host:
        modes.append(("host", ["--engine", a.engine]))
    if a.image:
        modes.append(("docker", ["--image", a.image] + (["--platform", a.platform] if a.platform else [])))
    if len(plans) != 2 or not modes:
        ap.error("need two plans (or none) and at least one mode")

    if a.keep:
        os.makedirs(a.keep)
    # Under the home directory: colima only shares $HOME with containers.
    with tempfile.TemporaryDirectory(prefix=".atl-det-", dir=os.path.expanduser("~")) as scratch:
        tmp = os.path.abspath(a.keep) if a.keep else scratch
        first = {}
        for mode, flags in modes:
            common = plans + flags + (["--time-limit", str(a.time_limit)] if a.time_limit else [])
            runs = []
            for n in (1, 2):
                out = os.path.join(tmp, "%s%d" % (mode, n))
                runs.append((out, run(common + ["--seed", str(a.seed)], out)))
            r = runs[0][1]
            print("      %s: winner=%s reason=%s tick=%d sync_hash=%d image=%s" % (
                mode, r["winner"], r["reason"], r["duration"]["ticks"], r["sync_hash"], r["runner"]["image_digest"]))
            compare(runs[0], runs[1], "%s, seed %d twice" % (mode, a.seed))
            other = os.path.join(tmp, mode + "-control")
            run(common + ["--seed", str(a.seed + 1)], other)
            d = replaylib.diff(os.path.join(runs[0][0], "replay.orarep"), os.path.join(other, "replay.orarep"))
            check(not d["identical"], "%s control: seed %d differs from seed %d (%d frames)" % (mode, a.seed + 1, a.seed, d["differing"]))
            first[mode] = runs[0]
        if len(first) == 2:
            compare(first["host"], first["docker"], "host vs docker")
        if "host" in first:
            playback(os.path.abspath(a.engine), first["host"][0], first["host"][1], tmp if not a.keep else scratch)
    print("determinism: %s" % ("FAILED (%d)" % len(failures) if failures else "OK"))
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (rb.InputError, rb.BattleError) as e:
        print("determinism: could not run: %s" % e, file=sys.stderr)
        sys.exit(2)
