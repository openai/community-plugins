"""Draw the README plan views from Pip's STEP exports and three fit reports.

Run with the CAD runtime: python clearance.py pip/model pip-clearance.svg
"""

import argparse
import json
import sys
from pathlib import Path

import build123d as bd

plugin = Path(__file__).resolve().parents[4] / "plugins/physical-engineering"
sys.path[:0] = [str(plugin / "scripts"), str(plugin / "references/pip")]
from motion import face_outline, outline


def draw(model):
    def read(key):
        return json.loads((model / "checks" / key / "fit.json").read_text())

    def solid(key):
        return bd.import_step(model / (key + ".step"))

    parked, turned, final = map(read, ("parked", "turned", "face-front_left"))
    angles = [r["settings"]["rotate_deg"][2] for r in (parked, turned)]
    settings = final["settings"]
    x, y, z = settings["translate_mm"]
    radius = settings["sweep_radius_mm"] + settings["radial_play_mm"]
    poses = json.loads((model / "poses.json").read_text())
    shift = poses["face_final_mm"][1] - poses["face_first_mm"][1]
    titles = ["Park the prop", f"Turn it {angles[1] - angles[0]:g}°", f"Move the board back {shift:g} mm"]
    captions = [
        f"{parked['summary']['measured_mm']:.2f} mm to the board",
        "The blade clips the board",
        f"{final['summary']['measured_mm']:.2f} mm to the nearest LED",
    ]
    yield '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 462" width="1200" height="462" font-family="Arial, sans-serif" fill="#152e39">'
    yield "<title>Pip’s front left propeller, viewed from above. The shaded disk in the last panel includes play. Distances are measured in 3D.</title>"
    yield '<rect width="1200" height="462" rx="18" fill="#f8f7f1"/>'
    yield '<defs><clipPath id="crop"><rect x="0" y="0" width="364" height="290" rx="13"/></clipPath></defs>'
    prop = solid("prop")
    for i, report in enumerate((parked, turned, final)):
        yield f'<g transform="translate({18 + i * 400},24)">'
        yield f'<text x="4" y="23" font-size="24" font-weight="bold">{i + 1}. {titles[i]}</text>'
        yield '<g transform="translate(0,45)" clip-path="url(#crop)">'
        yield '<rect width="364" height="290" fill="#e9efec"/>'
        yield '<g transform="translate(345,-16) scale(11)">'
        if i == 2:
            yield f'<circle cx="{x}" cy="{-y}" r="{radius}" fill="#b7dcd3" stroke="#297972" stroke-dasharray=".38 .3" stroke-width=".13"/>'
        blade = bd.Pos(x, y, z) * bd.Rot(Z=angles[min(i, 1)]) * prop
        yield outline(blade, "#41b4a6", "#156b65", 0.12)
        face = solid("face" if i == 2 else "face-first")
        yield face_outline(face)
        if i == 1:
            yield outline(solid("checks/turned/interference"), "#f94836", "#b62517", 0.12)
            yield '<circle cx="-9.6" cy="16.3" r="2.1" fill="none" stroke="#c52f20" stroke-width=".18"/>'
        else:
            (a, b, _), (c, d, _) = report["pairs"][0]["closest_mm"]
            yield f'<path d="M{a:.3f},{-b:.3f} L{c:.3f},{-d:.3f}" stroke="#102839" stroke-width=".22"/>'
            for u, v in ((a, b), (c, d)):
                yield f'<circle cx="{u:.3f}" cy="{-v:.3f}" r=".28" fill="#fff" stroke="#102839" stroke-width=".13"/>'
        yield "</g></g>"
        color = ("#233549", "#ad2619", "#11665d")[i]
        yield f'<text x="4" y="367" font-size="23" fill="{color}" font-weight="bold">{captions[i]}</text></g>'
    for x, color, label in [
        (24, "#41b4a6", "Blade"),
        (155, "#233549", "Board"),
        (292, "#ffb02e", "LED"),
        (403, "#f94836", "Collision"),
        (575, "#b7dcd3", "Full turn with play"),
    ]:
        yield f'<circle cx="{x + 8}" cy="428" r="8" fill="{color}"/><text x="{x + 24}" y="435" font-size="20">{label}</text>'
    yield '<text x="1172" y="435" text-anchor="end" font-size="19">Top view · front left rotor</text></svg>'


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text("\n".join(draw(args.model)) + "\n", encoding="utf-8")
