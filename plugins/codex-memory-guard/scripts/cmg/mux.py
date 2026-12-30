"""Local singleton MCP JSON-RPC 2.0 multiplexer (pure Python 3 stdlib).

Eliminates duplicate stdio MCP server processes spawned by Codex across sessions/threads:
- `mux daemon`: hosts ONE shared backend subprocess per MCP server on localhost (127.0.0.1) with token auth.
  - Caches the backend's `initialize` response so subsequent Codex threads attach instantly without re-initializing.
  - Remaps JSON-RPC request IDs cleanly per client so concurrent threads never collide.
  - Automatically terminates idle backends after `idle_timeout` seconds with zero attached clients.
- `mux attach <server>`: ultra-light stdio bridge invoked by Codex; auto-starts daemon if needed and exits on stdin EOF.
- `mux enable/disable <server...>`: surgically rewrites ~/.codex/config.toml (with backup + reversible registry).
"""

from __future__ import annotations

import hashlib
import itertools
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections import deque
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import DEFAULT_STATE_DIR_NAME, desktop_entry
from .doctor import npx_needs_bins, parse_npx_package_and_extra_args, requires_original_npx, resolve_npm_bin_entrypoint
from .locks import try_lock
from .process_tree import IS_WINDOWS
from .toml_edit import default_codex_dir, default_config_path, load_config, upsert_section_keys, write_config_safely


# MCP backends get a small OS launch environment, never a copy of the
# first client's application environment. Add only the target's declared env.
_BASE_ENV_KEYS = frozenset({
    "HOME", "PATH", "USER", "LOGNAME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR",
    "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "USERPROFILE",
    "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA",
    "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "TEMP", "TMP", "OS",
    "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS",
})


def _env_key(name):
    return str(name).upper() if IS_WINDOWS else str(name)


def _base_environment(exclude=()):
    keys = _BASE_ENV_KEYS.difference(_env_key(k) for k in exclude)
    return {key: os.environ[key] for key in keys
            if key in os.environ and not os.environ[key].startswith("()")}


def _server_settings(name, spec):
    if "config_path" not in spec:
        return spec
    servers = load_config(Path(spec["config_path"])).get("mcp_servers", {})
    settings = servers.get(name)
    if not isinstance(settings, dict):
        raise RuntimeError("The selected server is missing from the local configuration.")
    return settings


def _launch_identity(settings):
    # Compare the selected launch settings in memory. Neither the key nor
    # environment values belong in the registry or a status response.
    fields = {k: settings.get(k) for k in ("cwd", "env", "enabled", "env_vars", "command", "args")}
    data = json.dumps(fields, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def default_mux_dir(state_dir: Optional[Path] = None) -> Path:
    base = state_dir or (default_codex_dir() / DEFAULT_STATE_DIR_NAME)
    return base / "mux"


def registry_path(state_dir: Optional[Path] = None) -> Path:
    return default_mux_dir(state_dir) / "registry.json"


def daemon_info_path(state_dir: Optional[Path] = None) -> Path:
    return default_mux_dir(state_dir) / "daemon.json"


def load_registry(state_dir: Optional[Path] = None) -> Dict[str, dict]:
    p = registry_path(state_dir)
    if p.is_symlink():
        raise RuntimeError("Refusing to edit a linked shared server registry.")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        raise RuntimeError("Cannot read the existing shared server registry. Check access and JSON.") from exc
    if not isinstance(data, dict) or any(
        not isinstance(spec, dict) or not isinstance(spec.get("command"), str)
        or not spec["command"] or not isinstance(spec.get("args", []), list)
        for spec in data.values()
    ):
        raise RuntimeError("Invalid shared server registry. Restore a valid copy before changing mappings.")
    return data


def save_registry(data: Dict[str, dict], state_dir: Optional[Path] = None) -> None:
    _write_private_json(registry_path(state_dir), data)


def load_daemon_info(state_dir: Optional[Path] = None) -> Optional[dict]:
    p = daemon_info_path(state_dir)
    if not p.exists():
        return None
    try:
        info = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(info, dict) and info.get("host") == "127.0.0.1":
            return info
        return None
    except Exception:
        return None


def _write_private_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".cmg-tmp-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(payload, out, ensure_ascii=False)
        os.replace(tmp_name, path)
    finally:
        Path(tmp_name).unlink(missing_ok=True)


def _is_daemon_alive(info: Optional[dict]) -> bool:
    if not info:
        return False
    host = info.get("host", "127.0.0.1")
    port = int(info.get("port", 0))
    token = str(info.get("token", ""))
    if port <= 0 or not token:
        return False
    try:
        with socket.create_connection((host, port), timeout=1.5) as sock:
            sock.settimeout(2.0)
            req = json.dumps({"type": "ping", "token": token}) + "\n"
            sock.sendall(req.encode("utf-8"))
            line = sock.makefile("r", encoding="utf-8").readline()
            resp = json.loads(line)
            return bool(resp.get("ok"))
    except Exception:
        return False


def _send_control_command(cmd_type: str, state_dir: Optional[Path] = None, extra: Optional[dict] = None,
                          *, info: Optional[dict] = None) -> Optional[dict]:
    if info is None:
        info = load_daemon_info(state_dir)
    if not info:
        return None
    host = info.get("host", "127.0.0.1")
    port = int(info.get("port", 0))
    token = str(info.get("token", ""))
    payload = {"type": cmd_type, "token": token}
    if extra:
        payload.update(extra)
    try:
        with socket.create_connection((host, port), timeout=2.0) as sock:
            sock.settimeout(5.0)
            sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))
            line = sock.makefile("r", encoding="utf-8").readline()
            return json.loads(line) if line else None
    except Exception:
        return None


def audit_backend_pids(processes, state_dir=None):
    """Only count live workers confirmed by the local daemon and the OS snapshot."""
    info = load_daemon_info(state_dir)
    if not info or type(info.get("pid")) is not int or not info.get("token"):
        return set()
    index = {p.pid: p for p in processes}
    daemon = index.get(info["pid"])
    if not daemon:
        return set()
    if type(info.get("port")) is not int or not 0 < info["port"] < 65536:
        return set()
    command = daemon.command_line
    if IS_WINDOWS and not command:
        # Standalone launchers need not be descendants of a running Codex app.
        # Do not expand general collection to other Python processes.
        from .windows import registered_command_line
        started = info.get("started_ts")
        if (type(started) not in (int, float) or not 0 < daemon.creation_ts <= started
                or not daemon.name.lower().startswith("python")):
            return set()
        command = registered_command_line(daemon)
    if "codex_memory_guard.py" not in command or "daemon" not in command.split():
        return set()
    result = _send_control_command("status", state_dir, info=info)
    if (not isinstance(result, dict) or result.get("ok") is not True or result.get("pid") != daemon.pid
            or not isinstance(result.get("backends"), list)):
        return set()
    verified = set()
    for row in result["backends"]:
        if not isinstance(row, dict) or row.get("running") is not True or type(row.get("pid")) is not int:
            continue
        worker = index.get(row["pid"])
        if worker and worker.ppid == daemon.pid and worker.creation_ts >= daemon.creation_ts > 0:
            verified.add(worker.pid)
    return verified


