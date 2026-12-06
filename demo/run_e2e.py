#!/usr/bin/env python3
"""LOCAL DEMO. One ATL fight end to end: approved scenario, plans, battle job, replay, local website.

  python3 -B demo/run_e2e.py run --mock            # costs nothing; hand-written example plans
  python3 -B demo/run_e2e.py run --real            # PAID: two OpenRouter calls, capped by this script
  python3 -B demo/run_e2e.py release ATTEMPT_DIR VIDEO.mp4
  python3 -B demo/run_e2e.py serve ATTEMPT_DIR

Add --video FILE to `run` to release the result too, and --serve to keep the local site up until Ctrl-C.
The website is a local wrangler dev server on 127.0.0.1; nothing is uploaded or deployed. See README.md.
"""
import argparse
import contextlib
import http.cookiejar
import io
import json
import os
import signal
import socket
import sqlite3
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from harness import battle_media, llm  # noqa: E402
from harness.capabilities import build_capabilities  # noqa: E402
from harness.failure import InvalidPlanError  # noqa: E402
from harness.llm import Model, ModelRegistry, OpenRouterClient  # noqa: E402
from harness.planning import generate_plans  # noqa: E402
from harness.scenario import parse_scenario  # noqa: E402
from harness.selection import approve_scenario  # noqa: E402

WEB = REPO / "web"
SPIKE = REPO.parent / "openra-spike"
OUT = SPIKE / "demo-out"
PORT = 8788
BASE = f"http://127.0.0.1:{PORT}"
OPS_TOKEN = "local-demo-only"  # dummy value passed to the local Worker with --var
PASSWORD = "local-demo-passphrase"  # throwaway accounts in the local database
MAP, TIME_LIMIT = "crossroads", 90
ROSTER_KINDS = ("rifle", "mg", "at", "medium", "heavy", "howitzer")

# Spending limits for --real. Prices are USD per million tokens from https://openrouter.ai/api/v1/models
# (checked 2026-12-06) and are sent as max_price, so a dearer route is refused rather than used.
MAX_USD, MAX_CALLS = Decimal("1"), 10
LEDGER = OUT / "real-run" / "budget.sqlite3"  # shared by every real attempt; the caps apply to its whole history
INPUT_BOUND = 60_000  # tokens reserved for the prompt; the guard checks the prompt really fits
MAX_OUTPUT = 16_000  # includes reasoning tokens
# Use the undated ids: OpenRouter answers with them, and the harness rejects any other name in the reply.
REAL_MODELS = {  # side: (model id, prompt price, completion price)
    "axis": ("anthropic/claude-haiku-5.5", 0.1, 0.5),
    "allies": ("openai/gpt-6-luna", 0.1, 0.5),
}
MOCK_MODELS = {"axis": ("mock/germany-example", 0, 0), "allies": ("mock/usa-example", 0, 0)}
MOCK_PLANS = {"mock/germany-example": REPO / "engine/runner/examples/germany.json",
              "mock/usa-example": REPO / "engine/runner/examples/usa.json"}

# Read once and removed from the environment, so no subprocess (engine, website) ever inherits it.
_API_KEY = os.environ.pop("OPENROUTER_API_KEY", None)


def say(*parts):
    print(*parts, flush=True)


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


# --- local website -------------------------------------------------------------------------------------------

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def http_client():
    # No proxies: every request stays on the loopback address.
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect,
                                       urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def send(opener, path, data=None, headers=None):
    request = urllib.request.Request(BASE + path, data=data, headers=headers or {})
    try:
        with opener.open(request, timeout=60) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


def form(opener, path, fields):
    status, headers, body = send(opener, path, urllib.parse.urlencode(fields).encode(), {"Origin": BASE})
    if status != 303:
        raise RuntimeError(f"{path} returned {status}: {body[:300]!r}")
    message = urllib.parse.parse_qs(urllib.parse.urlsplit(headers["location"]).query).get("message", [""])[0]
    say("  site:", message)
    return message


def ops(query="", body=None):
    headers = {"Authorization": "Bearer " + OPS_TOKEN, "Content-Type": "application/json"}
    status, _, payload = send(http_client(), "/api/ops" + query, json.dumps(body).encode() if body else b"", headers)
    if status != 200:
        raise RuntimeError(f"/api/ops returned {status}: {payload[:300]!r}")
    return json.loads(payload)


