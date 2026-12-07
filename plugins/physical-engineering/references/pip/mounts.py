"""Pip's removable lower stack. All coordinates are installed millimetres."""

import csv
import json
from copy import deepcopy
from math import cos, dist, pi, radians, sin, sqrt

import build123d as b
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

MINT, NAVY, STEEL = "#46C6B5", "#14243E", "#91ABB5"
RUBBER = "#364556"
AXIS = 26 / sqrt(2)
FC_HOLES = [(AXIS, 0), (0, AXIS), (-AXIS, 0), (0, -AXIS)]
ESC_HOLES = [(x, y) for x in (-8, 8) for y in (-8, 8)]
MOTOR_HOLES = [(3.3 * cos(radians(a)), 3.3 * sin(radians(a))) for a in (0, 120, 240)]


def named(shape, label, color):
    shape.label, shape.color = label, color
    return shape


def cyl(x, y, lo, hi, r):
    return b.Solid.make_cylinder(r, hi - lo, b.Plane(origin=(x, y, lo)))


def box(x, y, z, w, d, h, radius=0):
    raw = b.Box(w, d, h)
    if radius:
        raw = b.fillet(raw.edges(), radius)
    return b.Pos(x, y, z) * raw


def deck(w, d, radius, lo, hi):
    return b.Pos(Z=lo) * b.extrude(b.RectangleRounded(w, d, radius), amount=hi - lo)


def diamond(lo, hi):
    # Four radial lugs carried on an open square, 26 mm between adjacent axes.
    return b.Rot(Z=45) * (deck(29, 29, 1.6, lo, hi) - deck(23, 23, 1.5, lo - 1, hi + 1))


def drill_mounts(solid):
    return solid.cut(*(cyl(x, y, -9, 6, 1.1) for x, y in FC_HOLES)).clean()


def upper_deck():
    # A cross supports the hood and connects the two small module shelves.
    rails = [diamond(4, 5.5)]
    for side in (-1, 1):
        rails.extend(
            [
                box(side * 10.25, 0, 4.75, 16.5, 3.8, 1.5),
                box(0, side * 9.8, 4.75, 6.8, 15, 1.5),
                cyl(side * 11.55, 0, 4, 5.5, 2.05),
            ]
        )
    # The diagonal arms land on the square. Keep the centre open for the face wires.
    rails += [cyl(x, y, 2, 5.5, 2.4) for x, y in FC_HOLES]
    holes = [cyl(side * 11.55, 0, 3, 6, 1) for side in (-1, 1)]
    return drill_mounts(rails[0].fuse(*rails[1:]).cut(*holes))


def saddle():
    # The four outer pillars carry the rubber isolators. Four inner posts
    # take thread-forming screws for the ESC.
    parts = [diamond(-8.4, -7.2)]
    for x, y in FC_HOLES:
        parts.append(cyl(x, y, -8.4, -1.2, 2.1))
    for x, y in ESC_HOLES:
        parts.append(cyl(x, y, -8.4, -4.5, 1.85))
    for y in (-7, 7):
        rail = box(0, y, -7.8, 23.5, 3.2, 1.2)
        # Through tunnel for a soft 2.5 × 0.35 band. The lower bridge
        # stands proud of both the ESC screws and the stack bolt heads.
        bridge = box(0, y, -9.6, 14, 3.2, 2.4)
        slot = box(0, y, -9.25, 15, 3.6, 0.9)
        # Leave two integral ribs on the fore and aft edges of this tunnel.
        parts.append(rail.fuse(bridge, box(0, y, -9.6, 12, 5.5, 2.4)).cut(slot))
    pilots = [cyl(x, y, -8.0, -4.4, 0.65) for x, y in ESC_HOLES]
    return named(drill_mounts(parts[0].fuse(*parts[1:]).cut(*pilots)), "saddle", MINT)


def screw(x, y, bearing, length, shaft, head, height, up=True):
    """Plain shaft envelope. No helical threads."""
    shank = cyl(0, 0, 0, length, shaft)
    cap = cyl(0, 0, -height, 0, head)
    slot = box(0, 0, -height, 1.3 * head, 0.28 * head, 0.8 * height)
    screw = cap.fuse(shank).cut(slot, b.Rot(Z=90) * slot)
    if not up:
        screw = b.Rot(X=180) * screw
    return b.Pos(x, y, bearing) * screw


