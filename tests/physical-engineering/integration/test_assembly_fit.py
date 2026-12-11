"""Inspect real STEP interfaces, including retained failing candidates."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import build123d as bd

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / 'plugins/physical-engineering/scripts'
sys.path.insert(0, str(SCRIPTS))
import assembly
import assembly_fit
import verify_assembly


class AssemblyFit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='fit-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.fixed = self.root / 'fixed.step'
        self.moving = self.root / 'moving.step'

    def inventory(self, path, expected):
        before = path.read_bytes()
        proc = subprocess.run([sys.executable, '-B', SCRIPTS / 'engineering.py', 'inspect-step', path,
                               '--runtime', os.environ.get('PE_RUNTIME', sys.prefix)],
                              capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
        self.assertEqual(path.read_bytes(), before)
        if expected == 1:
            self.assertEqual(proc.stdout, '')
            return json.loads(proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result['sha256'], hashlib.sha256(before).hexdigest())
        self.assertEqual(result['file'], path.name)
        return result

    def test_inventory_uses_placed_bounds_and_disambiguates_repeated_labels(self):
        pins = []
        for x in (1, 6):
            pin = bd.Box(2, 4, 6)
            pin.label = 'pin'
            pin.location = bd.Pos(x, 0, 0)
            pins.append(pin)
        socket = bd.Compound(children=pins, label='socket')
        socket.location = bd.Pos(10, 20, 30) * bd.Rot(Z=90)
        bd.export_step(bd.Compound(children=[socket], label='panel'), self.fixed)
        result = self.inventory(self.fixed, 0)
        self.assertEqual(result['status'], 'pass')
        self.assertEqual(result['issues'], [])
        self.assertEqual((result['occurrence_count'], result['solid_count']), (2, 2))
        self.assertEqual(result['bounds_mm'], [[8, 20, 27], [12, 27, 33]])
        self.assertEqual(result['occurrences'], [
            dict(name='panel/socket[1]/pin[1]', solid_count=1, bounds_mm=[[8, 20, 27], [12, 22, 33]]),
            dict(name='panel/socket[1]/pin[2]', solid_count=1, bounds_mm=[[8, 25, 27], [12, 27, 33]])])

    def test_inventory_reports_every_loose_surface_and_fit_refuses_mixed_leaves(self):
        # The detached surface in the same leaf extends above the solid.
        # Testing only solids would silently overstate the available clearance.
        mixed = bd.Compound([bd.Box(2, 3, 4), bd.Pos(0, 0, 5) * bd.Rectangle(2, 3)], label='body')
        plane = bd.Pos(0, 0, 7) * bd.Rectangle(1, 2)
        plane.label = 'overlay'
        bd.export_step(bd.Compound(children=[mixed, plane], label='module'), self.moving)
        result = self.inventory(self.moving, 2)
        self.assertEqual(result['status'], 'fail')
        self.assertEqual((result['occurrence_count'], result['solid_count']), (2, 1))
        self.assertEqual([i['name'] for i in result['issues']], ['module/body[1]', 'module/overlay[1]'])
        self.assertTrue(all('shell=1' in i['reason'] for i in result['issues']))
        self.assertEqual(result['bounds_mm'][1][2], 7)
        bd.export_step(bd.Pos(0, 0, 6) * bd.Box(4, 4, 1), self.fixed)
        output = self.root / 'unusable'
        proc = subprocess.run([sys.executable, '-B', SCRIPTS / 'engineering.py', 'assembly-fit',
                               self.fixed, self.moving, output, '--min-mm', '1',
                               '--runtime', os.environ.get('PE_RUNTIME', sys.prefix)],
                              capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        reason = json.loads(proc.stderr)['reason']
        self.assertRegex(reason, r'moving/body\[1\].*shell=1.*inspect-step')
        self.assertNotIn('Traceback', reason)
        self.assertFalse(output.exists())

    def test_unreadable_step_refuses_without_a_partial_inventory(self):
        self.fixed.write_text('broken STEP data')
        result = self.inventory(self.fixed, 1)
        self.assertEqual(result['status'], 'refused')
        self.assertIn('fixed.step', result['reason'])

    def test_fit_evidence_follows_measured_bytes_during_reexport(self):
        # Both tools may export the same basename. The installed pair overlaps,
        # but briefly replacing one export with a distant part would give a pass.
        other = self.root / 'other'
        other.mkdir()
        moving = other / self.fixed.name
        bd.export_step(bd.Box(4, 4, 4), self.fixed)
        bd.export_step(bd.Box(2, 2, 2), moving)
        replacement = self.root / 'replacement.step'
        bd.export_step(bd.Pos(0, 0, 10) * bd.Box(2, 2, 2), replacement)
        original = moving.read_bytes()
        load = bd.import_step

        def reexport(path):
            # Restore the original before hashing. Comparing just before
            # and after the run misses this temporary replacement.
            moving.write_bytes(replacement.read_bytes())
            try:
                return load(path)
            finally:
                moving.write_bytes(original)

        def run_in_process(runtime, script, stage, env, fixed, mobile, config):
            with patch.object(sys, 'argv', [script, stage, fixed, mobile, config]):
                assembly_fit.main()

        runtime = Path(os.environ.get('PE_RUNTIME', sys.prefix))
        out = self.root / 'out'
        with patch.object(assembly, 'run_stage', run_in_process), patch.object(bd, 'import_step', reexport):
            result = assembly.fit(self.fixed, moving, out, runtime, dict(min_mm=1))
        self.assertEqual(result['status'], 'fail')
        report = json.loads((out / 'fit.json').read_text())
        self.assertEqual(report['inputs'], {
            'fixed': dict(file=self.fixed.name, sha256=hashlib.sha256(self.fixed.read_bytes()).hexdigest()),
            'moving': dict(file=moving.name, sha256=hashlib.sha256(original).hexdigest()),
        })
        self.assertAlmostEqual(report['summary']['pairwise_overlap_mm3'], 8)
        self.assertEqual({p.name for p in out.iterdir()}, {'fit.json', 'fit.step', 'interference.step'})

        def replace_after_measurement(*args):
            run_in_process(*args)
            self.fixed.write_bytes(replacement.read_bytes())

        refused = self.root / 'changed'
        with patch.object(assembly, 'run_stage', replace_after_measurement):
            with self.assertRaisesRegex(ValueError, 'fixed STEP input changed'):
                assembly.fit(self.fixed, moving, refused, runtime, dict(min_mm=1))
        self.assertFalse(refused.exists())

    def test_contact_containment_and_transformed_clearance(self):
        bd.export_step(bd.Box(8, 10, 12), self.fixed)
        bd.export_step(bd.Box(2, 4, 6), self.moving)

        def inspect(z):
            return assembly_fit.inspect(self.fixed, self.moving, dict(
                min_mm=0, rotate_deg=[90, 0, 0], translate_mm=[0, 0, z]))['summary']

        inside = inspect(0)
        self.assertEqual(inside['status'], 'fail')
        self.assertAlmostEqual(inside['pairwise_overlap_mm3'], 48)
        self.assertEqual(inspect(8)['status'], 'pass')
        self.assertAlmostEqual(inspect(8.75)['measured_mm'], .75)

    def test_inclusive_clearance_allows_only_step_roundoff(self):
        bd.export_step(bd.Box(2, 2, 2), self.fixed)
        bd.export_step(bd.Box(2, 2, 2), self.moving)

        def inspect(x, minimum):
            return assembly_fit.inspect(self.fixed, self.moving, dict(
                min_mm=minimum, translate_mm=[x, 0, 0]))['summary']

        # The exact 0.8 mm gap can round down when subtracting the face positions.
        equal = inspect(2.8, .8)
        self.assertAlmostEqual(equal['measured_mm'], .8, places=12)
        self.assertEqual(equal['status'], 'pass')
        self.assertEqual(inspect(2.7999999, .8)['status'], 'fail')
        self.assertEqual(inspect(2, 1e-10)['status'], 'fail')
        overlap = inspect(1.99, 0)
        self.assertGreater(overlap['pairwise_overlap_mm3'], 0)
        self.assertEqual(overlap['status'], 'fail')

    def test_declared_gap_distinguishes_a_cavity_from_buried_material(self):
        # The chip sits 1 mm from the nearest face in both cases. Each
        # assembly extends past the other, hiding containment if only the
        # bounding boxes of the two groups are compared.
        (self.root / 'bom.csv').write_text('ID,Scope,Qty\nH,Fitted,1\nP,Fitted,1\n')
        for hollow in (True, False):
            with self.subTest(hollow=hollow):
                config = dict(schema=1, bom=dict(scopes=['Fitted', 'Bench']), inspection=dict(
                    parts={'H': [dict(node='housing', center_mm=[-2.5 if hollow else -3.5, 0, 0])],
                           'P': [dict(node='payload', center_mm=[4, 0, 0])]},
                    unmodeled={}, gaps=[dict(id='package', nodes=['housing', 'payload'], min_mm=.9, max_mm=1.1)]))
                (self.root / 'assembly.json').write_text(json.dumps(config))
                body = bd.Box(8, 8, 8) - bd.Box(4, 4, 4) if hollow else bd.Box(4, 4, 4)
                tab = bd.Pos(-8, 0, 0) * bd.Box(2, 2, 2)
                body.label, tab.label = 'body', 'tab'
                housing = bd.Compound(children=[body, tab], label='housing')
                chip, other = bd.Box(2, 2, 2), bd.Pos(8, 0, 0) * bd.Box(2, 2, 2)
                chip.label, other.label = 'chip', 'other'
                payload = bd.Compound(children=[chip, other], label='payload')
                model = bd.Compound(children=[housing, payload], label='assembly')
                bd.export_step(model, self.root / 'assembly.step')
                bd.export_gltf(model, self.root / 'assembly.glb', binary=True)
                report = verify_assembly.verify(self.root, self.root)
                self.assertEqual(report['status'], 'pass' if hollow else 'fail', report)
                gap = next(c for c in report['checks'] if c['id'] == 'gap-package')
                self.assertEqual(gap['status'], report['status'])
                self.assertAlmostEqual(gap['actual']['measured_mm'], 1 if hollow else 0)

    def test_full_turn_and_play_must_fit_even_if_static_part_clears(self):
        # A rotary dial inside a ring. The full dial, including its displacement,
        # must clear the fixed rim at every angle.
        bd.export_step(bd.Cylinder(10, 2) - bd.Cylinder(8, 4), self.fixed)
        bd.export_step(bd.Box(12, 2, 1), self.moving)

        def inspect(**options):
            return assembly_fit.inspect(self.fixed, self.moving, dict(min_mm=1, **options))['summary']

        self.assertEqual(inspect()['status'], 'pass')
        swept = inspect(sweep_radius_mm=6.5, radial_play_mm=.6)
        self.assertAlmostEqual(swept['measured_mm'], .9)
        self.assertEqual(swept['status'], 'fail')
        self.assertGreater(inspect(sweep_radius_mm=6.5, radial_play_mm=2)['overlap_count'], 0)
        with self.assertRaisesRegex(ValueError, 'extends beyond'):
            inspect(sweep_radius_mm=5)
        with self.assertRaises(ValueError):
            inspect(radial_play_mm=.5)

    def test_recipe_gates_on_real_component_clearance(self):
        recipe = SCRIPTS.parent / 'fixtures/sensor-enclosure'
        out = self.root / 'out'
        out.mkdir()
        subprocess.run([sys.executable, '-B', recipe / 'geometry/build.py', out], check=True, capture_output=True)
        (out / 'bom.csv').write_bytes((recipe / 'catalog/parts.csv').read_bytes())
        config = json.loads((recipe / 'assembly.json').read_text())
        fit = dict(id='installed', fixed='components/lid.step', moving='components/sensor_board.step', min_mm=6.3)
        config['inspection']['fits'] = [fit]
        for limit, status in [(6.3, 'fail'), (6.1, 'pass')]:
            fit['min_mm'] = limit
            (self.root / 'assembly.json').write_text(json.dumps(config))
            report = verify_assembly.verify(out, self.root)
            self.assertEqual(report['status'], status, report.get('error'))
            result = next(c for c in report['checks'] if c['id'] == 'fit-installed')
            self.assertEqual(result['status'], status)
            self.assertAlmostEqual(result['actual']['measured_mm'], 6.2)

    def test_filmed_board_against_three_archived_revisions(self):
        # Only the actual exported STEP inputs are used. No saved fit reports
        # or project-specific code are read or executed by this regression.
        archive = ROOT / 'docs/media/physical-engineering/lantern-65/Lantern-65-design-kit.zip'
        with ZipFile(archive) as kit:
            self.moving.write_bytes(kit.read('Lantern-65/Flight-controller/assembly/Whoop-F405-A-mechanical.step'))
            for i, (name, expected, count, gap) in enumerate([
                ('boards/intermediate-frame/frame.step', 'fail', 6, 0.),
                ('boards/board-window-trial/frame.step', 'fail', 0, .428897),
                ('components/frame.step', 'pass', 0, .694849),
            ]):
                self.fixed.write_bytes(kit.read('Lantern-65/Aircraft/' + name))
                output = self.root / f'candidate {i}'
                proc = subprocess.run([sys.executable, '-B', SCRIPTS / 'engineering.py', 'assembly-fit',
                                       self.fixed, self.moving, output, '--min-mm', '.5',
                                       '--translate-mm', '0', '0', '6', '--runtime', os.environ.get('PE_RUNTIME', sys.prefix)],
                                      capture_output=True, text=True, timeout=300)
                self.assertEqual(proc.returncode, 0 if expected == 'pass' else 2, proc.stdout + proc.stderr)
                report = json.loads((output / 'fit.json').read_text())
                result = report['summary']
                self.assertEqual(result['status'], expected)
                self.assertEqual(result['overlap_count'], count)
                self.assertAlmostEqual(result['measured_mm'], gap, places=5)
                self.assertTrue((output / 'fit.step').is_file())
                self.assertEqual((output / 'interference.step').exists(), bool(count))
                if count:
                    solids = bd.import_step(output / 'interference.step').solids()
                    self.assertEqual(len(solids), count)
                    self.assertAlmostEqual(sum(s.volume for s in solids), 15.189398, places=4)
                    self.assertAlmostEqual(result['pairwise_overlap_mm3'], 15.189398, places=4)
