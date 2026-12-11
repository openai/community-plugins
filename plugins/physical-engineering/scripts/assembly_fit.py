"""Measure installed STEP clearances and retain the actual common solids for inspection."""
from __future__ import annotations

from collections import Counter
import json
import math
from pathlib import Path
import sys

import build123d as bd
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut
from OCP.TopAbs import TopAbs_COMPOUND, TopAbs_COMPSOLID, TopAbs_SOLID
from OCP.TopoDS import TopoDS_Iterator

sys.dont_write_bytecode = True
from engineering import digest


def scalar(value):
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError("Fit dimensions and pose must be finite numbers")
    return value


def vector(values):
    if not isinstance(values, list) or len(values) != 3:
        raise ValueError("Use three coordinates for each fit rotation or translation")
    return [scalar(v) for v in values]


def coordinates(point):
    return [round(scalar(v), 7) for v in point]


def occurrences(shape, parent, name):
    world = parent * shape.location
    if not shape.children:
        yield name, bd.Compound.cast(shape.wrapped.Located(world.wrapped))
        return
    counts = Counter()
    for child in shape.children:
        label = child.label or 'part'
        counts[label] += 1
        yield from occurrences(child, world, f'{name}/{label}[{counts[label]}]')


def outside_solids(shape):
    """Find loose geometry, including surfaces in a compound that also contains solids."""
    kind = shape.ShapeType()
    if kind == TopAbs_SOLID:
        return
    if kind not in (TopAbs_COMPOUND, TopAbs_COMPSOLID):
        yield kind.name.removeprefix('TopAbs_').lower()
        return
    children = TopoDS_Iterator(shape)
    if not children.More():
        yield 'empty compound'
    while children.More():
        yield from outside_solids(children.Value())
        children.Next()


def geometry_issue(part, solids):
    extra = Counter(outside_solids(part.wrapped))
    if extra:
        return 'Geometry outside solids (' + ', '.join(f'{kind}={n}' for kind, n in extra.items()) + ')'
    if not solids or not part.is_valid or any(not 0 < s.volume < math.inf for s in solids):
        return 'Expected valid solids with positive volume'
    return None


def checked_solids(path, part):
    solids = part.solids()
    issue = geometry_issue(part, solids)
    if issue:
        raise ValueError(f'{path}: {issue}. Run inspect-step and re-export the affected parts as solids.')
    return solids


def placed_leaves(shape, parent, name):
    for path, part in occurrences(shape, parent, name):
        checked_solids(path, part)
        yield path, part


def inventory(path):
    checksum = digest(path)
    model = bd.import_step(path)
    if not model:
        raise ValueError(f'No readable STEP geometry in {path.name}')
    rows, issues = [], []
    for name, part in occurrences(model, bd.Location(), model.label or path.stem):
        count, bounds = 0, None
        try:
            solids = part.solids()
            count = len(solids)
            box = part.bounding_box()
            bounds = [coordinates(box.min), coordinates(box.max)]
            issue = geometry_issue(part, solids)
        except Exception as exc:
            # A failed kernel query must flag this occurrence while preserving the rest.
            issue = f'Cannot inspect geometry ({type(exc).__name__}) {exc}'
        if issue:
            issues.append(dict(name=name, reason=issue))
        rows.append(dict(name=name, solid_count=count, bounds_mm=bounds))
    if not rows:
        raise ValueError('No STEP occurrences')
    if digest(path) != checksum:
        raise ValueError('STEP input changed during inspection')
    bounds = None
    if all(row['bounds_mm'] is not None for row in rows):
        bounds = [[op(row['bounds_mm'][side][axis] for row in rows) for axis in range(3)]
                  for side, op in enumerate((min, max))]
    advice = ('Review each flagged occurrence in the source model and re-export solid geometry.'
              if issues else 'Check model coverage against the fitted parts list before measuring fit.')
    return dict(status='fail' if issues else 'pass', file=path.name, sha256=checksum, review=advice,
                occurrence_count=len(rows), solid_count=sum(row['solid_count'] for row in rows),
                bounds_mm=bounds, issues=issues, occurrences=rows)


def boolean_solids(operation, a, b):
    result = operation(a.wrapped, b.wrapped)
    if not result.IsDone() or result.Shape().IsNull():
        raise ValueError("Incomplete solid operation during fit inspection")
    shape = bd.Compound.cast(result.Shape())
    if not shape.is_valid:
        raise ValueError("Invalid solid operation during fit inspection")
    return shape.solids()


def contains_box(outer, inner):
    return all(a <= b + 1e-6 for a, b in zip(outer.min, inner.min)) and all(
        a >= b - 1e-6 for a, b in zip(outer.max, inner.max))


def measure_pair(a, b):
    distance, p, q = a.distance_to_with_closest_points(b)
    if scalar(distance) < 0:
        raise ValueError("Invalid negative distance from CAD kernel")
    # Separated surfaces can still enclose material. Test containment for
    # each solid pair, since neither entire assembly need contain the other.
    aa, bb = a.bounding_box(), b.bounding_box()
    intersections = []
    if distance <= 1e-6 or contains_box(aa, bb) or contains_box(bb, aa):
        intersections = boolean_solids(BRepAlgoAPI_Common, a, b)
    return (0. if intersections else distance), p, q, intersections


