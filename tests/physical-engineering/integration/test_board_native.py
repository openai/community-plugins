"""Exercise KiCad's command boundary, publication checks, and optionally a native project."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile


CLI = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering/scripts/board.py'
spec = importlib.util.spec_from_file_location('native_board', CLI)
board = importlib.util.module_from_spec(spec)
spec.loader.exec_module(board)


class BoardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.project = root / 'native project' / 'control.kicad_pro'
        self.project.parent.mkdir()
        self.project.write_text('{}')
        self.project.with_suffix('.kicad_sch').write_text('(kicad_sch)')
        self.project.with_suffix('.kicad_pcb').write_text(
            '(kicad_pcb (title_block (title "(layers (0 bogus))")) '
            '(layers (0 "F.Cu" signal) (2 "B.Cu" signal) (4 "In1.Cu" power) (6 "In2.Cu" power)))')
        self.dest = root / 'board release'
        self.erc = {'source': 'control.kicad_sch', 'sheets': [{'violations': []}]}
        self.drc = {'source': 'control.kicad_pcb', 'violations': [], 'unconnected_items': [], 'schematic_parity': []}
        self.fault = ''
        self.calls = []

    def native(self, args, cwd, **kwargs):
        self.calls.append(args[1:])
        self.assertNotEqual(cwd, self.project.parent)
        if args[1:] == ['version']:
            return subprocess.CompletedProcess(args, 0, '9.0.2\n', '')
        target = Path(args[args.index('-o') + 1])
        kind = args[3] if args[2] == 'export' else args[2]
        if kind in ('erc', 'drc'):
            self.assertIn('--exit-code-violations', args)
            self.assertIn('--severity-all', args)
            if kind == 'drc':
                self.assertIn('--schematic-parity', args)
            target.write_text(json.dumps(getattr(self, kind)))
        elif kind == 'gerbers':
            self.assertIn('--use-drill-file-origin', args)
            self.assertIn('In2.Cu', args[args.index('--layers') + 1].split(','))
            entries = []
            for i, layer in enumerate(['Copper'] * 4 + ['SolderMask'] * 2 + ['Profile']):
                name = f'plot-{i}.gbr'
                entries.append({'Path': name, 'FileFunction': layer})
                if i or self.fault != 'missing copper':
                    (target / name).write_text(f'%TF.FileFunction,{layer}*%\nM02*\n')
            (target / 'board.gbrjob').write_text(json.dumps({
                'GeneralSpecs': {'LayerNumber': 4}, 'FilesAttributes': entries}))
        elif kind == 'drill':
            self.assertEqual(args[args.index('--drill-origin') + 1], 'plot')
            (target / 'plated.drl').write_text('M48\nMETRIC\nM30\n')
        elif kind == 'bom':
            self.assertIn('--exclude-dnp', args)
            self.assertNotIn('--group-by', args)
            ref = 'R1-R3' if self.fault == 'grouped' else 'R1'
            target.write_text(f'Reference,Value,MPN\n{ref},10k,\n')
        elif kind == 'pos':
            self.assertIn('--exclude-dnp', args)
            self.assertIn('--use-drill-file-origin', args)
            target.write_text('Ref,Val,Package,PosX,PosY,Rot,Side\nR1,10k,0402,1,2,90,bottom\n')
            if self.fault == 'changed':
                self.project.write_text('{"edited": true}')
        elif kind == 'step':
            self.assertIn('--drill-origin', args)
            self.assertIn('--cut-vias-in-body', args)
            target.write_text('ISO-10303-21;\nEND-ISO-10303-21;\n')
        else:
            self.fail(f'Unexpected command: {args}')
        log = 'Found 0 schematic parity issues' if kind == 'drc' and self.fault != 'skipped parity' else 'Done'
        return subprocess.CompletedProcess(args, 5 if self.fault == kind else 0, log, '')

    def run_board(self, command='export'):
        args = argparse.Namespace(command=command, project=self.project, directory=self.dest,
                                  kicad=sys.executable, step=True, bom_fields='Reference,Value,MPN')
        with patch.object(board.subprocess, 'run', side_effect=self.native):
            return board.execute(args)

    def test_exports_all_copper_keeps_native_fields_and_hashes(self):
        self.assertEqual(self.run_board()['status'], 'pass')
        manifest = json.loads((self.dest / 'manifest.json').read_text())
        self.assertEqual(manifest['copper_layers'], ['F.Cu', 'In1.Cu', 'In2.Cu', 'B.Cu'])
        self.assertEqual(manifest['step']['model_coverage'], 'unverified')
        self.assertEqual((self.dest / 'bom.csv').read_text(), 'Reference,Value,MPN\nR1,10k,\n')
        self.assertIn('90,bottom', (self.dest / 'placements.csv').read_text())
        with zipfile.ZipFile(self.dest / 'fabrication.zip') as archive:
            self.assertEqual(sorted(archive.namelist()), ['plated.drl'] + [f'plot-{i}.gbr' for i in range(7)])
        for name, digest in manifest['sha256'].items():
            self.assertEqual(hashlib.sha256((self.dest / name).read_bytes()).hexdigest(), digest)
        with self.assertRaisesRegex(ValueError, 'new output'):
            self.run_board()

    def test_verify_only_never_exports(self):
        self.assertEqual(self.run_board('verify')['status'], 'pass')
        self.assertEqual(len(self.calls), 3)
        self.assertFalse((self.dest / 'fabrication.zip').exists())

    def test_nonzero_or_report_findings_block_export(self):
        for fault in ['erc', 'violations', 'unconnected_items', 'schematic_parity', 'subsheet', 'missing list', 'skipped parity']:
            with self.subTest(fault=fault):
                self.dest = self.dest.parent / fault
                self.fault = fault
                self.calls.clear()
                with patch.dict(self.drc, clear=False), patch.dict(self.erc, clear=False):
                    if fault in self.drc:
                        self.drc[fault] = [{'severity': 'warning'}]
                    elif fault == 'subsheet':
                        self.erc['sheets'] = [{'violations': []}, {'violations': [{'severity': 'error'}]}]
                    elif fault == 'missing list':
                        del self.drc['unconnected_items']
                    self.assertEqual(self.run_board()['status'], 'fail')
                self.assertTrue((self.dest / 'drc.json').exists())
                self.assertEqual(len(self.calls), 3)
                self.assertFalse((self.dest / 'gerbers').exists())

    def test_no_fabrication_on_partial_export_or_changed_input(self):
        for fault in ['missing copper', 'pos', 'changed', 'grouped']:
            with self.subTest(fault=fault):
                self.dest = self.dest.parent / fault
                self.fault = fault
                self.assertEqual(self.run_board()['status'], 'fail')
                for name in ('gerbers', 'drill', 'bom.csv', 'placements.csv', 'board.step', 'fabrication.zip'):
                    self.assertFalse((self.dest / name).exists())
                self.assertEqual(json.loads((self.dest / 'manifest.json').read_text())['status'], 'fail')

    def test_ignored_connectivity_is_blocking(self):
        self.project.write_text(json.dumps({'board': {'design_settings': {
            'rule_severities': {'unconnected_items': 'ignore'}}}}))
        self.assertEqual(self.run_board()['status'], 'fail')
        self.assertEqual(self.calls, [['version']])

    def test_symlinked_source_refused(self):
        (self.project.parent / 'external').symlink_to(self.project)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.run_board()
        self.assertFalse(self.dest.exists())

    def test_excluded_findings_cannot_publish_a_clean_export(self):
        self.project.write_text(json.dumps({'board': {'design_settings': {'drc_exclusions': ['excluded']}}}))
        self.assertEqual(self.run_board()['status'], 'fail')
        self.assertFalse((self.dest / 'fabrication.zip').exists())

    def test_cli_rejects_missing_binary_without_fabricating(self):
        proc = subprocess.run([sys.executable, CLI, 'export', self.project, self.dest,
                               '--kicad', self.dest / 'missing'], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)['status'], 'fail')
        self.assertFalse(self.dest.exists())


NATIVE = os.environ.get('PE_KICAD_CLI') or shutil.which('kicad-cli') or (
    board.MAC_CLI if Path(board.MAC_CLI).is_file() else None)


@unittest.skipUnless(NATIVE, 'Native KiCad qualification needs kicad-cli and matching stock libraries')
class NativeBoardTest(unittest.TestCase):
    def test_actual_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = CLI.parents[3] / 'docs/media/physical-engineering/guard-bench/ecad'
            design = Path(tmp) / 'native design'
            shutil.copytree(source / 'design', design)
            models = design / 'models'
            models.mkdir()
            with zipfile.ZipFile(source / 'models.zip') as archive:
                for name in archive.namelist():
                    member = Path(name)
                    if member.parent == Path('design/models') and member.suffix == '.step':
                        (models / member.name).write_bytes(archive.read(name))
            project = design / 'bench-accelerometer.kicad_pro'
            dest = Path(tmp) / 'native packet'
            cmd = [sys.executable, CLI, 'export', project, dest, '--step', '--kicad', NATIVE]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            manifest = json.loads((dest / 'manifest.json').read_text())
            self.assertEqual(manifest['status'], 'pass')
            self.assertEqual(manifest['checks']['drc']['unconnected_items'], 0)
            self.assertEqual(manifest['checks']['drc']['schematic_parity'], 0)
            self.assertTrue({'board.step', 'bom.csv', 'placements.csv', 'fabrication.zip'} <= manifest['sha256'].keys())
            self.assertEqual(manifest['copper_layers'], ['F.Cu', 'B.Cu'])
            self.assertEqual(manifest['bom_rows'], 7)


if __name__ == '__main__':
    unittest.main()
