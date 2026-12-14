"""One Crossroads rehearsal from saved or model-written plans to a private MP4."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from .battle_job import (_RUNNER, _protocol, _read_json, _validator, _verified_result,
                         _write_json, run_battle_job)
from .llm import Model, ModelRegistry, OpenRouterClient, WeightClass
from .planning import generate_plans, validate_plan_context
from .scenario import load_scenario
from .selection import ScenarioApproval

ROOT = Path(__file__).resolve().parents[1]
RELEASE = "c059326dbe303e7421edb826a528c1dc5c8c7cae"
SCENARIO = ROOT / "demo/crossroads.json"


def static_pair(path=None):
    if path is not None:
        return _read_json(path)
    return {side: _read_json(_RUNNER.parent / "examples" / (faction + ".json"))
            for side, faction in (("axis", "germany"), ("allies", "usa"))}


def validate_pair(plans, scenario, context):
    validate_plan_context(scenario, context)
    if not isinstance(plans, dict) or set(plans) != {"axis", "allies"}:
        raise ValueError("Supply a JSON object with exactly axis and allies plans")
    for side, army in (("axis", scenario.axis), ("allies", scenario.allies)):
        plan = plans[side]
        if not isinstance(plan, dict) or plan.get("side") != army.faction_id:
            raise ValueError(f"Wrong faction for {side}")
        report = _validator.validate_plan(plan, context)
        if not report.ok:
            raise ValueError(f"Invalid {side} plan: " + " | ".join(map(str, report.errors)))


def output(*command):
    return subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True).stdout.strip()


def image_id(ref):
    return output("docker", "image", "inspect", "--format", "{{.Id}}", "--", ref)


def runner_context(image, scenario):
    commit = output("docker", "run", "--rm", "--network", "none", "--entrypoint", "cat",
                    image, "/opt/openra/ENGINE_COMMIT")
    if commit != RELEASE:
        raise ValueError("Expected atl-release runner " + RELEASE)
    context = _protocol.loads_strict(output(
        sys.executable, "-I", "-B", str(_RUNNER), "--image", image, "--print-scenario",
        "--map", scenario.map_id, "--time-limit", str(scenario.time_limit_s)))
    return {**context, "scenario": scenario.scenario_id}


def generate(args, scenario, context, target):
    if os.getenv("CI"):
        raise ValueError("Run paid planning on the machine with the shared monthly ledger")
    approval = ScenarioApproval(**_read_json(args.approval))
    approval.verify(scenario)
    budget = args.ledger.resolve(strict=True)
    if not budget.is_file() or budget.stat().st_size == 0:
        raise ValueError("Select the existing shared budget ledger")
    entries = _read_json(ROOT / "web/ops/atl-101/models.json")
    registry = ModelRegistry(Model(**{**row, "weight_class": WeightClass(row["weight_class"])})
                             for row in entries)
    client = OpenRouterClient(registry, budget_path=budget)
    generate_plans(client, scenario, approval=approval, context=context,
                   models={"axis": args.models[0], "allies": args.models[1]},
                   capabilities=args.capabilities.read_text(encoding="utf-8"),
                   output=target, notify=lambda n: print(
                       f"Rejected {n.side} plan: {n.validation_errors}", file=sys.stderr))


def render(directory, image):
    job = directory / "battle"
    artifacts = job / "artifacts"
    result = _verified_result(artifacts, _read_json(job / "request.json"))
    if result["runner"]["engine_commit"] != RELEASE:
        raise ValueError("Saved battle is from a different release")
    final = directory / "fight.mp4"
    if final.exists():
        raise FileExistsError(final)
    env = {key: value for key, value in os.environ.items()
           if key in ("PATH", "HOME", "TMPDIR", "USER", "XDG_RUNTIME_DIR") or key.startswith("DOCKER_")}
    env.update(ATL_RENDER_IMAGE=image, CINEMATIC="1")
    with TemporaryDirectory(dir=directory) as tmp:
        video = Path(tmp) / "render.mp4"
        subprocess.run(["sh", str(ROOT / "demo/render.sh"), str(artifacts), str(video)],
                       env=env, check=True)
        probe = json.loads(output("ffprobe", "-v", "error", "-select_streams", "v:0",
                                  "-show_entries", "stream=codec_name,width,height:format=duration",
                                  "-of", "json", str(video)))
        stream = probe["streams"][0]
        if (stream["codec_name"] != "h264" or min(stream["width"], stream["height"]) <= 0
                or not float(probe["format"]["duration"]) > 0):
            raise ValueError("Renderer did not produce a playable H.264 stream")
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-nostdin", "-i", str(video),
                        "-map", "0:v:0", "-f", "null", "-"], check=True)
        with video.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        _write_json(directory / "video.json", {"sha256": digest, "probe": probe,
                    "renderer": image, "engine_commit": RELEASE, "winner": result["winner"]})
        os.link(video, final)
    return final


def pipeline(args):
    directory = args.out.resolve()
    if not args.context:
        for tool in ("docker", "sh", "ffprobe", "ffmpeg"):
            if not shutil.which(tool):
                raise RuntimeError(f"Missing executable: {tool}")
        renderer = image_id(args.renderer)
        if args.render_only:
            return render(directory, renderer)
        runner = image_id(args.runner)
    scenario = load_scenario(SCENARIO)
    context = ({**_read_json(args.context), "scenario": scenario.scenario_id}
               if args.context else runner_context(runner, scenario))
    validate_plan_context(scenario, context)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    target = directory / "plans.json"
    if args.models:
        generate(args, scenario, context, target)
        plans = _read_json(target)
    else:
        plans = static_pair(args.plans)
    validate_pair(plans, scenario, context)
    if not args.models:
        _write_json(target, plans)
    if args.context:
        return target
    run_battle_job(scenario, plans, seed=args.seed, output=directory / "battle", image=runner)
    return render(directory, renderer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--runner", default=os.getenv("ATL_RUNNER_IMAGE", "atl-runner:release"))
    parser.add_argument("--renderer", default=os.getenv("ATL_RENDER_IMAGE", "openra-render:atl-" + RELEASE[:12]))
    parser.add_argument("--seed", type=int, default=5)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plans", type=Path, help="Saved axis/allies pair. Defaults to runner examples.")
    mode.add_argument("--models", nargs=2, metavar=("AXIS", "ALLIES"), help="Paid OpenRouter mode")
    mode.add_argument("--render-only", action="store_true", help="Recover a verified battle without replaying it")
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--capabilities", type=Path)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--context", type=Path, help="Prepare plans only using an exported runner context")
    args = parser.parse_args()
    if args.context and args.render_only:
        parser.error("--context cannot be combined with --render-only")
    if not -(2**31) <= args.seed < 2**31:
        parser.error("Seed must be a signed 32-bit integer")
    if args.models and not all((args.approval, args.capabilities, args.ledger)):
        parser.error("--models requires --approval, --capabilities and --ledger")
    try:
        print(pipeline(args))
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, IndexError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
