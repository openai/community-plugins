"""Recursive discovery checks using isolated, synthetic repositories only."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[3] / 'plugins/git-graph/panel/repositories.py'
spec = importlib.util.spec_from_file_location('recursive_repositories', SOURCE)
repos = importlib.util.module_from_spec(spec)
spec.loader.exec_module(repos)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        self.env.update(HOME=str(self.base), XDG_CONFIG_HOME=str(self.base / '.config'),
                        GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_OPTIONAL_LOCKS='0', GIT_TERMINAL_PROMPT='0', GIT_ALLOW_PROTOCOL='',
                        GIT_AUTHOR_NAME='Fixture', GIT_AUTHOR_EMAIL='fixture@example.invalid',
                        GIT_COMMITTER_NAME='Fixture', GIT_COMMITTER_EMAIL='fixture@example.invalid')
        self.patch = patch.dict(os.environ, self.env, clear=True)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        if hasattr(repos, '_CACHE'):
            repos._CACHE.clear()

    def init(self, path):
        path.mkdir(parents=True, exist_ok=True)
        subprocess.run(['/usr/bin/git', 'init', '--quiet', '--template=',
                        '--initial-branch=main', str(path)], check=True, env=self.env)
        subprocess.run(['/usr/bin/git', '-C', str(path), 'config', 'core.hooksPath',
                        os.devnull], check=True, env=self.env)
        for key in ('gc.auto', 'maintenance.auto'):
            subprocess.run(['/usr/bin/git', '-C', str(path), 'config', key, '0'],
                           check=True, env=self.env)
        return path

    def test_recursive_same_names_and_nested_inside_repository(self):
        root = self.init(self.base / 'workspace')
        a = self.init(root / 'left/project')
        b = self.init(root / 'right/project')
        deep = self.init(root / 'tasks/a/src/public-release')
        self.assertEqual(repos.discover(root), {'workspace': root, 'left/project': a,
                         'right/project': b, 'tasks/a/src/public-release': deep})

    def test_containing_root_and_nested_cwd(self):
        root = self.init(self.base / 'workspace')
        cwd = root / 'inside'
        child = self.init(cwd / 'deep/project')
        self.assertEqual(repos.discover(cwd), {'workspace': root, 'deep/project': child})

    def test_skip_symlink_and_only_named_exclusions(self):
        root = self.base / 'workspace'
        root.mkdir()
        outside = self.init(self.base / 'outside')
        (root / 'alias').symlink_to(outside, target_is_directory=True)
        (root / 'loop').symlink_to(root, target_is_directory=True)
        self.init(root / 'node_modules/hidden')
        visible = self.init(root / 'runs/results/data/project')
        self.assertEqual(repos.discover(root), {'runs/results/data/project': visible})

    def test_git_file_marker(self):
        root = self.base / 'workspace'
        path = self.init(root / 'project')
        gitdir = self.base / 'external-metadata'
        (path / '.git').rename(gitdir)
        (path / '.git').write_text('gitdir: ' + str(gitdir) + '\n')
        self.assertEqual(repos.discover(root), {'project': path})

    def test_cache_fast_hit_refresh_and_dynamic_changes(self):
        root = self.base / 'workspace'
        first = self.init(root / 'first')
        self.assertEqual(repos.discover(root), {'first': first})
        with patch.object(repos, '_scan', side_effect=AssertionError('unneeded scan')):
            self.assertEqual(repos.discover(root), {'first': first})
            with patch.object(repos, 'SCAN_TTL_SECONDS', 0):
                self.assertEqual(repos.discover(root), {'first': first})
        second = self.init(root / 'deep/second')
        with patch.object(repos, 'SCAN_TTL_SECONDS', 0):
            self.assertEqual(repos.discover(root), {'first': first, 'deep/second': second})
        (first / '.git').rename(self.base / 'removed-metadata')
        with patch.object(repos, 'SCAN_TTL_SECONDS', 0):
            self.assertEqual(repos.discover(root), {'deep/second': second})

    def test_explicit_budgets_do_not_cache_partial_result(self):
        root = self.base / 'workspace'
        self.init(root / 'a')
        self.init(root / 'z/deep/project')
        with patch.object(repos, 'SCAN_MAX_DIRECTORIES', 1):
            with self.assertRaisesRegex(ValueError, 'limit|budget'):
                repos.discover(root)
        self.assertEqual(len(repos.discover(root)), 2)

    def test_directory_error_is_explicit(self):
        root = self.base / 'workspace'
        self.init(root / 'a')
        blocked = root / 'blocked'
        blocked.mkdir()
        original = os.scandir
        def scan(path):
            if Path(path) == blocked:
                raise PermissionError('synthetic permission failure')
            return original(path)
        with patch.object(repos.os, 'scandir', side_effect=scan):
            with self.assertRaisesRegex(ValueError, 'blocked|permission'):
                repos.discover(root)

    def test_containing_basename_collision(self):
        root = self.init(self.base / 'project')
        child = self.init(root / 'project')
        self.assertEqual(repos.discover(root), {'project': root, './project': child})

    def test_deep_tree_and_git_only_at_markers(self):
        root = self.base / 'workspace'
        deep = self.init(root.joinpath(*(['level'] * 4), 'project'))
        original = repos.subprocess.run
        with patch.object(repos.subprocess, 'run', wraps=original) as run:
            self.assertEqual(repos.discover(root), {deep.relative_to(root).as_posix(): deep})
            self.assertEqual(run.call_count, 1)
            env = run.call_args.kwargs['env']
            self.assertEqual(env['GIT_OPTIONAL_LOCKS'], '0')
            self.assertNotIn('GIT_DIR', env)

    def test_depth_five_included_six_excluded(self):
        root = self.base / 'workspace'
        included = self.init(root.joinpath(*(['level'] * 4), 'project'))
        excluded = self.init(root.joinpath(*(['other'] * 5), 'project'))
        self.assertEqual(repos.SCAN_MAX_DEPTH, 5)
        self.assertEqual(repos.discover(root), {included.relative_to(root).as_posix(): included})
        shifted = repos.discover(root / 'other')
        self.assertIn(excluded, shifted.values())

    def test_marker_edits_invalidate_and_failure_evicts_cache(self):
        root = self.base / 'workspace'
        project = self.init(root / 'project')
        metadata = self.base / 'metadata'
        (project / '.git').rename(metadata)
        marker = project / '.git'
        marker.write_text('gitdir: ' + str(metadata) + '\n')
        repos.discover(root)
        marker.write_text('gitdir: ' + str(self.base / 'missing') + '\n')
        with patch.object(repos, 'SCAN_TTL_SECONDS', 0):
            with self.assertRaisesRegex(ValueError, 'Cannot validate'):
                repos.discover(root)
        self.assertNotIn(root, repos._CACHE)
        marker.write_text('gitdir: ' + str(metadata) + '\n')
        self.assertEqual(repos.discover(root), {'project': project})

    def test_time_budget_and_cache_limit(self):
        root = self.base / 'workspace'
        project = self.init(root / 'project')
        with patch.object(repos, 'SCAN_MAX_SECONDS', 0):
            with self.assertRaisesRegex(ValueError, 'time budget'):
                repos.discover(root)
        with patch.object(repos, 'CACHE_MAX_WORKSPACES', 1):
            result = repos.discover(root)
            result.clear()
            self.assertEqual(repos.discover(root), {'project': project})
            repos.discover(project)
            self.assertEqual(len(repos._CACHE), 1)

    def test_symlink_git_marker_and_scan_race_are_explicit(self):
        root = self.base / 'workspace'
        project = self.init(root / 'project')
        metadata = self.base / 'metadata'
        (project / '.git').rename(metadata)
        (project / '.git').symlink_to(metadata, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'Symlink Git marker'):
            repos.discover(root)
        (project / '.git').unlink()
        metadata.rename(project / '.git')
        with patch.object(repos, '_unchanged', return_value=False):
            with self.assertRaisesRegex(ValueError, 'changed during'):
                repos.discover(root)

    def test_real_linked_worktree(self):
        root = self.base / 'workspace'
        project = self.init(root / 'project')
        stream = (b'commit refs/heads/main\n'
                  b'committer Fixture <fixture@example.invalid> 1700000000 +0000\n'
                  b'data 8\nfixture\n\ndone\n')
        subprocess.run(['/usr/bin/git', '-C', str(project), 'fast-import', '--quiet'],
                       input=stream, check=True, env=self.env)
        worktree = root / 'nested/linked'
        subprocess.run(['/usr/bin/git', '-C', str(project), '-c',
                        'core.hooksPath=' + os.devnull, 'worktree', 'add', '--quiet',
                        '--detach', str(worktree), 'HEAD'], check=True, env=self.env)
        self.assertTrue((worktree / '.git').is_file())
        self.assertEqual(repos.discover(root), {'project': project, 'nested/linked': worktree})

    def test_marker_cannot_redirect_to_another_worktree(self):
        root = self.init(self.base / 'workspace')
        other = self.base / 'other'
        other.mkdir()
        subprocess.run(['/usr/bin/git', '-C', str(root), 'config', 'core.worktree',
                        str(other)], check=True, env=self.env)
        with self.assertRaisesRegex(ValueError, 'does not identify'):
            repos.discover(root)

    def test_containing_repository_added_after_initial_scan(self):
        root = self.base / 'workspace'
        project = self.init(root / 'inside/project')
        cwd = root / 'inside'
        self.assertEqual(repos.discover(cwd), {'project': project})
        self.init(root)
        with patch.object(repos, 'SCAN_TTL_SECONDS', 0):
            self.assertEqual(repos.discover(cwd), {'workspace': root, 'project': project})


if __name__ == '__main__':
    unittest.main()
