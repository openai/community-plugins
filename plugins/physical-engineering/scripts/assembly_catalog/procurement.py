"""Join supplied purchasing data to a fitted subassembly. All operations are local."""
import csv
from datetime import date
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import PurePosixPath
import re
from urllib.parse import urlsplit


# Keep the original machine files intact. Aliases cover KiCad's native export
# and the common grouped shop BOM / component placement list (CPL) headings.
ALIASES = {
    "Ref": "Reference", "Designator": "Reference", "Qty": "Quantity", "Val": "Value",
    "Package": "Footprint", "LCSC Part #": "OrderCode", "Order Code": "OrderCode",
    "PosX": "X", "Mid X": "X", "PosY": "Y", "Mid Y": "Y", "Rot": "Rotation",
    "Layer": "Side",
}
IDENTITY = ("Manufacturer", "MPN", "Supplier", "OrderCode")
NUMERIC = {"X mm", "Y mm", "Degrees", "Per parent", "Parent lot", "Required",
           "Pack", "MOQ", "Packs", "Buy units", "Installed"}
SHEETS = {
    "Component refs": ("references.csv", "One row per fitted reference in a single parent. Coordinates retain the supplied placement convention."),
    "Purchase lots": ("purchases.csv", "Buy units include pack rounding and minimums for the stated parent lot. Do not add these parts to the installed parent again."),
    "Quote log": ("quotes.csv", "Local drafts and user-recorded evidence. Review supplier matches, terms and the request fingerprint in procurement/requests.md."),
}


def fields(obj, required, optional, where):
    if not isinstance(obj, dict) or set(required) - obj.keys() or obj.keys() - set(required) - set(optional):
        raise ValueError(f"{where} requires {', '.join(required)}. Optional fields: {', '.join(optional)}")


def text(value, label):
    if (not isinstance(value, str) or not value.strip()
            or any(ord(c) < 32 for c in value) or value.lstrip().startswith(("=", "+", "-", "@"))):
        raise ValueError(f"Expected nonempty, single-line spreadsheet-safe text for {label}")
    return value.strip()


def count(value, label):
    if not re.fullmatch(r"[1-9][0-9]{0,14}", str(value)):
        raise ValueError(f"Expected a positive integer of at most 15 digits for {label}")
    return int(value)


def board_path(recipe, name):
    path = PurePosixPath(text(name, "boards/ path"))
    if (path.parts[:1] != ("boards",) or ".." in path.parts or "\\" in name
            or any((recipe / parent).is_symlink() for parent in (path, *path.parents))):
        raise ValueError(f"Expected a local path under boards/: {name}")
    return recipe / path


def file_hash(path):
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def original(recipe, name, hashes):
    path = board_path(recipe, name)
    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f"Missing or empty procurement input: {name}")
    hashes[path.relative_to(recipe).as_posix()] = file_hash(path)
    return path


def by_reference(path, *, placements=False):
    result = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        names = [ALIASES.get(f.strip(), f.strip()) for f in (reader.fieldnames or [])]
        if "Reference" not in names or "" in names or len(set(names)) != len(names):
            raise ValueError(f"Need unique column names including Reference in {path.name}")
        reader.fieldnames = names
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Malformed row {reader.line_num} in {path.name}")
            row = {key: val.strip() for key, val in row.items() if val.strip()}
            refs = re.split(r"[,;\s]+", row.pop("Reference", ""))
            if placements and len(refs) != 1:
                raise ValueError(f"Each placement needs one reference in {path.name}")
            if "Quantity" in row and count(row["Quantity"], "Quantity") != len(refs):
                raise ValueError(f"Quantity disagrees with references {refs} in {path.name}")
            if (row.get("DNP", "").lower() not in ("", "0", "false", "no")
                    or row.get("Populated", "").lower() in ("0", "false", "no")):
                raise ValueError(f"Use a populated BOM without DNP references: {refs}")
            for ref in refs:
                if re.fullmatch(r"[A-Za-z]+\d+(?:-|\.\.|:)[A-Za-z]*\d+", ref):
                    raise ValueError(f"Expand reference range {ref!r} into individual references in {path.name}")
                if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.:/+#-]*", ref) or ref in result:
                    raise ValueError(f"Invalid or duplicate reference {ref!r} in {path.name}")
                result[ref] = row.copy()
    if not result:
        raise ValueError(f"No fitted references in {path.name}")
    return result


