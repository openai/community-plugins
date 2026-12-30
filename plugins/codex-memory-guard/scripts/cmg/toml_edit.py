"""TOML reader and validated section editor (Python 3.11+ for editing)."""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    tomllib = None  # type: ignore


SECTION_HEADER_RE = re.compile(r"^\s*\[([^\[\]]+)\]\s*(?:#.*)?$")
KEY_VALUE_RE = re.compile(r'^(\s*)([A-Za-z0-9_.-]+|"[^"]+"|\'[^\']+\')(\s*=\s*)(.*)$')


def default_codex_dir() -> Path:
    home = os.environ.get("CODEX_HOME")
    return Path(home).expanduser().resolve() if home else Path.home() / ".codex"


def default_config_path() -> Path:
    return default_codex_dir() / "config.toml"


def _strip_quotes(s: str) -> str:
    s = s.strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


def _split_section_path(header: str) -> List[str]:
    """Split a TOML table header like `plugins."codex-memory-guard@personal"` into parts."""
    parts: List[str] = []
    buf: List[str] = []
    in_quote: Optional[str] = None
    i = 0
    while i < len(header):
        ch = header[i]
        if in_quote:
            if ch == "\\" and in_quote == '"' and i + 1 < len(header):
                buf.append(ch)
                buf.append(header[i + 1])
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            buf.append(ch)
        else:
            if ch in ('"', "'"):
                in_quote = ch
                buf.append(ch)
            elif ch == ".":
                token = "".join(buf).strip()
                if token:
                    parts.append(_strip_quotes(token))
                buf = []
            else:
                buf.append(ch)
        i += 1
    token = "".join(buf).strip()
    if token:
        parts.append(_strip_quotes(token))
    return parts


def parse_toml(text: str) -> Dict[str, Any]:
    """Parse TOML using stdlib tomllib (3.11+) or a lightweight fallback parser (3.9-3.10)."""
    if tomllib is not None:
        return tomllib.loads(text)

    # Minimal fallback for Python 3.9/3.10 covering Codex config.toml constructs
    root: Dict[str, Any] = {}
    cur = root
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        m_sec = SECTION_HEADER_RE.match(line)
        if m_sec:
            parts = _split_section_path(m_sec.group(1))
            cur = root
            for part in parts:
                cur = cur.setdefault(part, {})
            continue
        m_kv = KEY_VALUE_RE.match(line)
        if m_kv:
            k = _strip_quotes(m_kv.group(2))
            v_str = m_kv.group(4).strip()
            # Strip trailing comment outside quotes
            val = _parse_simple_toml_value(v_str)
            cur[k] = val
    return root


def _parse_simple_toml_value(v_str: str) -> Any:
    if v_str.lower() == "true":
        return True
    if v_str.lower() == "false":
        return False
    if v_str.startswith("["):
        # Parse array of strings via JSON fallback where possible
        try:
            return json.loads(v_str.replace("'", '"'))
        except Exception:
            return []
    if v_str.startswith('"'):
        try:
            return json.loads(v_str.split("#")[0].strip())
        except Exception:
            return _strip_quotes(v_str)
    if v_str.startswith("'"):
        end = v_str.find("'", 1)
        if end != -1:
            return v_str[1:end]
    try:
        if "." in v_str:
            return float(v_str.split("#")[0].strip())
        return int(v_str.split("#")[0].strip())
    except ValueError:
        return v_str


def load_config(path: Optional[Path] = None) -> Dict[str, Any]:
    cfg_path = path or default_config_path()
    if not cfg_path.exists():
        return {}
    return parse_toml(cfg_path.read_text(encoding="utf-8"))


