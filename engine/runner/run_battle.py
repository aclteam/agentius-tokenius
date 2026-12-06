#!/usr/bin/env python3
"""ATL headless battle runner: map + 2 plans + seed -> result.json, replay, battle map. No lobby, no LLM calls.

  python3 -I run_battle.py PLAN_A.json PLAN_B.json --seed N --out DIR [--image atl-runner | --engine DIR]
  python3 -I run_battle.py --print-scenario [--image ... | --engine DIR]    # the context plans are written against

Exit codes: 0 result.json written; 1 battle failed (see OUT/error.json); 2 bad input (invalid plan, usage).
See README.md. Requires only the Python 3 standard library (and docker for --image).
"""
import argparse
import hashlib
import io
import json
import os
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile

sys.dont_write_bytecode = True  # importing plan-protocol must not touch its tree
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "plan-protocol"))

from atlplan.compile import compile_plan, lua_str, plan_digest  # noqa: E402
from atlplan.jsonschema_lite import validate as validate_schema  # noqa: E402
from atlplan.validate import load_json_file, validate_plan, validate_scenario  # noqa: E402
import replay as replaylib  # noqa: E402
from telemetry import write_telemetry  # noqa: E402

DEFAULT_ENGINE = os.path.normpath(os.path.join(HERE, "..", "..", "..", "openra-spike", "OpenRA-runner"))
TICKS_PER_SECOND = 25  # AtlBattle.TicksPerSecond
MAX_TICKS_MARGIN = 250  # safety cap only: AtlBattle always decides at the time limit
BOTS = "Germany:scripted,USA:scripted"  # empty bot that only fills the slot; orders come from the plans
BATTLE_MAP = "battle.oramap"
SIDE_PREFIX = {"Germany": "G", "USA": "U"}  # unit ids: GRifle1, UMed2, ...
TYPE_NAMES = {"rifle": "Rifle", "mg": "Mg", "at": "At", "medium": "Med", "heavy": "Heavy", "howitzer": "How"}


class InputError(Exception):
    pass


