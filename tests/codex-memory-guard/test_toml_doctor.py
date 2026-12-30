"""Unit tests for surgical TOML editing, doctor npx unwrapping, and plugin installation."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ROOT = REPO / "plugins" / "codex-memory-guard"
sys.path.insert(0, str(ROOT / "scripts"))

from cmg import __version__
from cmg.doctor import parse_npx_package_and_extra_args, resolve_npm_bin_entrypoint, run_doctor
from cmg.installer import install_plugin, uninstall_plugin
from cmg.toml_edit import parse_toml, remove_section, upsert_section_keys


SAMPLE_CONFIG = """\
# Top comment must be preserved
model = "gpt-test"

[mcp_servers.context7]
command = "npx"
args = ["-y", "@upstash/context7-mcp"]
startup_timeout_sec = 30.0

[mcp_servers.playwright]
command = "npx"
args = [
  "-y",
  "@playwright/mcp@1.2.3",
  "--headless"
]

[plugins."browser@openai-bundled"]
enabled = true

[plugins."chrome@openai-bundled"]
enabled = true

[plugins."computer-use@openai-bundled"]
enabled = true

[plugins."sample-plugin@personal"]
enabled = true
"""


class TestTomlDoctorAndInstaller(unittest.TestCase):
    def test_surgical_toml_edit_preserves_comments_and_multiline_arrays(self) -> None:
        updated = upsert_section_keys(
            SAMPLE_CONFIG,
            ["mcp_servers", "playwright"],
            {"command": "/example/bin/node", "args": ["/example/tools/cli.js", "--headless"]},
        )
        self.assertIn("# Top comment must be preserved", updated)
        parsed = parse_toml(updated)
        self.assertEqual(parsed["mcp_servers"]["playwright"]["command"], "/example/bin/node")
        self.assertEqual(parsed["mcp_servers"]["playwright"]["args"], ["/example/tools/cli.js", "--headless"])
        # Unrelated sections preserved intact
        self.assertEqual(parsed["mcp_servers"]["context7"]["command"], "npx")
        self.assertTrue(parsed["plugins"]["sample-plugin@personal"]["enabled"])

        # Add new plugin section then remove it cleanly
        added = upsert_section_keys(updated, ["plugins", "codex-memory-guard@personal"], {"enabled": True})
        self.assertTrue(parse_toml(added)["plugins"]["codex-memory-guard@personal"]["enabled"])
        removed = remove_section(added, ["plugins", "codex-memory-guard@personal"])
        self.assertNotIn("codex-memory-guard@personal", parse_toml(removed).get("plugins", {}))
        self.assertTrue(parse_toml(removed)["plugins"]["sample-plugin@personal"]["enabled"])

    def test_linked_config_tracks_the_same_target_through_enable_and_disable(self):
        from cmg.mux import mux_enable_servers, mux_disable_servers, load_registry
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "settings").mkdir()
            (root / "profile").mkdir()
            target = root / "settings" / "active.toml"
            link = root / "profile" / "config.toml"
            original = b'[mcp_servers.demo]\ncommand="node"\nargs=["original.js"]\n[safe]\nflag=true\n'
            target.write_bytes(original)
            try:
                link.symlink_to(Path("..") / "settings" / "active.toml")
            except OSError as exc:
                if getattr(exc, "winerror", None) == 1314:
                    self.skipTest("Windows file symlink privilege unavailable")
                raise
            state = root / "data"
            opts = dict(config_path=link, state_dir=state, apply=True)
            mux_enable_servers(["demo"], ROOT / "scripts/codex_memory_guard.py", **opts)
            self.assertTrue(link.is_symlink())
            self.assertEqual(link.resolve(), target)
            self.assertIn("attach", parse_toml(target.read_text())["mcp_servers"]["demo"]["args"])
            self.assertEqual(load_registry(state)["demo"]["config_path"], str(target))
            self.assertEqual(mux_disable_servers(["demo"], **opts)["restored"], [{"server": "demo"}])
            self.assertTrue(link.is_symlink())
            self.assertEqual(link.resolve(), target)
            self.assertEqual(parse_toml(target.read_text()), parse_toml(original.decode()))
            self.assertEqual(load_registry(state), {})
            self.assertEqual(len(list(link.parent.glob("config.toml.cmg-backup-*"))), 2)
            self.assertFalse(list(target.parent.glob("*.cmg-backup-*")))

    def test_uninstall_checks_alternate_profiles_in_the_default_registry(self):
        import os
        from unittest.mock import Mock, patch
        from cmg.mux import mux_enable_servers, mux_disable_servers, registry_path
        for key in ("agents_plugin_dir", "codex_cache_dir"):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                agents, codex = root / "agents", root / "codex"
                cfg = root / "another profile.toml"
                cfg.write_text('[mcp_servers.demo]\ncommand="node"\nargs=["demo.js"]\n')
                opts = dict(agents_plugins_dir=agents, codex_dir=codex)
                installed = install_plugin(ROOT, **opts)
                script = Path(installed[key]) / "scripts" / "codex_memory_guard.py"
                stop = Mock()
                with patch.dict(os.environ, {"CODEX_HOME": str(codex)}):
                    mux_enable_servers(["demo"], script_path=script, config_path=cfg, apply=True)
                    files = [cfg, registry_path(), agents / "marketplace.json", script, codex / "config.toml"]
                    before = [p.read_bytes() for p in files]
                    with self.assertRaisesRegex(RuntimeError, "mux disable"):
                        uninstall_plugin(deactivate=stop, **opts)
                    stop.assert_not_called()
                    self.assertEqual(before, [p.read_bytes() for p in files])
                    self.assertTrue(mux_disable_servers(["demo"], config_path=cfg, apply=True)["restored"])
                    self.assertTrue(uninstall_plugin(**opts)["uninstalled"])
                    self.assertEqual(parse_toml(cfg.read_text())["mcp_servers"]["demo"]["command"], "node")

    def test_stale_mapping_for_a_restored_alternate_profile_does_not_block_uninstall(self):
        from cmg.mux import save_registry
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            codex = root / "codex"
            opts = dict(agents_plugins_dir=root / "agents", codex_dir=codex)
            path = Path(install_plugin(ROOT, **opts)["agents_plugin_dir"]) / "scripts/codex_memory_guard.py"
            conf = root / "restored.toml"
            conf.write_text('[mcp_servers.demo]\ncommand="node"\nargs=["demo.js"]\n')
            bridge = {"command": sys.executable, "args": [str(path), "mux", "attach", "demo"]}
            save_registry({"demo": {"command": "node", "config_path": str(conf), "bridge": bridge}},
                          codex / "memory-guard")
            self.assertTrue(uninstall_plugin(**opts)["uninstalled"])
            self.assertTrue(conf.is_file())

    def test_uninstall_with_a_live_mapping_keeps_all_files_until_disabled(self):
        from cmg.mux import mux_enable_servers, mux_disable_servers, registry_path
        for use_cache in (False, True):
            with self.subTest(cache=use_cache), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                agents, codex, state = root / "agents", root / "codex", root / "custom-state"
                codex.mkdir()
                cfg = codex / "config.toml"
                cfg.write_text('[mcp_servers.demo]\ncommand = "node"\nargs = ["demo.js"]\n')
                opts = dict(agents_plugins_dir=agents, codex_dir=codex)
                installed = install_plugin(ROOT, **opts)
                key = "codex_cache_dir" if use_cache else "agents_plugin_dir"
                script = Path(installed[key]) / "scripts" / "codex_memory_guard.py"
                mux_enable_servers(["demo"], script_path=script, config_path=cfg, state_dir=state, apply=True)
                paths = [script, cfg, registry_path(state), agents / "marketplace.json"]
                before = [path.read_bytes() for path in paths]
                with self.assertRaisesRegex(RuntimeError, "mux disable"):
                    uninstall_plugin(**opts)
                self.assertEqual([path.read_bytes() for path in paths], before)
                mux_disable_servers(["demo"], config_path=cfg, state_dir=state, apply=True)
                self.assertTrue(uninstall_plugin(**opts)["uninstalled"])
                self.assertFalse(script.exists())
                self.assertEqual(parse_toml(cfg.read_text())["mcp_servers"]["demo"],
                                 {"command": "node", "args": ["demo.js"]})

    def test_restore_does_not_overwrite_another_profile_or_later_edits(self):
        from cmg.mux import mux_enable_servers, mux_disable_servers, registry_path
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cfg, other = base / "one.toml", base / "two.toml"
            for file, name in [(cfg, "one"), (other, "two")]:
                file.write_text(f'[mcp_servers.demo]\ncommand = "node"\nargs = ["{name}.js"]\n')
            options = dict(state_dir=base, apply=True)
            script = ROOT / "scripts/codex_memory_guard.py"
            mux_enable_servers(["demo"], script_path=script, config_path=cfg, **options)
            registration = registry_path(base).read_bytes()
            old = other.read_bytes()
            self.assertFalse(mux_enable_servers(["demo"], script_path=script, config_path=other,
                                                **options)["planned_or_applied"])
            self.assertFalse(mux_disable_servers(["demo"], config_path=other, **options)["restored"])
            self.assertEqual(other.read_bytes(), old)
            cfg.write_bytes(old)
            self.assertFalse(mux_disable_servers(["demo"], config_path=cfg, **options)["restored"])
            self.assertEqual(cfg.read_bytes(), old)
            self.assertEqual(registry_path(base).read_bytes(), registration)

    def test_uninstall_cli_checks_mappings_before_removal(self):
        from unittest.mock import Mock, patch
        import codex_memory_guard as cli
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            codex = home / "codex"
            codex.mkdir()
            agents = home / "agents"
            script = agents / "plugins/codex-memory-guard/scripts/codex_memory_guard.py"
            cfg = codex / "config.toml"
            args = [str(script), "mux", "attach", "demo"]
            cfg.write_text('[mcp_servers.demo]\ncommand = "python"\nargs = ' + json.dumps(args) + "\n")
            with patch.dict(sys.modules, {"cmg.activation": Mock()}) as modules, \
                    patch.object(cli, "market_name", return_value=None), \
                    patch.object(cli, "default_codex_dir", return_value=codex), \
                    patch.object(cli, "default_agents_plugins_dir", return_value=agents), \
                    patch.object(cli, "uninstall_plugin") as delete, \
                    patch.object(cli, "auto_clean_setting") as setting:
                with self.assertRaisesRegex(SystemExit, "mux disable"):
                    cli.main(["uninstall"])
                modules["cmg.activation"].configure.assert_not_called()
                delete.assert_not_called()
                setting.assert_not_called()

    def test_uninstall_preserves_following_array_tables(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            agents, codex = base / "agents", base / "codex"
            install_plugin(ROOT, agents_plugins_dir=agents, codex_dir=codex)
            cfg = codex / "config.toml"
            tail = ('# Keep these skills\r\n[[skills.config]] # [first]\r\n'
                    'path = "demo"\r\nenabled = false\r\n\r\n'
                    '[[skills.config]]\r\npath = "second"\r\nenabled = true\r\n')
            cfg.write_bytes(b'[plugins."codex-memory-guard@personal"]\r\nenabled = true\r\n\r\n'
                            + tail.encode())
            original = cfg.read_bytes()
            result = uninstall_plugin(agents_plugins_dir=agents, codex_dir=codex)
            self.assertEqual(parse_toml(cfg.read_text()), parse_toml(tail))
            self.assertTrue(cfg.read_bytes().endswith(tail.encode()))
            self.assertEqual(Path(result["config_backup"]).read_bytes(), original)

    def test_array_table_cannot_receive_a_missing_server_key(self):
        from cmg.mux import mux_enable_servers, mux_disable_servers
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            cfg = base / "config.toml"
            contents = ('[mcp_servers.example]\ncommand = "demo"\n\n'
                        '[[skills.config]] # metadata\npath = "keep"\nenabled = false\n')
            cfg.write_text(contents, encoding="utf8")
            mux_enable_servers(["example"], script_path=ROOT / "scripts/codex_memory_guard.py",
                               config_path=cfg, state_dir=base, apply=True)
            result = parse_toml(cfg.read_text())
            self.assertEqual(result["skills"], parse_toml(contents)["skills"])
            self.assertIn("attach", result["mcp_servers"]["example"]["args"])
            mux_disable_servers(["example"], config_path=cfg, state_dir=base, apply=True)
            after = parse_toml(cfg.read_text())
            self.assertEqual(after["skills"], parse_toml(contents)["skills"])
            self.assertEqual(after["mcp_servers"]["example"]["command"], "demo")

    def test_strings_and_nested_arrays_are_not_section_markers(self):
        content = ('[mcp_servers.demo]\nnotes = """\n[[skills.config]]\n'
                   'args = ["example text"]\n[another]\n"""\n'
                   'items = [\n[1,2],\n[3,4]\n]\nargs = ["old"]\n'
                   '[[tools."list[0]"]]\nname = "preserved"\n')
        expected = parse_toml(content)
        expected["mcp_servers"]["demo"]["args"] = ["new"]
        output = upsert_section_keys(content, ["mcp_servers", "demo"], {"args": ["new"]})
        self.assertEqual(parse_toml(output), expected)
        self.assertEqual(parse_toml(remove_section(output, ["mcp_servers", "demo"])),
                         {"tools": expected["tools"]})

    def test_multiline_value_cannot_masquerade_as_a_real_plugin_section(self):
        original = ('notes = """\n[plugins.demo]\nenabled = false\n"""\n'
                    '[[skills.config]]\npath = "example"\n')
        result = upsert_section_keys(original, ["plugins", "demo"], {"enabled": True})
        self.assertEqual(parse_toml(result), {**parse_toml(original), "plugins": {"demo": {"enabled": True}}})
        self.assertEqual(remove_section(original, ["plugins", "demo"]), original)

    def test_invalid_config_aborts_before_removing_installed_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            opts = dict(agents_plugins_dir=home / "agents", codex_dir=home / "profile")
            bundle = install_plugin(ROOT, **opts)
            cfg = Path(bundle["config_path"])
            cfg.write_text('[plugins."codex-memory-guard@personal"]\nenabled = true\nargs = [\n')
            before = cfg.read_bytes()
            with self.assertRaises(ValueError):
                uninstall_plugin(**opts)
            self.assertEqual(cfg.read_bytes(), before)
            for key in ("agents_plugin_dir", "codex_cache_dir"):
                self.assertTrue((Path(bundle[key]) / ".codex-plugin/plugin.json").is_file())

    def test_doctor_resolves_and_fixes_npx_wrappers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            cfg_path = base / "config.toml"
            cfg_path.write_text(SAMPLE_CONFIG, encoding="utf-8")

            # Create mock node_modules with @upstash/context7-mcp and @playwright/mcp
            nm = base / "node_modules"
            c7_dir = nm / "@upstash" / "context7-mcp"
            c7_dir.mkdir(parents=True)
            (c7_dir / "dist").mkdir()
            c7_entry = c7_dir / "dist" / "index.js"
            c7_entry.write_text("console.log('ok');\n", encoding="utf-8")
            (c7_dir / "package.json").write_text(
                json.dumps({"name": "@upstash/context7-mcp", "bin": {"context7-mcp": "dist/index.js"}}),
                encoding="utf-8",
            )

            pw_dir = nm / "@playwright" / "mcp"
            pw_dir.mkdir(parents=True)
            pw_entry = pw_dir / "cli.js"
            pw_entry.write_text("console.log('pw');\n", encoding="utf-8")
            (pw_dir / "package.json").write_text(
                json.dumps({"name": "@playwright/mcp", "version": "1.2.3", "bin": "cli.js"}),
                encoding="utf-8",
            )

            pkg, extra = parse_npx_package_and_extra_args(["-y", "@playwright/mcp@latest", "--headless"])
            self.assertEqual(pkg, "@playwright/mcp@latest")
            self.assertEqual(extra, ["--headless"])
            # A floating registry tag cannot be proven from this cache entry.
            self.assertIsNone(resolve_npm_bin_entrypoint(pkg, search_roots=[nm]))
            self.assertEqual(resolve_npm_bin_entrypoint("@playwright/mcp@1.2.3", search_roots=[nm]),
                             pw_entry.resolve())

            rep = run_doctor(cfg_path, fix_npx=True, search_roots=[nm], node_exe="/example/bin/node")
            self.assertEqual(len(rep.applied_fixes), 2)
            self.assertTrue(Path(rep.backup_path).exists())
            self.assertTrue(any("Overlapping browser" in w for w in rep.plugin_warnings))

            reloaded = parse_toml(cfg_path.read_text(encoding="utf-8"))
            self.assertEqual(reloaded["mcp_servers"]["context7"]["command"], "/example/bin/node")
            self.assertEqual(reloaded["mcp_servers"]["context7"]["args"], [str(c7_entry.resolve()).replace("\\", "/")])
            self.assertEqual(reloaded["mcp_servers"]["playwright"]["args"], [str(pw_entry.resolve()).replace("\\", "/"), "--headless"])

    def test_install_and_uninstall_preserve_checkouts_and_unrelated_files(self):
        with tempfile.TemporaryDirectory() as folder:
            agents = Path(folder) / ".agents/plugins"
            codex = Path(folder) / ".codex"
            local = agents / "plugins/codex-memory-guard"
            local.mkdir(parents=True)
            marker = local / "work.txt"
            marker.write_text("preserve", encoding="utf-8")
            opts = dict(agents_plugins_dir=agents, codex_dir=codex)
            for checkout in (False, True):
                if checkout:
                    (local / ".git").mkdir()
                    (local / ".codex-plugin").mkdir()
                    (local / ".codex-plugin/plugin.json").write_text('{"name":"codex-memory-guard"}')
                with self.assertRaises(FileExistsError):
                    install_plugin(ROOT, **opts)
                with self.assertRaises(FileExistsError):
                    uninstall_plugin(**opts)
                self.assertEqual(marker.read_text(encoding="utf-8"), "preserve")
                self.assertFalse((codex / "config.toml").exists())

    def test_invalid_cache_is_checked_before_upgrading_local_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            agents, codex = Path(folder) / ".agents/plugins", Path(folder) / ".codex"
            opts = dict(agents_plugins_dir=agents, codex_dir=codex)
            install_plugin(ROOT, **opts)
            marker = agents / "plugins/codex-memory-guard/local-change"
            marker.write_text("keep")
            install_plugin(ROOT, **opts)
            old_file = next((agents / "plugins").glob("*.cmg-backup-*/local-change"))
            self.assertEqual(old_file.read_text(), "keep")
            marker.write_text("keep too")
            cache = codex / "plugins/cache/personal/codex-memory-guard" / __version__
            (cache / ".git").mkdir()
            with self.assertRaises(FileExistsError):
                install_plugin(ROOT, **opts)
            with self.assertRaises(FileExistsError):
                uninstall_plugin(**opts)
            self.assertEqual(marker.read_text(), "keep too")

    def test_plugin_install_and_uninstall_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            agents_dir = base / ".agents" / "plugins"
            codex_dir = base / ".codex"
            agents_dir.mkdir(parents=True)
            codex_dir.mkdir(parents=True)

            # Seed existing marketplace with another plugin
            (agents_dir / "marketplace.json").write_text(
                json.dumps(
                    {
                        "name": "personal",
                        "interface": {"displayName": "Personal"},
                        "plugins": [{"name": "sample-plugin", "source": {"source": "local", "path": "./plugins/sample-plugin"}}],
                    }
                ),
                encoding="utf-8",
            )
            (codex_dir / "config.toml").write_text(SAMPLE_CONFIG, encoding="utf-8")

            ins = install_plugin(ROOT, agents_plugins_dir=agents_dir, codex_dir=codex_dir)
            self.assertTrue(ins["installed"])
            self.assertTrue((agents_dir / "plugins" / "codex-memory-guard" / ".codex-plugin" / "plugin.json").exists())
            self.assertTrue((codex_dir / "plugins" / "cache" / "personal" / "codex-memory-guard" / __version__ / "skills" / "codex-memory-guard" / "SKILL.md").exists())

            mp = json.loads((agents_dir / "marketplace.json").read_text(encoding="utf-8"))
            names = [p["name"] for p in mp["plugins"]]
            self.assertEqual(names, ["sample-plugin", "codex-memory-guard"])
            self.assertEqual((base / mp["plugins"][1]["source"]["path"]).resolve(),
                             (agents_dir / "plugins/codex-memory-guard").resolve())

            cfg = parse_toml((codex_dir / "config.toml").read_text(encoding="utf-8"))
            self.assertTrue(cfg["plugins"]["codex-memory-guard@personal"]["enabled"])
            self.assertTrue(cfg["plugins"]["sample-plugin@personal"]["enabled"])

            un = uninstall_plugin(agents_plugins_dir=agents_dir, codex_dir=codex_dir)
            self.assertTrue(un["uninstalled"])
            self.assertFalse((agents_dir / "plugins" / "codex-memory-guard").exists())
            mp2 = json.loads((agents_dir / "marketplace.json").read_text(encoding="utf-8"))
            self.assertEqual([p["name"] for p in mp2["plugins"]], ["sample-plugin"])
            cfg2 = parse_toml((codex_dir / "config.toml").read_text(encoding="utf-8"))
            self.assertNotIn("codex-memory-guard@personal", cfg2["plugins"])


if __name__ == "__main__":
    unittest.main()
