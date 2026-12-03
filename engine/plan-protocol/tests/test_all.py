import copy
import glob
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from atlplan import jsonschema_lite as js  # noqa: E402
from atlplan.compile import CompileError, compile_plan, lua_str, plan_digest  # noqa: E402
from atlplan.lualint import lint_source  # noqa: E402
from atlplan.validate import load_json_file, validate_plan  # noqa: E402
import luatable  # noqa: E402

SCN = load_json_file(os.path.join(ROOT, "examples", "scenario.json"))
PLAN_FILES = sorted(glob.glob(os.path.join(ROOT, "examples", "plans", "*.json")))
GOLDEN = os.path.join(ROOT, "examples", "golden")


def plan(i=1):
    return load_json_file(PLAN_FILES[i])


def codes(rep, sev=None):
    return sorted(set(i.code for i in rep.issues if sev is None or i.severity == sev))


class SchemaLite(unittest.TestCase):
    def test_basic(self):
        s = {"type": "object", "required": ["a"], "additionalProperties": False,
             "properties": {"a": {"type": "integer", "minimum": 1}}}
        self.assertEqual(js.validate({"a": 2}, s), [])
        self.assertTrue(js.validate({"a": 0}, s))
        self.assertTrue(js.validate({"a": True}, s))     # bool is not an integer
        self.assertTrue(js.validate({"a": 1.5}, s))
        self.assertTrue(js.validate({"a": 1, "b": 2}, s))
        self.assertTrue(js.validate({}, s))

    def test_unknown_keyword_rejected(self):
        with self.assertRaises(js.SchemaError):
            js.validate(1, {"multipleOf": 2})

    def test_strict_loader(self):
        with self.assertRaises(ValueError):
            js.loads_strict('{"a":1,"a":2}')
        with self.assertRaises(ValueError):
            js.loads_strict('{"a":NaN}')

    def test_oneof_reports_candidate_branch_only(self):
        rep = validate_plan({"protocol": "atl-plan/0", "side": "germany",
                             "squads": [{"id": "a", "units": ["GRifle1"], "orders": [{"kind": "move"}]}]}, SCN)
        msgs = [str(i) for i in rep.errors]
        self.assertEqual(len(msgs), 1, msgs)
        self.assertIn("missing required property 'to'", msgs[0])


class Examples(unittest.TestCase):
    def test_examples_valid_strict(self):
        self.assertGreaterEqual(len(PLAN_FILES), 3)
        for f in PLAN_FILES:
            rep = validate_plan(load_json_file(f), SCN)
            self.assertEqual([str(i) for i in rep.issues], [], f)

    def test_examples_cover_every_feature(self):
        kinds, conds, acts, stances, extras = set(), set(), set(), set(), set()
        for f in PLAN_FILES:
            p = load_json_file(f)
            if "retreat_to" in p: extras.add("retreat_to")
            if "waypoints" in p: extras.add("waypoints")
            for sq in p["squads"]:
                if "start_delay_s" in sq: extras.add("start_delay_s")
                if "stance" in sq: stances.add(sq["stance"])
                for o in sq["orders"]:
                    kinds.add(o["kind"])
                    if "duration_s" in o: extras.add("duration_s")
                    if "stance" in o: extras.add("order_stance")
                for t in sq.get("triggers", []):
                    conds.update(t["when"].keys())
                    acts.add(t["do"]["kind"])
                    if "to" not in t["do"]: extras.add("action_default_target")
                    if "enemy_spotted" in t["when"] and "near" not in t["when"]["enemy_spotted"]: extras.add("spotted_self")
        self.assertEqual(kinds, {"move", "attack_move", "hunt", "hold"})
        self.assertEqual(conds, {"strength_below", "time_after_s", "enemy_spotted", "area_taken", "squad_destroyed"})
        self.assertEqual(acts, {"move", "attack_move", "hunt", "hold"})
        self.assertEqual(stances, {"hold_fire", "return_fire", "defend", "attack_anything"})
        self.assertTrue({"retreat_to", "waypoints", "start_delay_s", "duration_s", "order_stance",
                         "action_default_target", "spotted_self"} <= extras, extras)

    def test_no_scenario_warns(self):
        rep = validate_plan(plan(1))
        self.assertTrue(rep.ok)
        self.assertIn("NO-SCENARIO", codes(rep, "warning"))


