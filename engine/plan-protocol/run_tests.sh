#!/bin/sh
# python3 stdlib only; -I keeps cwd/env out of sys.path
cd "$(dirname "$0")" && exec python3 -I tests/test_all.py "$@"
