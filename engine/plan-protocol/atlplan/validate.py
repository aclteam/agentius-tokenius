"""Plan validator: JSON Schema check + semantic checks against an optional scenario context.

validate_plan(plan_obj, scenario_obj=None) -> Report
Report.issues: list of Issue(severity 'error'|'warning', code, path, message). Report.ok == no errors.
"""
import json
import os

from . import jsonschema_lite as js

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_DIR = os.path.join(os.path.dirname(HERE), "schema")
MAX_PLAN_BYTES = 256 * 1024


class Issue(object):
    def __init__(self, severity, code, path, message):
        self.severity, self.code, self.path, self.message = severity, code, path, message

    def as_dict(self):
        return {"severity": self.severity, "code": self.code, "path": self.path, "message": self.message}

    def __str__(self):
        return "%s [%s] %s: %s" % (self.severity, self.code, self.path or "/", self.message)


class Report(object):
    def __init__(self):
        self.issues = []

    def error(self, code, path, msg):
        self.issues.append(Issue("error", code, path, msg))

    def warn(self, code, path, msg):
        self.issues.append(Issue("warning", code, path, msg))

    @property
    def errors(self):
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self):
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def ok(self):
        return not self.errors


def load_schema(name):
    with open(os.path.join(SCHEMA_DIR, name), encoding="utf-8") as f:
        return json.load(f)


def load_json_file(path):
    with open(path, "rb") as f:
        raw = f.read()
    if len(raw) > MAX_PLAN_BYTES:
        raise ValueError("file larger than %d bytes" % MAX_PLAN_BYTES)
    return js.loads_strict(raw.decode("utf-8"))


def validate_scenario(scn):
    """Schema + internal consistency of a scenario context. Returns list of message strings (empty = fine)."""
    msgs = ["%s: %s" % (p or "/", m) for p, m in js.validate(scn, load_schema("scenario.schema.json"))]
    if msgs:
        return msgs
    ids = set()
    for i, u in enumerate(scn["units"]):
        if u["id"] in ids:
            msgs.append("/units/%d: duplicate unit id %s" % (i, u["id"]))
        ids.add(u["id"])
        if u["type"] not in scn["unit_types"]:
            msgs.append("/units/%d: unknown unit type %s" % (i, u["type"]))
        if u["side"] not in scn["sides"]:
            msgs.append("/units/%d: unknown side %s" % (i, u["side"]))
    w, h = scn["map"]["width"], scn["map"]["height"]
    for n, p in sorted(scn.get("named_points", {}).items()):
        if not (0 <= p["x"] < w and 0 <= p["y"] < h):
            msgs.append("/named_points/%s: off the %dx%d map" % (n, w, h))
    return msgs


def _squad_refs(squad):
    """Yield (relative_path, waypoint_name) for every waypoint a squad mentions."""
    for oi, o in enumerate(squad["orders"]):
        if "to" in o:
            yield "/orders/%d/to" % oi, o["to"]
    for ti, t in enumerate(squad.get("triggers", [])):
        act = t["do"]
        if "to" in act:
            yield "/triggers/%d/do/to" % ti, act["to"]
        w = t["when"]
        if "enemy_spotted" in w and "near" in w["enemy_spotted"]:
            yield "/triggers/%d/when/enemy_spotted/near" % ti, w["enemy_spotted"]["near"]
        if "area_taken" in w:
            yield "/triggers/%d/when/area_taken/at" % ti, w["area_taken"]["at"]


