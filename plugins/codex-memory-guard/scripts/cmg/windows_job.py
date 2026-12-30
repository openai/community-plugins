"""Launch a Windows stdio backend and its children in one private job."""

from __future__ import annotations

import ctypes as c
from ctypes import wintypes as w
from contextlib import ExitStack
import msvcrt
import os
import subprocess
import time

from .windows import exited, open_process

kernel = c.WinDLL("kernel32", use_last_error=True)
kernel.CreateJobObjectW.restype = w.HANDLE
SIZE = c.c_size_t


class _Limits(c.Structure):
    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, including IO_COUNTERS.
    _fields_ = [
        ("times", c.c_longlong * 2), ("flags", w.DWORD), ("ws", SIZE * 2),
        ("active_limit", w.DWORD), ("affinity", SIZE), ("priority", w.DWORD),
        ("scheduling", w.DWORD), ("io", c.c_ulonglong * 6), ("memory", SIZE * 4),
    ]


class _StartupInfo(c.Structure):
    # STARTUPINFOEXW
    _fields_ = [
        ("cb", w.DWORD), ("reserved", w.LPWSTR), ("desktop", w.LPWSTR),
        ("title", w.LPWSTR), ("geometry", w.DWORD * 7), ("flags", w.DWORD),
        ("show", w.WORD), ("reserved_size", w.WORD), ("reserved_data", c.c_void_p),
        ("stdin", w.HANDLE), ("stdout", w.HANDLE), ("stderr", w.HANDLE),
        ("attributes", c.c_void_p),
    ]


class _ProcessInfo(c.Structure):
    _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


def _checked(result):
    if not result:
        raise c.WinError(c.get_last_error())
    return result


def _pipe(reader, writer):
    rd, wr = os.pipe()
    return reader.enter_context(os.fdopen(rd, "rb")), writer.enter_context(os.fdopen(wr, "wb"))


def _job_pids(job):
    # JOBOBJECT_BASIC_PROCESS_ID_LIST starts with two DWORD counts.
    for power in range(4, 20):
        capacity = 1 << power
        offset = 2 * c.sizeof(w.DWORD)
        buf = c.create_string_buffer(offset + capacity * c.sizeof(SIZE))
        if not kernel.QueryInformationJobObject(job, 3, buf, c.sizeof(buf), None):
            if c.get_last_error() == 234:  # ERROR_MORE_DATA
                continue
            raise c.WinError(c.get_last_error())
        assigned, count = (w.DWORD * 2).from_buffer(buf)
        if count == assigned:
            return tuple((SIZE * count).from_buffer(buf, offset))
    raise RuntimeError("Could not enumerate the backend's Windows job")


def _child_handles(job, leader, stack):
    # Retain waitable handles before closing the job. Its process count
    # can drop to zero before the last descendant has finished exiting.
    for pid in _job_pids(job):
        if pid == leader:
            continue
        handle = open_process(pid, synchronize=True)
        if not handle:
            if c.get_last_error() == 87:  # Already gone.
                continue
            raise c.WinError(c.get_last_error())
        stack.callback(kernel.CloseHandle, handle)
        member = w.BOOL()
        _checked(kernel.IsProcessInJob(handle, job, c.byref(member)))
        if member.value:
            yield handle


class JobProcess:
    """Bind the job at process creation, before a wrapper can spawn grandchildren."""

    def __init__(self, argv, env, cwd):
        cmd = subprocess.list2cmdline(argv)
        if ("\0" in cmd or "\0" in (cwd or "") or
                any("=" in k or "\0" in k + v for k, v in env.items())):
            raise ValueError("Invalid launch parameters")
        block = "".join(f"{k}={v}\0" for k, v in sorted(env.items(), key=lambda kv: kv[0].upper()))
        with ExitStack() as owned, ExitStack() as setup:
            job = w.HANDLE(_checked(kernel.CreateJobObjectW(None, None)))
            owned.callback(kernel.CloseHandle, job)
            limits = _Limits()
            limits.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            _checked(kernel.SetInformationJobObject(job, 9, c.byref(limits), c.sizeof(limits)))

            child_in, self.stdin = _pipe(setup, owned)
            self.stdout, child_out = _pipe(owned, setup)
            child_err = setup.enter_context(open(os.devnull, "wb"))
            streams = (child_in, child_out, child_err)
            handles = (w.HANDLE * 3)(*(msvcrt.get_osfhandle(s.fileno()) for s in streams))
            for h in handles:
                os.set_handle_inheritable(h, True)
                setup.callback(os.set_handle_inheritable, h, False)

            size = SIZE()
            kernel.InitializeProcThreadAttributeList(None, 2, 0, c.byref(size))
            attrs = c.create_string_buffer(size.value)
            _checked(kernel.InitializeProcThreadAttributeList(attrs, 2, 0, c.byref(size)))
            setup.callback(kernel.DeleteProcThreadAttributeList, attrs)
            for attr, value in ((0x20002, handles), (0x2000D, job)):  # HANDLE_LIST, JOB_LIST
                _checked(kernel.UpdateProcThreadAttribute(attrs, 0, attr, c.byref(value),
                                                          SIZE(c.sizeof(value)), None, None))
            si, pi = _StartupInfo(), _ProcessInfo()
            si.cb = c.sizeof(si)
            si.flags = 0x100  # STARTF_USESTDHANDLES
            si.stdin, si.stdout, si.stderr = handles
            si.attributes = c.addressof(attrs)
            flags = subprocess.CREATE_NO_WINDOW | 0x80000 | 0x400  # extended startup, Unicode env
            _checked(kernel.CreateProcessW(None, c.create_unicode_buffer(cmd), None, None, True, flags,
                                           c.create_unicode_buffer(block), cwd, c.byref(si), c.byref(pi)))
            kernel.CloseHandle(w.HANDLE(pi.thread))
            self.pid, self._process = pi.pid, w.HANDLE(pi.process)
            self._job = job
            self._returncode = None
            owned.pop_all()  # stdin, stdout and the job now belong to the backend

    def poll(self):
        if self._process and kernel.WaitForSingleObject(self._process, 0) == 0:
            status = w.DWORD()
            _checked(kernel.GetExitCodeProcess(self._process, c.byref(status)))
            self._returncode = status.value
        return self._returncode

    def stop_tree(self):
        if not self._job:
            return
        with ExitStack() as stack:
            stack.callback(kernel.CloseHandle, self._process)
            try:
                try:
                    children = list(_child_handles(self._job, self.pid, stack))
                finally:
                    # Only closing this private job requests termination. The
                    # handles above are for membership checks and waiting only.
                    _checked(kernel.CloseHandle(self._job))
                    self._job = None
                deadline = time.monotonic() + 2.0
                for process in (self._process, *children):
                    if not exited(process, max(0.0, deadline - time.monotonic())):
                        raise TimeoutError("Backend did not exit its Windows job")
                self.poll()
            finally:
                self._process = None
