"""Exercise installed diagnostics in separate runtimes and check their raw measurements."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering/tools'


class SimulationProbes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / 'run A'

    def invoke(self, python, script, *args, isolated=False, expect=0):
        options = ['-I', '-S'] if isolated else []
        proc = subprocess.run([python, *options, TOOLS / script, '--out', self.out, *args],
                              cwd=self.root, capture_output=True, text=True, timeout=600)
        self.assertEqual(proc.returncode, expect, (proc.stdout + proc.stderr)[-4000:])

    def test_missing_packages_and_existing_results(self):
        for script in ('probe_mujoco.py', 'probe_isaac.py'):
            with self.subTest(script=script):
                self.out = self.root / script
                self.invoke(sys.executable, script, isolated=True, expect=1)
                result = self.out / 'result.json'
                self.assertEqual(json.loads(result.read_text())['status'], 'failed')
                result.write_text('saved results')
                self.invoke(sys.executable, script, isolated=True, expect=1)
                self.assertEqual(result.read_text(), 'saved results')

    def check_physics(self, engine):
        data = json.loads((self.out / 'result.json').read_text())
        self.assertEqual(data['status'], 'passed')
        self.assertEqual(data['engine'], engine)
        for key in ('version', 'host', 'python'):
            self.assertTrue(data[key])
        self.assertAlmostEqual(data['dt_s'], 0.001, delta=1e-8)
        self.assertAlmostEqual(data['observed_dt_s'], 0.001, delta=1e-8)
        self.assertAlmostEqual(data['mass_kg'], 0.2, delta=1e-7)
        self.check_vector(data['com_m'], [0.02, 0, 0], 1e-7)
        self.check_vector(data['inertia_kg_m2'], [0.001, 0.002, 0.0025], 1e-7)
        # Use the specified load and moment, independent of the probe's predictions.
        for case, x in zip(data['cases'], (0.07, 0.02), strict=True):
            self.assertEqual(case['point_x_m'], x)
            self.assertAlmostEqual(case['elapsed_s'], 0.001, delta=1e-8)
            self.check_vector(case['v_com_m_s'], [0, 0, 0.005])
            self.check_vector(case['omega_rad_s'], [0, -0.025 if x == 0.07 else 0, 0])
        return data

    def check_vector(self, actual, expected, tolerance=1e-5):
        for value, answer in zip(actual, expected, strict=True):
            self.assertAlmostEqual(value, answer, delta=tolerance)

    @unittest.skipUnless(os.environ.get('PE_MUJOCO_PYTHON'), 'Set PE_MUJOCO_PYTHON for native MuJoCo')
    def test_mujoco(self):
        self.invoke(os.environ['PE_MUJOCO_PYTHON'], 'probe_mujoco.py')
        self.check_physics('mujoco')
        self.assertTrue((self.out / 'sample.xml').is_file())

    @unittest.skipUnless(os.environ.get('PE_ISAAC_PYTHON'), 'Set PE_ISAAC_PYTHON for native Isaac Sim + RTX')
    def test_isaac(self):
        self.invoke(os.environ['PE_ISAAC_PYTHON'], 'probe_isaac.py', '--camera')
        data = self.check_physics('isaac-sim')
        self.assertEqual(data['physics_status'], 'passed')
        self.assertEqual(data['camera']['status'], 'passed')
        left, right = data['camera']['frames']
        self.assertAlmostEqual(right['time_s'] - left['time_s'], 0.240, delta=1e-6)
        # Project a marker 0.94 m below the lens onto the 256 px square image.
        # Allow a few pixels for the finite sphere, shading and rasterization.
        scale = 256 * 24 / (20.955 * 0.94)
        for frame, x in ((left, -0.119), (right, 0.121)):
            self.assertAlmostEqual(frame['body_x_m'], x, delta=1e-4)
            self.check_vector(frame['marker_px'], [128 + scale * x, 128 - scale * 0.06], 4)
        frames = []
        for i, frame in enumerate((left, right)):
            self.assertEqual(frame['path'], f'frame-{i}.png')
            png = (self.out / frame['path']).read_bytes()
            self.assertTrue(png.startswith(b'\x89PNG\r\n\x1a\n'))
            frames.append(png)
        self.assertNotEqual(*frames)
