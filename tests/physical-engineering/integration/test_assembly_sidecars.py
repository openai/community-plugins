"""Opening an assembly in Finder or Excel must not invalidate its verified files."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering/scripts'
sys.path.insert(0, str(SCRIPTS))
import assembly


class AssemblySidecars(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='assembly-sidecars-')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.baseline = cls.root / 'baseline'
        cls.env = {**os.environ, 'PE_RUNTIME': os.environ.get('PE_RUNTIME', sys.prefix),
                   'PYTHONDONTWRITEBYTECODE': '1'}
        subprocess.run([sys.executable, '-B', str(SCRIPTS / 'engineering.py'), 'assembly-build',
                        str(SCRIPTS.parent / 'fixtures/sensor-enclosure'), str(cls.baseline)],
                       env=cls.env, check=True, capture_output=True, timeout=240)

    def setUp(self):
        self.delivery = self.root / self._testMethodName
        shutil.copytree(self.baseline, self.delivery)

    def test_regular_untracked_sidecars_survive_verification(self):
        for name in ('components/.DS_Store', 'print/.DS_Store', 'source/design/.DS_Store', '~$bom.xlsx'):
            (self.delivery / name).write_bytes(b'sidecar')
        result = subprocess.run([sys.executable, '-B', str(SCRIPTS / 'engineering.py'), 'assembly-verify',
                                 str(self.delivery)], env=self.env, capture_output=True, text=True, timeout=240)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['status'], 'pass')
        runtime = Path(self.env['PE_RUNTIME'])
        env = assembly.environment(self.root / 'comparison-state')
        self.assertEqual(assembly.compare(self.baseline, self.delivery, runtime, env)['status'], 'pass')

    def test_sidecar_symlinks_are_rejected(self):
        for name in ('print/.DS_Store', '~$bom.xlsx'):
            with self.subTest(name=name):
                path = self.delivery / name
                path.symlink_to(self.delivery / 'README.md')
                with self.assertRaisesRegex(assembly.Refused, 'Symlink'):
                    assembly.inspect_receipt(self.delivery)
                path.unlink()

    def test_managed_sidecar_still_has_to_match(self):
        manifest = self.delivery / 'manifest.json'
        receipt = json.loads(manifest.read_text())
        for name in ('source/design/.DS_Store', '~$bom.xlsx'):
            (self.delivery / name).write_bytes(b'managed')
            receipt['sha256'][name] = hashlib.sha256(b'managed').hexdigest()
        manifest.write_text(json.dumps(receipt))
        assembly.inspect_receipt(self.delivery)
        for name in ('source/design/.DS_Store', '~$bom.xlsx'):
            with self.subTest(name=name):
                (self.delivery / name).write_bytes(b'changed')
                with self.assertRaisesRegex(assembly.Refused, 'Changed or missing'):
                    assembly.inspect_receipt(self.delivery)
                (self.delivery / name).write_bytes(b'managed')
