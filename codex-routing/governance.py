"""Machine-wide admission control for cooperating agy-codex launches (POSIX)."""
import contextlib
import fcntl
import os
from pathlib import Path
import signal
import stat
import subprocess


@contextlib.contextmanager
def capacity(directory, workers=1, reviewing=False):
    """Two implementation slots; reviewer uses reserved slot and freezes builders."""
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('Budget directory must be an owned private directory.')
    handles = []
    try:
        names = ['verification'] if reviewing else []
        if reviewing or workers == 2:
            names += ['implementation-0', 'implementation-1']
        else:
            names += ['implementation-0', 'implementation-1']
        for name in names:
            fd = os.open(directory / (name + '.lock'), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            try:
                info = os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                    raise ValueError('Budget lock must be an owned private regular file.')
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                if not reviewing and workers == 1:
                    continue
                raise ValueError('Worker budget busy; stop spawning or wait for existing work to finish.')
            except BaseException:
                os.close(fd)
                raise
            handles.append(fd)
            if not reviewing and workers == 1:
                break
        if not handles:
            raise ValueError('Implementation budget busy; reserved verification capacity cannot be borrowed.')
        yield handles
    finally:
        for fd in handles:
            # Do not explicitly unlock: inherited descriptors keep admission held if a child survives.
            os.close(fd)


def run(command, directory, workers=1, reviewing=False):
    with capacity(directory, workers, reviewing) as handles:
        child = subprocess.Popen(command, start_new_session=True, pass_fds=tuple(handles))
        previous = {}
        def relay(signum, frame):
            try:
                os.killpg(child.pid, signum)
            except ProcessLookupError:
                pass
        try:
            for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                previous[signum] = signal.signal(signum, relay)
            result = child.wait()
            return result if result >= 0 else 128 - result
        finally:
            for signum, handler in previous.items():
                signal.signal(signum, handler)
