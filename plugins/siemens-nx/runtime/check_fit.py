"""Measure two installed STEP models from an NX review. Exit 0 pass, 2 fail, 1 unknown.

Invoke with python -I -B check_fit.py /absolute/review. The only third-party
dependency is cadquery-ocp-novtk==8.0.1.1.0. No NX or PE session is started.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import re
import stat
import sys
from collections import Counter
from pathlib import Path

try:
    import OCP
    from OCP.Bnd import Bnd_Box
    from OCP.BRep import BRep_Builder
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.Message import Message
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Reader, STEPControl_Writer
    from OCP.TopAbs import TopAbs_COMPOUND, TopAbs_COMPSOLID, TopAbs_SOLID
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS_Compound, TopoDS_Iterator
    from OCP.collections import Sequence_TCollection_AsciiString
except ImportError:
    print(json.dumps(dict(status='unknown', reason='Install cadquery-ocp-novtk==8.0.1.1.0 in the fit environment.')))
    sys.exit(1)


MAX_CAD = 256 * 1024 * 1024
MAX_JSON = 8 * 1024 * 1024
LABEL = re.compile(r'[A-Za-z0-9][A-Za-z0-9._ -]{0,79}')
FILES = ('review.json', 'evidence/fit-request.json', 'evidence/nx-manifest.json',
         'exchange/enclosure.step', 'exchange/board.step')


class Refused(Exception):
    pass


def require(test, reason):
    if not test:
        raise Refused(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    meta = path.lstat()
    limit = MAX_CAD if path.suffix == '.step' else MAX_JSON
    require(path.resolve(strict=True) == path and stat.S_ISREG(meta.st_mode)
            and meta.st_nlink == 1 and 0 < meta.st_size <= limit, 'Expected a local file without links.')
    with path.open('rb') as stream:
        require(os.path.samestat(meta, os.fstat(stream.fileno())), 'Input changed before opening.')
        data = stream.read(limit + 1)
        end = os.fstat(stream.fileno())
        require(len(data) == end.st_size == meta.st_size and end.st_mtime_ns == meta.st_mtime_ns,
                'Input changed during reading.')
        return data


def decode(data):
    def unique(items):
        require(len(items) == len(dict(items)), 'Duplicate JSON key.')
        return dict(items)

    parsed = json.loads(data.decode('utf-8'), object_pairs_hook=unique)
    json.dumps(parsed, allow_nan=False)
    require(isinstance(parsed, dict) and type(parsed.get('schema')) is int and parsed['schema'] == 1,
            'Unsupported review schema.')
    return parsed


def load(root):
    require(root.is_absolute() and root.parent != root and not str(root).startswith(('//', '\\\\'))
            and root.resolve(strict=True) == root and root.is_dir(), 'Use an absolute local review directory.')
    require(not os.path.lexists(root / 'fit'), 'Fit destination already exists. Create a fresh review.')
    blobs = [read(root / f) for f in FILES]
    digests = [sha(data) for data in blobs]
    receipt, req, manifest = map(decode, blobs[:3])
    require(receipt['request_sha256'] == digests[1] and req['manifest_sha256'] == digests[2]
            and req['fixed_sha256'] == manifest['step_sha256'] == digests[3]
            and req['moving_sha256'] == digests[4], 'Review hashes do not match the supplied files.')
    minimum = req['minimum_mm']
    require(req['units'] == manifest['units'] == 'mm' and req['frame'] == 'already-placed'
            and type(minimum) in (int, float) and 0 <= minimum <= 10000
            and all(isinstance(req[k], list) and len(req[k]) == 3
                    and all(type(x) in (float, int) and x == 0 for x in req[k])
                    for k in ('rotate_deg', 'translate_mm'))
            and LABEL.fullmatch(req['board_revision']),
            'Expected millimeter STEP inputs in the same installed frame and a nonnegative limit.')
    if manifest['kind'] == 'synthetic':
        # Only package-owned fixture digests can be called a Port Shift case.
        data = decode(read(Path(__file__).resolve().parents[1] / 'examples/port-shift/cases.json'))
        case = next((c for c in data['cases'] if c['id'] == manifest['case_id']), None)
        require(case and manifest['native_reopened'] is False and minimum == data['minimum_mm']
                and data['files'][case['panel']]['sha256'] == digests[3]
                and data['files'][case['board']]['sha256'] == digests[4]
                and data['files'][case['board']]['solid_count'] == req['board_solids'],
                'Unrecognized synthetic review.')
        count = data['files'][case['panel']]['solid_count']
    elif manifest['kind'] == 'supplied-step':
        require(manifest['provider'] == 'Owner-supplied STEP' and manifest['native_reopened'] is False
                and LABEL.fullmatch(manifest['revision']), 'Invalid owner-supplied STEP evidence.')
        count = manifest['solid_count']
    else:
        require(manifest['kind'] == 'nx-export' and manifest['mode'] == 'file'
                and manifest['provider'] == 'NXOpen batch' and manifest['native_reopened'] is True
                and re.fullmatch(r'[a-f0-9]{32}', manifest['operation_id'])
                and re.fullmatch(r'[a-f0-9]{64}', manifest['candidate_sha256'])
                and re.fullmatch(r'2512(?:\.\d+)*', manifest['nx_version'])
                and manifest['snapshot']['nx_version'] == manifest['nx_version']
                and manifest['snapshot']['units'] == 'mm' and manifest['snapshot']['managed'] is False,
                'Expected a reopened millimeter NX export.')
        count = manifest['snapshot']['body_count']
        require(count == len(manifest['snapshot']['bodies']), 'Incomplete solid inventory.')
    counts = count, req['board_solids']
    require(all(type(n) is int and n > 0 for n in counts) and count * counts[1] <= 10000,
            'Expected 1 to 10000 solid pairs. Narrow the review if necessary.')
    return blobs[3:], digests, counts, minimum


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props, True)
    value = props.Mass()
    require(math.isfinite(value) and value > 0, 'Invalid or open solid.')
    return value


def bounds(shape):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    return [box.CornerMin().Coord(), box.CornerMax().Coord()]


def solids(shape):
    if shape.ShapeType() == TopAbs_SOLID:
        require(BRepCheck_Analyzer(shape).IsValid(), 'Invalid solid.')
        volume(shape)
        yield shape
        return
    require(shape.ShapeType() in (TopAbs_COMPOUND, TopAbs_COMPSOLID), 'Found non-solid STEP geometry.')
    it = TopoDS_Iterator(shape)
    require(it.More(), 'Empty STEP component.')
    while it.More():
        yield from solids(it.Value())
        it.Next()


def reopen(data, role, expected):
    # The simple STEP reader consumes a private byte stream. It does not resolve
    # external assembly documents or execute any files from the review.
    require(128 < len(data) <= MAX_CAD and data[:1024].lstrip().startswith(b'ISO-10303-21;')
            and data[-1024:].rstrip().endswith(b'END-ISO-10303-21;'), 'Incomplete STEP document.')
    reader = STEPControl_Reader()
    require(reader.ReadStream('model.step', io.BytesIO(data)) == IFSelect_RetDone
            and reader.WS().ModelCheckList().IsEmpty(True), 'STEP parsing failed.')
    seq = Sequence_TCollection_AsciiString
    lengths = seq()
    reader.FileUnits(lengths, seq(), seq())
    require({s.ToCString().lower() for s in lengths} == {'millimetre'}, 'Expected STEP geometry in millimeters.')
    reader.SetSystemLengthUnit(1.0)
    roots = reader.NbRootsForTransfer()
    require(roots > 0 and reader.TransferRoots() == roots
            and reader.WS().TransferReader().LastCheckList().IsEmpty(True), 'Incomplete STEP transfer.')
    names, items = Counter(), []
    for solid in solids(reader.OneShape()):
        entity = reader.WS().TransferReader().EntityFromShapeResult(solid, 1)
        name = entity.Name().ToCString() if hasattr(entity, 'Name') and entity.Name() else ''
        # Untrusted part names are display labels only. Indices identify the actual solids.
        name = name if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,47}', name) else 'solid'
        names[name] += 1
        label = role if expected == 1 else f'{role}/{name}[{names[name]}]'
        items.append((label, solid))
    require(len(items) == expected, f'Unexpected solid count for {role}. Check model coverage.')
    return items


def measure(left, right, indices, common):
    (fixed, a), (moving, b) = left, right
    nearest = BRepExtrema_DistShapeShape(a, b)
    require(nearest.IsDone() and nearest.NbSolution() > 0, 'Distance calculation did not finish.')
    gap = nearest.Value()
    points = [nearest.PointOnShape1(1).Coord(), nearest.PointOnShape2(1).Coord()]
    require(math.isfinite(gap) and gap >= 0 and math.isclose(math.dist(*points), gap, abs_tol=1e-6),
            'Inconsistent closest points.')
    # Even separated boundary surfaces can enclose common material. Always
    # compute a solid intersection, including for a completely buried body.
    cut = BRepAlgoAPI_Common(a, b)
    require(cut.IsDone() and not cut.Shape().IsNull() and BRepCheck_Analyzer(cut.Shape()).IsValid(),
            'Solid intersection failed.')
    patches = []
    it = TopExp_Explorer(cut.Shape(), TopAbs_SOLID)
    while it.More():
        part = it.Current()
        # Format by significant digits so tiny positive volumes remain visible.
        # Every common solid fails, regardless of its reported volume.
        patches.append(dict(volume_mm3=float(f'{volume(part):.15g}'), bounds_mm=bounds(part)))
        common.append(part)
        it.Next()
    require(not nearest.InnerSolution() or patches, 'Cannot resolve solid containment.')
    return dict(fixed=fixed, moving=moving, solid_indices=indices, closest_mm=points,
                distance_mm=0 if patches else gap, intersections=patches)


def export(shapes):
    compound, builder = TopoDS_Compound(), BRep_Builder()
    builder.MakeCompound(compound)
    for part in shapes:
        builder.Add(compound, part)
    writer, output = STEPControl_Writer(), io.BytesIO()
    require(writer.Transfer(compound, STEPControl_AsIs) == IFSelect_RetDone
            and writer.WriteStream(output) == IFSelect_RetDone, 'Could not export STEP preview.')
    data = output.getvalue()
    reopened = reopen(data, 'preview', len(shapes))
    for part, (_, actual) in zip(shapes, reopened):
        require(math.isclose(volume(part), volume(actual), abs_tol=1e-6, rel_tol=1e-6)
                and all(math.dist(a, b) <= .001 for a, b in zip(bounds(part), bounds(actual))),
                'STEP preview changed volume or placement.')
    return data


def run(root):
    inputs, digests, counts, minimum = load(root)
    fixed, moving = [reopen(data, name, count)
                     for data, name, count in zip(inputs, ('fixed', 'moving'), counts)]
    common = []
    pairs = [measure(a, b, [i, j], common)
             for i, a in enumerate(fixed, 1) for j, b in enumerate(moving, 1)]
    pairs.sort(key=lambda pair: pair['distance_mm'])
    gap = pairs[0]['distance_mm']
    clears = gap >= minimum or (gap > 0 and minimum - gap <= 1e-9)
    summary = dict(status='pass' if clears and not common else 'fail', minimum_mm=minimum,
                   measured_mm=gap, overlap_count=len(common),
                   pairwise_overlap_mm3=sum(p['volume_mm3'] for row in pairs for p in row['intersections']))
    outputs = {'fit.step': export([shape for _, shape in fixed + moving])}
    if common:
        outputs['interference.step'] = export(common)
    report = dict(
        schema=1, engine='Open CASCADE via OCP ' + OCP.__version__,
        scope='Nominal installed STEP solids. No motion, tolerances, hardware or NX source validation.',
        request_sha256=digests[1], summary=summary, pairs=pairs,
        settings=dict(min_mm=minimum, translate_mm=[0, 0, 0], rotate_deg=[0, 0, 0],
                      sweep_radius_mm=None, radial_play_mm=0, axial_play_mm=0),
        inputs={name: dict(sha256=digest, solid_count=n)
                for name, digest, n in zip(('fixed', 'moving'), digests[3:], counts)},
        outputs={name: dict(sha256=sha(data)) for name, data in outputs.items()},
    )
    outputs['fit.json'] = (json.dumps(report, indent=2, allow_nan=False) + '\n').encode()
    require(len(outputs['fit.json']) <= MAX_JSON, 'Report too large. Narrow the review.')
    require([sha(read(root / name)) for name in FILES] == digests, 'Review changed during measurement.')
    # Reserve a fresh directory and publish the report last. A partial run lacks
    # fit.json, so it cannot be reconciled as a completed measurement.
    dest = root / 'fit'
    dest.mkdir(mode=0o700)
    for name, data in outputs.items():
        with (dest / name).open('xb') as stream:
            stream.write(data)
    return summary


if __name__ == '__main__':
    try:
        require(len(sys.argv) == 2, 'Usage: python -I -B check_fit.py /absolute/review')
        Message.DefaultMessenger_s().ChangePrinters().Clear()
        outcome = run(Path(sys.argv[1]))
    except Exception as exc:
        reason = str(exc) if isinstance(exc, Refused) else 'Invalid or unavailable review, or incomplete CAD operation.'
        outcome = dict(status='unknown', reason=reason)
    print(json.dumps(outcome, allow_nan=False))
    sys.exit({'pass': 0, 'fail': 2, 'unknown': 1}[outcome['status']])
