import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from harness.capabilities import CapabilitiesError, build_capabilities
from harness.prompt import build_plan_prompt
from harness.scenario import load_scenario


class CapabilitiesTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        self.actors = directory / "actors.yaml"
        self.weapons = directory / "weapons.yaml"
        self.map_yaml = directory / "map.yaml"
        self.actors.write_text(
            "grenadier_squad:\n\tHealth:\n\t\tHP: 120\n\tArmor:\n\t\tType: Light\n"
            "\tMobile:\n\t\tSpeed: 50\n\tArmament@primary:\n\t\tWeapon: TestRifle\n",
            encoding="utf-8",
        )
        self.weapons.write_text(
            "testrifle:\n    Range: 4c0\n    Warhead@1Dam: SpreadDamage\n"
            "        Damage: 25\n        Versus:\n            Light: 75 # percentage\n",
            encoding="utf-8",
        )
        self.map_yaml.write_text(
            "Title: Training map\nBounds: 1,1,80,80\nActors:\n"
            "    North: waypoint\n        Location: 12, 8\n"
            "    South: waypoint\n        Location: 12, 72\n",
            encoding="utf-8-sig",
        )

    def build(self, *, unit="grenadier_squad", marker="North"):
        return build_capabilities(
            self.actors, self.weapons, self.map_yaml, unit_ids=[unit], zones={"zone:north_woods": marker}
        )

    def test_capabilities_feed_the_prompt(self):
        scenario = load_scenario(Path(__file__).with_name("fixtures") / "scenario-v1.json")
        output = build_plan_prompt(scenario, "axis", rules="Return an orders object.", capabilities=self.build())
        for expected in ("Bounds=1,1,80,80", "zone:north_woods: 12, 8", "HP=120", "Type=Light",
                         "Speed=50", "Range=4c0", "Damage=25", "Versus [Light=75]"):
            with self.subTest(expected=expected):
                self.assertIn(expected, output)

    def test_rejects_missing_asset_references(self):
        with self.assertRaisesRegex(CapabilitiesError, "Unknown unit"):
            self.build(unit="unknown")
        with self.assertRaisesRegex(CapabilitiesError, "Unknown map actor"):
            self.build(marker="unknown")
        self.weapons.write_text("", encoding="utf-8")
        with self.assertRaisesRegex(CapabilitiesError, "Unknown weapon"):
            self.build()

    def test_rejects_unresolved_actor_rules(self):
        self.actors.write_text("grenadier_squad:\n    Inherits: ^Soldier\n", encoding="utf-8")
        with self.assertRaisesRegex(CapabilitiesError, "resolved OpenRA rules"):
            self.build()

    def test_cli_prints_capabilities(self):
        result = subprocess.run(
            [sys.executable, "-m", "harness.capabilities", "--actors", str(self.actors), "--weapons",
             str(self.weapons), "--map", str(self.map_yaml), "--unit", "grenadier_squad", "--zone",
             "zone:south_fields=South", "--zone", "zone:north_woods=North"],
            check=True, capture_output=True, text=True,
        )
        self.assertIn("zone:south_fields: 12, 72", result.stdout)
        self.assertLess(result.stdout.index("zone:north_woods"), result.stdout.index("zone:south_fields"))
