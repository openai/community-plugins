"""Illustrate the installed F405 at the same height in three archived frame revisions."""

import json
import math
from pathlib import Path

import build123d as b
from shapely import Point, Polygon, box, get_parts, union_all

INK, PAPER, FRAME, PCB, HIT = "#182b32", "#f8f8f4", "#148a80", "#e7ad48", "#ca392e"
PLANE_Z = 6.35  # Inside the substrate. The two resistor collisions lie above this cut.


HATCH = """<defs><pattern id="hatch" width=".29" height=".29" patternUnits="userSpaceOnUse" patternTransform="rotate(42)">
<path d="M0 0V.29" stroke="#ffccac" stroke-width=".085"/></pattern></defs>"""


def section(shape):
    """Look down with the nose up. In the STEP the nose points towards negative Y."""

    def ring(wire):
        return [(-p.X, p.Y) for p in wire.positions(deflection=0.001)]

    faces = b.section(shape, section_by=b.Plane.XY.offset(PLANE_Z)).faces()
    return union_all(
        [
            Polygon(ring(face.outer_wire()), [ring(wire) for wire in face.inner_wires()])
            for face in faces
        ]
    )


def path(shape, color):
    rings = []
    for poly in get_parts(shape.normalize()):
        if poly.area:
            for ring in (poly.exterior, *poly.interiors):
                rings.append("M" + " ".join(f"{x:.4f},{y:.4f}" for x, y in ring.coords) + "Z")
    if not rings:
        return ""
    return f'<path fill="{color}" fill-rule="evenodd" d="{"".join(rings)}"/>'


def panel(frame, board, crop, center, scale):
    """Clip to the visible aperture before exporting the section polylines."""
    x, y = center
    cx, cy, width, height = crop
    a, h = width / (2 * scale), height / (2 * scale)
    bounds = box(cx - a, cy - h, cx + a, cy + h)
    wall, pcb = frame & bounds, board & bounds
    hit = wall & pcb
    return (
        f'<g transform="translate({x} {y}) scale({scale}) translate({-cx} {-cy})">'
        + path(wall, FRAME)
        + path(pcb, PCB)
        + path(hit, HIT)
        + path(hit, "url(#hatch)")
        + "</g>"
    )


def gap_line(frame, board, report, cx, cy, scale):
    # The two posts are symmetric. Use the right one in both close-ups. Verify
    # the chosen endpoints still sit on the actual cut and span its minimum.
    closest = next(r for r in report["leaf_measurements"] if "_PCB[" in r["native_node"])
    points = [
        (abs(x), y)
        for x, y, _ in (closest["closest_frame_xyz_mm"], closest["closest_board_xyz_mm"])
    ]
    gap = report["minimum_clearance_mm"]
    if (
        abs(math.dist(*points) - gap) > 0.001
        or abs(frame.distance(board) - gap) > 0.002
        or any(s.boundary.distance(Point(p)) > 0.002 for s, p in zip((frame, board), points))
    ):
        raise ValueError("The saved 3D witness points no longer match the nose section")
    (a, b1), (c, d) = [(554 + scale * (x - cx), 212 + scale * (y - cy)) for x, y in points]
    return f"""<path d="M{a:.2f} {b1:.2f}L{c:.2f} {d:.2f}" stroke="white" stroke-width="7"/>
<path d="M{a:.2f} {b1:.2f}L{c:.2f} {d:.2f}" stroke="{INK}" stroke-width="3"/>
<g stroke="white" stroke-width="2"><circle cx="{a:.2f}" cy="{b1:.2f}" r="5.5"/>
<circle cx="{c:.2f}" cy="{d:.2f}" r="5.5"/></g>"""


def previous_edge(previous, frame, cx, cy, scale):
    """Show the old post contour only where the scallop removed material."""
    old = (previous.boundary - frame.buffer(0.001)) & box(0, cy - 2.3, cx + 2.7, cy + 2.3)
    traces = []
    for edge in get_parts(old.normalize()):
        traces.append(
            "M"
            + " ".join(
                f"{554 + scale * (x - cx):.2f},{212 + scale * (y - cy):.2f}" for x, y in edge.coords
            )
        )
    return f'<path d="{"".join(traces)}" fill="none" stroke="#597175" stroke-width="2.5" stroke-dasharray="6 5"/>'


def draw(frame, board, report, previous):
    collision = bool(report["overlap_count"])
    if (sum(p.area > 0 for p in get_parts(frame & board)), report["overlap_count"]) != (
        (4, 6) if collision else (0, 0)
    ):
        raise ValueError("Expected four substrate overlaps and two resistor hits, then none")
    cx, cy, scale = (10.4, -10.4, 34) if collision else (1.8, -20.3, 70)
    left = panel(frame, board, (0, 0, 324, 324), (178, 212), 6)
    right = panel(frame, board, (cx, cy, 380, 324), (554, 212), scale)
    w, h = 380 * 6 / scale, 324 * 6 / scale
    x, y = 178 + cx * 6 - w / 2, 212 + cy * 6 - h / 2
    line = "" if collision else gap_line(frame, board, report, cx, cy, scale)
    label = "Corner overlap" if collision else f"Nose gap   {report['minimum_clearance_mm']:.3f} mm"
    key = (
        f'<rect x="400" y="400" width="22" height="22" rx="3" fill="{HIT}"/>'
        '<text x="434" y="420">Overlap</text>'
        if collision
        else '<path d="M400 411h23" stroke="currentColor" stroke-width="3"/>'
        '<circle cx="400" cy="411" r="5"/><circle cx="423" cy="411" r="5"/>'
        '<text x="436" y="420">Nearest gap</text>'
    )
    if previous is not None:
        right += previous_edge(previous, frame, cx, cy, scale)
        key += (
            '<path d="M585 411h28" stroke="#597175" stroke-width="2.5" stroke-dasharray="6 5"/>'
            '<text x="623" y="420">Old edge</text>'
        )
    page = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 444" role="img">
