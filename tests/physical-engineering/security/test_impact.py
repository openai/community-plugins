"""The impact checker can inspect untrusted records without running their contents."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering/tools/impact.py'


class ImpactSafetyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / 'project'
        self.folder = self.root / 'inputs/records'
        self.folder.mkdir(parents=True)
        self.entry = self.folder / 'revision.json'
        self.record = {'schema': 1, 'source': 'python3 run.py', 'inputs': {'run.py': '0' * 64},
                       'outputs': {'trace': '1' * 64}}
        self.entry.write_text(json.dumps(self.record))
        (self.root / 'run.py').write_text('open("executed", "w").close()')
        (self.root / 'trace').write_text('old result')

    def check(self, *args, code=1):
        result = subprocess.run([sys.executable, '-S', CLI, self.root, *args],
                                cwd=self.root, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        data = json.loads(result.stdout)
        if code == 1:
            self.assertEqual(data['status'], 'error')
            self.assertTrue(data['reason'])

    def test_missing_selection_is_an_error_not_a_review(self):
        self.check('--changed')

    def test_no_writes_or_execution(self):
        def snapshot():
            return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.rglob('*') if p.is_file()}
        (self.root / 'exchange.py').write_text('raise AssertionError("project import")')
        before = snapshot()
        self.check(code=2)
        self.assertEqual(snapshot(), before)

    def test_unsafe_names_are_fatal_even_when_missing_or_only_planned(self):
        for name in ('../secret', 'a/../b', 'a//b', 'a/./b', 'a\\b', '/absent',
                     'C:/elsewhere', 'INPUTS/records/future.json', '', 'inputs'):
            with self.subTest(name=name):
                self.entry.write_text(json.dumps(self.record))
                self.check('--changed', name)
                self.entry.write_text(json.dumps({**self.record, 'inputs': {name: '0' * 64}}))
                self.check()

    def test_reject_alias_and_duplicate_missing_file(self):
        (self.root / 'trace').unlink()
        os.link(self.root / 'run.py', self.root / 'trace')
        self.check()
        self.entry.write_text(json.dumps({**self.record, 'inputs': {'gone': '0' * 64},
                                          'outputs': {'gone': '1' * 64}}))
        self.check()

    def test_symlinks_to_files_directories_and_missing_targets(self):
        (self.root / 'trace').unlink()
        (self.root / 'trace').symlink_to(self.base / 'missing')
        self.check()
        (self.root / 'trace').unlink()
        self.entry.rename(self.base / 'record')
        self.entry.symlink_to(self.base / 'record')
        self.check()
        self.entry.unlink()
        (self.base / 'record').rename(self.entry)
        self.folder.rename(self.base / 'records')
        self.folder.symlink_to(self.base / 'records', target_is_directory=True)
        self.check()

    def test_empty_malformed_and_duplicate_records(self):
        for text in ('{', '{}', '{"a":0,"a":1}', json.dumps({**self.record, 'schema': True}),
                     json.dumps({**self.record, 'outputs': {'trace': 'wrong digest'}})):
            with self.subTest(text=text):
                self.entry.write_text(text)
                self.check()
        self.entry.unlink()
        self.check()
        self.folder.rmdir()
        self.check()
