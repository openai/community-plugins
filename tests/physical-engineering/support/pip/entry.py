"""Draw the diagonal section through two opposite motor axes from the exported STEP."""

import argparse
import json
from math import ceil, sqrt
from pathlib import Path

import build123d as b
from shapely import LineString


def section(part, color):
    plane = b.Plane(origin=(0, 0, 0), x_dir=(1, 1, 0), z_dir=(1, -1, 0))
    curves = []
    for face in b.section(part, section_by=plane).faces():
        paths = []
        for wire in face.wires():
            count = max(20, ceil(wire.length / 0.065))
            points = [wire.position_at(j / count) for j in range(count)]
            line = LineString([((p.X + p.Y) / sqrt(2), -p.Z) for p in points]).simplify(0.012)
            paths.append("M" + " ".join(f"{x:.3f},{y:.3f}" for x, y in line.coords) + "Z")
        curves.append(f'<path fill="{color}" fill-rule="evenodd" d="{"".join(paths)}"/>')
    if not curves:
        raise ValueError("Section missed the part")
    return "".join(curves)


def draw(model):
    checks = json.loads((model / "mounts.json").read_text())
    frame = section(b.import_step(model / "frame.step"), "#2b998e")
    board = section(b.import_step(model / "controller.step"), "#192e47")
    hit = section(b.import_step(model / "top-entry-interference.step"), "#d23c15")
    lift = checks["top_entry"]["lift_mm"]
    gap = checks["controller_entry_lower_bound_mm"]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 324" role="img">
<title>Pip in section, cut diagonally through opposite motors. The board hits the guards above its seat. It clears the frame from below.</title>
<rect width="100%" height="100%" rx="18" fill="#f0f4f0"/>
<g font-family="system-ui,sans-serif" fill="#142f31">
<g font-size="27" font-weight="650"><text x="30" y="48">Try from above</text><text x="530" y="48">Fit from below</text></g>
<g font-size="18"><text x="30" y="81">The board catches both guards in this cut.</text>
<text x="530" y="81">At least {gap:.2f} mm clear on the way up.</text></g>
<path d="M500 30V257" stroke="#c4d5ce"/>
<g transform="translate(250 231) scale(6.25)">{frame}<g transform="translate(0 {-lift})">{board}</g>{hit}
<g stroke="#d23c15" stroke-width=".38" fill="none">
<circle cx="-15.4" cy="-12.4" r="2.7"/><circle cx="15.4" cy="-12.4" r="2.7"/></g></g>
<g transform="translate(750 231) scale(6.25)">{frame}{board}</g>
<g fill="none" stroke="#192e47" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
<path d="M250 103v28m-8-8 8 8 8-8M750 267v-21m-8 8 8-8 8 8"/></g>
<g font-size="17"><circle cx="210" cy="294" r="7" fill="#2b998e"/><text x="225" y="300">Frame</text>
<circle cx="335" cy="294" r="7" fill="#192e47"/><text x="350" y="300">Flight controller</text>
<circle cx="535" cy="294" r="7" fill="#d23c15"/><text x="550" y="300">Overlap</text>
<text x="944" y="300" text-anchor="end">Diagonal section</text></g></g></svg>
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("svg", type=Path)
    args = parser.parse_args()
    args.svg.write_text(draw(args.model), encoding="utf-8")
