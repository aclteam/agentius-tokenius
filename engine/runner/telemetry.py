"""Convert deterministic replay telemetry log lines into battle artifacts."""

import json
from pathlib import Path


def write_telemetry(lines, result, directory):
    sides = result["sides"]
    final_tick = result["duration"]["ticks"]
    events = []
    army_by_tick = {}
    for line in lines:
        if not line.startswith("Lua debug: [ATL_EVENT]\t"):
            continue
        _, tick_text, kind, side, *fields = line.split("\t")
        tick = int(tick_text)
        if not 0 <= tick <= final_tick or side not in sides:
            raise ValueError("Telemetry referenced a tick or side outside the battle")
        event = {"tick": tick, "kind": kind, "side": side}
        if kind == "army_value":
            value = int(fields[0])
            if not 0 <= value <= sides[side]["start_value"]:
                raise ValueError("Telemetry army value is outside its starting bounds")
            event["value"] = value
            army_by_tick.setdefault(tick, {})[side] = value
        elif kind == "unit_destroyed":
            event["unit"] = fields[0]
        elif kind == "squad_strength":
            event.update(squad=fields[0], strength_permille=int(fields[1]))
        elif kind == "zone_control":
            event.update(zone=fields[0], radius=int(fields[1]), control=fields[2])
        else:
            raise ValueError(f"Unknown battle telemetry event {kind}")
        events.append(event)

    directory = Path(directory)
    (directory / "events.json").write_text(json.dumps({"schema": "atl-events/1", "events": events}) + "\n", encoding="utf-8")
    starts = {side: data["start_value"] for side, data in sides.items()}
    if army_by_tick.get(0) != starts or not all(starts.values()):
        raise ValueError("Telemetry did not report the complete starting army values")
    samples = []
    current = starts.copy()
    for tick in sorted(army_by_tick):
        if tick == final_tick:
            break
        current.update(army_by_tick[tick])
        samples.append({"tick": tick, "remaining_permille": {
            side: 1000 * value // starts[side] for side, value in current.items()
        }})
    samples.append({"tick": final_tick, "remaining_permille": {
        side: data["remaining_permille"] for side, data in sides.items()
    }})
    (directory / "strengths.json").write_text(json.dumps({"schema": "atl-strength/1", "samples": samples}) + "\n", encoding="utf-8")
