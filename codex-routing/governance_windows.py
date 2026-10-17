"""Native Windows admission handles and contained process trees; no shell shim."""
import contextlib
import ctypes
from ctypes import wintypes as w
import json
import msvcrt
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time

kernel = ctypes.WinDLL('kernel32', use_last_error=True)
security = ctypes.WinDLL('advapi32', use_last_error=True)
# Failed drain retains admission and kill-on-close until this wrapper process exits.
_failed_cleanups = []


def api(library, name, result, *arguments):
    function = getattr(library, name)
    function.restype = result
    function.argtypes = arguments
    return function


close = api(kernel, 'CloseHandle', w.BOOL, w.HANDLE)
local_free = api(kernel, 'LocalFree', w.HLOCAL, w.HLOCAL)
create_file = api(kernel, 'CreateFileW', w.HANDLE, w.LPCWSTR, w.DWORD,
                  w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE)
get_file_type = api(kernel, 'GetFileType', w.DWORD, w.HANDLE)
get_file_info = api(kernel, 'GetFileInformationByHandleEx', w.BOOL,
                    w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD)
get_security = api(security, 'GetSecurityInfo', w.DWORD, w.HANDLE, ctypes.c_int,
                   w.DWORD, ctypes.POINTER(w.LPVOID), w.LPVOID,
                   ctypes.POINTER(w.LPVOID), w.LPVOID, ctypes.POINTER(w.LPVOID))
sid_string = api(security, 'ConvertSidToStringSidW', w.BOOL, w.LPVOID,
                 ctypes.POINTER(w.LPWSTR))
get_ace = api(security, 'GetAce', w.BOOL, w.LPVOID, w.DWORD,
              ctypes.POINTER(w.LPVOID))
open_token = api(security, 'OpenProcessToken', w.BOOL, w.HANDLE, w.DWORD,
                 ctypes.POINTER(w.HANDLE))
token_info = api(security, 'GetTokenInformation', w.BOOL, w.HANDLE,
                 ctypes.c_int, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD))
current_process = api(kernel, 'GetCurrentProcess', w.HANDLE)
wait_many = api(kernel, 'WaitForMultipleObjects', w.DWORD, w.DWORD,
                ctypes.POINTER(w.HANDLE), w.BOOL, w.DWORD)
