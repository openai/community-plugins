"""Pressure-driven cleanup for connected MCP servers. No process termination."""

from __future__ import annotations

import os
import time
from collections import Counter, defaultdict
from pathlib import Path

from .analyzer import _configured_key, analyze_codex_tree
from .process_tree import take_snapshot

MIB = 1024 ** 2
MIN_AGE = 600
MIN_QUIET = 120
COOLDOWN = 3600
MIN_WORKER_MIB = 16
PRESSURE_PERCENT = 15
BUDGET = 256 * MIB
MAX_GROUPS = 3
KEEP_NEWEST = 2
MARKER = "trim-working-sets-v1"
RUNTIMES = {"node.exe", "python.exe", "pythonw.exe"}
WRAPPERS = {"conhost.exe", "cmd.exe", "uv.exe", "uvx.exe"}


def setting(directory: Path, action="status") -> bool:
    """Use a separate opt-in. In particular, a missing or invalid setting is off."""
    flag = directory / "auto-clean"
    if action == "enable":
        directory.mkdir(parents=True, exist_ok=True)
        tmp = flag.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(MARKER, encoding="ascii")
        tmp.replace(flag)
    elif action == "disable":
        flag.unlink(missing_ok=True)
    try:
        return flag.read_bytes() == MARKER.encode("ascii")
    except OSError:
        return False


def under_pressure(system):
    return 0 < system.available_bytes * 100 < system.total_bytes * PRESSURE_PERCENT


def available_percent(system):
    if system.total_bytes > 0 and system.available_bytes > 0:
        return round(100 * system.available_bytes / system.total_bytes, 2)
    return None


def _owned_backend(parent, processes, desktop_pid):
    if not parent or "app-server" not in parent.command_line.split():
        return False
    seen = set()
    while parent and parent.pid not in seen:
        if parent.pid == desktop_pid:
            return True
        if seen and parent.name.lower() not in ("chatgpt.exe", "codex.exe"):
            return False
        seen.add(parent.pid)
        child, parent = parent, processes.get(parent.ppid)
        if parent and (parent.creation_ts <= 0 or parent.creation_ts > child.creation_ts):
            return False
    return False


def _configured(root, spec):
    """Require a recognizable local stdio launcher and its configured script/package."""
    if not isinstance(spec, dict) or not spec.get("command") or spec.get("enabled") is False:
        return False
    cmd = str(spec["command"]).replace("\\", "/").split("/")[-1].lower()
    launcher = os.path.splitext(cmd)[0]
    return (launcher in {"node", "python", "pythonw", "uv", "uvx", "npx", "npm"}
            and _configured_key(root, {"target": spec}) == "target")


def _candidates(audit, servers, owner, skipped=None):
    """Group only identical launches under the same backend and Windows desktop."""
    processes = {p.pid: p for p in audit.tree_processes}
    groups = defaultdict(list)
    # Match the report's definition of an older group. A different backend
    # or command line can split one tool into several distinct launches.
    if skipped is not None:
        newest = {waves[0].root_pid for waves in audit.waves_by_key().values()}

    def skip(wave, reason):
        if skipped is not None and wave.root_pid not in newest:
            skipped[reason] += 1

    for wave in audit.mcp_waves:
        root = processes[wave.root_pid]
        parent = processes.get(wave.parent_pid)
        if (not _owned_backend(parent, processes, owner) or not _configured(root, servers.get(wave.mcp_key))
                or not root.executable_path or root.creation_ts < parent.creation_ts):
            skip(wave, "unverified")
            continue
        key = (parent.pid, parent.creation_ts, wave.mcp_key, root.executable_path, root.command_line)
        groups[key].append(wave)
    for key, waves in groups.items():
        waves.sort(key=lambda g: g.creation_ts, reverse=True)
        for wave in waves[:KEEP_NEWEST]:
            skip(wave, "recent")
        for wave in waves[KEEP_NEWEST:]:
            if wave.is_protected or len(wave.pids) > 8 or os.getpid() in wave.pids:
                skip(wave, "protected")
                continue
            if wave.creation_ts <= 0 or wave.creation_ts >= waves[KEEP_NEWEST - 1].creation_ts:
                skip(wave, "unverified")
                continue
            members = [processes[p] for p in sorted(wave.pids)]
            # Exclude browsers, tools running commands, and any unknown descendants.
            if any(p.name.lower() not in RUNTIMES | WRAPPERS or not p.command_line
                   or not p.executable_path or p.creation_ts < wave.creation_ts for p in members):
                skip(wave, "protected")
                continue
            targets = [p for p in members if p.name.lower() in RUNTIMES and p.private_ws_bytes >= MIN_WORKER_MIB * MIB]
            if targets:
                yield (key, wave.root_pid, wave.creation_ts), members, targets
            else:
                skip(wave, "small")