def position(row, ref):
    side = row.get("Side", "").lower()
    if side not in ("top", "bottom", "front", "back"):
        raise ValueError(f"Invalid placement side for {ref}")
    values = {}
    for key, column in (("X", "X mm"), ("Y", "Y mm"), ("Rotation", "Degrees")):
        raw = row.get(key, "")
        if key != "Rotation":
            raw = re.sub(r"\s*mm$", "", raw, flags=re.I)
        if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", raw):
            raise ValueError(f"Invalid placement {key} for {ref}")
        values[column] = format(Decimal(raw.lstrip("+")), "f")
    return {**values, "Side": side, "Manual": ""}


def component_rows(recipe, item, parent, hashes):
    bom = by_reference(original(recipe, item["bom"], hashes))
    additions = by_reference(original(recipe, item["sourcing"], hashes)) if "sourcing" in item else {}
    if additions.keys() - bom.keys():
        raise ValueError(f"Unknown sourcing references for {parent}: {sorted(additions.keys() - bom.keys())}")
    placed = {}
    manual = item.get("manual", {})
    if "placements" in item:
        placed = by_reference(original(recipe, item["placements"], hashes), placements=True)
        if (not isinstance(manual, dict) or placed.keys() & manual.keys()
                or placed.keys() | manual.keys() != bom.keys()):
            raise ValueError(f"Placement references plus documented manual fits must match the BOM for {parent}")
    elif manual:
        raise ValueError("manual exceptions require a placements file")
    refs, groups, codes = [], {}, {}
    for ref, row in sorted(bom.items()):
        for extra in (additions.get(ref, {}), placed.get(ref, {})):
            for key in (*IDENTITY, "Role", "Pack", "MOQ", "Source", "Footprint", "Value"):
                if key in extra:
                    # KiCad positions omit the library prefix from the footprint.
                    if key == "Footprint" and key in row and row[key].split(":")[-1] == extra[key]:
                        continue
                    if key in row and row[key] != extra[key]:
                        raise ValueError(f"Conflicting {key} for {parent}/{ref}")
                    row[key] = extra[key]
        identity = {key: text(row.get(key), f"{parent}/{ref} {key}") for key in IDENTITY}
        sku = (identity["Supplier"], identity["OrderCode"])
        source = row.get("Source", "")
        if source:
            url = urlsplit(text(source, "Source"))
            if url.scheme != "https" or not url.hostname or url.username is not None:
                raise ValueError(f"Expected an HTTPS Source for {parent}/{ref}")
        pack, moq = (count(row.get(key, "1"), key) for key in ("Pack", "MOQ"))
        terms = (identity, pack, moq)
        if codes.setdefault(sku, terms) != terms:
            raise ValueError(f"Conflicting manufacturer, MPN or pack terms for {sku}")
        groups.setdefault(sku, []).append(ref)
        pose = position(placed[ref], ref) if ref in placed else {
            "X mm": "", "Y mm": "", "Degrees": "", "Side": "",
            "Manual": text(manual[ref], "manual fit reason") if ref in manual else "",
        }
        footprint = text(row["Footprint"], "Footprint") if "Footprint" in row else ""
        value = row.get("Value", row.get("Comment", ""))
        refs.append({"Parent": parent, "Revision": item["revision"], "Reference": ref,
                     "Role": text(row.get("Role"), f"{parent}/{ref} Role"), **identity,
                     "Value": text(value, "Value") if value else "", "Footprint": footprint,
                     **pose, "Source": source})
    purchases = []
    for sku, designators in groups.items():
        identity, pack, moq = codes[sku]
        needed = count(len(designators) * item["lot"], "lot demand")
        packs = (max(needed, moq) + pack - 1) // pack
        purchases.append({"Parent": parent, "Revision": item["revision"], **identity,
                          "References": ", ".join(designators), "Per parent": len(designators),
                          "Parent lot": item["lot"], "Required": needed, "Pack": pack, "MOQ": moq,
                          "Packs": packs, "Buy units": count(packs * pack, "rounded purchase")})
    return refs, purchases