def wrangler(*args):
    return ["node", "--import", "./scripts/sites-env.mjs", "./node_modules/wrangler/bin/wrangler.js", *args]


def web_env():
    return {**os.environ, "WRANGLER_SEND_METRICS": "false", "CI": "1"}


@contextlib.contextmanager
def website(attempt):
    """Run wrangler dev on this attempt's own D1/R2 state and stop its whole process group afterwards."""
    for needed in (WEB / "node_modules/wrangler", WEB / "dist/server/wrangler.json"):
        if not needed.exists():
            raise SystemExit(f"Missing {needed}. Run `npm ci && npm run build` in web/.")
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", PORT)) == 0:
            raise SystemExit(f"Port {PORT} is already in use; stop that server first.")
    state = attempt / "web-state"
    config = ["--config", "dist/server/wrangler.json", "--local", "--persist-to", str(state)]
    subprocess.run(wrangler("d1", "migrations", "apply", "DB", *config), cwd=WEB, check=True,
                   capture_output=True, env=web_env())
    with (attempt / "server.log").open("ab") as log:
        server = subprocess.Popen(
            wrangler("dev", *config, "--ip", "127.0.0.1", "--port", str(PORT), "--inspector-port", "0",
                     "--var", "ATL_OPS_TOKEN:" + OPS_TOKEN, "--var", "ATL_INTERNAL:1"),
            cwd=WEB, stdout=log, stderr=subprocess.STDOUT, env=web_env(), start_new_session=True)
        try:
            for _ in range(120):
                if server.poll() is not None:
                    raise SystemExit(f"wrangler dev exited; see {attempt / 'server.log'}")
                try:
                    send(http_client(), "/api/health")
                    break
                except OSError:
                    time.sleep(0.5)
            else:
                raise SystemExit(f"wrangler dev did not start; see {attempt / 'server.log'}")
            yield
        finally:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(server.pid, sig)
                except (ProcessLookupError, PermissionError):
                    break
                with contextlib.suppress(subprocess.TimeoutExpired):
                    server.wait(timeout=5)
                time.sleep(1)


@contextlib.contextmanager
def database(attempt):
    files = [p for p in (attempt / "web-state/v3/d1").rglob("*.sqlite") if p.name != "metadata.sqlite"]
    if len(files) != 1:
        raise RuntimeError(f"Expected one local D1 file, found {files}")
    with contextlib.closing(sqlite3.connect(files[0], timeout=30, isolation_level=None)) as db:
        yield db


def r2_put(attempt, key, file):
    subprocess.run(wrangler("r2", "object", "put", "atl-media/" + key, "--file", str(file), "--local",
                            "--persist-to", str(attempt / "web-state"), "--config", "dist/server/wrangler.json"),
                   cwd=WEB, check=True, capture_output=True, env=web_env())


def account(handle):
    opener = http_client()
    if "unavailable" in form(opener, "/api/account", {"action": "signup", "handle": handle, "password": PASSWORD}):
        form(opener, "/api/account", {"action": "login", "handle": handle, "password": PASSWORD})
    return opener


def set_start(attempt, fight, start):
    """Local time travel: move the fight and its card."""
    with database(attempt) as db:
        db.execute("UPDATE fights SET starts_at=? WHERE id=?", (start, fight))
        db.execute("UPDATE cards SET starts_at=? WHERE number=(SELECT card FROM fights WHERE id=?)", (start, fight))


def save_page(attempt, fight, name):
    status, _, page = send(http_client(), f"/fights/{fight}")
    if status != 200:
        raise RuntimeError(f"Fight page returned {status}")
    (attempt / name).write_bytes(page)
    return page.decode("utf-8", errors="replace")


# --- scenario and prompt inputs ------------------------------------------------------------------------------

def scenario_dict(scenario_id, mock):
    def army(prefix, faction, zone, counts):
        return {"faction_id": faction, "units": [
            {"unit_id": f"{prefix}_{kind}", "count": count, "start_zone": zone}
            for kind, count in zip(ROSTER_KINDS, counts)]}
    note = (" MOCK RUN: the plans are hand-written examples; no language model was called." if mock else "")
    return {"version": 1, "id": scenario_id, "map_id": MAP, "time_limit_s": TIME_LIMIT,
            "historical_context": "A fictional WW2-style meeting engagement for a river crossroads between two "
                                  "villages. This is a computer game simulation." + note,
            "armies": {"axis": army("de", "germany", "zone:west", (6, 3, 2, 3, 1, 1)),
                       "allies": army("us", "usa", "zone:east", (7, 3, 3, 3, 1, 1))}}


