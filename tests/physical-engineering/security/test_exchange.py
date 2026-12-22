"""Exercise the documented local exchange CLI without CAD, network or vendor tools."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


PLUGIN = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering'
CLI = PLUGIN / 'scripts/exchange.py'


class ExchangeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.project = self.root / 'project with spaces'
        self.project.mkdir()
        self.source = self.project / 'part A.csv'
        self.source.write_text('item,revision\n12,A\n')
        self.report = self.project / 'report.txt'
        self.report.write_text('Review required\n')
        self.entry = self.project / 'inputs/records/lot-a.json'

    def cli(self, *args, error=None):
        result = subprocess.run([sys.executable, '-B', '-S', CLI, *args],
                                cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1 if error else 0, result.stdout + result.stderr)
        response = json.loads(result.stdout)
        if error:
            self.assertEqual(response['status'], 'error')
            self.assertIn(error, response['reason'])
        return response

    def record(self, name='lot-a', source='part A.csv', output='report.txt', error=None):
        return self.cli('record', self.project, name, '--source', 'PLM export rev A',
                        '--input', source, '--output', output, error=error)

    def test_documented_calculation_detects_stale_input_and_preserves_baseline(self):
        guide = (PLUGIN / 'references/tool-exchange.md').read_text()
        initial, changed, revised = re.findall(r'^```sh\n(.*?)^```$', guide, re.M | re.S)
        def run(block, cwd, expected):
            proc = subprocess.run(['sh', '-ec', block], cwd=cwd, capture_output=True, text=True,
                                  env={**os.environ, 'PE_PLUGIN': str(PLUGIN)})
            self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
            return proc.stdout
        baseline = self.root / 'monitor'
        self.assertIn('0.598 mA', run(initial, self.root, 0))
        self.assertIn('changed input inputs/modes.csv', run(changed, baseline, 1))
        self.assertIn('1.097 mA', run(revised, self.root / 'monitor-b', 0))
        for directory, revision in [('monitor', 'sampling-a'), ('monitor-b', 'sampling-b')]:
            result = self.cli('check', self.root / directory)
            self.assertEqual(result['status'], 'files_match')
            self.assertEqual(result['records'][0]['id'], revision)

    def test_movable_records_do_not_overwrite_or_execute_attached_code(self):
        script = self.project / 'external.py'
        script.write_text('raise SystemExit("do not execute a supplied script")\n')
        self.record()
        original = self.entry.read_bytes()
        self.record(error='Record lot-a already exists')
        self.assertEqual(original, self.entry.read_bytes())
        self.record('review', script.name)
        moved = self.project.rename(self.root / 'copy')
        result = self.cli('check', moved)
        self.assertEqual([r['id'] for r in result['records']], ['lot-a', 'review'])
        (moved / self.source.name).unlink()
        (moved / script.name).write_text('changed')
        reason = self.cli('check', moved, error=self.source.name)['reason']
        for name in ['lot-a', 'review', 'external.py', 'report.txt']:
            self.assertIn(name, reason)

    def test_reject_escapes_aliases_and_record_self_reference(self):
        (self.project / 'link').symlink_to(self.source)
        os.link(self.source, self.project / 'alias')
        for path, message in [('../report.txt', 'escape'), (str(self.source), 'relative'),
                              ('link', 'symlink'), ('./part A.csv', 'escape'),
                              ('report.txt', 'Duplicate file')]:
            with self.subTest(path=path):
                self.record(source=path, error=message)
        self.record(output='alias', error='Duplicate file')
        self.record(name='../other', error='lowercase')
        self.assertFalse(self.entry.exists())
        self.record()
        self.record('other', 'inputs/records/lot-a.json', error='outside')
        self.report.unlink()
        self.report.symlink_to(self.source)
        self.cli('check', self.project, error='symlink')

    def test_never_follow_redirected_record_directory(self):
        (self.project / 'inputs').symlink_to(self.root, target_is_directory=True)
        self.record(error='symlink')
        self.cli('check', self.project, error='symlink')
        self.assertFalse((self.root / 'records').exists())

    def test_reject_empty_duplicate_and_invalid_records(self):
        self.cli('check', self.project, error='No exchange records')
        self.record()
        original = json.loads(self.entry.read_text())
        for data, message in [('{}', 'schema'), ('{"a":0,"a":1}', 'Duplicate'),
                              (json.dumps({**original, 'outputs': {}}), 'outputs'),
                              (json.dumps({**original, 'schema': True}), 'schema'),
                              (json.dumps({**original, 'source': ''}), 'source'),
                              (json.dumps({**original, 'inputs': {'file': 'bad'}}), 'inputs')]:
            with self.subTest(data=data):
                self.entry.write_text(data)
                self.cli('check', self.project, error=message)
        self.entry.unlink()
        self.cli('check', self.project, error='No exchange records')
