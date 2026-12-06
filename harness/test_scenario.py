import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from harness.scenario import Army, ScenarioError, UnitGroup, load_scenario


FIXTURE = Path(__file__).with_name("fixtures") / "scenario-v1.json"


class ScenarioTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "scenario.json"
        self.data = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def assert_invalid(self, message):
        self.path.write_text(json.dumps(self.data), encoding="utf-8")
        with self.assertRaises(ScenarioError) as error:
            load_scenario(self.path)
        self.assertEqual(str(error.exception), f"{self.path}: {message}")

    def test_loads_version_one_fixture(self):
        scenario = load_scenario(str(FIXTURE))
        self.assertEqual(scenario.scenario_id, "normandy-training-fixture")
        self.assertEqual(scenario.map_id, "normandy-training-map")
        self.assertEqual(scenario.time_limit_s, 900)
        self.assertEqual(scenario.historical_context, self.data["historical_context"])
        self.assertEqual(scenario.axis, Army("germany", (UnitGroup("grenadier_squad", 2, "zone:north_woods"),)))
        self.assertEqual(scenario.allies, Army("usa", (UnitGroup("rifle_squad", 2, "zone:south_fields"),)))

    def test_rejects_malformed_json(self):
        self.path.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(ScenarioError, "Expecting property name"):
            load_scenario(self.path)

    def test_rejects_duplicate_fields(self):
        self.path.write_text('{"version": 1, "version": 1}', encoding="utf-8")
        with self.assertRaisesRegex(ScenarioError, "Duplicate JSON field: version"):
            load_scenario(self.path)

    def test_rejects_missing_field(self):
        del self.data["map_id"]
        self.assert_invalid("scenario is missing: map_id")

    def test_rejects_unexpected_army(self):
        self.data["armies"]["neutral"] = {}
        self.assert_invalid("armies has unknown fields: neutral")

    def test_rejects_unsupported_versions(self):
        for version in (2, True, "1"):
            with self.subTest(version=version):
                self.data["version"] = version
                self.assert_invalid("Expected scenario version 1")

    def test_rejects_invalid_unit_counts(self):
        for count in (0, -1, 1.5, True, "2"):
            with self.subTest(count=count):
                self.data["armies"]["axis"]["units"][0]["count"] = count
                self.assert_invalid("armies.axis.units[0].count must be a positive integer")
