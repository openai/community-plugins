"""Check native wiring and routing contracts, including real KiCad when available."""
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid
import zipfile

SCRIPTS = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering/scripts'
sys.path.insert(0, str(SCRIPTS))
try:
    import circuit
finally:
    sys.path.pop(0)

CLI = os.environ.get('PE_KICAD_CLI') or shutil.which('kicad-cli') or shutil.which(circuit.MAC_CLI)
PCBNEW = os.environ.get('PE_KICAD_PYTHON')
MEDIA = SCRIPTS.parents[2] / 'docs/media/physical-engineering'
BOARD = MEDIA / 'guard-bench/ecad/design'
ROUTE = {'net': '/DRDY', 'pins': [['U1', '11'], ['TP1', '1']], 'layer': 'F.Cu',
         'width_mm': 0.2, 'path_mm': [[101.225, 99], [106, 99]]}
PLAN = {'connections': [{'net': 'SENSE', 'pins': [['TP1', '1'], ['TP2', '1']],
                         'paths_mm': [[[50.8, 50.8], [50.8, 55.88], [76.2, 55.88], [76.2, 50.8]]]}]}


def project(root):
    """Place three unconnected native test points, with an embedded symbol and no library dependency."""
    root.mkdir()
    source = root / 'probe.kicad_pro'
    source.write_text('{}')
    sheet_id = uuid.uuid4()
    font = '(effects (font (size 1.27 1.27)))'
    symbol = f'''(symbol "Bench:Probe"
        (property "Reference" "TP" (at 0 5.08 0) {font})
        (property "Value" "Probe" (at 0 7.62 0) {font})
        (symbol "Probe_1_1" (pin passive line (at 0 0 90) (length 2.54)
            (name "Contact" {font}) (number "1" {font}))))'''
    placed = []
    for index, x in enumerate((50.8, 76.2, 101.6), 1):
        placed.append(f'''(symbol (lib_id "Bench:Probe") (at {x} 50.8 0) (unit 1) (uuid {uuid.uuid4()})
            (property "Reference" "TP{index}" (at {x} 45.72 0) {font})
            (property "Value" "Probe" (at {x} 43.18 0) {font})
            (pin "1" (uuid {uuid.uuid4()}))
            (instances (project "probe" (path "/{sheet_id}" (reference "TP{index}") (unit 1)))))''')
    source.with_suffix('.kicad_sch').write_text(
        f'(kicad_sch (version 20250114) (generator "eeschema") (uuid {sheet_id}) (paper "A4") '
        f'(lib_symbols {symbol}) {" ".join(placed)} (sheet_instances (path "/" (page "1"))))\n')
    return source


def open_board(root):
    """Remove one known trace from a disposable copy of the tabletop accelerometer."""
    shutil.copytree(BOARD, root)
    pcb = root / 'bench-accelerometer.kicad_pcb'
    text, count = re.subn(r'(?ms)^\t\(segment\s+\(start 101\.225 99\)\s+\(end 106 99\).*?^\t\)\n', '',
                          pcb.read_text())
    if count != 1:
        raise AssertionError('Expected a single intact test trace')
    pcb.write_text(text)
    return pcb


