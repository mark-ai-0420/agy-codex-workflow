"""Real Windows admission, inherited handles and process-tree lifecycle checks."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if os.name == 'nt':
    import governance_windows as native


@unittest.skipUnless(os.name == 'nt', 'Native Windows contract')
class WindowsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.budget = self.base / 'budget'

    def tearDown(self):
        self.temp.cleanup()

    def wait_for(self, predicate, timeout=8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return
            time.sleep(0.02)
        self.fail('Timed out waiting for process evidence')

    def alive(self, pid):
        handle = native.open_process(0x100000, False, pid)
        if not handle:
            return False
        try:
            return native.wait_many(1, (native.w.HANDLE * 1)(handle), False, 0) == 258
        finally:
            native.close(handle)

    def test_native_handle_inheritance_preserves_capacity(self):
        child = None
        try:
            with native.capacity(self.budget) as handles:
                for handle in handles:
                    os.set_handle_inheritable(handle, True)
                try:
                    child = subprocess.Popen(
                        [sys.executable, '-c', 'import sys; print("ready",flush=True);sys.stdin.read()'],
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                        startupinfo=native.inheritance(handles), close_fds=True)
                finally:
                    for handle in handles:
                        os.set_handle_inheritable(handle, False)
                self.assertEqual(child.stdout.readline().strip(), 'ready')
            with self.assertRaises(ValueError):
                with native.capacity(self.budget):
                    self.fail('Inherited admission was lost')
        finally:
            if child:
                child.communicate('done', timeout=5)
        with native.capacity(self.budget):
            pass

    def test_parent_crash_kills_tree_and_releases_budget(self):
        marker = self.base / 'tree.json'
        target = ('import subprocess,sys,json,pathlib,time,os;'
                  'p=subprocess.Popen([sys.executable,"-c","import time;time.sleep(90)"]);'
                  'pathlib.Path(sys.argv[1]).write_text(json.dumps([os.getpid(),p.pid]));'
                  'time.sleep(90)')
        command = [sys.executable, '-c', target, str(marker)]
        wrapper = subprocess.Popen(
            [sys.executable, '-c', 'import governance,sys,json;sys.exit(governance.run(json.loads(sys.argv[2]),sys.argv[1]))',
             str(self.budget), json.dumps(command)], cwd=ROOT,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        pids = []
        try:
            self.wait_for(lambda: marker.exists() or wrapper.poll() is not None)
            self.assertIsNone(wrapper.poll(), wrapper.stderr.read() if wrapper.poll() is not None else '')
            pids = json.loads(marker.read_text())
            with self.assertRaises(ValueError):
                with native.capacity(self.budget, reviewing=True):
                    self.fail('Review overlapped writer')
            wrapper.kill()
            wrapper.wait(timeout=5)
            self.wait_for(lambda: not any(self.alive(pid) for pid in pids))
            with native.capacity(self.budget, reviewing=True):
                pass
        finally:
            if wrapper.poll() is None:
                wrapper.kill()
                wrapper.wait(timeout=5)
            wrapper.stderr.close()

    def test_interrupt_terminates_owned_tree(self):
        marker = self.base / 'interrupted.json'
        target = 'import pathlib,os,sys,time;pathlib.Path(sys.argv[1]).write_text(str(os.getpid()));time.sleep(90)'
        command = [sys.executable, '-c', target, str(marker)]
        code = ('import governance,sys,json,threading,_thread;'
                'threading.Timer(1,_thread.interrupt_main).start();'
                'sys.exit(governance.run(json.loads(sys.argv[2]),sys.argv[1]))')
        result = subprocess.run([sys.executable, '-c', code, str(self.budget), json.dumps(command)],
                                cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 130, result.stderr)
        self.assertTrue(marker.exists())
        self.assertFalse(self.alive(int(marker.read_text())))
        with native.capacity(self.budget):
            pass

    def test_literal_argv_and_normal_exit_cleanup(self):
        marker = self.base / 'argv.json'
        payload = ['"quotes"', '& whoami', '%PATH%', '`literal`', '$(literal)', 'line\ntwo', '中文']
        command = [sys.executable, '-c',
                   'import pathlib,json,sys;pathlib.Path(sys.argv[1]).write_text(json.dumps(sys.argv[2:]));sys.exit(7)',
                   str(marker), *payload]
        self.assertEqual(native.run(command, self.budget), 7)
        self.assertEqual(json.loads(marker.read_text()), payload)
        with native.capacity(self.budget):
            pass

    def test_normal_leader_exit_drains_descendants_before_releasing_lock(self):
        marker = self.base / 'descendant-pid'
        target = ('import subprocess,pathlib,sys;'
                  'p=subprocess.Popen([sys.executable,"-c","import time;time.sleep(90)"]);'
                  'pathlib.Path(sys.argv[1]).write_text(str(p.pid));sys.exit(7)')
        real_query = native.query_job
        observations = []

        def query(job, kind, buffer, size, returned):
            with self.assertRaisesRegex(ValueError, 'Checkout lock busy'):
                with native.capacity(self.budget):
                    self.fail('Admission released before job drain')
            result = real_query(job, kind, buffer, size, returned)
            accounting = native.ctypes.cast(buffer, native.ctypes.POINTER(native.BasicAccounting)).contents
            observations.append(accounting.active_processes)
            if len(observations) == 1:
                accounting.active_processes = max(1, accounting.active_processes)
            return result

        with mock.patch.object(native, 'terminate_job', wraps=native.terminate_job) as terminate:
            with mock.patch.object(native, 'query_job', side_effect=query):
                self.assertEqual(native.run([sys.executable, '-c', target, str(marker)], self.budget), 7)
            terminate.assert_called_once()
        self.assertGreaterEqual(len(observations), 2)
        self.assertEqual(observations[-1], 0)
        self.assertFalse(self.alive(int(marker.read_text())))
        with native.capacity(self.budget):
            pass

    def test_unconfirmed_cleanup_retains_admission_and_restores_signals(self):
        code = '''import governance_windows as native,sys,signal
from unittest import mock
budget=sys.argv[1]
previous=signal.getsignal(signal.SIGTERM)
for error in (OSError('query failed'), KeyboardInterrupt()):
    try:
        with mock.patch.object(native, 'drain_job', side_effect=error):
            native.run([sys.executable, '-c', 'pass'], budget)
    except (OSError, KeyboardInterrupt):
        pass
    else:
        raise AssertionError('Cleanup failure was hidden')
    assert signal.getsignal(signal.SIGTERM) == previous
    try:
        with native.capacity(budget):
            raise AssertionError('Unconfirmed cleanup released admission')
    except ValueError:
        pass
    break
assert native._failed_cleanups
'''
        for exception in ("OSError('query failed')", 'KeyboardInterrupt()'):
            isolated = code.replace("(OSError('query failed'), KeyboardInterrupt())", '(' + exception + ',)')
            result = subprocess.run([sys.executable, '-c', isolated, str(self.budget)],
                                    cwd=ROOT, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            with native.capacity(self.budget):
                pass

    def test_native_executable_search_uses_only_absolute_path_entries(self):
        binary = self.base / 'trusted/tool.exe'
        binary.parent.mkdir()
        binary.touch()
        with mock.patch.dict(os.environ, {'PATH': os.pathsep.join(['', '.', 'relative-bin', str(binary.parent)])}):
            self.assertEqual(native.native_executable('tool.exe'), str(binary))
            self.assertEqual(native.native_executable(str(binary)), str(binary))
            with self.assertRaises(FileNotFoundError):
                native.native_executable('relative-bin/tool.exe')
            with self.assertRaises(ValueError):
                native.native_executable('tool.cmd')
            with self.assertRaises(FileNotFoundError):
                native.native_executable('missing.exe')

    def test_cleanup_entry_interrupt_retains_admission(self):
        code = '''import governance_windows as native,sys,signal
from unittest import mock
budget=sys.argv[1]
real_signal=signal.signal
previous=signal.getsignal(signal.SIGTERM)
def interrupted_mask(signum, handler):
    if handler == signal.SIG_IGN:
        raise KeyboardInterrupt('cleanup entry')
    return real_signal(signum, handler)
with mock.patch.object(native.signal, 'signal', side_effect=interrupted_mask):
    with mock.patch.object(native, 'drain_job', wraps=native.drain_job) as drain:
        try:
            native.run([sys.executable, '-c', 'pass'], budget)
        except KeyboardInterrupt:
            pass
        else:
            raise AssertionError('Cleanup-entry interruption was hidden')
        assert not drain.called
assert native._failed_cleanups
assert signal.getsignal(signal.SIGTERM) == previous
try:
    with native.capacity(budget):
        raise AssertionError('Cleanup-entry interruption released admission')
except ValueError:
    pass
'''
        result = subprocess.run([sys.executable, '-c', code, str(self.budget)],
                                cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        with native.capacity(self.budget):
            pass

    def test_handler_restoration_error_after_confirmed_drain_releases_admission(self):
        real_signal = native.signal.signal
        original = native.signal.getsignal(native.signal.SIGTERM)
        retained = len(native._failed_cleanups)
        masked = False

        def restore_error(signum, handler):
            nonlocal masked
            if handler == native.signal.SIG_IGN:
                masked = True
            elif masked:
                raise OSError('handler restoration failed')
            return real_signal(signum, handler)

        previous = {sig: native.signal.getsignal(sig) for sig in
                    (native.signal.SIGINT, native.signal.SIGTERM, native.signal.SIGBREAK)}
        try:
            with mock.patch.object(native.signal, 'signal', side_effect=restore_error):
                with self.assertRaisesRegex(OSError, 'handler restoration failed'):
                    native.run([sys.executable, '-c', 'pass'], self.budget)
        finally:
            for signum, handler in previous.items():
                real_signal(signum, handler)
        self.assertEqual(native.signal.getsignal(native.signal.SIGTERM), original)
        self.assertEqual(len(native._failed_cleanups), retained)
        with native.capacity(self.budget):
            pass

    def test_explicit_breakaway_is_refused(self):
        marker = self.base / 'escaped'
        target = (
            'import subprocess,sys,pathlib;'
            'code="import pathlib,sys;pathlib.Path(sys.argv[1]).touch()";'
            '\ntry:\n'
            ' subprocess.run([sys.executable,"-c",code,sys.argv[1]],'
            'creationflags=subprocess.CREATE_BREAKAWAY_FROM_JOB,check=True)\n'
            'except OSError as exc:\n'
            ' assert exc.winerror == 5, exc\n'
            'else:\n'
            ' raise AssertionError("Child escaped containment")\n'
        )
        self.assertEqual(native.run([sys.executable, '-c', target, str(marker)], self.budget), 0)
        self.assertFalse(marker.exists())

    def test_job_assignment_failure_never_starts_target(self):
        marker = self.base / 'must-not-start'
        command = [sys.executable, '-c', 'import pathlib,sys;pathlib.Path(sys.argv[1]).touch()', str(marker)]
        with mock.patch.object(native, 'create_process', return_value=0):
            with self.assertRaises(OSError):
                native.run(command, self.budget)
        self.assertFalse(marker.exists())
        with native.capacity(self.budget):
            pass

    def test_foreign_write_acl_is_refused(self):
        with native.capacity(self.budget):
            pass
        subprocess.run(['icacls.exe', str(self.budget), '/grant', '*S-1-1-0:(OI)(CI)(W)'],
                       check=True, capture_output=True)
        with self.assertRaises(ValueError):
            with native.capacity(self.budget):
                self.fail('Writable budget accepted')

    def test_directory_and_lock_junctions_are_refused(self):
        target = self.base / 'target'
        target.mkdir()
        link = self.base / 'link'
        subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(link), str(target)],
                       check=True, capture_output=True)
        with self.assertRaises(ValueError):
            with native.capacity(link):
                self.fail('Junction budget accepted')
        with native.capacity(self.budget):
            pass
        lock = self.budget / 'checkout.lock'
        lock.unlink()
        subprocess.run(['cmd.exe', '/d', '/c', 'mklink', '/J', str(lock), str(target)],
                       check=True, capture_output=True)
        with self.assertRaises((ValueError, OSError)):
            with native.capacity(self.budget):
                self.fail('Junction lock accepted')

    def test_long_unicode_payload_uses_pipe(self):
        command = [sys.executable, '-c', 'import sys;assert sys.argv[1] == "中" * 6000', '中' * 6000]
        self.assertEqual(native.run(command, self.budget), 0)

    def test_startup_hook_descendant_is_contained(self):
        marker = self.base / 'startup-pid'
        hook = self.base / 'sitecustomize.py'
        hook.write_text(
            'import sys,subprocess,pathlib\n'
            'if sys.argv[0].endswith("governance_windows.py"):\n'
            ' p=subprocess.Popen([sys.executable,"-c","import time;time.sleep(90)"])\n'
            ' pathlib.Path(' + repr(str(marker)) + ').write_text(str(p.pid))\n', encoding='utf-8')
        with mock.patch.dict(os.environ, {'PYTHONPATH': str(self.base)}):
            self.assertEqual(native.run([sys.executable, '-c', 'pass'], self.budget), 0)
        self.assertTrue(marker.exists())
        self.wait_for(lambda: not self.alive(int(marker.read_text())))


if __name__ == '__main__':
    unittest.main()
