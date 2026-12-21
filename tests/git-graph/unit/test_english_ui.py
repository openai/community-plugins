"""English plugin surfaces, with multilingual repository content preserved."""
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
PLUGIN = ROOT / 'plugins/git-graph'
CJK = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]')


class EnglishSurfaceTests(unittest.TestCase):
    def test_plugin_owned_surfaces_are_english(self):
        # Deliberately excludes docs, tests and skill input aliases. Repository
        # payloads are runtime data and must never be filtered by this check.
        paths = [PLUGIN / 'plugin.json', PLUGIN / 'assets/preview.svg']
        paths += sorted((PLUGIN / 'panel').glob('*.py'))
        paths += sorted((PLUGIN / 'panel').glob('*.js'))
        paths += sorted((PLUGIN / 'viewer').glob('*.py'))
        paths += sorted((PLUGIN / 'viewer').glob('*.html'))
        for path in paths:
            with self.subTest(surface=str(path.relative_to(ROOT))):
                self.assertIsNone(CJK.search(path.read_text()), 'Non-English plugin-owned literal')

    def test_manifest_and_accessible_viewer_labels(self):
        manifest = json.loads((PLUGIN / 'plugin.json').read_text())
        ui = manifest['extensions']['com.openai']['interface']
        self.assertEqual(ui['displayName'], 'Git Graph')
        self.assertTrue(ui['defaultPrompt'])
        self.assertTrue(all('Git Graph' in prompt for prompt in ui['defaultPrompt']))
        html = (PLUGIN / 'viewer/index.html').read_text()
        self.assertRegex(html, r'<html[^>]*\blang=[\"\']en[\"\']')
        self.assertRegex(html, r'<title>Git Graph')
        for ident in ('repo', 'branch', 'search', 'close'):
            tag = re.search(r'<[^>]*\bid=[\"\']' + ident + r'[\"\'][^>]*>', html)
            self.assertIsNotNone(tag)
            self.assertRegex(tag.group(), r'aria-label=[\"\'][A-Za-z]')
        self.assertRegex(html, r'toLocaleTimeString\([\"\']en(?:-[A-Za-z]+)?[\"\']')
        self.assertIn('workingLabels', html)
        self.assertIn('files.length', html)

    def test_chinese_repository_metadata_paths_and_patch_are_preserved(self):
        with tempfile.TemporaryDirectory(prefix='git-graph-language-') as temp:
            base = Path(temp)
            home = base / 'home'
            home.mkdir()
            repo = base / '示例仓库'
            env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
            env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'),
                       GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                       GIT_TERMINAL_PROMPT='0', GIT_ALLOW_PROTOCOL='', GIT_OPTIONAL_LOCKS='0',
                       GIT_AUTHOR_NAME='Fixture', GIT_AUTHOR_EMAIL='fixture@example.invalid',
                       GIT_COMMITTER_NAME='Fixture', GIT_COMMITTER_EMAIL='fixture@example.invalid')

            def git(*args, outside=False, data=None):
                command = ['/usr/bin/git'] + ([] if outside else ['-C', str(repo)])
                return subprocess.run(command + list(args), env=env, input=data,
                                      check=True, capture_output=True).stdout

            git('init', '--template=', '--initial-branch=main', str(repo), outside=True)
            git('config', 'core.hooksPath', str(base / 'no-hooks'))
            git('config', 'gc.auto', '0')
            git('config', 'maintenance.auto', 'false')
            message, content = '保留中文提交\n'.encode(), '原始中文内容\n'.encode()
            stream = ('commit refs/heads/main\n'
                      'committer 示例作者 <fixture@example.invalid> 1700000000 +0000\n'
                      'data %d\n' % len(message)).encode() + message
            stream += ('M 100644 inline "\\350\\257\\264\\346\\230\\216.txt"\n'
                       'data %d\n' % len(content)).encode() + content + b'\ndone\n'
            git('fast-import', '--quiet', data=stream)
            git('reset', '--hard', 'HEAD')
            spec = importlib.util.spec_from_file_location('english_fixture_history', PLUGIN / 'viewer/history.py')
            history = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(history)
            with patch.dict(os.environ, env, clear=True):
                repos = history.resolve_repos([repo])
                self.assertEqual(list(repos), ['示例仓库'])
                page = history.read_api(repos, 'history', {})
                self.assertEqual(page['repo'], '示例仓库')
                row = page['rows'][0]
                self.assertEqual(row[2], '示例作者')
                self.assertEqual(row[4], '保留中文提交')
                files = history.read_api(repos, 'files', {'id': row[0]})
                self.assertEqual(files['files'][0][-1], '说明.txt')
                result = history.read_api(repos, 'patch', {'id': row[0], 'file': '0'})
                self.assertIn('+原始中文内容', result['patch'])
                (repo / '说明.txt').write_text('修改后的中文内容\n')
                working = history.read_api(repos, 'working', {})
                self.assertEqual(working['unstaged'][0]['paths'], ['说明.txt'])
                result = history.read_api(repos, 'working_patch', {
                    'group': 'unstaged', 'file': working['unstaged'][0]['id'],
                    'workingVersion': working['workingVersion']})
                self.assertIn('+修改后的中文内容', result['patch'])


if __name__ == '__main__':
    unittest.main()
