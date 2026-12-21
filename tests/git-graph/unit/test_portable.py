"""Portable checks using synthetic history, never a developer's repositories."""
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

ROOT = Path(__file__).resolve().parents[3]
PLUGIN = ROOT / 'plugins/git-graph'
sys.path.insert(0, str(PLUGIN / 'panel'))
sys.path.insert(0, str(PLUGIN / 'viewer'))


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


history = module('release_history', PLUGIN / 'viewer/history.py')
repositories = module('release_repositories', PLUGIN / 'panel/repositories.py')
server = module('release_server', PLUGIN / 'panel/server.py')


class PortableTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='git graph tests ')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.home = self.base / 'isolated home'
        self.home.mkdir()
        self.hooks = self.base / 'empty hooks'
        self.hooks.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        self.env.update(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / '.config'),
                        GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_AUTHOR_NAME='Fixture', GIT_AUTHOR_EMAIL='fixture@example.invalid',
                        GIT_COMMITTER_NAME='Fixture', GIT_COMMITTER_EMAIL='fixture@example.invalid',
                        GIT_TERMINAL_PROMPT='0', GIT_OPTIONAL_LOCKS='0', GIT_ALLOW_PROTOCOL='')
        self.env_patch = patch.dict(os.environ, self.env, clear=True)
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)
        self.repo = self.base / 'sample project'
        self.git('init', '--template=', '--initial-branch=main', str(self.repo), outside=True)
        for key, value in [('core.hooksPath', str(self.hooks)), ('gc.auto', '0'),
                           ('maintenance.auto', 'false'), ('commit.gpgSign', 'false'),
                           ('user.name', 'Fixture'), ('user.email', 'fixture@example.invalid')]:
            self.git('config', '--local', key, value)
        # fast-import provides a synthetic identity explicitly; no git commit is run.
        stream = bytearray()
        for i in range(1, 17):
            message = ('synthetic revision %d\n' % i).encode()
            content = ('line %d\n' % i).encode()
            stream.extend(('commit refs/heads/main\nmark :%d\n'
                           'committer Fixture <fixture@example.invalid> %d +0000\n'
                           'data %d\n' % (i, 1700000000 + i, len(message))).encode())
            stream.extend(message)
            if i > 1:
                stream.extend(('from :%d\n' % (i - 1)).encode())
            stream.extend(('M 100644 inline example.txt\ndata %d\n' % len(content)).encode())
            stream.extend(content)
            stream.extend(b'\n')
        stream.extend(b'done\n')
        self.git('fast-import', '--quiet', input=bytes(stream))
        self.git('reset', '--hard', 'HEAD')
        self.repos = {'sample project': self.repo}

    def git(self, *args, outside=False, input=None):
        command = ['/usr/bin/git']
        if not outside:
            command += ['-C', str(self.repo)]
        return subprocess.run(command + list(args), input=input, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=True, env=self.env).stdout

    def test_history_paging_search_and_cursor_binding(self):
        first = history.read_api(self.repos, 'history', {'limit': 12})
        self.assertEqual(len(first['rows']), 12)
        second = history.read_api(self.repos, 'history', {'limit': 12, 'cursor': first['nextCursor']})
        self.assertEqual(len(second['rows']), 4)
        self.assertFalse(second['hasMore'])
        self.assertFalse({r[0] for r in first['rows']} & {r[0] for r in second['rows']})
        found = history.read_api(self.repos, 'history', {'limit': 12, 'query': 'synthetic revision 1'})
        self.assertGreater(len(found['rows']), 0)
        with self.assertRaises(ValueError):
            history.read_api(self.repos, 'history', {'limit': 12, 'query': 'other', 'cursor': first['nextCursor']})

    def test_discovery_does_not_use_saved_selection(self):
        self.assertEqual(repositories.discover(self.repo), self.repos)
        self.assertEqual(repositories.discover(self.base), self.repos)
        empty = self.base / 'empty workspace'
        empty.mkdir()
        with self.assertRaises(ValueError):
            repositories.discover(empty)

    def test_commit_patch_is_read_only_and_parent_validated(self):
        oid = self.git('rev-parse', 'HEAD').decode().strip()
        parent = self.git('rev-parse', 'HEAD^').decode().strip()
        before = self.git('status', '--porcelain=v2')
        data = history.read_api(self.repos, 'files', {'id': oid, 'parent': parent})
        self.assertEqual(data['files'][0][-1], 'example.txt')
        result = history.read_api(self.repos, 'patch', {'id': oid, 'parent': parent, 'file': '0'})
        self.assertIn('+line 16', result['patch'])
        self.assertEqual(before, self.git('status', '--porcelain=v2'))
        wrong = self.git('rev-parse', 'HEAD~2').decode().strip()
        with self.assertRaises(ValueError):
            history.read_api(self.repos, 'files', {'id': oid, 'parent': wrong})

    def test_partial_stage_and_stale_working_patch(self):
        file = self.repo / 'example.txt'
        file.write_text('staged value\n')
        self.git('add', '--', 'example.txt')
        file.write_text('unstaged value\n')
        (self.repo / 'new.txt').write_text('new content\n')
        data = history.read_api(self.repos, 'working', {})
        self.assertEqual(len(data['staged']), 1)
        self.assertEqual(len(data['unstaged']), 2)
        before = (self.git('status', '--porcelain=v2'), self.git('ls-files', '--stage'))
        for group, expected in [('staged', '+staged value'), ('unstaged', '+unstaged value')]:
            entry = next(row for row in data[group] if row['paths'] == ['example.txt'])
            params = {'group': group, 'file': entry['id'], 'workingVersion': data['workingVersion']}
            result = history.read_api(self.repos, 'working_patch', params)
            self.assertIn(expected, result['patch'])
        self.assertEqual(before, (self.git('status', '--porcelain=v2'), self.git('ls-files', '--stage')))
        file.write_text('changed after selection\n')
        with self.assertRaises(ValueError):
            history.read_api(self.repos, 'working_patch', params)

    def test_native_resource_and_version(self):
        data = server.dispatch('initialize', {'protocolVersion': '2025-06-18'})
        self.assertEqual(data['serverInfo']['version'], '1.0.9')
        result = server.call_tool({'name': 'open_graph', 'arguments': {}})
        self.assertTrue(result)
        html = server.widget()
        self.assertIn('v1.0.9', html)
        self.assertIn('working', html)



if __name__ == "__main__":
    unittest.main()
