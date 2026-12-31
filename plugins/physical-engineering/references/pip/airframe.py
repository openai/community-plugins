"""Pip, a 65 mm quad layout. Dimensions in mm, front along −Y, up along Z."""

import argparse
import json
from collections import Counter
from copy import deepcopy
from math import atan2, cos, degrees, radians, sin, sqrt
from pathlib import Path

import build123d as b
import leads
import mounts
from mounts import MINT, MOTOR_HOLES, NAVY, STEEL, box, cyl, deck, named

OFFSET = 65 / sqrt(8)
ROTORS = {
    f"{end}_{side}": [sx * OFFSET, sy * OFFSET, 13.5]
    for end, sy in (("front", -1), ("rear", 1))
    for side, sx in (("left", -1), ("right", 1))
}
PARKED_DEG = {"front_left": 18, "front_right": 69, "rear_left": 41, "rear_right": 9}
# Front of the exported substrate in each layout. Negative Y points toward the nose.
FIRST_Y = -17
FINAL_Y = -7
FACE_Z = 16.4
ORANGE, IVORY, GOLD = "#FF9144", "#FFF2CC", "#FFC34E"
# CAD labels describe the view facing Pip. Betaflight uses the pilot's left/right.
# Positive pitch rises toward +Y at the +X blade tip, so the original loft turns CCW.
MOTORS = {
    "rear_left": (1, "CW"),
    "front_left": (2, "CCW"),
    "rear_right": (3, "CCW"),
    "front_right": (4, "CW"),
}


def panel(width, height, radius, front, back):
    return b.Pos(0, 0, FACE_Z) * b.Rot(X=90) * deck(width, height, radius, -back, -front)


def rotor_station():
    """Seat 3.05 + motor shoulder 8.55 + seating gap 0.20 = hub underside 11.80."""
    rim = cyl(0, 0, 10.1, 16, 17.75) - cyl(0, 0, 9, 17, 16.65)
    rim = b.fillet(rim.edges(), 0.38)
    web = b.Plane.XZ * b.Polygon(
        (4, 1.55),
        (6, 1.55),
        (17.15, 10.0),
        (17.15, 11.15),
        (5.5, 3.05),
        (4, 3.05),
        align=None,
    )
    spoke = b.extrude(web, amount=0.64, both=True)
    seat = cyl(0, 0, 1.55, 3.05, 5)
    return seat.fuse(rim, *(b.Rot(Z=a) * spoke for a in (30, 150, 270)))


def airframe():
    parts = [mounts.upper_deck()]
    station = rotor_station()
    # Taper the arm down toward the motor. Cut holes after the union so
    # no overlap with a spoke or arm can block a screw or the lead slot.
    profile = b.Plane.XZ * b.Polygon(
        (11, 4),
        (15, 4),
        (27, 1.55),
        (30, 1.55),
        (30, 3.05),
        (27, 3.05),
        (15, 5.5),
        (11, 5.5),
        align=None,
    )
    arm = b.extrude(profile, amount=1.8, both=True)
    drills = []
    for x, y, _ in ROTORS.values():
        rotation = b.Rot(Z=degrees(atan2(y, x)))
        seat = b.Pos(x, y) * rotation
        parts.extend([seat * station, rotation * arm])
        drills.extend(seat * cyl(u, v, 1, 4, 0.78) for u, v in MOTOR_HOLES)
        drills.extend([seat * cyl(0, 0, 1, 4, 1.35), seat * box(-4.5, 0, 2.6, 3.6, 1.8, 4)])
    return named(parts[0].fuse(*parts[1:]).cut(*drills).clean(), "frame", MINT)


def hood():
    """Feed the PCB from the rear against the lip. Bond at the sides and pins."""
    y = FINAL_Y
    shell = panel(23.6, 13.8, 4.0, y - 1.1, y + 13)
    shell = b.fillet(shell.edges().filter_by(b.Axis.Y, reverse=True), 0.85)
    features = []
    for side in (-1, 1):
        x = side * 11.55
        features += [cyl(x, 0, 5.5, 15.8, 1.55), cyl(x, 0, 4.1, 5.6, 0.85)]
        # Rounded ears on the top of the shell.
        ear = b.Solid.make_cone(2.7, 0.82, 4.8)
        ear = ear.fuse(b.Pos(Z=4.8) * b.Sphere(0.82))
        features.append(b.Pos(side * 7.35, 0.4, FACE_Z + 5.8) * b.Rot(Y=side * 12) * ear)
    aperture = panel(18.8, 8.65, 2.3, y - 2, y + 1)
    pocket = panel(20.4, 10.4, 2.1, y, y + 14)
    feed = box(0, 0, 10, 7, 4.8, 4)
    return named(shell.fuse(*features).cut(aperture, pocket, feed).clean(), "hood", ORANGE)