def validate_plan(plan, scenario=None):
    rep = Report()
    for p, m in js.validate(plan, load_schema("plan.schema.json")):
        rep.error("SCHEMA", p, m)
    if rep.errors:
        return rep  # semantic checks assume a well-formed plan

    squads = plan["squads"]
    plan_wps = plan.get("waypoints", {})

    units = {}       # id -> {type, side}
    utypes = {}
    named = {}
    wmap = hmap = tlimit = None
    if scenario is not None:
        for m in validate_scenario(scenario):
            rep.error("SCENARIO", "", "scenario context invalid: " + m)
        if rep.errors:
            return rep
        units = {u["id"]: u for u in scenario["units"]}
        utypes = scenario["unit_types"]
        named = scenario.get("named_points", {})
        wmap, hmap = scenario["map"]["width"], scenario["map"]["height"]
        tlimit = scenario.get("time_limit_s")
        if plan["side"] not in scenario["sides"]:
            rep.error("UNKNOWN-SIDE", "/side", "side '%s' is not in the scenario (sides: %s)" % (plan["side"], ", ".join(scenario["sides"])))
    else:
        rep.warn("NO-SCENARIO", "", "no scenario context: unit ids, off-map points, scenario named points and mobility are NOT checked")

    # --- waypoints
    for name in sorted(plan_wps):
        p = plan_wps[name]
        if name in named:
            rep.error("DUP-WAYPOINT", "/waypoints/" + name, "collides with scenario named point '%s'" % name)
        if wmap is not None and not (0 <= p["x"] < wmap and 0 <= p["y"] < hmap):
            rep.error("OFF-MAP", "/waypoints/" + name, "(%d,%d) is outside the %dx%d map" % (p["x"], p["y"], wmap, hmap))
    known_wp = set(plan_wps) | set(named)

    def check_wp(path, name):
        if name not in known_wp:
            if scenario is None:
                rep.warn("UNVERIFIED-WAYPOINT", path, "waypoint '%s' is not plan-defined and cannot be checked without a scenario" % name)
            else:
                rep.error("UNKNOWN-WAYPOINT", path, "unknown waypoint '%s' (not in plan waypoints or scenario named points)" % name)

    if "retreat_to" in plan:
        check_wp("/retreat_to", plan["retreat_to"])

    # --- squads
    squad_ids = {}
    unit_owner = {}
    for si, sq in enumerate(squads):
        sp = "/squads/%d" % si
        if sq["id"] in squad_ids:
            rep.error("DUP-SQUAD", sp + "/id", "duplicate squad id '%s' (also squads/%d)" % (sq["id"], squad_ids[sq["id"]]))
        squad_ids.setdefault(sq["id"], si)
        for ui, u in enumerate(sq["units"]):
            up = "%s/units/%d" % (sp, ui)
            if u in unit_owner:
                rep.error("DUP-UNIT", up, "unit '%s' is already in squad '%s'" % (u, unit_owner[u]))
            unit_owner.setdefault(u, sq["id"])
            if scenario is not None:
                if u not in units:
                    rep.error("UNKNOWN-UNIT", up, "unknown unit '%s'" % u)
                elif units[u]["side"] != plan["side"]:
                    rep.error("WRONG-SIDE", up, "unit '%s' belongs to side '%s', not '%s'" % (u, units[u]["side"], plan["side"]))

    for si, sq in enumerate(squads):
        sp = "/squads/%d" % si
        for rel, name in _squad_refs(sq):
            check_wp(sp + rel, name)

        # mobility
        if scenario is not None:
            mob = [u for u in sq["units"] if u in units and utypes[units[u]["type"]].get("mobile", True)]
            known = [u for u in sq["units"] if u in units]
            if known and not mob:
                for oi, o in enumerate(sq["orders"]):
                    if o["kind"] in ("move", "attack_move"):
                        rep.error("IMMOBILE", "%s/orders/%d" % (sp, oi), "squad '%s' has only immobile units but gets a %s order" % (sq["id"], o["kind"]))
            elif len(mob) < len(known):
                rep.warn("PARTLY-IMMOBILE", sp + "/units", "squad '%s' mixes mobile and immobile units; immobile ones will not follow move orders" % sq["id"])

        # unreachable orders after a terminal one
        for oi, o in enumerate(sq["orders"][:-1]):
            if o["kind"] == "hunt" or (o["kind"] == "hold" and "duration_s" not in o):
                rep.warn("UNREACHABLE-ORDER", "%s/orders/%d" % (sp, oi + 1), "order never runs: '%s' before it never ends" % o["kind"])
                break

        # timing
        if tlimit is not None and sq.get("start_delay_s", 0) >= tlimit:
            rep.warn("NEVER-STARTS", sp + "/start_delay_s", "start delay %ds >= battle time limit %ds" % (sq["start_delay_s"], tlimit))

        # triggers
        tids = set()
        for ti, t in enumerate(sq.get("triggers", [])):
            tp = "%s/triggers/%d" % (sp, ti)
            if t["id"] in tids:
                rep.error("DUP-TRIGGER", tp + "/id", "duplicate trigger id '%s' in squad '%s'" % (t["id"], sq["id"]))
            tids.add(t["id"])
            act, w = t["do"], t["when"]
            if act["kind"] in ("move", "attack_move") and "to" not in act and "retreat_to" not in plan:
                rep.error("NO-TARGET", tp + "/do", "'%s' action has no 'to' and the plan has no 'retreat_to'" % act["kind"])
            if "squad_destroyed" in w:
                ref = w["squad_destroyed"]
                if ref not in squad_ids:
                    rep.error("BAD-SQUAD-REF", tp + "/when/squad_destroyed", "unknown squad '%s'" % ref)
                elif ref == sq["id"]:
                    rep.error("BAD-SQUAD-REF", tp + "/when/squad_destroyed", "a squad cannot wait for its own destruction")
            if tlimit is not None and "time_after_s" in w and w["time_after_s"] >= tlimit:
                rep.warn("NEVER-FIRES", tp + "/when/time_after_s", "%ds >= battle time limit %ds" % (w["time_after_s"], tlimit))

    # --- plan-level hints
    if scenario is not None:
        idle = [uid for uid in sorted(units) if units[uid]["side"] == plan["side"] and uid not in unit_owner]
        if idle:
            rep.warn("UNASSIGNED-UNIT", "/squads", "%d unit(s) in no squad will never receive orders: %s" % (len(idle), ", ".join(idle)))
    used = set()
    if "retreat_to" in plan:
        used.add(plan["retreat_to"])
    for sq in squads:
        for _, name in _squad_refs(sq):
            used.add(name)
    for name in sorted(plan_wps):
        if name not in used:
            rep.warn("UNUSED-WAYPOINT", "/waypoints/" + name, "waypoint '%s' is never referenced" % name)
    return rep


def format_report(rep, as_json=False):
    if as_json:
        return json.dumps({"ok": rep.ok, "errors": len(rep.errors), "warnings": len(rep.warnings),
                           "issues": [i.as_dict() for i in rep.issues]}, indent=2, sort_keys=True)
    lines = [str(i) for i in rep.issues]
    lines.append("%s: %d error(s), %d warning(s)" % ("OK" if rep.ok else "INVALID", len(rep.errors), len(rep.warnings)))
    return "\n".join(lines)


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="validate_plan.py", description="Validate an ATL plan (schema + semantic checks). Exit 0 valid, 1 invalid, 2 usage/IO error.")
    ap.add_argument("plan")
    ap.add_argument("--scenario", help="scenario context JSON (enables unit/off-map/waypoint/mobility checks)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    a = ap.parse_args(argv)
    try:
        plan = load_json_file(a.plan)
        scn = load_json_file(a.scenario) if a.scenario else None
    except (OSError, ValueError) as e:  # includes JSON decode + duplicate keys
        print("error: cannot read input: %s" % e)
        return 2
    rep = validate_plan(plan, scn)
    print(format_report(rep, a.json))
    if rep.errors or (a.strict and rep.warnings):
        return 1
    return 0
