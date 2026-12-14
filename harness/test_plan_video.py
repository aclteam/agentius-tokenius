import json
import os
import subprocess
import unittest
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from harness import plan_video as pv
from harness.selection import approve_scenario


class PlanVideoTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        scenario = pv.load_scenario(pv.SCENARIO)
        context = {"scenario": scenario.scenario_id, "time_limit_s": scenario.time_limit_s,
                   "map": {"width": 80, "height": 64}, "sides": ["germany", "usa"],
                   "unit_types": {}, "units": []}
        self.pair = {}
        for side, army in (("axis", scenario.axis), ("allies", scenario.allies)):
            ids = []
            for group in army.units:
                context["unit_types"][group.unit_id] = {}
                for i in range(group.count):
                    uid = f"u{len(context['units'])}"
                    ids.append(uid)
                    context["units"].append({"id": uid, "type": group.unit_id, "side": army.faction_id})
            self.pair[side] = {"protocol": "atl-plan/0", "side": army.faction_id,
                               "squads": [{"id": "team", "units": ids[:2], "orders": [{"kind": "hunt"}]}]}
        self.args = SimpleNamespace(out=self.root / "output", seed=5, context=self.root / "context.json",
                                    models=None, plans=self.root / "pair.json", runner="runner",
                                    renderer="renderer", render_only=False)
        pv._write_json(self.args.context, context)
        pv._write_json(self.args.plans, self.pair)

    def test_saved_pair(self):
        with patch.object(pv, "OpenRouterClient") as client:
            self.assertEqual(pv._read_json(pv.pipeline(self.args)), self.pair)
            client.assert_not_called()
        with self.assertRaises(FileExistsError):
            pv.pipeline(self.args)

    def test_wrong_side_is_not_published(self):
        self.pair["axis"]["side"] = "usa"
        pv._write_json(self.args.plans, self.pair)
        with self.assertRaisesRegex(ValueError, "Wrong faction"):
            pv.pipeline(self.args)
        self.assertFalse((self.args.out / "plans.json").exists())

    def test_generation_then_battle_then_video(self):
        args = self.args
        context = pv._read_json(args.context)
        args.context = args.plans = None
        args.models = ["Gemini 3.1 Flash Lite", "GPT-4.1 Mini"]
        args.approval = self.root / "approval.json"
        args.capabilities = self.root / "capabilities.txt"
        args.capabilities.write_text("Fixture capabilities")
        args.ledger = self.root / "ledger"
        args.ledger.write_bytes(b"fixture")
        approval = approve_scenario(pv.load_scenario(pv.SCENARIO), reviewer="unit-test")
        pv._write_json(args.approval, asdict(approval))
        with (patch.dict(os.environ, {"CI": ""}), patch.object(pv.shutil, "which", return_value="tool"),
              patch.object(pv, "image_id", side_effect=lambda ref: ref),
              patch.object(pv, "runner_context", return_value=context),
              patch.object(pv, "OpenRouterClient") as client,
              patch.object(pv, "run_battle_job") as battle,
              patch.object(pv, "render") as render):
            client.return_value.complete.side_effect = [
                SimpleNamespace(text=json.dumps(plan), model_id=name)
                for name, plan in zip(args.models, self.pair.values())]
            pv.pipeline(args)
            self.assertEqual(client.return_value.complete.call_count, 2)
            self.assertEqual(battle.call_args.args[1], self.pair)
            render.assert_called_once_with(args.out, "renderer")

    def test_bad_release_fails_before_battle(self):
        with patch.object(pv, "output", return_value="other"):
            with self.assertRaisesRegex(ValueError, "atl-release"):
                pv.runner_context("image", pv.load_scenario(pv.SCENARIO))

    def test_failed_decode_does_not_publish(self):
        directory = self.root
        (directory / "battle").mkdir()
        pv._write_json(directory / "battle/request.json", {})
        result = {"runner": {"engine_commit": pv.RELEASE}, "winner": "germany"}
        def invoke(command, **kwargs):
            if command[0] == "sh":
                Path(command[-1]).write_bytes(b"test")
            else:
                raise subprocess.CalledProcessError(1, command)
        probe = {"streams": [{"codec_name": "h264", "width": 640, "height": 360}],
                 "format": {"duration": "5"}}
        with (patch.object(pv, "_verified_result", return_value=result),
              patch.object(pv, "output", return_value=json.dumps(probe)),
              patch.object(pv.subprocess, "run", side_effect=invoke)):
            with self.assertRaises(subprocess.CalledProcessError):
                pv.render(directory, "image")
        self.assertFalse((directory / "fight.mp4").exists())
