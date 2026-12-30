"""Desktop activation, real process exit, stale PID and duplicate launch regression tests."""

import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "plugins" / "codex-memory-guard"
sys.path.insert(0, str(ROOT / "scripts"))

import codex_memory_guard as cli
from cmg import watch


class DesktopTests(unittest.TestCase):
    def test_automatic_commands_cannot_apply(self):
        for args in [["desktop"], ["autostart", "enable"]]:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.build_parser().parse_args(["watch", *args, "--apply"])

    @unittest.skipUnless(os.name == "nt", "Packaged Windows desktop")
    def test_all_desktop_invocations_reject_elevation_before_reading_settings(self):
        import ctypes
        for options in ([], ["--state-dir", "custom state"], ["--state-dir=custom"]):
            args = cli.build_parser().parse_args(["watch", *options, "desktop", "--no-notify"])
            with self.subTest(options=options), patch.object(ctypes.windll.shell32, "IsUserAnAdmin", return_value=1), \
                    patch.object(watch, "_enabled", return_value=False) as enabled:
                with self.assertRaisesRegex(SystemExit, "non-elevated"):
                    args.func(args)
                enabled.assert_not_called()

    def test_autostart_never_ignores_a_custom_state_directory(self):
        from unittest.mock import Mock
        fake = Mock()
        fake.configure.return_value = {}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {"cmg.activation": fake}), \
                patch.object(sys, "platform", "win32"), contextlib.redirect_stdout(io.StringIO()):
            custom = Path(tmp) / "manual state"
            for action in ("enable", "status", "disable"):
                args = cli.build_parser().parse_args(["watch", "--state-dir", str(custom), "autostart", action])
                with self.subTest(action=action), self.assertRaisesRegex(SystemExit, "--state-dir"):
                    args.func(args)
            fake.configure.assert_not_called()
            self.assertFalse(custom.exists())
            self.assertEqual(cli.main(["watch", "autostart", "status"]), 0)
            fake.configure.assert_called_once_with("status")

    @unittest.skipUnless(os.name == "nt", "Windows Task Scheduler")
    def test_task_readback_falls_back_and_retains_ownership_checks(self):
        from cmg import activation
        failed = subprocess.CompletedProcess([], 1, stdout=b"")
        for label in (activation.MARKER, "another application"):
            body = f"<Task><Description>{label}</Description></Task>".encode("utf-16-le")
            response = subprocess.CompletedProcess([], 0, stdout=body)
            with patch.object(activation.subprocess, "run", side_effect=[failed, response]) as commands:
                if label == activation.MARKER:
                    self.assertIsNotNone(activation._registered("example"))
                else:
                    with self.assertRaisesRegex(RuntimeError, "Unrelated"):
                        activation._registered("example")
                self.assertEqual(Path(commands.call_args.args[0][0]).name.lower(), "cscript.exe")

    @unittest.skipUnless(os.name == "nt", "Windows Task Scheduler")
    def test_task_query_failure_does_not_authorize_registration(self):
        from cmg import activation
        failed = subprocess.CompletedProcess([], 1, stdout=b"")
        absent = subprocess.CompletedProcess([], 0, stdout="TASK_NOT_FOUND".encode("utf-16-le"))
        with patch.object(activation.subprocess, "run", side_effect=[failed, absent]):
            self.assertIsNone(activation._registered("example"))
        with patch.object(activation, "user_sid", return_value="S-1-5-21-123-1001"), \
                patch.object(activation, "_entrypoint", return_value=Path("test.py")), \
                patch.object(activation, "_register_change") as register, \
                patch.object(activation.subprocess, "run", return_value=failed):
            with self.assertRaisesRegex(RuntimeError, "Could not verify"):
                activation.configure("enable")
            register.assert_not_called()

    def test_stale_pid_cannot_stop_a_reused_process(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            watch._pid_file(state).write_text(str(os.getpid()))
            self.assertFalse(watch.watch_status(state)["running"])
            self.assertFalse(watch.stop_watch_background(state)["stopped"])
            self.assertFalse((state / "watch.stop").exists())

    @unittest.skipUnless(os.name == "nt", "Packaged Windows desktop")
    def test_event_is_specific_and_uses_no_admin_or_apply(self):
        from cmg.activation import APP_ID, CHANNEL, task_xml
        script = Path("C:/Demo Space/a&b/codex_memory_guard.py")
        task = ET.fromstring(task_xml("S-1-5-21-100", "pythonw.exe", script))
        subscription = ET.fromstring(task.findtext(".//{*}Subscription"))
        self.assertEqual(subscription.find(".//Select").get("Path"), CHANNEL)
        self.assertIn("EventID=201", subscription.find(".//Select").text)
        self.assertIn(APP_ID, subscription.find(".//Select").text)
        self.assertEqual(task.findtext(".//{*}RunLevel"), "LeastPrivilege")
        self.assertEqual(task.findtext(".//{*}LogonType"), "InteractiveToken")
        self.assertEqual(task.findtext(".//{*}ExecutionTimeLimit"), "PT0S")
        self.assertEqual(task.findtext(".//{*}Arguments"), f'-I -B "{script}" watch desktop')

    @unittest.skipUnless(os.name == "nt", "Packaged Windows desktop")
    def test_builtin_administrator_delegates_to_desktop_shell(self):
        from cmg.activation import _matches, task_xml
        args = ("S-1-5-21-1-2-3-500", "pythonw.exe", "guard.py")
        task = ET.fromstring(task_xml(*args))
        direct = ET.fromstring(task_xml(*args, direct=True))
        self.assertFalse(_matches(direct, task))
        self.assertEqual(Path(task.findtext(".//{*}Command")).name.lower(), "explorer.exe")
        self.assertTrue(task.findtext(".//{*}Arguments").strip('"').endswith("desktop-preview.lnk"))
        self.assertNotIn("guard.py", task.findtext(".//{*}Arguments"))

    @unittest.skipUnless(os.name == "nt", "Packaged Windows desktop")
    def test_scheduler_omitted_defaults_and_explicit_overrides(self):
        from cmg.activation import _matches, task_xml
        xml = task_xml("S-1-5-21-100", "pythonw.exe", "guard.py")
        task = ET.fromstring(xml)
        compact = xml.replace("<RunLevel>LeastPrivilege</RunLevel>", "").replace("<Enabled>true</Enabled>", "")
        self.assertTrue(_matches(ET.fromstring(compact), task))
        for old, new in [("LeastPrivilege", "HighestAvailable"), ("true", "false"),
                         ("EventID=201", "EventID=211"), ("watch desktop", "watch run --apply")]:
            self.assertFalse(_matches(ET.fromstring(xml.replace(old, new)), task))

    @unittest.skipUnless(os.name == "nt", "Packaged Windows desktop")
    def test_owned_disabled_task_is_removable_without_accepting_a_different_task(self):
        from cmg import activation
        sid = "S-1-5-21-100"
        interpreter = Path(sys.executable).with_name("pythonw.exe")
        script = Path(__file__).resolve()
        original = activation.task_xml(sid, interpreter, script)
        with patch.object(activation, "user_sid", return_value=sid), \
                patch.object(activation, "_entrypoint", return_value=script):
            for change in (original.replace("<Enabled>true", "<Enabled>false"),
                           original.replace("<Settings>", "<Settings><Enabled>false</Enabled>")):
                disabled = ET.fromstring(change)
                with patch.object(activation, "_registered", return_value=disabled), \
                        patch.object(activation, "_register_change") as write:
                    self.assertFalse(activation.configure("status")["enabled"])
                    write.assert_not_called()
                with patch.object(activation, "_registered", side_effect=[disabled, None]), \
                        patch.object(activation, "_register_change") as write:
                    self.assertFalse(activation.configure("disable")["registered"])
                    write.assert_called_once_with(["/Delete", "/TN", activation.task_name(sid), "/F"])
                for before, after in [("watch desktop", "watch run --apply"), (sid, sid+"1"),
                                      ("EventID=201", "EventID=211"), ("LeastPrivilege", "HighestAvailable")]:
                    foreign = ET.fromstring(change.replace(before, after))
                    with patch.object(activation, "_registered", return_value=foreign), \
                            patch.object(activation, "_register_change") as write:
                        with self.assertRaisesRegex(RuntimeError, "different install"):
                            activation.configure("disable")
                        write.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Packaged Windows desktop")
    def test_removal_accepts_an_old_python_path_but_not_a_foreign_launcher(self):
        from cmg import activation
        script = Path(__file__).resolve()
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            link = home / "preview.lnk"
            old = home / "previous Python" / "pythonw.exe"
            for sid in ("S-1-5-21-100", "S-1-5-21-100-500"):
                with self.subTest(shell=sid.endswith("-500")), \
                        patch.object(activation, "user_sid", return_value=sid), \
                        patch.object(activation, "_entrypoint", return_value=script), \
                        patch.object(activation, "_shortcut", return_value=link):
                    if sid.endswith("-500"):
                        self.assertTrue(activation._shell_link(old, script, create=True))
                    self.assertFalse(old.exists())
                    owned = ET.fromstring(activation.task_xml(sid, old, script))
                    with patch.object(activation, "_registered", return_value=owned), \
                            patch.object(activation, "_register_change") as write:
                        self.assertFalse(activation.configure("status")["enabled"])
                        write.assert_not_called()
                    with patch.object(activation, "_registered", side_effect=[owned, None]), \
                            patch.object(activation, "_register_change") as write:
                        self.assertFalse(activation.configure("disable")["registered"])
                        write.assert_called_once_with(["/Delete", "/TN", activation.task_name(sid), "/F"])
                    self.assertFalse(link.exists())
                    for interpreter, target in ((old.with_name("other.exe"), script), (old, home / "other.py")):
                        if sid.endswith("-500"):
                            self.assertTrue(activation._shell_link(interpreter, target, create=True))
                        foreign = ET.fromstring(activation.task_xml(sid, interpreter, target))
                        with patch.object(activation, "_registered", return_value=foreign), \
                                patch.object(activation, "_register_change") as write:
                            with self.assertRaisesRegex(RuntimeError, "different install"):
                                activation.configure("disable")
                            write.assert_not_called()
                        if sid.endswith("-500"):
                            self.assertTrue(link.is_file())
                            link.unlink()

    @unittest.skipUnless(os.name == "nt", "Packaged Windows desktop")
    def test_disabled_plugin_stays_off(self):
        with patch.object(watch, "load_config", return_value={"plugins": {}}), \
                patch("cmg.windows.desktop_handle") as find:
            self.assertEqual(watch.watch_desktop(notify=False), 0)
            find.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Win32 process handles")
    def test_owner_exit_interrupts_real_180_second_wait_and_releases_lock(self):
        from cmg.windows import open_process
        with tempfile.TemporaryDirectory() as tmp, \
                subprocess.Popen([sys.executable, "-I", "-c", "import sys; sys.stdin.read()"],
                                 stdin=subprocess.PIPE) as owner:
            state = Path(tmp)
            entered = threading.Event()
            completed = []

            def monitor():
                completed.append(watch.watch_desktop(state, notify=False))

            def sample(**kwargs):
                self.assertFalse(kwargs["auto_reap"])
                self.assertEqual(kwargs["desktop_pid"], owner.pid)
                entered.set()
                return {}

            def find():
                return owner.pid, open_process(owner.pid, synchronize=True)

            with patch.object(watch, "_enabled", return_value=True), \
                    patch("cmg.windows.desktop_handle", side_effect=find), \
                    patch.object(watch, "run_watch_cycle", side_effect=sample) as cycle:
                thread = threading.Thread(target=monitor, daemon=True)
                thread.start()
                try:
                    self.assertTrue(entered.wait(3))
                    self.assertTrue(watch.watch_status(state)["running"])
                    self.assertEqual(watch.watch_desktop(state, notify=False), 0)
                    self.assertEqual(cycle.call_count, 1)
                finally:
                    owner.stdin.close()
                    owner.wait(timeout=3)
                    thread.join(timeout=3)
                self.assertEqual(completed, [0])
                self.assertFalse(watch.watch_status(state)["running"])
                self.assertFalse((state / "watch.pid").exists())
                self.assertIn("Desktop exited", (state / "watch.log").read_text(encoding="utf-8"))

    @unittest.skipUnless(os.name == "nt", "Windows native counters")
    def test_native_snapshot_and_cpu_probe(self):
        from cmg.windows import snapshot, cpu_seconds
        system, rows = snapshot()
        current = next(p for p in rows if p.pid == os.getpid())
        self.assertGreater(system.available_bytes, 0)
        self.assertGreater(system.total_bytes, system.available_bytes)
        self.assertGreater(current.private_ws_bytes, 0)
        self.assertGreaterEqual(current.working_set_bytes, current.private_ws_bytes)
        self.assertGreaterEqual(cpu_seconds([os.getpid()])[os.getpid()], current.cpu_seconds)