class Semantics(unittest.TestCase):
    def mut(self, fn, scn=None):
        p = copy.deepcopy(plan(1))
        fn(p)
        return validate_plan(p, SCN if scn is None else scn)

    def test_unknown_unit(self):
        rep = self.mut(lambda p: p["squads"][0]["units"].append("Nope1"))
        self.assertIn("UNKNOWN-UNIT", codes(rep, "error"))

    def test_wrong_side(self):
        rep = self.mut(lambda p: p["squads"][0]["units"].append("URifle1"))
        self.assertIn("WRONG-SIDE", codes(rep, "error"))

    def test_unit_in_two_squads(self):
        rep = self.mut(lambda p: p["squads"][1]["units"].append("GMed1"))
        self.assertIn("DUP-UNIT", codes(rep, "error"))

    def test_dup_squad_and_trigger(self):
        def f(p):
            p["squads"][1]["id"] = "armour"
            p["squads"][0]["triggers"].append(copy.deepcopy(p["squads"][0]["triggers"][0]))
        rep = self.mut(f)
        self.assertTrue({"DUP-SQUAD", "DUP-TRIGGER"} <= set(codes(rep, "error")))

    def test_unknown_waypoint_everywhere(self):
        def f(p):
            p["squads"][0]["orders"][0]["to"] = "Nowhere"
            p["squads"][0]["triggers"][0]["do"]["to"] = "Nowhere2"
            p["retreat_to"] = "Nowhere3"
            p["squads"][0]["triggers"].append({"id": "t2", "when": {"enemy_spotted": {"radius": 3, "near": "N4"}}, "do": {"kind": "hunt"}})
            p["squads"][0]["triggers"].append({"id": "t3", "when": {"area_taken": {"at": "N5", "radius": 3}}, "do": {"kind": "hunt"}})
        rep = self.mut(f)
        bad = [i for i in rep.errors if i.code == "UNKNOWN-WAYPOINT"]
        self.assertEqual(len(bad), 5, [str(i) for i in rep.errors])

    def test_off_map(self):
        rep = self.mut(lambda p: p["waypoints"].update({"Far": {"x": 80, "y": 5}}))
        self.assertIn("OFF-MAP", codes(rep, "error"))
        rep = self.mut(lambda p: p["waypoints"].update({"Edge": {"x": 79, "y": 79}}))
        self.assertNotIn("OFF-MAP", codes(rep))

    def test_waypoint_collides_with_scenario_point(self):
        rep = self.mut(lambda p: p["waypoints"].update({"Bridge": {"x": 1, "y": 1}}))
        self.assertIn("DUP-WAYPOINT", codes(rep, "error"))

    def test_bad_squad_ref(self):
        def f(p):
            p["squads"][0]["triggers"].append({"id": "x", "when": {"squad_destroyed": "ghost"}, "do": {"kind": "hunt"}})
            p["squads"][0]["triggers"].append({"id": "y", "when": {"squad_destroyed": "armour"}, "do": {"kind": "hunt"}})
        rep = self.mut(f)
        self.assertEqual(len([i for i in rep.errors if i.code == "BAD-SQUAD-REF"]), 2)

    def test_no_target(self):
        def f(p):
            del p["retreat_to"]
        rep = self.mut(f)
        self.assertIn("NO-TARGET", codes(rep, "error"))

    def test_wrong_scenario_side(self):
        rep = self.mut(lambda p: p.update({"side": "japan"}))
        self.assertIn("UNKNOWN-SIDE", codes(rep, "error"))

    def test_immobile(self):
        scn = copy.deepcopy(SCN)
        scn["unit_types"]["howitzer"]["mobile"] = False
        p = copy.deepcopy(plan(1))
        p["squads"][2]["units"] = ["GHow1"]
        rep = validate_plan(p, scn)
        self.assertIn("IMMOBILE", codes(rep, "error"))
        p["squads"][2]["units"] = ["GHow1", "GMg1"]
        rep = validate_plan(p, scn)
        self.assertIn("PARTLY-IMMOBILE", codes(rep, "warning"))

    def test_warnings(self):
        def f(p):
            p["squads"][0]["orders"].insert(0, {"kind": "hunt"})
            p["squads"][1]["start_delay_s"] = 900
            p["squads"][0]["units"].remove("GHeavy1")
            p["waypoints"]["Unused"] = {"x": 2, "y": 2}
            p["squads"][0]["triggers"].append({"id": "late", "when": {"time_after_s": 5000}, "do": {"kind": "hunt"}})
        rep = self.mut(f)
        self.assertTrue(rep.ok, [str(i) for i in rep.errors])
        self.assertTrue({"UNREACHABLE-ORDER", "NEVER-STARTS", "UNASSIGNED-UNIT", "UNUSED-WAYPOINT", "NEVER-FIRES"} <= set(codes(rep, "warning")), codes(rep))

    def test_schema_errors(self):
        cases = [
            lambda p: p.update({"protocol": "atl-plan/1"}),
            lambda p: p.update({"extra": 1}),
            lambda p: p["squads"].clear(),
            lambda p: p["squads"][0].update({"orders": []}),
            lambda p: p["squads"][0]["orders"].append({"kind": "charge", "to": "Bridge"}),
            lambda p: p["squads"][0]["orders"].append({"kind": "hunt", "to": "Bridge"}),
            lambda p: p["squads"][0]["orders"].append({"kind": "hold", "duration_s": 0}),
            lambda p: p["squads"][0].update({"stance": "berserk"}),
            lambda p: p["squads"][0].update({"id": "has space"}),
            lambda p: p["squads"][0].update({"start_delay_s": -1}),
            lambda p: p["squads"][0].update({"start_delay_s": 1.5}),
            lambda p: p["squads"][0]["triggers"][0].update({"when": {"strength_below": 1.5}}),
            lambda p: p["squads"][0]["triggers"][0].update({"when": {"strength_below": 0}}),
            lambda p: p["squads"][0]["triggers"][0].update({"when": {"strength_below": 0.3, "time_after_s": 5}}),
            lambda p: p["squads"][0]["triggers"][0].update({"when": {}}),
            lambda p: p["squads"][0]["triggers"][0].update({"when": {"enemy_spotted": {}}}),
            lambda p: p["squads"][0]["triggers"][0].pop("do"),
            lambda p: p["waypoints"].update({"bad name": {"x": 1, "y": 1}}),
            lambda p: p["waypoints"].update({"A": {"x": -1, "y": 1}}),
            lambda p: p["squads"][0].update({"units": ["GMed1", "GMed1"]}),
        ]
        for i, f in enumerate(cases):
            p = copy.deepcopy(plan(1))
            f(p)
            rep = validate_plan(p, SCN)
            self.assertIn("SCHEMA", codes(rep, "error"), "case %d should fail schema" % i)

    def test_every_dist_invalid_file_fails(self):
        for f in sorted(glob.glob(os.path.join(ROOT, "examples", "invalid", "*.json"))):
            rep = validate_plan(load_json_file(f), SCN)
            self.assertFalse(rep.ok, f)


