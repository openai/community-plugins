"""Make the offline blade control from the built solids and the measured sweep."""

import json

import assembly_fit as fit
import build123d as bd
from shapely import Polygon, union_all


def outline(part, color, edge="none", width=0):
    vertices, faces = part.tessellate(0.01, 0.10)
    xy = [(v.X, -v.Y) for v in vertices]
    triangles = [Polygon([xy[i] for i in face]) for face in faces]
    # Close sub-pixel seams between tessellated faces before tracing their outlines.
    shadow = union_all([t for t in triangles if t.area], grid_size=0.001)
    shadow = shadow.buffer(0.006).buffer(-0.006).simplify(0.012)
    paths = []
    for poly in getattr(shadow, "geoms", [shadow]):
        for ring in (poly.exterior, *poly.interiors):
            if Polygon(ring).area > 0.001:
                paths.append("M" + " ".join(f"{x:.3f},{y:.3f}" for x, y in ring.coords) + "Z")
    return f'<path fill="{color}" stroke="{edge}" stroke-width="{width}" d="{"".join(paths)}"/>'


def face_outline(board):
    return "".join(
        outline(part, "#ffb02e" if "LED" in name else "#233549", "#243948", 0.09)
        for name, part in fit.placed_leaves(board, bd.Location(), "board")
    )


def sample(board, blade):
    # Measure the 3D solids before making any flat outlines. A plan view alone
    # cannot tell whether two parts pass above one another.
    pairs = [fit.measure_pair(a, b) for a in board.solids() for b in blade.solids()]
    gap, p, q, _ = min(pairs, key=lambda pair: pair[0])
    hits = [s for pair in pairs for s in pair[3]]
    return {
        "gap": gap,
        "points": [fit.coordinates(p), fit.coordinates(q)],
        "volume": sum(s.volume for s in hits),
    }, "".join(outline(s, "#ff503b", "#ad2619", 0.09) for s in hits)


def build(out, template):
    poses = json.loads((out / "poses.json").read_text())
    report = json.loads((out / "checks/face-front_left/fit.json").read_text())
    settings, summary = report["settings"], report["summary"]
    x, y, z = settings["translate_mm"]
    board = bd.import_step(out / "face-first.step")
    prop = bd.import_step(out / "prop.step")
    start = poses["front_left_deg"]
    data = {
        "start": start,
        "shaft": [x, -y],
        "shift": poses["face_final_mm"][1] - poses["face_first_mm"][1],
        "limit": summary["minimum_mm"],
        "sweep": {
            "gap": summary["measured_mm"],
            "volume": summary["pairwise_overlap_mm3"],
            "points": report["pairs"][0]["closest_mm"],
            "play": settings["radial_play_mm"],
        },
        "samples": [],
    }
    radius = settings["sweep_radius_mm"] + settings["radial_play_mm"]
    drawing = [
        (
            f'<circle id="sweep" cx="{x}" cy="{-y}" r="{radius}" fill="#b1dfd5" '
            'stroke="#21796d" stroke-dasharray=".5 .3" stroke-width=".09"/>'
        ),
        '<g id="blade">' + outline(bd.Pos(x, y, z) * prop, "#41b4a6", "#156b65", 0.10) + "</g>",
        '<g id="board">' + face_outline(board) + "</g>",
    ]
    for turn in range(19):
        result, patch = sample(board, bd.Pos(x, y, z) * bd.Rot(Z=start + turn) * prop)
        data["samples"].append(result)
        drawing.append(f'<g class="hit" id="hit-{turn}">{patch}</g>')
    payload = json.dumps(data, allow_nan=False, separators=(",", ":"))
    page = template.read_text(encoding="utf-8").replace("<!-- solids -->", "\n".join(drawing))
    (out / "turn.html").write_text(page.replace("/* measurements */null", payload), encoding="utf-8")
