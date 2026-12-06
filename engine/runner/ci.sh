#!/bin/sh
# One command for "did my change break the runner or determinism?". NOT wired to any CI service: the engine fork
# has no remote. Run it by hand (or from hooks/pre-push) after every engine, mod, executor, compiler or runner change.
#
#   ci.sh [ENGINE_DIR]      env: ATL_NO_DOCKER=1 to skip the image build and docker runs
#
# Builds the engine, checks the mod yaml, builds the image and runs check_determinism.py on host and docker.
# Starts colima if docker is not reachable and stops it again afterwards.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
ENGINE=$(cd "${1:-$HERE/../../../openra-spike/OpenRA-runner}" && pwd)
if [ -d /opt/homebrew/opt/dotnet@10 ]; then
	export DOTNET_ROOT=/opt/homebrew/opt/dotnet@10/libexec PATH="/opt/homebrew/opt/dotnet@10/bin:$PATH"
fi
case "$(uname -s)-$(uname -m)" in
	Darwin-arm64) TP=osx-arm64 ;;
	Darwin-x86_64) TP=osx-x64 ;;
	Linux-aarch64) TP=linux-arm64 ;;
	*) TP=linux-x64 ;;
esac
(cd "$ENGINE" && dotnet build -c Release -nologo -p:TargetPlatform=$TP && ./utility.sh atl --check-yaml >/dev/null)

if [ -n "${ATL_NO_DOCKER:-}" ]; then
	exec python3 -I "$HERE/check_determinism.py" --engine "$ENGINE"
fi
if ! docker info >/dev/null 2>&1; then
	colima start
	trap 'colima stop' EXIT
fi
"$HERE/build_image.sh" atl-runner "$ENGINE"
python3 -I "$HERE/check_determinism.py" --engine "$ENGINE" --image atl-runner
# A longer battle that can end by annihilation, so more of the game is covered.
python3 -I "$HERE/check_determinism.py" --engine "$ENGINE" --image atl-runner --seed 7 --time-limit 240
