#!/bin/sh
# Turn a run_battle.py output directory into a demo MP4, using the engine fork's own renderer (docker-render/).
#   demo/render.sh BATTLE_DIR [OUT.mp4]          (default OUT: BATTLE_DIR/replay.mp4, replaced if it exists)
# Env: ATL_ENGINE_DIR    engine fork (default: ../openra-spike/OpenRA-release next to this repo; only read)
#      ATL_RENDER_IMAGE  use this renderer image instead of building one from the fork
#      SCENARIO          title card text (default: the map name from result.json)
#      GERMANY_NAME, USA_NAME  model names to show on the title card, HUD and result card
#      CINEMATIC         1 (default) = title card, HUD, cinematic camera, slow motion, result card; 0 = plain
#      FX                1 = ATL cinematic world pass (keystone, tilt-shift, haze, bloom; needs a fork with it; default 0)
# The battle must come from the same engine commit as the renderer (run_battle.py --engine .../OpenRA-release);
# run_battle.py's default engine (OpenRA-runner) is older and its replays go out of sync.
# Needs docker (colima is started, and stopped again, if no daemon is running) and python3.
# The first build of the renderer image needs network; rendering itself runs with --network none, in real time.
set -eu

fail() { printf 'render: %s\n' "$*" >&2; exit 1; }

