"""Validate a flat wiring plan and compare its intended changes to two compiled pin lists."""
from decimal import Decimal
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def coordinate(value):
    require(type(value) in (int, float, Decimal), "Use numeric coordinates in mm")
    number = Decimal(str(value))
    require(number.is_finite() and abs(number) <= 100000 and number == number.quantize(Decimal(".0001")),
            "Coordinates must be finite, within ±100000 mm and on the 0.0001 mm grid")
    return format(number.normalize(), "f") if number else "0"


def point(values):
    require(isinstance(values, list) and len(values) == 2, "A point needs [x, y]")
    return tuple(coordinate(v) for v in values)


def wiring(plan):
    """Keep exact exported net names. Every requested pin and wire segment occurs once."""
    require(isinstance(plan, dict) and set(plan) == {"connections"}
            and isinstance(plan["connections"], list) and plan["connections"], "Supply a nonempty connections list")
    expected, occupied, segments = {}, set(), set()
    for item in plan["connections"]:
        require(isinstance(item, dict) and set(item) - {"use_existing_labels"} == {"net", "pins", "paths_mm"}
                and type(item.get("use_existing_labels", False)) is bool,
                "Each connection needs net, pins and paths_mm. Optional use_existing_labels must be boolean.")
        name = item["net"]
        require(isinstance(name, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", name)
                and name not in expected, "Expected a unique simple local net name")
        require(isinstance(item["pins"], list) and len(item["pins"]) >= 2, f"{name} needs at least two pins")
        pins = set()
        for pair in item["pins"]:
            require(isinstance(pair, list) and len(pair) == 2 and
                    all(isinstance(s, str) and s and s == s.strip() for s in pair),
                    f"{name} needs [reference, pin number] string pairs")
            pin = tuple(pair)
            require(pin not in occupied, f"Pin requested more than once: {pin}")
            occupied.add(pin)
            pins.add(pin)
        expected[name] = pins
        paths = item["paths_mm"]
        require(isinstance(paths, list) and paths, f"{name} needs at least one wire path")
        for path in paths:
            require(isinstance(path, list) and len(path) >= 2, f"{name} needs two or more points per path")
            points = [point(p) for p in path]
            for a, b in zip(points, points[1:]):
                edge = tuple(sorted((a, b)))
                require(a != b and edge not in segments, f"Zero-length or repeated wire in {name}")
                segments.add(edge)
    return expected


def compare(before, after, expected):
    selected = set().union(*expected.values())
    untouched = {}
    for name, pins in before.items():
        if pins & selected:
            require(any(pins < group for group in expected.values()),
                    f"{name} already connects the requested pins or includes another pin. Review the starting sheet.")
        else:
            untouched[name] = pins
    for name, pins in expected.items():
        actual = after.get(name, set())
        require(actual == pins, f"{name} expected {sorted(pins)}, got {sorted(actual)}. Check pin coordinates.")
    require({name: pins for name, pins in after.items() if name not in expected} == untouched,
            "Wiring changed another net or its name. Check crossings and label placement.")
