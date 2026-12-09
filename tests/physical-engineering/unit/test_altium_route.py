"""Portable staging tests. The licensed Designer acceptance steps are in altium-routing.md."""
from configparser import ConfigParser
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering/scripts'
sys.path.insert(0, str(SCRIPTS))
try:
    import altium_route
finally:
    sys.path.pop(0)


PLAN = {'net': '/LED_A', 'pins': [['R1', '2'], ['D1', '2']], 'layer': 'Top Layer', 'width_mm': 0.35}


class AltiumRoute(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.board = self.root / 'project' / "indicator's board.PcbDoc"
        self.board.parent.mkdir()
        # Deliberately opaque. Only the native editor can check whether a PCB opens.
        self.original = b'\x00opaque\xffboard'
        self.board.write_bytes(self.original)
        self.plan = self.root / 'plan.json'
        self.plan.write_text(json.dumps(PLAN))
        self.destination = self.root / 'working copy'

    def prepare(self):
        return altium_route.prepare(self.board, self.plan, self.destination)

    def cli(self):
        proc = subprocess.run([sys.executable, '-I', '-S', str(SCRIPTS / 'altium_route.py'),
                               str(self.board), str(self.plan), str(self.destination)],
                              cwd=self.root, capture_output=True, text=True, timeout=15)
        return proc.returncode, json.loads(proc.stdout)

    def test_cli_stages_independent_board_fixed_script_and_data_only_request(self):
        guide = (SCRIPTS.parent / 'references/altium-routing.md').read_text(encoding='utf-8')
        example = guide.split('```json\n', 1)[1].split('```', 1)[0]
        self.assertEqual(json.loads(example), PLAN)
        self.plan.write_text(example)
        code, result = self.cli()
        self.assertEqual(code, 0, result)
        self.assertEqual(result['status'], 'prepared')
        self.assertEqual(result['native_checks'], 'not run')
        self.assertEqual(Path(result['directory']), self.destination.resolve())
        self.assertRegex(result['board'], r'^PE-Route-[a-f0-9]{32}\.PcbDoc$')
        copy = self.destination / result['board']
        self.assertEqual(copy.read_bytes(), self.original)
        self.assertFalse(copy.samefile(self.board))
        self.assertEqual(result['source_sha256'], hashlib.sha256(self.original).hexdigest())
        self.assertEqual((self.destination / 'plan.json').read_bytes(), self.plan.read_bytes())
        self.assertEqual(json.loads((self.destination / 'prepared.json').read_text()),
                         {k: v for k, v in result.items() if k != 'directory'})
        self.assertEqual(copy.with_suffix('.route.txt').name, result['request'])
        self.assertEqual(copy.with_suffix('.route.txt').read_bytes(),
                         f"PE-ROUTE-1\r\n{copy.name}\r\n/LED_A\r\nR1\r\n2\r\nD1\r\n2\r\nTop Layer\r\n350\r\n".encode())
        project = ConfigParser()
        project.read(self.destination / result['script_project'])
        self.assertEqual(project['Document1']['DocumentPath'], 'Route.pas')
        for name in ('Route.PrjScr', 'Route.pas'):
            self.assertEqual((self.destination / name).read_bytes(),
                             (SCRIPTS / 'altium_designer' / name).read_bytes())
        copy.write_bytes(b'simulated manual save')
        self.assertEqual(self.board.read_bytes(), self.original)
        self.assertEqual(list(self.board.parent.iterdir()), [self.board])

    def test_distinct_targets_bottom_layer_and_width_limits(self):
        staged = []
        for width, microns in [(0.05, '50'), (1, '1000')]:
            self.destination = self.root / microns
            self.plan.write_text(json.dumps(dict(PLAN, net='LED_A', layer='Bottom Layer', width_mm=width)))
            result = self.prepare()
            staged.append(result['board'])
            lines = (self.destination / result['request']).read_text().splitlines()
            self.assertEqual(lines[1], result['board'])
            self.assertEqual(lines[2], 'LED_A')
            self.assertEqual(lines[-2:], ['Bottom Layer', microns])
        self.assertNotEqual(*staged)

    def test_reject_ambiguous_unsupported_or_executable_plan_fields(self):
        bad = [
            [], {}, dict(PLAN, path_mm=[[1, 2], [3, 4]]), dict(PLAN, command='Save'),
            dict(PLAN, net="X'); RunProcess('Save"), dict(PLAN, net='LED\r\nD1'), dict(PLAN, net=''),
            dict(PLAN, net='/'), dict(PLAN, net='//LED_A'), dict(PLAN, net='LED/A'),
            dict(PLAN, layer='Mid-Layer 1'), dict(PLAN, layer='F.Cu'),
            *(dict(PLAN, pins=pins) for pins in [
                None, ['R1', 'D1'], [['R1', '1']], [['R1', '1'], ['r1', '1']],
                [['R1', 2], ['D1', '1']], [['R1', '2'], ['D1', '../1']],
                [['R1', '2'], ['D1', '1'], ['D2', '1']],
            ]),
            *(dict(PLAN, width_mm=w) for w in [True, '0.25', 0, -1, 0.049, 1.001, 0.2501, float('nan')]),
        ]
        for plan in bad:
            with self.subTest(plan=plan):
                self.plan.write_text(json.dumps(plan))
                with self.assertRaises(ValueError):
                    self.prepare()
                self.assertFalse(self.destination.exists())
        for replacement in ['0.25000000000000000000000000000000001', '0.25, "width_mm": 0.5']:
            self.plan.write_text(json.dumps(PLAN).replace('0.35', replacement))
            code, result = self.cli()
            self.assertEqual((code, result['status']), (2, 'fail'))
            self.assertFalse(self.destination.exists())

    def test_refuses_overwrites_and_paths_back_into_the_source(self):
        self.destination.mkdir()
        marker = self.destination / 'keep'
        marker.write_text('original')
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertEqual(marker.read_text(), 'original')
        alias = self.root / 'alias'
        alias.symlink_to(self.board.parent, target_is_directory=True)
        for path in (self.board.parent / 'nested', alias / 'nested', self.root / 'dangling'):
            self.destination = path
            if path.name == 'dangling':
                path.symlink_to(self.root / 'missing')
            with self.assertRaises(ValueError):
                self.prepare()
        self.assertEqual(list(self.board.parent.iterdir()), [self.board])

    def test_bad_sources_and_interrupted_copy_do_not_publish_a_package(self):
        link = self.root / 'linked.PcbDoc'
        link.symlink_to(self.board)
        empty = self.root / 'empty.PcbDoc'
        empty.touch()
        for source in (link, empty, self.plan):
            with self.assertRaises(ValueError):
                altium_route.prepare(source, self.plan, self.destination)
        with patch.object(altium_route, 'digest', side_effect=['first', 'different']):
            with self.assertRaisesRegex(ValueError, 'changed'):
                self.prepare()
        self.assertFalse(self.destination.exists())
        self.assertEqual(self.board.read_bytes(), self.original)


if __name__ == '__main__':
    unittest.main()
