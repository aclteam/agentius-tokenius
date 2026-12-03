#!/usr/bin/env python3
"""CLI: python3 -I compile_plan.py PLAN.json [--scenario SCN.json] [-o out.lua]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atlplan.compile import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