def restore_controller(project: Path, scratch: Path, cli, pcbnew_python) -> Path:
    """Rebuild the five sensor connections and MOTOR4 on a copy of the kit's placed controller.

    This regression intentionally removes known work. Keep the untouched kit, open
    revision, plans, native reports and final project distinguishable in the evidence.
    """
    project, scratch = project.resolve(), scratch.resolve()
    circuit.require(not scratch.is_relative_to(project.parent), 'Use scratch outside the kit design')
    scratch.mkdir(parents=True, exist_ok=True)
    for name in ('open', 'original.xml', 'wire.json', 'route.json', 'wired', 'routed'):
        circuit.require(not (scratch / name).exists() and not (scratch / name).is_symlink(),
                        f'Use fresh scratch space for {name}')
    source = circuit.inventory(project.parent, project=True)
    opened = scratch / 'open' / project.name
    for rel in source:
        target = opened.parent / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(project.parent / rel, target)
    sheet, board = opened.with_suffix('.kicad_sch'), opened.with_suffix('.kicad_pcb')
    original = scratch / 'original.xml'
    subprocess.run([str(cli), 'sch', 'export', 'netlist', '--format', 'kicadxml',
                    '-o', str(original), sheet.name], cwd=opened.parent, check=True,
                   capture_output=True, text=True, timeout=180)
    reference = circuit.netlist(original, sheet.name)

    # The kit stores a wire followed by a local label for each contact. Retain
    # only the two endpoints for the edit plan. The plugin authors new records.
    names = ('SPI1_SCK', 'SPI1_MOSI', 'SPI1_MISO', 'IMU_CS', 'IMU_INT1')
    paths = {name: [] for name in names}
    stub = (r'\(wire \(pts \(xy ([\d.]+) ([\d.]+)\)\(xy ([\d.]+) ([\d.]+)\)\)'
            r'\(stroke \(width 0\)\(type default\)\)\(uuid [^)]*\)\)'
            r'\(label "(' + '|'.join(names) + r')" .*?\(uuid [^)]*\)\)')

    def remove_stub(match):
        x1, y1, x2, y2, name = match.groups()
        paths[name].append([[float(x2), float(y2)], [float(x1), float(y1)]])
        return ''

    text, count = re.subn(stub, remove_stub, sheet.read_text(encoding='utf-8'))
    circuit.require(count == 11 and len(paths['IMU_CS']) == 3, 'Expected 11 kit contacts, including the pull-up')
    sheet.write_text(text, encoding='utf-8')
    wires = [{'net': name, 'pins': sorted(reference['/' + name]), 'paths_mm': paths[name]} for name in names]
    (scratch / 'wire.json').write_text(json.dumps({'connections': wires}, indent=2), encoding='utf-8')

    layout = board.read_text(encoding='utf-8')
    tree, _ = circuit.tree_and_end(layout, 'kicad_pcb')
    net_id, = [number for number, name in circuit.fields(tree, 'net') if name == '/MOTOR4']
    cut = re.sub(r'(?ms)^\t\(segment\n.*?^\t\)\n',
                 lambda m: '' if f'(net {net_id})' in m[0] else m[0], layout)
    circuit.require(layout.count('(segment\n') - cut.count('(segment\n') == 2, 'Expected two MOTOR4 segments')
    board.write_text(cut, encoding='utf-8')
    route = {'net': '/MOTOR4', 'pins': [['TP4', '1'], ['U1', '62']], 'layer': 'F.Cu',
             'width_mm': 0.15, 'path_mm': [[101.5, 87.7], [95.35, 93.85], [95.35, 95.825]]}
    (scratch / 'route.json').write_text(json.dumps(route, indent=2), encoding='utf-8')

    wired = circuit.execute(opened, scratch / 'wire.json', scratch / 'wired', cli)
    before = circuit.netlist(scratch / 'wired/reports/before.xml', sheet.name)
    circuit.require(all(before.get('/' + n) != reference['/' + n] for n in names), 'Expected five open signals')
    circuit.require(wired['erc']['violations'] == 0, 'Restored controller has ERC findings')
    routed = circuit.execute(scratch / 'wired' / wired['project'], scratch / 'route.json', scratch / 'routed',
                             cli, 'route', pcbnew_python=pcbnew_python)
    actual = circuit.netlist(scratch / 'routed/reports/schematic.xml', sheet.name)
    circuit.require(actual == reference, 'The restored controller differs from the original pin membership')
    circuit.require(routed['segments_added'] == 2 and routed['drc_before']['unconnected_items'] == 1
                    and not any(routed['drc_after'].values()) and len(routed['saved_fills']['after']['filled_zones']) == 2,
                    'Expected two copper fills and a clean routed controller')
    circuit.require(circuit.inventory(project.parent, project=True) == source, 'The kit design changed')
    return scratch / 'routed' / routed['project']