def runner(engine, *args):
    return subprocess.run([sys.executable, "-I", "-B", str(REPO / "engine/runner/run_battle.py"), "--engine",
                           str(engine), "--map", MAP, "--time-limit", str(TIME_LIMIT), *args],
                          check=True, capture_output=True, text=True).stdout


# Runs in its own process: the runner imports `atlplan` under another name than the harness does.
_TERRAIN = """
import json, sys
here, engine, base, limit = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
sys.dont_write_bytecode = True
sys.path[:0] = [here, here + "/../plan-protocol"]
import run_battle as rb
s = rb.Scenario(engine, base, limit)
layout = rb.parse_yaml(rb.read(s.map_dir, "map.yaml").decode())
ok = s._passable(engine, layout)
bx, by, bw, bh = (int(v) for v in rb.child(layout, "Bounds")[1].split(","))
todo = {(x, y) for x in range(bx, bx + bw) for y in range(by, by + bh)} - ok
boxes = []
while todo:
    stack, part = [todo.pop()], []
    while stack:
        x, y = stack.pop()
        part.append((x, y))
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n in todo:
                todo.remove(n)
                stack.append(n)
    xs, ys = [p[0] for p in part], [p[1] for p in part]
    boxes.append([min(xs), max(xs), min(ys), max(ys)])
print(json.dumps({"blocked": sorted(boxes), "units": [[u[0], u[3], u[4]] for u in s.units]}))
"""

BATTLE_RULES = f"""How the battle is decided
- Both plans run at the same time with no further input. The clock stops at {TIME_LIMIT} seconds of game time.
- At the time limit the side with the lower percentage of its starting army value (unit points) loses.
- Fog of war is on.
- Speed is in 1/1024 cell per tick at 25 ticks per second: Speed=56 is about 1.4 cells per second, 85 about 2.1,
  48 about 1.2. Weapon Range XcY means X cells plus Y/1024 of a cell. Plan timings to fit inside {TIME_LIMIT} s.

How the engine executes a plan
- A squad waits start_delay_s, then runs its orders one after another. A move or attack_move leg ends when every
  living unit has arrived within 3 cells of the target or stopped (or after 60 s). move ignores enemies;
  attack_move fights on the way; hunt seeks any enemy and never ends; hold stays, and never ends without duration_s.
- Fast units in a moving squad wait for slow ones, so do not mix tanks with infantry if the tanks should be quick.
- Triggers are checked while the squad runs or after its orders finish. The first trigger that fires takes the
  squad over for good: its remaining orders are dropped and only the trigger's action is carried out.
- A unit cannot fire closer than its MinRange. RevealsShroud Range is vision range, and a side shares its vision.

Output format (strict, any violation rejects the whole plan with no retry)
- Reply with the JSON object only: first character {{ and last character }}. No code fences, no comments, no
  trailing commas, no duplicate keys, no fields that are not in the schema.
- Command only your own side's units, using the exact instance ids listed above (not unit type names).
  Each unit id appears in at most one squad. Put every one of your units in a squad.
- Every "to", "near", "at" and "retreat_to" value is one of the named points in the validation context or a key of
  your own "waypoints". Do not redefine a named point in "waypoints". Waypoints must be on open ground.
- squad_destroyed names another squad of your own plan.
- Keep "summary" under 600 characters and the whole plan compact.

Shape of a plan (placeholders in angle brackets must be replaced; this is not advice on tactics)
{{"protocol":"atl-plan/0","side":"<your faction>","title":"<short>","summary":"<public rationale>",
 "retreat_to":"<point name>","waypoints":{{"<NewPointName>":{{"x":20,"y":32}}}},
 "squads":[{{"id":"<squad_id>","units":["<unit id>"],"start_delay_s":0,"stance":"attack_anything",
   "orders":[{{"kind":"attack_move","to":"<point name>"}},{{"kind":"hold"}}],
   "triggers":[{{"id":"<trigger_id>","when":{{"strength_below":0.4}},"do":{{"kind":"move","to":"<point name>"}}}}]}}]}}"""