def motor_bolts():
    return [
        named(screw(x, y, 1.55, 3, 0.69, 1.35, 0.9), f"screw_{i}", STEEL)
        for i, (x, y) in enumerate(MOTOR_HOLES, 1)
    ]


def fittings():
    parts = []
    for i, (x, y) in enumerate(FC_HOLES, 1):
        neck = cyl(x, y, 0, 0.8, 1.45)
        rubber = neck.fuse(cyl(x, y, -1.2, 0, 2.2), cyl(x, y, 0.8, 2, 2.2))
        rubber = rubber.cut(cyl(x, y, -2, 3, 1.05))
        nut = b.Pos(x, y, 5.5) * b.extrude(b.RegularPolygon(2, 6, major_radius=False), amount=1.6)
        parts.extend(
            [
                named(rubber, f"isolator_{i}", RUBBER),
                named(screw(x, y, -8.4, 16, 1, 1.9, 1.3), f"nylon_bolt_{i}", STEEL),
                named(nut.cut(cyl(x, y, 5, 8, 1.01)), f"nylon_nut_{i}", STEEL),
            ]
        )
    for i, (x, y) in enumerate(ESC_HOLES, 1):
        # Thread-forming screw represented by the pilot core inside plastic.
        fastener = screw(x, y, -3.7, 4, 0.64, 1.6, 1.1, up=False)
        parts.append(named(fastener.fuse(cyl(x, y, -4.5, -3.7, 0.8)), f"esc_screw_{i}", STEEL))
    return b.Compound(label="mounts", children=parts)


def drive():
    # Published plan size and drills. Reserve a full 5 mm for solder and parts,
    # split symmetrically around an assumed 0.8 mm substrate.
    board = box(0, 0, -4.1, 23, 27, 0.8).cut(*(cyl(x, y, -5, -3, 1) for x, y in ESC_HOLES))
    members = [named(board, "Teeny1S_outline", "#20625D")]
    for side, z in (("upper", -2.65), ("lower", -5.55)):
        keep = box(0, 0, z, 23, 27, 2.1)
        keep = keep.cut(*(cyl(x, y, -7, -1, 2.1) for x, y in ESC_HOLES))
        members.append(named(keep, f"{side}_allowance", NAVY))
    return b.Compound(label="esc", children=members)


def module(name, y, w, d, h, color):
    # Whole module envelope including the flat receiver antenna. Check the
    # underside and solder joints on a sample before choosing the final pad.
    return b.Compound(
        label=name,
        children=[
            named(box(0, y, 5.75, 6, 6, 0.5), "insulating_pad", STEEL),
            named(box(0, y, 6 + h / 2, w, d, h), name + "_envelope", color),
        ],
    )


def cell():
    pack = named(box(0, 0, -14.3, 11, 63.5, 6.4, 0.85), "LAVA_300", "#344255")
    parts = [pack]
    for i, y in enumerate((-7, 7), 1):
        parts.append(named(box(0, y, -10.95, 10, 3, 0.3), f"grip_{i}", RUBBER))
        # Wrap from the tunnel around the narrower cell. This represents
        # the installed section, not the length of an unstretched band.
        inside = b.Polygon(
            (-7.15, -9.7),
            (7.15, -9.7),
            (7.15, -10.95),
            (5.48, -17.5),
            (-5.48, -17.5),
            (-7.15, -10.95),
            align=None,
        )
        inside = b.fillet(inside.vertices(), 0.15)
        belt = b.Plane.XZ * (b.offset(inside, 0.35) - inside)
        band = b.Pos(Y=y) * b.extrude(belt, amount=1.25, both=True)
        parts.append(named(band, f"band_{i}", "#E89038"))
    return b.Compound(label="cell", children=parts)


def equipment():
    return [
        saddle(),
        drive(),
        fittings(),
        cell(),
        module("receiver", 9, 11, 10, 3, "#375A75"),
        module("boost", -9, 11.43, 8.89, 2.54, "#49894D"),
    ]


