"""Create original port-shift solids and measure reopened STEP with Physical Engineering.

Run with the prepared PE interpreter. This is offline engineering test tooling,
not part of the installed NX runtime. No NX, production CAD or customer data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import build123d as b
import OCP

ROOT = Path(__file__).resolve().parents[3]
PE = ROOT / 'plugins' / 'physical-engineering' / 'scripts'
sys.path.insert(0, str(PE))
from assembly_fit import inspect, inventory  # noqa: E402


# The ECAD revision is fixed. Each proposal changes the mounted panel only.
PANELS = {'a': (13, 0), 'b': (13, 2), 'wide': (16, 0), 'limit': (13, 1), 'contact': (13, 0.5)}
BOARDS = {'a': 0, 'b': 2}
TESTS = [('baseline', 'a', 'a'), ('shifted', 'a', 'b'), ('corrected', 'b', 'b'),
         ('wide', 'wide', 'b'), ('limit', 'limit', 'b'), ('contact', 'contact', 'b')]
MINIMUM = 0.5
STAMP = '2026-12-12T00:00:00'  # Fixed fixture identifier, not the test execution time.


def part(shape, label, color):
    shape.label = label
    shape.color = b.Color(*color)
    return shape


def through_y(x, z, radius, end):
    return b.Pos(x, (end - 1) / 2, z) * b.Rot(X=-90) * b.Cylinder(radius, end + 1)


def panel(width, offset):
    stock = b.Pos(0, 1, 0) * b.Box(48, 2, 20)
    stock = b.fillet(stock.edges().filter_by(b.Axis.Y), radius=3)
    stock -= b.Pos(offset, 1, 0) * b.Box(width, 4, 8)
    for x in (-19, 19):
        stock -= through_y(x, 0, 1.6, 3)
        stock -= through_y(x, 0, 2.8, .6)
    stock -= through_y(-12, 6, 1, 3)
    return part(stock, 'Panel', (.27, .36, .49))


def board(offset):
    pcb = b.Pos(0, 18, -2.8) * b.Box(36, 24, 1.6)
    pcb = b.fillet(pcb.edges().filter_by(b.Axis.Z), radius=2)
    for x in (-15, 15):
        for y in (9, 27):
            pcb -= b.Pos(x, y, -2.8) * b.Cylinder(1.2, 3)
    members = [part(pcb, 'PCB', (.035, .29, .27))]

    # The face details end in front of the wall. Its entire thickness sees
    # exactly a 10 by 4 mm rectangular connector keepout, with no fillets.
    nose = b.Pos(offset, 5.1, 0) * b.Box(10, 13.8, 4)
    slit = b.Pos(offset, -1.6, 0) * b.Box(8.8, 2, 2.8)
    nose -= b.fillet(slit.edges().filter_by(b.Axis.Y), radius=1.2)
    nose += b.Pos(offset, -1.025, 0) * b.Box(6.8, 1.05, .5)
    members.append(part(nose, 'J1', (.76, .80, .84)))

    driver = b.Pos(0, 20, -1.4) * b.Box(8, 8, 1.2)
    driver -= b.Pos(-2.9, 17.1, -.75) * b.Cylinder(.45, .4)
    members.append(part(driver, 'U1', (.13, .14, .17)))
    for i, y in enumerate((16, 21), 1):
        members.append(part(b.Pos(10, y, -1.3) * b.Box(2, 3.2, 1.4),
                            f'C{i}', (.78, .62, .45)))
    gold = (.94, .68, .23)
    for i, y in enumerate((14, 17, 20, 23), 1):
        members.append(part(b.Pos(-10, y, -1.96) * b.Cylinder(.9, .08), f'TP{i}', gold))
    for i in range(8):
        members.append(part(b.Pos(offset + i - 3.5, 13.2, -1.96) * b.Box(.65, 1.6, .08),
                            f'J1-pad-{i + 1}', gold))
    return b.Compound(label='Controller', children=members)


def order_styles(path):
    """OCCT iterates the color map in memory order. Stabilize this exporter's style IDs only."""
    text = path.read_text(encoding='ascii')
    name = 'MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION'
    first = re.search(r'^#(\d+) = ' + name, text, re.MULTILINE)
    if first is None:
        raise ValueError('No STEP appearance data')
    prefix = text[:first.start()]
    styles, sep, footer = text[first.start():].partition('ENDSEC;')
    entries = {int(k): v for k, v in re.findall(r'^#(\d+) = ([^;]*);', styles, re.MULTILINE)}
    roots = [k for k, value in entries.items() if value.startswith(name)]
    ids = {}

    def relabel(match):
        old = int(match.group(1))
        if old in entries and old not in ids:
            ids[old] = int(first.group(1)) + len(ids)
            re.sub(r'#(\d+)', relabel, entries[old])
        return '#' + str(ids.get(old, old))

    # Each presentation has a unique representation context from the stable geometry block.
    for root in sorted(roots, key=lambda k: int(re.findall(r'#(\d+)', entries[k])[-1])):
        re.sub(r'#(\d+)', relabel, f'#{root}')
    if not sep or len(ids) != len(entries) or len(entries) != styles.count(';'):
        raise ValueError('Unexpected STEP style graph')
    output = [f'#{new} = ' + re.sub(r'#(\d+)', relabel, entries[old]) + ';\n'
              for old, new in ids.items()]
    path.write_bytes((prefix + ''.join(output) + sep + footer).encode('ascii'))


