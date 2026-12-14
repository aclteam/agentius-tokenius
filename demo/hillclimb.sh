#!/bin/sh
# Cinematic hillclimb harness: fixed battles -> render -> contact sheet -> proxy scores. See demo/hillclimb/README.md.
#   demo/hillclimb.sh run LABEL [--engine DIR] [--time-limit S] [--reuse] [--dry-run]
#   demo/hillclimb.sh score LABEL            (re-score existing results/LABEL/*.mp4)
#   demo/hillclimb.sh compare LABEL_A LABEL_B
# Default engine: ../openra-spike/OpenRA-release next to this repo (only read/built by its own scripts; never edited here).
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
exec python3 -I -B "$HERE/hillclimb/hillclimb.py" "$@"