class AutoClean:
    """Keep only in-memory activity evidence for this monitor lifetime."""

    def __init__(self, *, read_io=None, trim=None, snapshot=take_snapshot):
        if read_io is None or trim is None:
            from .windows import io_counts, trim_working_set
            read_io, trim = io_counts, trim_working_set
        self.read_io, self.trim, self.snapshot = read_io, trim, snapshot
        self.previous = {}
        self.cooldown = {}
        self.previous_at = None
        self.last_cleanup = None

    def _observe(self, audit, servers, owner, skipped=None):
        found = {}
        for key, members, targets in _candidates(audit, servers, owner, skipped):
            activity = {p.pid: (p.creation_ts, p.cpu_seconds, self.read_io(p)) for p in members}
            if all(row[2] is not None for row in activity.values()):
                found[key] = (activity, targets)
            elif skipped is not None:
                skipped["unreadable"] += 1
        return found

    def cycle(self, audit, servers, owner, *, allowed, now=None, wall=None):
        now = time.monotonic() if now is None else now
        wall = time.time() if wall is None else wall
        skipped = Counter()
        observed = self._observe(audit, servers, owner, skipped)
        previous, last = self.previous, self.previous_at
        self.previous = {key: activity for key, (activity, _) in observed.items()}
        self.previous_at = now
        self.cooldown = {k: v for k, v in self.cooldown.items() if v > now}
        available = available_percent(audit.system)
        summary = dict(enabled=True, state="observing", candidates=len(observed),
                       older_groups=len(observed) + sum(skipped.values()), skipped_groups=dict(skipped),
                       available_percent=available, pressure_threshold=PRESSURE_PERCENT,
                       quiet_groups=0, trimmed_processes=0, failed_requests=0)
        if not under_pressure(audit.system):
            summary["state"] = "enough_memory" if available is not None else "memory_unavailable"
            return summary
        if last is None or not MIN_QUIET <= now - last <= 420:
            return summary
        quiet = [key for key, (activity, _) in observed.items()
                 if previous.get(key) == activity and wall - key[2] >= MIN_AGE
                 and key not in self.cooldown]
        summary.update(state="no_eligible_groups", quiet_groups=len(quiet))
        if not quiet or not allowed():
            return summary

        # Re-read topology, identities and activity immediately before requesting any trim.
        system, rows = self.snapshot()
        if not under_pressure(system):
            summary["available_percent"] = available_percent(system)
            summary["state"] = "enough_memory" if summary["available_percent"] is not None else "memory_unavailable"
            return summary
        fresh = self._observe(analyze_codex_tree(system, rows, configured_servers=servers), servers, owner)
        used, count, requested = 0, 0, []
        for key in sorted(quiet, key=lambda k: k[2]):
            if count >= MAX_GROUPS or not allowed():
                break
            if key not in fresh or fresh[key][0] != self.previous[key]:
                continue
            activity, targets = fresh[key]
            size = sum(p.private_ws_bytes for p in targets)
            if used + size > BUDGET:
                continue
            self.cooldown[key] = now + COOLDOWN
            used += size
            count += 1
            for p in targets:
                if not allowed():
                    break
                if self.trim(p, activity[p.pid][2]):
                    requested.append(p)
                else:
                    summary["failed_requests"] += 1
        if not requested:
            if summary["failed_requests"]:
                summary["state"] = "request_failed"
            return summary

        after, current = self.snapshot()
        index = {(p.pid, p.creation_ts): p for p in current}
        pairs = [(p, index[(p.pid, p.creation_ts)]) for p in requested if (p.pid, p.creation_ts) in index]
        summary.update(state="trimmed", trimmed_processes=len(requested), measured_processes=len(pairs),
                       available_delta_mib=round((after.available_bytes - system.available_bytes) / MIB, 2))
        if pairs:
            before_mb = sum(p.private_ws_bytes for p, _ in pairs) / MIB
            after_mb = sum(p.private_ws_bytes for _, p in pairs) / MIB
            summary.update(before_mib=round(before_mb, 2), after_mib=round(after_mb, 2),
                           reduction_mib=round(before_mb - after_mb, 2),
                           commit_delta_mib=round(sum(q.commit_bytes - p.commit_bytes for p, q in pairs) / MIB, 2))
        return summary