def format_toml_value(value: Any) -> str:
    """Format a Python primitive or list of primitives as valid TOML."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ", ".join(format_toml_value(v) for v in value) + "]"
    raise TypeError(f"Unsupported TOML value type: {type(value)}")


def format_section_header(section_path: List[str]) -> str:
    formatted: List[str] = []
    for part in section_path:
        if re.fullmatch(r"[A-Za-z0-9_-]+", part):
            formatted.append(part)
        else:
            formatted.append(json.dumps(part, ensure_ascii=False))
    return "[" + ".".join(formatted) + "]"


def _section(lines: List[str], target: List[str]):
    """Locate one ordinary table and its direct keys in an already validated document."""
    start = stop = None
    keys = {}
    pos = 0
    while pos < len(lines):
        first = pos
        line = lines[pos].lstrip()
        pos += 1
        if not line or line.startswith("#"):
            continue
        # Consume one complete statement. Apparent headers in strings and nested
        # arrays are data. Only a complete assignment may end before a real table.
        while True:
            try:
                statement = tomllib.loads("".join(lines[first:pos]))
                break
            except tomllib.TOMLDecodeError:
                if pos == len(lines):
                    raise
                pos += 1
                while pos < len(lines) and not any(x in lines[pos - 1] for x in ("]", "}", '"'*3, "'"*3)):
                    pos += 1
        if line.startswith("["):
            if start is not None:
                break  # Both [table] and [[table]] end the previous section.
            if line.startswith("[["):
                continue
            path = []
            while isinstance(statement, dict) and len(statement) == 1:
                key, statement = next(iter(statement.items()))
                path.append(key)
            if path == target:
                start, stop = first, pos
        elif start is not None:
            keys[next(iter(statement))] = first, pos
            stop = pos
    return start, stop, keys


def _edit_section(text: str, section_path: List[str], updates: Optional[Dict[str, Any]]) -> str:
    if tomllib is None:
        raise RuntimeError("Editing a configuration requires Python 3.11 or newer.")
    expected = tomllib.loads(text)
    lines = text.splitlines(keepends=True)
    start, stop, keys = _section(lines, section_path)
    eol = "\r\n" if "\r\n" in text else "\n"
    parent = expected
    for key in section_path[:-1]:
        parent = parent.setdefault(key, {})
        if not isinstance(parent, dict):
            raise ValueError("Cannot edit a nested array or scalar as an ordinary table.")
    name = section_path[-1]
    if updates is None:
        if start is None:
            return text
        del parent[name]
        del lines[start:stop]
    else:
        current = parent.setdefault(name, {})
        if not isinstance(current, dict):
            raise ValueError("The target is not an ordinary TOML table.")
        current.update(updates)
        if start is None:
            if lines and lines[-1].strip():
                lines.append(eol if lines[-1].endswith("\n") else eol * 2)
            lines.append(format_section_header(section_path) + eol)
            stop = len(lines)
        additions = []
        replacements = []
        for key, value in updates.items():
            assignment = f"{format_section_header([key])[1:-1]} = {format_toml_value(value)}"
            if key in keys:
                a, b = keys[key]
                indent = re.match(r"[ \t]*", lines[a]).group()
                ending = eol if lines[b - 1].endswith("\n") else ""
                replacements.append((a, b, indent + assignment + ending))
            else:
                additions.append(assignment + eol)
        if additions:
            if not lines[stop - 1].endswith("\n"):
                additions.insert(0, eol)
            lines[stop:stop] = additions
        for a, b, replacement in sorted(replacements, reverse=True):
            lines[a:b] = [replacement]

    out = "".join(lines)
    actual = tomllib.loads(out)
    if updates is None:
        # Removing the last leaf can also remove its implicit parent tables.
        node = actual
        for key in section_path[:-1]:
            node = node.setdefault(key, {})
    if actual != expected:
        raise ValueError("Refusing a TOML edit that would change unrelated settings.")
    return out


def upsert_section_keys(text: str, section_path: List[str], updates: Dict[str, Any]) -> str:
    return _edit_section(text, section_path, updates)


def remove_section(text: str, section_path: List[str]) -> str:
    return _edit_section(text, section_path, None)


def _validate_toml(text: str) -> None:
    if tomllib is not None and text.strip():
        tomllib.loads(text)


def write_config_safely(path: Path, new_text: str, create_backup: bool = True) -> Optional[Path]:
    """Validate TOML, create timestamped backup, and atomically write config file."""
    _validate_toml(new_text)
    path.parent.mkdir(parents=True, exist_ok=True)
    # A dotfiles-managed config can be a relative link. Keep backups beside
    # the requested config, and stage the replacement on the target volume.
    target = path.resolve(strict=True) if path.is_symlink() else path
    if target.exists() and not target.is_file():
        raise ValueError("The configuration target must be a regular file.")
    backup_path: Optional[Path] = None
    if create_backup and target.exists():
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        fd, backup_name = tempfile.mkstemp(prefix=f"{path.name}.cmg-backup-{ts}-", dir=path.parent)
        backup_path = Path(backup_name)
        try:
            with os.fdopen(fd, "wb") as dest, target.open("rb") as source:
                shutil.copyfileobj(source, dest)
        except Exception:
            backup_path.unlink(missing_ok=True)
            raise

    fd, tmp_name = tempfile.mkstemp(prefix=".cmg-tmp-", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(new_text)
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return backup_path
