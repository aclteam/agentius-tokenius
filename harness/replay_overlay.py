"""Write a timed ASS overlay for an ATL replay video."""

import argparse
import json
from pathlib import Path


def _timestamp(centiseconds: int) -> str:
    seconds, fraction = divmod(centiseconds, 100)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{seconds:02}.{fraction:02}"


def _label(text: str) -> str:
    return " ".join(text.split()).translate(str.maketrans("\\{}", "＼｛｝"))[:64]


def write_overlay(result: dict, telemetry: dict, model_names: dict[str, str], output: Path) -> None:
    """Write a HUD for a video starting at tick zero at normal playback speed."""
    if result.get("schema") != "atl-result/0" or telemetry.get("schema") != "atl-strength/1":
        raise ValueError("Expected atl-result/0 and atl-strength/1 inputs")
    left, right = sorted(result["sides"])
    if set(model_names) != {left, right} or any(not name.strip() for name in model_names.values()):
        raise ValueError("Provide a model name for each result side")
    duration = result["duration"]["ticks"]
    limit = result["duration"]["time_limit_ticks"]
    if type(duration) is not int or type(limit) is not int or not 0 < duration <= limit:
        raise ValueError("Invalid battle duration or time limit")
    samples = telemetry["samples"]
    final = {side: result["sides"][side]["remaining_permille"] for side in (left, right)}
    previous_tick = -1
    values_by_tick = {}
    for sample in samples:
        tick, values = sample["tick"], sample["remaining_permille"]
        if type(tick) is not int or not previous_tick < tick <= duration:
            raise ValueError("Telemetry ticks must be strictly increasing and within the battle")
        if set(values) != set(final) or any(type(value) is not int or not 0 <= value <= 1000 for value in values.values()):
            raise ValueError("Each strength sample must supply integer permille for both sides")
        values_by_tick[tick] = values
        previous_tick = tick
    if 0 not in values_by_tick or values_by_tick.get(duration) != final:
        raise ValueError("Telemetry must cover tick zero through the final tick and match the result")

    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1280\nPlayResY: 720\nWrapStyle: 2\n"
        "\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: HUD,DejaVu Sans,23,&H00FFFFFF,&H00FFFFFF,&H0021242B,&H00000000,"
        "-1,0,0,0,100,100,0,0,1,2,0,7,0,0,0,1\n"
        "\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    end_tick = duration + 25
    lines = [header]

    def event(start: int, end: int, text: str, *, layer: int = 0) -> None:
        lines.append(f"Dialogue: {layer},{_timestamp(start * 4)},{_timestamp(end * 4)},HUD,,0,0,0,,{text}\n")

    for side, x in ((left, 32), (right, 848)):
        event(0, end_tick, rf"{{\an7\pos({x},22)}}{_label(model_names[side])}", layer=1)
    boundaries = sorted(set(values_by_tick) | set(range(0, duration, 25)) | {end_tick})
    values = values_by_tick[0]
    for start, end in zip(boundaries, boundaries[1:]):
        values = values_by_tick.get(start, values)
        remaining = (limit - start + 24) // 25
        if start == duration:
            remaining = (limit - duration + 24) // 25
        minutes, seconds = divmod(remaining, 60)
        event(start, end, rf"{{\an8\pos(640,22)}}{minutes:02}:{seconds:02}", layer=1)
        for side, x, color in ((left, 32, "E6A353"), (right, 848, "6178F0")):
            event(start, end, rf"{{\an7\pos({x},57)\bord0\1c&H303030&\p1}}m 0 0 l 400 0 400 13 0 13")
            width = values[side] * 400 // 1000
            if width:
                event(start, end, rf"{{\an7\pos({x},57)\bord0\1c&H{color}&\p1}}m 0 0 l {width} 0 {width} 13 0 13", layer=1)
    output.write_text("".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("telemetry", type=Path)
    parser.add_argument("models", type=Path, help="JSON object mapping result-side IDs to model names")
    parser.add_argument("output", type=Path, help="Destination .ass file")
    args = parser.parse_args()
    try:
        inputs = [json.loads(path.read_text(encoding="utf-8-sig")) for path in (args.result, args.telemetry, args.models)]
        write_overlay(*inputs, args.output)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
