"""Unit tests for Codex process tree analysis and safe duplicate MCP wave reaping."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "plugins" / "codex-memory-guard"
sys.path.insert(0, str(ROOT / "scripts"))

from cmg.analyzer import analyze_codex_tree
from cmg.process_tree import ProcessInfo, SystemMemoryInfo
from cmg.reaper import plan_and_reap


def _proc(
    pid: int,
    ppid: int,
    name: str,
    cmd: str = "",
    cts: float = 1000.0,
    pws_mb: float = 50.0,
    ws_mb: float = 70.0,
    commit_mb: float = 80.0,
    cpu: float = 1.0,
) -> ProcessInfo:
    mb = 1024 * 1024
    return ProcessInfo(
        pid=pid,
        ppid=ppid,
        name=name,
        command_line=cmd,
        creation_ts=cts,
        private_ws_bytes=int(pws_mb * mb),
        working_set_bytes=int(ws_mb * mb),
        commit_bytes=int(commit_mb * mb),
        cpu_seconds=cpu,
        handles=100,
        threads=10,
    )


class TestAnalyzerAndReaper(unittest.TestCase):
    def test_packaged_codex_name_separates_desktop_renderer_and_server_thresholds(self):
        exe = r"C:\Program Files\WindowsApps\OpenAI.Codex_1.2.3.0_x64__example\app\Codex.exe"
        for binary in ("Codex.exe", "ChatGPT.exe"):
            with self.subTest(binary=binary):
                path = exe.replace(r"\app\Codex.exe", "\\app\\" + binary)
                rows = [_proc(11, 1, binary, f'"{path}"', pws_mb=1200),
                        _proc(12, 11, binary, f'"{path}" --type=renderer', pws_mb=1400),
                        _proc(13, 11, binary, f'"{path}" --type=utility', pws_mb=900),
                        _proc(14, 11, "codex.exe", "codex.exe app-server --listen stdio://", pws_mb=810),
                        _proc(15, 14, "node.exe", "node demo-mcp.js")]
                config = {"demo": {"command": "node", "args": ["demo-mcp.js"]}}
                report = analyze_codex_tree(self.sys_info, rows, config)
                self.assertEqual({p.pid for p in report.frontend_processes}, {11, 12, 13})
                self.assertEqual(report.to_dict()["frontend"]["renderer_count"], 1)
                self.assertEqual(report.app_server_pids, [14])
                self.assertEqual([w.root_pid for w in report.mcp_waves], [15])
                self.assertEqual(sum("app-server PID" in s for s in report.warnings), 1)
                self.assertFalse(any("Electron renderer" in s for s in report.warnings))
                rows[1].private_ws_bytes = 1600 * 1024 ** 2
                report = analyze_codex_tree(self.sys_info, rows, config)
                self.assertEqual(sum("Electron renderer PID 12" in s for s in report.warnings), 1)

    def test_cli_and_desktop_children_are_not_app_server_launches(self):
        shell = _proc(11, 1, "codex.exe", "codex.exe exec status", pws_mb=950)
        main = _proc(12, 1, "Codex.exe", "")
        main.executable_path = r"C:\WindowsApps\OpenAI.Codex_42\app\Codex.exe"
        renderer = _proc(13, 12, "Codex.exe", "Codex.exe --type=renderer")
        actual = _proc(14, 12, "codex.exe", "codex.exe -c feature=true app-server --listen stdio://")
        actual.executable_path = r"C:\WindowsApps\OpenAI.Codex_42\app\resources\codex.exe"
        rows = [shell, main, renderer, actual]
        rows += [_proc(i + 40, i, "node.exe", "node demo-mcp.js") for i in range(11, 15)]
        cfg = {"demo": {"command": "node", "args": ["demo-mcp.js"]}}
        report = analyze_codex_tree(self.sys_info, rows, cfg)
        self.assertEqual(len(report.tree_processes), len(rows))
        self.assertEqual({p.pid for p in report.frontend_processes}, {12, 13})
        self.assertEqual(report.app_server_pids, [14])
        self.assertEqual([w.root_pid for w in report.mcp_waves], [54])
        self.assertEqual(plan_and_reap(report, now_ts=self.now).total_processes_targeted, 0)

    def test_only_the_configured_launcher_and_argv_can_be_reaped(self):
        config = {"demo": {"command": "node", "args": ["server.js", "--bind", "127.0.0.1"]}}
        command = "node server.js --bind 127.0.0.1"
        procs = [_proc(10, 1, "codex.exe", "codex app-server"),
                 _proc(11, 10, "python.exe", "python -m http.server --bind 127.0.0.1"),
                 _proc(12, 10, "node.exe", "node other-server.js --bind 127.0.0.1"),
                 _proc(13, 10, "node.exe", "node other.js server.js --bind 127.0.0.1"),
                 _proc(14, 10, "cmd.exe", "cmd /c echo server.js"),
                 _proc(15, 14, "node.exe", command),
                 _proc(16, 10, "node.exe", command),
                 _proc(17, 10, "node.exe", command, cts=5000)]
        report = analyze_codex_tree(self.sys_info, procs, configured_servers=config)
        stopped = []
        plan_and_reap(report, apply=True, now_ts=self.now, only_servers=["demo"], cpu_sample_sec=.001,
                      cpu_sampler=lambda pids: dict.fromkeys(pids, 0),
                      terminator=lambda pid, force: stopped.append(pid) is None)
        self.assertEqual(stopped, [16])

    def test_unconfigured_ambiguous_disabled_or_disguised_launches_are_diagnostic_only(self):
        spec = {"command": "node", "args": ["demo-mcp.js"]}
        for config, argv in [({}, "node demo-mcp.js"),
                             ({"a": spec, "b": spec}, "node demo-mcp.js"),
                             ({"a": dict(spec, enabled=False)}, "node demo-mcp.js"),
                             ({"a": spec}, "node another-demo-mcp.js"),
                             ({"a": spec}, "node demo-mcp.js --different"),
                             ({"a": {"command": "node", "args": ["--help"]}}, "node --help")]:
            with self.subTest(config=config, argv=argv):
                procs = [_proc(10, 1, "codex.exe", "codex app-server"),
                         _proc(11, 10, "node.exe", argv), _proc(12, 10, "node.exe", argv, cts=5000)]
                report = analyze_codex_tree(self.sys_info, procs, configured_servers=config)
                self.assertEqual(plan_and_reap(report, now_ts=self.now).total_processes_targeted, 0)

    def test_heuristic_newer_group_cannot_displace_verified_latest(self):
        procs = [_proc(10, 1, "codex.exe", "codex app-server"),
                 _proc(11, 10, "node.exe", "node demo-mcp.js"),
                 _proc(12, 10, "python.exe", "python inspect.py demo-mcp.js", cts=5000)]
        cfg = {"demo-mcp.js": {"command": "node", "args": ["demo-mcp.js"]}}
        report = analyze_codex_tree(self.sys_info, procs, configured_servers=cfg)
        self.assertEqual(plan_and_reap(report, now_ts=self.now).total_processes_targeted, 0)

    def test_quoted_script_and_module_matches_are_exact(self):
        cfg = {"tools": {"command": "node.exe", "args": [r"C:\Example Tools\demo.js"]},
               "module": {"command": "python", "args": ["-m", "other.tools"]}}
        procs = [_proc(10, 1, "codex.exe", "codex app-server"),
                 _proc(11, 10, "node.exe", r'node "C:\Example Tools\demo.js"'),
                 _proc(12, 10, "python.exe", "python -m other.tools")]
        report = analyze_codex_tree(self.sys_info, procs, configured_servers=cfg)
        self.assertEqual({w.mcp_key for w in report.mcp_waves if not w.is_protected}, {"tools", "module"})

    @unittest.skipUnless(sys.platform == "win32", "Requires Windows process handles")
    def test_live_process_is_never_stopped_through_a_stale_snapshot(self):
        import os
        import subprocess
        import tempfile
        from dataclasses import replace
        from cmg import windows

        with tempfile.TemporaryDirectory() as tmp:
            tool = Path(tmp) / "test server.py"
            tool.write_text('import sys\nprint("ready",flush=True)\nsys.stdin.read()\n')
            argv = [sys.executable, str(tool)]
            config = {"example": {"command": argv[0], "args": argv[1:]}}
            with subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
                try:
                    self.assertEqual(child.stdout.readline().strip(), b"ready")
                    rows = {p.pid: p for p in windows.snapshot()[1]}
                    owner = replace(rows[os.getpid()], name="codex.exe", command_line="codex app-server")
                    proc = replace(rows[child.pid], command_line=subprocess.list2cmdline(argv),
                                   executable_path=sys.executable)
                    newer = replace(proc, pid=-1, creation_ts=proc.creation_ts + 10)

                    def run(snapshot):
                        report = analyze_codex_tree(self.sys_info, [owner, snapshot, newer], config)
                        return plan_and_reap(report, apply=True, min_age_sec=0, cpu_sample_sec=.03,
                                             now_ts=proc.creation_ts + 60, only_servers=["example"])

                    stale = run(replace(proc, creation_ts=proc.creation_ts - .001))
                    self.assertIsNone(child.poll())
                    self.assertEqual(stale.total_processes_stopped, 0)
                    self.assertIn("skip_unverified", [d.action for d in stale.decisions])
                    verified = run(proc)
                    if windows._ordinary_user(windows.w.HANDLE(-1)):
                        self.assertEqual(verified.total_processes_stopped, 1)
                        self.assertIsNotNone(child.wait(timeout=5))
                    else:
                        # An elevated Windows runner must never terminate a target.
                        self.assertEqual(verified.total_processes_stopped, 0)
                        self.assertIsNone(child.poll())
                finally:
                    if child.poll() is None:
                        child.stdin.close()
                        child.wait(timeout=5)

    @unittest.skipUnless(sys.platform == "win32", "Requires Windows process handles")
    def test_unknown_or_replaced_child_blocks_entire_live_tree(self):
        import os
        import subprocess
        from dataclasses import replace
        from cmg import windows

        # Both processes belong to the test. The child exits on parent pipe EOF.
        code = (
            "import subprocess,sys\n"
            "with subprocess.Popen([sys.executable, '-I', '-c', 'import sys;sys.stdin.read()'], "
            "stdin=subprocess.PIPE) as worker:\n"
            " print(worker.pid, flush=True)\n"
            " sys.stdin.read()\n"
            " worker.stdin.close()\n"
        )
        with subprocess.Popen([sys.executable, "-I", "-c", code], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) as root:
            try:
                leaf_pid = int(root.stdout.readline())
                rows = {p.pid: p for p in windows.snapshot()[1]}
                leaf, parent, owner = rows[leaf_pid], rows[root.pid], rows[os.getpid()]
                self.assertEqual(leaf.ppid, root.pid)
                seconds = windows.cpu_seconds([leaf.pid, parent.pid])
                self.assertIsNone(windows.terminate_verified_wave([parent], owner, seconds))
                stale = replace(leaf, creation_ts=leaf.creation_ts - 1)
                self.assertIsNone(windows.terminate_verified_wave([stale, parent], owner, seconds))
                self.assertIsNone(root.poll())
                self.assertEqual(set(windows.cpu_seconds(list(seconds))), {leaf.pid, parent.pid})
            finally:
                root.stdin.close()
                root.wait(timeout=5)

    def test_no_verified_handle_support_protects_the_candidate(self):
        from unittest.mock import patch
        report = analyze_codex_tree(self.sys_info, self.procs, configured_servers=self.cfg_servers)
        with patch("cmg.reaper.IS_WINDOWS", False):
            result = plan_and_reap(report, apply=True, now_ts=self.now, cpu_sample_sec=.001,
                                   cpu_sampler=lambda pids: dict.fromkeys(pids, 0))
        self.assertIn("skip_unverified", {d.action for d in result.decisions})
        self.assertEqual(result.total_processes_stopped, 0)

    def test_windows_wrappers_match_the_entire_configured_invocation(self):
        cfg = {"browser": {"command": "npx", "args": ["-y", "@example/mcp"]},
               "tools": {"command": "uvx.exe", "args": ["--python", r"C:\Tools\python.exe", "test-mcp"]}}
        launch = r'cmd.exe /e:ON /v:OFF /d /c ""C:\Program Files\npx.cmd" -y @example/mcp"'
        procs = [_proc(10, 1, "codex.exe", "codex app-server"),
                 _proc(11, 10, "cmd.exe", launch),
                 _proc(12, 10, "cmd.exe", launch.replace(" -y", " & echo -y")),
                 _proc(13, 10, "uvx.exe", r'uvx.exe --python "C:\Tools\python.exe" test-mcp'),
                 _proc(14, 10, "uvx.exe", r'uvx.exe --python "C:\Tools\python.exe" other-mcp')]
        report = analyze_codex_tree(self.sys_info, procs, configured_servers=cfg)
        self.assertEqual({w.root_pid: w.mcp_key for w in report.mcp_waves if not w.is_protected},
                         {11: "browser", 13: "tools"})

    def test_empty_server_scope_never_broadens_to_all_servers(self):
        import io
        from contextlib import redirect_stderr
        import codex_memory_guard as cli
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cli.build_parser().parse_args(["reap", "--apply", "--servers"])
        report = analyze_codex_tree(self.sys_info, self.procs, configured_servers=self.cfg_servers)
        self.assertFalse(plan_and_reap(report, only_servers=[], now_ts=self.now).target_decisions)

    def test_nested_backend_owns_its_tools_once(self):
        for parent, nested in [(50, 64), (64, 50)]:
            with self.subTest(parent=parent):
                procs = [_proc(parent, 1, "codex.exe", "codex app-server"),
                         _proc(60, parent, "fastsh.exe", "fastsh.exe"),
                         _proc(nested, 60, "codex.exe", "codex app-server"),
                         _proc(75, nested, "node.exe", "node /example/tools/server.js")]
                report = analyze_codex_tree(self.sys_info, procs, configured_servers=self.cfg_servers)
                self.assertEqual([(w.parent_pid, w.pids) for w in report.mcp_waves], [(nested, [75])])

    def test_child_arguments_do_not_override_dedicated_server(self):
        config = {"blender": {"command": "uvx.exe", "args": ["blender-mcp"]},
                  "fastsh": {"command": "fastsh.exe"}}
        procs = [_proc(5, 1, "codex.exe", "codex app-server"),
                 _proc(6, 5, "fastsh.exe", "fastsh.exe"),
                 _proc(7, 6, "python.exe", "inspect blender-mcp")]
        report = analyze_codex_tree(self.sys_info, procs, configured_servers=config)
        self.assertEqual(list(report.waves_by_key()), ["fastsh"])

    def test_audit_output_and_share_report_omit_argv(self) -> None:
        import io
        import json
        from contextlib import redirect_stdout
        from unittest.mock import patch

        import codex_memory_guard as cli

        self.procs[-1].command_line += " --example-private-value private-report-marker"
        for flag in ("--json", "--share"):
            with self.subTest(flag=flag), patch.object(cli, "take_snapshot", return_value=(self.sys_info, self.procs)), \
                 patch.object(cli, "load_config", return_value={"mcp_servers": self.cfg_servers}), \
                 redirect_stdout(io.StringIO()) as stream:
                args = cli.build_parser().parse_args(["audit", flag])
                self.assertEqual(args.func(args), 0)
                raw = stream.getvalue()
                self.assertNotIn("private-report-marker", raw)
                self.assertNotIn('"command_line"', raw)
                data = json.loads(raw)
                if flag == "--share":
                    self.assertEqual(set(data), {"version", "codex_tree", "mcp_summary"})
                    self.assertNotIn("sample-tools", raw)
                    self.assertNotIn('"pid"', raw)
                    self.assertTrue(all(isinstance(v, (int, float)) for v in data["codex_tree"].values()))
                    self.assertTrue(all(isinstance(v, (int, float)) for v in data["mcp_summary"].values()))
                else:
                    self.assertIn("sample-tools", data["mcp_summary"]["groups"])

    def test_incomplete_cpu_samples_keep_the_candidate(self) -> None:
        report = analyze_codex_tree(self.sys_info, self.procs, configured_servers=self.cfg_servers)
        result = plan_and_reap(
            report, apply=True, now_ts=10000, min_age_sec=600, cpu_sample_sec=0.001,
            cpu_sampler=lambda ids: {}, terminator=lambda pid, force: self.fail("Unverified process was targeted"),
        )
        self.assertIn("skip_unverified", {decision.action for decision in result.decisions})
        self.assertEqual(result.total_processes_stopped, 0)

    def setUp(self) -> None:
        self.now = 10_000.0
        self.sys_info = SystemMemoryInfo(
            total_bytes=32 * 1024 ** 3,
            available_bytes=6 * 1024 ** 3,
            used_bytes=26 * 1024 ** 3,
        )
        self.cfg_servers = {
            "playwright": {"command": "npx", "args": ["-y", "@playwright/mcp@latest"]},
            "context7": {"command": "npx", "args": ["-y", "@upstash/context7-mcp"]},
            "sample-tools": {"command": "/example/bin/node", "args": ["/example/tools/server.js"]},
        }

        self.procs = [
            # Unrelated process
            _proc(500, 1, "explorer.exe", "C:\\Windows\\explorer.exe", cts=100.0, pws_mb=200),
            # Codex Electron desktop frontend + renderer + node service
            _proc(1000, 500, "ChatGPT.exe", '"C:\\Program Files\\WindowsApps\\OpenAI.Codex\\app\\ChatGPT.exe"', cts=1000.0, pws_mb=400),
            _proc(1001, 1000, "ChatGPT.exe", '"...\\OpenAI.Codex\\app\\ChatGPT.exe" --type=renderer', cts=1001.0, pws_mb=1800),
            _proc(1002, 1000, "ChatGPT.exe", '"...\\OpenAI.Codex\\app\\ChatGPT.exe" --type=utility --utility-sub-type=node.mojom.NodeService', cts=1002.0, pws_mb=120),
            # Codex Rust app-server
            _proc(2000, 1002, "codex.exe", "codex.exe app-server", cts=1005.0, pws_mb=950),
            # Protected children of codex.exe: node_repl owning a nested codex.exe, app-tools, code-mode-host
            _proc(2100, 2000, "node_repl.exe", "node_repl.exe --req", cts=1010.0, pws_mb=15),
            _proc(2101, 2100, "codex.exe", "codex.exe app-server --listen stdio://", cts=9900.0, pws_mb=25),
            _proc(2110, 2000, "cmd.exe", "cmd.exe /d /s /c call ./scripts/launch_codex_app_tools_mcp.cmd ./server.mjs", cts=1010.0, pws_mb=2),
            _proc(2111, 2110, "node.exe", "node ./server.mjs", cts=1011.0, pws_mb=30),
            _proc(2120, 2000, "codex-code-mode-host.exe", "codex-code-mode-host.exe --listen grpc", cts=1010.0, pws_mb=10),
            # Playwright Wave 1 (OLD, idle -> should be reaped)
            _proc(3000, 2000, "cmd.exe", 'cmd.exe /c ""C:\\Example\\npx.cmd" -y @playwright/mcp@latest"', cts=2000.0, pws_mb=1),
            _proc(3001, 3000, "node.exe", "node npx-cli.js -y @playwright/mcp@latest", cts=2001.0, pws_mb=55),
            _proc(3002, 3001, "cmd.exe", "cmd.exe /c playwright-mcp", cts=2002.0, pws_mb=1),
            _proc(3003, 3002, "node.exe", "node cli.js", cts=2003.0, pws_mb=60),
            _proc(3004, 3000, "conhost.exe", "conhost.exe 0x4", cts=2000.0, pws_mb=5),
            # Playwright Wave 2 (OLD, but ACTIVE CPU -> must be skipped!)
            _proc(3100, 2000, "cmd.exe", 'cmd.exe /c ""C:\\Example\\npx.cmd" -y @playwright/mcp@latest"', cts=5000.0, pws_mb=1),
            _proc(3101, 3100, "node.exe", "node npx-cli.js -y @playwright/mcp@latest", cts=5001.0, pws_mb=55),
            # Playwright Wave 3 (NEWEST -> must be kept!)
            _proc(3200, 2000, "cmd.exe", 'cmd.exe /c ""C:\\Example\\npx.cmd" -y @playwright/mcp@latest"', cts=9500.0, pws_mb=1),
            _proc(3201, 3200, "node.exe", "node npx-cli.js -y @playwright/mcp@latest", cts=9501.0, pws_mb=55),
            # sample-tools Wave 1 (OLD -> should be reaped)
            _proc(4000, 2000, "node.exe", "/example/bin/node /example/tools/server.js", cts=3000.0, pws_mb=52),
            # sample-tools Wave 2 (RECENT, age=200s < min_age=600 -> kept even though not latest!)
            _proc(4100, 2000, "node.exe", "/example/bin/node /example/tools/server.js", cts=9800.0, pws_mb=52),
            # sample-tools Wave 3 (NEWEST -> kept!)
            _proc(4200, 2000, "node.exe", "/example/bin/node /example/tools/server.js", cts=9950.0, pws_mb=52),
        ]

    def test_audit_detects_waves_and_warnings(self) -> None:
        report = analyze_codex_tree(self.sys_info, self.procs, configured_servers=self.cfg_servers)
        grouped = report.waves_by_key()

        self.assertIn("playwright", grouped)
        self.assertEqual(len(grouped["playwright"]), 3)
        self.assertEqual([w.root_pid for w in grouped["playwright"]], [3200, 3100, 3000])
        self.assertTrue(grouped["playwright"][0].uses_npx_wrapper)

        self.assertIn("sample-tools", grouped)
        self.assertEqual(len(grouped["sample-tools"]), 3)
        self.assertFalse(grouped["sample-tools"][0].uses_npx_wrapper)

        # Renderer (1800 MB) and app-server (950 MB) warnings triggered
        warn_text = "\n".join(report.warnings)
        self.assertIn("renderer PID 1001", warn_text)
        self.assertIn("app-server PID 2000", warn_text)

    def test_reaper_protects_latest_recent_protected_and_active_cpu(self) -> None:
        report = analyze_codex_tree(self.sys_info, self.procs, configured_servers=self.cfg_servers)

        # Simulate CPU sampler where PID 3101 (Wave 2 of playwright) is actively burning CPU
        sample_calls = [0]

        def fake_sampler(pids):
            sample_calls[0] += 1
            if sample_calls[0] == 1:
                return {p: 10.0 for p in pids}
            return {p: (10.5 if p == 3101 else 10.0) for p in pids}

        killed_order = []

        def fake_terminator(pid, force):
            killed_order.append(pid)
            return True

        res = plan_and_reap(
            report,
            apply=True,
            keep_latest=1,
            min_age_sec=600.0,
            cpu_sample_sec=0.01,
            now_ts=self.now,
            cpu_sampler=fake_sampler,
            terminator=fake_terminator,
        )

        actions = {d.root_pid: d.action for d in res.decisions}
        # Protected app-tools never reaped
        if 2110 in actions:
            self.assertEqual(actions[2110], "keep_protected")
        # Latest kept
        self.assertEqual(actions[3200], "keep_latest")
        self.assertEqual(actions[4200], "keep_latest")
        # Recent kept (age 200 < 600)
        self.assertEqual(actions[4100], "keep_recent")
        # Active CPU skipped
        self.assertEqual(actions[3100], "skip_active_cpu")
        # Stale idle reaped
        self.assertEqual(actions[3000], "reaped")
        self.assertEqual(actions[4000], "reaped")

        # Verify post-order termination for Wave 3000: deepest child 3003 killed before parent 3002 -> 3001 -> 3000
        self.assertLess(killed_order.index(3003), killed_order.index(3002))
        self.assertLess(killed_order.index(3002), killed_order.index(3001))
        self.assertLess(killed_order.index(3001), killed_order.index(3000))
        # Protected core PIDs never touched
        for protected_pid in (1000, 1001, 2000, 2100, 2101, 2110, 2111, 2120, 3100, 3101, 3200, 4100, 4200):
            self.assertNotIn(protected_pid, killed_order)


if __name__ == "__main__":
    unittest.main()
