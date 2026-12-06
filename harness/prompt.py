"""Build a planning prompt from a scenario and caller-supplied rules."""

import json
from dataclasses import asdict
from typing import Literal

from .scenario import Scenario


Side = Literal["axis", "allies"]


def build_plan_prompt(
    scenario: Scenario,
    side: Side,
    *,
    rules: str,
    capabilities: str,
) -> str:
    """Return one prompt for a side, including both armies' starting zones."""
    if side not in ("axis", "allies"):
        raise ValueError("Planning side must be axis or allies")
    if not rules.strip() or not capabilities.strip():
        raise ValueError("Rules and capabilities must both be provided")

    scenario_json = json.dumps(asdict(scenario), ensure_ascii=False, indent=2)
    return (
        f"Write one complete plan for the {side} side in this simulated match.\n"
        "Return a single JSON object that follows the plan rules. "
        "Use only the listed capabilities. Omit Markdown and commentary.\n\n"
        f"Plan rules\n{rules.strip()}\n\n"
        f"Capabilities and map zones\n{capabilities.strip()}\n\n"
        f"Scenario and starting positions for both sides\n{scenario_json}"
    )