open_process = api(kernel, 'OpenProcess', w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
create_job = api(kernel, 'CreateJobObjectW', w.HANDLE, w.LPVOID, w.LPCWSTR)
set_job = api(kernel, 'SetInformationJobObject', w.BOOL, w.HANDLE,
              ctypes.c_int, w.LPVOID, w.DWORD)
terminate_job = api(kernel, 'TerminateJobObject', w.BOOL, w.HANDLE, w.UINT)
query_job = api(kernel, 'QueryInformationJobObject', w.BOOL, w.HANDLE,
                ctypes.c_int, w.LPVOID, w.DWORD, w.LPVOID)
parse_security = api(security, 'ConvertStringSecurityDescriptorToSecurityDescriptorW',
                     w.BOOL, w.LPCWSTR, w.DWORD, ctypes.POINTER(w.LPVOID), w.LPVOID)
create_directory = api(kernel, 'CreateDirectoryW', w.BOOL, w.LPCWSTR, w.LPVOID)


class SecurityAttributes(ctypes.Structure):
    _fields_ = [('length', w.DWORD), ('descriptor', w.LPVOID), ('inherit', w.BOOL)]


def checked(value):
    if not value:
        raise ctypes.WinError(ctypes.get_last_error())
    return value


def sid_text(pointer):
    text = w.LPWSTR()
    checked(sid_string(pointer, ctypes.byref(text)))
    try:
        return text.value
    finally:
        local_free(ctypes.cast(text, w.HLOCAL))


def current_sid():
    token = w.HANDLE()
    checked(open_token(current_process(), 8, ctypes.byref(token)))
    try:
        needed = w.DWORD()
        token_info(token, 1, None, 0, ctypes.byref(needed))
        buffer = ctypes.create_string_buffer(needed.value)
        checked(token_info(token, 1, buffer, needed, ctypes.byref(needed)))
        return sid_text(ctypes.cast(buffer, ctypes.POINTER(w.LPVOID))[0])
    finally:
        close(token)


class ACL(ctypes.Structure):
    _fields_ = [('revision', w.BYTE), ('reserved', w.BYTE), ('size', w.WORD),
                ('count', w.WORD), ('reserved2', w.WORD)]


def private_handle(handle, user_sid):
    """Require current ownership and no write grants outside user/SYSTEM/admins."""
    owner, dacl, descriptor = w.LPVOID(), w.LPVOID(), w.LPVOID()
    error = get_security(handle, 1, 5, ctypes.byref(owner), None,
                         ctypes.byref(dacl), None, ctypes.byref(descriptor))
    if error:
        raise ctypes.WinError(error)
    try:
        if not owner or sid_text(owner) != user_sid or not dacl:
            raise ValueError('Checkout lock objects require current-user ownership and a DACL.')
        allowed = {user_sid, 'S-1-5-18', 'S-1-5-32-544'}
        # GENERIC_ALL/WRITE, DELETE, WRITE_DAC/OWNER, and file/directory write rights.
        write_rights = 0x500D0156
        count = ctypes.cast(dacl, ctypes.POINTER(ACL)).contents.count
        for index in range(count):
            ace = w.LPVOID()
            checked(get_ace(dacl, index, ctypes.byref(ace)))
            header = ctypes.string_at(ace, 4)
            if header[1] & 8:  # INHERIT_ONLY_ACE does not grant access to this object.
                continue
            kind = header[0]
            if kind == 0:  # ACCESS_ALLOWED_ACE: header, mask, SID.
                mask = ctypes.c_uint32.from_address(ace.value + 4).value
                if mask & write_rights and sid_text(ace.value + 8) not in allowed:
                    raise ValueError('Checkout lock objects must not grant other principals write access.')
            elif kind not in (1, 2, 3, 17):
                raise ValueError('Unsupported checkout lock ACL entry; refusing unsafe admission.')
    finally:
        local_free(descriptor)


def open_checked(path, user_sid, directory=False):
    # OPEN_REPARSE_POINT inspects the object itself; never follow a lock junction.
    handle = create_file(str(path), 0x120089 if directory else 0xC0020000,
                         3 if directory else 0, None, 3 if directory else 4,
                         0x02200000 if directory else 0x00200000, None)
    if handle == ctypes.c_void_p(-1).value:
        error = ctypes.get_last_error()
        if error in (32, 33):
            raise BlockingIOError('Checkout lock busy.')
        raise ctypes.WinError(error)
    try:
        attributes = (w.DWORD * 2)()
        checked(get_file_info(handle, 9, attributes, ctypes.sizeof(attributes)))
        if attributes[0] & 0x400 or bool(attributes[0] & 0x10) != directory:
            raise ValueError('Checkout lock paths must be ordinary directories/files, never reparse points.')
        if get_file_type(handle) != 1:
            raise ValueError('Checkout lock paths must be disk files.')
        private_handle(handle, user_sid)
        return handle
    except BaseException:
        close(handle)
        raise


@contextlib.contextmanager
def capacity(directory, reviewing=False):
    directory = Path(directory).absolute()
    user_sid = current_sid()
    directory.parent.mkdir(parents=True, exist_ok=True)
    if not directory.exists():
        descriptor = w.LPVOID()
        sddl = 'D:P' + ''.join('(A;OICI;FA;;;' + sid + ')' for sid in (user_sid, 'SY', 'BA'))
        checked(parse_security(sddl, 1, ctypes.byref(descriptor), None))
        try:
            attributes = SecurityAttributes(ctypes.sizeof(SecurityAttributes), descriptor, False)
            if not create_directory(str(directory), ctypes.byref(attributes)):
                error = ctypes.get_last_error()
                if error != 183:  # A concurrent creator must still pass the checks below.
                    raise ctypes.WinError(error)
        finally:
            local_free(descriptor)
    # Ancestor aliases can otherwise give the same checkout lock multiple identities.
    for component in (directory, *directory.parents):
        if component.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError('Checkout lock directory ancestors must not be reparse points.')
    directory_handle = open_checked(directory, user_sid, directory=True)
    handles = []
    try:
        try:
            handles.append(open_checked(directory / 'checkout.lock', user_sid))
        except BlockingIOError:
            raise ValueError('Checkout lock busy; a lead or reviewer is already active.') from None
        yield handles
    finally:
        for handle in handles:
            close(handle)
        close(directory_handle)


class BasicLimits(ctypes.Structure):
    _fields_ = [('process_time', ctypes.c_int64), ('job_time', ctypes.c_int64),
                ('flags', w.DWORD), ('min_working_set', ctypes.c_size_t),
                ('max_working_set', ctypes.c_size_t), ('active_processes', w.DWORD),
                ('affinity', ctypes.c_size_t), ('priority', w.DWORD), ('scheduling', w.DWORD)]


class ExtendedLimits(ctypes.Structure):
    _fields_ = [('basic', BasicLimits), ('io', ctypes.c_uint64 * 6),
                ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
                ('peak_process_memory', ctypes.c_size_t), ('peak_job_memory', ctypes.c_size_t)]


class BasicAccounting(ctypes.Structure):
    _fields_ = [('user_time', ctypes.c_int64), ('kernel_time', ctypes.c_int64),
                ('period_user_time', ctypes.c_int64), ('period_kernel_time', ctypes.c_int64),
                ('page_faults', w.DWORD), ('total_processes', w.DWORD),
                ('active_processes', w.DWORD), ('terminated_processes', w.DWORD)]


def drain_job(job):
    checked(terminate_job(job, 1))
    accounting = BasicAccounting()
    while True:
        checked(query_job(job, 1, ctypes.byref(accounting), ctypes.sizeof(accounting), None))
        if not accounting.active_processes:
            return
        time.sleep(0.01)


def absolute_path_entries():
    # Never accept the implicit current-directory search or relative PATH components.
    entries = (entry.strip().strip('"').strip()
               for entry in os.environ.get('PATH', '').split(os.pathsep))
    return [Path(entry) for entry in entries
            if entry and Path(entry).is_absolute()]


def native_executable(command):
    candidate = Path(command)
    if candidate.suffix.lower() != '.exe':
        raise ValueError('Native Windows execution requires an executable, not a shell shim.')
    if candidate.is_absolute():
        if candidate.is_file():
            return str(candidate)
    elif candidate.name == str(command):
        for directory in absolute_path_entries():
            executable = directory / candidate
            if executable.is_file():
                return str(executable)
    raise FileNotFoundError(command)


def inheritance(handles):
    startup = subprocess.STARTUPINFO()
    startup.lpAttributeList = {'handle_list': list(handles)}
    return startup


class StartupInfo(ctypes.Structure):
    _fields_ = [('cb', w.DWORD), ('reserved', w.LPWSTR), ('desktop', w.LPWSTR),
                ('title', w.LPWSTR), ('x', w.DWORD), ('y', w.DWORD),
                ('x_size', w.DWORD), ('y_size', w.DWORD),
                ('x_chars', w.DWORD), ('y_chars', w.DWORD),
                ('fill', w.DWORD), ('flags', w.DWORD), ('show', w.WORD),
                ('reserved_size', w.WORD), ('reserved_data', w.LPVOID),
                ('stdin', w.HANDLE), ('stdout', w.HANDLE), ('stderr', w.HANDLE)]


class ExtendedStartupInfo(ctypes.Structure):
    _fields_ = [('info', StartupInfo), ('attributes', w.LPVOID)]


class ProcessInfo(ctypes.Structure):
    _fields_ = [('process', w.HANDLE), ('thread', w.HANDLE),
                ('pid', w.DWORD), ('tid', w.DWORD)]


initialize_attributes = api(kernel, 'InitializeProcThreadAttributeList', w.BOOL,
                            w.LPVOID, w.DWORD, w.DWORD, ctypes.POINTER(ctypes.c_size_t))
update_attributes = api(kernel, 'UpdateProcThreadAttribute', w.BOOL,
                        w.LPVOID, w.DWORD, ctypes.c_size_t, w.LPVOID,
                        ctypes.c_size_t, w.LPVOID, w.LPVOID)
delete_attributes = api(kernel, 'DeleteProcThreadAttributeList', None, w.LPVOID)
create_process = api(kernel, 'CreateProcessW', w.BOOL, w.LPCWSTR, w.LPWSTR,
                     w.LPVOID, w.LPVOID, w.BOOL, w.DWORD, w.LPVOID,
                     w.LPCWSTR, w.LPVOID, ctypes.POINTER(ProcessInfo))
duplicate_handle = api(kernel, 'DuplicateHandle', w.BOOL, w.HANDLE, w.HANDLE,
                       w.HANDLE, ctypes.POINTER(w.HANDLE), w.DWORD, w.BOOL, w.DWORD)
std_handle = api(kernel, 'GetStdHandle', w.HANDLE, w.DWORD)
exit_code = api(kernel, 'GetExitCodeProcess', w.BOOL, w.HANDLE, ctypes.POINTER(w.DWORD))


class NativeChild:
    def __init__(self, process):
        self._handle, self.pid = process.process, process.pid

    def poll(self):
        if wait_many(1, (w.HANDLE * 1)(self._handle), False, 0) == 258:
            return None
        code = w.DWORD()
        checked(exit_code(self._handle, ctypes.byref(code)))
        return code.value

    def wait(self, timeout=None):
        milliseconds = 0xFFFFFFFF if timeout is None else int(timeout * 1000)
        result = wait_many(1, (w.HANDLE * 1)(self._handle), False, milliseconds)
        if result == 258:
            raise subprocess.TimeoutExpired('native bootstrap', timeout)
        if result != 0:
            raise ctypes.WinError(ctypes.get_last_error())
        return self.poll()

def spawn_in_job(command, handles, job):
    """Windows 10+ atomically assigns the job before any Python startup executes."""
    startup = ExtendedStartupInfo()
    startup.info.cb = ctypes.sizeof(startup)
    startup.info.flags = 0x100  # STARTF_USESTDHANDLES
    size = ctypes.c_size_t()
    initialize_attributes(None, 2, 0, ctypes.byref(size))
    storage = ctypes.create_string_buffer(size.value)
    startup.attributes = ctypes.cast(storage, w.LPVOID)
    checked(initialize_attributes(startup.attributes, 2, 0, ctypes.byref(size)))
    standard = []
    try:
        for field, identifier in (('stdin', -10), ('stdout', -11), ('stderr', -12)):
            duplicate = w.HANDLE()
            checked(duplicate_handle(current_process(), std_handle(identifier),
                                     current_process(), ctypes.byref(duplicate), 0, True, 2))
            standard.append(duplicate.value)
            setattr(startup.info, field, duplicate.value)
        inherited = (w.HANDLE * (len(handles) + len(standard)))(*handles, *standard)
        jobs = (w.HANDLE * 1)(job)
        checked(update_attributes(startup.attributes, 0, 0x20002, inherited,
                                  ctypes.sizeof(inherited), None, None))
        checked(update_attributes(startup.attributes, 0, 0x2000D, jobs,
                                  ctypes.sizeof(jobs), None, None))
        process = ProcessInfo()
        checked(create_process(None, ctypes.create_unicode_buffer(subprocess.list2cmdline(command)),
                               None, None, True, 0x80000 | subprocess.CREATE_NEW_PROCESS_GROUP,
                               None, None, ctypes.byref(startup), ctypes.byref(process)))
        close(process.thread)
        return NativeChild(process)
    finally:
        delete_attributes(startup.attributes)
        for handle in standard:
            close(handle)


def run(command, directory, reviewing=False):
    """Start the bootstrap inside its job, transporting target argv through a pipe."""
    executable = native_executable(str(command[0]))
    command = [executable, *map(str, command[1:])]
    with capacity(directory, reviewing) as handles:
        job = None
        child = None
        read_fd = write_fd = None
        previous = {}
        try:
            job = checked(create_job(None, None))
            limits = ExtendedLimits()
            limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE; descendants must stay contained
            checked(set_job(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
            read_fd, write_fd = os.pipe()
            read_handle = msvcrt.get_osfhandle(read_fd)
            inherited = [*handles, read_handle]
            for handle in inherited:
                os.set_handle_inheritable(handle, True)
            try:
                child = spawn_in_job(
                    [sys.executable, str(Path(__file__).resolve()), str(read_handle)], inherited, job)
            finally:
                for handle in inherited:
                    os.set_handle_inheritable(handle, False)
            os.close(read_fd)
            read_fd = None
            def interrupted(signum, frame):
                raise KeyboardInterrupt
            for signum in (signal.SIGINT, signal.SIGTERM, signal.SIGBREAK):
                previous[signum] = signal.signal(signum, interrupted)
            with os.fdopen(write_fd, 'wb') as payload:
                write_fd = None
                payload.write(json.dumps(command, ensure_ascii=False).encode('utf-8'))
            try:
                while True:
                    try:
                        return child.wait(timeout=0.25)
                    except subprocess.TimeoutExpired:
                        pass  # Let Python deliver console interrupts while waiting on Windows.
            except KeyboardInterrupt:
                return 130
        finally:
            cleanup_confirmed = job is None
            try:
                try:
                    for signum, handler in previous.items():
                        signal.signal(signum, signal.SIG_IGN)
                    if job:
                        drain_job(job)
                        cleanup_confirmed = True
                        close(job)
                    if child is not None:
                        child.wait()
                        close(child._handle)
                finally:
                    try:
                        for descriptor in (read_fd, write_fd):
                            if descriptor is not None:
                                os.close(descriptor)
                    finally:
                        for signum, handler in previous.items():
                            signal.signal(signum, handler)
            except BaseException:
                if not cleanup_confirmed:
                    # Masking and restoration can also fail before the tree is drained.
                    _failed_cleanups.append((job, child, tuple(handles)))
                    handles.clear()
                raise


if __name__ == '__main__':
    descriptor = msvcrt.open_osfhandle(int(sys.argv[1]), os.O_RDONLY | os.O_BINARY)
    with os.fdopen(descriptor, 'rb') as payload:
        command = json.loads(payload.read().decode('utf-8'))
    sys.exit(subprocess.call(command, close_fds=False))