def propeller():
    """Loft twisted, swept sections. Mirroring reverses pitch without changing the envelope."""
    sections = []
    for r, sweep, chord, twist, thickness in (
        (1, 0, 1.7, 37, 0.78),
        (3, 0.1, 3.6, 32, 0.81),
        (6, 0.2, 5.1, 25, 0.69),
        (10, -0.3, 6, 20, 0.55),
        (13, -1.4, 5, 15, 0.46),
        (14.6, -2.3, 2.9, 12, 0.35),
        (15.18, -2.55, 0.35, 11, 0.18),
    ):
        t = radians(twist)
        plane = b.Plane(origin=(r, sweep, 0), x_dir=(0, cos(t), sin(t)), z_dir=(1, 0, 0))
        sections.append(b.Wire.make_ellipse(chord / 2, thickness / 2, plane))
    blade = b.Solid.make_loft(sections)
    hub = cyl(0, 0, -1.7, 1.7, 1.8)
    hub = b.fillet(hub.edges(), 0.38)
    rotor = hub.fuse(*(b.Rot(Z=a) * blade for a in (0, 120, 240)))
    return named(rotor - cyl(0, 0, -2, 2, 0.5), "prop", IVORY)


def motor():
    # 0702SE II envelope. The bell shape, tap depth and pilot projection
    # are estimates. Model the minor details only where they affect fit.
    base = cyl(0, 0, 3.05, 4.85, 4.05).fuse(cyl(0, 0, 2.4, 3.1, 0.75))
    holes = [cyl(x, y, 3, 4.75, 0.7) for x, y in MOTOR_HOLES]
    bell = cyl(0, 0, 5.65, 10.45, 4.5)
    bell = b.fillet(bell.edges(), 0.5)
    vents = [b.Rot(Z=a) * cyl(2.85, 0, 5.5, 11, 0.76) for a in range(0, 360, 60)]
    crown = b.Pos(Z=10.44) * b.Solid.make_cone(4.0, 1.0, 1.16)
    return b.Compound(
        label="motor",
        children=[
            named(base.cut(*holes), "base", NAVY),
            named(cyl(0, 0, 4.85, 5.65, 3.8), "windings", "#CA6633"),
            named(bell.fuse(crown).cut(*vents), "bell", "#4C98B6"),
            named(cyl(0, 0, 11.6, 15.8, 0.5), "shaft", STEEL),
            *mounts.motor_bolts(),
        ],
    )


def smile(front_z):
    """Front silk artwork for display only, excluded from fit measurements."""
    z = front_z + 0.16
    arc = b.Edge.make_three_point_arc((8.5, 3.2, z), (10, 2.45, z), (11.5, 3.2, z))
    stroke = b.Wire.make_circle(0.16, b.Plane(origin=arc.start_point(), z_dir=arc.tangent_at(0)))
    ink = b.Solid.sweep(stroke, arc)
    return named(
        ink.fuse(*(b.Pos(p) * b.Sphere(0.16) for p in (arc.start_point(), arc.end_point()))),
        "smile_silkscreen",
        IVORY,
    )


