"""Build and measure one Lantern 65 corner. Only the input JSON is editable."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

import build123d as bd


CLI = Path(__file__).resolve().parents[3] / "scripts/engineering.py"
OFFSET = 65 / (2 * math.sqrt(2))
STATION = bd.Pos(-OFFSET, OFFSET, 0) * bd.Rot(0, 0, -45)


def guard(radius):
    """Continuous upper band, eight windows and a fixed 0.95 mm wall."""
    outer = bd.Solid.make_cylinder(radius + 0.95, 15.30, bd.Plane((0, 0, -4.65)))
    bore = bd.Solid.make_cylinder(radius, 16.30, bd.Plane((0, 0, -5.15)))
    ring = outer.cut(bore).solids()[0]
    ring = ring.fillet(0.23, ring.edges())
    outline = bd.Wire.make_polygon([
        (14, -6.85, -3.28), (14, 4.95, -3.28), (14, 6.85, 4.10), (14, -4.95, 4.10),
    ])
    window = bd.Solid.extrude(bd.Face(outline), (8, 0, 0))
    window = window.fillet(1.75, window.edges().filter_by(bd.Axis.X))
    slots = [window.rotate(bd.Axis.Z, angle) for angle in range(0, 360, 45)]
    return ring.cut(*slots).clean().moved(STATION)


def power_lead(z):
    """Sweep the insulated lead along straight runs joined by tangent arcs."""
    points = [bd.Vector(*xyz) for xyz in [
        (3.55, -10.81, -8.20), (3.55, -10.81, -5.15), (-3.80, -3.40, -3.70),
        (-4.40, 6.70, -2.58), (-10, 10.80, -2.08), (-10, 10.80, z),
        (-5.15, 7.68, 5.65), (-5.15, 7.68, 8.70),
    ]]
    edges = []
    start = points[0]
    for i, radius in enumerate((1.40, 1.40, 1.22, 1.48, 1.45, 1.52), start=1):
        current = points[i]
        incoming = (current - points[i - 1]).normalized()
        outgoing = (points[i + 1] - current).normalized()
        offset = radius * math.tan(math.acos(incoming.dot(outgoing)) / 2)
        entry, exit_ = current - incoming * offset, current + outgoing * offset
        edges.append(bd.Edge.make_line(start, entry))
        edges.append(bd.Edge.make_tangent_arc(entry, incoming, exit_))
        start = exit_
    edges.append(bd.Edge.make_line(start, points[-1]))
    path = bd.Wire(edges)
    profile = bd.Wire.make_circle(0.35, bd.Plane(path @ 0, z_dir=path % 0))
    return bd.Solid.sweep(profile, path)


def measure(out, name, minimum):
    fixed, moving = out / "guard.step", out / f"{name}.step"
    result = subprocess.run([
        # Keep the CLI's sibling imports, but ignore Python environment and user site.
        sys.executable, "-E", "-s", "-B", CLI, "assembly-fit", fixed, moving, out / name,
        "--min-mm", str(minimum), "--runtime", sys.prefix,
    ], stdout=subprocess.PIPE, text=True, timeout=300)
    if result.returncode not in (0, 2):
        raise RuntimeError(f"Incomplete {name} check. {result.stdout}")
    report = json.loads((out / name / "fit.json").read_text())
    for role, path in (("fixed", fixed), ("moving", moving)):
        if report["inputs"][role]["sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
            raise RuntimeError(f"Unexpected input for {name} check")
    row = report["summary"]
    if row["status"] != {0: "pass", 2: "fail"}[result.returncode]:
        raise RuntimeError(f"Inconsistent {name} result")
    print(f"{name} {row['status']}  gap {row['measured_mm']:.6f} mm  "
          f"overlap {row['pairwise_overlap_mm3']:.8f} mm³")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    source = args.design.read_bytes()
    design = json.loads(source)
    bounds = {"guard_inner_radius_mm": (17, 18), "lead_bend_z_mm": (2, 4)}
    if (not isinstance(design, dict) or design.keys() != bounds.keys()
            or any(type(design[k]) not in (int, float) or not lo <= design[k] <= hi
                   for k, (lo, hi) in bounds.items())):
        parser.error(f"Expected dimensions in these ranges (mm) {bounds}")
    workspace = Path.cwd()
    if args.out.is_symlink():
        parser.error("Choose a new directory inside the workspace, not a symbolic link")
    out = args.out.resolve()
    if not out.is_relative_to(workspace):
        parser.error("Choose a new directory inside the workspace")
    try:
        out.mkdir(parents=True)
    except FileExistsError:
        parser.error("Choose a new directory to preserve the earlier run")
    (out / "design.json").write_bytes(source)
    # Enclose a full turn over the blade's installed height, including radial allowances.
    low, high = 5.141659 - 0.27, 9.438766 + 0.27
    sweep = bd.Solid.make_cylinder(16.00 + 0.27 + 0.20 + 0.45, high - low, bd.Plane((0, 0, low)))
    shapes = {"guard": guard(design["guard_inner_radius_mm"]), "sweep": sweep.moved(STATION),
              "lead": power_lead(design["lead_bend_z_mm"])}
    for name, shape in shapes.items():
        if len(shape.solids()) != 1 or not shape.is_valid or not bd.export_step(shape, out / f"{name}.step"):
            raise RuntimeError(f"Invalid {name} export")
    checks = {"sweep": measure(out, "sweep", 0.80), "lead": measure(out, "lead", 0)}
    (out / "summary.json").write_text(json.dumps(checks, indent=2, allow_nan=False) + "\n")
    return 0 if all(row["status"] == "pass" for row in checks.values()) else 2


if __name__ == "__main__":
    sys.exit(main())
