import json
import unittest
from pathlib import Path

from harness.prompt import build_plan_prompt
from harness.scenario import load_scenario


class PromptTests(unittest.TestCase):
    def setUp(self):
        self.scenario = load_scenario(Path(__file__).with_name("fixtures") / "scenario-v1.json")

    def test_each_side_gets_the_full_scenario_and_supplied_rules(self):
        for side in ("axis", "allies"):
            with self.subTest(side=side):
                prompt = build_plan_prompt(
                    self.scenario, side, rules="Include an orders field.", capabilities="Zones: north and south."
                )
                intro, scenario_json = prompt.split("Scenario and starting positions for both sides\n")
                self.assertIn(f"plan for the {side} side", intro)
                self.assertIn("single JSON object", intro)
                self.assertIn("Include an orders field.", intro)
                self.assertIn("Zones: north and south.", intro)
                scenario = json.loads(scenario_json)
                self.assertEqual(scenario["map_id"], self.scenario.map_id)
                self.assertEqual(scenario["scenario_id"], self.scenario.scenario_id)
                self.assertEqual(scenario["time_limit_s"], self.scenario.time_limit_s)
                self.assertEqual(scenario["historical_context"], self.scenario.historical_context)
                self.assertEqual(scenario["axis"]["units"][0]["start_zone"], "zone:north_woods")
                self.assertEqual(scenario["allies"]["units"][0]["start_zone"], "zone:south_fields")

    def test_rejects_invalid_side(self):
        with self.assertRaisesRegex(ValueError, "Planning side"):
            build_plan_prompt(self.scenario, "neutral", rules="Rules", capabilities="Capabilities")

    def test_requires_rules_and_capabilities(self):
        for rules, capabilities in ((" ", "Capabilities"), ("Rules", " ")):
            with self.subTest(rules=rules, capabilities=capabilities):
                with self.assertRaisesRegex(ValueError, "must both be provided"):
                    build_plan_prompt(self.scenario, "axis", rules=rules, capabilities=capabilities)
