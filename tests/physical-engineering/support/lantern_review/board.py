"""Show three signals on Lantern's released copper, checked against the KiCad readback."""

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

# Gerber XY in mm from board center. Label positions and camera windows use
# SVG's downward Y. These are annotations for this particular board revision.
SIGNALS = {
    "SPI1_SCK": (
        "SPI clock",
        "-12 -3 27 19",
        ("U1.21", "PA5", (-3.65, -7.175), (-6.5, 3.7)),
        ("U2.13", "AP_SCLK", (7.2, -2.1875), (10, 6.6)),
    ),
    "SPI1_MISO": (
        "Gyro data",
        "-12 -4 27 19",
        ("U2.1", "AP_SDO", (6.0375, -2.35), (10, 6.6)),
        ("U1.22", "PA6", (-3.15, -7.175), (-6.5, 11.5)),
    ),
    "MOTOR4": (
        "Motor 4",
        "-15 -16 27 19",
        ("U1.62", "PB9", (-4.65, 4.175), (-6, 0)),
        ("TP4.1", "", (1.5, 12.3), (6.3, -9.2)),
    ),
}


def plot(path):
    """Read only the straight tracks and pad flashes used in these KiCad 9 X2 files."""
    text = path.read_text()
    if "%FSLAX46Y46*%" not in text or "%MOMM*%" not in text:
        raise ValueError(f"Expected Lantern's 4.6 mm Gerber format in {path.name}")
    aperture, net, pin, start = None, "", "", None
    tools = {}
    for line in text.splitlines():
        if found := re.fullmatch(r"%ADD(\d+)(C|R|RoundRect),([^*]+)\*%", line):
            code, shape, sizes = found.groups()
            dims = list(map(float, sizes.split("X")))
            if shape == "RoundRect":
                radius = dims[0]
                width, height = [2 * (abs(d) + radius) for d in dims[1:3]]
            elif shape == "R":
                width, height = dims
                radius = 0
            else:
                width = height = dims[0]
                radius = width / 2
            tools[code] = (width, height, radius)
        elif found := re.fullmatch(r"D(\d+)\*", line):
            aperture = tools[found[1]]
        elif line.startswith("%TO.P,"):
            pin = line[6:-2].split(",")
        elif line.startswith("%TO.N,"):
            net = line[6:-2].lstrip("/")
        elif line == "%TD*%":
            pin = net = ""
        elif found := re.fullmatch(r"X(-?\d+)Y(-?\d+)D0([123])\*", line):
            end = (int(found[1]) / 1e6, -int(found[2]) / 1e6)
            if found[3] == "1":
                yield net, aperture, start, end, None
            elif found[3] == "3":
                yield net, aperture, None, end, pin
            start = end


def outline(path):
    edges = {a: b for _, _, a, b, _ in plot(path)}
    first = point = next(iter(edges))
    points = []
    while point in edges:
        points.append(f"{point[0]},{point[1]}")
        point = edges.pop(point)
    if point != first or edges:
        raise ValueError("Expected one closed Lantern board outline")
    return '<polygon points="' + " ".join(points) + '"/>'


def callout(endpoint):
    ref, _, (x, up), (tx, ty) = endpoint
    y = -up
    name = "TP4" if ref == "TP4.1" else ref.replace(".", " pin ")
    return (
        f'<path d="M{x},{y} L{tx},{ty}" stroke="#fff" stroke-width=".085"/>'
        f'<circle cx="{x}" cy="{y}" r=".35" fill="#ffc455" stroke="#fff" stroke-width=".1"/>'
        f'<rect x="{tx - 3.2}" y="{ty - 0.87}" width="6.4" height="1.74" rx=".38" fill="#fffdf5"/>'
        f'<text x="{tx}" y="{ty + 0.31}" text-anchor="middle">{name}</text>'
    )


def viewer(kit: Path) -> str:
    fc = kit / "Flight-controller"
    evidence = json.loads((fc / "evidence/independent-readback.json").read_text())
    files = fc / "fabrication/gerbers"
    base = [outline(files / "Whoop-F405-A-Edge_Cuts.gm1")]
    for x, y in evidence["excellon_npth_xy_mm"]:
        base.append(f'<circle cx="{x}" cy="{-y}" r="1.5" fill="#f8f8f4"/>')

    highlight, lengths, pins = defaultdict(list), defaultdict(dict), defaultdict(dict)
    vias = defaultdict(set)
    ends = defaultdict(Counter)
    for layer, suffix in (("B.Cu", "B_Cu.gbl"), ("F.Cu", "F_Cu.gtl")):
        for net, (w, h, r), start, (x, y), pin in plot(files / ("Whoop-F405-A-" + suffix)):
            # Each of these three routes is unbranched. Every track end must
            # meet another track, a pad, or a via flash on the same layer.
            if net in SIGNALS:
                ends[net][layer, (x, y)] += 1
                if start is not None:
                    ends[net][layer, start] += 1
            if start is not None:
                d = f"M{start[0]},{start[1]} L{x},{y}"
                base.append(f'<path d="{d}" stroke-width="{w}" class="track"/>')
                if net in SIGNALS:
                    lengths[net][layer] = lengths[net].get(layer, 0) + math.dist(start, (x, y))
                    side = "back" if layer == "B.Cu" else "front"
                    highlight[net].append(f'<path class="{side}" d="{d}"/>')
            elif layer == "F.Cu":
                if pin:
                    tag = (
                        f'<rect x="{x - w / 2:.6f}" y="{y - h / 2:.6f}" width="{w:g}" '
                        f'height="{h:g}" rx="{r:g}"/>'
                    )
                    pins[net][".".join(pin[:2])] = (",".join(pin[2:]), (x, -y))
                else:
                    tag = f'<circle cx="{x}" cy="{y}" r="{r:g}"/>'
                    vias[net].add((x, y))
                base.append(f'<g class="pad">{tag}</g>')
                if net in SIGNALS:
                    highlight[net].append(tag)

    choices = {}
    for net, (title, crop, a, b) in SIGNALS.items():
        expected = evidence["probed_nets"][net]
        if (
            pins[net] != {ref: (name, xy) for ref, name, xy, _ in (a, b)}
            or set(ends[net].values()) != {2}
            or sorted(pins[net]) != sorted(expected["pins"])
            or {k: round(v, 3) for k, v in lengths[net].items()}
            != expected["routed_length_per_layer_mm"]
            or len(vias[net]) != expected["through_vias"]
        ):
            raise ValueError(f"{net} does not match Lantern's endpoints, lengths or vias")
        holes = "".join(
            f'<circle class="via" cx="{x}" cy="{y}" r=".28"/>' for x, y in sorted(vias[net])
        )
        choices[net] = {
            "title": title,
            "crop": crop,
            "length": round(sum(lengths[net].values()), 2),
            "vias": len(vias[net]),
            "direction": f"{a[0]} ({a[1]}) → {b[0]} ({b[1]})" if b[1] else f"{a[0]} ({a[1]}) → TP4",
            "drawing": "".join(highlight[net]) + holes + callout(a) + callout(b),
        }
    template = Path(__file__).with_name("board.template.html").read_text()
    return template.replace("<!-- copper -->", "".join(base)).replace(
        "/* signals */", json.dumps(choices)
    )