def bind_altium(recipe, item, hashes):
    """Tie an internal quote to exactly the reviewed capture, with no claim of native execution."""
    if "native" in item:
        raise ValueError("Choose one of altium or native for a board")
    if __package__:
        from .altium_handoff import check
    else:
        from altium_handoff import check
    manifest = board_path(recipe, item["altium"])
    root = manifest.parent
    record, files = check(manifest, item["altium_sha256"])
    if (record["revision"] != item["revision"] or record["components"]["manual"] != item.get("manual", {})
            or board_path(recipe, item["bom"]) != root / "bom.csv" or "placements" not in item
            or board_path(recipe, item["placements"]) != root / "placements.csv"):
        raise ValueError("Use the captured Altium revision, BOM, placements and manual exceptions")
    captured = {(root / name).relative_to(recipe).as_posix(): digest for name, digest in files.items()}
    prefix = (root / "fabrication").relative_to(recipe).as_posix() + "/"
    if hashes != {path: digest for path, digest in captured.items() if path.startswith(prefix)}:
        raise ValueError("Use exactly the captured Altium fabrication files")
    hashes.update(captured)
    variant, origin = text(record["variant"], "variant"), text(record["origin"], "origin")
    return f"Altium supplied export. Snapshot hashes match. Variant {variant}. Origin {origin}. Native checks require review.", ""


def bind_native(recipe, item, fabrication, originals):
    """Only claim a native match for the actual export files of the saved project."""
    if "native" not in item:
        return "Supplied inputs. No native export checked.", ""
    settings = item["native"]
    fields(settings, ("project", "manifest"), (), "native")
    project = board_path(recipe, settings["project"])
    manifest = board_path(recipe, settings["manifest"])
    root = manifest.parent
    if (board_path(recipe, item["bom"]) != root / "bom.csv" or "placements" not in item
            or board_path(recipe, item["placements"]) != root / "placements.csv"):
        raise ValueError("Native binding requires the original exported bom.csv and placements.csv")
    from native_release import verify_export
    record = verify_export(project, manifest)
    raw = {root / name for name in record["sha256"] if name.startswith(("gerbers/", "drill/"))}
    archive = {root / "fabrication.zip"}
    if {recipe / name for name in fabrication} not in (archive, raw, archive | raw):
        raise ValueError("Native binding requires the original fabrication.zip or complete Gerber and drill directories")
    for folder, entries in ((project.parent, record["source_sha256"]), (root, record["sha256"])):
        for name, digest in entries.items():
            originals[(folder / name).relative_to(recipe).as_posix()] = digest
    digest = file_hash(manifest)
    originals[manifest.relative_to(recipe).as_posix()] = digest
    return f"KiCad {record['kicad_version']} source and export hashes match. Saved ERC and DRC reports checked.", digest