def controller(path):
    """Copy each placement ID onto its KiCad solid before rotating into the frame."""
    model = b.import_step(path)
    with path.with_name("placements.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    labels = {row["Ref"] for row in rows}
    if len(labels) != len(rows) or not {"U1", "U2", "U3", "U4", "Y1"} <= labels:
        raise ValueError("Expected the populated Pip controller placement table")
    boards = [p for p in model.children if p.label.endswith("_PCB")]
    if len(boards) != 1:
        raise ValueError("Expected one KiCad controller substrate")
    board = named(boards[0], "substrate", "#187764")
    # STEP and the placement file both use +Y up here. Repeated packages
    # share a model name, so match origins instead of guessing by file order.
    for part in model.children:
        if part is board:
            continue
        xy = tuple(part.location.position)[:2]
        hits = [
            row
            for row in rows
            if row["Side"] == "top" and dist(xy, [float(row["PosX"]), float(row["PosY"])]) < 0.01
        ]
        if len(hits) != 1:
            raise ValueError(f"Missing or ambiguous controller placement at {xy}")
        row = hits[0]
        rows.remove(row)
        if part.label != row["Package"].replace(".", "_"):
            raise ValueError(f"Unexpected controller STEP package at {xy}")
        ref = row["Ref"]
        color = {"U": "#192237", "Y": STEEL, "C": "#C59865", "R": "#344255"}[ref[0]]
        named(part, ref + "_" + part.label, color)
        # A model can contain separate package and terminal solids. Give every
        # child a distinct name for lookup in the STEP and GLB trees.
        for i, child in enumerate(part.children, 1):
            child.label = f"body_{i}"
            child.color = color if i == 1 else STEEL
    if rows:
        raise ValueError(f"Missing controller STEP models for {[r['Ref'] for r in rows]}")
    if not 0.65 < board.bounding_box().size.Z <= 0.80001:
        raise ValueError("Check the controller thickness against the 0.8 mm isolator groove")
    # KiCad's front arrow points along STEP +Y. Turn the board so it points
    # toward Pip's nose and seat its underside at the lower rubber lip.
    model.label = "flight_controller"
    offset = [0, 0, -board.bounding_box().min.Z]
    return b.Pos(*offset) * b.Rot(Z=180) * model, offset


def bores(shape, radius, height):
    """Measure complete cylindrical walls spanning the specified grip."""
    result = []
    for face in shape.faces().filter_by(b.GeomType.CYLINDER):
        axis = face.axis_of_rotation
        if abs(abs(axis.direction.Z) - 1) > 1e-6 or abs(face.radius - radius) > 1e-5:
            continue
        if abs(face.area - 2 * pi * radius * height) < 1e-4:
            result.append([axis.position.X, axis.position.Y])
    return sorted(result)


def registration(shape, radius, height, axes):
    measured = bores(shape, radius, height)
    if len(measured) != len(axes):
        raise ValueError(f"Expected {len(axes)} bores of radius {radius} mm on {shape.label}")
    error = max(min(dist(a, b) for a in measured) for b in axes)
    if error > 0.01:
        raise ValueError(f"Mount holes on {shape.label} are off centre by {error:.4f} mm")
    return {"centers_mm": measured, "diameter_mm": 2 * radius, "max_offset_mm": error}


def try_from_above(out, frame, controller):
    """Try lowering the populated controller through the empty prop guards."""
    raised = b.Pos(Z=12) * controller
    # Keep the entire pair for inspection. The red solids alone show the
    # material that would have to disappear at this point on the path.
    common = BRepAlgoAPI_Common(frame.wrapped, raised.wrapped)
    if not common.IsDone() or common.Shape().IsNull():
        raise ValueError("The top entry intersection could not be computed")
    hits = b.Compound.cast(common.Shape()).solids()
    pair = b.Compound(label="top_entry", children=[deepcopy(frame), raised])
    if not b.export_step(pair, out / "top-entry.step"):
        raise ValueError("Cannot write the top entry study")
    if hits:
        overlap = named(b.Compound(hits), "blocked", "#E5412A")
        if not overlap.is_valid or not b.export_step(overlap, out / "top-entry-interference.step"):
            raise ValueError("Cannot write the interference geometry")
    return {
        "lift_mm": 12,
        "intersections": len(hits),
        "volume_mm3": sum(p.volume for p in hits),
    }


def installed(parent, child):
    """Read a direct child at its assembled position, without duplicating the tree."""
    return b.Compound.cast(child.wrapped.Located((parent.location * child.location).wrapped))


def verify(out, rotors, routes):
    """Check registration and entry from below using the exported STEP geometry."""
    frame, hood, saddle = (b.import_step(out / f"{n}.step") for n in ("frame", "hood", "saddle"))
    stack = b.import_step(out / "flight-stack.step")
    fc = next(p for p in stack.children if p.label == "flight_controller")
    esc = next(p for p in stack.children if p.label == "esc")
    pcb = fc.location * next(p for p in fc.children if p.label == "substrate")
    motor_axes = []
    for x, y, _ in rotors.values():
        # Each motor seat rotates with its arm. Its first screw points outwards.
        length = sqrt(x * x + y * y)
        motor_axes.extend(
            (x + (x * u - y * v) / length, y + (y * u + x * v) / length) for u, v in MOTOR_HOLES
        )
    mounts = {
        "motor_seats": registration(frame, 0.78, 1.5, motor_axes),
        "controller": registration(pcb, 1.5, pcb.bounding_box().size.Z, FC_HOLES),
        "frame": registration(frame, 1.1, 3.5, FC_HOLES),
        "saddle": registration(saddle, 1.1, 7.2, FC_HOLES),
        "esc": registration(esc, 1, 0.8, ESC_HOLES),
        "esc_pilots": registration(saddle, 0.65, 3.5, ESC_HOLES),
    }
    # Enclose each populated part in a box extended down below the frame.
    # Passing these larger volumes establishes the whole straight approach,
    # including the corners that would snag on the guards from above.
    low = frame.bounding_box().min.Z - 10
    gaps = []
    for part in fc.children:
        shape = installed(fc, part)
        bounds = shape.bounding_box()
        swept = b.Solid.make_box(
            bounds.size.X,
            bounds.size.Y,
            bounds.max.Z - low,
            b.Plane(origin=(bounds.min.X, bounds.min.Y, low)),
        )
        gaps.append(swept.distance_to(frame))
    if min(gaps) < 0.5:
        raise ValueError("The controller needs 0.50 mm to the bare frame on the way up")
    # A straight gauge across the two feed openings. Leads, terminations
    # and bends beyond the openings still need a dry fit.
    gauge = box(0, 0, 8, 3, 2, 10)
    wires = next(p for p in stack.children if p.label == "eye_leads")
    empty = [frame, hood, *(p for p in stack.children if p is not wires)]
    opening = min(gauge.distance_to(shape) for shape in empty)
    # The copper plot gives the intended pin numbers. Check the exposed
    # conductors also line up with the holes in the installed mechanical file.
    eyes = b.import_step(out / "face.step")
    holes = [
        f.axis_of_rotation.position
        for f in eyes.faces().filter_by(b.GeomType.CYLINDER)
        if abs(f.radius - 0.4) < 1e-6 and abs(f.axis_of_rotation.direction.Y) > 0.99999
    ]
    for wire in wires.children:
        tail = next(p for p in wire.children if p.label == "through_hole_end").bounding_box()
        if not any(dist((tail.center().X, tail.center().Z), (p.X, p.Z)) < 0.01 for p in holes):
            raise ValueError("Eye lead misses its 0.8 mm through hole")
        if wire.distance_to(pcb) > 1e-6:
            raise ValueError("Eye lead misses the controller surface")
    routes["package_gap_mm"] = min(
        wires.distance_to(installed(fc, p)) for p in fc.children if p.label != "substrate"
    )
    routes["frame_gap_mm"] = wires.distance_to(frame)
    routes["hood_gap_mm"] = wires.distance_to(hood)
    routes["between_leads_mm"] = wires.children[0].distance_to(wires.children[1])
    if (
        min(
            routes[k] for k in ("package_gap_mm", "frame_gap_mm", "hood_gap_mm", "between_leads_mm")
        )
        < 0.25
    ):
        raise ValueError("The eye leads need 0.25 mm to the packages, frame, hood and each other")
    if opening < 0.25:
        raise ValueError("The 3 × 2 mm eye lead gauge no longer clears the deck and hood")
    # The driver sits directly below the controller. Include its reserved
    # component height when checking the gap available for assembly.
    driver_gap = fc.distance_to(esc)
    if driver_gap < 0.5:
        raise ValueError("The controller needs 0.50 mm to the motor driver envelope")
    record = {
        "mounts": mounts,
        "controller_to_frame_mm": fc.distance_to(frame),
        "controller_to_esc_mm": driver_gap,
        "top_entry": try_from_above(out, frame, fc),
        "controller_entry_lower_bound_mm": min(gaps),
        "eye_leads": routes,
        "eye_feed_gauge_mm": [3, 2],
        "eye_feed_clearance_mm": opening,
        "print_volumes_mm3": {
            name: part.volume
            for name, part in (("frame", frame), ("hood", hood), ("saddle", saddle))
        },
    }
    (out / "mounts.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