def capabilities_text(attempt, engine, context):
    """L1 output from freshly resolved rules, plus terrain, start cells and execution rules the prompt lacks."""
    env = dict(os.environ)
    brew = Path("/opt/homebrew/opt/dotnet@10")
    if brew.is_dir():
        env["DOTNET_ROOT"] = str(brew / "libexec")
        env["PATH"] = f"{brew / 'bin'}:{env['PATH']}"

    def resolved(kind, name):
        text = subprocess.run([str(engine / "utility.sh"), "atl", f"--resolved-{kind}", name], env=env,
                              check=True, capture_output=True, text=True).stdout
        return name + ":\n" + "".join(f"\t{line}\n" for line in text.splitlines() if line.strip())

    units = sorted(context["unit_types"])
    actors = {name: resolved("rules", name) for name in units}
    weapons = sorted({line.split(":", 1)[1].strip() for text in actors.values() for line in text.splitlines()
                      if line.strip().startswith("Weapon:")})
    (attempt / "actors.yaml").write_text("".join(actors.values()))
    (attempt / "weapons.yaml").write_text("".join(resolved("weapons", name) for name in weapons))

    # Crossroads has no zone marker actors, so L1 gets a copy of map.yaml carrying two markers.
    marked = (engine / "mods/atl/maps" / MAP / "map.yaml").read_text().replace(
        "Actors:\n", "Actors:\n\tWest: waypoint\n\t\tLocation: 10,32\n\tEast: waypoint\n\t\tLocation: 70,32\n")
    (attempt / "map-with-markers.yaml").write_text(marked)
    rules = build_capabilities(attempt / "actors.yaml", attempt / "weapons.yaml", attempt / "map-with-markers.yaml",
                               unit_ids=units, zones={"zone:west": "West", "zone:east": "East"})

    terrain = json.loads(subprocess.run(
        [sys.executable, "-I", "-B", "-c", _TERRAIN, str(REPO / "engine/runner"), str(engine), MAP, str(TIME_LIMIT)],
        check=True, capture_output=True, text=True).stdout)
    blocked = "\n".join(f"- x {a}..{b}, y {c}..{d}" for a, b, c, d in terrain["blocked"])
    cells = ", ".join(f"{uid}({x},{y})" for uid, x, y in terrain["units"])
    text = (f"{rules}\n\nTerrain: x grows east, y grows south. These rectangles are blocked (the narrow column in "
            f"the middle of the map is a river, and the gaps in it are the crossings):\n{blocked}\n\n"
            f"Starting cell of every unit instance, both sides\n{cells}\n\n{BATTLE_RULES}")
    (attempt / "capabilities.txt").write_text(text)
    return text


# --- planning ------------------------------------------------------------------------------------------------

def ledger_history(path):
    """Calls and committed USD over the whole ledger, not only the current month."""
    with contextlib.closing(sqlite3.connect(path)) as db:
        calls, total = db.execute("SELECT COUNT(*), COALESCE(SUM(COALESCE(actual, reserved)), 0) FROM calls").fetchone()
    return calls, Decimal(total) / 1_000_000_000


def preflight():
    """Free, keyless check of TLS, the model ids and their list prices before any budget is reserved."""
    # python.org builds on macOS ship without a CA bundle; use the system one. Verification stays on.
    paths = ssl.get_default_verify_paths()
    if not (paths.cafile or paths.capath) and Path("/etc/ssl/cert.pem").is_file():
        os.environ["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"
    with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=60) as response:
        listed = {entry["id"]: entry["pricing"] for entry in json.load(response)["data"]}
    for model_id, prompt_price, completion_price in REAL_MODELS.values():
        if model_id not in listed:
            raise SystemExit(f"{model_id} is no longer listed by OpenRouter; update REAL_MODELS")
        now = [Decimal(listed[model_id][key]) * 1_000_000 for key in ("prompt", "completion")]
        say(f"  {model_id}: listed at ${now[0].normalize()}/${now[1].normalize()} per million tokens")
        if now[0] > Decimal(str(prompt_price)) or now[1] > Decimal(str(completion_price)):
            raise SystemExit(f"{model_id} now costs more than this script's max_price")


