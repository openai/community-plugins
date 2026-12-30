"""Regression cases from the native marketplace review."""

import json
import os
import concurrent.futures
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "plugins" / "codex-memory-guard"
sys.path.insert(0, str(ROOT / "scripts"))

from cmg import mux
from cmg.doctor import resolve_npm_bin_entrypoint, run_doctor
from cmg.toml_edit import load_config, parse_toml, upsert_section_keys


class PersistenceTests(unittest.TestCase):
    def test_comment_on_an_array_element_cannot_drop_following_keys(self):
        original = ('[mcp_servers.demo]\r\nargs = [\r\n  "a#b", # [do not count ]\r\n'
                    '  "c", # more\r\n]\r\nenabled = false\r\nstartup_timeout_sec = 90\r\n'
                    '# preserved\r\n[plugins."another@personal"]\r\nenabled = true\r\n')
        output = upsert_section_keys(original, ["mcp_servers", "demo"], {"args": ["new"]})
        expected = parse_toml(original)
        expected["mcp_servers"]["demo"]["args"] = ["new"]
        self.assertEqual(parse_toml(output), expected)
        self.assertIn("enabled = false\r\nstartup_timeout_sec = 90\r\n# preserved", output)

    def test_only_javascript_bins_allow_direct_node_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            nm = Path(tmp) / "node_modules"
            pkg = nm / "demo-mcp"
            pkg.mkdir(parents=True)
            meta = pkg / "package.json"
            cfg = Path(tmp) / "config.toml"
            cases = [
                ("worker.sh", b"#!/bin/sh\necho demo\n", False),
                ("worker.js", b"#!/usr/bin/python3\nprint('example')\n", False),
                ("worker", b"#!/usr/bin/env node --no-warnings\n", False),
                ("worker", b"#!/usr/bin/env nodejs\n", False),
                ("worker", b"#!/usr/bin/env node\nvoid 0\n", True),
                ("worker.cjs", b"#!/usr/bin/node\nvoid 0\n", True),
                ("worker.mjs", b"export default 42\n", True),
                ("worker.exe", b"MZ\0example", False),
                ("worker.js", b"\x7fELF\x02\x01\x00", False),
                ("worker", b"echo demo", False),
            ]
            for name, code, supported in cases:
                with self.subTest(name=name, prefix=code[:32]):
                    entry = pkg / name
                    entry.write_bytes(code)
                    meta.write_text(json.dumps({"name": "demo-mcp", "bin": name}))
                    cfg.write_text('[mcp_servers.demo]\ncommand = "npx"\nargs = ["demo-mcp","--stdio"]\n')
                    before = cfg.read_bytes()
                    spec = load_config(cfg)["mcp_servers"]["demo"]
                    backend = mux.SharedMcpBackend("demo", spec)
                    with patch("cmg.doctor._candidate_node_modules_roots", return_value=[nm]), \
                            patch("cmg.mux.shutil.which", side_effect=lambda s: "node" if s.startswith("node") else s):
                        command = backend._build_launch_command()[0]
                    result = run_doctor(cfg, fix_npx=True, search_roots=[nm], node_exe="node")
                    if supported:
                        self.assertEqual(command, ["node", str(entry.resolve()), "--stdio"])
                        self.assertEqual(len(result.applied_fixes), 1)
                    else:
                        self.assertEqual(command, ["npx", "demo-mcp", "--stdio"])
                        self.assertEqual(result.applied_fixes, [])
                        self.assertEqual(cfg.read_bytes(), before)

    def test_project_bin_wins_over_an_identical_global_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            global_root = base / "global" / "node_modules"
            global_pkg = global_root / "demo-mcp"
            global_pkg.mkdir(parents=True)
            project = base / "local"
            nested = project / "src"
            nested.mkdir(parents=True)
            meta = {"name": "demo-mcp", "version": "1.0.0", "bin": {"demo-mcp": "./entry.js"}}
            for folder, source in ((global_pkg, "other"), (project, "project")):
                (folder / "package.json").write_text(json.dumps(meta))
                (folder / "entry.js").write_text(f"console.log('{source}')")
            self.assertFalse((project / "node_modules").exists())
            cfg = base / "config.toml"
            cfg.write_text('[mcp_servers.demo]\ncommand = "npx"\nargs = ["demo-mcp","--stdio"]\n')
            original = cfg.read_bytes()
            spec = load_config(cfg)["mcp_servers"]["demo"]
            with patch.object(Path, "cwd", return_value=nested):
                report = run_doctor(cfg, fix_npx=True, search_roots=[global_root], node_exe="node")
            self.assertEqual(report.applied_fixes, [])
            self.assertEqual(cfg.read_bytes(), original)
            backend = mux.SharedMcpBackend("demo", dict(spec, client_cwd=str(nested)))
            with patch("cmg.doctor._candidate_node_modules_roots", return_value=[global_root]), \
                    patch("cmg.mux.shutil.which", side_effect=lambda name, **kw: name):
                cmd, _, cwd = backend._build_launch_command()
            self.assertEqual(cmd, ["npx", "demo-mcp", "--stdio"])
            self.assertEqual(cwd, str(nested))

    def test_local_npm_selection_is_checked_before_global_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cfg = base / "config.toml"
            cfg.write_text('[mcp_servers.demo]\ncommand = "npx"\nargs = ["demo-mcp"]\n')
            before = cfg.read_bytes()
            for manifest in ['{"name":"demo-mcp","bin":"entry.js"}', '{"directories":{"bin":"bin"}}',
                             '{"workspaces":["packages/*"]}', '{invalid']:
                with self.subTest(manifest=manifest), patch.object(Path, "cwd", return_value=base), \
                        patch("cmg.doctor.install_npm_package_globally", return_value=(False, "")) as install:
                    (base / "package.json").write_text(manifest)
                    report = run_doctor(cfg, fix_npx=True, install_global=True, search_roots=[], node_exe="node")
                    install.assert_not_called()
                    self.assertEqual(report.applied_fixes, [])
                    self.assertEqual(before, cfg.read_bytes())

    def test_explicit_npx_executable_keeps_both_original_launchers(self):
        with tempfile.TemporaryDirectory() as tmp:
            nm = Path(tmp) / "node_modules"
            pkg = nm / "demo-mcp"
            pkg.mkdir(parents=True)
            (pkg / "package.json").write_text('{"name":"demo-mcp","version":"1.0.0","bin":"cli.js"}')
            (pkg / "cli.js").write_text("void 0;")
            cfg = Path(tmp) / "config.toml"
            for flags in (["--package", "demo-mcp"], ["-p", "demo-mcp"], ["--package=demo-mcp"],
                          ["-p=demo-mcp"], ["--prefix", "elsewhere"], ["--call"]):
                args = [*flags, "demo-mcp", "--stdio"]
                with self.subTest(flags=flags):
                    cfg.write_text('[mcp_servers.demo]\ncommand = "npx"\nargs = ' + json.dumps(args) + "\n")
                    before = cfg.read_bytes()
                    with patch("cmg.doctor.install_npm_package_globally") as install:
                        result = run_doctor(cfg, fix_npx=True, install_global=True, search_roots=[nm], node_exe="node")
                        install.assert_not_called()
                    self.assertEqual(result.applied_fixes, [])
                    self.assertEqual(before, cfg.read_bytes())
                    backend = mux.SharedMcpBackend("demo", load_config(cfg)["mcp_servers"]["demo"])
                    with patch("cmg.doctor._candidate_node_modules_roots", return_value=[nm]), \
                            patch("cmg.mux.shutil.which", side_effect=lambda x: x):
                        self.assertEqual(backend._build_launch_command()[0], ["npx", *args])

    def test_pinned_entrypoint_requires_matching_name_version_and_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            modules = [Path(tmp) / k for k in ("first", "second", "third")]
            for root, name, version in zip(modules, ("@suite/demo", "other", "@suite/demo"),
                                           ("2.0.0", "1.0.0", "1.0.0")):
                package = root / "@suite/demo"
                package.mkdir(parents=True)
                (package / "entry.js").write_text("void 0;")
                (package / "package.json").write_text(
                    json.dumps({"name": name, "version": version, "bin": "./entry.js"}))
            self.assertEqual(resolve_npm_bin_entrypoint("@suite/demo@1.0.0", modules),
                             (modules[2] / "@suite/demo/entry.js").resolve())
            for spec in ("@suite/demo@latest", "@suite/demo@^1", "@suite/demo@1.0.1"):
                self.assertIsNone(resolve_npm_bin_entrypoint(spec, modules))
            self.assertIsNone(resolve_npm_bin_entrypoint("@suite/demo@1.0.0", modules[:2]))

    def test_unverifiable_version_leaves_doctor_and_mux_launchers_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            nm = Path(tmp) / "node_modules"
            pkg = nm / "demo-mcp"
            pkg.mkdir(parents=True)
            (pkg / "package.json").write_text('{"name":"demo-mcp","version":"2.0.0","bin":"server.js"}')
            (pkg / "server.js").write_text("void 0;")
            cfg = Path(tmp) / "config.toml"
            cfg.write_text('[mcp_servers.demo]\ncommand = "npx"\nargs = ["-y", "demo-mcp@1.0.0"]\n')
            before = cfg.read_bytes()
            result = run_doctor(cfg, fix_npx=True, search_roots=[nm], node_exe="node")
            self.assertEqual([], result.applied_fixes)
            self.assertEqual(before, cfg.read_bytes())
            backend = mux.SharedMcpBackend("demo", load_config(cfg)["mcp_servers"]["demo"])
            with patch("cmg.doctor._candidate_node_modules_roots", return_value=[nm]), \
                    patch("cmg.mux.shutil.which", side_effect=lambda x: x):
                self.assertEqual(backend._build_launch_command()[0], ["npx", "-y", "demo-mcp@1.0.0"])


class MuxLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.backend = mux.SharedMcpBackend("demo", {})
        self.one, self.two = Mock(client_id=1), Mock(client_id=2)
        self.backend.ensure_started = Mock()
        self.backend._write_backend = Mock(return_value=True)
        self.backend.attach_client(self.one)
        self.backend.attach_client(self.two)

    def test_callback_has_one_owner_and_accepts_only_one_reply(self):
        b = self.backend
        b.handle_client_message(self.two, {"method": "tools/call", "id": "tool"})
        request = {"jsonrpc": "2.0", "id": "server-id", "method": "elicitation/create",
                   "params": {"message": "fixture"}}
        b._dispatch_backend_message(request)
        self.one.send_json.assert_not_called()
        self.two.send_json.assert_called_once()
        forwarded = self.two.send_json.call_args.args[0]
        self.assertEqual(forwarded["method"], request["method"])
        self.assertNotEqual(forwarded["id"], request["id"])
        reply = {"jsonrpc": "2.0", "id": forwarded["id"], "result": {"action": "decline"}}
        b._write_backend.reset_mock()
        b.handle_client_message(self.one, reply)
        b._write_backend.assert_not_called()
        b.handle_client_message(self.two, reply)
        b.handle_client_message(self.two, reply)
        b._write_backend.assert_called_once_with({**reply, "id": "server-id"})

    def test_ambiguous_request_never_reaches_either_chat(self):
        b = self.backend
        for c in (self.one, self.two):
            b.handle_client_message(c, {"method": "tools/call", "id": 7})
        b._write_backend.reset_mock()
        b._dispatch_backend_message({"jsonrpc": "2.0", "method": "sampling/createMessage", "id": 0})
        self.one.send_json.assert_not_called()
        self.two.send_json.assert_not_called()
        b._write_backend.assert_called_once()
        err = b._write_backend.call_args.args[0]
        self.assertEqual(err["id"], 0)
        self.assertIn("error", err)
        b._dispatch_backend_message({"method": "notifications/tools/list_changed"})
        self.one.send_json.assert_called_once()
        self.two.send_json.assert_called_once()

    def test_initial_roots_reply_stays_with_its_owner_until_disconnect(self):
        b = self.backend
        b.handle_client_message(self.one, {"id": 1, "method": "tools/call"})
        call = b._write_backend.call_args.args[0]["id"]
        b._dispatch_backend_message({"method": "roots/list", "id": "first"})
        rid = self.one.send_json.call_args.args[0]["id"]
        reply = {"id": rid, "result": {"roots": [{"uri": "file:///workspace-a"}]}}
        b.handle_client_message(self.two, reply)
        self.assertIsNone(b._roots_owner)
        b.handle_client_message(self.one, reply)
        b._dispatch_backend_message({"id": call, "result": {}})
        self.assertEqual(b._roots_owner, 1)
        self.one.send_json.reset_mock()
        b.handle_client_message(self.two, {"id": 2, "method": "tools/call"})
        b._dispatch_backend_message({"method": "roots/list", "id": "again"})
        self.one.send_json.assert_called_once()
        self.two.send_json.assert_not_called()
        proc = b._proc = Mock()
        b.detach_client(1)
        proc.stop_tree.assert_called_once()
        self.two.close.assert_called_once()
        self.assertFalse(b._callbacks or b._clients)
        self.assertIsNone(b._roots_owner)

    def test_concurrent_initial_roots_queries_share_one_provisional_owner(self):
        b = self.backend
        b.handle_client_message(self.one, {"id": 1, "method": "tools/call"})
        call = b._write_backend.call_args.args[0]["id"]
        b._dispatch_backend_message({"method": "roots/list", "id": 11})
        b._dispatch_backend_message({"id": call, "result": {}})
        b.handle_client_message(self.two, {"id": 2, "method": "tools/call"})
        b._dispatch_backend_message({"method": "roots/list", "id": 12})
        self.two.send_json.assert_not_called()
        requests = [c.args[0] for c in self.one.send_json.call_args_list if c.args[0].get("method") == "roots/list"]
        self.assertEqual(len(requests), 2)
        b._dispatch_backend_message({"method": "notifications/cancelled", "params": {"requestId": 11}})
        b.handle_client_message(self.one, {"id": requests[1]["id"], "error": {"code": -1, "message": "unavailable"}})
        self.assertFalse(b._callbacks)
        self.assertIsNone(b._roots_owner)
        b._dispatch_backend_message({"method": "roots/list", "id": 13})
        self.two.send_json.assert_called_once()
        self.assertEqual(self.two.send_json.call_args.args[0]["method"], "roots/list")

    def test_initial_roots_query_rejects_conflicting_workspace_notification(self):
        b = self.backend
        proc = b._proc = Mock()
        b.handle_client_message(self.one, {"id": 1, "method": "tools/call"})
        b._dispatch_backend_message({"method": "roots/list", "id": 7})
        b.handle_client_message(self.two, {"method": "notifications/roots/list_changed"})
        proc.stop_tree.assert_called_once()
        self.one.close.assert_called_once()
        self.two.close.assert_called_once()
        self.assertIsNone(b._roots_owner)

    def test_disconnected_owner_cannot_transfer_a_callback_to_another_chat(self):
        b = self.backend
        b.handle_client_message(self.one, {"method": "tools/call", "id": 1})
        b._dispatch_backend_message({"method": "roots/list", "id": 2})
        b._write_backend.reset_mock()
        b.detach_client(1)
        rejected, cancelled = [c.args[0] for c in b._write_backend.call_args_list]
        self.assertEqual(rejected["id"], 2)
        self.assertIn("error", rejected)
        self.assertEqual(cancelled, {"jsonrpc": "2.0", "method": "notifications/cancelled",
                                     "params": {"requestId": 1}})
        b._dispatch_backend_message({"method": "elicitation/create", "id": 3})
        self.two.send_json.assert_not_called()

    def test_backend_cancellation_is_private_and_late_replies_are_ignored(self):
        b = self.backend
        b.handle_client_message(self.two, {"method": "tools/call", "id": 1})
        b._dispatch_backend_message({"method": "roots/list", "id": 9})
        rid = self.two.send_json.call_args.args[0]["id"]
        b._dispatch_backend_message({"method": "notifications/cancelled",
                                     "params": {"requestId": 9, "reason": "timeout"}})
        self.one.send_json.assert_not_called()
        self.assertEqual(self.two.send_json.call_args.args[0]["params"]["requestId"], rid)
        b._write_backend.reset_mock()
        b.handle_client_message(self.two, {"id": rid, "error": {"code": -1, "message": "late"}})
        b.handle_client_message(self.two, {"id": 9, "result": {}})
        b._write_backend.assert_not_called()

    def test_cancellation_is_scoped_to_sender_and_rewritten(self):
        for c in (self.one, self.two):
            self.backend.handle_client_message(c, {"method": "tools/call", "id": 2})
        note = {"jsonrpc": "2.0", "method": "notifications/cancelled",
                "params": {"requestId": 2, "reason": "client cancelled"}}
        self.backend.handle_client_message(self.one, note)
        forwarded = self.backend._write_backend.call_args.args[0]
        self.assertEqual(1, forwarded["params"]["requestId"])
        self.assertEqual("client cancelled", forwarded["params"]["reason"])
        self.assertEqual(2, note["params"]["requestId"])
        self.backend._dispatch_backend_message({"id": 1, "result": {}})
        count = self.backend._write_backend.call_count
        self.backend.handle_client_message(self.one, note)
        self.backend.handle_client_message(self.two, {**note, "params": {"requestId": "2"}})
        self.assertEqual(count, self.backend._write_backend.call_count)
        self.backend.handle_client_message(self.two, note)
        self.assertEqual(2, self.backend._write_backend.call_args.args[0]["params"]["requestId"])

    def test_disconnect_retires_only_that_clients_calls_until_acknowledged(self):
        b = self.backend
        for c in (self.one, self.two, self.one):
            b.handle_client_message(c, {"method": "tools/call", "id": 5})
        first, live, last = [row.args[0]["id"] for row in b._write_backend.call_args_list]
        b._write_backend.reset_mock()
        b.detach_client(1)
        b.detach_client(1)
        self.assertEqual([v.args[0] for v in b._write_backend.call_args_list],
                         [{"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": mid}}
                          for mid in (first, last)])
        self.assertEqual(set(b._pending), {live})
        b._dispatch_backend_message({"id": first, "result": {"late": True}})
        b._dispatch_backend_message({"id": "private", "method": "elicitation/create"})
        self.two.send_json.assert_not_called()
        b._dispatch_backend_message({"id": last, "error": {"code": -32800, "message": "cancelled"}})
        self.one.send_json.assert_not_called()
        b._dispatch_backend_message({"id": "current", "method": "elicitation/create"})
        self.two.send_json.assert_called_once()
        self.assertEqual(self.two.send_json.call_args.args[0]["method"], "elicitation/create")
        b._dispatch_backend_message({"id": live, "result": {"ok": True}})
        self.assertEqual(self.two.send_json.call_args.args[0], {"id": 5, "result": {"ok": True}})
        self.assertFalse(b._cancelled or b._pending)

    def test_disconnect_does_not_lose_a_cancellation_on_a_blocked_writer(self):
        b = self.backend
        b._proc = Mock()
        proc = b._proc
        b.handle_client_message(self.one, {"method": "tools/call", "id": 17})
        b._write_backend.return_value = False
        b.detach_client(1)
        proc.stop_tree.assert_called_once()
        self.two.close.assert_called_once()
        self.assertFalse(b._pending or b._cancelled)

    def test_init_route_survives_starter_disconnect(self):
        b = self.backend
        b.handle_client_message(self.one, {"id": 5, "method": "initialize"})
        b.handle_client_message(self.two, {"id": "client2", "method": "initialize"})
        b.detach_client(1)
        b._dispatch_backend_message({"id": 1, "result": {"capabilities": {}}})
        self.two.send_json.assert_called_once_with(
            {"jsonrpc": "2.0", "id": "client2", "result": {"capabilities": {}}})
        self.one.send_json.assert_not_called()
        self.assertFalse(b._init_in_flight)
        b.handle_client_message(self.two, {"id": 10, "method": "initialize"})
        self.assertEqual(b._write_backend.call_count, 1)
        self.assertEqual(self.two.send_json.call_count, 2)

    def test_failed_init_write_can_retry(self):
        b = self.backend
        b._write_backend.side_effect = [False, True]
        b.handle_client_message(self.one, {"id": 5, "method": "initialize"})
        self.assertFalse(b._pending)
        self.assertFalse(b._init_in_flight)
        b.handle_client_message(self.two, {"id": 8, "method": "initialize"})
        self.assertEqual(2, b._write_backend.call_count)

    def test_stopping_one_backend_leaves_an_independent_service_alive(self):
        from contextlib import ExitStack
        import socket

        command = ("import json,os,sys\nfor line in sys.stdin:\n"
                   " m=json.loads(line)\n"
                   " print(json.dumps({'id':m['id'],'result':{'pid':os.getpid(),'ok':"
                   "os.environ.get('CMG_ROUND_TRIP')==sys.argv[1]}}),flush=True)\n")
        marker = "test with spaces \u03bb"
        spec = {"command": sys.executable, "args": ["-I", "-c", command, marker],
                "env": {"CMG_ROUND_TRIP": marker}}
        with ExitStack() as cleanup:
            def launch(name):
                server = mux.SharedMcpBackend(name, spec)
                local, peer = socket.socketpair()
                cleanup.callback(local.close)
                cleanup.callback(peer.close)
                peer.settimeout(10)
                reader = cleanup.enter_context(peer.makefile("rb"))
                client = mux._ClientSession(1, local)
                cleanup.callback(server.shutdown)
                server.attach_client(client)

                def check(method):
                    server.handle_client_message(client, {"id": 1, "method": method})
                    reply = json.loads(reader.readline())
                    self.assertEqual(reply["result"], {"pid": server.status_dict()["pid"], "ok": True})

                check("initialize")
                return server, check

            old, _ = launch("one")
            other, check = launch("two")
            pid = other.status_dict()["pid"]
            self.assertNotEqual(old.status_dict()["pid"], pid)
            old.shutdown()
            self.assertFalse(old.status_dict()["running"])
            self.assertEqual(other.status_dict()["pid"], pid)
            check("ping")

    def test_missing_backend_does_not_leave_a_running_session(self):
        with tempfile.TemporaryDirectory() as td:
            spec = {"command": str(Path(td) / "missing-launcher")}
            backend = mux.SharedMcpBackend("missing", spec)
            with self.assertRaises(OSError):
                backend.attach_client(self.one)
            self.assertFalse(backend.status_dict()["running"])
            self.assertEqual(backend.status_dict()["attached_clients"], 0)
            backend.shutdown()

    def test_shutdown_closes_the_entire_owned_tree_with_inherited_stdout(self):
        import socket
        import threading
        import time

        # The wrapper never proxies stdout. A grandchild holds it open and
        # deliberately ignores SIGTERM. A loopback port proves it really left.
        worker = (
            "import os,socket,signal,sys,time,pathlib\n"
            "signal.signal(signal.SIGTERM,signal.SIG_IGN)\n"
            "s=socket.socket();s.bind(('127.0.0.1',0));s.listen()\n"
            "ready=pathlib.Path(sys.argv[1]);tmp=ready.with_suffix('.tmp')\n"
            "tmp.write_text(f'{s.getsockname()[1]} {os.getpid()}');tmp.replace(ready)\n"
            "while ready.exists():time.sleep(.03)\n"
        )
        wrapper = (
            "import sys,subprocess\n"
            "p=subprocess.Popen([sys.executable,'-I','-c',sys.argv[1],sys.argv[2]],"
            "stdin=subprocess.DEVNULL)\nsys.stdin.read()\np.wait()\n"
        )
        with tempfile.TemporaryDirectory() as td:
            ready = Path(td) / "ready"
            backend = mux.SharedMcpBackend("fixture", {"command": sys.executable,
                                          "args": ["-I", "-c", wrapper, worker, str(ready)]})
            backend.ensure_started()
            reader = backend._reader_thread
            stop = threading.Thread(target=backend.shutdown, daemon=True)
            child = None
            try:
                until = time.monotonic() + 10
                while time.monotonic() < until:
                    if ready.is_file() and ready.stat().st_size:
                        break
                    time.sleep(.03)
                port, pid = map(int, ready.read_text().split())
                if os.name == "nt":
                    from cmg.windows import exited, kernel, open_process
                    child = open_process(pid, synchronize=True)
                    self.assertTrue(child)
                    self.assertFalse(exited(child, 0))
                with socket.create_connection(("127.0.0.1", port), timeout=2):
                    pass
                stop.start()
                stop.join(4)
                self.assertFalse(stop.is_alive(), "shutdown waited on inherited stdout")
                if child:
                    self.assertTrue(exited(child, 0), "shutdown returned before the owned child exited")
                reader.join(2)
                self.assertFalse(reader.is_alive())
                with self.assertRaises(OSError):
                    socket.create_connection(("127.0.0.1", port), timeout=.5).close()
            finally:
                if child:
                    kernel.CloseHandle(child)
                ready.unlink(missing_ok=True)
                if stop.ident is not None:
                    stop.join(3)
                backend.shutdown()

    def test_real_server_callback_round_trip_uses_the_calling_chat(self):
        import socket

        server = (
            "import json,sys\n"
            "for line in sys.stdin:\n"
            " m=json.loads(line)\n"
            " if m.get('method')=='tools/call':\n"
            "  call=m['id'];out={'method':'elicitation/create','id':'confirm'}\n"
            " elif m.get('id')=='confirm':out={'id':call,'result':m['result']}\n"
            " else:out={'id':m['id'],'result':{}}\n"
            " print(json.dumps(out),flush=True)\n"
        )
        backend = mux.SharedMcpBackend("demo", {"command": sys.executable, "args": ["-I", "-c", server]})
        channels = []
        try:
            for i in (1, 2):
                local, peer = socket.socketpair()
                peer.settimeout(8)
                client = mux._ClientSession(i, local)
                reader = peer.makefile("rb")
                channels.append((client, peer, reader))
                backend.attach_client(client)
                backend.handle_client_message(client, {"id": 1, "method": "initialize"})
                self.assertEqual(json.loads(reader.readline())["id"], 1)
            other, first_socket, _ = channels[0]
            caller, _, answers = channels[1]
            backend.handle_client_message(caller, {"id": 1, "method": "tools/call"})
            prompt = json.loads(answers.readline())
            self.assertEqual(prompt["method"], "elicitation/create")
            backend.handle_client_message(other, {"id": prompt["id"], "result": {"value": "wrong"}})
            backend.handle_client_message(caller, {"id": prompt["id"], "result": {"value": "right"}})
            self.assertEqual(json.loads(answers.readline()), {"id": 1, "result": {"value": "right"}})
            first_socket.settimeout(.15)
            with self.assertRaises(socket.timeout):
                first_socket.recv(1)
        finally:
            backend.shutdown()
            for client, peer, reader in channels:
                reader.close()
                peer.close()
                client.close()

    def test_closed_backend_cannot_forward_old_requests_to_a_new_process(self):
        backend = self.backend
        old = backend._proc = Mock()
        backend._cached_init_result = {"capabilities": {}}
        backend._handle_backend_exit(old)
        self.one.close.assert_called_once()
        self.two.close.assert_called_once()
        self.assertEqual(backend.status_dict()["attached_clients"], 0)
        backend.attach_client(Mock(client_id=3))
        backend._proc = Mock()
        for message in [{"id": 9, "method": "tools/call"}, {"method": "notifications/initialized"},
                        {"id": 1, "method": "initialize"}, {"method": "notifications/example"}]:
            backend.handle_client_message(self.one, message)
        backend._write_backend.assert_not_called()

    def _bridge_disconnect(self, shutdown):
        import threading
        import time

        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp)
            script = ROOT / "scripts" / "codex_memory_guard.py"
            code = ("import sys,json\nfor line in sys.stdin:\n"
                    " m=json.loads(line)\n"
                    " if m['method']=='test/exit': break\n"
                    " print(json.dumps({'id':m['id'],'result':{'capabilities':{}}}),flush=True)\n")
            mux.save_registry({"demo": {"command": sys.executable, "args": ["-I", "-c", code]}}, state)
            daemon = mux.McpMuxDaemon(state)
            daemon.start()
            worker = threading.Thread(target=daemon.serve_forever, daemon=True)
            worker.start()
            try:
                with subprocess.Popen([sys.executable, "-B", "-I", str(script), "mux", "--state-dir",
                                       str(state), "attach", "demo"], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE) as client:
                    try:
                        client.stdin.write(b'{"jsonrpc":"2.0","method":"initialize","id":1}\n')
                        client.stdin.flush()
                        deadline = time.monotonic() + 8
                        while time.monotonic() < deadline:
                            backend = daemon._backends.get("demo")
                            if backend and backend.status_dict()["initialized_cached"]:
                                break
                            if client.poll() is not None:
                                self.fail("Bridge exited before initialization")
                            time.sleep(.02)
                        else:
                            self.fail("No initialize response")
                        if shutdown:
                            daemon.stop()
                        else:
                            client.stdin.write(b'{"jsonrpc":"2.0","method":"test/exit"}\n')
                            client.stdin.flush()
                        # No stdin EOF or subsequent client request is needed.
                        self.assertEqual(client.wait(timeout=5), 0)
                        self.assertFalse(client.stdin.closed)
                        self.assertEqual(json.loads(client.stdout.readline())["id"], 1)
                        self.assertEqual(client.stdout.read(), b"")
                        self.assertEqual(client.stderr.read(), b"")
                    finally:
                        if client.poll() is None:
                            client.kill()
                            client.wait(timeout=5)
            finally:
                daemon.stop()
                worker.join(timeout=4)

    def test_bridge_observes_daemon_shutdown_with_idle_stdin(self):
        self._bridge_disconnect(shutdown=True)

    def test_bridge_observes_backend_exit_with_idle_stdin(self):
        self._bridge_disconnect(shutdown=False)

    def test_stale_pid_never_triggers_forced_shutdown(self):
        with tempfile.TemporaryDirectory() as temp, \
                subprocess.Popen([sys.executable, "-I", "-c", "import sys; sys.stdin.read()"],
                                 stdin=subprocess.PIPE) as other:
            try:
                state = Path(temp)
                mux._write_private_json(mux.daemon_info_path(state),
                                        dict(host="127.0.0.1", pid=other.pid, port=0, token="fixture"))
                with patch.object(mux, "_send_control_command", return_value=None), \
                        patch.object(mux, "terminate_pid", create=True) as kill:
                    outcome = mux.mux_stop(state)
                    kill.assert_not_called()
                    self.assertFalse(outcome["stopped"])
                    self.assertIsNone(other.poll())
                    self.assertTrue(mux.daemon_info_path(state).is_file())
            finally:
                other.stdin.close()
                other.wait(timeout=5)

    def test_cleanup_retries_a_sharing_violation_while_it_owns_the_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            daemon = mux.McpMuxDaemon(state)
            daemon.start()
            path = mux.daemon_info_path(state)
            unlink = Path.unlink
            attempts = []

            def transient(file, *args, **kwargs):
                if file == path:
                    attempts.append(1)
                    if len(attempts) == 1:
                        raise PermissionError("temporarily open")
                return unlink(file, *args, **kwargs)

            with patch.object(Path, "unlink", transient):
                daemon.stop()
            self.assertEqual(len(attempts), 2)
            self.assertFalse(path.exists())

    def test_a_failed_state_read_is_not_a_shutdown_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            path = mux.daemon_info_path(state)
            info = {"host": "127.0.0.1", "token": "fixture", "port": 1}
            mux._write_private_json(path, info)
            with patch.object(mux, "_send_control_command", return_value={"ok": True}), \
                    patch.object(mux, "load_daemon_info", side_effect=[info, None]), \
                    patch.object(mux.time, "monotonic", side_effect=[0, 1, 7]), \
                    patch.object(mux.time, "sleep"):
                self.assertFalse(mux.mux_stop(state)["stopped"])
            self.assertTrue(path.is_file())

    def test_shutdown_acknowledgment_waits_for_the_daemon_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            path = mux.daemon_info_path(state)
            info = {"host": "127.0.0.1", "token": "fixture", "port": 1}
            mux._write_private_json(path, info)

            def ack(*args, **kwargs):
                path.unlink()
                return {"ok": True}

            with mux.try_lock(path.parent / "daemon.lock") as owned, \
                    patch.object(mux, "_send_control_command", side_effect=ack), \
                    patch.object(mux.time, "monotonic", side_effect=[0, 1, 7]), \
                    patch.object(mux.time, "sleep"):
                self.assertTrue(owned)
                self.assertFalse(mux.mux_stop(state)["stopped"])

    def test_parallel_processes_discover_one_live_daemon(self):
        # Exercise real independent CLI bridges without user data or shared services.
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            script = ROOT / "scripts" / "codex_memory_guard.py"
            program = (
                "import sys; from pathlib import Path; "
                "sys.path.insert(0,str(Path(sys.argv[1]).parent)); "
                "from cmg.mux import ensure_daemon_running; "
                "info=ensure_daemon_running(Path(sys.argv[1]),Path(sys.argv[2])); "
                "print(info['pid'],info['port'])"
            )

            def connect(_):
                return subprocess.check_output([sys.executable, "-I", "-B", "-c", program,
                                                str(script), str(state)], timeout=26)

            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                    endpoints = list(pool.map(connect, range(4)))
                self.assertEqual(len(set(endpoints)), 1)
                info = mux.load_daemon_info(state)
                self.assertTrue(mux._is_daemon_alive(info))
                self.assertEqual(list(map(int, endpoints[0].split())), [info["pid"], info["port"]])
            finally:
                result = mux.mux_stop(state)
            self.assertTrue(result["stopped"])
            self.assertFalse(mux.daemon_info_path(state).exists())

    def test_only_one_daemon_can_publish_per_state_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp)
            first = mux.McpMuxDaemon(state_dir=state)
            second = mux.McpMuxDaemon(state_dir=state)
            try:
                first.start()
                info = mux.load_daemon_info(state)
                with self.assertRaises(RuntimeError):
                    second.start()
                self.assertEqual(info, mux.load_daemon_info(state))
                first.stop()
                second.start()
                self.assertEqual(second.bound_port, mux.load_daemon_info(state)["port"])
            finally:
                first.stop()
                second.stop()
