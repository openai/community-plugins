"""Resolve a native plugin by its exact cache identity, including after upgrades.

Copies of this file launch desktop monitoring or a selected shared server.
Keep it standard-library-only and independent of a versioned plugin directory.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
import tempfile
import tomllib

NAME = "codex-memory-guard"
MUX_PREFIX = "codex_memory_guard-mux-"
PERSONAL_SELECTION = "personal-runtime.txt"
SELECTION_MARKER = b"codex-memory-guard@personal\n"
MARKER = b'"""Resolve a native plugin by its exact cache identity,'


def market_name(root: Path, home: Path) -> str | None:
    """Only a direct Codex cache installation carries a marketplace identity."""
    base = home.resolve() / "plugins" / "cache"
    try:
        rel = root.resolve().relative_to(base)
    except ValueError:
        return None
    if len(rel.parts) != 3 or rel.parts[1] != NAME:
        return None
    market = rel.parts[0]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", market):
        raise ValueError("Unexpected Codex marketplace name")
    return market


def script_for(home: Path, market: str) -> Path | None:
    """Require a single verified version or the personal installer's explicit selection."""
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", market):
        return None
    base = home.resolve() / "plugins" / "cache" / market / NAME
    try:
        if base.resolve() != base or not base.is_dir():
            return None
        versions = [d for d in base.iterdir() if d.is_dir()]
        if len(versions) > 1 and market == "personal":
            selection = home.resolve() / "memory-guard" / PERSONAL_SELECTION
            if selection.is_symlink() or selection.resolve() != selection:
                return None
            selected = selection.read_bytes()
            versions = [d for d in versions if SELECTION_MARKER + d.name.encode("utf-8") == selected]
        if len(versions) != 1:
            return None
        root = versions[0]
        manifest = root / ".codex-plugin" / "plugin.json"
        script = root / "scripts" / "codex_memory_guard.py"
        if manifest.resolve() != manifest or script.resolve() != script or not script.is_file():
            return None
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("name") != NAME or data.get("version") != root.name:
            return None
        return script
    except (OSError, ValueError):
        return None


def enabled(home: Path, source: str) -> bool:
    try:
        with (home / "config.toml").open("rb") as handle:
            config = tomllib.load(handle)
        plugin = config.get("plugins", {}).get(f"{NAME}@{source}", {})
        return isinstance(plugin, dict) and plugin.get("enabled") is True
    except (OSError, ValueError, AttributeError):
        return False


def _check_managed(path: Path, home: Path, marker: bytes) -> None:
    if path.is_symlink() or path.resolve() != home.resolve() / "memory-guard" / path.name:
        raise RuntimeError("Refusing a linked plugin launcher or selector.")
    if path.exists() and (not path.is_file() or not path.read_bytes().startswith(marker)):
        raise RuntimeError("An unrelated file occupies the plugin launcher or selector path.")


def _publish(path: Path, home: Path, marker: bytes, payload: bytes) -> None:
    _check_managed(path, home, marker)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(payload)
    try:
        Path(f.name).replace(path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def install_entry(path: Path, home: Path, source: str, script: Path) -> None:
    """Publish a small isolated launcher without overwriting user files."""
    if script_for(home, source) != script:
        raise RuntimeError("Cannot verify the installed marketplace version.")
    _publish(path, home, MARKER, Path(__file__).read_bytes())


def personal_upgrade(home: Path, version: str, *, check_only: bool) -> None:
    """Keep previous cache directories intact without stranding older bridges."""
    home = home.resolve()
    cache = home / "plugins" / "cache" / "personal" / NAME
    selected = home / "memory-guard" / PERSONAL_SELECTION
    bridge = selected.with_name(f"{MUX_PREFIX}personal.py")
    if not cache.is_dir() or not any(p.is_dir() and p.name != version for p in cache.iterdir()):
        return
    _check_managed(selected, home, SELECTION_MARKER)
    _check_managed(bridge, home, MARKER)
    if check_only:
        return
    _publish(selected, home, SELECTION_MARKER, SELECTION_MARKER + version.encode("utf-8"))
    script = cache / version / "scripts" / "codex_memory_guard.py"
    if script_for(home, "personal") != script:
        raise RuntimeError("Cannot verify the upgraded personal cache.")
    if bridge.is_file():
        install_entry(bridge, home, "personal", script)


def launch(entry: Path) -> int:
    args = sys.argv[1:]
    bridge = entry.stem.startswith(MUX_PREFIX)
    if bridge:
        if args[:2] != ["mux", "attach"] or not (len(args) == 3 or (len(args) == 5 and args[3] == "--state-dir")):
            return 1
        source = entry.stem.removeprefix(MUX_PREFIX)
    else:
        if sys.platform != "win32" or args not in (["watch", "desktop"], ["watch", "desktop", "--no-notify"]):
            return 1
        import ctypes
        if ctypes.windll.shell32.IsUserAnAdmin():
            return 1
        source = entry.stem.removeprefix("desktop-")
    home = entry.resolve().parent.parent
    script = script_for(home, source) if enabled(home, source) else None
    if not script:
        return 1 if bridge else 0
    os.environ["CODEX_HOME"] = str(home)
    sys.path.insert(0, str(script.parent))
    from codex_memory_guard import main
    return main(args)


if __name__ == "__main__":
    raise SystemExit(launch(Path(__file__)))