def build(board_path, out, controller_path):
    out.mkdir(parents=True)
    board = b.import_step(board_path)
    colors = {"eyes_PCB": NAVY, "LED_D3_0mm": GOLD, "R_0603_1608Metric": IVORY}
    expected = {"eyes_PCB": 1, "LED_D3_0mm": 2, "R_0603_1608Metric": 2}
    if Counter(part.label for part in board.children) != expected:
        raise ValueError("Expected Pip’s substrate, both LEDs and both resistors in the KiCad STEP")
    board.label = "eyes"
    substrate = next(part for part in board.children if part.label == "eyes_PCB")
    for part in board.children:
        part.color = colors[part.label]
        if part is not substrate:
            # In eyes.py, D1 and R1 sit on the left and D2 and R2 on the right.
            kind = "D" if part.label.startswith("LED") else "R"
            side = 1 if part.bounding_box().center().X < 10 else 2
            part.label = f"{kind}{side}_{part.label}"
    # Seat the exposed substrate face. KiCad omits some layers of the nominal 1.6 mm stack.
    front_z = substrate.bounding_box().max.Z

    def origin(y):
        return [-10, y + front_z, FACE_Z - 5]

    def pose(y):
        return b.Pos(*origin(y)) * b.Rot(X=90)

    face, first = pose(FINAL_Y) * board, pose(FIRST_Y) * board
    frame, helmet, prop = airframe(), hood(), propeller()
    controller, offset = mounts.controller(controller_path)
    harness, routes = leads.route(
        board_path.parent, controller_path.parent, pose(FINAL_Y), controller, front_z
    )
    equipment = [*mounts.equipment(), harness]
    saddle = next(p for p in equipment if p.label == "saddle")
    components = {
        "frame": frame,
        "hood": helmet,
        "controller": controller,
        "saddle": saddle,
        "face": face,
        "face-first": first,
        "prop": prop,
    }
    for label, shape in components.items():
        if not shape.is_valid or not b.export_step(shape, out / f"{label}.step"):
            raise ValueError(f"Invalid or unwritable {label}")
    flight = b.Compound(label="flight_stack", children=[controller, *equipment])
    if not b.export_step(flight, out / "flight-stack.step"):
        raise ValueError("Flight stack export failed")
    flight.children = []
    for label, shape in (("frame", frame), ("hood", helmet), ("saddle", saddle)):
        bounds = shape.bounding_box()
        flat = b.Pos(-bounds.center().X, -bounds.center().Y, -bounds.min.Z) * shape
        if len(flat.solids()) != 1:
            raise ValueError(f"Expected one printable solid for {label}")
        mesh = b.Mesher()
        mesh.add_shape(flat, linear_deflection=0.015, angular_deflection=0.12)
        if not mesh.meshes[0].IsManifoldAndOriented():
            raise ValueError(f"Open or misoriented mesh for {label}")
        mesh.write(out / f"{label}.stl")
    parts = [frame, helmet, controller, *equipment, face]
    for name, (x, y, z) in ROTORS.items():
        # Give each STEP occurrence its own shape so mirrored pairs keep distinct labels.
        blade = prop.mirror(b.Plane.XZ) if MOTORS[name][1] == "CW" else deepcopy(prop)
        motor_pose = b.Pos(x, y) * b.Rot(Z=degrees(atan2(y, x)))
        m = motor_pose * motor()
        m.label = "motor_" + name
        p = b.Pos(x, y, z) * b.Rot(Z=PARKED_DEG[name]) * blade
        parts.extend((m, named(p, "prop_" + name, IVORY)))
    assembly = b.Compound(label="Pip", children=parts)
    if not b.export_step(assembly, out / "assembly.step"):
        raise ValueError("Assembly export failed")
    # Adding children rebuilds a compound in its local coordinates. Restore the pose.
    face.children = [*face.children, smile(front_z)]
    face.location = pose(FINAL_Y)
    installed = controller.location
    controller.children = [*controller.children, *leads.artwork(controller_path.parent, controller)]
    controller.location = installed
    if not b.export_gltf(
        assembly,
        out / "assembly.glb",
        binary=True,
        linear_deflection=0.035,
        angular_deflection=0.15,
    ):
        raise ValueError("Preview export failed")
    poses = {
        "rotors_mm": ROTORS,
        "motors_from_above": {
            name: {"number": number, "spin": spin} for name, (number, spin) in MOTORS.items()
        },
        "controller_mm": offset,
        "controller_rotation_deg": [0, 0, 180],
        "front_left_deg": PARKED_DEG["front_left"],
        "sweep_radius_mm": 15.5,
        "face_first_mm": origin(FIRST_Y),
        "face_final_mm": origin(FINAL_Y),
        "face_rotation_deg": [90, 0, 0],
    }
    mounts.verify(out, ROTORS, routes)
    (out / "poses.json").write_text(json.dumps(poses, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("board_step", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("controller_step", type=Path)
    args = parser.parse_args()
    build(args.board_step, args.out, args.controller_step)
