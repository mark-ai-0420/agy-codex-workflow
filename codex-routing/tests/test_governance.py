import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import governance


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.budget = Path(self.temp.name) / 'budget'

    def tearDown(self):
        self.temp.cleanup()

    def test_two_singles_refuse_third_and_review(self):
        with governance.capacity(self.budget), governance.capacity(self.budget):
            with self.assertRaises(ValueError):
                with governance.capacity(self.budget):
                    self.fail('over admission')
            with self.assertRaises(ValueError):
                with governance.capacity(self.budget, reviewing=True):
                    self.fail('review overlapped writers')
        with governance.capacity(self.budget, reviewing=True):
            with self.assertRaises(ValueError):
                with governance.capacity(self.budget):
                    self.fail('writer overlapped review')
            with self.assertRaises(ValueError):
                with governance.capacity(self.budget, reviewing=True):
                    self.fail('duplicate reviewer')

    def test_delegation_reserves_both_and_partial_failure_releases(self):
        with governance.capacity(self.budget):
            with self.assertRaises(ValueError):
                with governance.capacity(self.budget, workers=2):
                    self.fail('delegation exceeded capacity')
        with governance.capacity(self.budget, workers=2):
            with self.assertRaises(ValueError):
                with governance.capacity(self.budget):
                    self.fail('third implementation worker')
        with governance.capacity(self.budget, workers=2):
            pass

    def test_real_process_contention_and_crash_release(self):
        code = 'import governance,sys; c=governance.capacity(sys.argv[1],2); c.__enter__(); print("ready",flush=True); sys.stdin.read()'
        child = subprocess.Popen([sys.executable, '-c', code, str(self.budget)], cwd=Path(__file__).resolve().parents[1], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(), 'ready')
            with self.assertRaises(ValueError):
                with governance.capacity(self.budget):
                    self.fail('cross-process over admission')
        finally:
            child.kill(); child.wait(); child.stdin.close(); child.stdout.close()
        with governance.capacity(self.budget, workers=2):
            pass

    def test_inherited_lock_survives_parent_descriptor_close(self):
        with governance.capacity(self.budget, workers=2) as fds:
            child = subprocess.Popen([sys.executable, '-c', 'import sys;print("ready",flush=True);sys.stdin.read()'], pass_fds=tuple(fds), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            self.assertEqual(child.stdout.readline().strip(), 'ready')
        try:
            with self.assertRaises(ValueError):
                with governance.capacity(self.budget):
                    self.fail('surviving child lost admission')
        finally:
            child.communicate('done', timeout=5)
        with governance.capacity(self.budget, workers=2):
            pass

    def test_exit_code_and_launch_failure_release(self):
        self.assertEqual(governance.run([sys.executable, '-c', 'raise SystemExit(7)'], self.budget), 7)
        with self.assertRaises(FileNotFoundError):
            governance.run(['/missing-governance-test-executable'], self.budget)
        with governance.capacity(self.budget, workers=2):
            pass

    def test_symlink_and_public_directory_refused(self):
        self.budget.mkdir(mode=0o700)
        (self.budget / 'implementation-0.lock').symlink_to(Path(self.temp.name) / 'other')
        with self.assertRaises(OSError):
            with governance.capacity(self.budget):
                self.fail('symlink accepted')
        self.budget.chmod(0o755)
        with self.assertRaises(ValueError):
            with governance.capacity(self.budget):
                self.fail('public directory accepted')


if __name__ == '__main__':
    unittest.main()
