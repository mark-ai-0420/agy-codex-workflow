"""Machine-local admission control for cooperating agy-codex launches."""
import contextlib
import hashlib
import os
from pathlib import Path
import signal
import stat
import subprocess

if os.name != 'nt':
    import fcntl


def checkout_lock(target, allow_non_git=False, base=None):
    """Resolve one physical Git checkout, including subdirectories and path aliases."""
    target = Path(target).resolve(strict=True)
    # Discovery describes the requested directory, not an inherited Git context.
    discovery_env = {key: value for key, value in os.environ.items()
                     if not key.upper().startswith('GIT_')}
    result = subprocess.run(['git', '-C', str(target), 'rev-parse', '--show-toplevel'],
                            capture_output=True, text=True, encoding='utf-8', env=discovery_env)
    if result.returncode:
        if not allow_non_git:
            raise ValueError('Target is not a Git checkout; use --allow-non-git explicitly. '
                             + result.stderr.strip())
        checkout = target
    else:
        checkout = Path(result.stdout.strip()).resolve(strict=True)
    identity = str(checkout).casefold() if os.name == 'nt' else str(checkout)
    digest = hashlib.sha256(identity.encode('utf-8')).hexdigest()
    base = Path(base) if base is not None else Path.home() / '.cache/agy-codex-checkouts'
    return checkout, base / digest


@contextlib.contextmanager
def capacity(directory, reviewing=False):
    """One lead or reviewer per checkout; descendants retain the inherited lock."""
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('Checkout lock directory must be an owned private directory.')
    fd = os.open(directory / 'checkout.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('Checkout lock must be an owned private regular file.')
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('Checkout lock busy; a lead or reviewer is already active.') from None
        yield [fd]
    finally:
        # Do not unlock: inherited descriptors retain admission if a child survives.
        os.close(fd)


def run(command, directory, reviewing=False):
    with capacity(directory, reviewing) as handles:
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


if os.name == 'nt':
    from governance_windows import capacity, run
