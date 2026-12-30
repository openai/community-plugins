"""Windows process snapshots and desktop lifetime. Uses only local OS APIs."""
from __future__ import annotations

import ctypes as c
import os
from ctypes import wintypes as w

from .process_tree import ProcessInfo, SystemMemoryInfo, build_children_map, collect_subtree_postorder

APP_ID = "OpenAI.Codex_2p2nqsd0c76g0!App"
kernel = c.WinDLL("kernel32", use_last_error=True)
nt = c.WinDLL("ntdll")
kernel.OpenProcess.restype = w.HANDLE
kernel.GetTickCount64.restype = c.c_ulonglong
SIZE = c.c_size_t
TICKS = c.c_longlong


class UnicodeString(c.Structure):
    _fields_ = [("length", w.USHORT), ("capacity", w.USHORT), ("data", c.c_void_p)]

    def extract(self, buf):
        if not self.length:
            return ""
        start = c.addressof(buf)
        if not self.data or not start <= self.data <= start + c.sizeof(buf) - self.length:
            raise ValueError("Invalid process string bounds")
        return c.wstring_at(self.data, self.length // 2)


class ProcessEntry(c.Structure):
    # SYSTEM_PROCESS_INFORMATION, up to PrivatePageCount. Skip per-thread records.
    _fields_ = [
        ("next", w.DWORD), ("threads", w.DWORD), ("private_ws", TICKS),
        ("reserved", TICKS * 2), ("created", TICKS), ("user", TICKS), ("kernel", TICKS),
        ("image", UnicodeString), ("priority", w.LONG), ("pid", SIZE), ("ppid", SIZE),
        ("handles", w.DWORD), ("session", w.DWORD), ("key", SIZE), ("peak_vm", SIZE),
        ("vm", SIZE), ("faults", w.DWORD), ("peak_ws", SIZE), ("ws", SIZE),
        ("quotas", SIZE * 4), ("pagefile", SIZE), ("peak_pagefile", SIZE), ("private", SIZE),
    ]


class PerformanceInfo(c.Structure):
    _fields_ = [("cb", w.DWORD)] + [(k, SIZE) for k in (
        "committed", "limit", "peak", "total", "available", "cache",
        "kernel", "paged", "nonpaged", "page"
    )] + [("counts", w.DWORD * 3)]


def entries():
    size = 1024 * 1024
    needed = w.DWORD()
    while True:
        buf = c.create_string_buffer(size)
        status = nt.NtQuerySystemInformation(5, buf, size, c.byref(needed))
        if status == 0:
            break
        if status & 0xffffffff != 0xc0000004 or size >= 128 * 1024 * 1024:
            raise OSError("Cannot read Windows process list")
        size = max(size * 2, needed.value + 65536)
    offset = 0
    while True:
        row = ProcessEntry.from_buffer(buf, offset)
        yield row, row.image.extract(buf)
        if not row.next:
            break
        if row.next < c.sizeof(ProcessEntry) or offset + row.next >= needed.value:
            raise ValueError("Invalid process record size")
        offset += row.next


def open_process(pid, *, synchronize=False):
    rights = 0x1000 | (0x100000 if synchronize else 0)  # QUERY_LIMITED_INFORMATION, SYNCHRONIZE
    return w.HANDLE(kernel.OpenProcess(rights, False, pid))


def cpu_seconds(pids):
    readings = {}
    for pid in pids:
        handle = open_process(pid)
        if not handle:
            continue
        try:
            created, exited, cpu, user = (TICKS() for _ in range(4))
            if kernel.GetProcessTimes(handle, c.byref(created), c.byref(exited), c.byref(cpu), c.byref(user)):
                readings[pid] = (cpu.value + user.value) / 10_000_000
        finally:
            kernel.CloseHandle(handle)
    return readings


def _activity(handle, proc):
    """Check the same process instance and return its cumulative read/write counts."""
    created, ended, cpu, user = (TICKS() for _ in range(4))
    io = (c.c_ulonglong * 6)()
    if (not kernel.GetProcessTimes(handle, c.byref(created), c.byref(ended), c.byref(cpu), c.byref(user))
            or created.value / 10_000_000 - 11644473600 != proc.creation_ts
            or (cpu.value + user.value) / 10_000_000 != proc.cpu_seconds
            or ended.value or not kernel.GetProcessIoCounters(handle, c.byref(io))):
        return None
    return io[0], io[1], io[3], io[4]


def io_counts(proc):
    handle = open_process(proc.pid)
    if not handle:
        return None
    try:
        return _activity(handle, proc)
    finally:
        kernel.CloseHandle(handle)


def _ordinary_user(handle):
    """Return a copy of the user SID only for a non-elevated process."""
    adv = c.WinDLL("advapi32")
    token = w.HANDLE()
    if not adv.OpenProcessToken(handle, 8, c.byref(token)):  # TOKEN_QUERY
        return None
    try:
        size, elevated = w.DWORD(), w.DWORD()
        if (not adv.GetTokenInformation(token, 20, c.byref(elevated), 4, c.byref(size))
                or elevated.value):
            return None
        data = c.create_string_buffer(256)  # TOKEN_USER plus the variable-length SID
        if not adv.GetTokenInformation(token, 1, data, c.sizeof(data), c.byref(size)):
            return None
        sid = c.c_void_p.from_buffer(data)
        if not sid or not adv.IsValidSid(sid):
            return None
        return c.string_at(sid, adv.GetLengthSid(sid))
    finally:
        kernel.CloseHandle(token)


def terminate_verified_wave(members, parent, last_cpu):
    """Pin and validate every process before stopping any member. Never reopen a PID."""
    if not members or parent is None or parent.creation_ts <= 0:
        return None
    owner = _ordinary_user(w.HANDLE(-1))
    session = w.DWORD()
    if not owner or not kernel.ProcessIdToSessionId(os.getpid(), c.byref(session)):
        return None
    root = members[-1]
    handles = {}
    try:
        for proc in members:
            if proc.pid <= 0 or proc.pid == os.getpid() or proc.creation_ts <= 0 or proc.pid in handles:
                return None
            # QUERY_LIMITED_INFORMATION, SYNCHRONIZE and TERMINATE.
            handle = w.HANDLE(kernel.OpenProcess(0x1000 | 0x100000 | 1, False, proc.pid))
            if not handle:
                return None
            handles[proc.pid] = handle
            if _ordinary_user(handle) != owner:
                return None

        # PID reuse can also make a former child appear under a different parent.
        try:
            rows = {r.pid: (r.ppid, r.created, r.session) for r, _ in entries() if r.pid}
        except (OSError, ValueError):
            return None
        if (parent.pid not in rows or root.ppid != parent.pid or rows[parent.pid][2] != session.value
                or rows[parent.pid][1] / 10_000_000 - 11644473600 != parent.creation_ts):
            return None
        children = {}
        for pid, (ppid, _, _) in rows.items():
            children.setdefault(ppid, []).append(pid)
        if set(collect_subtree_postorder(root.pid, children)) != set(handles):
            return None
        for proc in members:
            handle = handles[proc.pid]
            created, ended, cpu, user = (TICKS() for _ in range(4))
            if (not kernel.GetProcessTimes(handle, c.byref(created), c.byref(ended), c.byref(cpu), c.byref(user))
                    or ended.value or kernel.WaitForSingleObject(handle, 0) != 258
                    or created.value / 10_000_000 - 11644473600 != proc.creation_ts
                    or rows[proc.pid] != (proc.ppid, created.value, session.value)
                    or proc.ppid not in rows or rows[proc.ppid][1] > created.value
                    or (cpu.value + user.value) / 10_000_000 != last_cpu.get(proc.pid)):
                return None

        stopped = 0
        for handle in handles.values():
            if not kernel.TerminateProcess(handle, 1) or kernel.WaitForSingleObject(handle, 1000) != 0:
                break
            stopped += 1
        return stopped
    finally:
        for handle in handles.values():
            kernel.CloseHandle(handle)


def trim_working_set(proc, observed):
    """Request a trim through the verified handle. No terminate right is requested."""
    if observed is None or proc.pid == os.getpid() or proc.creation_ts <= 0:
        return False
    own, other = w.DWORD(), w.DWORD()
    if (not kernel.ProcessIdToSessionId(os.getpid(), c.byref(own))
            or not kernel.ProcessIdToSessionId(proc.pid, c.byref(other)) or own.value != other.value):
        return False
    handle = w.HANDLE(kernel.OpenProcess(0x1000 | 0x0100, False, proc.pid))  # query + set quota
    if not handle:
        return False
    try:
        owner = _ordinary_user(w.HANDLE(-1))
        if not owner or owner != _ordinary_user(handle) or _activity(handle, proc) != observed:
            return False
        return bool(kernel.K32EmptyWorkingSet(handle))
    finally:
        kernel.CloseHandle(handle)


def split_command_line(line):
    """Apply the Windows quoting rules to the child process command line."""
    split = c.WinDLL("shell32").CommandLineToArgvW
    split.argtypes = (w.LPCWSTR, c.POINTER(c.c_int))
    split.restype = c.POINTER(w.LPWSTR)
    count = c.c_int()
    argv = split(line, c.byref(count))
    if not argv:
        return []
    try:
        return argv[:count.value]
    finally:
        kernel.LocalFree(c.cast(argv, c.c_void_p))


def command_line(handle):
    # ProcessCommandLineInformation. The API returns a counted string inside our buffer.
    size = w.DWORD()
    nt.NtQueryInformationProcess(handle, 60, None, 0, c.byref(size))
    if not c.sizeof(UnicodeString) <= size.value <= 131072:
        return ""
    buf = c.create_string_buffer(size.value)
    if nt.NtQueryInformationProcess(handle, 60, buf, size.value, None):
        return ""
    return UnicodeString.from_buffer(buf).extract(buf)


def registered_command_line(proc):
    """Read just the registered process, provided its owner and creation time still match."""
    if proc.pid <= 0 or proc.creation_ts <= 0:
        return ""
    handle = open_process(proc.pid)
    if not handle:
        return ""
    try:
        owner = _ordinary_user(w.HANDLE(-1))
        created, ended, cpu, user = (TICKS() for _ in range(4))
        if (not owner or _ordinary_user(handle) != owner
                or not kernel.GetProcessTimes(handle, c.byref(created), c.byref(ended), c.byref(cpu), c.byref(user))
                or ended.value or created.value / 10_000_000 - 11644473600 != proc.creation_ts):
            return ""
        return command_line(handle)
    finally:
        kernel.CloseHandle(handle)


def snapshot():
    stats = PerformanceInfo()
    stats.cb = c.sizeof(stats)
    if not kernel.K32GetPerformanceInfo(c.byref(stats), stats.cb):
        raise c.WinError(c.get_last_error())
    page = stats.page
    procs = {}
    for row, name in entries():
        if not row.pid:
            continue
        procs[row.pid] = ProcessInfo(
            pid=row.pid, ppid=row.ppid, name=name, command_line="",
            creation_ts=max(0, row.created / 10_000_000 - 11644473600),
            private_ws_bytes=max(0, row.private_ws), working_set_bytes=row.ws,
            commit_bytes=row.private, cpu_seconds=(row.kernel + row.user) / 10_000_000,
            handles=row.handles, threads=row.threads,
        )
    # Read arguments only for potential Codex frontends, backends and descendants.
    children = build_children_map(list(procs.values()))
    targets = set()
    for proc in procs.values():
        if proc.name.lower() in ("chatgpt.exe", "codex.exe") and proc.pid not in targets:
            targets.update(collect_subtree_postorder(proc.pid, children))
    path = c.create_unicode_buffer(32768)
    for pid in targets:
        handle = open_process(pid)
        if not handle:
            continue
        try:
            length = w.DWORD(len(path))
            if kernel.QueryFullProcessImageNameW(handle, 0, path, c.byref(length)):
                procs[pid].executable_path = path.value
            procs[pid].command_line = command_line(handle)
        finally:
            kernel.CloseHandle(handle)
    system = SystemMemoryInfo(
        total_bytes=stats.total * page, available_bytes=stats.available * page,
        used_bytes=(stats.total - stats.available) * page, committed_bytes=stats.committed * page,
        commit_limit_bytes=stats.limit * page, pool_nonpaged_bytes=stats.nonpaged * page,
        pool_paged_bytes=stats.paged * page, uptime_seconds=kernel.GetTickCount64() / 1000,
        total_process_count=len(procs),
    )
    return system, list(procs.values())


def desktop_handle():
    """Find the oldest main process of the Codex package in this login session."""
    session = w.DWORD()
    if not kernel.ProcessIdToSessionId(os.getpid(), c.byref(session)):
        raise c.WinError(c.get_last_error())
    candidates = sorted((row.created, row.pid) for row, name in entries()
                        if row.session == session.value and name.lower() in ("chatgpt.exe", "codex.exe"))
    for _, pid in candidates:
        handle = open_process(pid, synchronize=True)
        if not handle:
            continue
        app = c.create_unicode_buffer(512)
        length = w.DWORD(len(app))
        if not kernel.GetApplicationUserModelId(handle, c.byref(length), app) and app.value == APP_ID:
            args = command_line(handle)
            if args and "--type=" not in args.lower() and not exited(handle, 0):
                return pid, handle
        kernel.CloseHandle(handle)
    return None


def exited(handle, seconds):
    result = kernel.WaitForSingleObject(handle, max(0, round(seconds * 1000)))
    if result not in (0, 258):
        raise c.WinError(c.get_last_error())
    return result == 0


def notify(title, message):
    """Distinguish a shell request from a confirmed display, never assume it was read."""
    import threading
    import time

    class Icon(c.Structure):
        _fields_ = [
            ("size", w.DWORD), ("window", w.HWND), ("id", w.UINT), ("flags", w.UINT),
            ("callback", w.UINT), ("icon", w.HICON), ("tip", w.WCHAR * 128),
            ("state", w.DWORD), ("mask", w.DWORD), ("info", w.WCHAR * 256),
            ("timeout", w.UINT), ("title", w.WCHAR * 64), ("kind", w.DWORD),
            ("guid", c.c_byte * 16), ("balloon", w.HICON),
        ]

    ready = threading.Event()
    state = "failed"

    def show():
        nonlocal state
        ui = c.WinDLL("user32")
        ui.CreateWindowExW.restype = w.HWND
        ui.LoadIconW.restype = w.HICON
        ui.DefWindowProcW.restype = c.c_ssize_t
        ui.DefWindowProcW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        set_proc = ui.SetWindowLongPtrW if c.sizeof(w.HWND) == 8 else ui.SetWindowLongW
        set_proc.restype = c.c_ssize_t
        set_proc.argtypes = (w.HWND, c.c_int, c.c_void_p)
        data = Icon()
        data.size = c.sizeof(data)
        data.callback = 0x8001  # WM_APP + 1

        @c.WINFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        def callback(hwnd, event, wp, lp):
            nonlocal state
            if event == data.callback and lp & 0xffff == 0x402:  # NIN_BALLOONSHOW
                state = "shown"
                ready.set()
                return 0
            return ui.DefWindowProcW(hwnd, event, wp, lp)

        data.window = ui.CreateWindowExW(0, "STATIC", title, 0, 0, 0, 0, 0, None, None, None, None)
        shell = c.WinDLL("shell32")
        registered = False
        try:
            if not data.window or not set_proc(data.window, -4, callback):
                return
            data.id, data.flags, data.kind = 1, 0x01 | 0x02 | 0x04, 1
            data.tip = title[:127]
            data.icon = ui.LoadIconW(None, 32516)
            registered = bool(shell.Shell_NotifyIconW(0, c.byref(data)))
            if not registered:
                return
            data.flags = 0x10  # NIF_INFO
            data.title, data.info = title[:63], message[:255]
            if not shell.Shell_NotifyIconW(1, c.byref(data)):
                return
            if state != "shown":
                state = "submitted"
            msg = w.MSG()
            until = time.monotonic() + 10
            while time.monotonic() < until:
                while ui.PeekMessageW(c.byref(msg), None, 0, 0, 1):
                    ui.DispatchMessageW(c.byref(msg))
                time.sleep(0.05)
        finally:
            ready.set()
            if registered:
                shell.Shell_NotifyIconW(2, c.byref(data))
            if data.window:
                ui.DestroyWindow(w.HWND(data.window))

    threading.Thread(target=show, daemon=True).start()
    ready.wait(1.0)
    return state
