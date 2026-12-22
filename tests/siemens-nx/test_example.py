"""Portable regression checks and an opt-in remeasurement of the seven STEP exports."""
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / 'plugins' / 'siemens-nx' / 'examples' / 'port-shift'
PE = ROOT / 'plugins' / 'physical-engineering'
RUNTIME = os.environ.get('NX_EXAMPLE_PE_RUNTIME')
# Each tuple specifies the release drawing and board revisions, nominal solid
# separation, common material volume and the decision at the 0.5 mm limit.
EXPECTED = {
    'baseline': ('a', 'a', 1.5, 0, 'pass'),
    'shifted': ('a', 'b', 0, 4, 'fail'),
    'corrected': ('b', 'b', 1.5, 0, 'pass'),
    'wide': ('wide', 'b', 1, 0, 'pass'),
    'limit': ('limit', 'b', .5, 0, 'pass'),
    'contact': ('contact', 'b', 0, 0, 'fail'),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


class PortShiftExample(unittest.TestCase):
    def setUp(self):
        self.data = read(EXAMPLE / 'cases.json')

    def test_step_inventory(self):
        self.assertEqual((self.data['schema'], self.data['units'], self.data['minimum_mm']), (1, 'mm', .5))
        self.assertIs(self.data['provenance']['native_nx'], False)
        actual = {p.relative_to(EXAMPLE).as_posix() for p in (EXAMPLE / 'step').glob('*.step')}
        expected = {f'step/panel-{p}.step' for p, *_ in EXPECTED.values()}
        expected.update(f'step/board-{b}.step' for _, b, *_ in EXPECTED.values())
        self.assertEqual(actual, expected)
        self.assertEqual(self.data['files'].keys(), expected)
        for name, info in self.data['files'].items():
            with self.subTest(name=name):
                file = EXAMPLE / name
                self.assertFalse(file.is_symlink())
                self.assertEqual(digest(file), info['sha256'])
                cad = file.read_text(encoding='ascii')
                self.assertTrue(cad.startswith('ISO-10303-21;') and cad.rstrip().endswith('END-ISO-10303-21;'))
                panel = 'panel' in name
                self.assertEqual(info['solid_count'], 1 if panel else 17)
                self.assertEqual(info['bounds_mm'], [[-24, 0, -10], [24, 2, 10]] if panel
                                 else [[-18, -1.8, -3.6], [18, 30, 2]])
                if panel:
                    # 48 x 20 rectangle with R3 corners, window, asymmetric
                    # indexing hole, two through bores and front counterbores.
                    width = 16 if 'wide' in name else 13
                    gross = (48 * 20 - (4 - math.pi) * 3**2 - width * 8) * 2
                    removed = math.pi * (2 + 4 * 1.6**2 + 2 * .6 * (2.8**2 - 1.6**2))
                    self.assertAlmostEqual(info['volume_mm3'], gross - removed, places=5)
                else:
                    for component in ('J1', 'PCB', 'U1', 'TP1', 'J1-pad-8'):
                        self.assertTrue(f"PRODUCT('{component}'," in cad, component)
                    self.assertEqual(info['volume_mm3'], self.data['files']['step/board-a.step']['volume_mm3'])

    def test_six_analytic_results(self):
        self.assertEqual([c['id'] for c in self.data['cases']], list(EXPECTED))
        for case in self.data['cases']:
            with self.subTest(case=case['id']):
                panel, board, gap, volume, status = EXPECTED[case['id']]
                self.assertEqual(case['panel'], f'step/panel-{panel}.step')
                self.assertEqual(case['board'], f'step/board-{board}.step')
                width = 16 if panel == 'wide' else 13
                center = {'a': 0, 'b': 2, 'wide': 0, 'limit': 1, 'contact': .5}[panel]
                connector = {'a': 0, 'b': 2}[board]
                self.assertEqual((case['opening_width_mm'], case['opening_x_mm'], case['connector_x_mm']),
                                 (width, center, connector))
                margin = (width - 10) / 2 - abs(connector - center)
                self.assertEqual(case['signed_margin_mm'], margin)
                self.assertEqual(case['measured_mm'], max(0, margin))
                self.assertEqual(case['measured_mm'], gap)
                self.assertAlmostEqual(math.dist(*case['closest_mm']), gap)
                self.assertEqual(case['overlap_mm3'], max(0, -margin) * 4 * 2)
                self.assertEqual(case['overlap_mm3'], volume)
                self.assertEqual(case['overlap_count'], int(volume > 0))
                self.assertEqual(case['status'], status)
                self.assertEqual(case['limiting_pair'], ['fixed', 'moving/J1[1]'])
                if case['id'] in ('limit', 'contact'):
                    # Right wall and J1 edge. Y and Z are non-unique along the faces.
                    self.assertEqual([pt[0] for pt in case['closest_mm']], [7 + gap, 7])

    @unittest.skipUnless(RUNTIME, 'Set NX_EXAMPLE_PE_RUNTIME to a prepared Physical Engineering runtime')
    def test_physical_engineering(self):
        """Run the actual PE CLIs, compare reimported solids and test a stale handoff."""
        with tempfile.TemporaryDirectory(prefix='nx-shift-') as tmp:
            root = Path(tmp).resolve()

            def cli(script, *arguments, code=0):
                args = [sys.executable, '-E', '-s', '-B', str(PE / script), *map(str, arguments)]
                proc = subprocess.run(args, text=True, capture_output=True, timeout=180, cwd=root)
                self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
                return json.loads(proc.stdout)

            runtime = Path(RUNTIME).resolve()
            rebuild = root / 'rebuilt'
            generator = Path(__file__).parent / 'geometry' / 'generate.py'
            subprocess.run([runtime / 'bin/python', '-E', '-s', '-B', generator.resolve(), rebuild],
                           check=True, cwd=root, timeout=180)
            regenerated = read(rebuild / 'cases.json')
            self.assertEqual(regenerated['geometry'], self.data['geometry'])
            for name, info in self.data['files'].items():
                for key in ('bounds_mm', 'solid_count', 'volume_mm3'):
                    self.assertEqual(regenerated['files'][name][key], info[key], name)
            engine = 'scripts/engineering.py'
            inventories = {}
            for name, meta in self.data['files'].items():
                report = cli(engine, 'inspect-step', EXAMPLE / name, '--runtime', runtime)
                self.assertEqual(report['status'], 'pass')
                self.assertEqual(report['issues'], [])
                for field in ('sha256', 'bounds_mm', 'solid_count'):
                    self.assertEqual(report[field], meta[field], name)
                inventories[name] = {r['name']: r['bounds_mm'] for r in report['occurrences']}

            for case in self.data['cases']:
                tag = case['id']
                fixed, moving = EXAMPLE / case['panel'], EXAMPLE / case['board']
                board = inventories[case['board']]
                self.assertEqual(board['Controller/PCB[1]'], [[-18, 6, -3.6], [18, 30, -2]])
                x = case['connector_x_mm']
                self.assertEqual(board['Controller/J1[1]'], [[x - 5, -1.8, -2], [x + 5, 12, 2]])
                fit = root / tag
                result = cli(engine, 'assembly-fit', fixed, moving, fit, '--min-mm', .5,
                             '--runtime', runtime, code=0 if case['status'] == 'pass' else 2)
                report = read(fit / 'fit.json')
                self.assertEqual(report['inputs']['fixed']['sha256'], digest(fixed))
                self.assertEqual(report['inputs']['moving']['sha256'], digest(moving))
                self.assertEqual(report['settings']['translate_mm'], [0, 0, 0])
                self.assertEqual(report['settings']['rotate_deg'], [0, 0, 0])
                self.assertEqual(result['status'], case['status'])
                self.assertEqual(report['summary']['status'], case['status'])
                self.assertAlmostEqual(result['measured_mm'], case['measured_mm'], places=6)
                self.assertAlmostEqual(result['pairwise_overlap_mm3'], case['overlap_mm3'], places=6)
                self.assertEqual(result['overlap_count'], case['overlap_count'])
                self.assertEqual(report['pairs'][0]['moving'], 'moving/J1[1]')
                self.assertGreater(min(r['distance_mm'] for r in report['pairs'][1:]), 2)
                reopened = cli(engine, 'inspect-step', fit / 'fit.step', '--runtime', runtime)
                self.assertEqual(reopened['issues'], [])
                self.assertEqual(reopened['solid_count'], 18)
                self.assertCountEqual([r['bounds_mm'] for r in reopened['occurrences']],
                                      [*inventories[case['panel']].values(), *board.values()])
                self.assertEqual((fit / 'interference.step').exists(), bool(case['overlap_count']))
                if tag == 'shifted':
                    bounds = [[6.5, 0, -2], [7, 2, 2]]
                    self.assertEqual(report['pairs'][0]['intersections'][0]['bounds_mm'], bounds)
                    common = cli(engine, 'inspect-step', fit / 'interference.step', '--runtime', runtime)
                    self.assertEqual(common['solid_count'], 1)
                    self.assertEqual(common['bounds_mm'], bounds)

            # Preserve evidence for the corrected assembly. A substituted board
            # must invalidate the recorded fit, even when the bounds match.
            for name in ('board-b', 'panel-b'):
                shutil.copyfile(EXAMPLE / 'step' / (name + '.step'), root / (name + '.step'))
            exchange = 'scripts/exchange.py'
            requirement = root / 'requirement.json'
            requirement.write_text('{"minimum_mm": 0.5}\n', encoding='utf-8')
            cli(exchange, 'record', '.', 'nx-fit-b', '--source', 'Port Shift B',
                '--input', 'requirement.json',
                '--input', 'panel-b.step', '--input', 'board-b.step',
                '--output', 'corrected/fit.json', '--output', 'corrected/fit.step')
            (root / 'decision.txt').write_text('Nominal clearance passes.\n', encoding='utf-8')
            cli(exchange, 'record', '.', 'review-b', '--source', 'Nominal clearance review',
                '--input', 'corrected/fit.json', '--output', 'decision.txt')
            self.assertEqual(cli(exchange, 'check', '.')['status'], 'files_match')
            preview = cli('tools/impact.py', '.', '--changed', 'board-b.step', code=2)
            self.assertEqual([x['id'] for x in preview['affected']], ['nx-fit-b', 'review-b'])
            self.assertEqual(preview['affected'][1]['reasons'][0]['via'], 'corrected/fit.json')
            requirement.write_text('{"minimum_mm": 2.0}\n', encoding='utf-8')
            self.assertIn('requirement.json', cli(exchange, 'check', '.', code=1)['reason'])
            requirement.write_text('{"minimum_mm": 0.5}\n', encoding='utf-8')
            shutil.copyfile(EXAMPLE / 'step/board-a.step', root / 'board-b.step')
            self.assertIn('board-b.step', cli(exchange, 'check', '.', code=1)['reason'])


if __name__ == '__main__':
    unittest.main()
