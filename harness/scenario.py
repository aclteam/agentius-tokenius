"""Read and validate version 1 ATL scenario files."""

import json
from dataclasses import dataclass
from pathlib import Path


class ScenarioError(ValueError):
    pass


@dataclass(frozen=True)
class UnitGroup:
    unit_id: str
    count: int
    start_zone: str


@dataclass(frozen=True)
class Army:
    faction_id: str
    units: tuple[UnitGroup, ...]


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    map_id: str
    time_limit_s: int
    historical_context: str
    axis: Army
    allies: Army


def _object(value, path, fields):
    if not isinstance(value, dict):
        raise ScenarioError(f"{path} must be an object")
    missing = fields - value.keys()
    if missing:
        raise ScenarioError(f"{path} is missing: {', '.join(sorted(missing))}")
    unknown = value.keys() - fields
    if unknown:
        raise ScenarioError(f"{path} has unknown fields: {', '.join(sorted(unknown))}")
    return value


def _text(value, path):
    if not isinstance(value, str) or not value.strip():
        raise ScenarioError(f"{path} must be non-empty text")
    return value


def _positive_integer(value, path):
    if type(value) is not int or value < 1:
        raise ScenarioError(f"{path} must be a positive integer")
    return value


def _army(value, path):
    army = _object(value, path, {"faction_id", "units"})
    faction_id = _text(army["faction_id"], f"{path}.faction_id")
    if not isinstance(army["units"], list) or not army["units"]:
        raise ScenarioError(f"{path}.units must be a non-empty array")

    groups = []
    for index, entry in enumerate(army["units"]):
        group_path = f"{path}.units[{index}]"
        group = _object(entry, group_path, {"unit_id", "count", "start_zone"})
        groups.append(UnitGroup(
            unit_id=_text(group["unit_id"], f"{group_path}.unit_id"),
            count=_positive_integer(group["count"], f"{group_path}.count"),
            start_zone=_text(group["start_zone"], f"{group_path}.start_zone"),
        ))
    return Army(faction_id, tuple(groups))


def _unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ScenarioError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def parse_scenario(data: object) -> Scenario:
    """Validate decoded version 1 scenario data."""
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ScenarioError("Expected scenario version 1")
    data = _object(data, "scenario", {
        "version", "id", "map_id", "time_limit_s", "historical_context", "armies"
    })
    armies = _object(data["armies"], "armies", {"axis", "allies"})
    return Scenario(
        scenario_id=_text(data["id"], "id"),
        map_id=_text(data["map_id"], "map_id"),
        time_limit_s=_positive_integer(data["time_limit_s"], "time_limit_s"),
        historical_context=_text(data["historical_context"], "historical_context"),
        axis=_army(armies["axis"], "armies.axis"),
        allies=_army(armies["allies"], "armies.allies"),
    )


def load_scenario(path: str | Path) -> Scenario:
    """Load scenario data. Map and unit references are resolved by their consumers."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_keys)
        return parse_scenario(data)
    except (UnicodeError, json.JSONDecodeError, ScenarioError) as error:
        raise ScenarioError(f"{path}: {error}") from error
