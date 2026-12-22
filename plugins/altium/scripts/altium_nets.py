"""Compare two supplied pin inventories. No design tool or project is invoked."""
import csv
from hashlib import sha256
import io
from pathlib import Path
from xml.etree import ElementTree as ET


def label(value):
    # Keep significant punctuation, case and leading zeros, including power net names.
    if not value or not value.isprintable() or value != value.strip():
        raise ValueError(f"Expected a nonempty, exact net, designator or pin name, got {value!r}")
    return value


def csv_pins(body):
    rows = csv.reader(io.StringIO(body, newline=""), strict=True)
    header = ["Net", "Designator", "Pin"]
    if next(rows, None) != header:
        raise ValueError("Expected the exact CSV header Net,Designator,Pin")
    for row in rows:
        if len(row) != 3 or row == header:
            raise ValueError(f"Invalid pin row at line {rows.line_num}")
        yield row


def xml_pins(body):
    if "<!DOCTYPE" in body or "\x00" in body:
        raise ValueError("Expected UTF-8 KiCad XML without a document type")
    root = ET.fromstring(body)
    if root.tag != "export" or len(root.findall("components")) != 1 or len(root.findall("nets")) != 1:
        raise ValueError("Expected a KiCad XML export with one components and one nets section")
    if (root.findall(".//net") != root.findall("nets/net")
            or root.findall(".//node") != root.findall("nets/net/node")):
        raise ValueError("Found a KiCad net or node outside its expected section")
    refs, names, codes = set(), set(), set()
    for comp in root.find("components"):
        ref = label(comp.get("ref"))
        if comp.tag != "comp" or ref in refs:
            raise ValueError(f"Invalid or duplicate KiCad component {ref!r}")
        refs.add(ref)
    for net in root.find("nets"):
        name = label(net.get("name"))
        if net.tag != "net" or name in names or not len(net):
            raise ValueError(f"Invalid, duplicate or empty KiCad net {name!r}")
        names.add(name)
        if "code" in net.attrib:
            code = label(net.get("code"))
            if code in codes:
                raise ValueError(f"Duplicate KiCad net code {code!r}")
            codes.add(code)
        for node in net:
            ref = node.get("ref")
            if node.tag != "node" or len(node) or ref not in refs:
                raise ValueError(f"Invalid KiCad node or unknown component {ref!r} on {name!r}")
            yield name, ref, node.get("pin")


def protel_pins(body):
    """Read flat Protel v1 component and net blocks. Never guess a pin delimiter."""
    refs, nets = set(), set()
    lines = iter(body.splitlines())
    for start in lines:
        if not start.strip():
            continue
        if start not in ("[", "("):
            raise ValueError("Expected a Protel v1 component or net block")
        end = "]" if start == "[" else ")"
        fields = []
        for line in lines:
            if line == end:
                break
            if line in ("[", "]", "(", ")"):
                raise ValueError("Nested or mismatched Protel block")
            fields.append(line)
        else:
            raise ValueError("Truncated Protel block")
        if start == "[":
            # Physical designator, footprint, part type, optional empty lines.
            if nets or len(fields) < 3 or any(fields[3:]):
                raise ValueError("Expected flat Protel v1 components before nets")
            ref = label(fields[0])
            if ref in refs or "?" in ref:
                raise ValueError(f"Duplicate or unannotated Protel designator {ref!r}")
            refs.add(ref)
            continue
        if len(fields) < 2 or fields[0] in nets:
            raise ValueError("Empty or duplicate Protel net")
        name = label(fields[0])
        nets.add(name)
        for node in fields[1:]:
            matches = [(node[:i], node[i+1:]) for i, char in enumerate(node)
                       if char == "-" and node[:i] in refs]
            if len(matches) != 1 or any(c.isspace() for c in node):
                raise ValueError(f"Unknown or ambiguous Protel pin {node!r}. Use a compiled CSV.")
            yield name, *matches[0]


def inventory(path):
    raw = path.read_bytes()
    body = raw.decode("utf-8-sig")
    readers = {".xml": xml_pins, ".net": protel_pins, ".csv": csv_pins}
    rows = readers[path.suffix.lower()](body)
    nets, seen = {}, set()
    for row in rows:
        name, ref, pin = map(label, row)
        if "?" in ref or (ref, pin) in seen:
            raise ValueError(f"Unannotated or repeated pin {ref!r}, {pin!r} in {path.name}")
        seen.add((ref, pin))
        nets.setdefault(name, set()).add((ref, pin))
    if not seen:
        raise ValueError(f"No pins in {path.name}")
    info = {"nets": len(nets), "pins": len(seen), "sha256": sha256(raw).hexdigest()}
    if path.suffix.lower() == ".net":
        info["coverage"] = "Listed Protel v1 connections only. Check omitted single-pin nets and unassigned pins in Designer."
    return nets, info


def difference(left, right):
    result = {}
    for name in sorted(left):
        pins = left[name] - right.get(name, set())
        if pins:
            result[name] = [list(pair) for pair in sorted(pins)]
    return result


def compare(expected: Path, observed: Path, renames: list[str]) -> dict:
    """Apply explicit, simultaneous expected-net renames and compare every listed pin."""
    if expected.suffix.lower() not in (".csv", ".xml", ".net") or observed.suffix.lower() not in (".csv", ".net"):
        raise ValueError("Use pin CSV or Protel v1 .net files. The expectation may also be KiCad XML.")
    try:
        if not expected.is_file() or not observed.is_file() or expected.samefile(observed):
            raise ValueError("Supply two distinct pin inventory files")
        wanted, left = inventory(expected)
        found, right = inventory(observed)
    except (OSError, csv.Error, ET.ParseError) as exc:
        raise ValueError(f"Cannot read pin inventories: {exc}") from exc

    mapping = {}
    for entry in renames:
        if entry.count("=") != 1:
            raise ValueError(f"Expected OLD=NEW, got {entry!r}")
        old, new = map(label, entry.split("="))
        if old not in wanted or old in mapping:
            raise ValueError(f"Unknown or repeated expected net {old!r}")
        mapping[old] = new
    renamed = {mapping.get(name, name): pins for name, pins in wanted.items()}
    if len(renamed) != len(wanted):
        raise ValueError("Renames must not merge expected nets")
    missing, extra = difference(renamed, found), difference(found, renamed)
    return {"status": "mismatch" if missing or extra else "match", "expected": left, "observed": right,
            "renames": mapping, "missing": missing, "extra": extra}