def verify_bores(opened):
    """Check actual circular wall positions and depths. A mirrored part has the same volume."""
    if opened.label == 'Panel':
        # Cylinder signatures are (center X, center Z, radius, Y start, Y end).
        axis = 1
        expected = [(-12, 6, 1, 0, 2)]
        for x in (-19, 19):
            expected.extend([(x, 0, 2.8, 0, .6), (x, 0, 1.6, .6, 2)])
    else:
        opened = next(c for c in opened.children if c.label == 'PCB')
        axis = 2
        expected = [(x, y, 1.2, -3.6, -2) for x in (-15, 15) for y in (9, 27)]
    extracted = []
    for face in opened.faces().filter_by(b.GeomType.CYLINDER):
        bbox = face.bounding_box()
        low, high = tuple(bbox.min)[axis], tuple(bbox.max)[axis]
        # Ignore the quarter-cylinders at the rounded outside corners.
        if math.isclose(face.area, math.tau * face.radius * (high - low), abs_tol=1e-5):
            x, y, z = bbox.center()
            signature = (x, z if axis == 1 else y, face.radius, low, high)
            extracted.append(tuple(round(v, 6) for v in signature))
    if sorted(extracted) != sorted(expected):
        raise ValueError(f'Unexpected {opened.label} bores: {extracted!r}')


def write_step(model, dest):
    # Use one wall solid or one board assembly, in the same installed frame.
    b.export_step(model, dest, write_pcurves=False, timestamp=STAMP)
    order_styles(dest)
    data = inventory(dest)
    if data['issues']:
        raise ValueError(f"{dest.name}: {data['issues']}")
    opened = b.import_step(dest)
    verify_bores(opened)
    if not math.isclose(opened.volume, model.volume, abs_tol=1e-5):
        raise ValueError(f'{dest.name}: volume changed through STEP')
    return {**{k: data[k] for k in ('sha256', 'solid_count', 'bounds_mm')},
            'volume_mm3': round(opened.volume, 6)}


def measure(folder, name, p, q):
    fixed, moving = f'step/panel-{p}.step', f'step/board-{q}.step'
    width, center = PANELS[p]
    margin = (width - 10) / 2 - abs(BOARDS[q] - center)
    report = inspect(folder / fixed, folder / moving, {'min_mm': MINIMUM})
    summary = report['summary']
    closest = report['pairs'][0]
    if (not closest['moving'].endswith('/J1[1]')
            or not math.isclose(summary['measured_mm'], max(0, margin), abs_tol=1e-6)
            or not math.isclose(summary['pairwise_overlap_mm3'], max(0, -margin) * 4 * 2, abs_tol=1e-6)
            or (summary['status'] == 'pass') != (margin >= MINIMUM)):
        raise ValueError(f'Unexpected fit for {name}: {summary!r}, {closest!r}')
    return dict(id=name, panel=fixed, board=moving, opening_width_mm=width,
                opening_x_mm=center, connector_x_mm=BOARDS[q], signed_margin_mm=margin,
                measured_mm=round(summary['measured_mm'], 7), status=summary['status'],
                overlap_count=summary['overlap_count'], overlap_mm3=round(summary['pairwise_overlap_mm3'], 7),
                closest_mm=closest['closest_mm'], limiting_pair=[closest['fixed'], closest['moving']])


def generate(folder):
    (folder / 'step').mkdir(parents=True, exist_ok=False)
    files = {}
    for key, dimensions in PANELS.items():
        name = f'step/panel-{key}.step'
        files[name] = write_step(panel(*dimensions), folder / name)
    for key, offset in BOARDS.items():
        name = f'step/board-{key}.step'
        files[name] = write_step(board(offset), folder / name)
    cases = [measure(folder, *item) for item in TESTS]
    data = dict(
        schema=1, units='mm', minimum_mm=MINIMUM,
        geometry=dict(
            frame='Right handed. +X right, +Y into panel, +Z up. Exports are already placed.',
            panel_size_xyz_mm=[48, 2, 20], panel_corner_radius_mm=3,
            mounting_holes_xz_mm=[[-19, 0], [19, 0]], through_diameter_mm=3.2,
            counterbore_diameter_mm=5.6, counterbore_depth_mm=.6, datum_xz_mm=[-12, 6],
            datum_diameter_mm=2, aperture_height_mm=8, connector_section_xz_mm=[10, 4],
            connector_y_mm=[-1.8, 12], pcb_size_xyz_mm=[36, 24, 1.6],
            pcb_mounts_xy_mm=[[-15, 9], [-15, 27], [15, 9], [15, 27]], pcb_diameter_mm=2.4,
        ),
        provenance=dict(
            source='Original synthetic enclosure and populated PCB. Nominal geometry only.',
            generator='tests/siemens-nx/geometry/generate.py',
            build123d=b.__version__, occt=OCP.__version__,
            checker='Physical Engineering inspect-step and assembly-fit geometry engine',
            checker_sha256=hashlib.sha256((PE / 'assembly_fit.py').read_bytes()).hexdigest(),
            native_nx=False,
        ),
        files=files, cases=cases,
    )
    (folder / 'cases.json').write_text(json.dumps(data, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f'{len(files)} STEP inputs and {len(cases)} fit decisions in {folder}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='New or empty output directory')
    args = parser.parse_args()
    if args.destination.exists() and (not args.destination.is_dir() or any(args.destination.iterdir())):
        parser.error('Choose a new or empty output directory.')
    generate(args.destination)
