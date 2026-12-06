import hashlib
import json
import unittest
from importlib import import_module
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from unittest.mock import patch

from harness.battle_job import _plan_digest, run_battle_job
from harness.battle_media import prepare_media, stage_replay
from harness.scenario import parse_scenario


_write_telemetry = import_module("engine.runner.telemetry").write_telemetry


class BattleJobTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.job = self.root / "job"
        self.scenario = parse_scenario({
            "version": 1, "id": "fixture", "map_id": "fixture-map", "time_limit_s": 2,
            "historical_context": "Simulated match",
            "armies": {side: {"faction_id": faction, "units": [
                {"unit_id": "test_unit", "count": 1, "start_zone": side}
            ]} for side, faction in (("axis", "germany"), ("allies", "usa"))},
        })
        self.context = {"scenario": "Fixture map display name", "map": {"width": 40, "height": 40}, "time_limit_s": 2,
                        "sides": ["germany", "usa"], "unit_types": {"test_unit": {}},
                        "units": [{"id": faction, "side": faction, "type": "test_unit"}
                                  for faction in ("germany", "usa")]}
        self.plans = {side: {"protocol": "atl-plan/0", "side": faction,
                             "squads": [{"id": "team", "units": [faction], "orders": [{"kind": "hunt"}]}]}
                      for side, faction in (("axis", "germany"), ("allies", "usa"))}

    def invoke(self):
        return run_battle_job(self.scenario, self.plans, seed=19, output=self.job, engine=self.root, fight="fight-id")

    def runner(self, argv, **options):
        if "--print-scenario" in argv:
            return CompletedProcess(argv, 0, json.dumps(self.context), "")
        context_path = Path(argv[argv.index("--expected-context") + 1])
        self.assertEqual(json.loads(context_path.read_text(encoding="utf-8")), self.context)
        artifacts = Path(argv[argv.index("--out") + 1])
        artifacts.mkdir()
        sides = {}
        for path in map(Path, argv[-2:]):
            plan = json.loads(path.read_text(encoding="utf-8"))
            side = plan["side"]
            sides[side] = {"start_value": 10, "remaining_value": 10, "remaining_permille": 1000,
                           "remaining_pct": 100, "plan_file": f"inputs/{side}.json", "plan_sha256": _plan_digest(plan)}
        for name in ("map.oramap", "replay.orarep"):
            (artifacts / name).write_bytes(name.encode())
        result = {"schema": "atl-result/0", "winner": None, "draw": True, "reason": "time_limit_draw",
                  "duration": {"ticks": 50, "time_limit_ticks": 50, "seconds": 2}, "sides": sides,
                  "seed": 19, "sync_hash": 1,
                  "map": {"base": "fixture-map", "uid": "uid", "file": "map.oramap",
                          "sha256": hashlib.sha256(b"map.oramap").hexdigest()},
                  "replay": {"file": "replay.orarep", "final_tick": 50,
                             "sha256": hashlib.sha256(b"replay.orarep").hexdigest()},
                  "runner": {"mode": "host", "image_digest": None, "image_ref": None, "platform": "test",
                             "engine_commit": "fixture", "wall_seconds": 0}}
        (artifacts / "result.json").write_text(json.dumps(result), encoding="utf-8")
        lines = [f"Lua debug: [ATL_EVENT]\t0\tarmy_value\t{side}\t10" for side in sides]
        lines += ["Lua debug: [ATL_EVENT]\t20\tsquad_strength\tgermany\tteam\t750",
                  "Lua debug: [ATL_EVENT]\t21\tzone_control\tgermany\tbridge\t4\tcontested"]
        _write_telemetry(lines, result, artifacts)
        return CompletedProcess(argv, 0)

    def test_completed_battle_is_not_executed_twice_and_requires_intact_artifacts(self):
        with patch("harness.battle_job.subprocess.run", side_effect=self.runner) as run:
            self.assertEqual(self.invoke(), self.invoke())
            self.assertEqual(run.call_count, 2)
            (self.job / "artifacts" / "replay.orarep").write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "failed verification"):
                self.invoke()
            self.assertEqual(run.call_count, 2)

    def test_roster_mismatch_stops_before_reserving_or_running_battle(self):
        self.context["units"].pop()
        with patch("harness.battle_job.subprocess.run", side_effect=self.runner) as run:
            with self.assertRaisesRegex(ValueError, "does not match"):
                self.invoke()
            run.assert_called_once()
        self.assertFalse(self.job.exists())

    def test_failed_execution_is_reserved_for_manual_reconciliation(self):
        outcomes = [CompletedProcess([], 0, json.dumps(self.context), ""), CompletedProcess([], 1)]
        with patch("harness.battle_job.subprocess.run", side_effect=outcomes) as run:
            with self.assertRaisesRegex(ValueError, "Runner exited"):
                self.invoke()
            with self.assertRaisesRegex(ValueError, "reconcile"):
                self.invoke()
            self.assertEqual(run.call_count, 2)
        self.assertTrue((self.job / "request.json").is_file())

    def test_media_resumes_from_existing_battle_and_stages_website_payload(self):
        with patch("harness.battle_job.subprocess.run", side_effect=self.runner):
            self.invoke()
        events = json.loads((self.job / "artifacts" / "events.json").read_text(encoding="utf-8"))
        self.assertEqual(events["events"][-1]["control"], "contested")

        def docker(argv, **options):
            mount = argv[argv.index("--mount") + 1]
            staging = Path(mount.removeprefix("type=bind,source=").removesuffix(",target=/video"))
            if "--entrypoint" in argv:
                self.assertIn("ass=/video/overlay.ass", argv)
                (staging / "final.mp4").write_bytes(b"overlayed video")
            else:
                (staging / "replay.mp4").write_bytes(b"captured video")

        with patch("harness.battle_media.subprocess.run", side_effect=docker) as run:
            video = prepare_media(self.job, image="atl-render", model_names={"germany": "One", "usa": "Two"})
            self.assertEqual(video.read_bytes(), b"overlayed video")
            self.assertEqual(run.call_count, 2)
        url = "https://private.example/replays/fight-id.mp4?signature=fixture"
        with patch("harness.battle_media.upload_replay") as upload:
            payload = json.loads(stage_replay(self.job, url).read_text(encoding="utf-8"))
            upload.assert_called_once_with(video, url)
        self.assertEqual(payload, {"fight": "fight-id", "phase": "battle", "winner": "draw",
                                   "axis_remaining": 100, "allies_remaining": 100, "duration_s": 2,
                                   "replay_key": "replays/fight-id.mp4"})