class Compiler(unittest.TestCase):
    def test_golden(self):
        for f in PLAN_FILES:
            name = os.path.splitext(os.path.basename(f))[0]
            src = compile_plan(load_json_file(f), SCN)
            with open(os.path.join(GOLDEN, name + ".lua"), encoding="utf-8") as g:
                self.assertEqual(src, g.read(), name + " (run tests/update_golden.py if the change is intended)")

    def test_deterministic(self):
        for f in PLAN_FILES:
            p = load_json_file(f)
            self.assertEqual(compile_plan(p, SCN), compile_plan(copy.deepcopy(p), SCN))

    def test_roundtrip_matches_plan(self):
        tps = 25
        for f in PLAN_FILES:
            p = load_json_file(f)
            lua = luatable.parse_plan(compile_plan(p, SCN))
            self.assertEqual(lua["side"], p["side"])
            self.assertEqual(lua["retreatTo"] if "retreat_to" in p else None, p.get("retreat_to"))
            self.assertEqual(lua.get("waypoints", {}) if lua.get("waypoints") != [] else {}, p.get("waypoints", {}))
            self.assertEqual(len(lua["squads"]), len(p["squads"]))
            for ls, ps in zip(lua["squads"], p["squads"]):
                self.assertEqual(ls["id"], ps["id"])
                self.assertEqual(ls["units"], ps["units"])
                self.assertEqual(ls["startDelay"], ps.get("start_delay_s", 0) * tps)
                self.assertEqual(ls["stance"], ps.get("stance", "attack_anything"))
                self.assertEqual(len(ls["orders"]), len(ps["orders"]))
                for lo, po in zip(ls["orders"], ps["orders"]):
                    self.assertEqual(lo["kind"], po["kind"])
                    self.assertEqual(lo.get("to"), po.get("to"))
                    self.assertEqual(lo.get("stance"), po.get("stance"))
                    self.assertEqual(lo.get("ticks"), po["duration_s"] * tps if "duration_s" in po else None)
                lt = ls["triggers"] if ls["triggers"] != {} else []
                self.assertEqual(len(lt), len(ps.get("triggers", [])))
                for ltr, ptr in zip(lt, ps.get("triggers", [])):
                    self.assertEqual(ltr["id"], ptr["id"])
                    self.assertEqual(ltr["do"], ptr["do"])
                    (pk, pv), = ptr["when"].items()
                    if pk == "time_after_s":
                        self.assertEqual(ltr["when"], {"tick_after": pv * tps})
                    else:
                        self.assertEqual(ltr["when"], {pk: pv})

    def test_do_is_bracketed(self):
        src = compile_plan(plan(1), SCN)
        self.assertIn('["do"] =', src)
        self.assertNotIn(" do =", src)

    def test_refuses_invalid(self):
        p = copy.deepcopy(plan(1))
        p["squads"][0]["units"].append("Nope")
        with self.assertRaises(CompileError):
            compile_plan(p, SCN)

    def test_options_and_enemy(self):
        src = compile_plan(plan(1), SCN, {"ticks_per_second": 30, "poll_interval": 5})
        lua = luatable.parse_plan(src)
        self.assertEqual(lua["pollInterval"], 5)
        self.assertEqual(lua["enemy"], "usa")
        self.assertEqual(lua["squads"][1]["startDelay"], 600)

    def test_lua_keyword_ids_and_escapes(self):
        p = {"protocol": "atl-plan/0", "side": "germany", "title": 'q"uote\\ \n ü 1',
             "waypoints": {"end": {"x": 1, "y": 1}, "do": {"x": 2, "y": 2}},
             "squads": [{"id": "and", "units": ["GRifle1"], "orders": [{"kind": "move", "to": "end"}, {"kind": "hunt"}],
                         "triggers": [{"id": "not", "when": {"strength_below": 0.5}, "do": {"kind": "move", "to": "do"}}]}]}
        src = compile_plan(p, SCN)
        lua = luatable.parse_plan(src)
        self.assertEqual(lua["title"], p["title"])
        self.assertEqual(sorted(lua["waypoints"]), ["do", "end"])
        self.assertEqual(lua["squads"][0]["id"], "and")
        self.assertEqual(lua_str("a1"), '"a1"')

    def test_digest_stable_under_key_order(self):
        p = plan(1)
        q = json.loads(json.dumps(p), object_pairs_hook=lambda kv: dict(reversed(kv)))
        self.assertEqual(plan_digest(p), plan_digest(q))

    def test_compiled_output_lints_clean(self):
        for f in PLAN_FILES:
            self.assertEqual(lint_source(compile_plan(load_json_file(f), SCN)), [])


