"""Transport and launcher regressions using only disposable local backends."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "plugins" / "codex-memory-guard"
sys.path.insert(0, str(ROOT / "scripts"))

from cmg import mux


def server(code, *args):
    return {"command": sys.executable, "args": ["-I", "-u", "-c", code, *map(str, args)]}


def wait_file(path, seconds=12):
    end = time.monotonic() + seconds
    while not path.is_file() and time.monotonic() < end:
        time.sleep(.02)
    if not path.is_file():
        raise AssertionError("Fixture did not reach the expected pipe state")


class SharedTransportTests(unittest.TestCase):
    def test_full_duplex_backpressure_cannot_lock_out_the_reader(self):
        code = (
            "import sys,json,time,pathlib\n"
            "ready,go=map(pathlib.Path,sys.argv[1:])\n"
            "first=json.loads(sys.stdin.readline())\n"
            "ready.touch()\n"
            "while not go.is_file():time.sleep(.01)\n"
            "print(json.dumps({'method':'notifications/message','params':{}}))\n"
            "print(json.dumps({'id':first['id'],'result':{'data':'x'*1048576}}))\n"
            "second=json.loads(sys.stdin.readline())\n"
            "print(json.dumps({'id':second['id'],'result':{'count':len(second['params']['input'])}}))\n"
            "sys.stdin.read()\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            ready, go = Path(tmp) / "ready", Path(tmp) / "go"
            b = mux.SharedMcpBackend("pipes", server(code, ready, go))
            one, two = Mock(client_id=1), Mock(client_id=2)
            received = threading.Event()
            two.send_json.side_effect = lambda m: (received.set() if "result" in m else None) or True
            b.attach_client(one)
            b.attach_client(two)
            request = {"method": "tools/call", "id": 1, "params": {"input": "x" * 1048576}}
            sender = threading.Thread(target=b.handle_client_message, args=(two, request), daemon=True)
            try:
                b.handle_client_message(one, {"method": "tools/call", "id": 1})
                wait_file(ready)
                sender.start()
                sender.join(1)
                go.touch()
                self.assertTrue(received.wait(8), "full stdin and stdout blocked both directions")
                sender.join(2)
                self.assertFalse(sender.is_alive())
                self.assertEqual(len(one.send_json.call_args.args[0]["result"]["data"]), 1048576)
                self.assertEqual(two.send_json.call_args.args[0], {"id": 1, "result": {"count": 1048576}})
            finally:
                go.touch()
                if sender.is_alive() and b._proc is not None:
                    b._proc.stop_tree()
                    sender.join(3)
                b.shutdown()

    def test_shutdown_is_bounded_when_backend_never_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            gate = Path(tmp) / "wait"
            gate.touch()
            code = "import pathlib,sys,time\nwhile pathlib.Path(sys.argv[1]).exists():time.sleep(.02)\n"
            b = mux.SharedMcpBackend("busy", server(code, gate))
            client = Mock(client_id=1)
            b.attach_client(client)
            block = {"method": "tools/call", "id": 1, "params": {"data": "x" * 1048576}}
            sender = threading.Thread(target=b.handle_client_message, args=(client, block), daemon=True)
            stop = threading.Thread(target=b.shutdown, daemon=True)
            try:
                sender.start()
                time.sleep(.15)
                stop.start()
                stop.join(4)
                self.assertFalse(stop.is_alive())
                self.assertFalse(sender.is_alive())
            finally:
                gate.unlink(missing_ok=True)
                sender.join(4)
                stop.join(4)
                b.shutdown()

    def test_progress_is_forgotten_on_cancellation_disconnect_error_and_failure(self):
        for terminal in ("cancel", "detach", "error", "failed", "restart"):
            with self.subTest(terminal=terminal):
                b = mux.SharedMcpBackend("fixture", {})
                b.ensure_started = Mock()
                b._write_backend = Mock(return_value=terminal != "failed")
                a, other = Mock(client_id=1), Mock(client_id=2)
                b.attach_client(a)
                b.attach_client(other)
                msg = {"id": "call", "method": "tools/call",
                       "params": {"_meta": {"progressToken": "original", "trace": "keep"}}}
                b.handle_client_message(a, msg)
                forwarded = b._write_backend.call_args.args[0]
                token = forwarded["params"]["_meta"]["progressToken"]
                self.assertEqual(msg["params"]["_meta"]["progressToken"], "original")
                self.assertEqual(forwarded["params"]["_meta"]["trace"], "keep")
                self.assertNotEqual(token, "original")
                if terminal == "cancel":
                    b.handle_client_message(a, {"method": "notifications/cancelled",
                                                "params": {"requestId": "call"}})
                elif terminal == "detach":
                    b.detach_client(1)
                elif terminal == "error":
                    b._dispatch_backend_message({"id": forwarded["id"], "error": {"code": -1}})
                elif terminal == "restart":
                    b.shutdown()
                    b.attach_client(a)
                a.send_json.reset_mock()
                for late in (token, str(token), True, None, []):
                    b._dispatch_backend_message({"method": "notifications/progress",
                                                 "params": {"progressToken": late, "progress": 1}})
                a.send_json.assert_not_called()
                other.send_json.assert_not_called()

    def test_stalled_peer_has_a_bounded_queue_and_no_cross_client_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            gate = Path(tmp) / "stall"
            gate.touch()
            spec = server("from pathlib import Path\nimport sys,time\n"
                          "while Path(sys.argv[1]).is_file():time.sleep(.02)\n", gate)
            b = mux.SharedMcpBackend("slow", spec)
            client = Mock(client_id=1)
            b.attach_client(client)
            try:
                payload = "x" * (1024 ** 2)
                for index in range(14):
                    b.handle_client_message(client, {"id": index, "method": "tools/call",
                                                    "params": {"input": payload}})
                failed = [call.args[0]["id"] for call in client.send_json.call_args_list
                          if "error" in call.args[0]]
                self.assertTrue(failed)
                self.assertTrue(set(failed).isdisjoint({row[1] for row in b._pending.values()}))
                self.assertEqual(len(failed) + len(b._pending), 14)
            finally:
                gate.unlink(missing_ok=True)
                b.shutdown()

    def test_wrong_response_type_cannot_steal_progress_or_results(self):
        b = mux.SharedMcpBackend("fixture", {})
        b.ensure_started = Mock()
        b._write_backend = Mock(return_value=True)
        sender = Mock(client_id=1)
        b.attach_client(sender)
        b.handle_client_message(sender, {"method": "tools/call", "id": "own",
                                         "params": {"_meta": {"progressToken": 0}}})
        assigned = b._write_backend.call_args.args[0]["id"]
        for wrong in (str(assigned), True, assigned + .1):
            b._dispatch_backend_message({"id": wrong, "result": {"bad": True}})
        sender.send_json.assert_not_called()
        b._dispatch_backend_message({"method": "notifications/progress",
                                     "params": {"progressToken": assigned, "progress": 2}})
        self.assertEqual(sender.send_json.call_args.args[0]["params"]["progressToken"], 0)
        b._dispatch_backend_message({"id": assigned, "result": {}})
        self.assertEqual(sender.send_json.call_args.args[0]["id"], "own")

    def test_equal_progress_tokens_stay_private_over_real_stdio(self):
        code = (
            "import json,sys\n"
            "calls=[json.loads(sys.stdin.readline()) for _ in range(2)]\n"
            "for req in reversed(calls):\n"
            " token=req['params']['_meta']['progressToken']\n"
            " data={'progressToken':token,'progress':1,'message':req['params']['tag']}\n"
            " note={'method':'notifications/progress','params':data}\n"
            " print(json.dumps(note))\n"
            " print(json.dumps({'id':req['id'],'result':{}}))\n"
            " print(json.dumps(note))\n"
            "print(json.dumps({'method':'notifications/tools/list_changed'}))\n"
            "sys.stdin.read()\n"
        )
        clients = [Mock(client_id=1), Mock(client_id=2)]
        done = threading.Event()
        seen = [[], []]
        b = mux.SharedMcpBackend("demo", server(code))
        def deliver(index, msg):
            seen[index].append(msg)
            if index == 1 and msg.get("method") == "notifications/tools/list_changed":
                done.set()
            return True
        try:
            for i, client in enumerate(clients):
                client.send_json.side_effect = lambda msg, index=i: deliver(index, msg)
                b.attach_client(client)
                b.handle_client_message(client, {"method": "tools/call", "id": 2,
                                        "params": {"tag": str(i), "_meta": {"progressToken": 7}}})
            self.assertTrue(done.wait(12))
            for i, delivered in enumerate(seen):
                notes = [m["params"] for m in delivered if m.get("method") == "notifications/progress"]
                self.assertEqual(notes, [{"progressToken": 7, "progress": 1, "message": str(i)}])
                self.assertEqual([m["id"] for m in delivered if "result" in m], [2])
        finally:
            b.shutdown()


class LauncherSelectionTests(unittest.TestCase):
    def test_npm_configuration_case_is_independent_of_os_environment_case(self):
        from cmg import doctor
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cfg = base / "config.toml"
            pkg = base / "global/node_modules/demo-mcp"
            pkg.mkdir(parents=True)
            (pkg / "entry.js").write_text("console.log('default')")
            (pkg / "package.json").write_text('{"name":"demo-mcp","version":"1.0.0","bin":"entry.js"}')
            for key in ("npm_config_prefix", "Npm_Config_Cache", "NPM_CONFIG_USERCONFIG"):
                with self.subTest(key=key), patch.object(doctor, "IS_WINDOWS", False), \
                        patch.object(mux, "IS_WINDOWS", False), patch.object(doctor, "_project_needs_npx", return_value=False), \
                        patch.object(doctor, "_candidate_node_modules_roots", return_value=[pkg.parent]), \
                        patch.object(mux.shutil, "which", side_effect=lambda name, **kw: name):
                    cfg.write_text('[mcp_servers.demo]\ncommand="npx"\nargs=["demo-mcp"]\n'
                                   f'[mcp_servers.demo.env]\n{key}="project-config"\n')
                    before = cfg.read_bytes()
                    spec = {"command": "npx", "args": ["demo-mcp"], "env": {key: "project-config"}}
                    cmd, env, _ = mux.SharedMcpBackend("demo", spec)._build_launch_command()
                    self.assertEqual(cmd, ["npx", "demo-mcp"])
                    self.assertEqual(env[key], "project-config")
                    report = doctor.run_doctor(cfg, fix_npx=True, search_roots=[pkg.parent], node_exe="node")
                    self.assertFalse(report.applied_fixes)
                    self.assertEqual(cfg.read_bytes(), before)

    def test_effective_server_path_overrides_daemon_path_even_for_relative_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            daemon, custom = base / "daemon", base / "server"
            daemon.mkdir()
            custom.mkdir()
            name = "example" + (".exe" if os.name == "nt" else "")
            for folder in (daemon, custom):
                script = folder / name
                script.write_bytes(b"fixture")
                script.chmod(0o755)
            with patch.dict(os.environ, {"PATH": str(daemon)}):
                for directory in (str(custom), "server"):
                    spec = {"command": name, "args": ["test"], "cwd": str(base),
                            "env": {"PATH": directory}}
                    argv, _, _ = mux.SharedMcpBackend("demo", spec)._build_launch_command()
                    self.assertEqual(Path(argv[0]), custom / name)
                    self.assertEqual(argv[1:], ["test"])

    def test_custom_npx_environment_keeps_its_launcher_for_doctor_and_mux(self):
        from cmg.doctor import run_doctor
        from cmg.toml_edit import load_config
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            custom = base / "bin"
            custom.mkdir()
            name = "npx.cmd" if os.name == "nt" else "npx"
            exe = custom / name
            exe.write_bytes(b"fixture")
            exe.chmod(0o755)
            cfg = base / "config.toml"
            cfg.write_text('[mcp_servers.foo]\ncommand = ' + json.dumps(name) +
                           '\nargs = ["my-mcp"]\n[mcp_servers.foo.env]\nPATH = ' +
                           json.dumps(str(custom)) + '\n', encoding="utf8")
            before = cfg.read_bytes()
            spec = load_config(cfg)["mcp_servers"]["foo"]
            with patch("cmg.mux.resolve_npm_bin_entrypoint", return_value=base / "wrong.js"), \
                    patch("cmg.doctor.resolve_npm_bin_entrypoint", return_value=base / "wrong.js"), \
                    patch("cmg.doctor.install_npm_package_globally") as install:
                args, _, _ = mux.SharedMcpBackend("foo", spec)._build_launch_command()
                self.assertEqual(args, [str(exe), "my-mcp"])
                self.assertFalse(run_doctor(cfg, fix_npx=True, install_global=True,
                                            search_roots=[], node_exe="node").applied_fixes)
                install.assert_not_called()
            self.assertEqual(before, cfg.read_bytes())

    def test_backend_logs_and_ping_replies_do_not_extend_unowned_idle_time(self):
        b = mux.SharedMcpBackend("logger", {}, idle_timeout_sec=5)
        b.ensure_started = Mock()
        proc = Mock()
        proc.poll.return_value = None
        b._proc = proc
        b._outbox = mux._WriteBuffer()
        client = Mock(client_id=1)
        b.attach_client(client)
        self.assertFalse(b.maybe_reap_idle(b._last_activity_ts + 60))
        b.detach_client(1)
        b._last_activity_ts -= 1  # Make a spurious timestamp reset detectable on coarse clocks.
        detached = b._last_activity_ts
        for frame in ({"method": "notifications/message"}, {"method": "ping", "id": 1}):
            b._dispatch_backend_message(frame, source=proc)
        self.assertEqual(json.loads(b._outbox.take())["result"], {})
        self.assertEqual(b._last_activity_ts, detached)
        self.assertFalse(b.maybe_reap_idle(detached + 4))
        self.assertTrue(b.maybe_reap_idle(detached + 5))
        proc.stop_tree.assert_called_once()

    def test_reconnect_during_idle_period_starts_a_fresh_idle_window(self):
        b = mux.SharedMcpBackend("live", {}, idle_timeout_sec=5)
        b.ensure_started = Mock()
        b._proc = Mock()
        b._proc.poll.return_value = None
        first, other = Mock(client_id=1), Mock(client_id=2)
        b.attach_client(first)
        b.detach_client(1)
        b.attach_client(other)
        self.assertFalse(b.maybe_reap_idle(b._last_activity_ts + 500))
        b.detach_client(2)
        b._last_activity_ts -= 1  # Make a spurious timestamp reset detectable on coarse clocks.
        detached = b._last_activity_ts
        b.detach_client(2)
        self.assertEqual(b._last_activity_ts, detached)
        self.assertFalse(b.maybe_reap_idle(detached + 4.9))
        self.assertTrue(b.maybe_reap_idle(detached + 5))

    def test_idle_cleanup_failure_is_visible_and_other_sweeps_continue(self):
        import socket
        with tempfile.TemporaryDirectory() as td:
            daemon = mux.McpMuxDaemon(Path(td))
            error, healthy, added = Mock(), Mock(), Mock()
            daemon._backends = {"first": error, "second": healthy}
            error.maybe_reap_idle.side_effect = [TimeoutError("private fixture"), False]
            for worker in (error, healthy, added):
                worker.status_dict.return_value = {"running": False}

            def wait(_):
                if healthy.maybe_reap_idle.call_count == 1:
                    daemon._backends["later"] = added
                return healthy.maybe_reap_idle.call_count >= 2

            with patch.object(daemon._stop_event, "wait", side_effect=wait):
                daemon._idle_reaper_loop()
            self.assertEqual(healthy.maybe_reap_idle.call_count, 2)
            added.maybe_reap_idle.assert_called_once()
            left, right = socket.socketpair()
            with left, right:
                right.settimeout(5)
                right.sendall((json.dumps({"type": "status", "token": daemon.token}) + "\n").encode())
                daemon._handle_connection(left)
                with right.makefile("rb") as stream:
                    reply = stream.readline()
                self.assertNotIn(b"private fixture", reply)
                row = json.loads(reply)
                self.assertEqual(row["idle_cleanup_failures"], 1)
                self.assertEqual(row["last_idle_cleanup_error"], "timeout")

    def test_explicit_daemon_shutdown_attempts_every_worker_and_surfaces_failure(self):
        daemon = mux.McpMuxDaemon()
        first, second = Mock(), Mock()
        first.shutdown.side_effect = TimeoutError("stop failed")
        with self.assertRaises(TimeoutError):
            daemon._shutdown(None, [first, second])
        first.shutdown.assert_called_once()
        second.shutdown.assert_called_once()

    def test_idle_backend_reloads_registry_and_stale_references_cannot_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            daemon = mux.McpMuxDaemon(state, idle_timeout_sec=0)
            code = ("import sys,json\nfor line in sys.stdin:\n"
                    " print(json.dumps({'id':json.loads(line)['id'],'result':{'v':sys.argv[1]}}))\n")

            def request(version, ix):
                mux.save_registry({"demo": server(code, version)}, state)
                b = daemon._get_or_create_backend("demo")
                done = threading.Event()
                client = Mock(client_id=ix)
                client.send_json.side_effect = lambda _: done.set() or True
                b.attach_client(client)
                b.handle_client_message(client, {"method": "initialize", "id": 1})
                self.assertTrue(done.wait(10))
                self.assertEqual(client.send_json.call_args.args[0]["result"]["v"], version)
                b.detach_client(ix)
                return b

            daemon.start()
            try:
                old = request("v1", 1)
                self.assertTrue(old.maybe_reap_idle())
                current = request("v2", 2)
                self.assertIsNot(old, current)
                with self.assertRaises(RuntimeError):
                    old.attach_client(Mock(client_id=3))
                mux.save_registry({}, state)
                self.assertIsNone(daemon._get_or_create_backend("demo"))
                self.assertFalse(current.status_dict()["running"])
            finally:
                daemon.stop()

    def test_changed_spec_refuses_new_attachments_until_old_client_leaves(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            daemon = mux.McpMuxDaemon(state)
            daemon.start()
            try:
                mux.save_registry({"demo": server("import sys;sys.stdin.read()", "v1")}, state)
                b = daemon._get_or_create_backend("demo")
                b.attach_client(Mock(client_id=1))
                pid = b.status_dict()["pid"]
                mux.save_registry({"demo": server("import sys;sys.stdin.read()", "v2")}, state)
                self.assertIsNone(daemon._get_or_create_backend("demo"))
                self.assertEqual(b.status_dict()["pid"], pid)
                b.detach_client(1)
                new = daemon._get_or_create_backend("demo")
                self.assertEqual(new.spec["args"][-1], "v2")
                self.assertFalse(b.status_dict()["running"])
            finally:
                daemon.stop()


class EnvironmentIsolationTests(unittest.TestCase):
    def test_first_bridge_cannot_leak_private_values_to_another_backend(self):
        import socket
        from uuid import uuid4

        code = (
            "import os,sys,json\n"
            "for line in sys.stdin:\n"
            " result={'local_value':bool(os.getenv('CMG_PRIVATE_FIXTURE')),"
            "'other_value':bool(os.getenv('CMG_SECOND_FIXTURE')),"
            "'outside':bool(os.getenv('CMG_UNDECLARED_FIXTURE'))}\n"
            " print(json.dumps({'id':json.loads(line)['id'],'result':result}))\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            cfg = state / "config.toml"
            private = uuid4().hex
            cfg.write_text('[mcp_servers.one.env]\nCMG_PRIVATE_FIXTURE = "' + private +
                           '"\n[mcp_servers.two.env]\nCMG_SECOND_FIXTURE = "present"\n', encoding="utf8")
            mux.save_registry({s: {**server(code), "config_path": str(cfg)} for s in ("one", "two")}, state)
            safe = {k: v for k, v in os.environ.items()
                    if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "USERPROFILE", "TEMP", "TMP", "HOME"}}
            safe.update(CMG_PRIVATE_FIXTURE=private, CMG_UNDECLARED_FIXTURE="present")
            script = ROOT / "scripts/codex_memory_guard.py"
            try:
                with patch.dict(os.environ, safe, clear=True):
                    info = mux.ensure_daemon_running(script, state)
                results = {}
                for name in ("one", "two"):
                    with socket.create_connection((info["host"], info["port"]), timeout=10) as s, \
                            s.makefile("rb") as r:
                        s.sendall((json.dumps({"type": "attach", "token": info["token"],
                                               "server": name}) + "\n").encode())
                        self.assertTrue(json.loads(r.readline())["ok"])
                        s.sendall(b'{"jsonrpc":"2.0","id":1,"method":"initialize"}\n')
                        results[name] = json.loads(r.readline())["result"]
                self.assertTrue(results["one"]["local_value"])
                self.assertFalse(results["one"]["other_value"])
                self.assertTrue(results["two"]["other_value"])
                self.assertFalse(results["two"]["local_value"])
                self.assertFalse(any(row["outside"] for row in results.values()))
                for file in (mux.registry_path(state), mux.daemon_info_path(state)):
                    self.assertNotIn(private, file.read_text(encoding="utf8"))
            finally:
                mux.mux_stop(state)

    def test_forwarded_environment_stays_on_the_original_transport(self):
        for names in (["EXAMPLE_SETTING"], [{"name": "EXAMPLE_SETTING", "source": "remote"}]):
            with self.subTest(names=names), tempfile.TemporaryDirectory() as tmp:
                state = Path(tmp)
                cfg = state / "config.toml"
                value = ('["EXAMPLE_SETTING"]' if isinstance(names[0], str)
                         else '[{ name = "EXAMPLE_SETTING", source = "remote" }]')
                cfg.write_text('[mcp_servers.example]\ncommand = "node"\nenv_vars = ' + value + '\n')
                before = cfg.read_bytes()
                result = mux.mux_enable_servers(["example"], script_path=ROOT / "scripts/codex_memory_guard.py",
                                                config_path=cfg, state_dir=state, apply=True)
                self.assertEqual(len(result["skipped"]), 1)
                self.assertEqual(before, cfg.read_bytes())
                self.assertFalse(mux.registry_path(state).exists())

    def test_package_with_bin_dependencies_stays_on_npx(self):
        from cmg.doctor import run_doctor
        from cmg.toml_edit import load_config
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            modules = base / "node_modules"
            pkg = modules / "demo-mcp"
            pkg.mkdir(parents=True)
            (pkg / "package.json").write_text('{"name":"demo-mcp","bin":"main.js"}')
            (pkg / "main.js").write_text("require('child_process').execFileSync('fixture-helper');")
            (modules / ".bin").mkdir()
            (modules / ".bin/fixture-helper").write_text("fixture")
            cfg = base / "config.toml"
            for flags in ([], ["-y"], ["--no-install"]):
                args = [*flags, "demo-mcp", "--stdio"]
                cfg.write_text('[mcp_servers.demo]\ncommand = "npx"\nargs = ' + json.dumps(args) + '\n')
                before = cfg.read_bytes()
                b = mux.SharedMcpBackend("demo", load_config(cfg)["mcp_servers"]["demo"])
                with patch("cmg.doctor._candidate_node_modules_roots", return_value=[modules]), \
                        patch("cmg.mux.shutil.which", side_effect=lambda x: x):
                    self.assertEqual(b._build_launch_command()[0], ["npx", *args])
                result = run_doctor(cfg, fix_npx=True, search_roots=[modules], node_exe="node")
                self.assertFalse(result.applied_fixes)
                self.assertEqual(cfg.read_bytes(), before)

    def test_disconnect_cancels_real_waiting_call_and_restores_prompt_routing(self):
        import queue
        code = (
            "import sys,json,pathlib\n"
            "def reply(**d):print(json.dumps(d),flush=True)\n"
            "waiting=None\n"
            "for line in sys.stdin:\n"
            " m=json.loads(line);op=m.get('method')\n"
            " if op=='tools/call' and m['params']['name']=='wait':\n"
            "  waiting=m['id'];pathlib.Path(sys.argv[1]).touch()\n"
            " elif op=='notifications/cancelled' and m['params']['requestId']==waiting:\n"
            "  reply(id=waiting,error={'code':-32800,'message':'cancelled'})\n"
            "  waiting=None;reply(method='notifications/tools/list_changed')\n"
            " elif op=='tools/call':\n"
            "  current=m['id'];reply(method='elicitation/create',id='upstream')\n"
            " elif m.get('id')=='upstream':reply(id=current,result=m.get('result',{}))\n"
        )
        with tempfile.TemporaryDirectory() as td:
            ready = Path(td) / "pending"
            b = mux.SharedMcpBackend("waiting", server(code, ready))
            first, other = Mock(client_id=1), Mock(client_id=2)
            inbox = queue.Queue()
            other.send_json.side_effect = lambda msg: inbox.put(msg) or True
            try:
                b.attach_client(first)
                b.attach_client(other)
                original = b.status_dict()["pid"]
                b.handle_client_message(first, {"method": "tools/call", "id": 1, "params": {"name": "wait"}})
                wait_file(ready)
                b.detach_client(1)
                self.assertEqual(inbox.get(timeout=10)["method"], "notifications/tools/list_changed")
                for rid in (1, 2):
                    b.handle_client_message(other, {"method": "tools/call", "id": rid, "params": {"name": "ask"}})
                    prompt = inbox.get(timeout=10)
                    self.assertEqual(prompt["method"], "elicitation/create")
                    b.handle_client_message(other, {"id": prompt["id"], "result": {"action": "accept"}})
                    self.assertEqual(inbox.get(timeout=10), {"id": rid, "result": {"action": "accept"}})
                self.assertEqual(b.status_dict()["pid"], original)
                first.send_json.assert_not_called()
            finally:
                b.shutdown()

    def test_cancellation_preserves_other_live_calls_and_rejects_ambiguous_prompts(self):
        b = mux.SharedMcpBackend("shared", {})
        b.ensure_started = Mock()
        b._write_backend = Mock(return_value=True)
        first, other = Mock(client_id=1), Mock(client_id=2)
        b.attach_client(first)
        b.attach_client(other)
        b._proc = Mock()
        b.handle_client_message(first, {"method": "tools/call", "id": 1})
        a = b._write_backend.call_args.args[0]["id"]
        b.handle_client_message(other, {"method": "tools/call", "id": 1})
        active = b._write_backend.call_args.args[0]["id"]
        b.handle_client_message(first, {"method": "notifications/cancelled", "params": {"requestId": 1}})
        b._dispatch_backend_message({"method": "elicitation/create", "id": "private"})
        first.send_json.assert_not_called()
        other.send_json.assert_not_called()
        self.assertIn("error", b._write_backend.call_args.args[0])
        b.handle_client_message(other, {"method": "tools/call", "id": 2})
        self.assertIn("error", other.send_json.call_args.args[0])
        b._proc.stop_tree.assert_not_called()
        b._dispatch_backend_message({"id": active, "result": {"completed": True}})
        self.assertEqual(other.send_json.call_args.args[0], {"id": 1, "result": {"completed": True}})
        b._dispatch_backend_message({"id": a, "result": {"late": True}})
        self.assertFalse(b._cancelled)
        first.send_json.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows Codex client lifetime")
    def test_client_scoped_bridge_uses_its_own_tool_until_a_daemon_is_ready(self):
        from cmg.toml_edit import load_config
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            cfg = base / "config.toml"
            state = base / "state"
            spec = server("import os,sys,json\n"
                          "for line in sys.stdin:\n"
                          " print(json.dumps({'id':json.loads(line)['id'],'result':os.getpid()}),flush=True)")
            cfg.write_text('[mcp_servers.demo]\ncommand=' + json.dumps(spec["command"]) +
                           '\nargs=' + json.dumps(spec["args"]) + '\n')
            script = ROOT / "scripts/codex_memory_guard.py"
            mux.mux_enable_servers(["demo"], script, cfg, state, True)
            launch = load_config(cfg)["mcp_servers"]["demo"]
            code = ("import sys\nfrom unittest.mock import patch\n"
                    "sys.path.insert(0,sys.argv[1])\n"
                    "import codex_memory_guard as cli\n"
                    "with patch('cmg.mux._windows_codex_client',return_value=True,create=True):\n"
                    " raise SystemExit(cli.main(sys.argv[2:]))\n")
            cmd = [sys.executable, "-B", "-I", "-c", code, str(script.parent), *launch["args"][3:]]
            try:
                first, second = [subprocess.Popen(cmd, cwd=base, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                   stderr=subprocess.PIPE) for _ in range(2)]
                def read(client, request):
                    import queue
                    result = queue.Queue()
                    client.stdin.write((json.dumps({"method":"tools/call","id":request}) + "\n").encode())
                    client.stdin.flush()
                    threading.Thread(target=lambda: result.put(client.stdout.readline()), daemon=True).start()
                    return json.loads(result.get(timeout=12))["result"]
                try:
                    a, b = read(first, 1), read(second, 1)
                    self.assertNotEqual(a, b)
                    self.assertFalse(mux.daemon_info_path(state).exists())
                    first.stdin.close()
                    self.assertEqual(first.wait(timeout=8), 0)
                    self.assertEqual(read(second, 2), b)
                finally:
                    for client in (first, second):
                        client.stdin.close()
                        client.wait(timeout=8)
                        client.stdout.close()
                        client.stderr.close()
            finally:
                mux.mux_stop(state)

    def test_client_baseline_is_limited_and_part_of_worker_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            mux.save_registry({"tool": server("import sys; sys.stdin.read()")}, state)
            daemon = mux.McpMuxDaemon(state)
            for invalid in ([], {"PRIVATE_FIXTURE": "hidden"}, {"PATH": "wrong"},
                            {"HOME": 17}, {"HOME": "x\0y"}, {"USER": "() { invalid; }"}):
                with self.subTest(value=invalid):
                    self.assertIsNone(daemon._get_or_create_backend("tool", client_base=invalid))
            first = daemon._get_or_create_backend("tool", client_base={"HOME": "one"})
            self.assertEqual(first._build_launch_command()[1], {"HOME": "one"})
            with patch.object(first, "retire_if_idle", return_value=False):
                self.assertIs(first, daemon._get_or_create_backend("tool", client_base={"HOME": "one"}))
                self.assertIsNone(daemon._get_or_create_backend("tool", client_base={"HOME": "two"}))
            empty = daemon._get_or_create_backend("tool", client_base={})
            self.assertNotIn("HOME", empty._build_launch_command()[1])
            self.assertNotIn("_client_base", mux.registry_path(state).read_text(encoding="utf8"))

    def test_second_generated_bridge_keeps_its_own_base_environment(self):
        from cmg.toml_edit import load_config
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            cfg, state = root / "config.toml", root / "state"
            code = ("import json,os,pathlib,sys\n"
                    "home=os.getenv('HOME')\n"
                    "out=pathlib.Path(sys.argv[1])\n"
                    "out.with_suffix('.tmp').write_text(json.dumps([home==str(out.with_suffix('.home')), "
                    "'CMG_UNDECLARED_FIXTURE' in os.environ]))\n"
                    "out.with_suffix('.tmp').replace(out)\n"
                    "sys.stdin.read()\n")
            names = ("first", "next")
            with cfg.open("w", encoding="utf8") as f:
                for name in names:
                    spec = server(code, root / name)
                    f.write(f'[mcp_servers.{name}]\ncommand=' + json.dumps(spec["command"]) +
                            '\nargs=' + json.dumps(spec["args"]) + '\n')
                f.write('[mcp_servers.first.env]\nHOME=' + json.dumps(str(root / "first.home")) + '\n')
            original = load_config(cfg)
            mux.mux_enable_servers(names, ROOT / "scripts/codex_memory_guard.py", cfg, state, True)
            try:
                daemon_pid = None
                for name in names:
                    launch = load_config(cfg)["mcp_servers"][name]
                    env = dict(os.environ, HOME=str(root / (name + ".home")), CMG_UNDECLARED_FIXTURE="absent")
                    with subprocess.Popen([launch["command"], *launch["args"]], cwd=root, env=env,
                                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                        try:
                            wait_file(root / name, seconds=25)
                            status = mux.mux_status(state)
                            self.assertTrue(status["ok"] and status["pid"])
                            daemon_pid = daemon_pid or status["pid"]
                            self.assertEqual(status["pid"], daemon_pid)
                            self.assertEqual(json.loads((root / name).read_text()), [True, False])
                            for data in (json.dumps(status), mux.registry_path(state).read_text(encoding="utf8"),
                                         mux.daemon_info_path(state).read_text(encoding="utf8")):
                                self.assertNotIn(name + ".home", data)
                        finally:
                            proc.stdin.close()
                            proc.wait(timeout=12)
            finally:
                mux.mux_stop(state)
                mux.mux_disable_servers(names, cfg, state, True)
                self.assertEqual(load_config(cfg), original)

    def test_implicit_state_directory_cannot_be_redirected_by_tool_home(self):
        from cmg.toml_edit import load_config
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            profile = root / "active"
            other = root / "tool"
            profile.mkdir()
            other.mkdir()
            cfg = profile / "config.toml"
            recorded = root / "ready"
            spec = server("import os,pathlib,sys\nassert os.environ['CODEX_HOME']==sys.argv[2]\n"
                          "pathlib.Path(sys.argv[1]).touch();sys.stdin.read()", recorded, other)
            cfg.write_text('[mcp_servers.demo]\ncommand=' + json.dumps(spec["command"]) +
                           '\nargs=' + json.dumps(spec["args"]) +
                           '\n[mcp_servers.demo.env]\nCODEX_HOME=' + json.dumps(str(other)) + '\n')
            with patch.dict(os.environ, {"CODEX_HOME": str(profile)}):
                original = load_config(cfg)
                mux.mux_enable_servers(["demo"], ROOT / "scripts/codex_memory_guard.py", apply=True)
                spec = load_config(cfg)["mcp_servers"]["demo"]
                env = dict(os.environ, CODEX_HOME=str(other), HOME=str(other), USERPROFILE=str(other))
                with subprocess.Popen([spec["command"], *spec["args"]], env=env, cwd=other,
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as bridge:
                    try:
                        until = time.monotonic() + 18
                        while not recorded.exists() and time.monotonic() < until:
                            self.assertIsNone(bridge.poll(), "the tool's home redirected the saved bridge")
                            time.sleep(.05)
                        self.assertTrue(recorded.exists())
                        status = mux.mux_status()
                        self.assertTrue(status["ok"] and status["pid"])
                        entry, = status["backends"]
                        self.assertTrue(entry["running"])
                        self.assertEqual((entry["server"], entry["attached_clients"]), ("demo", 1))
                        self.assertFalse((other / "memory-guard").exists())
                    finally:
                        bridge.stdin.close()
                        mux.mux_stop()
                        bridge.wait(timeout=10)
                mux.mux_disable_servers(["demo"], apply=True)
                self.assertEqual(load_config(cfg), original)

    def test_reconnect_observes_environment_and_absolute_workdir_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            state = base / "state"
            cfg = base / "config.toml"
            one, two = base / "one", base / "two"
            one.mkdir()
            two.mkdir()
            code = ("import json,os,sys,pathlib\n"
                    "for line in sys.stdin:\n"
                    " req=json.loads(line)\n"
                    " result=[os.getenv('TOOL_MARKER'),pathlib.Path.cwd().name]\n"
                    " print(json.dumps({'id':req['id'],'result':result}),flush=True)\n")
            spec = server(code)
            cfg.write_text('[mcp_servers.demo]\ncommand=' + json.dumps(spec["command"]) +
                           '\nargs=' + json.dumps(spec["args"]) + '\ncwd=' + json.dumps(str(one)) +
                           '\n[mcp_servers.demo.env]\nTOOL_MARKER="first-setting"\n')
            mux.mux_enable_servers(["demo"], ROOT / "scripts/codex_memory_guard.py", cfg, state, True)
            saved = mux.registry_path(state).read_bytes()
            daemon = mux.McpMuxDaemon(state)

            def check(client_id, expected):
                backend = daemon._get_or_create_backend("demo")
                self.assertIsNotNone(backend)
                done = threading.Event()
                c = Mock(client_id=client_id)
                c.send_json.side_effect = lambda _: done.set() or True
                backend.attach_client(c)
                backend.handle_client_message(c, {"method": "tools/call", "id": 1})
                self.assertTrue(done.wait(12))
                self.assertEqual(c.send_json.call_args.args[0]["result"], expected)
                return backend

            daemon.start()
            try:
                original = check(1, ["first-setting", "one"])
                old_pid = original.status_dict()["pid"]
                self.assertIs(daemon._get_or_create_backend("demo"), original)
                cfg.write_text(cfg.read_text().replace('first-setting', 'second-setting'))
                self.assertIsNone(daemon._get_or_create_backend("demo"))
                self.assertEqual(original.status_dict()["pid"], old_pid)
                original.detach_client(1)
                current = check(2, ["second-setting", "one"])
                self.assertFalse(original.status_dict()["running"])
                current.detach_client(2)
                cfg.write_text(cfg.read_text().replace(json.dumps(str(one)), json.dumps(str(two))))
                third = check(3, ["second-setting", "two"])
                self.assertFalse(current.status_dict()["running"])
                self.assertNotIn("second-setting", json.dumps(third.status_dict()))
                self.assertEqual(saved, mux.registry_path(state).read_bytes())
                self.assertNotIn(b"first-setting", saved)
                third.detach_client(3)
            finally:
                daemon.stop()

    def test_mapping_changes_refuse_unreadable_or_invalid_registries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            state, cfg = root / "state", root / "config.toml"
            cfg.write_text('[mcp_servers.a]\ncommand="node"\nargs=["a.js"]\n'
                           '[mcp_servers.b]\ncommand="node"\nargs=["b.js"]\n')
            script = ROOT / "scripts/codex_memory_guard.py"
            opts = dict(config_path=cfg, state_dir=state, apply=True)
            mux.mux_enable_servers(["a"], script, **opts)
            registry = mux.registry_path(state)
            original = registry.read_bytes()
            wrapped = cfg.read_bytes()
            read = Path.read_text

            def flaky(path, *args, **kwargs):
                if path == registry:
                    raise PermissionError("temporary lock")
                return read(path, *args, **kwargs)

            with patch.object(Path, "read_text", flaky):
                with self.assertRaisesRegex(RuntimeError, "registry"):
                    mux.mux_enable_servers(["b"], script, **opts)
                with self.assertRaisesRegex(RuntimeError, "registry"):
                    mux.mux_disable_servers(["a"], **opts)
            self.assertEqual(registry.read_bytes(), original)
            for bad in (b"{bad", b"[]", b'{"a":null}', b'{"a":{"command":[]}}'):
                registry.write_bytes(bad)
                with self.assertRaisesRegex(RuntimeError, "registry"):
                    mux.mux_enable_servers(["b"], script, **opts)
                self.assertEqual(registry.read_bytes(), bad)
            self.assertEqual(cfg.read_bytes(), wrapped)
            registry.write_bytes(original)
            self.assertEqual(mux.mux_disable_servers(["a"], **opts)["restored"], [{"server": "a"}])

    @unittest.skipUnless(sys.platform.startswith("linux") and hasattr(os, "pidfd_open"),
                         "Linux pidfd and procfs")
    def test_detached_child_holding_the_owned_pipe_is_stopped(self):
        import socket
        worker = (
            "import socket,signal,sys,time,pathlib\n"
            "signal.signal(signal.SIGTERM,signal.SIG_IGN)\n"
            "s=socket.socket();s.bind(('127.0.0.1',0));s.listen()\n"
            "ready=pathlib.Path(sys.argv[1]);tmp=ready.with_suffix('.tmp')\n"
            "tmp.write_text(str(s.getsockname()[1]));tmp.replace(ready)\n"
            "while ready.exists():time.sleep(.02)\n"
        )
        wrapper = ("import sys,subprocess\n"
                   "p=subprocess.Popen([sys.executable,'-I','-c',sys.argv[1],sys.argv[2]],"
                   "stdin=subprocess.DEVNULL,start_new_session=True)\nsys.stdin.read()\np.wait()\n")
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "child"
            b = mux.SharedMcpBackend("isolated", server(wrapper, worker, marker))
            with subprocess.Popen([sys.executable, "-I", "-c", "import sys; sys.stdin.read()"],
                                  stdin=subprocess.PIPE, start_new_session=True) as separate:
                try:
                    b.ensure_started()
                    wait_file(marker, seconds=15)
                    port = int(marker.read_text())
                    with socket.create_connection(("127.0.0.1", port), timeout=2):
                        pass
                    b.shutdown()
                    b._reader_thread.join(3)
                    self.assertFalse(b._reader_thread.is_alive())
                    with self.assertRaises(OSError):
                        socket.create_connection(("127.0.0.1", port), timeout=.5).close()
                    self.assertIsNone(separate.poll())
                finally:
                    marker.unlink(missing_ok=True)
                    b.shutdown()
                    separate.stdin.close()
                    separate.wait(timeout=6)

    def test_relative_workdir_preserves_the_bridge_directory(self):
        from cmg.toml_edit import load_config
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            cfg = base / "config.toml"
            server_dir = base / "project" / "tools"
            server_dir.mkdir(parents=True)
            observed = base / "observed"
            state = base / "state"
            # Publish only the completed path. A reader can see an empty
            # file between open() and write_text() flushing its buffer.
            spec = server("import os,sys,pathlib\np=pathlib.Path(sys.argv[1]);"
                          "tmp=p.with_suffix('.tmp');tmp.write_text(os.getcwd(),encoding='utf8');"
                          "tmp.replace(p);sys.stdin.read()", observed)
            cfg.write_text('[mcp_servers.example]\ncwd="tools"\ncommand=' + json.dumps(spec["command"]) +
                           '\nargs=' + json.dumps(spec["args"]) + '\n')
            original = load_config(cfg)
            mux.mux_enable_servers(["example"], ROOT / "scripts/codex_memory_guard.py", cfg, state, True)
            launch = load_config(cfg)["mcp_servers"]["example"]
            env = dict(os.environ, CODEX_HOME=str(base))
            with subprocess.Popen([launch["command"], *launch["args"]], env=env, cwd=server_dir,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as bridge:
                try:
                    until = time.monotonic() + 18
                    while not observed.exists() and time.monotonic() < until:
                        self.assertIsNone(bridge.poll(), "the relative cwd was applied a second time")
                        time.sleep(.05)
                    self.assertEqual(Path(observed.read_text(encoding="utf8")), server_dir)
                finally:
                    bridge.stdin.close()
                    mux.mux_stop(state)
                    bridge.wait(timeout=10)
            mux.mux_disable_servers(["example"], config_path=cfg, state_dir=state, apply=True)
            self.assertEqual(load_config(cfg), original)

    def test_cached_and_pending_initialization_reject_incompatible_clients(self):
        for cached in (True, False):
            for requested in ({"protocolVersion": "2025-11-25", "capabilities": {"sampling": {}}},
                              {"protocolVersion": "2024-11-05", "capabilities": {}}):
                with self.subTest(cached=cached, requested=requested):
                    b = mux.SharedMcpBackend("compatibility", {})
                    b.ensure_started = Mock()
                    b._write_backend = Mock(return_value=True)
                    one, two, three = (Mock(client_id=i) for i in range(1, 4))
                    for client in (one, two, three):
                        b.attach_client(client)
                    agreed = {"protocolVersion": "2025-11-25", "capabilities": {}}
                    b.handle_client_message(one, {"method": "initialize", "id": 1, "params": agreed})
                    mid = b._write_backend.call_args.args[0]["id"]
                    b.detach_client(one.client_id)
                    if cached:
                        b._dispatch_backend_message({"id": mid, "result": agreed})
                    b.handle_client_message(two, {"method": "initialize", "id": 2, "params": requested})
                    two.send_json.assert_called_once()
                    self.assertIn("error", two.send_json.call_args.args[0])
                    two.close.assert_called_once()
                    b.handle_client_message(two, {"method": "tools/call", "id": 3})
                    b.handle_client_message(three, {"method": "initialize", "id": 4, "params": agreed})
                    if not cached:
                        b._dispatch_backend_message({"id": mid, "result": agreed})
                    self.assertEqual(three.send_json.call_args.args[0]["result"], agreed)
                    self.assertEqual(b._write_backend.call_count, 1)
                    self.assertEqual(b.status_dict()["attached_clients"], 1)
                    b.shutdown()

    def test_heartbeat_works_with_multiple_idle_clients(self):
        backend = mux.SharedMcpBackend("ping", {})
        backend.ensure_started = Mock()
        backend._write_backend = Mock(return_value=True)
        clients = [Mock(client_id=i) for i in (1, 2)]
        for client in clients:
            backend.attach_client(client)
        for idx in (0, "health"):
            backend._dispatch_backend_message({"jsonrpc": "2.0", "method": "ping", "id": idx})
            self.assertEqual(backend._write_backend.call_args.args[0],
                             {"jsonrpc": "2.0", "id": idx, "result": {}})
        for client in clients:
            client.send_json.assert_not_called()
        self.assertFalse(backend._callbacks)

    def test_only_final_subscription_waiter_cancels_upstream(self):
        for departure in ("cancel", "disconnect"):
            with self.subTest(departure=departure):
                b = mux.SharedMcpBackend("resource", {})
                b.ensure_started = Mock()
                b._write_backend = Mock(return_value=True)
                a, c = Mock(client_id=1), Mock(client_id=2)
                b.attach_client(a)
                b.attach_client(c)
                sub = {"method": "resources/subscribe", "id": 97, "params": {"uri": "test://common"}}
                cancel = {"method": "notifications/cancelled", "params": {"requestId": 97}}
                b.handle_client_message(a, sub)
                mid = b._write_backend.call_args.args[0]["id"]
                b.handle_client_message(c, sub)
                b.handle_client_message(a, cancel)
                self.assertEqual(b._write_backend.call_count, 1)
                if departure == "cancel":
                    b.handle_client_message(c, cancel)
                else:
                    b.detach_client(2)
                self.assertEqual(b._write_backend.call_count, 2)
                last = b._write_backend.call_args.args[0]
                self.assertEqual(last["method"], "notifications/cancelled")
                self.assertEqual(last["params"]["requestId"], mid)
                self.assertIn(mid, b._cancelled)
                b._dispatch_backend_message({"id": mid, "error": {"code": -32800, "message": "Cancelled"}})
                self.assertFalse(b._cancelled)
                self.assertFalse(b._subscription_changes)
                a.send_json.assert_not_called()
                c.send_json.assert_not_called()
                b.shutdown()

    def test_unanswered_subscription_cancellation_requires_an_explicit_reconnect(self):
        b = mux.SharedMcpBackend("resource", {})
        b.ensure_started = Mock()
        b._write_backend = Mock(return_value=True)
        a, c = Mock(client_id=1), Mock(client_id=2)
        for client in (a, c):
            b.attach_client(client)
            b.handle_client_message(client, {"method": "initialize", "id": 1})
            if client is a:
                init = b._write_backend.call_args.args[0]["id"]
                b._dispatch_backend_message({"id": init, "result": {}})
            client.reset_mock()
        proc = b._proc = Mock()
        b.handle_client_message(a, {"method": "resources/subscribe", "id": 9, "params": {"uri": "test://one"}})
        b.handle_client_message(a, {"method": "notifications/cancelled", "params": {"requestId": 9}})
        b.handle_client_message(c, {"method": "tools/call", "id": 7})
        c.send_json.assert_called_once()
        self.assertIn("reconnect", c.send_json.call_args.args[0]["error"]["message"].lower())
        proc.stop_tree.assert_called_once_with()
        a.close.assert_called_once()
        c.close.assert_called_once()
        self.assertFalse(b._subscription_changes)

    def test_cancelled_subscription_cannot_transfer_a_private_prompt(self):
        for departure in ("cancel", "disconnect"):
            for join in (False, True):
                with self.subTest(departure=departure, join=join):
                    backend = mux.SharedMcpBackend("subscriptions", {})
                    backend.ensure_started = Mock()
                    backend._write_backend = Mock(return_value=True)
                    first, other = Mock(client_id=1), Mock(client_id=2)
                    backend.attach_client(first)
                    backend.attach_client(other)
                    request = {"id": 1, "method": "resources/subscribe", "params": {"uri": "test://resource"}}
                    backend.handle_client_message(first, request)
                    change = backend._write_backend.call_args.args[0]["id"]
                    if join:
                        backend.handle_client_message(other, request)
                    backend.handle_client_message(other, {"id": 2, "method": "tools/call"})
                    if departure == "cancel":
                        backend.handle_client_message(first, {"method": "notifications/cancelled",
                                                             "params": {"requestId": 1}})
                    else:
                        backend.detach_client(1)
                    backend._dispatch_backend_message({"id": "late", "method": "elicitation/create",
                                                       "params": {"message": "only first"}})
                    first.send_json.assert_not_called()
                    other.send_json.assert_not_called()
                    rejected = backend._write_backend.call_args.args[0]
                    self.assertEqual(rejected["id"], "late")
                    self.assertIn("error", rejected)
                    self.assertFalse(backend._callbacks)
                    backend._dispatch_backend_message({"id": change, "error": {"code": -32000, "message": "done"}})
                    self.assertEqual(other.send_json.call_count, int(join))
                    backend._dispatch_backend_message({"id": "safe", "method": "sampling/createMessage"})
                    self.assertEqual(other.send_json.call_args.args[0]["method"], "sampling/createMessage")
                    first.send_json.assert_not_called()
                    backend.shutdown()

    def test_roots_change_routes_only_to_its_sender(self):
        for busy in (False, True):
            with self.subTest(busy=busy):
                backend = mux.SharedMcpBackend("workspaces", {})
                backend.ensure_started = Mock()
                backend._write_backend = Mock(return_value=True)
                first, second = Mock(client_id=1), Mock(client_id=2)
                backend.attach_client(first)
                backend.attach_client(second)
                if busy:
                    backend.handle_client_message(second, {"method": "tools/call", "id": 5})
                backend.handle_client_message(first, {"method": "notifications/roots/list_changed"})
                callback = {"id": "roots", "method": "roots/list"}
                backend._dispatch_backend_message(callback)
                first.send_json.assert_called_once()
                second.send_json.assert_not_called()
                forwarded = first.send_json.call_args.args[0]
                reply = {"id": forwarded["id"], "result": {"roots": [{"uri": "file:///one"}]}}
                backend._write_backend.reset_mock()
                backend.handle_client_message(second, reply)
                backend._write_backend.assert_not_called()
                backend.handle_client_message(first, reply)
                backend._write_backend.assert_called_once_with({**reply, "id": "roots"})
                backend.shutdown()

    def test_conflicting_or_departing_roots_owner_invalidates_shared_workspace(self):
        for conflict in (False, True):
            with self.subTest(conflict=conflict):
                backend = mux.SharedMcpBackend("workspaces", {})
                backend.ensure_started = Mock()
                backend._write_backend = Mock(return_value=True)
                first, second = Mock(client_id=1), Mock(client_id=2)
                backend.attach_client(first)
                backend.attach_client(second)
                proc = backend._proc = Mock()
                change = {"method": "notifications/roots/list_changed"}
                backend.handle_client_message(first, change)
                if conflict:
                    backend.handle_client_message(second, change)
                else:
                    backend.detach_client(first.client_id)
                proc.stop_tree.assert_called_once_with()
                second.close.assert_called_once()
                self.assertEqual(backend.status_dict()["attached_clients"], 0)

    def test_rejected_workspace_notification_invalidates_a_stalled_transport(self):
        backend = mux.SharedMcpBackend("full", {})
        backend.ensure_started = Mock()
        one, two = Mock(client_id=1), Mock(client_id=2)
        backend.attach_client(one)
        backend.attach_client(two)
        proc = backend._proc = Mock()
        backend._outbox = mux._WriteBuffer()
        for n in range(128):
            self.assertTrue(backend._outbox.offer({"method": "tools/call", "id": n}))
        backend.handle_client_message(one, {"jsonrpc": "2.0", "method": "notifications/roots/list_changed"})
        self.assertFalse(backend.status_dict()["running"])
        proc.stop_tree.assert_called_once_with()
        one.close.assert_called_once()
        two.close.assert_called_once()

    def test_shared_subscription_changes_follow_acknowledgments_and_cancellations(self):
        b = mux.SharedMcpBackend("overlap", {})
        b.ensure_started = Mock()
        b._write_backend = Mock(return_value=True)
        first, second = Mock(client_id=1), Mock(client_id=2)
        b.attach_client(first)
        b.attach_client(second)
        subscribe = {"method": "resources/subscribe", "id": 1,
                     "params": {"uri": "test://one", "_meta": {"progressToken": 2}}}
        change = {"method": "notifications/resources/updated", "params": {"uri": "test://one"}}
        b.handle_client_message(first, subscribe)
        b.handle_client_message(second, subscribe)
        self.assertEqual(b._write_backend.call_count, 1)
        mid = b._write_backend.call_args.args[0]["id"]
        b.handle_client_message(first, {"method": "notifications/cancelled", "params": {"requestId": 1}})
        b._dispatch_backend_message({"method": "notifications/progress", "params": {"progressToken": mid}})
        b._dispatch_backend_message(change)
        first.send_json.assert_not_called()
        second.send_json.assert_not_called()
        b._dispatch_backend_message({"id": mid, "result": {}})
        b._dispatch_backend_message(change)
        self.assertEqual([c.args[0] for c in second.send_json.call_args_list], [{"id": 1, "result": {}}, change])
        first.send_json.assert_not_called()
        b.handle_client_message(second, {"id": 5, "method": "resources/unsubscribe", "params": change["params"]})
        rid = b._write_backend.call_args.args[0]["id"]
        b._dispatch_backend_message({"id": rid, "error": {"code": -32000, "message": "Retry"}})
        self.assertIn("error", second.send_json.call_args.args[0])
        b._dispatch_backend_message(change)
        self.assertEqual(second.send_json.call_args.args[0], change)
        b.detach_client(2)
        release = b._write_backend.call_args.args[0]
        self.assertEqual(release["method"], "resources/unsubscribe")
        self.assertNotEqual(release["id"], rid)
        b._dispatch_backend_message({"id": release["id"], "result": {}})
        b._dispatch_backend_message(change)
        first.send_json.assert_not_called()

    def test_coalesced_subscription_sends_prompts_only_to_the_original_caller(self):
        b = mux.SharedMcpBackend("subscriptions", {})
        b.ensure_started = Mock()
        b._write_backend = Mock(return_value=True)
        one, two = Mock(client_id=1), Mock(client_id=2)
        for client in (one, two):
            b.attach_client(client)
            b.handle_client_message(client, {"method": "resources/subscribe", "id": client.client_id,
                                              "params": {"uri": "test://same"}})
        self.assertEqual(b._write_backend.call_count, 1)
        mid = b._write_backend.call_args.args[0]["id"]
        b._dispatch_backend_message({"method": "elicitation/create", "id": 5, "params": {"message": "private"}})
        one.send_json.assert_called_once()
        two.send_json.assert_not_called()
        callback = one.send_json.call_args.args[0]["id"]
        reply = {"id": callback, "result": {"action": "accept"}}
        b.handle_client_message(two, reply)
        self.assertEqual(b._write_backend.call_count, 1)
        b.handle_client_message(one, reply)
        self.assertEqual(b._write_backend.call_args.args[0], {**reply, "id": 5})
        b._dispatch_backend_message({"id": mid, "result": {}})
        for client in (one, two):
            self.assertEqual(client.send_json.call_args.args[0], {"id": client.client_id, "result": {}})
        b.shutdown()

    def test_case_sensitive_path_exclusions_and_attachment(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            spec = {"command": "custom-tool", "args": [], "env": {"path": "data"}}
            mux.save_registry({"demo": spec}, state)
            for windows in (False, True):
                with self.subTest(windows=windows), patch.object(mux, "IS_WINDOWS", windows), \
                        patch.dict(os.environ, {"PATH": "client-bin"}):
                    env = mux._base_environment(["path"])
                    self.assertEqual("PATH" in env, not windows)
                    self.assertNotIn("PATH", mux._base_environment(["PATH"]))
                    daemon = mux.McpMuxDaemon(state)
                    b = daemon._get_or_create_backend("demo", client_path="client-bin")
                    self.assertEqual("client_path" in b.spec, not windows)
                    with patch.object(mux.shutil, "which", return_value="resolved"):
                        _, launched, _ = b._build_launch_command()
                    self.assertEqual(launched["PATH"], "data" if windows else "client-bin")
                    self.assertEqual(launched.get("path"), None if windows else "data")
                    b.shutdown()

    def test_live_failed_unsubscribe_releases_resource_without_closing_other_client(self):
        import queue
        code = (
            "import pathlib,sys,json,time\n"
            "started,allow,released=map(pathlib.Path,sys.argv[1:])\n"
            "active=False;attempts=0\n"
            "for line in sys.stdin:\n"
            " m=json.loads(line);op=m.get('method')\n"
            " if 'id' not in m:continue\n"
            " if op=='resources/subscribe':active=True\n"
            " if op=='resources/unsubscribe':\n"
            "  attempts+=1\n"
            "  if attempts==1:\n"
            "   started.touch()\n"
            "   while not allow.exists():time.sleep(.01)\n"
            "   print(json.dumps({'id':m['id'],'error':{'code':-32000,'message':'busy'}}));continue\n"
            "  active=False;released.touch()\n"
            " print(json.dumps({'id':m['id'],'result':[active,attempts]}))\n"
        )
        with tempfile.TemporaryDirectory() as td:
            started, allow, released = (Path(td) / name for name in ("started", "allow", "released"))
            b = mux.SharedMcpBackend("events", server(code, started, allow, released))
            first, other = Mock(client_id=1), Mock(client_id=2)
            inbox = queue.Queue()
            for c in (first, other):
                c.send_json.side_effect = lambda msg: inbox.put(msg) or True
            try:
                b.attach_client(first)
                b.attach_client(other)
                pid = b.status_dict()["pid"]
                params = {"uri": "test://events"}
                b.handle_client_message(first, {"method": "resources/subscribe", "id": 1, "params": params})
                self.assertEqual(inbox.get(timeout=12)["result"], [True, 0])
                b.handle_client_message(first, {"method": "resources/unsubscribe", "id": 2, "params": params})
                wait_file(started)
                b.detach_client(1)
                allow.touch()
                wait_file(released)
                b.handle_client_message(other, {"method": "tools/call", "id": 3})
                self.assertEqual(inbox.get(timeout=12), {"id": 3, "result": [False, 2]})
                self.assertEqual(b.status_dict()["pid"], pid)
                self.assertFalse(b._subscriptions or b._subscription_changes or b._cancelled)
            finally:
                allow.touch()
                b.shutdown()

    def test_persistent_unsubscribe_errors_do_not_produce_a_retry_loop(self):
        b = mux.SharedMcpBackend("events", {})
        b.ensure_started = Mock()
        b._write_backend = Mock(return_value=True)
        first, other = Mock(client_id=1), Mock(client_id=2)
        b.attach_client(first)
        b.attach_client(other)
        uri = "test://events"
        b._subscriptions[uri] = {1}
        b.handle_client_message(first, {"method": "resources/unsubscribe", "id": 2, "params": {"uri": uri}})
        b.detach_client(1)
        for _ in range(2):
            mid = b._write_backend.call_args.args[0]["id"]
            b._dispatch_backend_message({"id": mid, "error": {"code": -32000, "message": "busy"}})
        self.assertEqual(b._write_backend.call_count, 2)
        self.assertEqual(b._subscriptions[uri], set())
        self.assertFalse(b._subscription_changes)
        b.detach_client(2)
        self.assertEqual(b._write_backend.call_count, 3)
        b._dispatch_backend_message({"id": b._write_backend.call_args.args[0]["id"], "result": {}})
        self.assertFalse(b._subscriptions or b._subscription_changes)
        b.shutdown()

    def test_disconnected_unsubscribe_finishes_without_cancelling_the_cleanup(self):
        for reply in ("success", "failure", "cancel_then_failure"):
            with self.subTest(reply=reply):
                b = mux.SharedMcpBackend("leaving", {})
                b.ensure_started = Mock()
                b._write_backend = Mock(return_value=True)
                first, other = Mock(client_id=1), Mock(client_id=2)
                b.attach_client(first)
                b.attach_client(other)
                params = {"uri": "test://events"}
                b.handle_client_message(first, {"method": "resources/subscribe", "id": 2, "params": params})
                b._dispatch_backend_message({"id": b._write_backend.call_args.args[0]["id"], "result": {}})
                b.handle_client_message(first, {"method": "resources/unsubscribe", "id": 3, "params": params})
                release = b._write_backend.call_args.args[0]["id"]
                if reply == "cancel_then_failure":
                    b.handle_client_message(first, {"method": "notifications/cancelled", "params": {"requestId": 3}})
                b.detach_client(1)
                if reply != "cancel_then_failure":
                    self.assertEqual(b._write_backend.call_count, 2)
                if reply == "success":
                    b._dispatch_backend_message({"id": release, "result": {}})
                    self.assertEqual(b._write_backend.call_count, 2)
                else:
                    b._dispatch_backend_message({"id": release, "error": {"code": -32000, "message": "Cancelled"}})
                    retry = b._write_backend.call_args.args[0]
                    self.assertEqual(retry["method"], "resources/unsubscribe")
                    self.assertNotEqual(retry["id"], release)
                    b._dispatch_backend_message({"id": retry["id"], "result": {}})
                self.assertFalse(b._subscriptions or b._subscription_changes or b._cancelled)
                b._dispatch_backend_message({"method": "notifications/resources/updated", "params": params})
                other.send_json.assert_not_called()
                b.handle_client_message(other, {"id": 4, "method": "tools/call"})
                b._dispatch_backend_message({"id": b._write_backend.call_args.args[0]["id"], "result": {"ok": True}})
                self.assertEqual(other.send_json.call_args.args[0], {"id": 4, "result": {"ok": True}})
                b.shutdown()

    def test_abandoned_or_failed_resource_subscription_has_no_local_recipients(self):
        b = mux.SharedMcpBackend("idle", {})
        b.ensure_started = Mock()
        b._write_backend = Mock(return_value=True)
        listener, observer = Mock(client_id=1), Mock(client_id=2)
        b.attach_client(listener)
        b.attach_client(observer)
        params = {"uri": "file:///temp"}
        request = {"method": "resources/subscribe", "id": 3, "params": params}
        b.handle_client_message(listener, request)
        mid = b._write_backend.call_args.args[0]["id"]
        b._dispatch_backend_message({"id": mid, "error": {"code": -32602, "message": "Invalid URI"}})
        b._dispatch_backend_message({"method": "notifications/resources/updated", "params": params})
        self.assertEqual(listener.send_json.call_count, 1)
        self.assertIn("error", listener.send_json.call_args.args[0])
        b.handle_client_message(listener, request)
        next_id = b._write_backend.call_args.args[0]["id"]
        self.assertNotEqual(mid, next_id)
        b.detach_client(1)
        b._dispatch_backend_message({"id": next_id, "result": {}})
        release = b._write_backend.call_args.args[0]
        self.assertEqual(release["method"], "resources/unsubscribe")
        b._dispatch_backend_message({"id": release["id"], "result": {}})
        b._dispatch_backend_message({"method": "notifications/resources/updated", "params": params})
        observer.send_json.assert_not_called()
        self.assertFalse(b._subscriptions)
        self.assertFalse(b._subscription_changes)

    def test_only_subscribers_receive_updates_and_last_departure_unsubscribes(self):
        import queue
        code = (
            "import sys,json\n"
            "counts={'resources/subscribe':0,'resources/unsubscribe':0};active=False\n"
            "def emit(**m):print(json.dumps(m),flush=True)\n"
            "for raw in sys.stdin:\n"
            " m=json.loads(raw);op=m['method']\n"
            " if op in counts:counts[op]+=1;active=op=='resources/subscribe'\n"
            " if op=='tools/call' and active:\n"
            "  emit(method='notifications/resources/updated',params={'uri':'file:///example'})\n"
            " emit(id=m['id'],result=dict(counts) if op=='tools/call' else {})\n"
        )
        b = mux.SharedMcpBackend("resources", server(code))
        inboxes = [queue.Queue() for _ in range(3)]
        clients = [Mock(client_id=i + 1) for i in range(3)]

        def send(i, cmd, rid):
            b.handle_client_message(clients[i], {"jsonrpc": "2.0", "method": cmd, "id": rid,
                                                 "params": {"uri": "file:///example"}})

        def receive(i):
            return inboxes[i].get(timeout=10)

        try:
            for i, c in enumerate(clients):
                c.send_json.side_effect = lambda m, i=i: inboxes[i].put(m) or True
                b.attach_client(c)
            for i in (0, 1):
                send(i, "resources/subscribe", 7)
                self.assertEqual(receive(i)["result"], {})
            send(0, "resources/unsubscribe", 8)
            self.assertEqual(receive(0)["result"], {})
            send(1, "tools/call", 9)
            self.assertEqual(receive(1).get("method"), "notifications/resources/updated")
            self.assertEqual(receive(1)["result"], {"resources/subscribe": 1, "resources/unsubscribe": 0})
            self.assertTrue(inboxes[0].empty())
            self.assertTrue(inboxes[2].empty())
            b.detach_client(clients[1].client_id)
            send(0, "tools/call", 10)
            self.assertEqual(receive(0)["result"], {"resources/subscribe": 1, "resources/unsubscribe": 1})
            self.assertTrue(inboxes[2].empty())
        finally:
            b.shutdown()

    def test_unconfirmed_cancel_invalidates_all_clients_without_a_stateless_declaration(self):
        import socket
        code = (
            "import sys,json\n"
            "state=None\n"
            "for line in sys.stdin:\n"
            " m=json.loads(line);method=m['method']\n"
            " if method=='initialize':result={'capabilities':{}}\n"
            " elif method=='notifications/cancelled':continue\n"
            " elif method=='tools/call':\n"
            "  action=m['params']['action']\n"
            "  if action=='keep':state='stored'\n"
            "  if action=='wait':continue\n"
            "  result={'state':state}\n"
            " else:continue\n"
            " print(json.dumps({'id':m['id'],'result':result}),flush=True)\n"
        )
        b = mux.SharedMcpBackend("stateful", server(code))
        channels = []
        try:
            for cid in (1, 2):
                local, peer = socket.socketpair()
                peer.settimeout(10)
                client = mux._ClientSession(cid, local)
                reader = peer.makefile("rb")
                channels.append((client, peer, reader))
                b.attach_client(client)
                b.handle_client_message(client, {"method": "initialize", "id": 1})
                self.assertIn("result", json.loads(reader.readline()))
            first, _, inbox = channels[0]
            def call(idx, action):
                b.handle_client_message(first, {"method": "tools/call", "id": idx, "params": {"action": action}})
            call(2, "keep")
            self.assertEqual(json.loads(inbox.readline())["result"], {"state": "stored"})
            call(3, "wait")
            b.handle_client_message(first, {"method": "notifications/cancelled", "params": {"requestId": 3}})
            call(4, "read")
            reply = json.loads(inbox.readline())
            self.assertEqual(reply["id"], 4)
            self.assertIn("error", reply)
            self.assertIn("reconnect", reply["error"]["message"].lower())
            for _, _, reader in channels:
                self.assertEqual(reader.readline(), b"")
            self.assertFalse(b.status_dict()["running"])
            self.assertEqual(b.status_dict()["attached_clients"], 0)
        finally:
            b.shutdown()
            for client, peer, reader in channels:
                reader.close()
                peer.close()
                client.close()

    def test_personal_bridge_ignores_other_python_home_and_passes_it_to_the_tool(self):
        from cmg.toml_edit import load_config
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            state = base / "guard data"
            profile = base / "profile"
            profile.mkdir()
            cfg = profile / "config.toml"
            recorded = base / "launched"
            home = str(base / "other interpreter")
            code = ("import os,sys,pathlib\n"
                    "assert os.environ['PYTHONHOME']==sys.argv[2]\n"
                    "pathlib.Path(sys.argv[1]).touch();sys.stdin.read()\n")
            spec = server(code, recorded, home)
            cfg.write_text('[mcp_servers.demo]\ncommand=' + json.dumps(spec["command"]) +
                           '\nargs=' + json.dumps(spec["args"]) +
                           '\n[mcp_servers.demo.env]\nPYTHONHOME=' + json.dumps(home) + '\n')
            before = load_config(cfg)
            mux.mux_enable_servers(["demo"], ROOT / "scripts/codex_memory_guard.py", cfg, state, True)
            launch = load_config(cfg)["mcp_servers"]["demo"]
            env = dict(os.environ, CODEX_HOME=str(profile), PYTHONHOME=home)
            with subprocess.Popen([launch["command"], *launch["args"]], env=env, cwd=base,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as bridge:
                try:
                    until = time.monotonic() + 18
                    while not recorded.exists() and time.monotonic() < until:
                        self.assertIsNone(bridge.poll(), "bridge stopped before the tool received its environment")
                        time.sleep(.05)
                    self.assertTrue(recorded.exists())
                    self.assertEqual(launch["args"][:2], ["-I", "-B"])
                finally:
                    bridge.stdin.close()
                    mux.mux_stop(state)
                    bridge.wait(timeout=10)
            self.assertEqual(bridge.returncode, 0)
            mux.mux_disable_servers(["demo"], config_path=cfg, state_dir=state, apply=True)
            self.assertEqual(load_config(cfg), before)

    def test_stateless_restart_is_explicit_and_preserves_the_original_launcher(self):
        from cmg.toml_edit import load_config
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cfg = base / "config.toml"
            cfg.write_text('[mcp_servers.demo]\ncommand="node"\nargs=["tool.js"]\n')
            before = load_config(cfg)
            cli = [sys.executable, "-I", "-B", str(ROOT / "scripts/codex_memory_guard.py"),
                   "mux", "--state-dir", str(base), "enable", "demo", "--config", str(cfg), "--json"]
            for flags in ([], ["--stateless"]):
                preview = json.loads(subprocess.check_output(cli + flags, timeout=18))
                self.assertTrue(preview["dry_run"])
                self.assertFalse(mux.load_registry(base))
                self.assertEqual(load_config(cfg), before)
                result = json.loads(subprocess.check_output(cli + flags + ["--apply"], timeout=18))
                self.assertFalse(result["dry_run"])
                registration = mux.load_registry(base)["demo"]
                self.assertEqual(registration.get("stateless", False), bool(flags))
                self.assertNotIn("stateless", load_config(cfg)["mcp_servers"]["demo"])
                mux.mux_disable_servers(["demo"], config_path=cfg, state_dir=base, apply=True)
                self.assertEqual(load_config(cfg), before)

    def test_late_prompt_from_cancelled_chat_never_reaches_another_client(self):
        import socket
        with tempfile.TemporaryDirectory() as td:
            ready, release = Path(td) / "ready", Path(td) / "release"
            code = (
                "import json,sys,time,pathlib,os\n"
                "ready,release=map(pathlib.Path,sys.argv[1:])\n"
                "def emit(**msg):print(json.dumps(msg),flush=True)\n"
                "for line in sys.stdin:\n"
                " m=json.loads(line)\n"
                " if m.get('method')=='initialize':emit(id=m['id'],result={'capabilities':{}})\n"
                " elif m.get('method')=='tools/call':\n"
                "  tag=m['params']['tag']\n"
                "  if tag=='first':\n"
                "   ready.touch()\n"
                "   while not release.exists():time.sleep(.01)\n"
                "  emit(id='ask',method='elicitation/create',params={'message':tag})\n"
                "  if tag=='second':\n"
                "   answer=json.loads(sys.stdin.readline())\n"
                "   emit(id=m['id'],result={'reply':answer['result']['action']})\n"
            )
            b = mux.SharedMcpBackend("isolation", dict(server(code, ready, release), stateless=True))
            channels = []
            try:
                for cid in (1, 2):
                    local, peer = socket.socketpair()
                    peer.settimeout(12)
                    reader = peer.makefile("rb")
                    c = mux._ClientSession(cid, local)
                    channels.append((c, peer, reader))
                    b.attach_client(c)
                    b.handle_client_message(c, {"method": "initialize", "id": 1})
                    self.assertIn("result", json.loads(reader.readline()))
                first, second = channels[0][0], channels[1][0]
                old_pid = b.status_dict()["pid"]
                b.handle_client_message(first, {"method": "tools/call", "id": 7, "params": {"tag": "first"}})
                wait_file(ready)
                b.handle_client_message(first, {"method": "notifications/cancelled", "params": {"requestId": 7}})
                b.handle_client_message(second, {"method": "tools/call", "id": 7, "params": {"tag": "second"}})
                release.touch()
                prompt = json.loads(channels[1][2].readline())
                self.assertEqual(prompt.get("params", {}).get("message"), "second")
                self.assertNotEqual(old_pid, b.status_dict()["pid"])
                b.handle_client_message(second, {"id": prompt["id"], "result": {"action": "accept"}})
                self.assertEqual(json.loads(channels[1][2].readline()), {"id": 7, "result": {"reply": "accept"}})
                self.assertFalse(b._pending)
            finally:
                release.touch()
                b.shutdown()
                for client, peer, reader in channels:
                    reader.close()
                    peer.close()
                    client.close()

    def test_concurrent_enables_keep_both_profiles_recoverable(self):
        from cmg.toml_edit import load_config
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            state = base / "shared"
            for name in ("one", "two"):
                (base / (name + ".toml")).write_text('[mcp_servers.' + name + ']\ncommand="node"\nargs=["' + name + '.js"]\n')
            worker = (
                "from pathlib import Path\nimport sys,time\n"
                "sys.path.insert(0,sys.argv[1]);from cmg import mux\n"
                "base=Path(sys.argv[2]);name=sys.argv[3];read=mux.load_registry\n"
                "def delayed(state):\n"
                " data=read(state)\n"
                " if name=='one':\n"
                "  (base/'reading').touch();until=time.monotonic()+2\n"
                "  while not (base/'done').exists() and time.monotonic()<until:time.sleep(.02)\n"
                " return data\n"
                "mux.load_registry=delayed\n"
                "mux.mux_enable_servers([name],Path(sys.argv[1])/'codex_memory_guard.py',"
                "base/(name+'.toml'),base/'shared',True)\n"
                "if name=='two':(base/'done').touch()\n"
            )
            cmd = [sys.executable, "-B", "-I", "-c", worker, str(ROOT / "scripts"), str(base)]
            with subprocess.Popen([*cmd, "one"]) as first:
                wait_file(base / "reading", seconds=15)
                subprocess.run([*cmd, "two"], check=True, timeout=18)
                self.assertEqual(first.wait(timeout=15), 0)
            self.assertEqual(set(mux.load_registry(state)), {"one", "two"})
            for name in ("one", "two"):
                path = base / (name + ".toml")
                self.assertIn("attach", load_config(path)["mcp_servers"][name]["args"])
                result = mux.mux_disable_servers([name], config_path=path, state_dir=state, apply=True)
                self.assertEqual(result["restored"], [{"server": name}])
                self.assertEqual(load_config(path)["mcp_servers"][name]["args"], [name + ".js"])
            self.assertEqual(mux.load_registry(state), {})

    def test_cancelled_call_without_result_does_not_claim_the_next_callback(self):
        import socket
        code = (
            "import sys,json\n"
            "read=lambda:json.loads(sys.stdin.readline())\n"
            "def send(**data): print(json.dumps(data),flush=True)\n"
            "init=read();send(id=init['id'],result={'capabilities':{}})\n"
            "other=read()\n"
            "if other.get('method')=='notifications/initialized':other=read()\n"
            "if other['params']['tag']=='first':\n"
            " cancel=read()\n"
            " assert cancel['params']['requestId']==other['id']\n"
            " send(method='notifications/message',params={'cancel_received':other['id']})\n"
            " other=read()\n"
            "assert other['params']['tag']=='second'\n"
            "send(id='confirm',method='elicitation/create',params={'message':'second','received':other['id']})\n"
            "reply=read()\n"
            "send(id=other['id'],result={'answered':reply.get('result',{}).get('action')})\n"
            "sys.stdin.read()\n"
        )
        b = mux.SharedMcpBackend("cancel", dict(server(code), stateless=True))
        channels = []
        try:
            for i in (1, 2):
                local, peer = socket.socketpair()
                peer.settimeout(10)
                client = mux._ClientSession(i, local)
                reader = peer.makefile("rb")
                channels.append((client, peer, reader))
                b.attach_client(client)
                b.handle_client_message(client, {"method": "initialize", "id": 1})
                self.assertIn("result", json.loads(reader.readline()))
            first, _, _ = channels[0]
            second, _, inbox = channels[1]
            b.handle_client_message(first, {"method": "tools/call", "id": 2, "params": {"tag": "first"}})
            b.handle_client_message(first, {"method": "notifications/cancelled", "params": {"requestId": 2}})
            cancelled = json.loads(inbox.readline())["params"]["cancel_received"]
            b.detach_client(1)
            b.handle_client_message(second, {"method": "tools/call", "id": 2, "params": {"tag": "second"}})
            callback = json.loads(inbox.readline())
            self.assertEqual(callback.get("method"), "elicitation/create")
            self.assertEqual(callback["params"]["message"], "second")
            self.assertNotEqual(cancelled, callback["params"]["received"])
            b.handle_client_message(second, {"id": callback["id"], "result": {"action": "accept"}})
            self.assertEqual(json.loads(inbox.readline()), {"id": 2, "result": {"answered": "accept"}})
            self.assertFalse(b._pending)
        finally:
            b.shutdown()
            for client, peer, reader in channels:
                reader.close()
                peer.close()
                client.close()

    def test_late_cancelled_reply_cannot_complete_a_reused_client_id(self):
        b = mux.SharedMcpBackend("fixture", {})
        b.ensure_started = Mock()
        b._write_backend = Mock(return_value=True)
        client = Mock(client_id=1)
        b.attach_client(client)
        b.handle_client_message(client, {"method": "tools/call", "id": 0})
        old = b._write_backend.call_args.args[0]["id"]
        b.handle_client_message(client, {"method": "notifications/cancelled", "params": {"requestId": 0}})
        b.handle_client_message(client, {"method": "tools/call", "id": 0})
        new = b._write_backend.call_args.args[0]["id"]
        self.assertNotEqual(old, new)
        b._dispatch_backend_message({"id": old, "result": "late"})
        client.send_json.assert_not_called()
        b._dispatch_backend_message({"id": new, "result": "current"})
        client.send_json.assert_called_once_with({"id": 0, "result": "current"})

    def test_cancellation_has_capacity_when_the_normal_queue_is_full(self):
        b = mux.SharedMcpBackend("one", {})
        b.ensure_started = Mock()
        who = Mock(client_id=7)
        b.attach_client(who)
        b._outbox = mux._WriteBuffer()
        b.handle_client_message(who, {"id": 13, "method": "tools/call", "params": {"_meta": {"progressToken": "x"}}})
        for i in range(127):
            self.assertTrue(b._outbox.offer({"method": "ordinary"}))
        self.assertFalse(b._outbox.offer({"method": "ordinary"}))
        b.handle_client_message(who, {"method": "notifications/cancelled", "params": {"requestId": 13}})
        b._outbox.close(drain=True)
        first = json.loads(b._outbox.take())
        for _ in range(127):
            b._outbox.take()
        raw = b._outbox.take()
        self.assertIsNotNone(raw)
        self.assertEqual(json.loads(raw)["params"]["requestId"], first["id"])
        self.assertNotIn(first["id"], b._progress)

    def test_rejected_cancellation_fails_a_live_transport(self):
        b = mux.SharedMcpBackend("one", {})
        b.ensure_started = Mock()
        client = Mock(client_id=1)
        b.attach_client(client)
        b._proc = Mock()
        b._write_backend = Mock(side_effect=[True, False])
        b.handle_client_message(client, {"method": "tools/call", "id": 9})
        b.handle_client_message(client, {"method": "notifications/cancelled", "params": {"requestId": 9}})
        client.close.assert_called_once()
        self.assertFalse(b.status_dict()["running"])

    def test_second_bridge_uses_its_own_search_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            a, b = base / "first", base / "second"
            a.mkdir()
            b.mkdir()
            filename = "entry.exe" if os.name == "nt" else "entry"
            for directory in (a, b):
                program = directory / filename
                program.write_bytes(b"fixture")
                program.chmod(0o755)
            mux.save_registry({"a": {"command": filename, "env": {"PATH": str(a)}},
                               "b": {"command": filename}}, base)
            daemon = mux.McpMuxDaemon(state_dir=base)
            with patch.dict(os.environ, {"PATH": str(a)}):
                first = daemon._get_or_create_backend("a", client_path=str(b))
                second = daemon._get_or_create_backend("b", client_path=str(b))
                self.assertEqual(Path(first._build_launch_command()[0][0]), a / filename)
                self.assertEqual(Path(second._build_launch_command()[0][0]), b / filename)
                self.assertEqual(second._build_launch_command()[1]["PATH"], str(b))
                self.assertNotIn(str(b), mux.registry_path(base).read_text(encoding="utf8"))

    def test_callback_response_is_not_discarded_by_a_full_normal_queue(self):
        b = mux.SharedMcpBackend("full", {})
        b.ensure_started = Mock()
        client = Mock(client_id=1)
        b.attach_client(client)
        b._outbox = mux._WriteBuffer()
        for i in range(128):
            self.assertTrue(b._outbox.offer({"method": "sample", "id": i}))
        self.assertFalse(b._outbox.offer({"method": "sample", "id": 128}))
        b._dispatch_backend_message({"id": 64, "method": "elicitation/create"})
        callback = client.send_json.call_args.args[0]["id"]
        answer = {"id": callback, "result": {"action": "decline"}}
        b.handle_client_message(client, answer)
        for i in range(128):
            self.assertEqual(json.loads(b._outbox.take())["id"], i)
        b._outbox.close(drain=True)
        raw = b._outbox.take()
        self.assertIsNotNone(raw)
        self.assertEqual(json.loads(raw), {**answer, "id": 64})
        self.assertNotIn(callback, b._callbacks)

    def test_rejected_reply_preserves_route_for_retry_if_transport_is_not_started(self):
        b = mux.SharedMcpBackend("full", {})
        b.ensure_started = Mock()
        b._write_backend = Mock(side_effect=[False, True])
        client = Mock(client_id=1)
        b.attach_client(client)
        b._dispatch_backend_message({"id": 18, "method": "sampling/createMessage"})
        callback = client.send_json.call_args.args[0]["id"]
        response = {"id": callback, "result": {}}
        b.handle_client_message(client, response)
        self.assertIn(callback, b._callbacks)
        b.handle_client_message(client, response)
        self.assertNotIn(callback, b._callbacks)
        self.assertEqual(b._write_backend.call_count, 2)