class CappedClient(OpenRouterClient):
    """The harness client with this demo's much smaller limits checked before every request."""

    def complete(self, model_name, prompt):
        model = self.registry.get(model_name)
        spent, reserved = self.budget.totals()
        calls, history = ledger_history(self.budget.path)
        worst = Decimal(str(model.context_tokens * model.prompt_usd_per_million
                            + model.max_output_tokens * model.completion_usd_per_million)) / 1_000_000
        say(f"  budget before call {calls + 1}: spent ${spent} + reserved ${reserved}; "
            f"this call at most ${worst}")
        if calls >= MAX_CALLS or max(spent + reserved, history) + worst > MAX_USD:
            raise SystemExit(f"Refused: the limit is {MAX_CALLS} calls and ${MAX_USD} in total ({self.budget.path})")
        if len(prompt.encode()) > model.context_tokens - 1_000:
            raise SystemExit("Refused: the prompt is larger than the input bound used for the reservation")
        return super().complete(model_name, prompt)


def plan(attempt, claim, context, capabilities, mock):
    """Real generate_plans and client. Every request body and raw response is kept in attempt/raw/."""
    scenario = parse_scenario(json.loads(claim["scenario"]))
    models = MOCK_MODELS if mock else REAL_MODELS
    sides = {model_id: side for side, (model_id, _, _) in models.items()}
    raw = attempt / "raw"
    raw.mkdir()
    real_urlopen = llm.urlopen

    def recording_urlopen(request, timeout):
        payload = json.loads(request.data)
        side = sides[payload["model"]]
        prompt = payload["messages"][0]["content"]
        (attempt / f"prompt-{side}.txt").write_text(prompt)
        write_json(raw / f"{side}-request.json", {**payload, "messages": f"see prompt-{side}.txt"})
        for private in (str(Path.home()), Path.home().name):  # nothing personal leaves this machine
            if private in prompt:
                raise SystemExit("Refused: the prompt contains a local user or path name")
        started = time.time()
        if mock:
            body = json.dumps({"model": payload["model"], "usage": {"cost": 0, "prompt_tokens": 1,
                               "completion_tokens": 1}, "choices": [{"finish_reason": "stop", "message": {
                                   "content": MOCK_PLANS[payload["model"]].read_text()}}]}).encode()
        else:
            try:
                with real_urlopen(request, timeout=timeout) as response:
                    body = response.read()
            except urllib.error.HTTPError as error:
                (raw / f"{side}-http-{error.code}.txt").write_bytes(error.read())
                raise
        (raw / f"{side}-response.json").write_bytes(body)
        say(f"  {side}: response saved after {time.time() - started:.1f} s")
        return io.BytesIO(body)

    registry = ModelRegistry([Model(m, m, "lightweight", INPUT_BOUND, pp, cp, MAX_OUTPUT)
                              for m, pp, cp in models.values()])
    if mock:
        client = OpenRouterClient(registry, budget_path=attempt / "mock-budget.sqlite3")
        key = "mock-not-a-key"
    else:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        client = CappedClient(registry, budget_path=LEDGER.resolve(), timeout=600)
        key = load_key()

    def notify(notice):  # local notifier in place of Telegram
        write_json(attempt / "invalid-plan.json", {"side": notice.side, "model": notice.model_id,
                                                  "errors": list(notice.validation_errors)})
        say(f"INVALID PLAN from {notice.model_id} ({notice.side}):")
        for error in notice.validation_errors:
            say("   ", error)

    with patch("harness.llm.urlopen", recording_urlopen), patch.dict(os.environ, {"OPENROUTER_API_KEY": key}):
        generate_plans(client, scenario, approval=approve_scenario(scenario, reviewer="local-demo-operator"),
                       context=context, models={side: claim[side + "_model"] for side in ("axis", "allies")},
                       capabilities=capabilities, output=attempt / "plans.json", notify=notify)
    return json.loads((attempt / "plans.json").read_text())


def load_key():
    if _API_KEY:
        return _API_KEY
    env_file = Path.home() / ".atl.env"
    if env_file.is_file():
        for line in env_file.read_text().splitlines():
            name, _, value = line.strip().removeprefix("export ").partition("=")
            if name.strip() == "OPENROUTER_API_KEY" and value.strip():
                return value.strip().strip("\"'")
    raise SystemExit("OPENROUTER_API_KEY is neither in the environment nor in ~/.atl.env")


# --- commands ------------------------------------------------------------------------------------------------

