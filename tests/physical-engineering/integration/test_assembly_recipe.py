"""Exercise the shared CLI with an edited non-aircraft design and an ECAD attachment."""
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
            for name in ('assembly.json', 'geometry/build.py', 'catalog/parts.csv', 'boards.md', 'handoff.md'):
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
            # A recipient only has the handoff and the prepared CAD runtime.
            recipe.rename(root / 'original recipe moved')
            plugin.rename(root / 'plugin moved')
            replay = shell(rebuild)
            self.assertEqual(replay['reproduction']['status'], 'pass')
            checked = shell('python3 "$PWD/rehearsal/source/scripts/engineering.py" assembly-verify "$PWD/rehearsal"')
            self.assertEqual(checked['checks'], len(checks))
            self.assertEqual((rebuilt / 'bom.csv').read_bytes(), (output / 'bom.csv').read_bytes())

    def test_custom_board_assembly_rebuilds_from_delivery(self):
        runtime = os.environ.get('PE_RUNTIME', sys.prefix)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            design = root / 'edited design'
            output = root / 'complete'
            rebuilt = root / 'rebuild'
            env = {**os.environ, 'PE_RUNTIME': runtime}

            def call(*args):
                result = subprocess.run(args, cwd=root, env=env, capture_output=True, text=True, timeout=240)
                self.assertEqual(result.returncode, 0, result.stderr)
                return json.loads(result.stdout)

            call(sys.executable, CLI, 'assembly-init', design)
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
            receipt = call(sys.executable, CLI, 'assembly-build', design, output)
            self.assertEqual(receipt['design'], 'custom-desk-instrument')
            self.assertIn('Desk instrument', (output / 'viewer.html').read_text())
            self.assertEqual((output / 'boards/interface-revision.txt').read_bytes(), board.read_bytes())
            result = call('sh', output / 'rebuild.sh', rebuilt)
            self.assertEqual(result['reproduction']['status'], 'pass')
            self.assertEqual(call(sys.executable, CLI, 'assembly-verify', rebuilt)['checks'], result['checks'])

            with (design / 'boards.md').open('a') as notes:
                notes.write('\n[Missing drawing](boards/missing.pdf)\n')
            failed = subprocess.run([sys.executable, CLI, 'assembly-build', design, root / 'incomplete'],
                                    cwd=root, env=env, capture_output=True, text=True, timeout=240)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn('boards/missing.pdf', failed.stderr)
            self.assertFalse((root / 'incomplete').exists())
