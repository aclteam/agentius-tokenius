import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock

from harness.failure import InvalidPlanError
from harness.planning import generate_plans
from harness.scenario import load_scenario
from harness.selection import approve_scenario, propose_scenario


class PlanningTests(unittest.TestCase):
    def setUp(self):
        fixture = Path(__file__).with_name("fixtures") / "scenario-v1.json"
        self.scenario = load_scenario(fixture)
        self.armies = json.loads(fixture.read_text(encoding="utf-8"))["armies"]
        self.output = Path(self.enterContext(TemporaryDirectory())) / "plans.json"
        self.client = Mock()
        self.notify = Mock()
        self.context = {
            "scenario": self.scenario.scenario_id,
            "map": {"width": 80, "height": 80},
            "sides": ["germany", "usa"],
            "unit_types": {"grenadier_squad": {}, "rifle_squad": {}},
            "units": [
                {"id": f"{side}{index}", "type": unit, "side": side}
                for side, unit in (("germany", "grenadier_squad"), ("usa", "rifle_squad"))
                for index in range(2)
            ],
        }

    def completion(self, side):
        return SimpleNamespace(model_id="vendor/model", text=json.dumps({
            "protocol": "atl-plan/0", "side": side,
            "squads": [{"id": "group", "units": [f"{side}0", f"{side}1"], "orders": [{"kind": "hunt"}]}],
        }))

    def run_planning(self, scenario=None):
        generate_plans(
            self.client, scenario or self.scenario, approval=approve_scenario(self.scenario, reviewer="Reviewer"),
            context=self.context, models={"axis": "Axis", "allies": "Allies"}, capabilities="Training map",
            output=self.output, notify=self.notify,
        )

    def test_approved_match_publishes_both_validated_plans(self):
        self.client.complete.side_effect = [self.completion("germany"), self.completion("usa")]
        self.run_planning()
        result = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual({side: plan["side"] for side, plan in result.items()}, {"axis": "germany", "allies": "usa"})
        self.assertEqual([call.args[0] for call in self.client.complete.call_args_list], ["Axis", "Allies"])
        self.notify.assert_not_called()

    def test_rejected_second_plan_notifies_once_and_preserves_previous_output(self):
        self.output.write_text("previous", encoding="utf-8")
        self.client.complete.side_effect = [self.completion("germany"), self.completion("germany")]
        with self.assertRaises(InvalidPlanError) as error:
            self.run_planning()
        self.notify.assert_called_once_with(error.exception.notice)
        self.assertEqual(error.exception.notice.side, "allies")
        self.assertEqual(self.client.complete.call_count, 2)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "previous")

    def test_changed_map_requires_fresh_approval(self):
        with self.assertRaisesRegex(ValueError, "human approval"):
            self.run_planning(replace(self.scenario, map_id="different"))
        self.client.complete.assert_not_called()

    def propose(self):
        self.client.complete.return_value = SimpleNamespace(text=json.dumps(self.armies))
        return propose_scenario(
            self.client, "Evaluator", self.scenario,
            catalog={"germany": {"grenadier_squad": 10}, "usa": {"rifle_squad": 10}},
            zones={"axis": ["zone:north_woods"], "allies": ["zone:south_fields"]}, points_budget=30,
        )

    def test_evaluator_returns_a_balanced_proposal(self):
        self.assertEqual(self.propose(), self.scenario)
        self.client.complete.assert_called_once()

    def test_evaluator_rejects_a_point_mismatch(self):
        self.armies["allies"]["units"][0]["count"] = 1
        with self.assertRaisesRegex(ValueError, "allowed point difference"):
            self.propose()
