"""Render OpenRA unit rules and deployment markers as L3 prompt text."""

import argparse
import re
from dataclasses import dataclass, field
from pathlib import Path


class CapabilitiesError(ValueError):
    pass


@dataclass
class _Node:
    value: str = ""
    children: dict[str, "_Node"] = field(default_factory=dict)


def _read_miniyaml(path: Path) -> dict[str, _Node]:
    root = _Node()
    stack = [(-1, root)]
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        content = re.split(r"(?<!\\)#", line, maxsplit=1)[0]
        if not content.strip():
            continue
        entry = content.lstrip(" \t")
        indent = len(content) - len(entry)
        key, separator, value = entry.partition(":")
        key = key.strip()
        if not separator or not key:
            raise CapabilitiesError(f"{path}:{number}: expected a MiniYaml key followed by ':'")
        while stack[-1][0] >= indent:
            stack.pop()
        siblings = stack[-1][1].children
        if key in siblings:
            raise CapabilitiesError(f"{path}:{number}: duplicate MiniYaml key {key}")
        node = siblings[key] = _Node(value.strip().replace(r"\#", "#"))
        stack.append((indent, node))
    return root.children


def _lookup(nodes: dict[str, _Node], name: str, kind: str) -> _Node:
    try:
        return nodes[name]
    except KeyError:
        raise CapabilitiesError(f"Unknown {kind} {name!r}") from None


def _resolved(node: _Node, name: str) -> dict[str, _Node]:
    if any(key.startswith("-") or key.partition("@")[0] == "Inherits" for key in node.children):
        raise CapabilitiesError(f"{name} must be exported as resolved OpenRA rules")
    return node.children


def _stats(nodes: dict[str, _Node], fields: tuple[str, ...]) -> list[str]:
    return [f"{key}={nodes[key].value}" for key in fields if key in nodes and nodes[key].value]


def _weapon_text(name: str, weapon: _Node) -> list[str]:
    fields = _resolved(weapon, name)
    stats = _stats(fields, ("Range", "MinRange", "ReloadDelay", "Burst", "ValidTargets"))
    lines = [f"  - Weapon {name}" + (f" ({', '.join(stats)})" if stats else "")]
    for key, warhead in fields.items():
        if key.partition("@")[0] != "Warhead":
            continue
        damage = _stats(warhead.children, ("Damage", "Spread", "ValidTargets"))
        versus = warhead.children.get("Versus")
        if versus:
            modifiers = ", ".join(f"{armor}={value.value}" for armor, value in versus.children.items())
            if modifiers:
                damage.append(f"Versus [{modifiers}]")
        if damage:
            lines.append(f"    - {key} ({warhead.value}): {', '.join(damage)}")
    return lines


def build_capabilities(
    actor_rules: Path,
    weapon_rules: Path,
    map_yaml: Path,
    *,
    unit_ids: list[str],
    zones: dict[str, str],
) -> str:
    """Render selected units and a mapping from plan zone IDs to map actor IDs."""
    if not unit_ids or not zones:
        raise CapabilitiesError("At least one unit and one deployment zone are required")
    actors = _read_miniyaml(actor_rules)
    weapons = {key.casefold(): node for key, node in _read_miniyaml(weapon_rules).items()}
    map_data = _read_miniyaml(map_yaml)
    map_actors = _lookup(map_data, "Actors", "map section").children
    lines = ["Map and deployment zones (OpenRA map cells)"]
    lines.extend(f"- {stat}" for stat in _stats(map_data, ("Title", "Tileset", "MapSize", "Bounds")))
    for zone_id, marker_id in sorted(zones.items()):
        marker = _lookup(map_actors, marker_id, "map actor")
        location = _lookup(marker.children, "Location", f"field on map actor {marker_id}").value
        if not re.fullmatch(r"-?\d+\s*,\s*-?\d+", location):
            raise CapabilitiesError(f"Map actor {marker_id!r} has invalid cell location {location!r}")
        lines.append(f"- {zone_id}: {location} (marker {marker_id})")

    lines.extend(("", "Unit capabilities (OpenRA rules values)"))
    for unit_id in sorted(set(unit_ids)):
        traits = _resolved(_lookup(actors, unit_id, "unit"), unit_id)
        lines.append(f"- {unit_id}")
        for key, trait in traits.items():
            fields = {
                "Health": ("HP",),
                "Armor": ("Type",),
                "Mobile": ("Speed", "Locomotor"),
                "RevealsShroud": ("Range",),
                "Valued": ("Cost",),
            }.get(key.partition("@")[0], ())
            stats = _stats(trait.children, fields)
            if stats:
                lines.append(f"  - {key}: {', '.join(stats)}")
            if key.partition("@")[0] == "Armament" and "Weapon" in trait.children:
                weapon_id = trait.children["Weapon"].value
                lines.extend(_weapon_text(weapon_id, _lookup(weapons, weapon_id.casefold(), "weapon")))
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--actors", type=Path, required=True, help="Resolved actor rules MiniYaml")
    parser.add_argument("--weapons", type=Path, required=True, help="Resolved weapon rules MiniYaml")
    parser.add_argument("--map", type=Path, required=True, help="Path to the unpacked map.yaml")
    parser.add_argument("--unit", action="append", required=True, help="Unit ID, repeatable")
    parser.add_argument("--zone", action="append", required=True, help="ZONE_ID=MAP_ACTOR_ID, repeatable")
    args = parser.parse_args()
    zones = {}
    for selection in args.zone:
        zone, _, marker = selection.partition("=")
        if not zone or not marker or zone in zones:
            parser.error(f"Invalid or duplicate zone mapping: {selection}")
        zones[zone] = marker
    try:
        print(build_capabilities(args.actors, args.weapons, args.map, unit_ids=args.unit, zones=zones))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
