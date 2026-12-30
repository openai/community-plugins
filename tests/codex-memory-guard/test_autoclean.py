"""Auto Clean uses two observations, a live recheck and a measured result."""

import copy
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch


REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "plugins" / "codex-memory-guard"
sys.path.insert(0, str(ROOT / "scripts"))

import codex_memory_guard as cli
from cmg import autoclean, watch
from cmg.analyzer import analyze_codex_tree
from cmg.process_tree import ProcessInfo, SystemMemoryInfo

MIB = 1024 ** 2
SERVERS = {"example": {"command": "node", "args": ["example-server.js"]}}


def proc(pid, parent, name, args="", size=45):
    return ProcessInfo(pid, parent, name, name + " " + args, float(pid),
                       size * MIB, (size + 10) * MIB, 70 * MIB, 3.0, executable_path=name)


class TestAutoClean(unittest.TestCase):
    def setUp(self):
        self.system = SystemMemoryInfo(1000 * MIB, 100 * MIB, 900 * MIB)
        self.rows = [proc(100, 1, "ChatGPT.exe", "OpenAI.Codex"),
                     proc(101, 100, "codex.exe", "app-server")]
        self.rows += [proc(i, 101, "node.exe", "example-server.js") for i in (110, 120, 130)]
        self.io = (0, 0, 10, 11)
        self.trimmed = []
        self.cleaner = autoclean.AutoClean(read_io=lambda p: self.io, trim=self.trim,
                                           snapshot=lambda: (self.system, self.rows))

    def trim(self, p, io):
        self.assertEqual(io, self.io)
        self.trimmed.append(p.pid)
        self.rows = copy.deepcopy(self.rows)
        next(q for q in self.rows if q.pid == p.pid).private_ws_bytes = MIB
        return True

    def run_cycle(self, now=180, age=600, owner=100, allowed=True):
        report = analyze_codex_tree(self.system, self.rows, configured_servers=SERVERS)
        return self.cleaner.cycle(report, SERVERS, owner, now=now, wall=110 + age, allowed=lambda: allowed)

    def test_measures_private_ws_separately_from_commit_and_system_memory(self):
        self.assertEqual(self.run_cycle(now=0)["state"], "observing")
        result = self.run_cycle()
        self.assertEqual(self.trimmed, [110])
        self.assertEqual(result["reduction_mib"], 44)
        self.assertEqual(result["commit_delta_mib"], 0)
        self.assertEqual(result["available_delta_mib"], 0)
        self.assertNotIn("example-server", json.dumps(result))
        self.assertNotIn("node.exe", json.dumps(result))

    def test_status_tracks_pressure_recheck_and_missing_system_memory(self):
        self.run_cycle(now=0)
        enough = SystemMemoryInfo(1000 * MIB, 150 * MIB, 850 * MIB)
        self.cleaner.snapshot = lambda: (enough, self.rows)
        result = self.run_cycle()
        self.assertEqual((result["state"], result["available_percent"]), ("enough_memory", 15.0))
        self.system.available_bytes = 0
        result = self.run_cycle(now=360)
        self.assertEqual((result["state"], result["available_percent"]), ("memory_unavailable", None))
        self.assertFalse(self.trimmed)

    def test_low_memory_notification_explains_zero_candidates(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(watch, "load_config", return_value={"mcp_servers": SERVERS}), \
                patch.object(watch, "take_snapshot", return_value=(self.system, self.rows)), \
                patch.object(watch, "_send_windows_balloon", return_value="submitted") as send:
            self.rows.append(proc(150, 110, "chrome.exe"))
            result = watch.run_watch_cycle(desktop_pid=100, cleaner=self.cleaner, allowed=lambda: True,
                                           notify=True, state_dir=Path(tmp))
            self.assertEqual(result["auto_clean"]["candidates"], 0)
            self.assertIn("No groups passed initial checks", send.call_args.args[1])
            self.assertNotIn("chrome", send.call_args.args[1])
            self.assertFalse(self.trimmed)

    def test_status_explains_skipped_groups_without_disclosing_tool_details(self):
        self.system.available_bytes = 250 * MIB
        self.rows.extend([proc(140, 101, "node.exe", "example-server.js", size=1),
                          proc(150, 101, "node.exe", "example-server.js"),
                          proc(160, 101, "node.exe", "example-server.js"),
                          proc(170, 120, "chrome.exe")])
        self.rows[4].private_ws_bytes = MIB
        result = self.run_cycle()
        self.assertEqual(result["older_groups"], 5)
        self.assertEqual(result["available_percent"], 25)
        self.assertEqual(result["candidates"], 1)
        self.assertEqual(result["skipped_groups"], {"protected": 1, "recent": 1, "small": 2})
        self.assertFalse(self.trimmed)
        self.assertNotIn("example-server", json.dumps(result))
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as output, \
                patch.object(watch, "load_config", return_value={"mcp_servers": SERVERS}), \
                patch.object(watch, "take_snapshot", return_value=(self.system, self.rows)):
            watch.run_watch_cycle(desktop_pid=100, cleaner=self.cleaner, allowed=lambda: True, state_dir=Path(tmp))
            cli.main(["watch", "--state-dir", tmp, "status"])
            report = output.getvalue()
            self.assertIn("25.00%", report)
            self.assertIn("below 15%", report)
            self.assertIn("5 older groups", report)
            self.assertIn("2 below 16 MiB", report)
            self.assertNotIn("example-server", report)
            self.assertNotIn("chrome.exe", report)

    def test_skip_totals_include_failed_activity_reads_and_unverified_launches(self):
        self.io = None
        result = self.run_cycle()
        self.assertEqual(result["skipped_groups"], {"recent": 1, "unreadable": 1})
        result = self.run_cycle(owner=999)
        self.assertEqual(result["skipped_groups"], {"unverified": 2})
        self.assertEqual(result["candidates"], 0)
        self.assertEqual(result["older_groups"], 2)
        self.assertFalse(self.trimmed)

    def test_recent_pressure_and_short_observations_are_skipped(self):
        for seconds, age, available in [(119, 600, 100), (180, 599, 100),
                                        (180, 600, 150), (180, 600, 0), (999, 600, 100)]:
            with self.subTest(seconds=seconds, age=age, available=available):
                self.setUp()
                self.run_cycle(now=0)
                self.system.available_bytes = available * MIB
                self.run_cycle(now=seconds, age=age)
                self.assertFalse(self.trimmed)

    def test_stale_identity_new_children_io_or_cpu_stop_a_trim(self):
        for reason in ("reused", "io", "cpu", "browser", "unknown", "missing", "disabled", "command", "path"):
            with self.subTest(reason=reason):
                self.setUp()
                self.run_cycle(now=0)
                if reason == "reused":
                    self.rows[2].creation_ts += 1
                elif reason == "io":
                    self.io = (1, 1, 20, 24)
                elif reason == "cpu":
                    self.rows[2].cpu_seconds += 0.001
                elif reason == "browser":
                    self.rows.append(proc(140, 110, "chrome.exe"))
                elif reason == "unknown":
                    self.io = None
                elif reason == "missing":
                    self.rows[2].command_line = ""
                elif reason == "command":
                    self.rows[2].command_line += " --another-profile"
                elif reason == "path":
                    self.rows[2].executable_path = "alternate/node.exe"
                self.run_cycle(allowed=reason != "disabled")
                self.assertFalse(self.trimmed)

    def test_live_recheck_and_disappearing_process(self):
        self.run_cycle(now=0)
        late = copy.deepcopy(self.rows)
        late[2].cpu_seconds += 1
        self.cleaner.snapshot = lambda: (self.system, late)
        self.run_cycle()
        self.assertEqual(self.trimmed, [])
        self.cleaner.snapshot = lambda: (self.system, self.rows)
        self.cleaner.trim = lambda p, io: self.rows.pop(2) is not None
        result = self.run_cycle(now=360)
        self.assertEqual(result["measured_processes"], 0)
        self.assertNotIn("reduction_mib", result)

    def test_same_desktop_and_same_backend_are_required(self):
        self.run_cycle(now=0, owner=999)
        self.run_cycle(owner=999)
        self.rows.append(proc(102, 100, "codex.exe", "app-server"))
        self.rows[2].ppid = 102
        self.run_cycle(now=360)
        self.run_cycle(now=540)
        self.assertEqual(self.trimmed, [])

    def test_heavy_and_unknown_descendants_block_entire_group(self):
        for name in ("chrome.exe", "ssh.exe", "powershell.exe", "unknown.exe", "git.exe"):
            with self.subTest(name=name):
                self.setUp()
                self.rows.append(proc(140, 110, name))
                self.run_cycle(now=0)
                self.run_cycle()
                self.assertFalse(self.trimmed)

    def test_budget_limits_and_cooldown(self):
        self.rows += [proc(i, 101, "node.exe", "example-server.js") for i in (140, 150, 160)]
        for p in self.rows[2:]:
            p.private_ws_bytes = 110 * MIB
        self.run_cycle(now=0, age=1800)
        self.run_cycle(now=180, age=1800)
        self.assertEqual(self.trimmed, [110, 120])
        for p in self.rows[2:]:
            p.private_ws_bytes = 110 * MIB
        self.run_cycle(now=360, age=1800)
        self.assertEqual(self.trimmed, [110, 120, 130, 140])

    def test_corrupt_opt_in_cannot_enable_cleaning(self):
        with tempfile.TemporaryDirectory() as d:
            state = Path(d)
            self.assertFalse(autoclean.setting(state))
            self.assertTrue(autoclean.setting(state, "enable"))
            (state / "auto-clean").write_text("true", encoding="ascii")
            self.assertFalse(autoclean.setting(state))
            self.assertFalse(autoclean.setting(state, "disable"))

    def test_desktop_never_applies_reaper_and_throttles_per_alert_type(self):
        alerts = {}
        with tempfile.TemporaryDirectory() as d, \
                patch.object(watch, "load_config", return_value={"mcp_servers": SERVERS}), \
                patch.object(watch, "take_snapshot", side_effect=lambda: (self.system, self.rows)), \
                patch.object(watch, "plan_and_reap", wraps=watch.plan_and_reap) as reap, \
                patch.object(watch, "_send_windows_balloon", return_value="submitted") as send:
            def cycle():
                return watch.run_watch_cycle(desktop_pid=100, auto_reap=True, notify=True, state_dir=Path(d),
                                             alerts=alerts, cleaner=self.cleaner, allowed=lambda: True)

            first = cycle()
            self.assertFalse(reap.call_args.kwargs["apply"])
            self.assertEqual(first["notification"], "submitted")
            self.assertEqual(cycle()["notification"], "cooldown")
            self.cleaner.previous_at -= 180
            result = cycle()
            self.assertEqual(result["last_cleanup"]["trimmed_processes"], 1)
            self.assertEqual(send.call_count, 2)
            self.assertEqual(cycle()["last_cleanup"], result["last_cleanup"])
            self.assertEqual(cycle()["last_alert"]["delivery"], "submitted")

    @unittest.skipUnless(os.name == "nt", "Windows CLI integration")
    def test_install_only_enables_after_verified_activation(self):
        with tempfile.TemporaryDirectory() as d, patch.object(cli, "install_plugin", return_value={}), \
                patch.object(cli, "default_watch_dir", return_value=Path(d)), \
                patch("cmg.activation.configure") as configure, redirect_stdout(io.StringIO()):
            cli.main(["install", "--json"])
            configure.assert_not_called()
            self.assertFalse(autoclean.setting(Path(d)))
            configure.return_value = {"enabled": False}
            with self.assertRaises(SystemExit):
                cli.main(["install", "--auto-clean", "--json"])
            self.assertFalse(autoclean.setting(Path(d)))
            configure.return_value = {"enabled": True}
            self.assertEqual(cli.main(["install", "--auto-clean", "--json"]), 0)
            self.assertTrue(autoclean.setting(Path(d)))

    @unittest.skipUnless(os.name == "nt", "Windows CLI integration")
    def test_auto_clean_setting_does_not_change_termination_or_registration(self):
        with tempfile.TemporaryDirectory() as d, patch("cmg.activation.configure") as configure:
            for action, enabled in [("status", False), ("enable", True), ("status", True), ("disable", False)]:
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(cli.main(["watch", "--state-dir", d, "auto-clean", action]), 0)
                data = json.loads(out.getvalue())
                self.assertIs(data["enabled"], enabled)
                self.assertFalse(data["terminates_processes"])
            configure.assert_not_called()