class Lint(unittest.TestCase):
    def L(self, src):
        return [(f.code, f.severity, f.line) for f in lint_source(src, "t.lua")]

    def test_pairs_next(self):
        self.assertEqual(self.L("for k, v in pairs(t) do end"), [("L001", "error", 1)])
        self.assertEqual(self.L("local k = next(t)"), [("L001", "error", 1)])
        self.assertEqual(self.L("for _, v in ipairs(t) do end"), [])
        self.assertEqual(self.L("x = a.next(1)"), [])

    def test_random(self):
        self.assertEqual(self.L("local r = math.random(5)"), [("L002", "error", 1)])
        self.assertEqual(self.L("math.randomseed(1)"), [("L002", "error", 1)])
        self.assertEqual(self.L("local r = Utils.Random({1,2})"), [("L003", "warning", 1)])
        self.assertEqual(self.L("x = math.sqrt(4) + math.floor(2.5)"), [])

    def test_wallclock(self):
        self.assertEqual(self.L("local t = os.time()"), [("L004", "error", 1)])
        self.assertEqual(self.L("local h = DateTime.CurrentHour"), [("L004", "error", 1)])
        self.assertEqual(self.L("local t = DateTime.GameTime"), [])

    def test_sandbox_escape(self):
        for s in ("require('x')", "dofile('x')", "loadstring('x')()", "io.write('x')", "debug.traceback()", "collectgarbage()"):
            self.assertEqual([c for c, _, _ in self.L(s)], ["L005"], s)

    def test_strings_and_comments_ignored(self):
        self.assertEqual(self.L('print("pairs(t) math.random os.time")'), [])
        self.assertEqual(self.L("-- pairs(t)\nx = 1"), [])
        self.assertEqual(self.L("--[[ pairs(t)\nmath.random() ]]\nx = 1"), [])
        self.assertEqual(self.L("--[==[ pairs(t) ]] still comment ]==] x = 1"), [])
        self.assertEqual(self.L("x = [[ pairs(t) ]]"), [])
        self.assertEqual(self.L("x = 'it\\'s pairs(t)'"), [])

    def test_line_numbers(self):
        self.assertEqual(self.L("x = 1\n\n--[[\n\n]]\nfor k in pairs(t) do end"), [("L001", "error", 6)])

    def test_allow_comment(self):
        self.assertEqual(self.L("for k in pairs(t) do end -- lint:allow L001 keys sorted below"), [])
        self.assertEqual(self.L("for k in pairs(t) do end -- lint:allow L002"), [("L001", "error", 1)])

    def test_warnings(self):
        self.assertEqual(self.L("table.sort(t)"), [("L007", "warning", 1)])
        self.assertEqual(self.L("x = _G"), [("L006", "warning", 1)])

    def test_balance(self):
        self.assertEqual(self.L("function f() return 1 end\nwhile x do y() end\nfor i=1,3 do end\nrepeat x() until y\nif a then b() elseif c then d() else e() end"), [])
        self.assertEqual([c for c, _, _ in self.L("function f() return 1")], ["L008"])
        self.assertEqual([c for c, _, _ in self.L("x = (1")], ["L008"])
        self.assertEqual([c for c, _, _ in self.L("end")], ["L008"])
        self.assertEqual([c for c, _, _ in self.L('x = "abc')], ["L008"])

    def test_spike_executor_clean(self):
        p = os.environ.get("S7_LUA", "/Users/akezhanmussa/Desktop/Personal/Growth/Learning/LLM/openra-spike/S7/src/s7-retreat.lua")
        if not os.path.exists(p):
            self.skipTest("S7 executor not present")
        with open(p, encoding="utf-8") as f:
            self.assertEqual([str(x) for x in lint_source(f.read(), p)], [])


if __name__ == "__main__":
    unittest.main()
