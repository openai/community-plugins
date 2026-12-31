"""Smoke-test a reproducible archive, optionally with a real isolated Codex home."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

from support.package_preview import build, NAME


class Package(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='NX release ')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.archive = build(self.root / 'one')
        self.extracted = self.root / self.archive.stem
        with zipfile.ZipFile(self.archive) as package:
            self.assertIsNone(package.testzip())
            package.extractall(self.root)
        self.plugin = self.extracted / 'plugins/siemens-nx'

    def test_archive(self):
        self.assertEqual(self.archive.read_bytes(), build(self.root / 'two').read_bytes())
        for row in (self.extracted / 'SHA256SUMS').read_text().splitlines():
            expected, name = row.split('  ', 1)
            self.assertEqual(hashlib.sha256((self.extracted / name).read_bytes()).hexdigest(), expected)
        command = ['node', self.plugin / 'runtime/cli.mjs', 'example', 'shifted']
        checked = subprocess.run(command, capture_output=True, cwd=self.root, timeout=20, check=True)
        self.assertEqual(json.loads(checked.stdout)['results'][0]['overlap_mm3'], 4)

    @unittest.skipUnless(os.environ.get('NX_TEST_CODEX') == '1', 'Set NX_TEST_CODEX=1 to exercise the local Codex CLI')
    def test_disposable_home(self):
        home = self.root / 'isolated'
        config = home / '.codex'
        config.mkdir(parents=True)
        env = dict(os.environ, HOME=str(home), CODEX_HOME=str(config), USERPROFILE=str(home))
        cli = shutil.which('codex')
        self.assertTrue(cli)

        def call(*args):
            proc = subprocess.run([cli, *args, '--json'], env=env, cwd=self.root,
                                  capture_output=True, text=True, timeout=60)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return json.loads(proc.stdout)

        self.assertEqual(call('plugin', 'marketplace', 'add', str(self.extracted))['marketplaceName'], NAME)
        receipt = call('plugin', 'add', 'siemens-nx@' + NAME)
        installed = Path(receipt['installedPath']).resolve()
        self.assertIn(config, installed.parents)
        self.assertTrue(call('plugin', 'list')['installed'][0]['enabled'])
        servers = [item for item in call('mcp', 'list') if item['name'] == 'siemens-nx']
        self.assertEqual(len(servers), 1)
        transport = servers[0]['transport']
        self.assertEqual(Path(transport['cwd']).resolve(), installed)
        self.assertEqual(transport['args'], ['./runtime/server.mjs'])
        self.assertEqual(transport['command'], 'node')
        self.extracted.rename(self.root / 'offline')
        messages = [
            dict(jsonrpc='2.0', id=1, method='initialize', params=dict(protocolVersion='2025-06-18',
                capabilities={}, clientInfo=dict(name='smoke', version='1'))),
            dict(jsonrpc='2.0', method='notifications/initialized'),
            dict(jsonrpc='2.0', id=2, method='tools/call', params=dict(name='nx_review_example', arguments={})),
        ]
        response = subprocess.run(['node', *transport['args']], cwd=installed, env=env,
                                  input=''.join(json.dumps(m) + '\n' for m in messages),
                                  capture_output=True, text=True, timeout=20, check=True)
        payload = json.loads(response.stdout.splitlines()[-1])['result']['structuredContent']
        self.assertEqual(len(payload['results']), 6)
        self.assertTrue(Path(payload['viewer']).is_file())
