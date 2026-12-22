"""Route the two eye leads between the pads emitted by KiCad for this build."""

import re
from math import acos, tan

import build123d as b
from mounts import named

OD = 0.65
BEND = 1.50


def land(release, project, pin, net):
    """Read one pad flash in these KiCad 9 X2 plots. Reject other plot formats."""
    plot = (release / "gerbers" / f"{project}-F_Cu.gbr").read_text()
    if "%FSLAX46Y46*%" not in plot or "%MOMM*%" not in plot:
        raise ValueError("Expected the Pip KiCad 4.6 mm front copper plot")
    matches = re.findall(
        rf"^%TO\.P,{pin}(?:,[^*]*)?\*%\n%TO\.N,/{net}\*%\nX(-?\d+)Y(-?\d+)D03\*$",
        plot,
        re.MULTILINE,
    )
    if len(matches) != 1:
        raise ValueError(f"Expected one {project} {pin} pad on {net}")
    return [int(v) * 1e-6 for v in matches[0]]


def artwork(release, controller):
    """Show Pip's 1.5 mm solder lands at the actual copper flashes in the viewer."""
    plot = (release / "gerbers/pip-fc-F_Cu.gbr").read_text()
    pads = re.findall(
        r"^%TO\.P,(TP\d+),1\*%\n%TO\.N,/[^*]+\*%\nX(-?\d+)Y(-?\d+)D03\*$",
        plot,
        re.MULTILINE,
    )
    if sorted(int(ref[2:]) for ref, _, _ in pads) != list(range(1, 24)):
        raise ValueError("Expected one copper flash at each Pip wiring pad")
    pcb = next(p for p in controller.children if p.label == "substrate")
    z = pcb.bounding_box().max.Z
    for ref, x, y in pads:
        plane = b.Plane(origin=(int(x) * 1e-6 - 0.75, int(y) * 1e-6 - 0.75, z))
        pad = b.Solid.make_box(1.5, 1.5, 0.025, plane)
        pad = pad.fillet(0.195, pad.edges().filter_by(b.Axis.Z))
        yield named(pad, ref + "_copper", "#E3B557")


def rounded_path(points):
    """Trim the straight runs for tangent circular bends of known radius."""
    corners = [b.Vector(p) for p in points]
    edges = []
    current = corners[0]
    for a, p, c in zip(corners, corners[1:], corners[2:]):
        u, v = (p - a).normalized(), (c - p).normalized()
        trim = BEND * tan(acos(u.dot(v)) / 2)
        first, last = p - u * trim, p + v * trim
        if (first - current).dot(u) <= 0 or (c - last).dot(v) <= 0:
            raise ValueError("Make room for the eye lead bend")
        edges.extend([b.Edge.make_line(current, first), b.Edge.make_tangent_arc(first, u, last)])
        current = last
    edges.append(b.Edge.make_line(current, corners[-1]))
    return b.Wire(edges)


def tube(path, radius):
    plane = b.Plane(origin=path.start_point(), z_dir=path.tangent_at(0))
    return b.Solid.sweep(b.Wire.make_circle(radius, plane), path)


def route(eye_release, fc_release, eye_pose, fc, board_front):
    """Run over the processor, up through the deck and into the rear of J1."""
    pcb = next(p for p in fc.children if p.label == "substrate")
    z = pcb.bounding_box().max.Z
    wires, records = [], []
    # The pads are in opposite order on the two boards. Cross the leads at
    # different depths in the open middle of the hood.
    for ref, pin, rail, net, side, color in (
        ("TP21", "1", "V3P3", "V3V3", 1, "#ED5047"),
        ("TP22", "2", "GND", "RETURN", -1, "#17263D"),
    ):
        px, py = land(fc_release, "pip-fc", ref + ",1", rail)
        jx, jy = land(eye_release, "eyes", "J1," + pin, net)
        start = (fc.location * b.Pos(px, py, z)).position
        end = (eye_pose * b.Pos(jx, jy, board_front + 0.20)).position
        x, y = side * 0.8, -side * 0.7
        path = rounded_path(
            [
                start + b.Vector(0, 0, 0.45),
                (start.X, start.Y, 3.1),
                (x, y, 3.1),
                (x, y, 7),
                (end.X, y, 12),
                (end.X, y, end.Z),
                (end.X, eye_pose.position.Y + 0.4, end.Z),
            ]
        )
        # Thin ends mark the exposed conductor. KiCad's mechanical STEP
        # omits the copper and solder fillet, so stop at the substrate face.
        ends = [
            b.Edge.make_line(start, path.start_point()),
            b.Edge.make_line(path.end_point(), end),
        ]
        wire = b.Compound(
            label=ref + "_to_J1_" + pin,
            children=[
                named(tube(path, OD / 2), "insulated", color),
                named(tube(ends[0], 0.1), "pad_end", "#DA8545"),
                named(tube(ends[1], 0.1), "through_hole_end", "#DA8545"),
            ],
        )
        wires.append(wire)
        records.append(
            {
                "controller": ref,
                "eye_pin": pin,
                "pad_mm": list(start),
                "tip_mm": list(end),
                "modeled_length_mm": path.length + sum(e.length for e in ends),
            }
        )
    return b.Compound(label="eye_leads", children=wires), {
        "outer_diameter_mm": OD,
        "bend_radius_mm": BEND,
        "routes": records,
    }
