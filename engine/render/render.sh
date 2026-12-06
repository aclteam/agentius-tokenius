#!/bin/sh
set -eu

fail() { printf '%s\n' "$*" >&2; exit 1; }

input=${ATL_RENDER_INPUT:-/battle}
output=${ATL_RENDER_OUTPUT:-/video}
engine=${ATL_ENGINE_DIR:-/opt/openra}
camera=${ATL_REPLAY_CAMERA:-auto}
timeout_seconds=${ATL_RENDER_TIMEOUT:-7200}
export DISPLAY=:97

case "$timeout_seconds" in ''|*[!0-9]*) fail 'ATL_RENDER_TIMEOUT must be a positive number of seconds';; esac
[ "$timeout_seconds" -gt 0 ] || fail 'ATL_RENDER_TIMEOUT must be positive'
[ -s "$input/replay.orarep" ] || fail 'Missing or empty replay.orarep'
[ -s "$input/map.oramap" ] || fail 'Missing or empty map.oramap'
[ -d "$output" ] || fail 'Mount a writable output directory'
[ ! -e "$output/replay.mp4" ] || fail 'replay.mp4 already exists in the output directory'

if [ -f "$engine/bin/OpenRA.dll" ]; then
    launcher=$engine/bin/OpenRA.dll
elif [ -f "$engine/OpenRA.dll" ]; then
    launcher=$engine/OpenRA.dll
else
    fail "OpenRA.dll is missing from the runner image at $engine"
fi

scratch=$(mktemp -d "$output/.atl-render.XXXXXX")
support=$(mktemp -d)
xvfb_pid=''
capture_pid=''
cleanup() {
    if [ -n "$capture_pid" ]; then
        kill -TERM "$capture_pid" 2>/dev/null || :
        wait "$capture_pid" 2>/dev/null || :
    fi
    if [ -n "$xvfb_pid" ]; then
        kill "$xvfb_pid" 2>/dev/null || :
        wait "$xvfb_pid" 2>/dev/null || :
    fi
    rm -rf -- "$scratch" "$support"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

map_dir="$support/maps/atl/{DEV_VERSION}"
mkdir -p "$map_dir"
cp "$input/map.oramap" "$map_dir/battle.oramap"

Xvfb "$DISPLAY" -screen 0 1280x720x24 -nolisten tcp >"$scratch/xvfb.log" 2>&1 &
xvfb_pid=$!
attempt=0
until xdpyinfo -display "$DISPLAY" >/dev/null 2>&1; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 10 ] || ! kill -0 "$xvfb_pid" 2>/dev/null; then
        cat "$scratch/xvfb.log" >&2
        fail 'Xvfb failed to start'
    fi
    sleep 1
done

ffmpeg -nostdin -loglevel error -f x11grab -framerate 30 -video_size 1280x720 \
    -draw_mouse 0 -i "$DISPLAY" -an -c:v libx264 -preset fast -pix_fmt yuv420p \
    -movflags +faststart "$scratch/replay.mp4" >"$scratch/ffmpeg.log" 2>&1 &
capture_pid=$!

playback_status=0
timeout --kill-after=10 "$timeout_seconds" dotnet "$launcher" \
    "Engine.EngineDir=$engine" "Engine.SupportDir=$support" \
    Game.Mod=atl Game.Platform=Default Graphics.Mode=PseudoFullscreen \
    "Launch.Replay=$input/replay.orarep" Launch.ReplaySpeed=1 \
    "Launch.ReplayCamera=$camera" Launch.ReplayExitDelay=1 \
    Debug.CheckVersion=False Debug.SendSystemInformation=False \
    >"$scratch/playback.log" 2>&1 || playback_status=$?

capture_was_running=0
if kill -INT "$capture_pid" 2>/dev/null; then capture_was_running=1; fi
capture_status=0
wait "$capture_pid" || capture_status=$?
capture_pid=''

if [ "$playback_status" -ne 0 ] || grep -qi 'OUT OF SYNC' "$scratch/playback.log" || \
   ! grep -q 'ReplayDirector: replay ended' "$scratch/playback.log"; then
    cat "$scratch/playback.log" >&2
    fail 'Replay did not complete in sync'
fi
if [ "$capture_was_running" -ne 1 ] || { [ "$capture_status" -ne 0 ] && [ "$capture_status" -ne 255 ]; }; then
    cat "$scratch/ffmpeg.log" >&2
    fail 'Screen capture failed'
fi
codec=$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name \
    -of default=noprint_wrappers=1:nokey=1 "$scratch/replay.mp4")
[ "$codec" = h264 ] || fail 'Capture has no H.264 video stream'
ln "$scratch/replay.mp4" "$output/replay.mp4" || fail 'Could not publish replay.mp4 without overwriting an existing file'
