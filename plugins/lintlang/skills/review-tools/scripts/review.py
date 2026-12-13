"""Run the two tool checks on a single saved MCP tools/list result."""

import json
import os
import re
import stat
import sys
from importlib.metadata import version

MAX_BYTES = 256 * 1024
MAX_TOOLS = 64  # H1 compares pairs.


def unique_keys(pairs):
    result = dict(pairs)
    if len(pairs) != len(result):
        raise ValueError
    return result


def reject_constant(value):
    raise ValueError


def read_export(name):
    # Anchor one regular file in the selected working directory.
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_. -]*\.json", name):
        raise ValueError
    before = os.lstat(name)
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError
    with open(name, "rb", opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW | os.O_NONBLOCK)) as src:
        opened = os.fstat(src.fileno())
        if not os.path.samestat(before, opened) or opened.st_size > MAX_BYTES:
            raise ValueError
        data = src.read(MAX_BYTES + 1)
        after = os.fstat(src.fileno())
        if len(data) != opened.st_size or after.st_nlink != 1 or after.st_ctime_ns != opened.st_ctime_ns:
            raise ValueError
    result = json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys, parse_constant=reject_constant)
    # Reject lone surrogate escapes and numeric overflow before analysis.
    json.dumps(result, ensure_ascii=False, allow_nan=False).encode("utf-8")
    return result


def review(result):
    from lintlang import AgentConfig, compute_verdict
    from lintlang.models import ToolDef, is_localization_reference
    from lintlang.patterns import detect_h1, detect_h3

    # Accept the result object only. Never mistake one page, an RPC envelope
    # or a server's launch configuration for the requested tool list.
    if not isinstance(result, dict) or set(result) - {"tools", "_meta"}:
        raise ValueError
    tools = result["tools"]
    if not isinstance(tools, list) or not 1 <= len(tools) <= MAX_TOOLS:
        raise ValueError
    config = AgentConfig()
    for tool in tools:
        name = tool["name"]
        description = tool.get("description", "")
        schema = tool["inputSchema"]
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", name):
            raise ValueError
        if not isinstance(description, str) or is_localization_reference(description):
            raise ValueError
        if schema.get("type") != "object" or not isinstance(schema.get("properties", {}), dict):
            raise ValueError
        if not all(isinstance(field, (dict, bool)) for field in schema.get("properties", {}).values()):
            raise ValueError
        required = schema.get("required", [])
        if not isinstance(required, list) or not all(isinstance(key, str) for key in required):
            raise ValueError
        config.tools.append(ToolDef(name, description, schema, has_schema=True))

    findings = detect_h1(config) + detect_h3(config)
    findings.sort(key=lambda finding: finding.severity.score, reverse=True)
    rows = []
    for finding in findings[:20]:
        # Never return descriptions, evidence excerpts or exception text.
        location = finding.location
        if not re.fullmatch(r"tool:[A-Za-z0-9_.-]{1,256}( vs tool:[A-Za-z0-9_.-]{1,128})?", location):
            location = "field location withheld"
        row = {"code": finding.code, "severity": finding.severity.value, "location": location}
        # H3 stores the missing key in its diagnostic, outside the location.
        # Only expose a simple identifier from the pinned message format.
        if finding.code == "H3" and location.endswith(".parameters.required"):
            match = re.fullmatch(
                r"Required field '([A-Za-z0-9_.-]{1,128})' in tool '[A-Za-z0-9_.-]+' does not exist in properties[.]",
                finding.description,
            )
            if match:
                row["missing"] = match.group(1)
        rows.append(row)
    return {
        "verdict": compute_verdict(findings),
        "tools": len(tools),
        "findings": rows,
        "omitted": len(findings) - len(rows),
    }


def main(args):
    try:
        if version("lintlang") != "0.10.0" or version("PyYAML") != "6.0.4":
            raise ValueError
    except (ImportError, ValueError):
        print('{"verdict":"HOLD","reason":"check pinned Python environment"}')
        return 2
    try:
        name, = args
        report = review(read_export(name))
    except Exception:
        print('{"verdict":"HOLD","reason":"check file, export shape and review limits"}')
        return 2
    print(json.dumps(report))
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