def installed_gap(parts, a, b):
    left = checked_solids(a, parts[a])
    right = checked_solids(b, parts[b])
    return min(measure_pair(x, y)[0] for x in left for y in right)


def swept_envelope(leaves, radius, radial, axial):
    # The local Z axis is the shaft axis. The actual exported part must fit
    # inside the nominal cylinder before any allowance for motion is added.
    lo = min(p.bounding_box().min.Z for _, p in leaves)
    hi = max(p.bounding_box().max.Z for _, p in leaves)
    center = bd.Pos(0, 0, (lo + hi) / 2)
    nominal = center * bd.Cylinder(radius, hi - lo)
    for name, part in leaves:
        for solid in part.solids():
            if any(abs(scalar(s.volume)) > 1e-9 for s in boolean_solids(BRepAlgoAPI_Cut, solid, nominal)):
                raise ValueError(f"{name} extends beyond the declared sweep radius")
    return center * bd.Cylinder(radius + radial, hi - lo + 2 * axial)


def inspect(fixed_path, moving_path, settings, output=None):
    defaults = dict(translate_mm=[0, 0, 0], rotate_deg=[0, 0, 0], sweep_radius_mm=None,
                    radial_play_mm=0, axial_play_mm=0)
    if 'min_mm' not in settings or set(settings) - defaults.keys() - {'min_mm'}:
        raise ValueError("Expected a minimum clearance and supported fit settings")
    config = {**defaults, **settings}
    minimum, radial, axial = (scalar(config[k]) for k in ('min_mm', 'radial_play_mm', 'axial_play_mm'))
    radius = config['sweep_radius_mm']
    if min(minimum, radial, axial) < 0 or (radius is not None and scalar(radius) <= 0):
        raise ValueError("Use nonnegative limits and a positive sweep radius")
    if radius is None and (radial or axial):
        raise ValueError("Motion allowances require a sweep radius")
    x, y, z = vector(config['rotate_deg'])
    pose = bd.Pos(*vector(config['translate_mm'])) * bd.Rot(Z=z) * bd.Rot(Y=y) * bd.Rot(X=x)
    fixed = list(placed_leaves(bd.import_step(fixed_path), bd.Location(), 'fixed'))
    model = bd.import_step(moving_path)
    if radius is None:
        moving = list(placed_leaves(model, pose, 'moving'))
    else:
        local = list(placed_leaves(model, bd.Location(), 'moving'))
        moving = [('swept envelope', pose * swept_envelope(local, radius, radial, axial))]
    rows, collisions = [], []
    nearest = math.inf
    for left, a in fixed:
        for right, b in moving:
            for i, solid_a in enumerate(a.solids(), 1):
                for j, solid_b in enumerate(b.solids(), 1):
                    distance, p, q, intersections = measure_pair(solid_a, solid_b)
                    patches = []
                    for common in intersections:
                        volume = scalar(common.volume)
                        if volume <= 0:
                            raise ValueError("Invalid intersection volume")
                        box = common.bounding_box()
                        common.label = f'interference-{len(collisions) + 1}'
                        common.color = bd.Color('red')
                        collisions.append(common)
                        patches.append(dict(name=common.label, volume_mm3=volume,
                                            bounds_mm=[coordinates(box.min), coordinates(box.max)]))
                    nearest = min(nearest, distance)
                    rows.append(dict(fixed=left, moving=right, solid_indices=[i, j], distance_mm=distance,
                                     closest_mm=[coordinates(p), coordinates(q)], intersections=patches))
    if not rows:
        raise ValueError("No solid pairs to inspect")
    rows.sort(key=lambda row: row['distance_mm'])
    # Allow 1e-9 mm of absolute STEP roundoff at an inclusive limit. Never
    # turn contact into positive clearance or waive a solid intersection.
    clears = nearest >= minimum or (nearest > 0 and minimum - nearest <= 1e-9)
    summary = dict(status='pass' if not collisions and clears else 'fail',
                   minimum_mm=minimum, measured_mm=nearest, overlap_count=len(collisions),
                   pairwise_overlap_mm3=sum(p['volume_mm3'] for row in rows for p in row['intersections']))
    if output is not None:
        members = []
        for name, part in fixed + moving:
            part.label = name
            members.append(part)
        exports = [('fit', members)]
        if collisions:
            exports.append(('interference', collisions))
        for label, shapes in exports:
            if not bd.export_step(bd.Compound(children=shapes, label=label), output / f'{label}.step'):
                raise ValueError(f"Could not export {label}.step")
    return dict(summary=summary, settings=config, pairs=rows)


def main():
    if len(sys.argv) == 4 and sys.argv[2] == '--inspect-step':
        report = inventory(Path(sys.argv[3]))
        (Path(sys.argv[1]) / 'inventory.json').write_text(json.dumps(report, allow_nan=False))
        return
    output, fixed, moving, settings = map(Path, sys.argv[1:])
    report = inspect(fixed, moving, json.loads(settings.read_text()), output)
    report['inputs'] = {key: dict(file=p.name, sha256=digest(p))
                        for key, p in [('fixed', fixed), ('moving', moving)]}
    (output / 'fit.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, AssertionError) as exc:
        raise SystemExit(str(exc) or f'CAD operation failed ({type(exc).__name__})') from exc