class BattleError(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------------
# engine files (from the image in --image mode, so that the image digest pins everything but the plans and seed)
# ---------------------------------------------------------------------------------------------------------------

def parse_yaml(text):
    """OpenRA MiniYaml (tab indented) -> list of [key, value, children]."""
    root = []
    stack = [root]
    for line in text.splitlines():
        body = line.lstrip("\t")
        if not body.strip() or body.startswith("#"):
            continue
        depth = len(line) - len(body)
        key, _, value = body.partition(":")
        node = [key.strip(), value.split(" #")[0].strip(), []]
        del stack[depth + 1:]
        if depth >= len(stack):
            raise BattleError("bad indentation in yaml: " + line)
        stack[depth].append(node)
        stack.append(node[2])
    return root


def child(nodes, key):
    for n in nodes:
        if n[0] == key:
            return n
    raise BattleError("yaml: missing '%s'" % key)


def walk(nodes):
    for n in nodes:
        yield n
        for sub in walk(n[2]):
            yield sub


def read(root, *rel):
    with open(os.path.join(root, *rel), "rb") as f:
        return f.read()


class Image:
    def __init__(self, ref, platform=None):
        # Not `inspect --platform`: that returns a per-platform manifest ID which `docker run` cannot use.
        p = subprocess.run(["docker", "image", "inspect", ref], capture_output=True, text=True)
        if p.returncode != 0:
            raise InputError("docker image %r not found (build it with build_image.sh): %s" % (ref, p.stderr.strip()))
        info = json.loads(p.stdout)[0]
        self.ref = ref
        self.digest = info["Id"]
        self.repo_digests = info.get("RepoDigests") or []
        self.platform = platform or "%s/%s" % (info["Os"], info["Architecture"])

    def extract(self, dest, paths):
        cmd = ["docker", "run", "--rm", "--network", "none", "--platform", self.platform,
               "--entrypoint", "tar", self.digest, "-C", "/opt/openra", "-c"] + paths
        p = subprocess.run(cmd, capture_output=True)
        if p.returncode != 0:
            raise BattleError("cannot read engine files from the image: " + p.stderr.decode(errors="replace"))
        with tarfile.open(fileobj=io.BytesIO(p.stdout)) as t:
            t.extractall(dest, filter="data")


def engine_files(engine_dir, image, base_map, tmp):
    """Return (root directory holding mods/atl + engine-lua, engine commit string)."""
    if image:
        image.extract(tmp, ["ENGINE_COMMIT", "engine-lua/executor.lua", "mods/atl/rules", "mods/atl/tilesets",
                            "mods/atl/maps/" + base_map])
        return tmp, read(tmp, "ENGINE_COMMIT").decode().strip()
    git = ["git", "-C", engine_dir]
    commit = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() or "unknown"
    if subprocess.run(git + ["status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True).stdout.strip():
        commit += "+dirty"
    return engine_dir, commit


# ---------------------------------------------------------------------------------------------------------------
# scenario: the base map's scenario.yaml is the source of truth (rosters, zones, budgets, time limit)
# ---------------------------------------------------------------------------------------------------------------

class Scenario:
    def __init__(self, root, base_map, time_limit_s=None):
        self.base_map = base_map
        self.map_dir = os.path.join(root, "mods", "atl", "maps", base_map)
        if not os.path.isfile(os.path.join(self.map_dir, "scenario.yaml")):
            raise InputError("map %r has no scenario.yaml" % base_map)
        scn = child(parse_yaml(read(self.map_dir, "scenario.yaml").decode()), "Scenario")
        self.name = scn[1] or base_map
        self.time_limit_s = time_limit_s or int(child(scn[2], "TimeLimit")[1])
        points = load_json_file(os.path.join(HERE, "scenarios", base_map + ".points.json"))["named_points"]
        self.points = {k: points[k] for k in sorted(points)}

        costs = {}
        for name in ("germany", "usa"):
            for actor, _, traits in parse_yaml(read(root, "mods", "atl", "rules", name + ".yaml").decode()):
                for trait in traits:
                    if trait[0] == "Valued":
                        costs[actor] = int(child(trait[2], "Cost")[1])

        map_yaml = parse_yaml(read(self.map_dir, "map.yaml").decode())
        self.width, self.height = (int(v) for v in child(map_yaml, "MapSize")[1].split(","))
        passable = self._passable(root, map_yaml)

        self.players = []  # engine player names, in scenario order
        self.units = []  # (id, actor type, player, x, y, facing)
        self.unit_types = {}
        used = set()
        for player, _, nodes in child(scn[2], "Sides")[2]:
            self.players.append(player)
            cfg = {k: (v, c) for k, v, c in nodes}
            zx, zy, zw, zh = (int(v) for v in cfg["Zone"][0].split(","))
            spacing = max(1, int(cfg["Spacing"][0])) if "Spacing" in cfg else 2
            cols = list(range(0, zw, spacing))
            if cfg.get("Front", ("East",))[0].lower() == "east":
                cols.reverse()
            # Same layout as the mod's AtlBattle spawner: front edge first, rows top to bottom.
            cells = ((zx + dx, zy + dy) for dx in cols for dy in range(0, zh, spacing))
            spent = 0
            for actor, count, _ in cfg["Roster"][1]:
                if actor not in costs:
                    raise BattleError("scenario: unit %r has no point value" % actor)
                short = actor.split("_", 1)[-1]
                self.unit_types[actor] = {"mobile": True, "points": costs[actor]}
                for i in range(1, int(count) + 1):
                    cell = next((c for c in cells if c in passable and c not in used), None)
                    if cell is None:
                        raise BattleError("scenario: deploy zone of %s is too small" % player)
                    used.add(cell)
                    spent += costs[actor]
                    uid = SIDE_PREFIX.get(player, player) + TYPE_NAMES.get(short, short.capitalize()) + str(i)
                    self.units.append((uid, actor, player, cell[0], cell[1], int(cfg.get("Facing", ("0",))[0])))
            if "Budget" in cfg and spent > int(cfg["Budget"][0]):
                raise BattleError("scenario: %s roster costs %d points, budget is %s" % (player, spent, cfg["Budget"][0]))
        self.sides = [p.lower() for p in self.players]  # side ids used by plans

    def _passable(self, root, map_yaml):
        """Cells inside the map bounds that every locomotor can enter."""
        world = parse_yaml(read(root, "mods", "atl", "rules", "world.yaml").decode())
        speeds = [set(k for k, _, _ in child(n[2], "TerrainSpeeds")[2]) for n in walk(world) if n[0].startswith("Locomotor@")]
        terrain_ok = set.intersection(*speeds)
        tileset = parse_yaml(read(root, "mods", "atl", "tilesets", "temperate.yaml").decode())
        types = {}
        for _, _, t in child(tileset, "Templates")[2]:
            for index, terrain, _ in child(t, "Tiles")[2]:
                types[(int(child(t, "Id")[1]), int(index))] = terrain
        data = read(self.map_dir, "map.bin")
        offset = int.from_bytes(data[5:9], "little")
        bx, by, bw, bh = (int(v) for v in child(map_yaml, "Bounds")[1].split(","))
        ok = set()
        for x in range(bx, bx + bw):
            for y in range(by, by + bh):
                i = offset + 3 * (x * self.height + y)
                if types.get((int.from_bytes(data[i:i + 2], "little"), data[i + 2])) in terrain_ok:
                    ok.add((x, y))
        return ok

    def context(self):
        """The engine-agnostic projection plans are validated against (plan-protocol scenario schema)."""
        ctx = {
            "scenario": self.name[:80], "map": {"width": self.width, "height": self.height},
            "time_limit_s": self.time_limit_s, "sides": self.sides, "unit_types": self.unit_types,
            "units": [{"id": u[0], "type": u[1], "side": u[2].lower()} for u in self.units],
            "named_points": self.points,
        }
        problems = validate_scenario(ctx)
        if problems:
            raise BattleError("generated scenario context is invalid: %s" % problems)
        return ctx


# ---------------------------------------------------------------------------------------------------------------
# R1: battle map = base terrain + named army actors + compiled plans + executor
# ---------------------------------------------------------------------------------------------------------------

def load_plans(paths, context):
    plans = {}
    for path in paths:
        try:
            plan = load_json_file(path)
        except (OSError, ValueError) as e:
            raise InputError("%s: cannot read plan: %s" % (path, e))
        rep = validate_plan(plan, context)
        if not rep.ok:
            raise InputError("%s: invalid plan:\n%s" % (path, "\n".join(str(i) for i in rep.errors)))
        if plan["side"] in plans:
            raise InputError("both plans are for side %r" % plan["side"])
        plans[plan["side"]] = (path, plan)
    if sorted(plans) != sorted(context["sides"]):
        raise InputError("need one plan for each side %s" % context["sides"])
    return plans


def replace_once(text, old, new, what):
    if text.count(old) != 1:
        raise BattleError("%s: expected exactly one %r" % (what, old))
    return text.replace(old, new)


def build_map(scn, plans, root, dest):
    """Write the .oramap. Bytes depend only on (base map, scenario, plans, executor): not on argument order or time."""
    context = scn.context()
    files = {name: read(scn.map_dir, name) for name in ("map.bin", "map.png")}

    actors = ["Actors:"]
    for uid, actor, player, x, y, facing in scn.units:
        actors += ["\t%s: %s" % (uid, actor), "\t\tOwner: " + player, "\t\tLocation: %d,%d" % (x, y), "\t\tFacing: %d" % facing]
    files["map.yaml"] = replace_once(read(scn.map_dir, "map.yaml").decode(), "Actors:\n", "\n".join(actors) + "\n", "map.yaml")
    files["rules.yaml"] = replace_once(read(scn.map_dir, "rules.yaml").decode(), "Scripts: battle.lua",
                                       "Scripts: atl-plans.lua, executor.lua", "rules.yaml")
    # Armies are map actors (the executor needs them by name before the first tick), so the spawner gets no sides.
    files["scenario.yaml"] = "Scenario: %s\n\tTimeLimit: %d\n\tSides:\n" % (scn.name, scn.time_limit_s)

    lua = ["-- GENERATED by engine/runner/run_battle.py", "ATL_PLANS = {}",
           "ATL_SIDES = { %s }" % ", ".join('%s = "%s"' % (p.lower(), p) for p in scn.players),
           "ATL_CONFIG = { judge = false }  -- the mod's AtlBattle trait decides the winner"]
    lua.append("ATL_TELEMETRY_ROSTER = {")
    for uid, actor, player, _, _, _ in scn.units:
        lua.append("    { id = %s, side = %s, points = %d }," % (
            lua_str(uid), lua_str(player.lower()), scn.unit_types[actor]["points"]))
    lua.append("}")
    for side in scn.sides:  # scenario order, never argument order
        src = compile_plan(plans[side][1], context)
        lua.append(replace_once(src, "\nPLAN = {\n", "\nATL_PLANS[#ATL_PLANS + 1] = {\n", "compiled plan").rstrip("\n"))
    lua.append("-- scenario named points (the validator rejects plan waypoints with the same names)")
    lua.append("for _, plan in ipairs(ATL_PLANS) do")
    for name, p in scn.points.items():
        lua.append('\tplan.waypoints["%s"] = { x = %d, y = %d }' % (name, p["x"], p["y"]))
    lua.append("end")
    files["atl-plans.lua"] = "\n".join(lua) + "\n"
    # Keep telemetry in the same Lua chunk so it can observe the executor's local state.
    files["executor.lua"] = read(root, "engine-lua", "executor.lua") + b"\n" + read(HERE, "telemetry.lua")
    if b"Cfg.judge" not in files["executor.lua"]:
        raise BattleError("this executor.lua has no ATL_CONFIG.judge switch: it would judge the match alongside AtlBattle")

    with zipfile.ZipFile(dest, "w", zipfile.ZIP_STORED) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            data = files[name]
            z.writestr(info, data.encode() if isinstance(data, str) else data)


# ---------------------------------------------------------------------------------------------------------------
# run + collect
# ---------------------------------------------------------------------------------------------------------------

def run_engine(args, image, support, max_ticks, log_path):
    env_vars = {"Seed": str(args.seed), "MaxTicks": str(max_ticks), "Map": BATTLE_MAP, "Bots": BOTS}
    name = None
    if image:
        name = "atl-battle-" + secrets.token_hex(6)  # host-side label only
        cmd = ["docker", "run", "--rm", "--init", "--name", name, "--platform", image.platform, "--network", "none",
               "--read-only", "--tmpfs", "/tmp", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
               "-e", "HOME=/tmp", "-v", support + ":/out"]
        if hasattr(os, "getuid"):
            cmd += ["--user", "%d:%d" % (os.getuid(), os.getgid())]
        for k, v in env_vars.items():
            cmd += ["-e", "%s=%s" % (k, v)]
        cmd.append(image.digest)  # run exactly the image whose digest is recorded
        env = None
    else:
        script = os.path.join(args.engine, "launch-headless.sh")
        if not os.path.isfile(os.path.join(args.engine, "bin", "OpenRA.Mods.ATL.dll")):
            raise BattleError("engine is not built: " + args.engine)
        cmd = [script, "Debug.CheckVersion=False", "Debug.SendSystemInformation=False"]
        env = dict(os.environ, Mod="atl", SupportDir=support, Uncapped="True", ExitOnGameOver="True", **env_vars)
        brew = "/opt/homebrew/opt/dotnet@10"
        if os.path.isdir(brew):
            env["DOTNET_ROOT"] = brew + "/libexec"
            env["PATH"] = brew + "/bin:" + env["PATH"]
    with open(log_path, "wb") as log:
        proc = subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            return proc.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            raise BattleError("engine did not finish within %d s" % args.timeout)
        finally:
            if proc.poll() is None:
                if name:
                    subprocess.run(["docker", "kill", name], capture_output=True)
                proc.kill()
                proc.wait()


def sha256_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def battle(args):
    out = os.path.abspath(args.out)
    if os.path.exists(out) and os.listdir(out):
        raise InputError("output directory is not empty: " + out)
    image = Image(args.image, args.platform) if args.image else None
    started = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        root, commit = engine_files(args.engine, image, args.map, tmp)
        scn = Scenario(root, args.map, args.time_limit)
        context = scn.context()
        expected_context = getattr(args, "expected_context", None)
        if expected_context and context != load_json_file(expected_context):
            raise InputError("runner scenario context changed after preflight")
        plans = load_plans(args.plans, context)

        os.makedirs(os.path.join(out, "inputs"), exist_ok=True)
        for side in scn.sides:
            shutil.copyfile(plans[side][0], os.path.join(out, "inputs", side + ".json"))
        with open(os.path.join(out, "inputs", "scenario.json"), "w") as f:
            json.dump(context, f, indent=2)
        map_file = os.path.join(out, "map.oramap")
        build_map(scn, plans, root, map_file)

    support = os.path.join(out, "work")
    map_dir = os.path.join(support, "maps", "atl", "{DEV_VERSION}")
    os.makedirs(map_dir)
    shutil.copyfile(map_file, os.path.join(map_dir, BATTLE_MAP))
    log_path = os.path.join(out, "engine.log")
    limit_ticks = scn.time_limit_s * TICKS_PER_SECOND
    rc = run_engine(args, image, support, limit_ticks + MAX_TICKS_MARGIN, log_path)

    with open(log_path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    if any(l.startswith("Fatal Lua Error") for l in lines):
        raise BattleError("Lua error in the battle: " + next(l for l in lines if l.startswith("Fatal Lua Error")))
    if rc != 0:
        raise BattleError("engine exited with code %d" % rc)
    squads = sum(len(p["squads"]) for _, p in plans.values())
    if sum(1 for l in lines if l.startswith("Lua debug: [ATL] t=0 SQUAD side=")) != squads:
        raise BattleError("the plan executor did not load all %d squads" % squads)
    exits = [l for l in lines if l.startswith("Exiting (")]
    hashes = [l.split("Sync hash ")[1].split(";")[0] for l in lines if l.strip().startswith("Sync hash ")]
    result_file = os.path.join(support, "atl-result.json")
    if len(exits) != 1 or not exits[0].startswith("Exiting (game over)") or len(hashes) != 1 or not os.path.isfile(result_file):
        raise BattleError("the battle did not reach a decided game over (%s)" % (exits[-1] if exits else "no exit line"))
    engine_result = load_json_file(result_file)

    replays = [os.path.join(d, n) for d, _, names in os.walk(os.path.join(support, "Replays")) for n in names
               if n.endswith(".orarep")]
    if len(replays) != 1:
        raise BattleError("expected one replay, found %d" % len(replays))
    replay_file = os.path.join(out, "replay.orarep")
    shutil.move(replays[0], replay_file)
    rep = replaylib.Replay(replay_file)

    winner = engine_result["winner"]
    sides = {}
    for player in scn.players:
        s, side = engine_result["sides"][player], player.lower()
        sides[side] = {
            "start_value": s["start"], "remaining_value": s["remaining"], "remaining_permille": s["permille"],
            "remaining_pct": s["permille"] / 10, "plan_file": "inputs/%s.json" % side,
            "plan_sha256": plan_digest(plans[side][1]),
        }
    result = {
        "schema": "atl-result/0",
        "winner": winner.lower() if winner else None,
        "draw": winner is None,
        "reason": engine_result["reason"],
        "duration": {"ticks": engine_result["tick"], "seconds": engine_result["tick"] / TICKS_PER_SECOND,
                     "time_limit_ticks": engine_result["timeLimitTicks"]},
        "sides": sides,
        "seed": args.seed,
        "sync_hash": int(hashes[0]),
        "map": {"base": args.map, "file": "map.oramap", "uid": rep.map_uid, "sha256": sha256_file(map_file)},
        "replay": {"file": "replay.orarep", "sha256": sha256_file(replay_file), "final_tick": rep.final_tick},
        "runner": {
            "mode": "docker" if image else "host",
            "image_digest": image.digest if image else None,
            "image_ref": image.ref if image else None,
            "platform": image.platform if image else "host/%s-%s" % (os.uname().sysname.lower(), os.uname().machine),
            "engine_commit": commit,
            "wall_seconds": round(time.time() - started, 1),
        },
    }
    errors = validate_schema(result, load_json_file(os.path.join(HERE, "result.schema.json")))
    if errors:
        raise BattleError("result does not match result.schema.json: %s" % errors)

    try:
        write_telemetry(lines, result, out)
    except (OSError, ValueError, IndexError) as error:
        # A failed media sidecar must never cause the official battle to run again.
        with open(os.path.join(out, "telemetry-error.json"), "w", encoding="utf-8") as f:
            json.dump({"error": str(error)}, f)
    if not args.keep_work:
        shutil.rmtree(support)
    with open(os.path.join(out, "result.json.tmp"), "w") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    os.replace(os.path.join(out, "result.json.tmp"), os.path.join(out, "result.json"))
    return result


def parser():
    ap = argparse.ArgumentParser(prog="run_battle.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plans", nargs="*", help="two atl-plan/0 JSON files, one per side (any order)")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out", help="new or empty directory for the battle artifacts")
    ap.add_argument("--map", default="crossroads", help="base map under mods/atl/maps (default: crossroads)")
    ap.add_argument("--time-limit", type=int, help="seconds of game time (default: the map's scenario.yaml)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--image", help="run in this docker image (--network none)")
    g.add_argument("--engine", default=DEFAULT_ENGINE, help="run on the host with this built engine tree")
    ap.add_argument("--platform", help="image platform, e.g. linux/amd64")
    ap.add_argument("--timeout", type=int, default=600, help="wall-clock seconds before the engine is killed")
    ap.add_argument("--keep-work", action="store_true", help="keep the engine support dir (logs) in OUT/work")
    ap.add_argument("--print-scenario", action="store_true", help="print the scenario context for plan authors and exit")
    ap.add_argument("--expected-context", help="require this exact scenario context before starting the engine")
    return ap


def main(argv):
    args = parser().parse_args(argv)
    try:
        args.engine = os.path.abspath(args.engine)
        if args.time_limit is not None and not 1 <= args.time_limit <= 3600:
            raise InputError("--time-limit must be 1..3600 seconds")
        if args.print_scenario:
            image = Image(args.image, args.platform) if args.image else None
            with tempfile.TemporaryDirectory() as tmp:
                root, _ = engine_files(args.engine, image, args.map, tmp)
                print(json.dumps(Scenario(root, args.map, args.time_limit).context(), indent=2))
            return 0
        if len(args.plans) != 2 or args.seed is None or not args.out:
            raise InputError("need two plan files, --seed and --out (see --help)")
        if not -2**31 <= args.seed < 2**31:
            raise InputError("--seed must be a 32-bit integer")
        result = battle(args)
    except InputError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    except (BattleError, OSError, ValueError, KeyError) as e:
        print("battle failed: %s" % e, file=sys.stderr)
        if args.out and os.path.isdir(args.out):
            with open(os.path.join(args.out, "error.json"), "w") as f:
                json.dump({"schema": "atl-error/0", "error": str(e)}, f)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