def run(args):
    mock = args.mock
    engine = args.engine.resolve()
    if not (engine / "bin/OpenRA.Mods.ATL.dll").is_file():
        raise SystemExit(f"Engine is not built: {engine}")
    if args.video and not (args.video.is_file() and args.video.stat().st_size):
        raise SystemExit(f"Video not found or empty: {args.video}")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    attempt = (args.out or OUT / ("mock-run" if mock else "real-run")).resolve() / f"attempt-{stamp}"
    attempt.mkdir(parents=True)
    say("attempt:", attempt)
    models = MOCK_MODELS if mock else REAL_MODELS
    scenario = scenario_dict(f"crossroads-{'mock' if mock else 'llm'}-{stamp}", mock)

    if not mock:
        preflight()

    # Everything that costs nothing happens before the first call: engine context, prompt inputs and website.
    context = json.loads(runner(engine, "--print-scenario"))
    context["scenario"] = scenario["id"]  # HANDOVER-L10 mismatch 1
    write_json(attempt / "context.json", context)
    capabilities = capabilities_text(attempt, engine, context)

    with website(attempt):
        admin = account("operator")
        with database(attempt) as db:
            db.execute("UPDATE users SET role='admin' WHERE handle='operator'")
        starts = time.strftime("%Y-%m-%dT%H:%M", time.gmtime(time.time() + 86_400 + 360))
        form(admin, "/api/admin", {"action": "card", "card": 1, "starts": starts})
        form(admin, "/api/admin", {"action": "fight", "card": 1, "slot": 0,
                                   "title": f"Local {'MOCK ' if mock else ''}demo: Crossroads",
                                   "axis": models["axis"][0], "allies": models["allies"][0],
                                   "weight": "lightweight", "scenario": json.dumps(scenario)})
        with database(attempt) as db:
            fight = db.execute("SELECT id FROM fights WHERE card=1").fetchone()[0]
        r2_put(attempt, f"maps/{MAP}.png", engine / "mods/atl/maps" / MAP / "map.png")
        form(admin, "/api/admin", {"action": "approve", "card": 1, "fight": fight, "confirm": "yes"})
        form(admin, "/api/admin", {"action": "publish", "card": 1})

        claim = ops("?action=claim")
        if not claim or claim["id"] != fight or claim["phase"] != "plans":
            raise RuntimeError(f"Expected a plans job, got {claim}")
        say("planning with", ", ".join(m for m, _, _ in models.values()))
        try:
            plans = plan(attempt, claim, context, capabilities, mock)
        except (InvalidPlanError, llm.OpenRouterError) as error:
            ops(body={"fight": fight, "phase": "plans", "error": str(error)})
            report_spend(mock)
            raise SystemExit(f"Planning failed, attempt aborted: {error}\nRaw responses: {attempt / 'raw'}")
        report_spend(mock)
        say("  site: plans", ops(body={"fight": fight, "phase": "plans", **plans}))

        # Local time travel: plans become public and the premiere is 30 minutes away.
        with database(attempt) as db:
            db.execute("UPDATE plans SET published_at=? WHERE fight=?", (int(time.time()) - 1, fight))
        set_start(attempt, fight, int(time.time()) + 1800)
        claim = ops("?action=claim")
        if not claim or claim["id"] != fight or claim["phase"] != "battle":
            raise RuntimeError(f"Expected a battle job, got {claim}")
        write_json(attempt / "claim.json", claim)
        say("running the battle")
        subprocess.run([sys.executable, "-B", "-m", "harness.battle_job", "--claim", str(attempt / "claim.json"),
                        "--seed", str(args.seed), "--engine", str(engine), "--out", str(attempt / "job")],
                       cwd=REPO, check=True, stdout=subprocess.DEVNULL)
        result = json.loads((attempt / "job/artifacts/result.json").read_text())
        say("battle: winner", result["winner"] or "draw", "|",
            ", ".join(f"{side} {v['remaining_pct']}% left" for side, v in result["sides"].items()),
            f"| {result['duration']['seconds']} s | sync_hash {result['sync_hash']}")

        form(account("viewer"), "/api/bets", {"fight": fight, "side": "allies", "stake": 10})
        form(account("rival"), "/api/bets", {"fight": fight, "side": "axis", "stake": 10})
        page = save_page(attempt, fight, "fight-page-betting.html")
        squads = [squad["id"] for side in plans.values() for squad in side["squads"]]
        shown = all(squad in page for squad in squads)
        say("fight page (betting open): plans visible =", shown)
        write_json(attempt / "summary.json", {
            "mode": "mock" if mock else "real", "fight": fight, "models": {k: v[0] for k, v in models.items()},
            "seed": args.seed, "engine": str(engine), "winner": result["winner"], "draw": result["draw"],
            "remaining_pct": {side: v["remaining_pct"] for side, v in result["sides"].items()},
            "sync_hash": result["sync_hash"], "plans_on_page": shown})
        say("replay:", attempt / "job/artifacts/replay.orarep")
        if args.video:
            release_fight(attempt, args.video.resolve())
        else:
            say("no video: the result stays private. Release later with")
            say(f"  python3 -B demo/run_e2e.py release {attempt} VIDEO.mp4")
        keep_serving(args.serve, fight)
    say("done:", attempt)