class CircuitContract(unittest.TestCase):
    def test_in_memory_refill_keeps_saved_route_pending_even_after_clean_drc(self):
        # The pinned native CLI lacks --refill-zones. Exercise the newer CLI
        # contract on every host, including the manifest a recipient opens.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pcb = open_board(root / 'sensor')
            plan = root / 'route.json'
            plan.write_text(json.dumps(ROUTE))
            _, endpoints, zones = circuit.track(pcb.read_text(), ROUTE)
            self.assertTrue(zones)
            pads = [{'uuid': uid, 'pos': {'x': float(x), 'y': float(y)}}
                    for uid, (x, y) in endpoints.items()]
            checks = []

            def native(args, **kwargs):
                if args[1:] == ['version']:
                    log = '10.0.0'
                elif '--help' in args:
                    log = '--refill-zones --save-board'
                else:
                    self.assertEqual(args[1:3], ['pcb', 'drc'])
                    self.assertIn('--refill-zones', args)
                    self.assertNotIn('--save-board', args)
                    output = Path(args[args.index('-o') + 1])
                    checks.append(output.stem)
                    output.write_text(json.dumps({
                        'source': pcb.name, 'coordinate_units': 'mm', 'violations': [],
                        'schematic_parity': [],
                        'unconnected_items': [{'items': pads}] if output.stem == 'before' else [],
                    }))
                    log = 'Found 0 schematic parity issues'
                return subprocess.CompletedProcess(args, 0, log, '')

            nets = {ROUTE['net']: set(map(tuple, ROUTE['pins']))}
            dest = root / 'routed'
            with patch.object(circuit, 'export_nets', return_value=nets), \
                    patch.object(circuit.subprocess, 'run', side_effect=native):
                result = circuit.execute(pcb.with_suffix('.kicad_pro'), plan, dest, sys.executable, 'route')
            self.assertEqual(checks, ['before', 'after'])
            saved = json.loads((dest / 'reports/manifest.json').read_text())
            self.assertFalse(any(saved['drc_after'].values()))
            self.assertEqual(saved['zone_refill'], 'in-memory for both checks')
            self.assertEqual(saved['saved_fills'], {})
            self.assertEqual(saved['status'], 'routed_pending_refill')
            self.assertEqual(result['status'], saved['status'])

    def test_require_evidence_that_kicad_ran_parity(self):
        circuit.confirm_parity('Found 0 schematic parity issues\nSaved DRC Report')
        for log in ('Found 0 violations', 'Failed to fetch schematic netlist for parity tests.',
                    'Found 1 schematic parity issues'):
            with self.subTest(log=log), self.assertRaisesRegex(ValueError, 'parity'):
                circuit.confirm_parity(log)

    def test_track_connects_only_selected_named_pads_on_their_layer(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = open_board(Path(tmp) / 'sensor').read_text()
        edited, endpoints, zones = circuit.track(original, ROUTE)
        self.assertTrue(zones)
        self.assertEqual(set(endpoints.values()), {('101.225', '99'), ('106', '99')})
        self.assertIn('(segment (start 101.225 99) (end 106 99) (width 0.2) (layer "F.Cu") (net 1)', edited)
        for change in ({'layer': 'B.Cu'}, {'net': '/GND'}, {'width_mm': -1},
                       {'pins': [['U1', '10'], ['TP1', '1']]}, {'path_mm': [[1, 1], [1, 1]]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                circuit.track(original, {**ROUTE, **change})

    def test_drc_must_close_the_requested_pair_and_preserve_other_opens(self):
        ends = {'u': ('10', '20'), 'v': ('15', '22')}
        target = {'items': [{'uuid': 'u', 'pos': {'x': 10, 'y': 20}}, {'uuid': 'v', 'pos': {'x': 15, 'y': 22}}]}
        other = {'items': [{'uuid': 'a'}, {'uuid': 'b'}]}
        before = {'coordinate_units': 'mm', 'schematic_parity': [], 'violations': [],
                  'unconnected_items': [target, other]}
        after = {**before, 'unconnected_items': [other]}
        circuit.check_route(before, after, ends)
        for change in ({'unconnected_items': [target]}, {'unconnected_items': []},
                       {'violations': [{'type': 'clearance'}]}, {'schematic_parity': [{}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                circuit.check_route(before, {**after, **change}, ends)
        with self.assertRaisesRegex(ValueError, 'pad centers'):
            circuit.check_route(before, after, {**ends, 'u': ('11', '20')})

    def test_preserves_quoted_and_escaped_text_and_rejects_nested_sheets(self):
        expected, additions = circuit.wiring(PLAN)
        self.assertEqual(expected, {'/SENSE': {('TP1', '1'), ('TP2', '1')}})
        self.assertEqual(additions, circuit.wiring(PLAN)[1])
        self.assertEqual(len(additions), 4)
        existing = deepcopy(PLAN)
        existing['connections'][0]['use_existing_labels'] = True
        self.assertEqual(circuit.wiring(existing), (expected, additions[1:]))
        sheet = '(kicad_sch (text "quoted \\" (sheet )"))\r\n'
        edited = circuit.insert_records(sheet, additions)
        self.assertTrue(edited.startswith(sheet[:-3]))
        self.assertTrue(edited.endswith(')\r\n'))
        for bad in (edited, '(kicad_sch (sheet (at 1 2)))', '(kicad_sch', sheet + sheet, '(kicad_pcb)'):
            with self.assertRaises(ValueError):
                circuit.insert_records(bad, additions)

    def test_plan_rejects_injection_nonfinite_points_and_ambiguous_pins(self):
        for key, value in [('net', 'evil") (wire'), ('use_existing_labels', 1),
                           ('paths_mm', [[[0, 0], [float('nan'), 0]]]),
                           ('paths_mm', [[[0, 0], [0, 0]]]), ('paths_mm', [[[0, True], [0, 1]]]),
                           ('paths_mm', [[[0, 0], [0.00001, 1]]]), ('pins', [['R1', '1']] * 2)]:
            plan = deepcopy(PLAN)
            plan['connections'][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                circuit.wiring(plan)

    def test_exact_membership_preserves_unrelated_nets_and_requires_progress(self):
        one, two, other = ('R1', '1'), ('R2', '1'), ('R3', '1')
        before = {'loose1': {one}, 'loose2': {two}, '/KEEP': {other}}
        expected = {'/SENSE': {one, two}}
        after = {**expected, '/KEEP': {other}}
        circuit.compare(before, after, expected)
        for start, finish in ((before, expected), (after, after), (before, {'/SENSE': {one, two, other}}),
                              ({'/OTHER': {one, other}}, after), (before, {**after, '/SENSE': {one}})):
            with self.assertRaises(ValueError):
                circuit.compare(start, finish, expected)

    def test_missing_executable_and_occupied_destination_do_not_touch_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = project(root / 'input')
            before = circuit.inventory(source.parent)
            plan = root / 'plan.json'
            plan.write_text(json.dumps(PLAN))
            for dest in (root / 'output', source.parent, source.parent / 'nested'):
                with self.assertRaises(ValueError):
                    circuit.execute(source, plan, dest, str(root / 'missing-cli'))
            self.assertFalse((root / 'output').exists())
            self.assertEqual(before, circuit.inventory(source.parent))


@unittest.skipUnless(CLI, 'Set PE_KICAD_CLI to exercise native wiring and routing')
class NativeCircuit(unittest.TestCase):
    @unittest.skipUnless(PCBNEW, 'Set PE_KICAD_PYTHON to restore the controller with saved fills')
    def test_restore_controller_from_the_kit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            design = root / 'design'
            prefix = 'Lantern-65/Flight-controller/design/'
            with zipfile.ZipFile(MEDIA / 'lantern-65/Lantern-65-design-kit.zip') as archive:
                for name in archive.namelist():
                    if name.startswith(prefix) and not name.endswith('/'):
                        path = design / name[len(prefix):]
                        self.assertTrue(path.resolve().is_relative_to(design.resolve()))
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(archive.read(name))
            restored = restore_controller(design / 'Whoop-F405-A.kicad_pro', root / 'restore', CLI, PCBNEW)
            self.assertTrue(restored.is_file())
            nets = circuit.netlist(root / 'restore/routed/reports/schematic.xml', restored.with_suffix('.kicad_sch').name)
            self.assertEqual((len(nets), sum(map(len, nets.values()))), (59, 146))
            self.assertEqual(nets['/IMU_CS'], {('U1', '20'), ('U2', '12'), ('R4', '2')})

    @unittest.skipUnless(PCBNEW, 'Set PE_KICAD_PYTHON to the matching KiCad 9 Python with pcbnew')
    def test_refill_saves_reopens_and_checks_the_actual_routed_board(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pcb = open_board(root / 'sensor')
            # An import from the project directory would execute this instead of KiCad's module.
            (pcb.parent / 'pcbnew.py').write_text('raise RuntimeError("unexpected project import")')
            before = circuit.inventory(pcb.parent)
            with self.assertRaisesRegex(ValueError, 'does not match CLI'):
                circuit.refill_saved(pcb, PCBNEW, '9.0.999')
            plan = root / 'route.json'
            plan.write_text(json.dumps(ROUTE))
            dest = root / 'routed'
            result = subprocess.run([sys.executable, '-B', str(SCRIPTS / 'circuit.py'), 'route',
                                     str(pcb.with_suffix('.kicad_pro')), str(plan), str(dest),
                                     '--kicad', CLI, '--pcbnew-python', PCBNEW],
                                    capture_output=True, text=True, timeout=180)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            record = json.loads(result.stdout)
            self.assertEqual(record['status'], 'routed')
            self.assertEqual(json.loads((dest / 'reports/manifest.json').read_text())['status'], 'routed')
            self.assertEqual(record['drc_before']['unconnected_items'], 1)
            self.assertEqual(record['drc_after']['unconnected_items'], 0)
            self.assertEqual(record['drc_after']['schematic_parity'], 0)
            saved = record['saved_fills']
            self.assertEqual(saved['before']['pcbnew_version'], record['kicad_version'])
            self.assertEqual(len(saved['before']['filled_zones']), 1)
            self.assertEqual(saved['before']['filled_zones'], saved['after']['filled_zones'])
            self.assertEqual(saved['before']['board_sha256'],
                             circuit.inventory(dest / 'reports')['before-refilled.kicad_pcb'])
            self.assertEqual(saved['after']['board_sha256'], record['board_after_sha256'])
            self.assertEqual(circuit.inventory(dest / 'project', project=True),
                             {**before, pcb.name: record['board_after_sha256']})
            self.assertEqual(before, circuit.inventory(pcb.parent))

    def test_wire_the_five_open_signals_in_the_filmed_starting_sheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / 'start'
            source.mkdir()
            with zipfile.ZipFile(MEDIA / 'lantern-65/Gyro-wiring-exercise.zip') as archive:
                for name in ('Gyro-interface.kicad_pro', 'Gyro-interface.kicad_sch',
                             'Study.kicad_sym', 'sym-lib-table'):
                    (source / name).write_bytes(archive.read('Gyro-wiring/Start/' + name))
            rows = [('SPI1_SCK', '21', '13', 88.9), ('SPI1_MOSI', '23', '14', 93.98),
                    ('SPI1_MISO', '22', '1', 99.06), ('IMU_CS', '20', '12', 104.14),
                    ('IMU_INT1', '26', '4', 109.22)]
            wires = [{'net': name, 'pins': [['U1', left], ['U2', right]], 'use_existing_labels': True,
                      'paths_mm': [[[97.79, y], [124.46, y], [151.13, y]]]} for name, left, right, y in rows]
            plan = root / 'wire.json'
            plan.write_text(json.dumps({'connections': wires}))
            result = circuit.execute(source / 'Gyro-interface.kicad_pro', plan, root / 'wired', CLI)
            self.assertEqual(result['verified_pin_sets'], {'/' + w['net']: w['pins'] for w in wires})
            self.assertEqual(result['erc']['violations'], 0)

    def test_route_recovers_the_selected_open_in_native_drc(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pcb = open_board(root / 'sensor')
            before = circuit.inventory(pcb.parent)
            plan = root / 'route.json'
            plan.write_text(json.dumps(ROUTE))
            dest = root / 'routed'
            result = circuit.execute(pcb.with_suffix('.kicad_pro'), plan, dest, CLI, 'route', True)
            self.assertEqual(result['drc_before']['unconnected_items'], 1)
            self.assertEqual(result['drc_after']['unconnected_items'], 0)
            self.assertEqual(result['drc_after']['schematic_parity'], 0)
            self.assertEqual(result['segments_added'], 1)
            self.assertEqual(result['status'], 'routed_pending_refill')
            saved = json.loads((dest / 'reports/manifest.json').read_text())
            self.assertEqual(saved['status'], result['status'])
            self.assertFalse(saved['saved_fills'])
            if result['zone_refill'] == 'pending':
                with self.assertRaisesRegex(ValueError, 'refill'):
                    circuit.execute(pcb.with_suffix('.kicad_pro'), plan, root / 'strict', CLI, 'route')
            else:
                self.assertEqual(result['zone_refill'], 'in-memory for both checks')
            self.assertTrue((dest / 'reports/before.json').is_file())
            self.assertTrue((dest / 'reports/after.json').is_file())
            # The same endpoints still connect with 2 mm copper, but it shorts neighboring pads.
            plan.write_text(json.dumps({**ROUTE, 'width_mm': 2}))
            with self.assertRaisesRegex(ValueError, 'DRC findings'):
                circuit.execute(pcb.with_suffix('.kicad_pro'), plan, root / 'shorted', CLI, 'route', True)
            self.assertFalse((root / 'shorted').exists())
            self.assertEqual(before, circuit.inventory(pcb.parent))

    def test_create_and_reopen_a_new_signal_and_reject_a_wrong_endpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = project(root / 'new project')
            before = circuit.inventory(source.parent)
            plan = root / 'plan.json'
            plan.write_text(json.dumps(PLAN))
            dest = root / 'edited'
            cmd = [sys.executable, '-B', str(SCRIPTS / 'circuit.py'), 'wire', str(source), str(plan)]
            result = subprocess.run([*cmd, str(dest), '--kicad', CLI], capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            record = json.loads(result.stdout)
            self.assertEqual(record['status'], 'wired')
            self.assertEqual(record['verified_pin_sets'], {'/SENSE': [['TP1', '1'], ['TP2', '1']]})
            self.assertNotEqual(record['schematic_before_sha256'], record['schematic_after_sha256'])
            self.assertGreater(record['erc']['violations'], 0)  # TP3 is intentionally still open.
            self.assertTrue((dest / record['project']).is_file())
            self.assertTrue((dest / 'reports/before.xml').is_file())
            self.assertTrue((dest / 'reports/after.xml').is_file())
            self.assertIn('(wire (pts', (dest / 'project/probe.kicad_sch').read_text())
            wrong = deepcopy(PLAN)
            wrong['connections'][0]['paths_mm'][0][-1] = [101.6, 50.8]
            plan.write_text(json.dumps(wrong))
            failure = subprocess.run([*cmd, str(root / 'wrong'), '--kicad', CLI],
                                     capture_output=True, text=True, timeout=120)
            self.assertEqual(failure.returncode, 2)
            self.assertIn('/SENSE expected', failure.stdout)
            self.assertFalse((root / 'wrong').exists())
            self.assertEqual(before, circuit.inventory(source.parent))
