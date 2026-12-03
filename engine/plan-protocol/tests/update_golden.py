"""Regenerate examples/golden/*.lua from examples/plans/*.json (review the diff before committing)."""
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from atlplan.compile import compile_plan  # noqa: E402
from atlplan.validate import load_json_file  # noqa: E402

scn = load_json_file(os.path.join(ROOT, "examples", "scenario.json"))
for f in sorted(glob.glob(os.path.join(ROOT, "examples", "plans", "*.json"))):
    out = os.path.join(ROOT, "examples", "golden", os.path.splitext(os.path.basename(f))[0] + ".lua")
    with open(out, "w", encoding="utf-8", newline="\n") as g:
        g.write(compile_plan(load_json_file(f), scn))
    print("wrote", out)