[ $# -ge 1 ] && [ $# -le 2 ] || fail 'usage: demo/render.sh BATTLE_DIR [OUT.mp4]'
HERE=$(cd "$(dirname "$0")" && pwd)
[ -d "$1" ] || fail "not a directory: $1"
BATTLE=$(cd "$1" && pwd)
OUT=${2:-$BATTLE/replay.mp4}
for f in replay.orarep map.oramap result.json; do
	[ -s "$BATTLE/$f" ] || fail "missing or empty $BATTLE/$f"
done
[ -d "$(dirname "$OUT")" ] || fail "output directory does not exist: $(dirname "$OUT")"

TMP=$(mktemp -d)
CONTAINER=''
STARTED_COLIMA=0
cleanup() {
	[ -z "$CONTAINER" ] || docker rm -f "$CONTAINER" >/dev/null 2>&1 || :
	[ "$STARTED_COLIMA" = 0 ] || colima stop >/dev/null 2>&1 || :
	rm -rf "$TMP"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

if ! docker info >/dev/null 2>&1; then
	command -v colima >/dev/null 2>&1 || fail 'no docker daemon is running'
	echo 'render: starting colima'
	STARTED_COLIMA=1
	colima start >"$TMP/colima.log" 2>&1 || { cat "$TMP/colima.log" >&2; fail 'colima did not start'; }
fi

# The renderer must run the same simulation as the battle, so the image is tagged with the fork's commit.
ENGINE=${ATL_ENGINE_DIR:-$HERE/../../openra-spike/OpenRA-release}
IMAGE=${ATL_RENDER_IMAGE:-}
if [ -z "$IMAGE" ]; then
	COMMIT=$(git -C "$ENGINE" rev-parse HEAD 2>/dev/null) || fail "engine fork not found at $ENGINE (set ATL_ENGINE_DIR)"
	DIRTY=''
	[ -z "$(git -C "$ENGINE" status --porcelain --untracked-files=no)" ] || DIRTY=-dirty
	IMAGE=openra-render:atl-$(printf '%.12s' "$COMMIT")$DIRTY
	BATTLE_COMMIT=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["runner"]["engine_commit"])' "$BATTLE/result.json")
	[ "$BATTLE_COMMIT" = "$COMMIT" ] || echo "render: warning: battle ran on engine $BATTLE_COMMIT, renderer is $COMMIT$DIRTY" >&2
	# A dirty tree is rebuilt every time (cheap when cached).
	if [ -n "$DIRTY" ] || ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
		echo "render: building $IMAGE from $ENGINE"
		docker build -f "$ENGINE/docker-render/Dockerfile" -t "$IMAGE" "$ENGINE" >"$TMP/build.log" 2>&1 ||
			{ tail -40 "$TMP/build.log" >&2; fail 'renderer image build failed'; }
	fi
fi

TITLE=${SCENARIO:-$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["map"]["base"].replace("-", " ").replace("_", " ").title())' "$BATTLE/result.json")}

# Files go in and out with `docker cp`: no bind mounts, so any host path works under colima.
MAPS="$TMP/support/maps/atl/{DEV_VERSION}"
mkdir -p "$MAPS" "$TMP/in" "$TMP/out"
cp "$BATTLE/map.oramap" "$MAPS/battle.oramap"
cp "$BATTLE/replay.orarep" "$TMP/in/replay.orarep"
chmod -R a+rX "$TMP/support" "$TMP/in"

CONTAINER=$(docker create --init --network none -e MOD=atl -e "CINEMATIC=${CINEMATIC:-1}" -e "FX=${FX:-0}" -e NAME=battle \
	-e MAX_SECONDS=5400 -e "SCENARIO=$TITLE" "$IMAGE" /tmp/in/replay.orarep)
docker cp "$TMP/support/." "$CONTAINER:/home/app/openra-support/"
docker cp "$TMP/in" "$CONTAINER:/tmp/in"

# Model names: the engine HUD only knows faction names, so patch a copy of the fork's post-process in this container.
if [ -n "${GERMANY_NAME:-}${USA_NAME:-}" ]; then
	[ "${CINEMATIC:-1}" = 1 ] || fail 'GERMANY_NAME/USA_NAME need CINEMATIC=1'
	docker cp "$CONTAINER:/usr/local/bin/cinematic-post" "$TMP/cinematic-post"
	python3 -I - "$TMP/cinematic-post" "${GERMANY_NAME:-Germany}" "${USA_NAME:-USA}" <<'EOF'
import shlex, sys
path, germany, usa = sys.argv[1:]
germany, usa = (" ".join(n.split())[:28] for n in (germany, usa))
script = open(path).read()

def sub(old, new):
    global script
    if script.count(old) != 1:
        sys.exit("render: the fork's cinematic-post.sh changed, cannot add model names (missing %r)" % old)
    script = script.replace(old, new)

cards = r"""
NG=@G@; NU=@U@
SCEN="$NG (Germany)   vs   $NU (USA)"
case "$WINNER" in Germany) BIG="$NG wins" ;; USA) BIG="$NU wins" ;; esac
PCTLINE=$(printf '%s' "$PCTLINE" | G="$NG (Germany)" U="$NU (USA)" awk '{ sub(/GERMANY/, ENVIRON["G"]); sub(/USA /, ENVIRON["U"] " "); print }')
printf '%s' "$NG" > "$T/ng.txt"; printf '%s' "$NU" > "$T/nu.txt"
NF="drawtext=expansion=none:fontfile=${FONT}:fontsize=18:fontcolor=0xf0c860:y=$((LB + 6)):enable=gte(t\,0.6)"
NAMES="$NF:textfile=${T}/ng.txt:x=112,$NF:textfile=${T}/nu.txt:x=w-72-text_w,"
""".replace("@G@", shlex.quote(germany)).replace("@U@", shlex.quote(usa))
title = '''printf '%s' "$TITLE" > "$T/t1.txt"'''
sub(title, cards + title)
sub("color=black:t=fill,format=yuv420p[m];", "color=black:t=fill,${NAMES}format=yuv420p[m];")
sub("fontsize=$((H / 6))", "fontsize=$((H / 10))")
sub("fontsize=$((H / 14)):fontcolor=white:x=(w-text_w)/2:y=h/2+$((H / 18))",
    "fontsize=$((H / 22)):fontcolor=white:x=(w-text_w)/2:y=h/2+$((H / 18))")
open(path, "w").write(script)
EOF
	docker cp "$TMP/cinematic-post" "$CONTAINER:/usr/local/bin/cinematic-post"
fi
echo 'render: playing the replay (takes about as long as the battle)'
STATUS=0
docker start -a "$CONTAINER" >"$TMP/render.log" 2>&1 || STATUS=$?
docker cp "$CONTAINER:/out/." "$TMP/out/" >/dev/null

CONSOLE="$TMP/out/battle.console.log"
die_with_log() {
	cat "$TMP/render.log" >&2
	[ ! -f "$CONSOLE" ] || tail -30 "$CONSOLE" >&2
	fail "$1"
}
if grep -q 'OUT OF SYNC' "$CONSOLE" 2>/dev/null; then
	fail 'replay went out of sync: the battle ran on a different engine than the renderer. Run the battle with
  run_battle.py --engine <openra-spike>/OpenRA-release   (or --image atl-runner:release)'
fi
[ "$STATUS" = 0 ] || die_with_log "renderer exited with status $STATUS"
grep -q 'ReplayDirector: replay ended' "$CONSOLE" || die_with_log 'replay did not play to the end'
[ -s "$TMP/out/battle.mp4" ] || die_with_log 'no MP4 was produced'
! grep -q 'post-process FAILED' "$TMP/render.log" || die_with_log 'cinematic post-process failed'

# The replay must reach the same outcome as the official result, otherwise the video shows a different battle.
python3 -I - "$BATTLE/result.json" "$CONSOLE" <<'EOF' || die_with_log 'video outcome does not match result.json'
import json, sys
official = json.load(open(sys.argv[1]))
line = next((l for l in open(sys.argv[2], errors="replace") if l.startswith("[ATL] RESULT ")), None)
if line is None:
    sys.exit("render: the replay printed no [ATL] RESULT line")
seen = json.loads(line[len("[ATL] RESULT "):])
winner = seen["winner"].lower() if seen["winner"] else None
a = (winner, {k.lower(): v["permille"] for k, v in seen["sides"].items()})
b = (official["winner"], {k: v["remaining_permille"] for k, v in official["sides"].items()})
if a != b:
    sys.exit("render: replay %s != result.json %s" % (a, b))
print("render: outcome matches result.json: winner=%s %s" % b)
EOF

cp "$TMP/out/battle.mp4" "$OUT.partial"
mv "$OUT.partial" "$OUT"
grep -E '^(duration|width|height)=' "$TMP/out/battle.summary.txt" | tr '\n' ' '
printf '\nrender: wrote %s\n' "$OUT"
