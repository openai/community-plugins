"""Native Codex @personal plugin installer and uninstaller."""

from __future__ import annotations

import json
import shutil
import stat
import tempfile
from pathlib import Path
from typing import Callable, Optional

from . import DEFAULT_STATE_DIR_NAME, MARKETPLACE_NAME, PLUGIN_NAME, __version__
from .desktop_entry import MUX_PREFIX, personal_upgrade
from .watch import pause_for_uninstall
from .mux import load_registry
from .toml_edit import (
    default_codex_dir,
    parse_toml,
    remove_section,
    upsert_section_keys,
    write_config_safely,
)


def default_agents_plugins_dir() -> Path:
    return Path.home() / ".agents" / "plugins"


def _check_folder(folder: Path, *, container=False):
    if folder.is_symlink() or (folder.exists() and folder.resolve() != folder.parent.resolve() / folder.name):
        raise FileExistsError("Refusing to replace a linked plugin directory.")
    if not folder.exists():
        return
    if not folder.is_dir() or (folder / ".git").exists():
        raise FileExistsError("Refusing to replace a checkout or unrelated file.")
    if container or not any(folder.iterdir()):
        return
    try:
        manifest = json.loads((folder / ".codex-plugin/plugin.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise FileExistsError("Existing directory is not an installed plugin.") from exc
    if not isinstance(manifest, dict) or manifest.get("name") != PLUGIN_NAME:
        raise FileExistsError("Existing directory belongs to another plugin.")


def _copy_plugin_tree(src_root: Path, dst_root: Path) -> None:
    if src_root.resolve() == dst_root.resolve():
        return
    _check_folder(dst_root)
    dst_root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".cmg-tmp-", dir=dst_root.parent) as directory:
        stage = Path(directory) / "new"
        stage.mkdir()
        _populate(src_root, stage)
        _check_folder(stage)
        if not (stage / "scripts/codex_memory_guard.py").is_file():
            raise ValueError("Incomplete plugin source.")
        previous = Path(directory) / "previous"
        if dst_root.exists():
            if dst_root.name == PLUGIN_NAME:
                suffix = Path(directory).name.removeprefix(".cmg-tmp-")
                previous = dst_root.with_name(f"{PLUGIN_NAME}.cmg-backup-{suffix}")
            dst_root.rename(previous)
        try:
            stage.rename(dst_root)
        except OSError:
            if previous.exists():
                previous.rename(dst_root)
            raise


def _populate(src_root: Path, dst_root: Path) -> None:
    for rel in (".codex-plugin", "skills", "scripts", "assets", "docs"):
        s = src_root / rel
        if s.exists():
            shutil.copytree(
                s,
                dst_root / rel,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".pytest_cache"),
            )
    for doc in ("README.md", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md", "PRIVACY.md", "SUPPORT.md", "TERMS.md", "LICENSE", "status.cmd"):
        f = src_root / doc
        if f.exists():
            shutil.copy2(f, dst_root / doc)


def _upsert_marketplace(marketplace_json: Path, plugin_name: str = PLUGIN_NAME) -> None:
    marketplace_json.parent.mkdir(parents=True, exist_ok=True)
    if marketplace_json.exists():
        data = json.loads(marketplace_json.read_text(encoding="utf-8"))
    else:
        data = {
            "name": MARKETPLACE_NAME,
            "interface": {"displayName": "Personal"},
            "plugins": [],
        }

    plugins = data.setdefault("plugins", [])
    entry = {
        "name": plugin_name,
        "source": {
            "source": "local",
            "path": f"./.agents/plugins/plugins/{plugin_name}",
        },
        "policy": {
            "installation": "AVAILABLE",
            "authentication": "ON_INSTALL",
        },
        "category": "Developer Tools",
    }

    replaced = False
    for idx, item in enumerate(plugins):
        if isinstance(item, dict) and item.get("name") == plugin_name:
            plugins[idx] = entry
            replaced = True
            break
    if not replaced:
        plugins.append(entry)

    marketplace_json.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _remove_from_marketplace(marketplace_json: Path, plugin_name: str = PLUGIN_NAME) -> bool:
    if not marketplace_json.exists():
        return False
    data = json.loads(marketplace_json.read_text(encoding="utf-8"))
    plugins = data.get("plugins") or []
    new_plugins = [p for p in plugins if not (isinstance(p, dict) and p.get("name") == plugin_name)]
    if len(new_plugins) == len(plugins):
        return False
    data["plugins"] = new_plugins
    marketplace_json.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return True


def install_plugin(
    source_root: Path,
    *,
    agents_plugins_dir: Optional[Path] = None,
    codex_dir: Optional[Path] = None,
    enable_in_config: bool = True,
) -> dict:
    """Install codex-memory-guard into ~/.agents/plugins, ~/.codex/plugins/cache, and ~/.codex/config.toml."""
    agents_dir = agents_plugins_dir or default_agents_plugins_dir()
    c_dir = codex_dir or default_codex_dir()
    cfg_path = c_dir / "config.toml"

    local_plugin_dst = agents_dir / "plugins" / PLUGIN_NAME
    cache_plugin_dst = c_dir / "plugins" / "cache" / MARKETPLACE_NAME / PLUGIN_NAME / __version__
    marketplace_file = agents_dir / "marketplace.json"

    _check_folder(cache_plugin_dst.parent, container=True)
    _check_folder(cache_plugin_dst)
    personal_upgrade(c_dir, __version__, check_only=True)
    if marketplace_file.exists():
        json.loads(marketplace_file.read_text(encoding="utf-8"))
    _copy_plugin_tree(source_root, local_plugin_dst)
    _copy_plugin_tree(source_root, cache_plugin_dst)
    personal_upgrade(c_dir, __version__, check_only=False)
    _upsert_marketplace(marketplace_file, PLUGIN_NAME)

    backup_path = ""
    if enable_in_config:
        existing = cfg_path.read_bytes().decode("utf-8") if cfg_path.exists() else ""
        updated = upsert_section_keys(
            existing,
            ["plugins", f"{PLUGIN_NAME}@{MARKETPLACE_NAME}"],
            {"enabled": True},
        )
        if updated != existing:
            bak = write_config_safely(cfg_path, updated, create_backup=True)
            if bak:
                backup_path = str(bak)

    return {
        "installed": True,
        "plugin": f"{PLUGIN_NAME}@{MARKETPLACE_NAME}",
        "version": __version__,
        "agents_plugin_dir": str(local_plugin_dst),
        "codex_cache_dir": str(cache_plugin_dst),
        "marketplace_file": str(marketplace_file),
        "config_path": str(cfg_path),
        "enabled_in_config": enable_in_config,
        "config_backup": backup_path,
    }


def check_uninstall_mappings(agents_dir: Path, codex_dir: Path) -> None:
    """Do not remove a launcher that is still referenced by an MCP server."""
    # A single registry can serve several profiles. Only live references
    # should block removal, even when the default profile is absent.
    configs = {codex_dir / "config.toml"}
    for entry in load_registry(codex_dir / DEFAULT_STATE_DIR_NAME).values():
        if "config_path" not in entry:
            continue
        path = entry["config_path"]
        if not isinstance(path, str) or not Path(path).is_absolute() or Path(path).drive.startswith("\\\\"):
            raise RuntimeError("Cannot verify a registered configuration. Check 'mux status' before uninstalling.")
        configs.add(Path(path))
    for cfg in configs:
        try:
            mode = cfg.stat().st_mode
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(mode):
            raise RuntimeError("Cannot verify a registered configuration before uninstalling.")
        _check_config_mappings(cfg, agents_dir, codex_dir)


def _check_config_mappings(cfg: Path, agents_dir: Path, codex_dir: Path) -> None:
    servers = parse_toml(cfg.read_bytes().decode("utf-8")).get("mcp_servers", {})
    if not isinstance(servers, dict):
        raise RuntimeError("Invalid server configuration. Check 'mux status' before uninstalling.")
    roots = ((agents_dir / "plugins" / PLUGIN_NAME).resolve(),
             (codex_dir / "plugins" / "cache" / MARKETPLACE_NAME / PLUGIN_NAME).resolve())
    bridge = codex_dir.resolve() / DEFAULT_STATE_DIR_NAME / f"{MUX_PREFIX}{MARKETPLACE_NAME}.py"
    for spec in servers.values():
        args = spec.get("args") if isinstance(spec, dict) else None
        if not isinstance(args, list) or "mux" not in args or "attach" not in args:
            continue
        for token in args[:args.index("mux")]:
            path = Path(str(token).replace("\\", "/"))
            direct = path.name.lower() == "codex_memory_guard.py"
            mapped = path.name == bridge.name and (not path.is_absolute() or path.resolve() == bridge)
            if mapped or (direct and (not path.is_absolute() or any(path.resolve().is_relative_to(r) for r in roots))):
                raise RuntimeError("This installation still launches shared servers. Preview 'mux disable', "
                                   "then restore the mapped servers with 'mux disable --apply' "
                                   "using the same configuration and state directory before uninstalling.")


def uninstall_plugin(
    *,
    agents_plugins_dir: Optional[Path] = None,
    codex_dir: Optional[Path] = None,
    deactivate: Optional[Callable[[], None]] = None,
) -> dict:
    """Cleanly remove codex-memory-guard from ~/.agents/plugins, ~/.codex/plugins/cache, and ~/.codex/config.toml."""
    agents_dir = agents_plugins_dir or default_agents_plugins_dir()
    c_dir = codex_dir or default_codex_dir()
    cfg_path = c_dir / "config.toml"

    check_uninstall_mappings(agents_dir, c_dir)
    local = agents_dir / "plugins" / PLUGIN_NAME
    cache = c_dir / "plugins" / "cache" / MARKETPLACE_NAME / PLUGIN_NAME
    _check_folder(local)
    _check_folder(cache, container=True)
    if cache.is_dir():
        for child in cache.iterdir():
            _check_folder(child)
    text = cfg_path.read_bytes().decode("utf-8") if cfg_path.exists() else ""
    new_text = remove_section(text, ["plugins", f"{PLUGIN_NAME}@{MARKETPLACE_NAME}"]) if text else text
    roots = [local, *cache.iterdir()] if cache.is_dir() else [local]
    backup_path = ""
    with pause_for_uninstall(c_dir / DEFAULT_STATE_DIR_NAME, roots):
        check_uninstall_mappings(agents_dir, c_dir)
        if deactivate:
            deactivate()
        if (cfg_path.read_bytes().decode("utf-8") if cfg_path.exists() else "") != text:
            raise RuntimeError("Configuration changed while waiting for the monitor.")
        if new_text != text:
            bak = write_config_safely(cfg_path, new_text, create_backup=True)
            if bak:
                backup_path = str(bak)

        removed_paths = []
        for p in (local, cache):
            if p.exists():
                shutil.rmtree(p)
                removed_paths.append(str(p))

        marketplace_updated = _remove_from_marketplace(agents_dir / "marketplace.json", PLUGIN_NAME)

    return {
        "uninstalled": True,
        "plugin": f"{PLUGIN_NAME}@{MARKETPLACE_NAME}",
        "removed_paths": removed_paths,
        "marketplace_updated": marketplace_updated,
        "config_backup": backup_path,
    }
