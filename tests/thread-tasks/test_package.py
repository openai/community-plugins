import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import uuid
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/thread-tasks"


class Package(unittest.TestCase):
    def test_installation(self):
        catalog = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text())
        entry = next(item for item in catalog["plugins"] if item["name"] == "thread-tasks")
        self.assertEqual(ROOT / entry["source"]["path"], PLUGIN)
        base = json.loads((PLUGIN / "plugin.json").read_text())
        overlay = json.loads((PLUGIN / ".codex-plugin/plugin.json").read_text())
        for field in ("name", "version", "license", "author", "repository"):
            self.assertEqual(base[field], overlay[field])
        self.assertEqual(base["license"], "MIT")
        self.assertIn("MIT License", (PLUGIN / "LICENSE").read_text())
        self.assertEqual(base["extensions"]["com.openai"]["interface"], overlay["interface"])
        self.assertEqual(overlay["interface"]["category"], entry["category"])
        self.assertTrue((PLUGIN / overlay["interface"]["logo"]).is_file())
        servers = json.loads((PLUGIN / "mcp.json").read_text())["mcpServers"]
        self.assertEqual(list(servers), ["thread_tasks"])
        self.assertEqual(servers["thread_tasks"]["type"], "stdio")
        self.assertEqual(servers["thread_tasks"]["args"], ["-I", "-B", "${PLUGIN_ROOT}/server.py"])

    def test_archive(self):
        build = runpy.run_path(str(Path(__file__).with_name("package_plugin.py")))["build"]
        with tempfile.TemporaryDirectory() as temp:
            archive = build(Path(temp))
            first = archive.read_bytes()
            self.assertEqual(first, build(Path(temp)).read_bytes())
            with ZipFile(archive) as package:
                self.assertIsNone(package.testzip())
                files = sorted(f.relative_to(PLUGIN).as_posix() for f in PLUGIN.rglob("*")
                               if f.is_file() and "__pycache__" not in f.parts and f.name != ".DS_Store")
                self.assertEqual(package.namelist(), files)
                for name in files:
                    if name.endswith(".png"):
                        continue
                    text = package.read(name).decode("utf-8")
                    self.assertNotRegex(text, r"[\u0400-\u04ff]|/Users/|/home/|localhost|127\.0\.0\.1")

    def test_clean_install_from_zip(self):
        build = runpy.run_path(str(Path(__file__).with_name("package_plugin.py")))["build"]
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            root = home / "installed plugin"
            with ZipFile(build(home)) as package:
                package.extractall(root)
            mcp = json.loads((root / "mcp.json").read_text())["mcpServers"]["thread_tasks"]
            command = [sys.executable] + [arg.replace("${PLUGIN_ROOT}", str(root)) for arg in mcp["args"]]
            meta = {"threadId": str(uuid.uuid4())}
            messages = [
                ("initialize", {}),
                ("tools/call", dict(name="add_tasks", arguments={"titles": ["Try the panel"]}, _meta=meta)),
                ("tools/call", dict(name="show_tasks", arguments={}, _meta=meta)),
                ("resources/read", {"uri": "ui://thread-tasks/panel.html"}),
            ]
            requests = [dict(jsonrpc="2.0", id=i, method=m, params=p) for i, (m, p) in enumerate(messages, 1)]
            process = subprocess.run(command, cwd=root, text=True, input="".join(json.dumps(r) + "\n" for r in requests),
                                     env=dict(HOME=temp, USERPROFILE=temp, PATH=os.environ["PATH"]),
                                     capture_output=True, check=True, timeout=10)
            init, added, panel, resource = [json.loads(line)["result"] for line in process.stdout.splitlines()]
            manifest = json.loads((root / "plugin.json").read_text())
            self.assertEqual(init["serverInfo"]["version"], manifest["version"])
            self.assertFalse(added.get("isError"))
            self.assertIn("Try the panel", panel["_meta"]["thread-tasks/view"]["groups"])
            self.assertNotIn("Try the panel", resource["contents"][0]["text"])
            self.assertIn("ui/initialize", resource["contents"][0]["text"])