<title>Lantern 65. {label}.</title>
<desc>Horizontal cut at Z = {PLANE_Z} mm, nose up. The outlined area is enlarged at right.
The cut shows the PCB substrate. Components sit above this height.</desc>
{HATCH}
<rect width="760" height="444" fill="{PAPER}"/>
<g font-family="system-ui,sans-serif" font-size="25" fill="{INK}" color="{INK}">
<g font-weight="600"><text x="16" y="32">Board section</text><text x="364" y="32">{label}</text></g>
<rect x="16" y="50" width="324" height="324" fill="white"/>
<rect x="364" y="50" width="380" height="324" fill="white"/>
{left}
{right}
{line}
<g fill="none" stroke="#aab9b6">
<rect x="16" y="50" width="324" height="324"/><rect x="364" y="50" width="380" height="324"/></g>
<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="none" stroke="white" stroke-width="5"/>
<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="none" stroke="{INK}" stroke-width="2.6"/>
<rect x="18" y="400" width="22" height="22" rx="3" fill="{FRAME}"/><text x="52" y="420">Frame</text>
<rect x="187" y="400" width="22" height="22" rx="3" fill="{PCB}"/><text x="221" y="420">Board</text>
{key}
</g></svg>
"""
    return page, right + line


def comparison(details):
    """Put the same close-ups directly in the repository and PR."""
    panels = []
    titles = ("First installation", "Four pockets", "Nose relief")
    for i, (title, (report, detail)) in enumerate(zip(titles, details, strict=True)):
        hits = report["overlap_count"]
        gap = report["minimum_clearance_mm"]
        result = f"{hits} collisions" if hits else f"{gap:.3f} mm clear"
        verdict = "Pass" if not hits and gap >= report["required_minimum_mm"] else "Fail"
        color = "#11665f" if verdict == "Pass" else "#a33222"
        panels.append(f"""<g transform="translate({24 + i * 404} 0)">
<text y="49" font-size="30" font-weight="600">{i + 1}. {title}</text>
<rect y="72" width="380" height="324" fill="white"/>
<g transform="translate(-364 22)">{detail}</g>
<text y="443">{result}</text>
<text x="380" y="443" text-anchor="end" fill="{color}" font-weight="700">{verdict}</text>
</g>""")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1236 536" role="img">
<title>One controller, three frames. Only the third meets the 0.50 mm minimum.</title>
<desc>The striped corner intersects the guard. The next two panels show the nose at the same scale.
The dashed line marks the post before the cut.</desc>
{HATCH}
<rect width="1236" height="536" fill="{PAPER}"/>
<g font-family="system-ui,sans-serif" font-size="28" fill="{INK}">
{"".join(panels)}
<rect x="24" y="483" width="24" height="24" fill="{FRAME}"/><text x="60" y="505">Frame</text>
<rect x="182" y="483" width="24" height="24" fill="{PCB}"/><text x="218" y="505">Board</text>
<path d="M352 495h48" stroke="#597175" stroke-width="3" stroke-dasharray="7 5"/>
<text x="412" y="505">Previous edge</text>
<text x="1212" y="505" text-anchor="end">Required gap   ≥   0.50 mm</text>
</g></svg>
"""


def render(kit: Path, out: Path):
    """Generate the three matching views from a verified, extracted Lantern-65 kit."""
    aircraft = kit / "Aircraft"
    controller = kit / "Flight-controller/assembly/Whoop-F405-A-mechanical.step"
    model = b.Pos(Z=6) * b.import_step(controller)
    board = section(model)
    before_scallop = None
    details = []
    for i, folder in enumerate(("intermediate-frame", "board-window-trial", "")):
        study = aircraft / "boards" / folder
        source = (study if folder else aircraft / "components") / "frame.step"
        report = json.loads((study / "pcb-frame-fit.json").read_text())
        if report["installed_board_z_translation_mm"] != 6:
            raise ValueError("Recheck the section plane after changing the controller pose")
        # The kit re-exported the final frame after the archived measurement.
        # Check each actual populated pair in 3D before drawing its 2D section.
        frame = b.import_step(source)
        gap = frame.distance(model)
        if abs(gap - report["minimum_clearance_mm"]) > 1e-6:
            raise ValueError(f"{source} has a different minimum separation")
        if not gap:
            hits = frame & model
            if (
                len(hits.solids()) != report["overlap_count"]
                or abs(hits.volume - report["overlap_volume_mm3"]) > 1e-6
            ):
                raise ValueError(f"{source} has different board intersections")
        cut = section(frame)
        svg, detail = draw(cut, board, report, before_scallop)
        details.append((report, detail))
        if folder == "board-window-trial":
            before_scallop = cut
        (out / f"fit-{i}.svg").write_text(svg, encoding="utf-8")
    return comparison(details)
