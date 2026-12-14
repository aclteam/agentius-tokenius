#!/bin/sh
# Dump full-resolution PNG stills of a battle replay (and contact sheets), without host ffmpeg.
#   demo/frames.sh stills BATTLE_DIR TICKS [OUT_DIR]   e.g. demo/frames.sh stills ~/atl-battles/007 300,1500,3000
#   demo/frames.sh sheet  VIDEO.mp4 [OUT.png]          contact sheet (every 2 s, 6 columns) using the ffmpeg inside the render image
# Env: FX=1          draw the cinematic world pass (Launch.ReplayFx); default 0 = round 1 look
#      VIDEO=1       also capture the (ungraded unless CINEMATIC=1) video while playing, to measure render wall time
#      RES           render size (default 1280x720)
#      ATL_ENGINE_DIR  engine fork worktree (default ../openra-spike/OpenRA-release); the battle must come from the same commit
#      ATL_RENDER_IMAGE  use this renderer image instead of building one from the fork
# Stills land in OUT_DIR (default BATTLE_DIR/stills-fx<0|1>) as tick-<tick>.png, full resolution, HUD included. Ticks are world ticks (25 per second of game time).
# Needs docker (colima is started, and stopped again, if no daemon is running). Rendering runs in real time with --network none;
# without VIDEO=1 the engine exits after the last still.
set -eu

fail() { printf 'frames: %s\n' "$*" >&2; exit 1; }

HERE=$(cd "$(dirname "$0")" && pwd)
[ $# -ge 2 ] || fail 'usage: demo/frames.sh stills BATTLE_DIR TICKS [OUT_DIR] | demo/frames.sh sheet VIDEO.mp4 [OUT.png]'
MODE=$1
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
	echo 'frames: starting colima'
	STARTED_COLIMA=1
	colima start >"$TMP/colima.log" 2>&1 || { cat "$TMP/colima.log" >&2; fail 'colima did not start'; }
fi

ENGINE=${ATL_ENGINE_DIR:-$HERE/../../openra-spike/OpenRA-release}
IMAGE=${ATL_RENDER_IMAGE:-}
if [ -z "$IMAGE" ]; then
	COMMIT=$(git -C "$ENGINE" rev-parse HEAD 2>/dev/null) || fail "engine fork not found at $ENGINE (set ATL_ENGINE_DIR)"
	DIRTY=''
	[ -z "$(git -C "$ENGINE" status --porcelain --untracked-files=no)" ] || DIRTY=-dirty
	IMAGE=openra-render:atl-$(printf '%.12s' "$COMMIT")$DIRTY
	if [ -n "$DIRTY" ] || ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
		echo "frames: building $IMAGE from $ENGINE"
		docker build -f "$ENGINE/docker-render/Dockerfile" -t "$IMAGE" "$ENGINE" >"$TMP/build.log" 2>&1 ||
			{ tail -40 "$TMP/build.log" >&2; fail 'renderer image build failed'; }
	fi
fi

case "$MODE" in
sheet)
	[ -s "$2" ] || fail "missing video: $2"
	VID=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
	OUT=${3:-${VID%.mp4}-sheet.png}
	CONTAINER=$(docker create --entrypoint ffmpeg "$IMAGE" -nostdin -y -loglevel error -i /tmp/in.mp4 \
		-vf 'fps=0.5,scale=426:-1,tile=6x4' -frames:v 1 /tmp/sheet.png)
	docker cp "$VID" "$CONTAINER:/tmp/in.mp4"
	docker start -a "$CONTAINER" >/dev/null
	docker cp "$CONTAINER:/tmp/sheet.png" "$OUT"
	echo "frames: wrote $OUT"
	;;
stills)
	[ $# -ge 3 ] || fail 'usage: demo/frames.sh stills BATTLE_DIR TICKS [OUT_DIR]'
	[ -d "$2" ] || fail "not a directory: $2"
	BATTLE=$(cd "$2" && pwd)
	TICKS=$3
	OUT=${4:-$BATTLE/stills-fx${FX:-0}}
	for f in replay.orarep map.oramap result.json; do
		[ -s "$BATTLE/$f" ] || fail "missing or empty $BATTLE/$f"
	done
	MAPS="$TMP/support/maps/atl/{DEV_VERSION}"
	mkdir -p "$MAPS" "$TMP/in" "$TMP/out"
	cp "$BATTLE/map.oramap" "$MAPS/battle.oramap"
	cp "$BATTLE/replay.orarep" "$TMP/in/replay.orarep"
	chmod -R a+rX "$TMP/support" "$TMP/in"
	ONLY=1; [ "${VIDEO:-0}" = 0 ] || ONLY=0
	CONTAINER=$(docker create --init --network none -e MOD=atl -e CINEMATIC="${CINEMATIC:-1}" -e NAME=battle \
		-e MAX_SECONDS=5400 -e SCENARIO=stills -e FX="${FX:-0}" -e "STILLS=$TICKS" -e STILLS_ONLY=$ONLY \
		-e "RES=${RES:-1280x720}" "$IMAGE" /tmp/in/replay.orarep)
	docker cp "$TMP/support/." "$CONTAINER:/home/app/openra-support/"
	docker cp "$TMP/in" "$CONTAINER:/tmp/in"
	echo "frames: playing the replay up to the last still (real time); FX=${FX:-0}"
	STATUS=0
	docker start -a "$CONTAINER" >"$TMP/render.log" 2>&1 || STATUS=$?
	docker cp "$CONTAINER:/out/." "$TMP/out/" >/dev/null
	grep -q 'OUT OF SYNC' "$TMP/out/battle.console.log" 2>/dev/null && fail 'replay went out of sync: run the battle on the same engine as the renderer'
	[ -d "$TMP/out/battle.stills" ] || { cat "$TMP/render.log" >&2; fail "no stills were written (exit $STATUS)"; }
	mkdir -p "$OUT"
	cp "$TMP/out/battle.stills/"*.png "$OUT/"
	[ ! -f "$TMP/out/battle.mp4" ] || cp "$TMP/out/battle.mp4" "$OUT/replay.mp4"
	grep -E '^(wall|stills|settings)' "$TMP/out/battle.summary.txt" || :
	echo "frames: wrote $(ls "$OUT"/tick-*.png | wc -l | tr -d ' ') stills to $OUT"
	;;
*) fail "unknown mode: $MODE" ;;
esac
