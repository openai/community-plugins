"""Follow a supplied display from STEP and part records into a rebuildable mounting check."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering/scripts'
sys.path.insert(0, str(SCRIPTS))
import assembly


class AssemblyInputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='display-fit-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.design = self.root / 'display'
        self.inputs = self.design / 'inputs'
        self.delivery = self.root / 'panel-b'
        self.cli = [sys.executable, '-B', SCRIPTS / 'engineering.py']
        guide = (SCRIPTS.parent / 'references/imported-assembly.md').read_text()
        self.blocks = re.findall(r'^```sh\n(.*?)^```$', guide, re.M | re.S)

    def invoke(self, *args, error=None, code=0):
        env = {**os.environ, 'PE_RUNTIME': os.environ.get('PE_RUNTIME', sys.prefix),
               'PE_PLUGIN': str(SCRIPTS.parent), 'PATH': str(Path(sys.executable).parent) + os.pathsep + os.environ['PATH']}
        p = subprocess.run(args, cwd=self.root, env=env, capture_output=True, text=True, timeout=240)
        self.assertEqual(p.returncode, 1 if error else code, p.stdout + p.stderr)
        if error:
            self.assertIn(error, p.stderr)
        else:
            return p.stdout

    def make_display(self):
        # Exercise the published commands as a user would, including the custom
        # analysis, its input/output record and imports relative to the recipe.
        sample, analysis, recipe, commands, replacement = self.blocks
        self.invoke('sh', '-ec', '\n'.join((sample, analysis, recipe)))
        return commands.strip().splitlines(), replacement

    def test_supplied_step_is_measured_and_records_survive_a_detached_rebuild(self):
        (build, verify, rebuild), replacement = self.make_display()
        (self.inputs / '.DS_Store').write_bytes(b'Finder metadata')
        (self.inputs / 'extra.py').write_text('raise RuntimeError("Attachments must stay inert")\n')
        (self.design / 'private.txt').write_text('Outside the selected inputs')
        for command in (build, verify):
            result = json.loads(self.invoke('sh', '-ec', command))
            self.assertEqual(result['exchange_records'], ['display-review'])
        report = json.loads((self.delivery / 'measurements.json').read_text())
        fit = next(c for c in report['checks'] if c['id'] == 'fit-window')
        self.assertEqual(fit['actual']['measured_mm'], 1)
        self.assertIn('source/design/inputs/parts.csv', (self.delivery / 'bom.csv').read_text())
        self.assertFalse((self.delivery / 'source/design/private.txt').exists())
        self.assertFalse((self.delivery / 'source/design/inputs/.DS_Store').exists())
        manifest = self.delivery / 'manifest.json'
        receipt = json.loads(manifest.read_text())
        for name in ('vendor/display.step', 'parts.csv', 'report.txt', 'analysis.py'):
            key = 'source/design/inputs/' + name
            self.assertEqual(receipt['sha256'][key], hashlib.sha256((self.inputs / name).read_bytes()).hexdigest())
        self.assertEqual(report['inputs']['source/design/inputs/vendor/display.step'],
                         receipt['sha256']['source/design/inputs/vendor/display.step'])

        (self.inputs / 'report.txt').write_text('Different revision')
        self.invoke(*self.cli, 'assembly-build', self.design, self.root / 'stale', error='report.txt')
        self.assertFalse((self.root / 'stale').exists())
        shutil.rmtree(self.design)
        rebuilt = self.root / 'panel-b-rebuilt'
        result = json.loads(self.invoke('sh', '-ec', rebuild))
        self.assertEqual(result['reproduction']['status'], 'pass')
        self.invoke(sys.executable, rebuilt / 'source/scripts/engineering.py', 'assembly-verify', rebuilt)

        self.invoke('sh', '-ec', replacement, code=2)
        candidate = json.loads((self.root / 'candidate-fit/fit.json').read_text())['summary']
        self.assertEqual(candidate['overlap_count'], 0)
        self.assertAlmostEqual(candidate['measured_mm'], .3)

        key = 'source/design/inputs/report.txt'
        changed = self.delivery / key
        changed.write_text('Different revision')
        self.invoke(*self.cli, 'assembly-verify', self.delivery, error='Changed or missing artifact')
        # Updating just the outer inventory must not hide a stale exchange record.
        receipt['sha256'][key] = hashlib.sha256(changed.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(receipt))
        self.invoke(*self.cli, 'assembly-verify', self.delivery, error='report.txt')
        changed.unlink()
        self.invoke(*self.cli, 'assembly-verify', self.delivery, error='Changed or missing artifact')

    def test_generator_cannot_replace_supplied_evidence(self):
        self.make_display()
        (self.inputs / 'notes.txt').write_text('Original')
        with (self.design / 'geometry/build.py').open('a') as stream:
            stream.write("(inputs / 'notes.txt').write_text('overwritten')\n")
        self.invoke(*self.cli, 'assembly-build', self.design, self.delivery, error='inputs changed')
        self.assertFalse(self.delivery.exists())

    def test_refuse_links_hidden_project_state_and_non_directory_inputs(self):
        shutil.copytree(SCRIPTS.parent / 'fixtures/sensor-enclosure', self.design)
        (self.inputs / 'vendor').mkdir(parents=True)
        config = self.design / 'assembly.json'
        settings = json.loads(config.read_text())
        config.write_text(json.dumps({**settings, 'include_inputs': True}))
        (self.design / 'private.txt').write_text('Outside the selected inputs')
        link = self.inputs / 'vendor/link'
        link.symlink_to(self.design / 'private.txt')
        with self.assertRaisesRegex(assembly.Refused, 'Symlink'):
            assembly.copy_recipe(self.design, self.delivery)
        link.unlink()
        (self.inputs / '.env').write_text('private')
        with self.assertRaisesRegex(assembly.Refused, 'hidden'):
            assembly.copy_recipe(self.design, self.delivery)
        self.inputs.rename(self.root / 'outside')
        self.inputs.symlink_to(self.root / 'nowhere', target_is_directory=True)
        with self.assertRaisesRegex(assembly.Refused, 'symlink'):
            assembly.copy_recipe(self.design, self.delivery)
        self.inputs.unlink()
        self.inputs.write_text('file')
        with self.assertRaisesRegex(assembly.Refused, 'directory'):
            assembly.copy_recipe(self.design, self.delivery)

    def test_existing_private_inputs_are_never_implicitly_delivered(self):
        shutil.copytree(SCRIPTS.parent / 'fixtures/sensor-enclosure', self.design)
        self.inputs.mkdir()
        (self.inputs / 'internal.csv').write_text('private working file')
        config = self.design / 'assembly.json'
        settings = json.loads(config.read_text())
        for flag in [None, False, 'true', 1]:
            with self.subTest(flag=flag):
                config.write_text(json.dumps(settings if flag is None else {**settings, 'include_inputs': flag}))
                self.invoke(*self.cli, 'assembly-build', self.design, self.delivery, error='include_inputs')
                self.assertFalse(self.delivery.exists())
        config.write_text(json.dumps({**settings, 'include_inputs': True}))
        self.inputs.rename(self.root / 'private')
        self.invoke(*self.cli, 'assembly-build', self.design, self.delivery, error='directory for assembly inputs')
