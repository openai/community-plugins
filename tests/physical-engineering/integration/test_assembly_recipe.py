"""Exercise the assembly CLI with a mechanical gauge and board designs."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

PACKAGE = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering'
CLI = PACKAGE / 'scripts/engineering.py'


class EditableAssemblyTest(unittest.TestCase):
    def invoke(self, root, *args, error=None):
        env = {**os.environ, 'PE_RUNTIME': os.environ.get('PE_RUNTIME') or sys.prefix}
        proc = subprocess.run(args, cwd=root, env=env, capture_output=True, text=True, timeout=240)
        self.assertEqual(proc.returncode, 1 if error else 0, proc.stdout + proc.stderr)
        if error:
            self.assertIn(error, json.loads(proc.stderr)['reason'])
        else:
            return json.loads(proc.stdout)

    def test_optional_viewer_camera(self):
        # Use the same standalone imports as the archived viewer builder.
        import runpy
        from unittest.mock import patch

        folder = PACKAGE / 'scripts/assembly_display'
        with patch.object(sys, 'path', [str(folder), *sys.path]):
            validate = runpy.run_path(str(folder / 'build.py'))['validate_display']
        display = dict(title='Gauge', subtitle='Top', focus='jaw', focus_label='Jaw', explode={})
        validate(display, {'jaw'})
        camera = dict(yaw_deg=-90, elevation_deg=25, zoom=1.2)
        validate({**display, 'camera': camera}, {'jaw'})
        detail = dict(label='Handle', camera=camera)
        validate({**display, 'details': {'handle': detail}}, {'jaw', 'handle'})
        for invalid in ({'absent': detail}, {'jaw': detail}, {'handle': {}},
                        {'handle': dict(label='Handle', camera={})}, []):
            with self.subTest(details=invalid), self.assertRaises(ValueError):
                validate({**display, 'details': invalid}, {'jaw', 'handle'})
        for invalid in (None, {}, {'yaw_deg': float('nan')}, {'elevation_deg': 90},
                        {'elevation_deg': 0}, {'zoom': True}, {'zoom': 0}, {'zoom': 5}):
            value = {**camera, **invalid} if invalid else invalid
            with self.subTest(camera=value), self.assertRaises(ValueError):
                validate({**display, 'camera': value}, {'jaw'})

    def test_new_gauge_from_empty_workspace_and_copied_plugin(self):
        """Build a different topology and verify a functional gap without either starter."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plugin = root / 'installed package'
            shutil.copytree(PACKAGE, plugin, ignore=shutil.ignore_patterns('__pycache__'))
            recipe = root / 'my-design'
            output = root / 'first-take'
            rebuilt = root / 'rehearsal'
            env = {**os.environ, 'PE_PLUGIN': str(plugin),
                   'PE_RUNTIME': os.environ.get('PE_RUNTIME') or sys.prefix,
                   'PATH': str(Path(sys.executable).parent) + os.pathsep + os.environ['PATH']}

            def shell(command, *, result=True):
                proc = subprocess.run(['sh', '-c', command], cwd=root, env=env,
                                      capture_output=True, text=True, timeout=240)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                return json.loads(proc.stdout) if result else None

            # Run the published walkthrough verbatim so the installed instructions
            # and the tested custom CAD cannot drift apart.
            guide = (plugin / 'references/new-assembly.md').read_text()
            setup, commands = re.findall(r'^```sh\n(.*?)^```$', guide, re.M | re.S)
            shell(setup, result=False)
            self.assertNotIn('## boards.md', guide)
            for name in ('assembly.json', 'geometry/build.py', 'catalog/parts.csv', 'handoff.md'):
                block = re.search(r'^## ' + re.escape(name) + r'\n\n```\w+\n(.*?)^```$', guide, re.M | re.S)
                self.assertIsNotNone(block, name)
                (recipe / name).write_text(block[1])
            build, verify, rebuild = commands.strip().splitlines()
            self.assertEqual(shell(build)['design'], 'slot-gauge')
            shell(verify)
            checks = json.loads((output / 'measurements.json').read_text())['checks']
            slot = next(c for c in checks if c['id'] == 'gap-slot')
            self.assertEqual(slot['actual']['measured_mm'], 4.0)
            self.assertEqual(slot['status'], 'pass')
            self.assertFalse((recipe / 'boards.md').exists())
            self.assertIs(json.loads((recipe / 'assembly.json').read_text())['mechanical_only'], True)
            # A recipient only has the handoff and the prepared CAD runtime.
            recipe.rename(root / 'original recipe moved')
            plugin.rename(root / 'plugin moved')
            replay = shell(rebuild)
            self.assertEqual(replay['reproduction']['status'], 'pass')
            self.assertNotIn('board reference', replay['reproduction']['compared'])
            for delivery in (output, rebuilt):
                inventory = json.loads((delivery / 'manifest.json').read_text())['sha256']
                for name in ('boards.md', 'source/design/boards.md'):
                    self.assertFalse((delivery / name).exists())
                    self.assertNotIn(name, inventory)
            checked = shell('python3 "$PWD/rehearsal/source/scripts/engineering.py" assembly-verify "$PWD/rehearsal"')
            self.assertEqual(checked['checks'], len(checks))
            self.assertEqual((rebuilt / 'bom.csv').read_bytes(), (output / 'bom.csv').read_bytes())

    def test_mechanical_only_requires_a_boolean_and_no_board_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for flag, name, error in (('true', None, 'mechanical_only'),
                                      (True, 'boards/interface.txt', 'boards.md'),
                                      (True, 'catalog/procurement.json', 'boards.md')):
                with self.subTest(flag=flag, metadata=name), tempfile.TemporaryDirectory(dir=root) as case:
                    design = shutil.copytree(PACKAGE / 'fixtures/sensor-enclosure', Path(case) / 'recipe')
                    (design / 'boards.md').unlink()
                    config = design / 'assembly.json'
                    config.write_text(json.dumps({**json.loads(config.read_text()), 'mechanical_only': flag}))
                    if name:
                        (design / name).parent.mkdir(exist_ok=True)
                        (design / name).write_text('{}')
                    output = Path(case) / 'incomplete'
                    self.invoke(root, sys.executable, CLI, 'assembly-build', design, output, error=error)
                    self.assertFalse(output.exists())

    def test_sensor_board_guide_without_attachments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            design = shutil.copytree(PACKAGE / 'fixtures/sensor-enclosure', root / 'recipe')
            guide = design / 'boards.md'
            output = root / 'delivery'
            self.assertFalse((design / 'boards').exists())
            self.invoke(root, sys.executable, CLI, 'assembly-build', design, output)
            self.assertEqual((output / 'boards.md').read_bytes(), guide.read_bytes())
            self.assertEqual((output / 'source/design/boards.md').read_bytes(), guide.read_bytes())
            # The generator must not replace the source used for both copies.
            (design / 'geometry/build.py').write_text(
                "from pathlib import Path\n(Path(__file__).parents[1] / 'boards.md').write_text('Changed')\n")
            self.invoke(root, sys.executable, CLI, 'assembly-build', design, root / 'edited', error='boards.md')
            self.assertFalse((root / 'edited').exists())
            guide.unlink()
            self.invoke(root, sys.executable, CLI, 'assembly-build', design, root / 'incomplete', error='boards.md')
            self.assertFalse((root / 'incomplete').exists())
            (output / 'boards.md').write_text('Changed interface')
            self.invoke(root, sys.executable, CLI, 'assembly-verify', output, error='boards.md')
            (output / 'boards.md').unlink()
            self.invoke(root, sys.executable, CLI, 'assembly-verify', output, error='boards.md')

    def test_custom_board_assembly_rebuilds_from_delivery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            design = root / 'edited design'
            output = root / 'complete'
            rebuilt = root / 'rebuild'
            self.invoke(root, sys.executable, CLI, 'assembly-init', design)
            config = json.loads((design / 'assembly.json').read_text())
            config['id'] = 'custom-desk-instrument'
            config['display']['title'] = 'Desk instrument'
            config['bom']['title'] = 'Desk instrument'
            (design / 'assembly.json').write_text(json.dumps(config))
            board = design / 'boards/interface-revision.txt'
            board.parent.mkdir(exist_ok=True)
            board.write_text('Enclosure interface drawing, revision B\n')
            with (design / 'boards.md').open('a') as notes:
                notes.write('\n[Interface revision](boards/interface-revision.txt)\n')
            receipt = self.invoke(root, sys.executable, CLI, 'assembly-build', design, output)
            self.assertEqual(receipt['design'], 'custom-desk-instrument')
            self.assertIn('Desk instrument', (output / 'viewer.html').read_text())
            self.assertEqual((output / 'boards/interface-revision.txt').read_bytes(), board.read_bytes())
            result = self.invoke(root, 'sh', output / 'rebuild.sh', rebuilt)
            self.assertEqual(result['reproduction']['status'], 'pass')
            self.assertIn('board reference', result['reproduction']['compared'])
            self.assertEqual((rebuilt / 'boards.md').read_bytes(), (design / 'boards.md').read_bytes())
            checked = self.invoke(root, sys.executable, CLI, 'assembly-verify', rebuilt)
            self.assertEqual(checked['checks'], result['checks'])

            with (design / 'boards.md').open('a') as notes:
                notes.write('\n[Missing drawing](boards/missing.pdf)\n')
            self.invoke(root, sys.executable, CLI, 'assembly-build', design, root / 'incomplete', error='boards/missing.pdf')
            self.assertFalse((root / 'incomplete').exists())
