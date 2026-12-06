"""Run an ATL battle job from a saved claim or a scenario and plan pair."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import asdict
from importlib import import_module
from pathlib import Path

from .planning import validate_plan_context
from .scenario import Scenario, load_scenario, parse_scenario


_protocol = import_module("engine.plan-protocol.atlplan.jsonschema_lite")
_validator = import_module("engine.plan-protocol.atlplan.validate")
_plan_digest = import_module("engine.plan-protocol.atlplan.compile").plan_digest
_RUNNER = Path(__file__).resolve().parents[1] / "engine" / "runner" / "run_battle.py"


def _read_json(path: Path):
    return _protocol.loads_strict(path.read_text(encoding="utf-8-sig"))


def _write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _verified_result(artifacts: Path, request: dict) -> dict:
    result = _read_json(artifacts / "result.json")
    errors = _protocol.validate(result, _read_json(_RUNNER.with_name("result.schema.json")))
    if errors:
        raise ValueError(f"Runner returned an invalid result: {errors[0]}")
    if (result["seed"] != request["seed"] or result["map"]["base"] != request["map"]
            or result["duration"]["time_limit_ticks"] != request["time_limit_s"] * 25
            or set(result["sides"]) != set(request["plan_hashes"]) or result["draw"] != (result["winner"] is None)
            or (result["winner"] is not None and result["winner"] not in result["sides"])):
        raise ValueError("Runner result does not match the recorded battle request")
    for side, digest in request["plan_hashes"].items():
        if result["sides"][side]["plan_sha256"] != digest:
            raise ValueError(f"Runner did not execute the recorded {side} plan")
    for key, filename in (("map", "map.oramap"), ("replay", "replay.orarep")):
        file = artifacts / filename
        with file.open("rb") as stream:
            if result[key]["file"] != filename or not file.stat().st_size or (
                hashlib.file_digest(stream, "sha256").hexdigest() != result[key]["sha256"]
            ):
                raise ValueError(f"Runner artifact failed verification: {filename}")
    return result


def run_battle_job(scenario: Scenario, plans: dict, *, seed: int, output: Path,
                   image: str | None = None, engine: Path | None = None, fight: str | None = None) -> dict:
    """Run once and retain the official inputs, output, and logs in a single directory."""
    if (image is None) == (engine is None):
        raise ValueError("Provide exactly one runner image or engine checkout")
    if type(seed) is not int or not -2**31 <= seed < 2**31:
        raise ValueError("Seed must be a signed 32-bit integer")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", scenario.map_id):
        raise ValueError("Scenario map ID must be a runner map directory name")
    factions = {"axis": scenario.axis.faction_id, "allies": scenario.allies.faction_id}
    if not isinstance(plans, dict) or set(plans) != set(factions) or any(
        not isinstance(plans[side], dict) or plans[side].get("side") != faction
        for side, faction in factions.items()
    ):
        raise ValueError("Expected both plans with the approved faction IDs")

    output = output.resolve()
    manifest = output / "request.json"
    artifacts = output / "artifacts"
    request = {
        "fight": fight, "scenario": asdict(scenario), "map": scenario.map_id,
        "time_limit_s": scenario.time_limit_s, "seed": seed, "image": image,
        "engine": str(engine.resolve()) if engine is not None else None,
        "sides": factions, "plan_hashes": {faction: _plan_digest(plans[side]) for side, faction in factions.items()},
    }
    # Use the same JSON representation for incoming requests and persisted manifests.
    request = json.loads(json.dumps(request))
    if output.exists():
        if manifest.is_file() and _read_json(manifest) == request and (artifacts / "result.json").is_file():
            return _verified_result(artifacts, request)
        raise ValueError(f"Battle directory already exists; reconcile its state before retrying: {output}")

    command = [sys.executable, "-I", str(_RUNNER), "--map", scenario.map_id,
               "--time-limit", str(scenario.time_limit_s)]
    if image is not None:
        inspected = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", "--", image],
                                   check=True, capture_output=True, text=True, timeout=30)
        image_id = inspected.stdout.strip()
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id):
            raise ValueError("Docker did not return a runner image ID")
        command += ["--image", image_id]
    else:
        command += ["--engine", request["engine"]]
    preflight = subprocess.run([*command, "--print-scenario"], capture_output=True, text=True, timeout=120)
    if preflight.returncode:
        raise ValueError(f"Runner scenario check failed: {preflight.stderr.strip() or preflight.stdout.strip()}")
    context = _protocol.loads_strict(preflight.stdout)
    # The runner labels this field with the map's display name. Keep its raw
    # context for the launch check and use the approved ID in the harness check.
    validate_plan_context(scenario, {**context, "scenario": scenario.scenario_id})
    for side, plan in plans.items():
        report = _validator.validate_plan(plan, context)
        if not report.ok:
            raise ValueError(f"Invalid {side} plan: " + " | ".join(str(issue) for issue in report.errors))

    # The exclusive directory is the execution reservation. A failed or interrupted run stays reserved.
    output.mkdir(parents=True)
    _write_json(manifest, request)
    context_path = output / "context.json"
    _write_json(context_path, context)
    paths = [output / "axis.json", output / "allies.json"]
    for side, path in zip(("axis", "allies"), paths):
        _write_json(path, plans[side])
    with (output / "runner.log").open("wb") as log:
        completed = subprocess.run([*command, "--expected-context", str(context_path), "--seed", str(seed),
                                    "--out", str(artifacts), *map(str, paths)],
                                   stdout=log, stderr=subprocess.STDOUT)
    if completed.returncode:
        raise ValueError(f"Runner exited with code {completed.returncode}. See {output / 'runner.log'}")
    return _verified_result(artifacts, request)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--claim", type=Path, help="Saved version 1 website battle claim")
    inputs.add_argument("--scenario", type=Path, help="Approved scenario JSON for an isolated run")
    parser.add_argument("--plans", type=Path, help="Plan pair JSON, required with --scenario")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    runtime = parser.add_mutually_exclusive_group(required=True)
    runtime.add_argument("--image")
    runtime.add_argument("--engine", type=Path)
    args = parser.parse_args()
    if bool(args.scenario) != bool(args.plans):
        parser.error("Provide --scenario and --plans together, or provide --claim")
    try:
        fight = None
        if args.claim:
            claim = _read_json(args.claim)
            if claim["version"] != 1 or claim["phase"] != "battle" or not isinstance(claim["id"], str):
                raise ValueError("Expected a version 1 website battle claim")
            fight = claim["id"]
            scenario = parse_scenario(_protocol.loads_strict(claim["scenario"]))
            plans = {side: _protocol.loads_strict(claim[side]) for side in ("axis", "allies")}
        else:
            scenario, plans = load_scenario(args.scenario), _read_json(args.plans)
        result = run_battle_job(scenario, plans, seed=args.seed, output=args.out,
                                image=args.image, engine=args.engine, fight=fight)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
