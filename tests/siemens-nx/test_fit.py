"""Live installed-pose STEP checks with only the optional OCP interpreter."""
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / 'plugins/siemens-nx'
CLI = PLUGIN / 'runtime/cli.mjs'
CHECKER = PLUGIN / 'runtime/check_fit.py'
PYTHON = os.environ.get('SIEMENS_NX_FIT_PYTHON')
if not PYTHON and os.environ.get('NX_EXAMPLE_PE_RUNTIME'):
    PYTHON = str(Path(os.environ['NX_EXAMPLE_PE_RUNTIME']) / 'bin/python')


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


@unittest.skipUnless(PYTHON, 'Set SIEMENS_NX_FIT_PYTHON to a dedicated OCP interpreter')
class StandaloneFit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='step-fit-')
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.env = dict(os.environ, SIEMENS_NX_WORKSPACE=str(self.work), SIEMENS_NX_FIT_PYTHON=PYTHON)

    def invoke(self, *args, code=0):
        result = subprocess.run(args, cwd=self.work, capture_output=True, text=True, env=self.env, timeout=60)
        self.assertEqual(result.returncode, code, (result.stdout + result.stderr)[:1000])
        return json.loads(result.stdout)

    def check(self, review, code):
        return self.invoke(PYTHON, '-I', '-B', CHECKER, review, code=code)

    def test_all_six_cases(self):
        fixture = json.loads((PLUGIN / 'examples/port-shift/cases.json').read_bytes())
        board_b = digest(PLUGIN / 'examples/port-shift/step/board-b.step')
        for case in fixture['cases']:
            with self.subTest(case=case['id']):
                review = self.work / case['id']
                receipt = self.invoke('node', CLI, 'handoff', case['id'], review)
                self.assertEqual(receipt['status'], 'unknown')
                code = 0 if case['status'] == 'pass' else 2
                summary = self.check(review, code)
                verified = self.invoke('node', CLI, 'verify', review, receipt['request_sha256'], code=code)
                self.assertEqual(verified['limiting_pair'], case['limiting_pair'])
                self.assertEqual(verified['status'], case['status'])
                self.assertAlmostEqual(verified['measured_mm'], case['measured_mm'], places=7)
                self.assertAlmostEqual(verified['pairwise_overlap_mm3'], case['overlap_mm3'], places=7)
                self.assertEqual(verified['overlap_count'], case['overlap_count'])
                dest = review / 'fit'
                report = json.loads((dest / 'fit.json').read_bytes())
                if case['id'] != 'baseline':
                    self.assertEqual(digest(review / 'exchange/board.step'), board_b)
                    self.assertEqual(report['inputs']['moving']['sha256'], board_b)
                self.assertEqual(report['summary'], summary)
                self.assertEqual(report['request_sha256'], receipt['request_sha256'])
                self.assertEqual(len(report['pairs']), 17)
                self.assertEqual({tuple(p['solid_indices']) for p in report['pairs']},
                                 {(1, n) for n in range(1, 18)})
                self.assertEqual((dest / 'interference.step').exists(), bool(case['overlap_count']))
                for file, meta in report['outputs'].items():
                    self.assertEqual(digest(dest / file), meta['sha256'])

    def test_only_the_aperture_changes(self):
        # Reconstruct the drawing independently, including the indexing hole,
        # outside rounds and counterbores. Equal total volume is insufficient.
        probe = Path(__file__).resolve().parent / 'geometry/measure_panels.py'
        panels = self.invoke(PYTHON, '-I', '-B', probe)
        # Volumes of individual strips removed from and added to Panel A.
        expected = {'a': ([], []), 'contact': ([8], [8]), 'limit': ([16], [16]),
                    'b': ([32], [32]), 'wide': ([24, 24], [])}
        self.assertEqual(panels.keys(), expected.keys())
        for name, (removed, added) in expected.items():
            with self.subTest(panel=name):
                panel = panels[name]
                self.assertEqual(panel['missing'], [])
                self.assertEqual(panel['extra'], [])
                self.assertEqual([round(v, 6) for v in panel['removed']], removed)
                self.assertEqual([round(v, 6) for v in panel['added']], added)

    def test_tool_round_trip_and_no_overwrite(self):
        staged = self.invoke('node', CLI, 'call', 'nx_prepare_example', '{"case_id":"shifted"}')
        args = json.dumps({k: staged[k] for k in ('review_id', 'request_sha256')})
        result = self.invoke('node', CLI, 'call', 'nx_check_fit', args, code=2)
        self.assertEqual(result['status'], 'fail')
        self.assertAlmostEqual(result['pairwise_overlap_mm3'], 4)
        review = Path(staged['folder'])
        original = {p: digest(p) for p in (review / 'fit').iterdir()}
        self.assertEqual(self.check(review, 1)['status'], 'unknown')
        self.assertEqual({p: digest(p) for p in (review / 'fit').iterdir()}, original)
        preview = review / 'fit/interference.step'
        preview.write_bytes((review / 'fit/fit.step').read_bytes())
        stale = subprocess.run(['node', CLI, 'verify', review], capture_output=True, text=True, timeout=15)
        self.assertEqual(stale.returncode, 1)
        self.assertIn('digest', stale.stderr.lower())

    def test_supplied_wrong_solid_count_and_units(self):
        # Both requests have matching file digests. Neither one describes the real solids.
        folder = self.work / 'inputs'
        folder.mkdir()
        panel, board = folder / 'a.step', folder / 'b.step'
        reference = PLUGIN / 'examples/port-shift/step'
        panel.write_bytes((reference / 'panel-a.step').read_bytes())
        board.write_bytes((reference / 'board-b.step').read_bytes())
        for claimed, reason in ((2, 'solid count'), (1, 'millimeters')):
            if claimed == 1:
                panel.write_bytes(panel.read_bytes().replace(b'.MILLI.,.METRE.', b'$,.METRE.'))
            args = dict(enclosure=panel.name, enclosure_revision='A', enclosure_solids=claimed,
                        enclosure_sha256=digest(panel), board=board.name, board_revision='B',
                        board_solids=17, board_sha256=digest(board), minimum_mm=.5, placed=True)
            result = self.invoke('node', CLI, 'call', 'nx_prepare_step_pair', json.dumps(args))
            review = Path(result['folder'])
            refused = self.check(review, 1)
            self.assertEqual(refused['status'], 'unknown')
            self.assertIn(reason, refused['reason'])
            self.assertFalse((review / 'fit').exists())

    def test_stale_inputs_ambiguous_json_and_link_refused(self):
        review = self.work / 'review'
        self.invoke('node', CLI, 'handoff', 'corrected', review)
        board = review / 'exchange/board.step'
        board.write_bytes((PLUGIN / 'examples/port-shift/step/board-a.step').read_bytes())
        self.assertIn('hash', self.check(review, 1)['reason'])
        board.write_bytes((PLUGIN / 'examples/port-shift/step/board-b.step').read_bytes())
        receipt = review / 'review.json'
        original = receipt.read_bytes()
        receipt.write_bytes(b'{"schema": 1,' + original[1:])
        self.assertIn('Duplicate', self.check(review, 1)['reason'])
        receipt.write_bytes(original)
        os.link(board, self.work / 'alias.step')
        self.assertIn('link', self.check(review, 1)['reason'])
        self.assertFalse((review / 'fit').exists())

    def test_complete_containment_and_non_solids(self):
        # Exercise the actual kernel on a different geometry class. The two box
        # boundaries never meet, yet their materials overlap by 2 x 3 x 4 mm.
        probes = """
import json, runpy, sys
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.gp import gp_Pnt
fit = runpy.run_path(sys.argv[1])
outer = BRepPrimAPI_MakeBox(16., 16., 16.).Shape()
inner = BRepPrimAPI_MakeBox(gp_Pnt(2., 3., 4.), 2., 3., 4.).Shape()
try:
    list(fit['solids'](BRepBuilderAPI_MakeVertex(gp_Pnt()).Shape()))
except fit['Refused']:
    pass
else:
    raise ValueError('Accepted loose geometry')
print(json.dumps(fit['measure'](('fixed', outer), ('moving', inner), [1, 1], [])))
"""
        row = self.invoke(PYTHON, '-I', '-B', '-c', probes, CHECKER)
        self.assertEqual(row['distance_mm'], 0)
        self.assertEqual(len(row['intersections']), 1)
        self.assertAlmostEqual(row['intersections'][0]['volume_mm3'], 24)


if __name__ == '__main__':
    unittest.main()
