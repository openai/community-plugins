"""Lightweight background watchdog for Codex RAM Guard.

- Enforces a single-instance PID lockfile.
- Previews duplicate MCP groups. Only manual --apply sessions may stop processes.
- Monitors Electron renderer and codex app-server memory thresholds and emits non-disruptive alerts.
- Writes status JSON and rolling logs under ~/.codex/memory-guard/.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from . import DEFAULT_STATE_DIR_NAME, DISPLAY_NAME, MARKETPLACE_NAME, PLUGIN_NAME, __version__
from . import autoclean
from .desktop_entry import market_name
from .locks import try_lock
from .analyzer import analyze_codex_tree
from .process_tree import IS_WINDOWS, sample_cpu_seconds, take_snapshot
from .reaper import plan_and_reap
from .toml_edit import default_codex_dir, load_config


def default_watch_dir(state_dir: Optional[Path] = None) -> Path:
    return state_dir or (default_codex_dir() / DEFAULT_STATE_DIR_NAME)


def _pid_file(state_dir: Optional[Path] = None) -> Path:
    return default_watch_dir(state_dir) / "watch.pid"


def _status_file(state_dir: Optional[Path] = None) -> Path:
    return default_watch_dir(state_dir) / "watch-status.json"


def _log_file(state_dir: Optional[Path] = None) -> Path:
    return default_watch_dir(state_dir) / "watch.log"


def _append_log(line: str, state_dir: Optional[Path] = None, max_bytes: int = 1024 * 1024) -> None:
    lf = _log_file(state_dir)
    lf.parent.mkdir(parents=True, exist_ok=True)
    if lf.exists() and lf.stat().st_size > max_bytes:
        try:
            old = lf.with_suffix(".log.1")
            if old.exists():
                old.unlink()
            lf.rename(old)
        except OSError:
            pass
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(lf, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {line}\n")


def _send_windows_balloon(title: str, message: str) -> str:
    if not IS_WINDOWS:
        return "unsupported"
    from .windows import notify
    return notify(title, message)


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    return pid in sample_cpu_seconds([pid])


def _watch_lock(directory: Path):
    return try_lock(directory / "watch.lock")


def _runtime_id(root: Path) -> str:
    # Identify the installation without storing a private filesystem path.
    return hashlib.sha256(os.fsencode(os.path.normcase(str(root.resolve())))).hexdigest()


def _monitor_exited(pid: int) -> bool:
    if IS_WINDOWS:
        from .windows import exited, kernel, open_process
        handle = open_process(pid, synchronize=True)
        if not handle:
            import ctypes
            return ctypes.get_last_error() == 87  # ERROR_INVALID_PARAMETER: PID no longer exists
        try:
            return exited(handle, 0)
        finally:
            kernel.CloseHandle(handle)
    # A child can remain a zombie until its parent waits for it.
    result = subprocess.run(["ps", "-p", str(pid), "-o", "stat="], capture_output=True, timeout=2)
    return (result.returncode == 1 and not result.stderr.strip()) or (
        result.returncode == 0 and result.stdout.strip().startswith(b"Z"))


@contextmanager
def pause_for_uninstall(directory: Path, roots):
    """Only signal the watcher belonging to a runtime about to be removed."""
    if not directory.exists():
        yield
        return
    pf = _pid_file(directory)
    with _watch_lock(directory) as acquired:
        if acquired:
            yield
            return
    try:
        pid = int(pf.read_text(encoding="utf-8"))
        owner = pf.with_suffix(".owner").read_text(encoding="ascii")
        owner_pid, runtime = owner.split()
        if pid < 1 or int(owner_pid) != pid or len(runtime) != 64 or not bytes.fromhex(runtime):
            raise ValueError
    except (OSError, ValueError) as exc:
        raise RuntimeError("Cannot identify the active monitor. Run 'watch stop' before uninstalling.") from exc
    if runtime not in {_runtime_id(root) for root in roots}:
        yield
        return

    # A later watcher could take the same state lock. Never send it a generic stop.
    request = directory / f"watch.{pid}.{runtime}.stop"
    request.touch()
    try:
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            with _watch_lock(directory) as acquired:
                if acquired and not pf.exists() and _monitor_exited(pid):
                    yield
                    return
            time.sleep(0.05)
        raise RuntimeError("The monitor has not exited. Stop it before retrying uninstall.")
    finally:
        request.unlink(missing_ok=True)


def _enabled() -> bool:
    root = Path(__file__).resolve().parents[2]
    market = market_name(root, default_codex_dir()) or MARKETPLACE_NAME
    plugin = load_config().get("plugins", {}).get(f"{PLUGIN_NAME}@{market}", {})
    return isinstance(plugin, dict) and plugin.get("enabled") is True


def watch_desktop(state_dir=None, *, notify=True):
    """Bind to the desktop main process. Never bind to the CLI or a renderer."""
    if not IS_WINDOWS:
        raise RuntimeError("Desktop activation requires Windows")
    # Manual invocations can place watch options before the desktop subcommand.
    import ctypes
    if ctypes.windll.shell32.IsUserAnAdmin():
        raise SystemExit("Desktop monitoring requires a non-elevated process.")
    from .windows import desktop_handle, kernel
    if not _enabled():
        return 0
    # The activation event can arrive while the application is still initializing.
    for _ in range(20):
        owner = desktop_handle()
        if owner:
            try:
                return run_watch_loop(state_dir=state_dir, desktop=owner, notify=notify)
            finally:
                kernel.CloseHandle(owner[1])
        time.sleep(0.25)
    return 0


def run_watch_cycle(
    *,
    state_dir: Optional[Path] = None,
    keep_latest: int = 1,
    min_age_sec: float = 600.0,
    auto_reap: bool = False,
    renderer_warn_mb: float = 1536.0,
    app_server_warn_mb: float = 768.0,
    tree_warn_mb: float = 4096.0,
    notify: bool = False,
    last_notify_ts: float = 0.0,
    notify_cooldown_sec: float = 7200.0,
    desktop_pid: Optional[int] = None,
    cleaner=None,
    allowed=None,
    alerts=None,
) -> Dict[str, Any]:
    """Execute one watchdog inspection and optional safe reap cycle."""
    cfg = load_config()
    configured_mcp = cfg.get("mcp_servers") if isinstance(cfg.get("mcp_servers"), dict) else None
    sys_info, procs = take_snapshot()
    audit = analyze_codex_tree(
        sys_info,
        procs,
        configured_servers=configured_mcp,
        renderer_warn_mb=renderer_warn_mb,
        app_server_warn_mb=app_server_warn_mb,
        tree_warn_mb=tree_warn_mb,
    )
    if desktop_pid is not None:
        auto_reap = False
    reap_res = plan_and_reap(
        audit,
        apply=auto_reap,
        keep_latest=keep_latest,
        min_age_sec=min_age_sec,
        cpu_sample_sec=1.5 if auto_reap else 0.0,
    )

    cleanup = {"enabled": False, "state": "off", "trimmed_processes": 0}
    if desktop_pid and cleaner and allowed and allowed():
        cleanup = cleaner.cycle(audit, configured_mcp or {}, desktop_pid, allowed=allowed)
    now = time.time()
    stamp = datetime.now().isoformat(timespec="seconds")
    if cleanup["trimmed_processes"]:
        cleaner.last_cleanup = dict(cleanup, timestamp=stamp)
    alerts = alerts if alerts is not None else {}
    duplicates = sum(max(0, len(g) - 1) for g in audit.waves_by_key().values())
    heavy = [w for w in audit.warnings if "Electron renderer" in w or "codex app-server" in w]
    category, message = None, None
    if cleanup["trimmed_processes"]:
        category = "cleanup"
        delta = cleanup.get("reduction_mib")
        result = f"Private working set fell by {delta:.1f} MiB." if delta and delta > 0 else "See watch status for measurements."
        message = f"Auto Clean trimmed {cleanup['trimmed_processes']} idle processes. {result} No tools closed."
    elif cleanup.get("failed_requests"):
        category, message = "error", "Auto Clean could not trim eligible processes. Check watch status."
    elif duplicates and autoclean.under_pressure(sys_info):
        category = "pressure"
        action = "Auto Clean is checking for idle tools." if cleanup["enabled"] else "Check watch status before enabling Auto Clean."
        if cleanup["enabled"] and cleanup.get("candidates") == 0:
            action = "No groups passed initial checks. See watch status."
        message = f"{sys_info.available_bytes / 2**30:.1f} GiB RAM available. {duplicates} older MCP groups. {action}"
    elif heavy:
        category, message = "memory", heavy[0]
    delivery = "none"
    if message and notify:
        if now - alerts.get(category, last_notify_ts) >= notify_cooldown_sec:
            delivery = _send_windows_balloon(DISPLAY_NAME, message)
            if delivery in ("shown", "submitted"):
                alerts[category] = now
            alerts["last"] = dict(timestamp=stamp, message=message, delivery=delivery)
            _append_log(f"Notification ({delivery}): {message}", state_dir)
        else:
            delivery = "cooldown"

    summary = {
        "timestamp": stamp,
        "version": __version__,
        "desktop_pid": desktop_pid,
        "auto_reap": auto_reap,
        "pid": os.getpid(),
        "system": sys_info.to_dict(),
        "codex_tree_gb": round(audit.total_private_ws_bytes / (1024 ** 3), 2),
        "codex_process_count": len(audit.tree_processes),
        "reap": reap_res.to_dict()["summary"],
        "auto_clean": cleanup,
        "last_cleanup": getattr(cleaner, "last_cleanup", None),
        "warnings": audit.warnings,
        "notified": delivery in ("shown", "submitted"),
        "notification": delivery,
        "last_alert": alerts.get("last"),
    }

    sf = _status_file(state_dir)
    sf.parent.mkdir(parents=True, exist_ok=True)
    tmp = sf.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(sf)

    if reap_res.total_processes_stopped > 0:
        _append_log(
            f"Reaped {reap_res.total_processes_stopped} stale MCP proc(s), est. freed {reap_res.estimated_freed_private_ws_mb} MB Private WS / {reap_res.estimated_freed_commit_mb} MB Commit.",
            state_dir=state_dir,
        )
    elif cleanup["trimmed_processes"]:
        _append_log(f"Auto Clean: {cleanup['trimmed_processes']} processes, "
                    f"private working set reduction {cleanup.get('reduction_mib', 'unknown')} MiB, "
                    f"system available change {cleanup['available_delta_mib']} MiB.", state_dir)
    elif heavy:
        _append_log("Warning: " + " | ".join(heavy), state_dir=state_dir)
    return summary


def run_watch_loop(
    *,
    state_dir: Optional[Path] = None,
    interval_sec: float = 180.0,
    keep_latest: int = 1,
    min_age_sec: float = 600.0,
    auto_reap: bool = False,
    renderer_warn_mb: float = 1536.0,
    app_server_warn_mb: float = 768.0,
    tree_warn_mb: float = 4096.0,
    notify: bool = True,
    desktop=None,
) -> int:
    """Wake on desktop exit even when the next measurement is minutes away."""
    pf = _pid_file(state_dir)
    pf.parent.mkdir(parents=True, exist_ok=True)
    stop = pf.with_suffix(".stop")
    if desktop:
        from .windows import exited
        auto_reap = False
    owner = desktop[0] if desktop else None
    with _watch_lock(pf.parent) as acquired:
        if not acquired:
            return 0
        stop.unlink(missing_ok=True)
        runtime = _runtime_id(Path(__file__).resolve().parents[2])
        request = pf.parent / f"watch.{os.getpid()}.{runtime}.stop"
        request.unlink(missing_ok=True)
        identity = pf.with_suffix(".owner")
        identity.write_text(f"{os.getpid()} {runtime}", encoding="ascii")
        pf.write_text(str(os.getpid()), encoding="utf-8")
        cleaner = None
        alerts = {}

        def stopping():
            return stop.exists() or request.exists()

        def allowed():
            return (bool(desktop) and not stopping() and not exited(desktop[1], 0)
                    and _enabled() and autoclean.setting(pf.parent))

        try:
            _append_log(f"Watchdog started (PID={os.getpid()}, desktop={owner}, interval={interval_sec}s, auto_reap={auto_reap}).", state_dir)
            while not stopping():
                if desktop and (exited(desktop[1], 0) or not _enabled()):
                    break
                try:
                    if allowed():
                        if cleaner is None:
                            cleaner = autoclean.AutoClean()
                    else:
                        cleaner = None
                    run_watch_cycle(
                        state_dir=state_dir, keep_latest=keep_latest, min_age_sec=min_age_sec,
                        auto_reap=auto_reap, renderer_warn_mb=renderer_warn_mb,
                        app_server_warn_mb=app_server_warn_mb, tree_warn_mb=tree_warn_mb,
                        notify=notify, desktop_pid=owner, cleaner=cleaner, allowed=allowed, alerts=alerts,
                    )
                except Exception as exc:
                    _append_log(f"Cycle error: {type(exc).__name__}", state_dir)
                due = time.monotonic() + max(15.0, float(interval_sec))
                while not stopping() and time.monotonic() < due:
                    wait = max(0.0, min(1.0, due - time.monotonic()))
                    if desktop:
                        if exited(desktop[1], wait):
                            _append_log(f"Desktop exited (PID={owner}).", state_dir)
                            return 0
                    else:
                        time.sleep(wait)
        except KeyboardInterrupt:
            pass
        finally:
            pf.unlink(missing_ok=True)
            identity.unlink(missing_ok=True)
            stop.unlink(missing_ok=True)
            _append_log("Watchdog stopped.", state_dir)
    return 0


def start_watch_background(
    script_path: Path,
    *,
    state_dir: Optional[Path] = None,
    interval_sec: int = 180,
    min_age_sec: int = 600,
    keep_latest: int = 1,
    notify: bool = True,
    auto_reap: bool = False,
) -> dict:
    """Spawn the watchdog daemon detached (using pythonw.exe on Windows)."""
    st = watch_status(state_dir)
    if st.get("running"):
        return {"started": False, "already_running": True, "pid": st.get("pid")}

    py_exe = sys.executable
    if IS_WINDOWS and py_exe.lower().endswith("python.exe"):
        pyw = py_exe[:-10] + "pythonw.exe"
        if os.path.exists(pyw):
            py_exe = pyw

    cmd = [
        py_exe,
        str(script_path.resolve()),
        "watch",
        "run",
        "--interval",
        str(interval_sec),
        "--min-age",
        str(min_age_sec),
        "--keep-latest",
        str(keep_latest),
    ]
    if not notify:
        cmd.append("--no-notify")
    if auto_reap:
        cmd.append("--apply")
    if state_dir is not None:
        cmd.extend(["--state-dir", str(state_dir.resolve())])

    kwargs: Dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if IS_WINDOWS:
        kwargs["creationflags"] = (
            getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        )
    else:
        kwargs["start_new_session"] = True

    proc = subprocess.Popen(cmd, **kwargs)
    time.sleep(0.5)
    return {"started": True, "pid": proc.pid, "log_file": str(_log_file(state_dir))}


def stop_watch_background(state_dir: Optional[Path] = None) -> dict:
    pf = _pid_file(state_dir)
    if not pf.exists():
        return {"stopped": False, "reason": "not running"}
    try:
        pid = int(pf.read_text(encoding="utf-8").strip())
    except Exception:
        pf.unlink(missing_ok=True)
        return {"stopped": False, "reason": "invalid pid file"}
    # A stale PID can belong to another program. Only signal our locked watcher.
    with _watch_lock(pf.parent) as acquired:
        if acquired:
            pf.unlink(missing_ok=True)
            return {"stopped": False, "reason": "not running"}
    pf.with_suffix(".stop").touch()
    for _ in range(50):
        if not pf.exists() or not _is_pid_running(pid):
            return {"stopped": True, "pid": pid}
        time.sleep(0.1)
    return {"stopped": False, "pid": pid, "reason": "stop pending"}


def watch_status(state_dir: Optional[Path] = None) -> dict:
    pf = _pid_file(state_dir)
    running = False
    pid: Optional[int] = None
    if pf.exists():
        try:
            pid = int(pf.read_text(encoding="utf-8").strip())
            with _watch_lock(pf.parent) as acquired:
                running = not acquired and _is_pid_running(pid)
        except Exception:
            running = False
    last_status = None
    sf = _status_file(state_dir)
    if sf.exists():
        try:
            last_status = json.loads(sf.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "running": running,
        "pid": pid if running else None,
        "status_file": str(sf),
        "log_file": str(_log_file(state_dir)),
        "last_cycle": last_status,
    }
