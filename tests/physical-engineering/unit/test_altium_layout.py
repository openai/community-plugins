"""Portable layout plan and staging tests. Native checks require Designer."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering/scripts'
sys.path.insert(0, str(SCRIPTS))
try:
    import altium_layout
finally:
    sys.path.pop(0)


MOVE = {'ref': 'R1', 'from_mm': [10, 10], 'to_mm': [9, 10]}
ROUTE = {'net': 'LED_A', 'pins': [['R1', '2'], ['D1', '2']], 'layer': 'Top Layer',
         'width_mm': 0.35, 'bends_mm': [[12, 9], [16, 9]]}
VIA = {'at': 1, 'diameter_mm': 0.6, 'hole_mm': 0.3}


class LayoutStaging(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.board = self.root / 'source' / 'indicator.PcbDoc'
        self.board.parent.mkdir()
        self.board.write_bytes(b'opaque board data')
        self.plan = self.root / 'plan.json'
        self.stage = self.root / 'review'

    def prepare(self, plan):
        self.plan.write_text(json.dumps(plan), encoding='utf-8')
        return altium_layout.prepare(self.board, self.plan, self.stage)

    def test_documented_indicator_cli_package_and_request(self):
        guide = (SCRIPTS.parent / 'references/altium-layout.md').read_text(encoding='utf-8')
        example = guide.split('```json\n', 1)[1].split('```', 1)[0]
        fixture = SCRIPTS.parent / 'references/altium-indicator/layout.json'
        self.assertEqual(json.loads(example), json.loads(fixture.read_bytes()))
        self.plan.write_text(example, encoding='utf-8')
        proc = subprocess.run([sys.executable, '-IS', str(SCRIPTS / 'altium_layout.py'), str(self.board),
                               str(self.plan), str(self.stage)], capture_output=True, text=True,
                              cwd=self.root, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result['native_checks'], 'not run')
        self.assertRegex(result['board'], r'^PE-Layout-[a-f0-9]{32}\.PcbDoc$')
        self.assertEqual(result['request'], result['board'].removesuffix('.PcbDoc') + '.layout.txt')
        self.assertEqual(result['script_project'], 'Layout.PrjScr')
        self.assertEqual((self.stage / result['board']).read_bytes(), self.board.read_bytes())
        self.assertFalse((self.stage / result['board']).samefile(self.board))
        for name in ('Layout.PrjScr', 'Layout.pas'):
            self.assertEqual((self.stage / name).read_bytes(), (SCRIPTS / 'altium_designer' / name).read_bytes())
        self.assertEqual((self.stage / 'plan.json').read_bytes(), self.plan.read_bytes())
        lines = (self.stage / result['request']).read_text().splitlines()
        self.assertEqual(lines[:4], ['PE-LAYOUT-1', result['board'], 'routes', '3'])
        offset = 4
        for net, count in [('VCC', 2), ('LED_A', 2), ('RETURN', 5)]:
            self.assertEqual(lines[offset], net)
            self.assertEqual(lines[offset+5:offset+9], ['Top Layer', '350', '0', str(count)])
            offset += 9 + 4 * count
        self.assertEqual(offset, len(lines))
        self.assertEqual(lines[-8:], ['5460', '5000', '0', '0', '0', '0', '0', '0'])

    def test_path_matches_native_record_offsets_and_via_indexing(self):
        route = dict(ROUTE, layer='Bottom Layer', vias=[VIA, dict(VIA, at=2)],
                     path_mm=[[11.462, 10], [12, 9], [16, 9], [16.6, 10]])
        del route['bends_mm']
        result = self.prepare({'routes': [route]})
        lines = (self.stage / result['request']).read_text().splitlines()
        self.assertEqual(lines[4:13], ['LED_A', 'R1', '2', 'D1', '2', 'Bottom Layer', '350', '1', '4'])
        self.assertEqual(list(map(int, lines[13:])), [
            11462, 10000, 0, 0, 12000, 9000, 600, 300, 16000, 9000, 600, 300, 16600, 10000, 0, 0])

    def test_moves_preserve_signed_input_and_reject_reused_output(self):
        guide = (SCRIPTS.parent / 'references/altium-layout.md').read_text(encoding='utf-8')
        example = json.loads(guide.split('```json\n')[2].split('```')[0])
        self.assertEqual(example, {'moves': [MOVE]})
        parts = json.loads((SCRIPTS.parent / 'references/altium-indicator/parts.json').read_bytes())
        self.assertEqual(MOVE['from_mm'], parts['components']['R1']['at_mm'])
        result = self.prepare({'moves': [MOVE, dict(MOVE, ref='D1', from_mm=[-1.251, 5], to_mm=[18, 10])]})
        self.assertEqual((self.stage / result['request']).read_text().splitlines()[2:],
                         ['moves', '2', 'R1', '10000', '10000', '9000', '10000',
                          'D1', '-1251', '5000', '18000', '10000'])
        with self.assertRaises(ValueError):
            self.prepare({'moves': [MOVE]})

    def test_reject_ambiguous_or_untrusted_actions(self):
        plans = [None, {}, {'moves': [MOVE], 'routes': [ROUTE]}, {'moves': []}, {'routes': [ROUTE] * 17},
                 {'moves': [MOVE, dict(MOVE, ref='r1')]}, {'routes': [ROUTE, dict(ROUTE, net='N')]},
                 {'routes': [ROUTE, dict(ROUTE, pins=[['R2', '1'], ['D2', '1']])]}]
        plans.extend({'moves': [move]} for move in [
            None, dict(MOVE, ref='A\r\n2'), dict(MOVE, ref=''), dict(MOVE, save=True),
            dict(MOVE, from_mm=[9, 10]), dict(MOVE, to_mm=[True, 0]),
            dict(MOVE, to_mm=[1, float('nan')]), dict(MOVE, from_mm=[0.0001, 1])])
        plans.extend({'routes': [route]} for route in [
            {}, dict(ROUTE, path_mm=[[0, 0], [1, 1]]), dict(ROUTE, bends_mm=[[0, 0], [0, 0]]),
            dict(ROUTE, bends_mm=[[i, 0] for i in range(63)]), dict(ROUTE, bends_mm=['1', '2']),
            dict(ROUTE, width_mm=0.1255), dict(ROUTE, net='A\nB'), dict(ROUTE, save=True),
            dict(ROUTE, vias={}), dict(ROUTE, vias=[VIA, VIA]), dict(ROUTE, vias=[dict(VIA, hole_mm=0.6)]),
            *(dict(ROUTE, vias=[dict(VIA, at=at)]) for at in (0, -1, 1.5, 3, True, '1', None))])
        for plan in plans:
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                self.prepare(plan)
            self.assertFalse(self.stage.exists())

    def test_reject_truncated_path_and_duplicate_fields(self):
        route = {k: v for k, v in ROUTE.items() if k != 'bends_mm'}
        for path in ([], [[1, 1]], [[1, 1], None]):
            with self.assertRaises(ValueError):
                self.prepare({'routes': [dict(route, path_mm=path)]})
        self.plan.write_text('{"moves":[],"moves":[]}')
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            altium_layout.prepare(self.board, self.plan, self.stage)
        self.assertFalse(self.stage.exists())