class _WriteBuffer:
    """One ordered stream. Producers never wait for a child or a client to read."""

    def __init__(self):
        self._ready = threading.Condition()
        self._frames = deque()
        self._bytes = 0
        self.closed = False

    def offer(self, msg):
        raw = (json.dumps(msg, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
        with self._ready:
            # Permit a single large frame but bound the backlog of a stalled peer.
            # Reserve response capacity so outstanding server requests can
            # complete even after ordinary producers have filled the queue.
            reply = "id" in msg and ("result" in msg or "error" in msg)
            control = reply or msg.get("method") in ("notifications/cancelled", "notifications/initialized")
            limit = 136 if control else 128
            byte_limit = (9 if control else 8) * 1024 ** 2
            if self.closed or (self._frames and
                               (len(self._frames) >= limit or self._bytes + len(raw) > byte_limit)):
                return False
            self._frames.append(raw)
            self._bytes += len(raw)
            self._ready.notify()
            return True

    def take(self):
        with self._ready:
            self._ready.wait_for(lambda: self._frames or self.closed)
            if not self._frames:
                return None
            raw = self._frames.popleft()
            self._bytes -= len(raw)
            return raw

    def close(self, *, drain=False):
        with self._ready:
            self.closed = True
            if not drain:
                self._frames.clear()
                self._bytes = 0
            self._ready.notify_all()


class _ClientSession:
    def __init__(self, client_id: int, sock: socket.socket):
        self.client_id = client_id
        self.sock = sock
        self._outbox = _WriteBuffer()
        self._sender = threading.Thread(target=self._send_loop, name="mux-client-write", daemon=True)
        self._sender.start()

    def _send_loop(self):
        try:
            while (raw := self._outbox.take()) is not None:
                self.sock.sendall(raw)
        except OSError:
            self.close(drain=False)

    def send_json(self, msg: dict) -> bool:
        if self._outbox.offer(msg):
            return True
        if not self._outbox.closed:
            self.close(drain=False)
        return False

    def close(self, *, drain=True) -> None:
        self._outbox.close(drain=drain)
        if drain and threading.current_thread() is not self._sender:
            self._sender.join(timeout=0.15)
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()


class _PosixBackend(subprocess.Popen):
    """A private session keeps a wrapper's children in the same owned process group."""

    def __init__(self, argv, env, cwd):
        super().__init__(argv, env=env, cwd=cwd, start_new_session=True,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def _detached_pipe_children(self, handles):
        """Pin Linux descendants outside the group that still own our output pipe."""
        import signal

        if not (sys.platform.startswith("linux") and hasattr(os, "pidfd_open")
                and hasattr(signal, "pidfd_send_signal")) or self.poll() is not None:
            return []
        try:
            pipe = os.fstat(self.stdout.fileno())
        except (OSError, ValueError):
            return []
        result, seen, pending = [], {self.pid}, [self.pid]
        while pending:
            parent = pending.pop()
            try:
                tasks = list(Path(f"/proc/{parent}/task").iterdir())
            except OSError:
                continue
            for task in tasks:
                try:
                    children = (task / "children").read_text(encoding="ascii").split()
                except OSError:
                    continue
                for value in children:
                    pid = int(value)
                    if pid in seen:
                        continue
                    seen.add(pid)
                    proc = Path(f"/proc/{pid}")
                    try:
                        # Check parentage after opening the handle. A recycled
                        # PID cannot redirect a signal sent through the pidfd.
                        fd = os.pidfd_open(pid)
                        handles.callback(os.close, fd)
                        stat = (proc / "stat").read_bytes().rpartition(b")")[-1].split()
                        if len(stat) < 3 or int(stat[1]) != parent or proc.stat().st_uid != os.geteuid():
                            continue
                        pending.append(pid)
                        if int(stat[2]) != self.pid and os.path.samestat(pipe, (proc / "fd/1").stat()):
                            result.append(fd)
                    except (OSError, ValueError):
                        continue  # Exited, inaccessible or unverified.
        return result

    def stop_tree(self):
        import select
        import signal

        with ExitStack() as handles:
            detached = self._detached_pipe_children(handles)
            # Only the private group and verified pipe owners can be signalled.
            group_alive = True
            for sig in (signal.SIGTERM, signal.SIGKILL):
                if group_alive:
                    try:
                        os.killpg(self.pid, sig)
                    except ProcessLookupError:
                        group_alive = False
                for fd in detached:
                    try:
                        signal.pidfd_send_signal(fd, sig)
                    except ProcessLookupError:
                        pass
                if sig == signal.SIGKILL:
                    break
                until = time.monotonic() + 0.4
                while time.monotonic() < until:
                    self.poll()
                    if group_alive:
                        try:
                            os.killpg(self.pid, 0)
                        except ProcessLookupError:
                            group_alive = False
                    if not group_alive and not detached:
                        break
                    time.sleep(0.02)
            self.wait(timeout=2)
            if detached:
                poller = select.poll()
                for fd in detached:
                    poller.register(fd, select.POLLIN)
                deadline = time.monotonic() + 2
                remaining = set(detached)
                while remaining:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("A shared worker still owns the output pipe.")
                    for fd, _ in poller.poll(50):
                        poller.unregister(fd)
                        remaining.remove(fd)


@dataclass
class _SubscriptionChange:
    uri: str
    adding: bool
    origin: Optional[Tuple[int, Any]]
    waiters: List[Tuple[int, Any]]
    cleanup: bool = False

    def forget(self, client_id, request_id=None):
        # A shared request can outlive its initiating client. A later waiter
        # can receive the final result but cannot inherit a private prompt.
        def matches(pair):
            return pair[0] == client_id and (request_id is None or pair[1] == request_id)

        if self.origin is not None and matches(self.origin):
            self.origin = None
        self.waiters[:] = [pair for pair in self.waiters if not matches(pair)]


class SharedMcpBackend:
    """Hosts ONE stdio MCP child process and multiplexes JSON-RPC 2.0 across multiple clients."""

    def __init__(self, server_name: str, spec: dict, idle_timeout_sec: float = 600.0):
        self.server_name = server_name
        self.spec = spec
        self.idle_timeout_sec = idle_timeout_sec
        self._lock = threading.RLock()
        self._proc: Optional[subprocess.Popen] = None
        self._reader_thread: Optional[threading.Thread] = None
        self._outbox: Optional[_WriteBuffer] = None
        self._writer_thread: Optional[threading.Thread] = None
        self._clients: Dict[int, _ClientSession] = {}
        self._retired = False
        self._roots_owner: Optional[int] = None
        self._id_counter = itertools.count(1)
        # mux_id -> (client_id, original_id, is_initialize)
        self._pending: Dict[int, Tuple[int, Any, bool]] = {}
        # callback_id -> (client_id, server request id, method)
        self._callbacks: Dict[str, Tuple[int, Any, str]] = {}
        self._subscriptions: Dict[str, set[int]] = {}
        self._subscription_changes: Dict[int, _SubscriptionChange] = {}
        self._cancelled: Dict[int, int] = {}
        self._initializers: Dict[int, dict] = {}
        self._deferred: Optional[Tuple[int, Optional[dict]]] = None
        self._progress: Dict[int, Tuple[int, Any]] = {}
        self._cached_init_result: Optional[dict] = None
        self._init_features = None
        self._init_in_flight: bool = False
        self._waiting_init_clients: List[Tuple[int, Any]] = []
        self._initialized_notified: bool = False
        # Only client traffic and membership changes count. A server can log
        # or ping indefinitely after its last client has left.
        self._last_activity_ts = time.monotonic()

    def _build_launch_command(self, *, unwrap_npx=True) -> Tuple[List[str], Dict[str, str], Optional[str]]:
        cmd = str(self.spec.get("command") or "")
        args = [str(a) for a in (self.spec.get("args") or [])]
        settings = _server_settings(self.server_name, self.spec)
        identity = self.spec.get("_launch_identity")
        if identity is not None and identity != _launch_identity(settings):
            raise RuntimeError("The launch settings changed during attachment. Reconnect to the tool.")
        if settings.get("env_vars"):
            raise RuntimeError("Servers forwarding private environment variables require direct launch.")
        if settings.get("enabled") is False:
            raise RuntimeError("The selected server is disabled.")
        cwd = settings.get("cwd") or None
        # Codex already applied a relative cwd when it launched the bridge.
        if self.spec.get("client_cwd") and (not cwd or not os.path.isabs(cwd)):
            cwd = self.spec["client_cwd"]
        # The first bridge may have launched the daemon without its overridden
        # OS settings. A later bridge has its own baseline, including absences.
        client_base = self.spec.get("_client_base")
        env = dict(client_base) if client_base is not None else _base_environment()
        extra_env = settings.get("env") or {}
        scoped_path = self.spec.get("client_path") is not None
        if scoped_path:
            env["PATH"] = self.spec["client_path"]
        if isinstance(extra_env, dict):
            for k, v in extra_env.items():
                key = _env_key(k)
                env[key] = str(v)
                scoped_path |= key == "PATH"

        # Auto-unwrap npx if a local entrypoint is already cached
        base = os.path.basename(cmd.replace("\\", "/")).lower()
        if (unwrap_npx and base in ("npx", "npx.cmd") and env.get("PATH") == os.environ.get("PATH")
                and (client_base is None or client_base == _base_environment([*extra_env, "PATH"]))
                and not requires_original_npx(settings, cmd, args, cwd)):
            pkg_spec, extra = parse_npx_package_and_extra_args(args)
            entry = resolve_npm_bin_entrypoint(pkg_spec)
            node_bin = shutil.which("node.exe") or shutil.which("node")
            if entry and node_bin and not npx_needs_bins(entry):
                return [node_bin, str(entry), *extra], env, cwd

        if os.path.dirname(cmd):
            resolved_cmd = os.path.abspath(os.path.join(cwd or os.curdir, cmd))
        elif scoped_path or cwd:
            # A relative component in PATH belongs to the server's directory.
            paths = os.pathsep.join(os.path.abspath(os.path.join(cwd or os.curdir, entry))
                                    for entry in os.get_exec_path(env))
            resolved_cmd = shutil.which(cmd, path=paths)
            if not resolved_cmd:
                raise FileNotFoundError("Launcher not found in the selected server environment.")
        else:
            resolved_cmd = shutil.which(cmd) or cmd
        return [resolved_cmd, *args], env, cwd

    def retire_if_idle(self) -> bool:
        with self._lock:
            if self._clients:
                return False
            self._retired = True
        self.shutdown()
        return True

    def ensure_started(self) -> None:
        with self._lock:
            if self._retired:
                raise RuntimeError("This launcher was replaced. Reconnect to the current server.")
            if self._proc is not None:
                if self._proc.poll() is None:
                    return
                self.shutdown(expected=self._proc)
            argv, env, cwd = self._build_launch_command()
            self._cached_init_result = None
            self._init_features = None
            self._init_in_flight = False
            self._initialized_notified = False
            self._pending.clear()
            self._callbacks.clear()
            self._roots_owner = None
            self._subscriptions.clear()
            self._subscription_changes.clear()
            self._cancelled.clear()
            self._deferred = None
            self._progress.clear()
            self._waiting_init_clients.clear()

            if IS_WINDOWS:
                from .windows_job import JobProcess
                self._proc = JobProcess(argv, env, cwd)
            else:
                self._proc = _PosixBackend(argv, env, cwd)
            self._last_activity_ts = time.monotonic()
            self._outbox = _WriteBuffer()
            self._writer_thread = threading.Thread(
                target=self._stdin_loop, args=(self._proc, self._outbox),
                name=f"mux-write-{self.server_name}", daemon=True,
            )
            self._writer_thread.start()
            self._reader_thread = threading.Thread(
                target=self._stdout_loop,
                args=(self._proc,),
                name=f"mux-read-{self.server_name}",
                daemon=True,
            )
            self._reader_thread.start()

    def attach_client(self, client: _ClientSession, *, ack=None) -> None:
        with self._lock:
            self.ensure_started()
            if ack is not None and not client.send_json(ack):
                raise ConnectionError("Client disconnected before attachment")
            self._clients[client.client_id] = client
            self._last_activity_ts = time.monotonic()

    def detach_client(self, client_id: int) -> None:
        with self._lock:
            if self._clients.pop(client_id, None) is None:
                return
            self._initializers.pop(client_id, None)
            if self._roots_owner == client_id:
                # Never leave another client using the departed workspace.
                self.shutdown(expected=self._proc)
                return
            for mid, change in list(self._subscription_changes.items()):
                self._forget_subscription(mid, change, client_id)
            for uri, owners in list(self._subscriptions.items()):
                owners.discard(client_id)
                if not owners:
                    self._release_subscription(uri)
            if self._deferred and self._deferred[0] == client_id:
                self._deferred = (client_id, None)
            for token, (owner, _) in list(self._progress.items()):
                if owner == client_id:
                    del self._progress[token]
            self._last_activity_ts = time.monotonic()
            # Reject unanswered prompts before cancelling the originating calls.
            for callback_id, (cid, original, _) in list(self._callbacks.items()):
                if cid == client_id and callback_id in self._callbacks:
                    del self._callbacks[callback_id]
                    self._reject_callback(original, "Client disconnected")
            self._waiting_init_clients = [pair for pair in self._waiting_init_clients if pair[0] != client_id]
            # Initialization still belongs to the remaining clients. Cancel
            # ordinary calls by their unique upstream IDs, even if local IDs overlap.
            for mid, (owner, _, initializing) in list(self._pending.items()):
                if owner == client_id and not initializing:
                    if not self._cancel_call(mid, owner, {"jsonrpc": "2.0", "method": "notifications/cancelled"}):
                        return

    def _cancel_call(self, mid, owner, notice):
        params = {**notice.get("params", {}), "requestId": mid}
        if self._write_backend({**notice, "params": params}):
            # Retain attribution until a late reply arrives. Without one,
            # the existing session reset policy keeps future prompts private.
            self._cancelled[mid] = owner
            self._pending.pop(mid, None)
            self._progress.pop(mid, None)
            return True
        if self._proc is not None:
            self.shutdown(expected=self._proc)
        return False

    def _write_backend(self, msg: dict) -> bool:
        # The routing lock protects only registration and queue order. The
        # process-specific writer owns stdin, including the final close.
        with self._lock:
            if not self._outbox or not self._outbox.offer(msg):
                return False
            return True

    def _stdin_loop(self, proc, outbox):
        try:
            while (raw := outbox.take()) is not None:
                proc.stdin.write(raw)
                proc.stdin.flush()
        except (OSError, ValueError):
            self.shutdown(expected=proc)
        finally:
            try:
                proc.stdin.close()
            except OSError:
                pass

    def handle_client_message(self, client: _ClientSession, msg: dict) -> None:
        with self._lock:
            if not isinstance(msg, dict) or self._clients.get(client.client_id) is not client:
                return
            self._route_client_message(client, msg)

    def _remap_request(self, client, msg, mux_id):
        forwarded = {**msg, "id": mux_id}
        params = msg.get("params")
        meta = params.get("_meta") if isinstance(params, dict) else None
        if isinstance(meta, dict) and "progressToken" in meta:
            self._progress[mux_id] = (client.client_id, meta["progressToken"])
            forwarded["params"] = {**params, "_meta": {**meta, "progressToken": mux_id}}
        return forwarded

    def _send_subscription(self, msg, uri, subscribe, client=None):
        mid = next(self._id_counter)
        forwarded = self._remap_request(client, msg, mid) if client else {**msg, "id": mid}
        if not self._write_backend(forwarded):
            self._progress.pop(mid, None)
            if client:
                self._fail_request(client, msg["id"], "Could not queue the resource subscription change.")
            elif self._proc is not None:
                self.shutdown(expected=self._proc)
            return
        origin = (client.client_id, msg["id"]) if client else None
        self._subscription_changes[mid] = _SubscriptionChange(
            uri, subscribe, origin, [origin] if origin else [], cleanup=client is None)

    def _change_subscription(self, client, msg):
        params = msg.get("params")
        uri = params.get("uri") if isinstance(params, dict) else None
        if not isinstance(uri, str) or not uri:
            self._fail_request(client, msg["id"], "A resource URI is required.")
            return
        subscribe = msg["method"] == "resources/subscribe"
        for change in self._subscription_changes.values():
            if change.uri != uri:
                continue
            if subscribe and change.adding and len(change.waiters) < 128:
                change.waiters.append((client.client_id, msg["id"]))
            else:
                self._fail_request(client, msg["id"], "Subscription change in progress. Retry after completion.")
            return

        owners = self._subscriptions.get(uri, set())
        if subscribe and owners:
            owners.add(client.client_id)
        elif not subscribe and (client.client_id not in owners or len(owners) > 1):
            owners.discard(client.client_id)
        else:
            self._send_subscription(msg, uri, subscribe, client)
            return
        client.send_json({"jsonrpc": "2.0", "id": msg["id"], "result": {}})

    def _forget_subscription(self, mid, change, client_id, request_id=None):
        if not change.waiters:
            return  # Internal cleanup or a change already cancelled upstream.
        change.forget(client_id, request_id)
        if self._progress.get(mid, (None,))[0] == client_id:
            self._progress.pop(mid, None)
        if change.waiters:
            return
        if not change.adding and request_id is None:
            # Disconnecting the final owner makes its in-flight unsubscribe
            # necessary. Let it finish without sending a cancellation.
            return
        # A server may never acknowledge cancellation. Until it does, keep
        # the original ID for late replies and use the ordinary reset policy.
        notice = {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": mid}}
        if self._write_backend(notice):
            self._cancelled[mid] = client_id
        elif self._proc is not None:
            self.shutdown(expected=self._proc)

    def _release_subscription(self, uri):
        self._subscriptions.pop(uri, None)
        if not any(change.uri == uri for change in self._subscription_changes.values()):
            self._send_subscription({"jsonrpc": "2.0", "method": "resources/unsubscribe",
                                     "params": {"uri": uri}}, uri, False)

    def _subscription_reply(self, mid, msg):
        change = self._subscription_changes.pop(mid)
        self._cancelled.pop(mid, None)
        uri, adding, requests = change.uri, change.adding, change.waiters
        self._progress.pop(mid, None)
        if "result" in msg:
            if adding:
                owners = {cid for cid, _ in requests if cid in self._clients}
                if owners:
                    self._subscriptions[uri] = owners
                else:
                    # All waiters cancelled or disconnected before the response.
                    self._release_subscription(uri)
            else:
                self._subscriptions.pop(uri, None)
        elif not adding and not requests and not self._subscriptions.get(uri):
            # The owner may have cancelled and then left before the error.
            # Retry once. If the internal release also fails, keep the empty
            # ownership record for the next detach without a tight retry loop.
            if change.cleanup:
                self._subscriptions[uri] = set()
            else:
                self._release_subscription(uri)
        for cid, original in requests:
            client = self._clients.get(cid)
            if client:
                client.send_json({**msg, "id": original})

    def _restart_for_call(self, client, request):
        """Do not transfer an untagged prompt across uncertain cancellations."""
        init = self._initializers.get(client.client_id)
        active_changes = any(mid not in self._cancelled for mid in self._subscription_changes)
        if self._pending or self._callbacks or active_changes or init is None:
            self._fail_request(client, request["id"], "Cannot isolate a cancelled call yet. Retry when idle.")
            return

        if self.spec.get("stateless") is not True or self._subscriptions or self._roots_owner is not None:
            # A fresh initialize cannot restore browser handles or subscriptions.
            # Tell every caller to rebuild its session before any new call runs.
            self._fail_request(client, request["id"], "Shared session reset after cancellation. "
                               "Reconnect and restore tool state before retrying.")
            self.shutdown(expected=self._proc)
            return

        # No live call is being replayed. Preserve the client sockets and
        # initialize a new stateless server before forwarding the unsent call.
        previous, self._proc = self._proc, None
        if self._outbox:
            self._outbox.close()
            self._outbox = None
        try:
            previous.stop_tree()
            self.ensure_started()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            self._fail_request(client, request["id"], "Could not restart the shared tool")
            self.shutdown()
            return
        self._deferred = (client.client_id, request)
        self._route_client_message(client, init)

    def _route_client_message(self, client: _ClientSession, msg: dict) -> None:
        self._last_activity_ts = time.monotonic()
        method = msg.get("method")
        has_id = "id" in msg and msg["id"] is not None

        # 1. Multiplex `initialize` safely: forward once, cache result for subsequent clients
        if method == "initialize" and has_id:
            orig_id = msg["id"]
            params = msg.get("params", {})
            features = (params.get("protocolVersion"), params.get("capabilities", {})) if isinstance(params, dict) else None
            negotiated = self._init_in_flight or self._cached_init_result is not None
            if features is None or not isinstance(features[1], dict) or (negotiated and self._init_features != features):
                self._fail_request(client, orig_id, "Incompatible MCP protocol or capabilities. "
                                   "Use a separate tool connection.")
                self.detach_client(client.client_id)
                client.close()
                return
            self._initializers[client.client_id] = dict(msg)
            if self._cached_init_result is not None:
                reply = {"jsonrpc": "2.0", "id": orig_id, "result": self._cached_init_result}
                client.send_json(reply)
                return
            if self._init_in_flight:
                self._waiting_init_clients.append((client.client_id, orig_id))
                return
            self._init_features = features
            self._init_in_flight = True
            mux_id = next(self._id_counter)
            self._pending[mux_id] = (client.client_id, orig_id, True)
            fwd = self._remap_request(client, msg, mux_id)
            ok = self._write_backend(fwd)
            if not ok:
                self._pending.pop(mux_id, None)
                self._progress.pop(mux_id, None)
                self._init_in_flight = False
                if self._deferred:
                    self.shutdown()
                else:
                    self._fail_request(client, orig_id, "Backend MCP process is unavailable")
            return

        # 2. Absorb duplicate `notifications/initialized`
        if method == "notifications/initialized" and not has_id:
            if self._initialized_notified:
                return
            self._initialized_notified = self._write_backend(msg)
            if not self._initialized_notified and self._proc is not None:
                self.shutdown(expected=self._proc)
            return

        # 3. Standard JSON-RPC request with ID remapping
        if has_id and method:
            if self._deferred:
                self._fail_request(client, msg["id"], "Shared tool is reinitializing. Retry this request.")
                return
            if self._cancelled and self._proc is not None:
                self._restart_for_call(client, msg)
                return
            if method in ("resources/subscribe", "resources/unsubscribe"):
                self._change_subscription(client, msg)
                return
            orig_id = msg["id"]
            mux_id = next(self._id_counter)
            self._pending[mux_id] = (client.client_id, orig_id, False)
            fwd = self._remap_request(client, msg, mux_id)
            ok = self._write_backend(fwd)
            if not ok:
                self._pending.pop(mux_id, None)
                self._progress.pop(mux_id, None)
                self._fail_request(client, orig_id, "Failed to write to backend MCP process")
            return

        # Cancellation addresses an outstanding request in this client's
        # namespace. Never pass an unverified or shared initialize ID through.
        if method == "notifications/cancelled":
            params = msg.get("params")
            if has_id or not isinstance(params, dict) or type(params.get("requestId")) not in (int, str):
                return
            rid = params["requestId"]
            for mid, change in self._subscription_changes.items():
                if (client.client_id, rid) in change.waiters:
                    self._forget_subscription(mid, change, client.client_id, rid)
                    return
            if self._deferred and self._deferred[0] == client.client_id:
                unsent = self._deferred[1]
                if unsent and type(unsent["id"]) is type(rid) and unsent["id"] == rid:
                    self._deferred = (client.client_id, None)
                    return
            matches = [mid for mid, (cid, oid, init) in self._pending.items()
                       if cid == client.client_id and not init and type(oid) is type(rid) and oid == rid]
            if len(matches) == 1:
                self._cancel_call(matches[0], client.client_id, msg)
            return

        # A response is valid once and only from the client that got the request.
        if not method:
            rid = msg.get("id")
            if type(rid) is not str or ("result" in msg) == ("error" in msg):
                return
            route = self._callbacks.get(rid)
            if route and route[0] == client.client_id:
                if self._write_backend({**msg, "id": route[1]}):
                    if route[2] == "roots/list" and "result" in msg:
                        self._roots_owner = client.client_id
                    del self._callbacks[rid]
                elif self._proc is not None:
                    # The response reserve is exhausted. Signal a transport
                    # failure instead of leaving a live tool waiting forever.
                    self.shutdown(expected=self._proc)
            return
        if method == "notifications/roots/list_changed":
            if self._workspace_client() not in (None, client.client_id):
                # A shared process cannot represent two changing workspaces.
                self.shutdown(expected=self._proc)
                return
            self._roots_owner = client.client_id
        if not self._write_backend(msg) and self._proc is not None:
            # A missed workspace or root change can leave the tool operating
            # on stale state. Let clients reconnect to a fresh transport.
            self.shutdown(expected=self._proc)

    def _fail_request(self, client: _ClientSession, orig_id: Any, message: str) -> None:
        client.send_json(
            {
                "jsonrpc": "2.0",
                "id": orig_id,
                "error": {"code": -32000, "message": message},
            }
        )

    def _stdout_loop(self, proc: subprocess.Popen) -> None:
        if proc is None or proc.stdout is None:
            return
        try:
            while True:
                line_bytes = proc.stdout.readline()
                if not line_bytes:
                    break
                line = line_bytes.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                # Support Content-Length framing if a backend emits LSP-style headers
                if line.lower().startswith("content-length:"):
                    try:
                        length = int(line.split(":", 1)[1].strip())
                        # Consume blank separator line
                        while True:
                            hdr = proc.stdout.readline()
                            if not hdr or hdr.strip() == b"":
                                break
                        body = proc.stdout.read(length)
                        line = body.decode("utf-8", errors="replace").strip()
                    except Exception:
                        continue
                try:
                    msg = json.loads(line)
                except json.JSONDecodeError:
                    continue
                self._dispatch_backend_message(msg, source=proc)
        finally:
            # The reader owns its buffer. Closing it from the shutdown thread
            # can block behind readline() if a descendant inherited the pipe.
            proc.stdout.close()
            self._handle_backend_exit(proc)

    def _dispatch_backend_message(self, msg: dict, *, source=None) -> None:
        if not isinstance(msg, dict):
            return
        has_id = "id" in msg and msg["id"] is not None
        is_response = has_id and ("result" in msg or "error" in msg)

        if is_response:
            if type(msg["id"]) is not int or "method" in msg or ("result" in msg and "error" in msg):
                return
            mux_id = msg["id"]
            with self._lock:
                if source is not None and source is not self._proc:
                    return
                if mux_id in self._subscription_changes:
                    self._subscription_reply(mux_id, msg)
                    return
                if self._cancelled.pop(mux_id, None) is not None:
                    return  # Terminal response is stale, but ends ambiguity.
                route = self._pending.pop(mux_id, None)
                self._progress.pop(mux_id, None)
                if route is None:
                    return
                cid, orig_id, is_init = route
                if is_init:
                    self._init_in_flight = False
                    if "result" in msg and isinstance(msg["result"], dict):
                        self._cached_init_result = msg["result"]
                    waiters = list(self._waiting_init_clients)
                    self._waiting_init_clients.clear()
                else:
                    waiters = []
                target = self._clients.get(cid)
                if is_init and self._deferred is not None:
                    _, unsent = self._deferred
                    self._deferred = None
                    if self._cached_init_result is None or not self._write_backend(
                            {"jsonrpc": "2.0", "method": "notifications/initialized"}):
                        self.shutdown(expected=source)
                        return
                    self._initialized_notified = True
                    if target and unsent:
                        self._route_client_message(target, unsent)
                    target = None  # This handshake is internal.
                waiter_targets = [(self._clients.get(wcid), woid) for wcid, woid in waiters]

            if target:
                out = dict(msg)
                out["id"] = orig_id
                target.send_json(out)

            for wclient, woid in waiter_targets:
                if not wclient:
                    continue
                if "result" in msg:
                    wclient.send_json({"jsonrpc": "2.0", "id": woid, "result": msg["result"]})
                else:
                    wclient.send_json({"jsonrpc": "2.0", "id": woid, "error": msg.get("error", {"code": -32000, "message": "init failed"})})
            return

        with self._lock:
            if source is not None and source is not self._proc:
                return
            if has_id:
                if type(msg["id"]) in (int, str) and isinstance(msg.get("method"), str):
                    self._route_callback(msg)
                return
            if msg.get("method") == "notifications/progress":
                params = msg.get("params")
                token = params.get("progressToken") if isinstance(params, dict) else None
                route = self._progress.get(token) if type(token) is int else None
                if route:
                    client = self._clients.get(route[0])
                    if client:
                        client.send_json({**msg, "params": {**params, "progressToken": route[1]}})
                return
            if msg.get("method") == "notifications/cancelled":
                params = msg.get("params")
                rid = params.get("requestId") if isinstance(params, dict) else None
                for callback_id, (cid, original, _) in self._callbacks.items():
                    if type(rid) is type(original) and rid == original:
                        del self._callbacks[callback_id]
                        owner = self._clients.get(cid)
                        if owner:
                            owner.send_json({**msg, "params": {**params, "requestId": callback_id}})
                        break
                return
            if msg.get("method") == "notifications/resources/updated":
                params = msg.get("params")
                uri = params.get("uri") if isinstance(params, dict) else None
                if not isinstance(uri, str):
                    return
                targets = [self._clients[cid] for cid in self._subscriptions.get(uri, ())
                           if cid in self._clients]
            else:
                targets = list(self._clients.values())
        # Only notifications, never requests or unclaimed responses, can fan out.
        if msg.get("method"):
            for client in targets:
                client.send_json(msg)

    def _reject_callback(self, original_id, message):
        accepted = self._write_backend({"jsonrpc": "2.0", "id": original_id,
                                        "error": {"code": -32000, "message": message}})
        if not accepted and self._proc is not None:
            self.shutdown(expected=self._proc)

    def _workspace_client(self):
        if self._roots_owner is not None:
            return self._roots_owner
        # Keep overlapping queries on the first connection. An error or
        # cancellation removes its route without claiming the workspace.
        return next((cid for cid, _, method in self._callbacks.values() if method == "roots/list"), None)

    def _route_callback(self, msg):
        if msg["method"] == "ping":
            if not self._write_backend({"jsonrpc": "2.0", "id": msg["id"], "result": {}}):
                self.shutdown(expected=self._proc)
            return
        if msg["method"] == "roots/list":
            owner = self._workspace_client()
            if owner is not None:
                self._forward_callback(msg, self._clients.get(owner))
                return
        # An MCP server request need not carry the originating tool ID. Never
        # guess between chats, including a chat whose pending call outlived it.
        if self._cancelled:
            self._reject_callback(msg["id"], "Cannot attribute a prompt during cancellation")
            return
        owners = {cid for cid, _, _ in self._pending.values()}
        for change in self._subscription_changes.values():
            if change.origin is None:
                self._reject_callback(msg["id"], "Cannot attribute a prompt during subscription cleanup")
                return
            # Other subscribers share the result, not the right to answer.
            owners.add(change.origin[0])
        if not owners:
            owners = set(self._clients)
        target = self._clients.get(next(iter(owners))) if len(owners) == 1 else None
        self._forward_callback(msg, target)

    def _forward_callback(self, msg, target):
        if target is None:
            self._reject_callback(msg["id"], "No unique client for this server request")
            return
        if any(original == msg["id"] for _, original, _ in self._callbacks.values()):
            return  # A duplicate in-flight ID cannot own two replies.
        callback_id = f"cmg-{next(self._id_counter)}"
        self._callbacks[callback_id] = (target.client_id, msg["id"], msg["method"])
        if not target.send_json({**msg, "id": callback_id}):
            del self._callbacks[callback_id]
            self._reject_callback(msg["id"], "Client unavailable")

    def _handle_backend_exit(self, exited_proc: subprocess.Popen) -> None:
        # The MCP session belongs to one child. A replacement must receive a
        # fresh client attachment and initialize handshake before any tool call.
        self.shutdown(expected=exited_proc)

    def maybe_reap_idle(self, now: Optional[float] = None) -> bool:
        t = now if now is not None else time.monotonic()
        with self._lock:
            if self._proc is None:
                return False
            if self._proc.poll() is None and (self._clients or t - self._last_activity_ts < self.idle_timeout_sec):
                return False
            self.shutdown()
            return True

    def shutdown(self, *, expected=None) -> None:
        with self._lock:
            if expected is not None and self._proc is not expected:
                return
            proc = self._proc
            self._proc = None
            if self._outbox:
                self._outbox.close()
                self._outbox = None
            self._cached_init_result = None
            self._init_features = None
            self._init_in_flight = False
            self._initialized_notified = False
            clients = list(self._clients.values())
            self._clients.clear()
            self._initializers.clear()
            self._pending.clear()
            self._callbacks.clear()
            self._roots_owner = None
            self._subscriptions.clear()
            self._subscription_changes.clear()
            self._cancelled.clear()
            self._deferred = None
            self._progress.clear()
            self._waiting_init_clients.clear()
        for client in clients:
            client.close()
        if proc is not None:
            proc.stop_tree()

    def status_dict(self) -> dict:
        with self._lock:
            running = self._proc is not None and self._proc.poll() is None
            pid = self._proc.pid if running and self._proc is not None else None
            return {
                "server": self.server_name,
                "running": running,
                "pid": pid,
                "attached_clients": len(self._clients),
                "initialized_cached": self._cached_init_result is not None,
                "idle_seconds": round(max(0.0, time.monotonic() - self._last_activity_ts), 1),
                "idle_timeout_sec": self.idle_timeout_sec,
            }


class McpMuxDaemon:
    """Multi-threaded localhost TCP daemon hosting singleton SharedMcpBackends."""

    def __init__(
        self,
        state_dir: Optional[Path] = None,
        host: str = "127.0.0.1",
        port: int = 0,
        idle_timeout_sec: float = 600.0,
    ):
        self.state_dir = state_dir
        self.host = host
        self.requested_port = port
        self.idle_timeout_sec = idle_timeout_sec
        self.token = secrets.token_hex(24)
        self._lock = threading.RLock()
        self._backends: Dict[str, SharedMcpBackend] = {}
        self._client_id_counter = itertools.count(1)
        self._idle_cleanup_failures = 0
        self._last_idle_cleanup_error = None
        self._stop_event = threading.Event()
        self._server_sock: Optional[socket.socket] = None
        self.bound_port: int = 0
        self._ownership = ExitStack()

    def _get_or_create_backend(self, server_name: str, *, client_cwd=None, client_path=None,
                               client_base=None) -> Optional[SharedMcpBackend]:
        with self._lock:
            if self._stop_event.is_set():
                return None
            spec = load_registry(self.state_dir).get(server_name)
            if isinstance(spec, dict) and "_client_base" in spec:
                spec = None  # Client defaults must never come from the saved registry.
            settings = _server_settings(server_name, spec) if isinstance(spec, dict) else {}
            if isinstance(spec, dict) and client_base is not None:
                if not isinstance(client_base, dict) or any(
                    k not in _BASE_ENV_KEYS or k == "PATH" or not isinstance(v, str)
                    or "\0" in v or v.startswith("()") for k, v in client_base.items()
                ):
                    return None
                spec = {**spec, "_client_base": dict(client_base)}
            if isinstance(spec, dict) and "config_path" in spec:
                spec = {**spec, "_launch_identity": _launch_identity(settings)}
            if isinstance(spec, dict) and client_cwd is not None:
                if not isinstance(client_cwd, str) or not os.path.isabs(client_cwd):
                    return None
                configured = settings.get("cwd")
                if not configured or not os.path.isabs(configured):
                    spec = {**spec, "client_cwd": client_cwd}
            if isinstance(spec, dict) and client_path is not None:
                if not isinstance(client_path, str) or "\0" in client_path:
                    return None
                if not any(_env_key(k) == "PATH" for k in (settings.get("env") or {})):
                    spec = {**spec, "client_path": client_path}
            existing = self._backends.get(server_name)
            if existing is not None:
                if existing.spec == spec:
                    return existing
                if not existing.retire_if_idle():
                    return None
                del self._backends[server_name]
            if not isinstance(spec, dict) or not spec.get("command"):
                return None
            backend = SharedMcpBackend(server_name, spec, idle_timeout_sec=self.idle_timeout_sec)
            self._backends[server_name] = backend
            return backend

    def start(self) -> Tuple[str, int]:
        with self._lock, ExitStack() as ownership:
            if self._server_sock is not None:
                return self.host, self.bound_port
            folder = default_mux_dir(self.state_dir)
            if not ownership.enter_context(try_lock(folder / "daemon.lock")):
                raise RuntimeError("A multiplexer already owns this state directory.")
            if _is_daemon_alive(load_daemon_info(self.state_dir)):
                raise RuntimeError("An existing multiplexer is already responding.")
            try:
                endpoint = self._listen()
            except Exception:
                if self._server_sock:
                    self._server_sock.close()
                    self._server_sock = None
                raise
            self._ownership = ownership.pop_all()
            return endpoint

    def _listen(self) -> Tuple[str, int]:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((self.host, self.requested_port))
        sock.listen(64)
        sock.settimeout(1.0)
        self._server_sock = sock
        self.bound_port = sock.getsockname()[1]

        _write_private_json(
            daemon_info_path(self.state_dir),
            {
                "pid": os.getpid(),
                "host": self.host,
                "port": self.bound_port,
                "token": self.token,
                "started_ts": time.time(),
                "idle_timeout_sec": self.idle_timeout_sec,
            },
        )
        threading.Thread(target=self._idle_reaper_loop, name="mux-idle-reaper", daemon=True).start()
        return self.host, self.bound_port

    def serve_forever(self) -> None:
        if self._server_sock is None:
            self.start()
        listener = self._server_sock
        assert listener is not None
        try:
            while not self._stop_event.is_set():
                try:
                    conn, _ = listener.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                threading.Thread(target=self._handle_connection, args=(conn,), daemon=True).start()
        finally:
            self.stop()

    def stop(self) -> None:
        with self._lock:
            if self._server_sock is None:
                return
            self._stop_event.set()
            sock, self._server_sock = self._server_sock, None
            backends = list(self._backends.values())
            self._backends.clear()
        try:
            self._shutdown(sock, backends)
        finally:
            self._ownership.close()

    def _shutdown(self, sock, backends):
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
        # Attempt each owned worker even if one fails. ExitStack propagates
        # the error, so a failed stop is not reported as graceful.
        with ExitStack() as stops:
            for backend in reversed(backends):
                stops.callback(backend.shutdown)
        # A Windows reader or scanner can briefly prevent deletion. Retry only
        # while holding the owner lock and recheck the nonce on every attempt.
        path = daemon_info_path(self.state_dir)
        for attempt in range(21):
            if attempt:
                time.sleep(0.05)
            info = load_daemon_info(self.state_dir)
            if info is None:
                try:
                    path.stat()
                except FileNotFoundError:
                    return
                except OSError:
                    pass
                continue
            if info.get("pid") != os.getpid() or info.get("token") != self.token:
                return
            try:
                path.unlink(missing_ok=True)
                return
            except PermissionError:
                continue

    def _idle_reaper_loop(self) -> None:
        while not self._stop_event.wait(10.0):
            with self._lock:
                backends = list(self._backends.values())
            for b in backends:
                try:
                    b.maybe_reap_idle()
                except Exception as exc:
                    # Isolate each worker. Never expose exceptions containing
                    # paths, arguments or environment values in a status reply.
                    timeout = isinstance(exc, (TimeoutError, subprocess.TimeoutExpired))
                    with self._lock:
                        self._idle_cleanup_failures += 1
                        self._last_idle_cleanup_error = "timeout" if timeout else "worker_error"

    def _handle_connection(self, conn: socket.socket) -> None:
        rfile = conn.makefile("rb")
        try:
            conn.settimeout(5.0)
            first = rfile.readline()
            if not first:
                conn.close()
                return
            hello = json.loads(first.decode("utf-8", errors="replace"))
            if hello.get("token") != self.token:
                conn.sendall(b'{"ok":false,"error":"unauthorized"}\n')
                conn.close()
                return

            ctype = hello.get("type")
            if ctype == "ping":
                conn.sendall(b'{"ok":true}\n')
                conn.close()
                return

            if ctype == "status":
                with self._lock:
                    b_list = [b.status_dict() for b in self._backends.values()]
                    failures = self._idle_cleanup_failures
                    last_error = self._last_idle_cleanup_error
                reg = load_registry(self.state_dir)
                resp = {
                    "ok": True,
                    "pid": os.getpid(),
                    "port": self.bound_port,
                    "registered_servers": sorted(reg.keys()),
                    "backends": b_list,
                    "idle_cleanup_failures": failures,
                    "last_idle_cleanup_error": last_error,
                }
                conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
                conn.close()
                return

            if ctype == "shutdown":
                conn.sendall(b'{"ok":true,"stopping":true}\n')
                conn.close()
                self._stop_event.set()
                return

            if ctype == "attach":
                server_name = str(hello.get("server") or "")
                backend = self._get_or_create_backend(server_name, client_cwd=hello.get("cwd"),
                                                      client_path=hello.get("search_path"),
                                                      client_base=hello.get("os_base"))
                if backend is None:
                    conn.sendall((json.dumps({"ok": False, "error": "Server absent or previous configuration still in use"}) + "\n").encode("utf-8"))
                    conn.close()
                    return
                conn.settimeout(None)
                client_id = next(self._client_id_counter)
                session = _ClientSession(client_id, conn)
                try:
                    backend.attach_client(session, ack={"ok": True, "client_id": client_id, "server": server_name})
                    if self._stop_event.is_set():
                        backend.shutdown()
                        return
                except Exception as exc:
                    session.send_json({"ok": False, "error": f"Failed to start backend ({type(exc).__name__})"})
                    session.close()
                    return

                try:
                    while not self._stop_event.is_set():
                        raw_line = rfile.readline()
                        if not raw_line:
                            break
                        text = raw_line.decode("utf-8", errors="replace").strip()
                        if not text:
                            continue
                        try:
                            msg = json.loads(text)
                        except json.JSONDecodeError:
                            continue
                        backend.handle_client_message(session, msg)
                finally:
                    backend.detach_client(client_id)
                    session.close()
                return

            conn.sendall(b'{"ok":false,"error":"unknown_command"}\n')
            conn.close()
        except Exception:
            try:
                conn.close()
            except OSError:
                pass
        finally:
            try:
                rfile.close()
            except OSError:
                pass


def ensure_daemon_running(
    script_path: Path,
    state_dir: Optional[Path] = None,
    idle_timeout_sec: float = 600.0,
    *, source_server: Optional[str] = None,
) -> dict:
    """Serialize the cold start until the daemon publishes a usable endpoint."""
    folder = default_mux_dir(state_dir)
    until = time.monotonic() + 12.0
    while time.monotonic() < until:
        with try_lock(folder / "start.lock") as leader:
            if leader:
                return _ensure_started(script_path, state_dir, idle_timeout_sec, source_server)
        time.sleep(0.05)
    raise RuntimeError("Timed out waiting for the multiplexer startup lock.")


def _ensure_started(script_path, state_dir, idle_timeout_sec, source_server=None):
    info = load_daemon_info(state_dir)
    if _is_daemon_alive(info):
        assert info is not None
        return info

    # Prefer pythonw.exe on Windows to avoid any conhost window
    py_exe = sys.executable
    if IS_WINDOWS and py_exe.lower().endswith("python.exe"):
        pyw = py_exe[:-10] + "pythonw.exe"
        if os.path.exists(pyw):
            py_exe = pyw

    cmd = [py_exe, "-I", "-B", str(script_path.resolve()), "mux"]
    # Pass storage explicitly so the shared daemon never relies on a
    # client-specific CODEX_HOME or cwd. Never store environment values on disk.
    cmd.extend(["--state-dir", str(default_mux_dir(state_dir).parent.resolve())])
    excluded = set()
    if source_server is not None:
        spec = load_registry(state_dir).get(source_server)
        if not isinstance(spec, dict):
            raise RuntimeError("Unknown shared server")
        settings = _server_settings(source_server, spec)
        if settings.get("env_vars"):
            raise RuntimeError("Restore the direct launcher to forward environment variables.")
        excluded.update(settings.get("env") or {})
    cmd.extend(["daemon", "--idle-timeout", str(int(idle_timeout_sec))])

    kwargs: Dict[str, Any] = {
        "env": _base_environment(excluded),
        "cwd": str(script_path.resolve().parent),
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

    child = subprocess.Popen(cmd, **kwargs)
    # A library caller can outlive the detached daemon. Reap it without
    # blocking a bridge, and retain its process handle until it exits.
    threading.Thread(target=child.wait, name="mux-daemon-wait", daemon=True).start()
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        time.sleep(0.15)
        info = load_daemon_info(state_dir)
        if _is_daemon_alive(info):
            assert info is not None
            return info
        if child.poll() is not None:
            raise RuntimeError("The multiplexer exited before reporting readiness.")
    raise RuntimeError("Timed out waiting for codex-memory-guard mux daemon to start")


def _windows_codex_client():
    if not IS_WINDOWS:
        return False
    from .windows import entries
    try:
        parent = os.getppid()
        return next((name.lower() in ("codex.exe", "chatgpt.exe") for row, name in entries()
                     if row.pid == parent), True)
    except (OSError, ValueError):
        return True  # An unknown host is not a reliable owner for shared work.


def _private_stdio(server_name, state_dir):
    """Run only this client's configured tool within the original Windows job."""
    spec = load_registry(state_dir).get(server_name)
    if not isinstance(spec, dict):
        raise RuntimeError("Unknown shared server")
    settings = _server_settings(server_name, spec)
    if spec.get("bridge") and spec["bridge"] != {
            "command": settings.get("command"), "args": settings.get("args", [])}:
        raise RuntimeError("The saved launcher has changed. Restore it before retrying.")
    local = dict(spec, client_cwd=os.getcwd(), client_path=os.environ.get("PATH", os.defpath))
    backend = SharedMcpBackend(server_name, local)
    argv, env, cwd = backend._build_launch_command(unwrap_npx=False)
    sys.stderr.write("[cmg-mux] No independent Windows daemon. Using a private tool for this chat. "
                     "Run 'mux daemon' in a separate terminal before opening chats to share.\n")
    return subprocess.run(argv, cwd=cwd, env=env, stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr,
                          creationflags=subprocess.CREATE_NO_WINDOW).returncode


def attach_stdio_bridge(
    server_name: str,
    script_path: Path,
    state_dir: Optional[Path] = None,
    idle_timeout_sec: float = 600.0,
) -> int:
    """Connect stdin/stdout to the shared singleton MCP backend via localhost daemon."""
    if _windows_codex_client():
        # A Windows Codex bridge can run in a job that closes with its chat.
        # A child daemon in that job would disappear under the other clients.
        info = load_daemon_info(state_dir)
        if not _is_daemon_alive(info):
            return _private_stdio(server_name, state_dir)
    else:
        info = ensure_daemon_running(script_path, state_dir=state_dir, idle_timeout_sec=idle_timeout_sec,
                                     source_server=server_name)
    with socket.create_connection((info["host"], int(info["port"])), timeout=5.0) as sock, \
            sock.makefile("rb") as reader:
        hello = {"type": "attach", "token": info["token"], "server": server_name, "cwd": os.getcwd()}
        # An earlier bridge can have a private PATH. Resolve this connection
        # against its own search path, without persisting it in the registry.
        spec = load_registry(state_dir).get(server_name)
        if isinstance(spec, dict):
            settings = _server_settings(server_name, spec)
            overrides = settings.get("env") or {}
            # Only the OS allowlist crosses loopback. Tool-specific values are
            # read from that tool's own configuration, never from another client.
            hello["os_base"] = _base_environment([*overrides, "PATH"])
            if not any(_env_key(k) == "PATH" for k in overrides):
                hello["search_path"] = os.environ.get("PATH", os.defpath)
        sock.sendall((json.dumps(hello) + "\n").encode("utf-8"))
        sock.settimeout(None)
        ack_raw = reader.readline()
        if not ack_raw:
            return 1
        ack = json.loads(ack_raw.decode("utf-8", errors="replace"))
        if not ack.get("ok"):
            sys.stderr.write(f"[cmg-mux] attach failed: {ack.get('error')}\n")
            return 1

        # Socket EOF must close the bridge even if the client keeps its stdin open.
        # The blocked reader owns a separate buffer, never Python's stdin lock.
        thread = threading.Thread(target=_stdin_to_socket, args=(sock,), daemon=True)
        thread.start()
        try:
            for line in reader:
                sys.stdout.buffer.write(line)
                sys.stdout.buffer.flush()
        except OSError:
            pass
        finally:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
    return 0


def _stdin_to_socket(sock: socket.socket) -> None:
    try:
        with os.fdopen(os.dup(sys.stdin.fileno()), "rb") as source:
            for line in source:
                body = line.strip()
                if not body:
                    continue
                if body.lower().startswith(b"content-length:"):
                    length = int(body.split(b":", 1)[1].strip())
                    if length < 0:
                        break
                    while source.readline().strip():
                        pass
                    body = source.read(length)
                    if len(body) != length:
                        break
                sock.sendall(body.strip() + b"\n")
    except (OSError, ValueError, OverflowError):
        pass
    finally:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


@contextmanager
def _wait_for_mapping_lock(path):
    deadline = time.monotonic() + 12
    while True:
        with try_lock(path) as owned:
            if owned:
                yield
                return
        if time.monotonic() >= deadline:
            raise TimeoutError("Another launcher update is still in progress.")
        time.sleep(0.05)


@contextmanager
def _mapping_update(cfg_path, state_dir, apply):
    if not apply:
        yield
        return
    # Independent profiles may share a registry, and independent registries
    # may target the same profile. Acquire both in the same order everywhere.
    profile = cfg_path.resolve()
    with _wait_for_mapping_lock(default_mux_dir(state_dir) / "registry.lock"), \
            _wait_for_mapping_lock(profile.with_name(f".{profile.name}.cmg.lock")):
        yield


def mux_enable_servers(
    server_names: List[str],
    script_path: Path,
    config_path: Optional[Path] = None,
    state_dir: Optional[Path] = None,
    apply: bool = False,
    *,
    stateless: bool = False,
) -> dict:
    """Wrap selected [mcp_servers.<name>] entries in config.toml behind the singleton mux."""
    cfg_path = config_path or default_config_path()
    with _mapping_update(cfg_path, state_dir, apply):
        return _enable_servers(server_names, script_path, cfg_path, state_dir, apply, stateless)


def _enable_servers(server_names, script_path, cfg_path, state_dir, apply, stateless):
    cfg = load_config(cfg_path)
    mcp_cfg = cfg.get("mcp_servers") or {}
    reg = load_registry(state_dir)

    py_exe = sys.executable.replace("\\", "/")
    script = script_path.resolve()
    launcher = script
    for home in (default_codex_dir(), cfg_path.resolve().parent):
        market = desktop_entry.market_name(script.parent.parent, home)
        if market:
            launcher = home.resolve() / DEFAULT_STATE_DIR_NAME / f"{desktop_entry.MUX_PREFIX}{market}.py"
            break

    bridge_state = default_mux_dir(state_dir).parent.resolve().as_posix()
    planned: List[dict] = []
    skipped: List[dict] = []

    for name in server_names:
        if name.lower() in ("node_repl", "cua_repl", "artifact_session"):
            skipped.append({"server": name, "reason": "protected Codex built-in runtime"})
            continue
        scfg = mcp_cfg.get(name)
        if not isinstance(scfg, dict):
            skipped.append({"server": name, "reason": "not found in config.toml"})
            continue
        if scfg.get("env_vars"):
            skipped.append({"server": name, "reason": "env_vars requires direct launch for isolation"})
            continue
        if "url" in scfg and not scfg.get("command"):
            skipped.append({"server": name, "reason": "already HTTP/URL transport"})
            continue
        cmd = str(scfg.get("command") or "")
        args = [str(a) for a in (scfg.get("args") or [])]
        if any("codex_memory_guard" in a for a in args) and "attach" in args:
            skipped.append({"server": name, "reason": "already mux-enabled"})
            continue
        previous = reg.get(name)
        if previous and previous.get("config_path") != str(cfg_path.resolve()):
            skipped.append({"server": name, "reason": "registered for another configuration"})
            continue
        spec = {
            "command": cmd,
            "args": args,
            "config_path": str(cfg_path.resolve()),
        }
        if stateless:
            spec["stateless"] = True
        # The tool's Python environment must not control the bridge interpreter.
        new_args = ["-I", "-B", launcher.as_posix(), "mux", "attach", name, "--state-dir", bridge_state]
        spec["bridge"] = {"command": py_exe, "args": new_args}
        planned.append({"server": name, "original": spec, "new_command": py_exe, "new_args": new_args})

    backup_str = ""
    if apply and planned:
        text = cfg_path.read_bytes().decode("utf-8")
        for item in planned:
            reg[item["server"]] = item["original"]
            text = upsert_section_keys(
                text,
                ["mcp_servers", item["server"]],
                {"command": item["new_command"], "args": item["new_args"]},
            )
        if market:
            if not desktop_entry.enabled(home, market):
                raise RuntimeError("Enable the installed plugin before sharing servers.")
            desktop_entry.install_entry(launcher, home, market, script)
        save_registry(reg, state_dir)
        bak = write_config_safely(cfg_path, text, create_backup=True)
        if bak:
            backup_str = str(bak)

    return {
        "dry_run": not apply,
        "planned_or_applied": [{"server": item["server"]} for item in planned],
        "skipped": skipped,
        "backup_created": bool(backup_str),
    }


def mux_disable_servers(
    server_names: List[str],
    config_path: Optional[Path] = None,
    state_dir: Optional[Path] = None,
    apply: bool = False,
) -> dict:
    """Restore mux-wrapped MCP servers back to their original config.toml definitions."""
    cfg_path = config_path or default_config_path()
    with _mapping_update(cfg_path, state_dir, apply):
        return _disable_servers(server_names, cfg_path, state_dir, apply)


def _disable_servers(server_names, cfg_path, state_dir, apply):
    reg = load_registry(state_dir)
    targets = server_names if server_names else sorted(reg.keys())
    configured = load_config(cfg_path).get("mcp_servers", {})

    restored: List[dict] = []
    skipped: List[dict] = []

    for name in targets:
        orig = reg.get(name)
        if not orig:
            skipped.append({"server": name, "reason": "not found in mux registry"})
            continue
        if orig.get("config_path") and Path(orig["config_path"]).resolve() != cfg_path.resolve():
            skipped.append({"server": name, "reason": "registered for another configuration"})
            continue
        current = configured.get(name, {})
        args = current.get("args", [])
        expected = orig.get("bridge")
        if expected:
            matches = expected == {"command": current.get("command"), "args": args}
        else:
            # Legacy state does not record the full bridge. Never restore over
            # an unrelated launcher just because it has the same server name.
            matches = (isinstance(args, list) and len(args) >= 4 and
                       Path(args[0]).name == "codex_memory_guard.py" and args[1:4] == ["mux", "attach", name])
        if not matches:
            skipped.append({"server": name, "reason": "launcher changed since registration"})
            continue
        restored.append({"server": name, "restored_command": orig["command"], "restored_args": orig["args"]})

    backup_str = ""
    if apply and restored and cfg_path.exists():
        text = cfg_path.read_bytes().decode("utf-8")
        for item in restored:
            text = upsert_section_keys(
                text,
                ["mcp_servers", item["server"]],
                {"command": item["restored_command"], "args": item["restored_args"]},
            )
            reg.pop(item["server"], None)
        bak = write_config_safely(cfg_path, text, create_backup=True)
        save_registry(reg, state_dir)
        if bak:
            backup_str = str(bak)

    return {
        "dry_run": not apply,
        "restored": [{"server": item["server"]} for item in restored],
        "skipped": skipped,
        "backup_created": bool(backup_str),
    }


def mux_status(state_dir: Optional[Path] = None) -> dict:
    resp = _send_control_command("status", state_dir=state_dir)
    if resp and resp.get("ok"):
        return resp
    reg = load_registry(state_dir)
    return {
        "ok": True,
        "running": False,
        "pid": None,
        "port": None,
        "registered_servers": sorted(reg.keys()),
        "backends": [],
    }


def mux_stop(state_dir: Optional[Path] = None) -> dict:
    info = load_daemon_info(state_dir)
    if not info:
        return {"stopped": False, "reason": "daemon not running"}
    resp = _send_control_command("shutdown", state_dir=state_dir, info=info)
    if not resp or not resp.get("ok"):
        # A saved PID may have been recycled. Never terminate or erase state
        # when the authenticated control channel cannot confirm ownership.
        return {"stopped": False, "reason": "daemon did not acknowledge shutdown"}
    deadline = time.monotonic() + 6.0
    while time.monotonic() < deadline:
        # An unreadable record is not proof of shutdown. Do not race cleanup
        # by reopening daemon.json before its owner has released the lock.
        path = daemon_info_path(state_dir)
        with try_lock(path.parent / "daemon.lock") as released:
            if released:
                try:
                    path.stat()
                except FileNotFoundError:
                    return {"stopped": True, "method": "graceful"}
                except OSError:
                    pass
                else:
                    current = load_daemon_info(state_dir)
                    if current and current.get("token") != info.get("token"):
                        return {"stopped": False, "reason": "another daemon registered"}
        time.sleep(0.05)
    return {"stopped": False, "reason": "shutdown pending"}
