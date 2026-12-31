"""Check a reoriented, asymmetric print against its installed STEP occurrence."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import build123d as bd

PLUGIN = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering'
sys.path.insert(0, str(PLUGIN / 'scripts'))
import verify_assembly


class PrintRotationTests(unittest.TestCase):
    def test_rotated_enclosure_and_wrong_orientation_with_same_spans(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            recipe = PLUGIN / 'fixtures/sensor-enclosure'
            output = root / 'delivery'
            subprocess.run([sys.executable, '-B', str(recipe / 'geometry/build.py'), str(output)], check=True)
            shutil.copyfile(recipe / 'catalog/parts.csv', output / 'bom.csv')
            config = json.loads((recipe / 'assembly.json').read_text())
            config['inspection']['parts']['BA01'][0]['print_rotation_deg'] = [90, 0, 90]
            (root / 'assembly.json').write_text(json.dumps(config))
            base = bd.import_step(output / 'components/base.step')
            # (x, y, z) -> (z, x, y) via one independent axis-angle transform.
            # Equivalent to +90 around world X followed by +90 around world Z.
            rotated = base.rotate(bd.Axis((0, 0, 0), (1, 1, 1)), 120)
            box = rotated.bounding_box()
            on_bed = bd.Pos(-box.center().X, -box.center().Y, -box.min.Z) * rotated
            path = output / 'print/base.stl'
            self.assertTrue(bd.export_stl(on_bed, path, tolerance=.015, angular_tolerance=.12))
            correct = verify_assembly.verify(output, root)
            self.assertEqual(correct['status'], 'pass', correct)
            printed = next(c for c in correct['checks'] if c['id'] == 'print-base')
            self.assertEqual(printed['actual']['print_rotation_deg'], [90, 0, 90])

            self.assertTrue(bd.export_stl(on_bed.rotate(bd.Axis.Z, 180), path,
                                          tolerance=.015, angular_tolerance=.12))
            wrong = verify_assembly.verify(output, root)
            self.assertEqual(wrong['status'], 'fail', wrong)
            failures = [c for c in wrong['checks'] if c['status'] == 'fail']
            self.assertEqual([c['id'] for c in failures], ['print-base'])
            self.assertEqual(failures[0]['actual']['size_mm'], printed['actual']['size_mm'])
            self.assertIn('surface', failures[0]['actual'])

    def test_angles_require_a_print_and_three_finite_numbers(self):
        for value in (None, 45, '0,0,90', [0, 90], [0, 90, 0, 0], [True, 90, 0],
                      [0, '90', 0], [float('inf'), 0, 0], [0, float('nan'), 0]):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'print_rotation_deg'):
                verify_assembly.print_rotation({'print': 'print/base.stl', 'print_rotation_deg': value})
        with self.assertRaisesRegex(ValueError, 'print_rotation_deg'):
            verify_assembly.print_rotation({'print_rotation_deg': [0, 90, 0]})
        self.assertIsNone(verify_assembly.print_rotation({'print': 'print/base.stl'}))