def report_spend(mock):
    if mock:
        say("  mock run: no network call, $0")
        return
    spent, reserved = OpenRouterClient(ModelRegistry([]), budget_path=LEDGER.resolve()).budget.totals()
    calls, history = ledger_history(LEDGER)
    say(f"  ledger: {calls}/{MAX_CALLS} calls, spent ${spent}, outstanding reservations ${reserved}, "
        f"all-time ${history} of ${MAX_USD}")


def release_fight(attempt, video):
    """Put the video in local R2, submit the result through the harness, and let the premiere happen."""
    fight = json.loads((attempt / "summary.json").read_text())["fight"]
    job = (attempt / "job").resolve()
    saved = job / "replay.mp4"
    if saved.exists() and saved.read_bytes() != video.read_bytes():
        raise SystemExit(f"{saved} already holds another video")
    saved.write_bytes(video.read_bytes())
    r2_put(attempt, f"replays/{fight}.mp4", saved)
    with database(attempt) as db:
        released = db.execute("SELECT 1 FROM settlements WHERE fight=?", (fight,)).fetchone()
    if released:
        raise SystemExit("This fight is already settled")
    set_start(attempt, fight, int(time.time()) + 600)
    # The harness uploads only to an https presigned URL, so the upload is skipped: local R2 already has the file.
    with patch.object(battle_media, "upload_replay", lambda video, url: None):
        payload = battle_media.stage_replay(job, f"https://local.invalid/replays/{fight}.mp4")
    say("  site: result", ops(body=json.loads(payload.read_text())))
    with database(attempt) as db:
        staged = db.execute("SELECT staged_at FROM staged_results WHERE fight=?", (fight,)).fetchone()[0]
    set_start(attempt, fight, max(staged, int(time.time())))
    time.sleep(1.5)
    ops("?action=claim")  # runs the scheduler tick, which settles the fight
    status, headers, _ = send(http_client(), f"/api/media/{fight}?kind=replay", headers={"Range": "bytes=0-99"})
    page = save_page(attempt, fight, "fight-page-released.html")
    say(f"released: replay request {status} {headers.get('content-range')}, "
        f"video on page = {'<video' in page}, result shown = {'wins' in page or 'Draw' in page}")


def keep_serving(serve, fight):
    say(f"fight page: {BASE}/fights/{fight}  (log in as viewer / {PASSWORD})")
    if serve:
        say("serving until Ctrl-C")
        with contextlib.suppress(KeyboardInterrupt):
            while True:
                time.sleep(3600)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("run")
    mode = start.add_mutually_exclusive_group(required=True)
    mode.add_argument("--mock", action="store_true", help="no network, no cost")
    mode.add_argument("--real", action="store_true", help="paid OpenRouter calls within the caps")
    start.add_argument("--engine", type=Path, default=SPIKE / "OpenRA-release")
    start.add_argument("--out", type=Path, help="directory that receives the attempt-* folder")
    start.add_argument("--seed", type=int, default=5)
    start.add_argument("--video", type=Path, help="rendered MP4 to release with the result")
    start.add_argument("--serve", action="store_true")
    later = commands.add_parser("release")
    later.add_argument("attempt", type=Path)
    later.add_argument("video", type=Path)
    later.add_argument("--serve", action="store_true")
    show = commands.add_parser("serve")
    show.add_argument("attempt", type=Path)
    args = parser.parse_args()
    if args.command == "run":
        return run(args)
    attempt = args.attempt.resolve()
    if not (attempt / "summary.json").is_file():
        raise SystemExit(f"Not a completed attempt: {attempt}")
    with website(attempt):
        if args.command == "release":
            release_fight(attempt, args.video.resolve(strict=True))
        keep_serving(args.command == "serve" or args.serve, json.loads((attempt / "summary.json").read_text())["fight"])


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # still stop the website
    main()
