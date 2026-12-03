#!/usr/bin/env python3
"""CLI: python3 -I validate_plan.py PLAN.json [--scenario SCN.json] [--json] [--strict]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atlplan.validate import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
