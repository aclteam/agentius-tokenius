"""Propose balanced scenario rosters and record human approval."""

import hashlib
import json
from dataclasses import asdict, dataclass
from importlib import import_module

from .llm import OpenRouterClient
from .scenario import Scenario, parse_scenario


_strict_json = import_module("engine.plan-protocol.atlplan.jsonschema_lite").loads_strict


def _digest(scenario: Scenario) -> str:
    payload = json.dumps(asdict(scenario), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ScenarioApproval:
    reviewer: str
    scenario_digest: str

    def verify(self, scenario: Scenario) -> None:
        if not self.reviewer.strip() or self.scenario_digest != _digest(scenario):
            raise ValueError("Planning requires human approval for this exact scenario")


def approve_scenario(scenario: Scenario, *, reviewer: str) -> ScenarioApproval:
    """Record an explicit reviewer decision after the armies and map are reviewed."""
    if not reviewer.strip():
        raise ValueError("A reviewer name is required")
    return ScenarioApproval(reviewer.strip(), _digest(scenario))


def propose_scenario(
    client: OpenRouterClient,
    model: str,
    scenario: Scenario,
    *,
    catalog: dict[str, dict[str, int]],
    zones: dict[str, list[str]],
    points_budget: int,
    max_point_difference: int = 0,
) -> Scenario:
    """Replace the two rosters with a single checked proposal, retaining map and factions."""
    if type(points_budget) is not int or points_budget <= 0:
        raise ValueError("Points budget must be a positive integer")
    if type(max_point_difference) is not int or not 0 <= max_point_difference < points_budget:
        raise ValueError("Point difference must be a nonnegative integer below the budget")
    factions = {"axis": scenario.axis.faction_id, "allies": scenario.allies.faction_id}
    options = {}
    for side, faction in factions.items():
        units = catalog.get(faction, {})
        if not units or any(type(points) is not int or points <= 0 for points in units.values()):
            raise ValueError(f"Faction {faction} requires unit IDs with positive point values")
        if not zones.get(side):
            raise ValueError(f"No deployment zones supplied for {side}")
        options[side] = {"faction_id": faction, "points_by_unit": units, "allowed_zones": zones[side]}
    prompt = (
        "Propose balanced armies for a simulated historical matchup. Return only a JSON object "
        'with keys "axis" and "allies". Each value has faction_id and a nonempty units array. '
        "Each unit group has unit_id, count (positive integer), and start_zone. "
        f"Aim to spend close to {points_budget} points per side without exceeding it. "
        f"Total points may differ by at most {max_point_difference}. Use only allowed units and zones.\n"
        + json.dumps({"map_id": scenario.map_id, "historical_context": scenario.historical_context,
                      "options": options}, ensure_ascii=False)
    )
    response = client.complete(model, prompt)
    proposed = parse_scenario({
        "version": 1, "id": scenario.scenario_id, "map_id": scenario.map_id,
        "historical_context": scenario.historical_context, "time_limit_s": scenario.time_limit_s,
        "armies": _strict_json(response.text),
    })
    totals = []
    for side, army in (("axis", proposed.axis), ("allies", proposed.allies)):
        if army.faction_id != factions[side]:
            raise ValueError(f"Proposal changed the faction for {side}")
        units = catalog[army.faction_id]
        total = 0
        for group in army.units:
            if group.unit_id not in units or group.start_zone not in zones[side]:
                raise ValueError(f"Proposal contains an unavailable unit or deployment zone for {side}")
            total += units[group.unit_id] * group.count
        if total > points_budget:
            raise ValueError(f"Proposal exceeds the points budget for {side}")
        totals.append(total)
    if abs(totals[0] - totals[1]) > max_point_difference:
        raise ValueError("Proposal exceeds the allowed point difference between armies")
    return proposed
