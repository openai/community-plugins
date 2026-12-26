"""Produce an installable, reproducible ZIP using the package allowlist."""
from pathlib import Path
import hashlib
import json
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/thread-tasks"
FILES = [
    ".codex-plugin/plugin.json", "LICENSE", "PRIVACY.md", "README.md", "assets/icon.png",
    "plugin.json", "mcp.json", "panel.html", "panel.js", "server.py", "store.py", "view.py",
    "skills/track-tasks/SKILL.md", "skills/track-tasks/agents/openai.yaml",
]


def build(out):
    manifest = json.loads((PLUGIN / "plugin.json").read_text())
    archive = out / ("thread-tasks-" + manifest["version"] + ".zip")
    out.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive, "w") as package:
        for name in sorted(FILES):
            file = PLUGIN / name
            if not file.is_file() or file.resolve() != file:
                raise ValueError(f"Expected a regular file: {name}")
            item = ZipInfo(name)
            item.external_attr = 0o100644 << 16
            item.create_system = 3
            package.writestr(item, file.read_bytes(), compress_type=ZIP_DEFLATED)
    return archive


if __name__ == "__main__":
    archive = build(ROOT / "dist")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n")
    print(archive.name, digest)
