"""Author editable schematic wires or a two-pad PCB route on a copy, then measure the change in KiCad."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from xml.etree import ElementTree as ET

sys.dont_write_bytecode = True
from board import MAC_CLI, confirm_parity, findings, inventory, read_artifact, require


def unique_keys(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'Duplicate JSON key in wiring plan')
    return result


def coordinate(value):
    require(type(value) in (int, float, Decimal), 'Use numeric coordinates in mm')
    number = Decimal(str(value))
    require(number.is_finite() and abs(number) <= 100000 and number == number.quantize(Decimal('.0001')),
            'Coordinates must be finite, within ±100000 mm and on the 0.0001 mm grid')
    return format(number.normalize(), 'f') if number else '0'


def point(values):
    require(isinstance(values, list) and len(values) == 2, 'A point needs [x, y]')
    return tuple(coordinate(v) for v in values)


def wiring(plan):
    """Emit only documented wire and local-label records. Never interpolate unchecked text."""
    require(isinstance(plan, dict) and set(plan) == {'connections'}
            and isinstance(plan['connections'], list) and plan['connections'], 'Supply a nonempty connections list')
    expected, occupied, segments, records = {}, set(), set(), []
    for item in plan['connections']:
        require(isinstance(item, dict) and set(item) - {'use_existing_labels'} == {'net', 'pins', 'paths_mm'}
                and type(item.get('use_existing_labels', False)) is bool,
                'Each connection needs net, pins and paths_mm. Optional use_existing_labels must be boolean.')
        name = item['net']
        require(isinstance(name, str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_-]*', name)
                and '/' + name not in expected, 'Expected a unique simple local net name')
        require(isinstance(item['pins'], list) and len(item['pins']) >= 2, f'{name} needs at least two pins')
        pins = set()
        for pair in item['pins']:
            require(isinstance(pair, list) and len(pair) == 2 and
                    all(isinstance(s, str) and s and s == s.strip() for s in pair),
                    f'{name} needs [reference, pin number] string pairs')
            pin = tuple(pair)
            require(pin not in occupied, f'Pin requested more than once: {pin}')
            occupied.add(pin)
            pins.add(pin)
        expected['/' + name] = pins
        paths = item['paths_mm']
        require(isinstance(paths, list) and paths, f'{name} needs at least one wire path')
        for path in paths:
            require(isinstance(path, list) and len(path) >= 2, f'{name} needs two or more points per path')
            points = [point(p) for p in path]
            if not item.get('use_existing_labels', False):
                x, y = points[0]
                records.append(f'(label "{name}" (at {x} {y} 0) '
                               '(effects (font (size 1.27 1.27)) (justify left bottom))')
            for a, b in zip(points, points[1:]):
                edge = tuple(sorted((a, b)))
                require(a != b and edge not in segments, f'Zero-length or repeated wire in {name}')
                segments.add(edge)
                records.append(f'(wire (pts (xy {a[0]} {a[1]}) (xy {b[0]} {b[1]})) '
                               '(stroke (width 0) (type default))')
    # Stable UUIDs keep independent runs on the same input reviewable in a diff.
    additions = [f'{record} (uuid {uuid.uuid5(uuid.NAMESPACE_URL, record)}))' for record in records]
    return expected, additions


def tree_and_end(text, kind):
    """Read the small subset needed for selection. Edits never rewrite existing records."""
    stack, root, end = [], None, None
    for match in re.finditer(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+|"', text):
        token = match[0]
        require(end is None and token != '"', 'Malformed or multiple KiCad roots')
        if token == '(':
            node = []
            if stack:
                stack[-1].append(node)
            else:
                root = node
            stack.append(node)
        elif token == ')':
            require(stack, 'Unexpected closing parenthesis')
            stack.pop()
            if not stack:
                end = match.start()
        else:
            require(stack, 'Expected KiCad document')
            stack[-1].append(json.loads(token) if token.startswith('"') else token)
    require(root and root[0] == kind and end is not None, f'Expected a complete {kind} document')
    return root, end


def fields(node, key):
    return [item[1:] for item in node if isinstance(item, list) and item and item[0] == key]


def one(node, key):
    values = fields(node, key)
    require(len(values) == 1 and values[0], f'Expected one {key} field')
    return values[0]


def append_records(text, end, additions):
    require(all(record.rsplit('(uuid ', 1)[1][:-2] not in text for record in additions),
            'The file already contains one of the requested records')
    return text[:end] + '\n  ' + '\n  '.join(additions) + '\n' + text[end:]


def insert_records(sheet, additions):
    root, end = tree_and_end(sheet, 'kicad_sch')
    require(not fields(root, 'sheet'), 'Only single-sheet projects are supported')
    return append_records(sheet, end, additions)


def netlist(path, schematic):
    root = ET.fromstring(read_artifact(path))
    require(root.tag == 'export' and Path(root.findtext('design/source', '')).name == schematic
            and len(root.findall('design/sheet')) == 1 and root.find('nets') is not None,
            'Expected a single-sheet KiCad XML netlist for the working schematic')
    refs = [c.get('ref') for c in root.findall('components/comp')]
    require(refs and all(r and '?' not in r for r in refs) and len(set(refs)) == len(refs),
            'Annotate the schematic with unique references before wiring')
    nets, seen = {}, set()
    for net in root.findall('nets/net'):
        name = net.get('name')
        require(name and name not in nets, 'Duplicate or empty native net name')
        nets[name] = set()
        for node in net.findall('node'):
            pin = (node.get('ref'), node.get('pin'))
            require(pin[0] in refs and pin[1] and pin not in seen, f'Invalid or repeated exported pin: {pin}')
            seen.add(pin)
            nets[name].add(pin)
        require(nets[name], f'Empty native net: {name}')
    return nets


def compare(before, after, expected):
    selected = set().union(*expected.values())
    untouched = {}
    for name, pins in before.items():
        if pins & selected:
            require(any(pins < group for group in expected.values()),
                    f'{name} already connects the requested pins or includes another pin. Review the starting sheet.')
        else:
            untouched[name] = pins
    for name, pins in expected.items():
        actual = after.get(name, set())
        require(actual == pins, f'{name} expected {sorted(pins)}, got {sorted(actual)}. Check pin coordinates.')
    require({name: pins for name, pins in after.items() if name not in expected} == untouched,
            'Wiring changed another net or its name. Check crossings and label placement.')


def export_nets(run, reports, schematic, phase):
    output = reports / (phase + '.xml')
    run('sch', 'export', 'netlist', '--format', 'kicadxml', '-o', str(output), schematic)
    return netlist(output, schematic)


def wire(run, reports, target, plan):
    expected, additions = wiring(plan)
    edited = insert_records(target.read_bytes().decode('utf-8'), additions).encode('utf-8')
    before = export_nets(run, reports, target.name, 'before')
    target.write_bytes(edited)
    after = export_nets(run, reports, target.name, 'after')
    compare(before, after, expected)
    erc = reports / 'erc.json'
    run('sch', 'erc', '--severity-all', '--format', 'json', '-o', str(erc), target.name)
    counts = findings(json.loads(read_artifact(erc)), 'erc', target.name)
    return edited, {'status': 'wired', 'verified_pin_sets': {net: [list(p) for p in sorted(pins)] for net, pins in expected.items()},
                    'erc': counts, 'review': 'Inspect reports/erc.json and the edited sheet. PCB unchanged. Update and route it in KiCad.'}


def track(board, plan):
    """Select real footprint pads by reference, pad number and net. Emit copper on one outer layer."""
    require(isinstance(plan, dict) and set(plan) == {'net', 'pins', 'layer', 'width_mm', 'path_mm'},
            'A route needs net, pins, layer, width_mm and path_mm')
    name, pins, layer = plan['net'], plan['pins'], plan['layer']
    require(isinstance(name, str) and re.fullmatch(r'/?[A-Za-z_][A-Za-z0-9_-]*', name), 'Use the exact simple PCB net name')
    require(layer in ('F.Cu', 'B.Cu'), 'Choose F.Cu or B.Cu')
    require(isinstance(pins, list) and len(pins) == 2 and pins[0] != pins[1]
            and all(isinstance(pair, list) and len(pair) == 2 and all(isinstance(v, str) and v for v in pair)
                    for pair in pins), 'Supply two distinct [reference, pad number] pairs')
    width = coordinate(plan['width_mm'])
    require(Decimal(width) > 0, 'Track width must be positive')
    require(isinstance(plan['path_mm'], list) and len(plan['path_mm']) >= 2, 'Provide at least two PCB points')
    path = [point(p) for p in plan['path_mm']]
    require(len(set(path)) == len(path), 'Repeated PCB waypoint')
    root, end = tree_and_end(board, 'kicad_pcb')
    numbered = [entry[0] for entry in fields(root, 'net') if len(entry) == 2 and entry[1] == name]
    if numbered:
        require(len(numbered) == 1 and re.fullmatch('[1-9][0-9]*', numbered[0]), 'Ambiguous PCB net number')
        pad_net, segment_net = [numbered[0], name], numbered[0]
    else:
        # Newer boards may store the net name directly on pads and tracks.
        pad_net, segment_net = [name], json.dumps(name)
    pads = {}
    for footprint in fields(root, 'footprint'):
        for pad in fields(footprint, 'pad'):
            if fields(pad, 'net') != [pad_net]:
                continue
            refs = [p[1] for p in fields(footprint, 'property') if p[0] == 'Reference']
            require(len(refs) == 1, 'Expected a unique footprint reference')
            pin = (refs[0], pad[0])
            require(pin not in pads and set(one(pad, 'layers')) & {layer, '*.Cu'}, f'Check pad and layer for {pin}')
            pads[pin] = str(uuid.UUID(one(pad, 'uuid')[0]))
    require(set(pads) == set(map(tuple, pins)) and len(set(pads.values())) == 2,
            f'{name} must have precisely the two requested pads')
    records = []
    for a, b in zip(path, path[1:]):
        segment = (f'(segment (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) '
                   f'(width {width}) (layer "{layer}") (net {segment_net})')
        records.append(f'{segment} (uuid {uuid.uuid5(uuid.NAMESPACE_URL, segment)}))')
    zones = bool(fields(root, 'zone') or any(fields(fp, 'zone') for fp in fields(root, 'footprint')))
    endpoints = {pads[tuple(pin)]: xy for pin, xy in zip(pins, [path[0], path[-1]])}
    return append_records(board, end, records), endpoints, zones


def opened_pair(report, endpoints):
    require(report.get('coordinate_units') == 'mm', 'Expected native DRC positions in mm')
    matches = [item for item in report['unconnected_items'] if len(item['items']) == 2
               and {pad['uuid'] for pad in item['items']} == set(endpoints)]
    require(len(matches) == 1, 'The requested pads must be the two endpoints of one native unrouted connection')
    for item in matches[0]['items']:
        pos = item['pos']
        require(point([pos['x'], pos['y']]) == endpoints[item['uuid']],
                f'Use native pad centers from the DRC report. Expected {pos} for {item["uuid"]}')
    return matches[0]


def check_route(before, after, endpoints):
    opened = opened_pair(before, endpoints)
    require(not before['schematic_parity'] and not after['schematic_parity'], 'Fix schematic parity before routing')
    require(all(not any(item['uuid'] in endpoints for item in entry['items'])
                for entry in after['unconnected_items']), 'The intended connection remains open')
    # Allow other in-progress work, but require the exact intended improvement.
    def keys(items):
        return Counter(json.dumps(item, sort_keys=True) for item in items)
    require(keys(after['unconnected_items']) == keys([i for i in before['unconnected_items'] if i != opened]),
            'An unrelated unrouted connection changed')
    require(not (keys(after['violations']) - keys(before['violations'])), 'The proposed route introduces DRC findings')


# KiCad 9 ships pcbnew for its own Python ABI. Run only this fixed program
# in isolated mode so a project-local pcbnew.py cannot shadow the native API.
REFILL = r'''
import json, sys
import pcbnew

path, expected = sys.argv[1:]
version = pcbnew.GetBuildVersion()
if version != expected or not version.startswith("9."):
    raise RuntimeError(f"KiCad 9 pcbnew version {version!r} does not match CLI {expected!r}")

def copper(board):
    return {z.m_Uuid.AsString(): z for z in board.Zones()
            if z.IsOnCopperLayer() and not z.GetIsRuleArea()}

board = pcbnew.LoadBoard(path)
if any(z.IsOnCopperLayer() and not z.GetIsRuleArea() for fp in board.GetFootprints() for z in fp.Zones()):
    raise RuntimeError("Refill footprint copper zones in PCB Editor")
zones = copper(board)
if not zones:
    raise RuntimeError("No supported board copper zones. Review and refill in PCB Editor.")
for zone in zones.values():
    zone.UnFill()
if not pcbnew.ZONE_FILLER(board).Fill(board.Zones()):
    raise RuntimeError("KiCad zone refill failed")
# Skip project settings. Native DRC must use the input project's rules.
if not pcbnew.SaveBoard(path, board, True):
    raise RuntimeError("KiCad could not save the filled board")
reopened = pcbnew.LoadBoard(path)
saved = copper(reopened)
if saved.keys() != zones.keys() or not all(z.IsFilled() for z in saved.values()):
    raise RuntimeError("Reopened board did not retain all copper fills")
print(json.dumps({"pcbnew_version": version, "filled_zones": sorted(saved)}))
'''


def refill_saved(target, python, version):
    binary = Path(python).expanduser()
    require(binary.is_absolute() and binary.is_file(), 'Supply an absolute path to trusted KiCad 9 Python')
    proc = subprocess.run([str(binary), '-I', '-B', '-c', REFILL, str(target), version],
                          cwd=target.parent, stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, errors='replace', timeout=180)
    require(proc.returncode == 0, f'KiCad Python refill failed: {(proc.stderr or proc.stdout)[-1000:]}')
    record = json.loads(proc.stdout.strip().splitlines()[-1])
    require(record.get('pcbnew_version') == version and record.get('filled_zones'), 'Missing native refill evidence')
    record['board_sha256'] = hashlib.sha256(target.read_bytes()).hexdigest()
    return record


def route(run, reports, target, plan, allow_pending, pcbnew_python, version):
    edited, endpoints, zones = track(target.read_bytes().decode('utf-8'), plan)
    edited = edited.encode('utf-8')
    nets = export_nets(run, reports, target.with_suffix('.kicad_sch').name, 'schematic')
    require(nets.get(plan['net']) == set(map(tuple, plan['pins'])), 'Schematic net does not contain exactly these pins')
    project = json.loads(target.with_suffix('.kicad_pro').read_text(encoding='utf-8'))
    rules = project.get('board', {}).get('design_settings', {}).get('rule_severities', {})
    critical = {'unconnected_items', 'net_conflict', 'shorting_items', 'clearance', 'track_width',
                'footprint_symbol_mismatch', 'missing_footprint', 'extra_footprint'}
    require(not any(rules.get(rule) == 'ignore' for rule in critical), 'Enable essential DRC and parity rules')
    # KiCad 9.0.2 requires an input filename even when printing help.
    save_fills = bool(zones and pcbnew_python)
    # --refill-zones refreshes the DRC calculation only. The delivered
    # board still needs a refill unless we saved and reopened it below.
    pending = zones and not save_fills
    refill_in_memory = pending and '--refill-zones' in run('pcb', 'drc', '--help', target.name)
    require(not pending or refill_in_memory or allow_pending,
            'Supply --pcbnew-python for KiCad 9, a CLI with --refill-zones, or --allow-pending-refill for a draft.')
    fills = {}

    def drc(phase):
        output = reports / (phase + '.json')
        log = run('pcb', 'drc', '--all-track-errors', '--schematic-parity', '--severity-all', '--units', 'mm',
                  *(['--refill-zones'] if refill_in_memory else []), '--format', 'json', '-o', str(output), target.name)
        confirm_parity(log)
        (reports / (phase + '.log')).write_text(log.replace(str(reports.parent), '.') + '\n', encoding='utf-8')
        data = json.loads(read_artifact(output))
        return data, findings(data, 'drc', target.name)

    if save_fills:
        fills['before'] = refill_saved(target, pcbnew_python, version)
        shutil.copyfile(target, reports / 'before-refilled.kicad_pcb')
    before, first = drc('before')
    opened_pair(before, endpoints)
    target.write_bytes(edited)
    if save_fills:
        fills['after'] = refill_saved(target, pcbnew_python, version)
        require(fills['before']['filled_zones'] == fills['after']['filled_zones'], 'Copper zone IDs changed')
        edited = target.read_bytes()
    after, last = drc('after')
    check_route(before, after, endpoints)
    mode = ('saved and reopened for both checks' if save_fills else 'in-memory for both checks' if refill_in_memory
            else 'pending' if pending else 'no zones')
    review = ('Refill copper zones in PCB Editor and save the board. ' if pending else '')
    return edited, {'status': 'routed_pending_refill' if pending else 'routed',
                    'net': plan['net'], 'pins': plan['pins'], 'layer': plan['layer'],
                    'segments_added': len(plan['path_mm']) - 1, 'drc_before': first, 'drc_after': last,
                    'zone_refill': mode, 'saved_fills': fills,
                    'review': review + 'Inspect copper. Rerun ERC, DRC and parity before export.'}


def execute(project, plan_path, destination, kicad, command='wire', allow_pending=False, pcbnew_python=None):
    require(command in ('wire', 'route'), 'Choose wire or route')
    require(command == 'route' or not (allow_pending or pcbnew_python), 'Zone refill options apply only to route')
    require(not (allow_pending and pcbnew_python), 'Choose one zone refill option')
    project = project.expanduser().absolute()
    require(project.suffix == '.kicad_pro' and project.is_file() and not project.is_symlink(),
            'Use a saved .kicad_pro project')
    project = project.resolve()
    destination = destination.expanduser().absolute()
    require(not destination.exists() and not destination.is_symlink()
            and not destination.resolve().is_relative_to(project.parent), 'Choose a new directory outside the project')
    binary = shutil.which(str(Path(kicad or shutil.which('kicad-cli') or MAC_CLI).expanduser()))
    require(binary, 'Provide --kicad /path/to/kicad-cli from a trusted KiCad 9 or 10 installation')
    binary = str(Path(binary).absolute())
    plan_bytes = plan_path.expanduser().read_bytes()
    plan = json.loads(plan_bytes, parse_float=Decimal, object_pairs_hook=unique_keys)
    sources = inventory(project.parent, project=True)
    require(not project.name.startswith('-') and project.with_suffix('.kicad_sch').name in sources,
            'Use a named project with its matching root schematic')
    kind = 'schematic' if command == 'wire' else 'board'
    name = project.with_suffix('.kicad_sch' if command == 'wire' else '.kicad_pcb').name
    require(name in sources, f'Missing project file {name}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.circuit-', dir=destination.parent) as tmp:
        stage = Path(tmp).resolve() / 'delivery'
        work, reports = stage / 'project', stage / 'reports'
        reports.mkdir(parents=True)
        for rel in sources:
            target = work / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(project.parent / rel, target)
        require(inventory(work) == sources, 'Project changed while copying')
        target = work / name
        (reports / (command + '.json')).write_bytes(plan_bytes)
        shutil.copyfile(target, reports / name)

        def run(*args):
            proc = subprocess.run([binary, *args], cwd=work, stdin=subprocess.DEVNULL, capture_output=True,
                                  text=True, errors='replace', timeout=180,
                                  env={**os.environ, 'LC_ALL': 'C', 'LANGUAGE': 'C'})
            require(proc.returncode == 0, f'KiCad {args[0]} failed: {(proc.stderr or proc.stdout)[-1200:]}')
            return (proc.stdout + '\n' + proc.stderr if args[:2] == ('pcb', 'drc') else proc.stdout).strip()

        version = run('version')
        require(re.match(r'^(9|10)\.\d+\.\d+', version), f'Expected KiCad 9 or 10, got {version!r}')
        if command == 'wire':
            edited, result = wire(run, reports, target, plan)
        else:
            edited, result = route(run, reports, target, plan, allow_pending, pcbnew_python, version)
        require(inventory(project.parent, project=True) == sources, 'Project changed during the edit')
        edited_sha = hashlib.sha256(edited).hexdigest()
        require(inventory(work, project=True) == {**sources, name: edited_sha},
                'KiCad changed a project file. Save the project with the matching editor first.')
        result.update({'project': 'project/' + project.name, 'kicad_version': version,
                       kind + '_before_sha256': sources[name], kind + '_after_sha256': edited_sha})
        (reports / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        require(not destination.exists() and not destination.is_symlink(), 'Output appeared during wiring')
        stage.rename(destination)
        return {**result, 'directory': str(destination)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['wire', 'route'])
    parser.add_argument('project', type=Path)
    parser.add_argument('plan', type=Path, help='Wiring or route JSON. See references/circuit-authoring.md')
    parser.add_argument('directory', type=Path, help='New directory outside the source project')
    parser.add_argument('--kicad', help='Trusted KiCad CLI executable')
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--pcbnew-python', help='Absolute path to trusted KiCad 9 Python. Refill, save and reopen copper before each DRC.')
    options.add_argument('--allow-pending-refill', action='store_true',
                         help='Allow a draft route on a zoned board when the CLI cannot refill. Requires manual refill and recheck.')
    try:
        args = parser.parse_args(argv)
        result = execute(args.project, args.plan, args.directory, args.kicad, args.command,
                         args.allow_pending_refill, args.pcbnew_python)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, ArithmeticError, ET.ParseError, subprocess.TimeoutExpired) as exc:
        result = {'status': 'fail', 'error': str(exc)}
    print(json.dumps(result, indent=2))
    return 2 if result['status'] == 'fail' else 0


if __name__ == '__main__':
    sys.exit(main())
