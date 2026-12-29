"""Check the catalog entry and exercise the Altium package without sibling plugins."""
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit


REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins/altium"
SKILLS = {"use-altium", "modify-altium-design", "verify-altium-design"}


def prose(path):
    return re.sub(r"^```[^\n]*\n.*?^```[ \t]*$", "", path.read_text(encoding="utf-8"), flags=re.M | re.S)


class Package(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sys.version_info < (3, 14):
            raise RuntimeError("Set ALTIUM_PYTHON to Python 3.14 or newer")
        for path in [PLUGIN, *PLUGIN.rglob("*")]:
            if path.is_symlink() or path.is_junction():
                raise AssertionError(f"Linked file in Altium package: {path}")

    def test_catalog_and_skill_discovery(self):
        manifest = json.loads((PLUGIN / ".codex-plugin/plugin.json").read_bytes())
        self.assertEqual(manifest["name"], "altium")
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+(?:-[\w.-]+)?$")
        self.assertEqual(manifest["license"], "Apache-2.0")
        self.assertEqual(manifest["skills"], "./skills/")
        self.assertNotIn("mcpServers", manifest)
        self.assertNotIn("apps", manifest)
        interface = manifest["interface"]
        self.assertEqual(interface["capabilities"], ["Read", "Write"])
        self.assertEqual(interface["logo"], "./assets/icon.svg")
        self.assertEqual(interface["composerIcon"], interface["logo"])
        catalog = json.loads((REPO / ".agents/plugins/marketplace.json").read_bytes())
        entry, = [p for p in catalog["plugins"] if p["name"] == "altium"]
        self.assertEqual(entry["source"], {"source": "local", "path": "./plugins/altium"})
        self.assertEqual(entry["category"], interface["category"])
        scripts = json.loads((REPO / "package.json").read_bytes())["scripts"]
        self.assertEqual(scripts["test:altium"], "node tests/altium/run.mjs")
        skills = PLUGIN / manifest["skills"]
        self.assertEqual({p.name for p in skills.iterdir()}, SKILLS)
        self.assertEqual(len(interface["defaultPrompt"]), len(SKILLS))
        for name in SKILLS:
            skill = (skills / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertRegex(skill, rf"^---\nname: {name}\ndescription: .+\n---\n")
            agent = (skills / name / "agents/openai.yaml").read_text(encoding="utf-8")
            self.assertTrue(agent.startswith("interface:\n"))
            for field in ("display_name", "short_description", "default_prompt"):
                self.assertRegex(agent, rf"(?m)^  {field}: \S.+$")
            prompt, = [p for p in interface["defaultPrompt"] if f"${name}" in p]
            self.assertLessEqual(len(prompt), 128)
            self.assertIn(prompt, agent)
            implicit = "false" if name == "modify-altium-design" else "true"
            self.assertIn(f"  allow_implicit_invocation: {implicit}\n", agent)

    def test_only_portable_files_and_links(self):
        for name in ("LICENSE", "README.md", "assets/icon.svg", "scripts/altium_designer/Netlist.PrjScr",
                     "scripts/altium_designer/Netlist.pas"):
            self.assertTrue((PLUGIN / name).is_file(), name)
        for path in [PLUGIN, *PLUGIN.rglob("*")]:
            with self.subTest(path=path.relative_to(PLUGIN)):
                self.assertNotIn(path.name, {".git", "__pycache__", ".venv", "node_modules", ".DS_Store",
                                             ".mcp.json", "mcp.json", ".app.json"})
                if path.is_dir():
                    continue
                self.assertTrue(path.is_file())
                self.assertNotIn(path.suffix.lower(), {".pyc", ".pyo"})
                content = path.read_text(encoding="utf-8")
                self.assertNotRegex(content, r"(?i)(?:/Users/|/home/|[a-z]:\\Users\\)[^/\\\s]+[/\\]")
                self.assertNotRegex(content, r"openai(?:-corpws|\.enterprise)?\.slack\.com|mail\.google\.com/mail/")
                if path.suffix == ".md":
                    for link in re.findall(r"\[[^\]]*\]\(([^)]+)\)", prose(path)):
                        self.check_link(path, link)

    def check_link(self, source, link):
        url = urlsplit(link)
        if url.scheme == "https" and url.hostname:
            return
        self.assertFalse(url.scheme or url.netloc, link)
        target = (source.parent / unquote(url.path)).resolve() if url.path else source
        self.assertTrue(target.is_relative_to(PLUGIN) and target.is_file(), link)
        if url.fragment and target.suffix == ".md":
            headings = re.findall(r"^#{1,6} (.+)$", prose(target), re.M)
            anchors = {re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-") for heading in headings}
            self.assertIn(unquote(url.fragment), anchors, link)

    def test_installed_cli_and_reversed_led(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = shutil.copytree(PLUGIN, Path(tmp) / "installed plugin", symlinks=True)

            def files():
                return {p.relative_to(installed): sha256(p.read_bytes()).digest()
                        for p in installed.rglob("*") if p.is_file()}

            def run(script, *args, exit_code=0):
                result = subprocess.run([sys.executable, "-IS", installed / "scripts" / script, *args],
                                        cwd=tmp, capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, exit_code, result.stderr + result.stdout)
                return result.stdout

            original = files()
            for script in ("altium.py", "altium_design.py", "altium_layout.py", "altium_route.py", "altium_release.py"):
                self.assertIn("usage:", run(script, "--help").lower())
            example = installed / "references/altium-indicator"
            expected = example / "expected.csv"
            diff = json.loads(run("altium.py", "compare-nets", expected, example / "swapped.csv", exit_code=1))
            self.assertEqual(diff["status"], "mismatch")
            self.assertEqual(diff["missing"], {"LED_A": [["D1", "2"]], "RETURN": [["D1", "1"]]})
            self.assertEqual(diff["extra"], {"LED_A": [["D1", "1"]], "RETURN": [["D1", "2"]]})
            routed = Path(tmp) / "routed"
            run("altium_design.py", "build", example / "parts.json", example / "wire.json", routed,
                "--layout", example / "layout.json")
            match = json.loads(run("altium.py", "compare-nets", expected, routed / "expected.csv"))
            self.assertEqual(match["status"], "match")
            self.assertEqual((match["observed"]["pins"], match["observed"]["nets"]), (6, 3))
            self.assertEqual(files(), original)
