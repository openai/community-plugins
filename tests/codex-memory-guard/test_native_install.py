"""Cold native installs, source selection and desktop launch safety."""

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "plugins" / "codex-memory-guard"
sys.path.insert(0, str(ROOT / "scripts"))
import codex_memory_guard as cli
from cmg import __version__, desktop_entry, watch
from cmg.toml_edit import default_codex_dir


class NativeInstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve() / "profile with spaces"
        env = patch.dict(os.environ, {"CODEX_HOME": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        self.cache = self.home / "plugins/cache/community-plugins/codex-memory-guard"
        self.package = self.make_version(__version__)
        self.config = self.home / "config.toml"
        self.config.write_text('[plugins."codex-memory-guard@community-plugins"]\nenabled=true\n')

    def make_version(self, version):
        root = self.cache / version
        (root / ".codex-plugin").mkdir(parents=True)
        (root / ".codex-plugin/plugin.json").write_text(json.dumps({
            "name": "codex-memory-guard", "version": version}))
        (root / "scripts/cmg").mkdir(parents=True)
        (root / "scripts/codex_memory_guard.py").write_text("# placeholder for path checks")
        return root

    def test_native_manifest_selects_only_the_runtime_bundle(self):
        catalog = json.loads((REPO / ".agents/plugins/marketplace.json").read_text(encoding="utf8"))
        self.assertEqual(catalog["name"], "community-plugins")
        entry, = [p for p in catalog["plugins"] if p["name"] == "codex-memory-guard"]
        self.assertEqual(entry["name"], "codex-memory-guard")
        self.assertEqual(entry["source"]["source"], "local")
        bundle = (REPO / entry["source"]["path"]).resolve()
        self.assertEqual(bundle, ROOT.resolve())
        manifest = json.loads((bundle / ".codex-plugin/plugin.json").read_text(encoding="utf8"))
        self.assertEqual(manifest["scripts"], "./scripts/")
        self.assertTrue((bundle / manifest["scripts"] / "codex_memory_guard.py").is_file())
        for name in [".codex-plugin/plugin.json", "scripts/cmg/desktop_entry.py", "README.md",
                     "LICENSE", "skills/codex-memory-guard/SKILL.md"]:
            self.assertTrue((bundle / name).is_file(), name)
        for excluded in [".git", ".agents", "tests"]:
            self.assertFalse((bundle / excluded).exists())

    def test_persisted_mux_bridge_follows_one_enabled_version(self):
        from cmg import mux
        from cmg.toml_edit import load_config
        script = self.package / "scripts/codex_memory_guard.py"
        script.write_text('def main(args):\n print("first")\n return 0\nif __name__ == "__main__": raise SystemExit(main([]))\n')
        with self.config.open("a") as cfg:
            cfg.write('[mcp_servers.demo]\ncommand = "node"\nargs = ["example.js"]\n')
        before = self.config.read_bytes()
        mux.mux_enable_servers(["demo"], script_path=script, config_path=self.config)
        self.assertEqual(self.config.read_bytes(), before)
        self.assertFalse((self.home / "memory-guard").exists())
        mux.mux_enable_servers(["demo"], script_path=script, config_path=self.config, apply=True)
        spec = load_config(self.config)["mcp_servers"]["demo"]
        command = [spec["command"], *spec["args"]]

        def invoke():
            return subprocess.run(command, capture_output=True, timeout=14)

        self.assertEqual(invoke().stdout.strip(), b"first")
        self.package.rename(self.home / "retired")
        later = self.make_version("9.0.0")
        (later / "scripts/codex_memory_guard.py").write_text('def main(args):\n print("second")\n return 0\nif __name__ == "__main__": raise SystemExit(main([]))\n')
        self.assertEqual(invoke().stdout.strip(), b"second")
        self.assertNotIn(str(self.package).replace("\\", "/"), " ".join(command).replace("\\", "/"))
        duplicate = self.make_version("9.0.1")
        self.assertNotEqual(invoke().returncode, 0)
        duplicate.rename(self.home / "unused")
        self.config.write_text(self.config.read_text().replace("enabled=true", "enabled=false"))
        self.assertNotEqual(invoke().returncode, 0)
        mux.mux_disable_servers(["demo"], config_path=self.config, apply=True)
        self.assertEqual(load_config(self.config)["mcp_servers"]["demo"]["args"], ["example.js"])

    def test_mux_launcher_preserves_an_unrelated_file(self):
        from cmg import mux
        reserved = self.home / "memory-guard/codex_memory_guard-mux-community-plugins.py"
        reserved.parent.mkdir()
        reserved.write_text("# other file")
        with self.config.open("a") as cfg:
            cfg.write('[mcp_servers.demo]\ncommand = "node"\nargs = ["example.js"]\n')
        before = self.config.read_bytes()
        with self.assertRaisesRegex(RuntimeError, "unrelated"):
            mux.mux_enable_servers(["demo"], script_path=self.package / "scripts/codex_memory_guard.py",
                                   config_path=self.config, apply=True)
        self.assertEqual(before, self.config.read_bytes())
        self.assertFalse(mux.registry_path().exists())
        self.assertEqual(reserved.read_text(), "# other file")

    def personal_install(self):
        from cmg.installer import install_plugin
        profile = self.home.parent / "personal"
        opts = dict(agents_plugins_dir=profile / ".agents/plugins", codex_dir=profile / ".codex")
        result = install_plugin(ROOT, **opts)
        return opts, result

    @contextlib.contextmanager
    def manual_monitor(self, script, codex_dir):
        profile = codex_dir.parent
        state = codex_dir / "memory-guard"
        env = dict(os.environ, HOME=str(profile), USERPROFILE=str(profile),
                   CODEX_HOME=str(codex_dir), PYTHONDONTWRITEBYTECODE="1")
        with subprocess.Popen([sys.executable, "-I", "-B", str(script), "watch", "run",
                               "--no-notify", "--interval", "180"], env=env,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as monitor:
            try:
                deadline = time.monotonic() + 20
                while not (state / "watch-status.json").exists() and time.monotonic() < deadline:
                    self.assertIsNone(monitor.poll())
                    time.sleep(.05)
                status = json.loads((state / "watch-status.json").read_text(encoding="utf8"))
                self.assertEqual(status["pid"], monitor.pid)
                self.assertFalse(status["auto_reap"])
                yield monitor, state
            finally:
                if monitor.poll() is None:
                    (state / "watch.stop").touch()
                    monitor.wait(timeout=8)

    def test_uninstall_stops_the_running_personal_monitor(self):
        from cmg.installer import uninstall_plugin
        for key in ("agents_plugin_dir", "codex_cache_dir"):
            with self.subTest(install=key):
                opts, result = self.personal_install()
                script = Path(result[key]) / "scripts/codex_memory_guard.py"
                state = opts["codex_dir"] / "memory-guard"
                (state / "watch-status.json").unlink(missing_ok=True)
                with self.manual_monitor(script, opts["codex_dir"]) as (monitor, state):
                    self.assertTrue(uninstall_plugin(**opts)["uninstalled"])
                    self.assertEqual(monitor.wait(timeout=3), 0)
                    self.assertFalse((state / "watch.pid").exists())
                    self.assertFalse((state / "watch.owner").exists())
                    self.assertFalse(script.exists())
                    self.assertIn("Watchdog stopped.", (state / "watch.log").read_text())

    def test_uninstall_preserves_a_different_running_monitor(self):
        from cmg.installer import uninstall_plugin
        opts, result = self.personal_install()
        script = ROOT / "scripts/codex_memory_guard.py"
        with self.manual_monitor(script, opts["codex_dir"]) as (monitor, state):
            self.assertTrue(uninstall_plugin(**opts)["uninstalled"])
            self.assertFalse(Path(result["agents_plugin_dir"]).exists())
            self.assertIsNone(monitor.poll())
            self.assertEqual(int((state / "watch.pid").read_text()), monitor.pid)
            self.assertFalse(list(state.glob("*.stop")))

    def test_uninstall_refuses_an_unidentified_live_monitor(self):
        from cmg.installer import uninstall_plugin
        opts, result = self.personal_install()
        cfg = opts["codex_dir"] / "config.toml"
        initial = cfg.read_bytes()
        state = opts["codex_dir"] / "memory-guard"
        with watch._watch_lock(state) as acquired:
            self.assertTrue(acquired)
            (state / "watch.pid").write_text(str(os.getpid()))
            with self.assertRaisesRegex(RuntimeError, "watch stop"):
                uninstall_plugin(**opts, deactivate=lambda: self.fail("trigger changed before ownership check"))
            self.assertEqual(cfg.read_bytes(), initial)
            self.assertTrue(Path(result["agents_plugin_dir"]).exists())
            self.assertTrue(Path(result["codex_cache_dir"]).exists())
            self.assertFalse(list(state.glob("*.stop")))

    def test_personal_upgrade_keeps_the_existing_mux_command_resolvable(self):
        from cmg import installer, mux
        from cmg.toml_edit import load_config
        profile = self.home.parent / "upgrade"
        opts = dict(agents_plugins_dir=profile / ".agents/plugins", codex_dir=profile / ".codex")
        home = opts["codex_dir"]
        home.mkdir(parents=True)
        conf = home / "config.toml"
        conf.write_text('[mcp_servers.demo]\ncommand="node"\nargs=["original.js"]\n')
        prev = profile / "old bundle"
        shutil.copytree(ROOT, prev, ignore=shutil.ignore_patterns("__pycache__"))
        marker = prev / ".codex-plugin/plugin.json"
        manifest = json.loads(marker.read_text(encoding="utf8"))
        manifest["version"] = "1.9.0"
        marker.write_text(json.dumps(manifest), encoding="utf8")
        with patch.object(installer, "__version__", "1.9.0"):
            old = installer.install_plugin(prev, **opts)
        prior = Path(old["codex_cache_dir"]) / "scripts/codex_memory_guard.py"
        before = prior.read_bytes()
        state = profile / "custom state"
        mux.mux_enable_servers(["demo"], prior, conf, state, True)
        saved = load_config(conf)["mcp_servers"]["demo"]
        result = installer.install_plugin(ROOT, **opts)
        active = Path(result["codex_cache_dir"]) / "scripts/codex_memory_guard.py"
        self.assertEqual(desktop_entry.script_for(home, "personal"), active)
        self.assertEqual(prior.read_bytes(), before)
        self.assertEqual(load_config(conf)["mcp_servers"]["demo"], saved)
        self.assertEqual((home / "memory-guard/codex_memory_guard-mux-personal.py").read_bytes(),
                         Path(desktop_entry.__file__).read_bytes())
        mux.mux_disable_servers(["demo"], config_path=conf, state_dir=state, apply=True)
        self.assertTrue(installer.uninstall_plugin(**opts)["uninstalled"])
        self.assertEqual(load_config(conf)["mcp_servers"]["demo"]["args"], ["original.js"])

    def test_ambiguous_personal_cache_does_not_overwrite_an_unrelated_selector(self):
        from cmg.installer import install_plugin
        opts, result = self.personal_install()
        home = opts["codex_dir"]
        active = Path(result["codex_cache_dir"])
        previous = active.with_name("0.0.1")
        previous.mkdir()
        marker = home / "memory-guard" / desktop_entry.PERSONAL_SELECTION
        marker.parent.mkdir(exist_ok=True)
        marker.write_bytes(b"notes from a different program")
        source = Path(result["agents_plugin_dir"])
        local = source / "local-file.txt"
        local.write_bytes(b"keep me")
        self.assertIsNone(desktop_entry.script_for(home, "personal"))
        with self.assertRaisesRegex(RuntimeError, "unrelated"):
            install_plugin(ROOT, **opts)
        self.assertEqual(marker.read_bytes(), b"notes from a different program")
        self.assertEqual(local.read_bytes(), b"keep me")

    def test_custom_home_and_exact_cache_identity(self):
        self.assertEqual(default_codex_dir(), self.home)
        self.assertEqual(desktop_entry.market_name(self.package, self.home), "community-plugins")
        self.assertIsNone(desktop_entry.market_name(self.package / "scripts", self.home))
        self.assertIsNone(desktop_entry.market_name(self.package, self.home.parent))
        self.assertIsNone(desktop_entry.market_name(self.cache.parent / "other/1", self.home))
        self.assertIsNone(desktop_entry.script_for(self.home, "../community-plugins"))

    def test_watcher_checks_its_own_source_only(self):
        with patch.object(watch, "__file__", str(self.package / "scripts/cmg/watch.py")):
            self.assertTrue(watch._enabled())
            self.config.write_text('[plugins."codex-memory-guard@personal"]\nenabled=true\n'
                                   '[plugins."codex-memory-guard@community-plugins"]\nenabled=false\n')
            self.assertFalse(watch._enabled())
            self.config.write_text('[plugins."codex-memory-guard@other"]\nenabled=true\n')
            self.assertFalse(watch._enabled())

    def test_native_install_does_not_create_a_personal_copy(self):
        out = io.StringIO()
        before = self.config.read_bytes()
        with patch.object(cli, "PLUGIN_ROOT", self.package), patch.object(cli, "install_plugin") as legacy, \
                patch.object(cli, "uninstall_plugin") as remove, contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["install", "--json"]), 0)
            self.assertEqual(json.loads(out.getvalue())["plugin"], "codex-memory-guard@community-plugins")
            with self.assertRaisesRegex(SystemExit, "codex plugin remove codex-memory-guard@community-plugins"):
                cli.main(["uninstall"])
            self.config.write_text('[plugins."codex-memory-guard@personal"]\nenabled=true\n')
            with self.assertRaisesRegex(SystemExit, "Enable"):
                cli.main(["install"])
            legacy.assert_not_called()
            remove.assert_not_called()
        self.assertIn(b"@community-plugins", before)
        self.assertTrue(self.package.exists())
        self.assertFalse((self.home / "memory-guard").exists())

    def test_upgrade_ambiguity_mismatch_and_removal(self):
        get = lambda: desktop_entry.script_for(self.home, "community-plugins")
        self.assertEqual(get(), self.package / "scripts/codex_memory_guard.py")
        later = self.make_version("9.0.0")
        self.assertIsNone(get())
        shutil.rmtree(self.package)
        self.assertEqual(get(), later / "scripts/codex_memory_guard.py")
        path = later / ".codex-plugin/plugin.json"
        path.write_text('{"name":"other","version":"9.0.0"}')
        self.assertIsNone(get())
        path.write_text('{"name":"codex-memory-guard","version":"8.0.0"}')
        self.assertIsNone(get())
        path.write_text('invalid')
        self.assertIsNone(get())
        shutil.rmtree(later)
        self.assertIsNone(get())

    @unittest.skipUnless(os.name == "nt", "Windows desktop registration")
    def test_registration_uses_stable_entry_not_a_version_number(self):
        from cmg import activation
        sid = "S-1-5-21-1234"
        registered = []
        def record(args):
            import xml.etree.ElementTree as et
            registered.append(et.fromstring(Path(args[args.index("/XML")+1]).read_text(encoding="utf16")))
        with patch.object(activation, "__file__", str(self.package / "scripts/cmg/activation.py")), \
                patch.object(activation, "user_sid", return_value=sid), \
                patch.object(activation, "_registered", side_effect=lambda name: registered[-1] if registered else None), \
                patch.object(activation, "_register_change", side_effect=record) as change:
            self.assertFalse(activation.configure("status")["enabled"])
            self.assertFalse((self.home / "memory-guard").exists())
            self.assertTrue(activation.configure("enable")["enabled"])
            entry = self.home / "memory-guard/desktop-community-plugins.py"
            self.assertEqual(entry.read_bytes(), Path(desktop_entry.__file__).read_bytes())
            args = registered[0].findtext(".//{*}Arguments")
            self.assertIn(str(entry), args)
            self.assertNotIn("--apply", args)
            self.assertTrue(activation.configure("enable")["enabled"])
            change.assert_called_once()
            registered[0].find(".//{*}Arguments").text = "unrelated"
            with self.assertRaises(RuntimeError):
                activation.configure("disable")
            change.assert_called_once()

    @unittest.skipUnless(os.name == "nt", "Windows desktop registration")
    def test_unrelated_file_is_preserved(self):
        from cmg import activation
        f = self.home / "memory-guard/desktop-community-plugins.py"
        f.parent.mkdir()
        f.write_text("# unrelated")
        with patch.object(activation, "__file__", str(self.package / "scripts/cmg/activation.py")):
            with self.assertRaisesRegex(RuntimeError, "unrelated"):
                activation._entrypoint("enable")
        self.assertEqual(f.read_text(), "# unrelated")
