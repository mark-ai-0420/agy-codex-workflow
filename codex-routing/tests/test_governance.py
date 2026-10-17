import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import governance


class CheckoutLockTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.budget = Path(self.temp.name) / 'budget'

    def tearDown(self):
        self.temp.cleanup()

    def test_one_lead_or_reviewer_per_checkout(self):
        for reviewing in (False, True):
            with governance.capacity(self.budget, reviewing=reviewing):
                for other_reviewing in (False, True):
                    with self.assertRaisesRegex(ValueError, 'Checkout lock busy'):
                        with governance.capacity(self.budget, reviewing=other_reviewing):
                            self.fail('overlapping lead or review')
                with governance.capacity(Path(self.temp.name) / 'other-checkout'):
                    pass
            with governance.capacity(self.budget, reviewing=not reviewing):
                pass

    def test_real_process_contention_and_crash_release(self):
        code = 'import governance,sys; c=governance.capacity(sys.argv[1]); c.__enter__(); print("ready",flush=True); sys.stdin.read()'
        child = subprocess.Popen([sys.executable, '-c', code, str(self.budget)], cwd=Path(__file__).resolve().parents[1], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(), 'ready')
            with self.assertRaises(ValueError):
                with governance.capacity(self.budget):
                    self.fail('cross-process over admission')
            with governance.capacity(Path(self.temp.name) / 'separate-checkout', reviewing=True):
                pass
        finally:
            child.kill(); child.wait(); child.stdin.close(); child.stdout.close()
        with governance.capacity(self.budget):
            pass

    @unittest.skipIf(os.name == 'nt', 'POSIX descriptor inheritance; native handles tested separately')
    def test_inherited_lock_survives_parent_descriptor_close(self):
        with governance.capacity(self.budget) as fds:
            child = subprocess.Popen([sys.executable, '-c', 'import sys;print("ready",flush=True);sys.stdin.read()'], pass_fds=tuple(fds), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            self.assertEqual(child.stdout.readline().strip(), 'ready')
        try:
            with self.assertRaises(ValueError):
                with governance.capacity(self.budget):
                    self.fail('surviving child lost admission')
        finally:
            child.communicate('done', timeout=5)
        with governance.capacity(self.budget):
            pass

    def test_exit_code_and_launch_failure_release(self):
        self.assertEqual(governance.run([sys.executable, '-c', 'raise SystemExit(7)'], self.budget), 7)
        with self.assertRaises(FileNotFoundError):
            governance.run([str(Path(self.temp.name).resolve() / 'missing-governance-test-executable.exe')], self.budget)
        with governance.capacity(self.budget):
            pass

    @unittest.skipIf(os.name == 'nt', 'POSIX mode bits; native ACL/reparse checks tested separately')
    def test_symlink_and_public_directory_refused(self):
        self.budget.mkdir(mode=0o700)
        (self.budget / 'checkout.lock').symlink_to(Path(self.temp.name) / 'other')
        with self.assertRaises(OSError):
            with governance.capacity(self.budget):
                self.fail('symlink accepted')
        self.budget.chmod(0o755)
        with self.assertRaises(ValueError):
            with governance.capacity(self.budget):
                self.fail('public directory accepted')


class CheckoutIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name).resolve()
        self.repo = self.base / 'repo'
        self.repo.mkdir()
        self.git('init', str(self.repo))
        self.git('-C', str(self.repo), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                 'commit', '--allow-empty', '-m', 'initial')

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        return subprocess.run(['git', *args], capture_output=True, text=True, check=True)

    def lock(self, path, allow=False):
        return governance.checkout_lock(path, allow, self.base / 'locks')

    def test_subdirectories_and_git_path_aliases_share_lock(self):
        nested = self.repo / 'nested'
        nested.mkdir()
        checkout, directory = self.lock(self.repo)
        self.assertEqual(self.lock(nested), (checkout, directory))
        alias = self.base / 'alias'
        if os.name == 'nt':
            subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(alias), str(self.repo)],
                           check=True, capture_output=True)
        else:
            alias.symlink_to(self.repo, target_is_directory=True)
        try:
            self.assertEqual(self.lock(alias), (checkout, directory))
            if os.name == 'nt':
                self.assertEqual(self.lock(Path(str(alias).upper())), (checkout, directory))
            with governance.capacity(directory):
                with self.assertRaises(ValueError):
                    with governance.capacity(self.lock(alias / 'nested')[1]):
                        self.fail('alias bypassed checkout admission')
        finally:
            if os.name == 'nt':
                alias.rmdir()
            else:
                alias.unlink()

    def test_worktrees_and_repositories_have_independent_locks(self):
        worktree = self.base / 'worktree'
        self.git('-C', str(self.repo), 'worktree', 'add', '--detach', str(worktree))
        other = self.base / 'other'
        self.git('init', str(other))
        locks = [self.lock(path)[1] for path in (self.repo, worktree, other)]
        self.assertEqual(len(set(locks)), 3)
        with governance.capacity(locks[0]), governance.capacity(locks[1]), governance.capacity(locks[2]):
            pass

    def test_non_git_requires_explicit_opt_in_and_uses_exact_root(self):
        outside = self.base / 'outside'
        outside.mkdir()
        with self.assertRaisesRegex(ValueError, 'allow-non-git'):
            self.lock(outside)
        self.assertEqual(self.lock(outside, True)[0], outside)
        nested = outside / 'nested'
        nested.mkdir()
        self.assertNotEqual(self.lock(outside, True)[1], self.lock(nested, True)[1])

    def test_ambient_git_context_cannot_redirect_discovery(self):
        other = self.base / 'other-context'
        self.git('init', str(other))
        expected = self.lock(self.repo)
        outside = self.base / 'plain-directory'
        outside.mkdir()
        overrides = {
            'GIT_DIR': str(other / '.git'), 'GIT_WORK_TREE': str(other),
            'GIT_COMMON_DIR': str(other / '.git'),
            'GIT_INDEX_FILE': str(other / 'foreign-index'),
            'GIT_OBJECT_DIRECTORY': str(other / '.git/objects'),
            'GIT_ALTERNATE_OBJECT_DIRECTORIES': str(other / '.git/objects'),
            'GIT_CEILING_DIRECTORIES': str(self.base),
            'GIT_CONFIG_COUNT': '1', 'GIT_CONFIG_KEY_0': 'core.bare',
            'GIT_CONFIG_VALUE_0': 'true', 'GIT_CONFIG_PARAMETERS': "'core.bare=true'",
        }
        with mock.patch.dict(os.environ, overrides):
            inherited = dict(os.environ)
            self.assertEqual(self.lock(self.repo), expected)
            with self.assertRaisesRegex(ValueError, 'allow-non-git'):
                self.lock(outside)
            self.assertEqual(self.lock(outside, True)[0], outside)
            self.assertEqual(dict(os.environ), inherited)


if __name__ == '__main__':
    unittest.main()