def quote(recipe, item, installed, hashes, purchases, provenance, receipt):
    files = dict(sorted(hashes.items()))
    # Bind the file roles too. The same two CSVs can carry different meanings
    # if one switches from a sourcing supplement to the actual shop BOM.
    request = {key: value for key, value in item.items() if key != "quote"}
    request["files"] = files
    if receipt:
        request["native_manifest_sha256"] = receipt
    fingerprint = sha256(json.dumps(request, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    parent = item["parent_id"]
    row = {"Parent": parent, "Revision": item["revision"], "Installed": installed,
           "Parent lot": item["lot"], "Build specification": item["stack"], "Input check": provenance,
           "Native manifest SHA256": receipt, "Request SHA256": fingerprint,
           "Status": "Draft", "Supplier": "", "Date": "", "Terms": "", "Evidence": "", "Evidence SHA256": ""}
    if "quote" in item:
        evidence = item["quote"]
        fields(evidence, ("request_sha256", "supplier", "date", "terms", "evidence"), (), "quote")
        if evidence["request_sha256"] != fingerprint:
            raise ValueError(f"Stale quote for {parent}. Review the changed request before recording new evidence.")
        path = original(recipe, evidence["evidence"], hashes)
        name = path.relative_to(recipe).as_posix()
        if name in files:
            raise ValueError("Keep quote evidence separate from manufacturing inputs")
        row.update({"Status": "Evidence supplied", "Supplier": text(evidence["supplier"], "quote supplier"),
                    "Date": date.fromisoformat(text(evidence["date"], "quote date")).isoformat(),
                    "Terms": text(evidence["terms"], "quoted terms"), "Evidence": name,
                    "Evidence SHA256": hashes[name]})
    lines = [f"## {parent} / {item['revision']}", "",
             f"Please quote {item['lot']} units. {item['stack']}", "",
             "Confirm the exact manufacturer and order code for every fitted reference. Flag substitutions, "
             "shortages and placement exceptions for approval. Itemize fabrication, setup, assembly, parts, "
             "freight and tax. Include currency, lead time and expiry.", "",
             provenance, "", f"Request SHA-256 `{fingerprint}`", "", "### Supplier matches requested", ""]
    for part in purchases:
        lines.append(f"- {part['References']} — {part['Manufacturer']} {part['MPN']}, "
                     f"{part['Supplier']} {part['OrderCode']}, {part['Required']} required across the lot.")
    for ref, reason in sorted(item.get("manual", {}).items()):
        lines.append(f"- {ref} is absent from machine placements. {reason}")
    lines.extend(["", "### Original inputs for review", "",
                  f"BOM `{item['bom']}`. Placements `{item.get('placements', 'none supplied')}`.", ""])
    lines.extend(f"- `{name}` — `{digest}`" for name, digest in files.items())
    return row, lines


def build(recipe, parts, installed_scope):
    """Return worksheet rows, draft files and the exact board inputs to verify."""
    path = recipe / "catalog/procurement.json"
    if not path.exists():
        return {}, {}, {}
    config = json.loads(path.read_text(encoding="utf-8"))
    fields(config, ("schema", "subassemblies"), (), "procurement.json")
    items = config["subassemblies"]
    if type(config["schema"]) is not int or config["schema"] != 1 or not isinstance(items, list) or not items:
        raise ValueError("Expected schema 1 and a nonempty subassemblies list")
    installed = {p["ID"]: p["Qty"] for p in parts if p["Scope"] == installed_scope}
    sheets = {key: [] for key in SHEETS}
    originals = {}
    lines = ["# Local request drafts", "",
             "Nothing is sent or ordered. Check each file and the supplier's part mapping before sharing. "
             "Use only approved manufacturing inputs. Keep private evidence and internal sourcing notes local.", ""]
    for item in items:
        fields(item, ("parent_id", "revision", "lot", "stack", "bom"),
               ("placements", "manual", "sourcing", "fabrication", "native", "altium", "altium_sha256", "quote"), "subassembly")
        if ("altium" in item) != ("altium_sha256" in item):
            raise ValueError("Supply altium and its reviewed altium_sha256 together")
        parent = text(item["parent_id"], "parent_id")
        if not installed.get(parent):
            raise ValueError(f"Expected a unique installed parent ID with a quantity: {parent}")
        qty = Decimal(installed.pop(parent))
        if qty != qty.to_integral_value():
            raise ValueError(f"Expected a whole installed count for {parent}")
        item = {**item, "parent_id": parent, "lot": count(item["lot"], "lot"),
                "revision": text(item["revision"], "revision"), "stack": text(item["stack"], "stack")}
        hashes = {}
        fabrication = item.get("fabrication", [])
        if not isinstance(fabrication, list):
            raise ValueError("fabrication must list files or directories under boards/")
        for name in fabrication:
            root = board_path(recipe, name)
            paths = [root] if not root.is_dir() else [p for p in root.rglob("*") if p.is_file() and p.name != ".DS_Store"]
            if not paths:
                raise ValueError(f"Empty fabrication directory: {name}")
            for file in paths:
                original(recipe, file.relative_to(recipe).as_posix(), hashes)
        if "altium" in item:
            provenance, receipt = bind_altium(recipe, item, hashes)
        else:
            provenance, receipt = bind_native(recipe, item, hashes, originals)
        refs, purchases = component_rows(recipe, item, parent, hashes)
        record, draft = quote(recipe, item, count(int(qty), "installed quantity"), hashes, purchases,
                              provenance, receipt)
        sheets["Component refs"].extend(refs)
        sheets["Purchase lots"].extend(purchases)
        sheets["Quote log"].append(record)
        lines.extend([*draft, ""])
        originals.update(hashes)
    files = {"requests.md": "\n".join(lines).encode()}
    for name, rows in sheets.items():
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        files[SHEETS[name][0]] = stream.getvalue().encode()
    return sheets, files, originals
