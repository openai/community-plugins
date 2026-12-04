"""Archive an explicit Altium project and its supplied outputs. Never execute project files."""
from __future__ import annotations

import json
from pathlib import Path, PureWindowsPath
import re
import shutil
import tempfile

if __package__:
    from .altium_csv import normalize
    from .procurement import board_path, file_hash, text
else:
    from altium_csv import normalize
    from procurement import board_path, file_hash, text


PROVENANCE = ("Altium supplied export. Snapshot hashes and converted tables checked. "
              "Native ERC, PCB DRC, synchronization and output generation require separate review.")


def local_name(value):
    """Interpret document names the same way on Windows and on the CAD host."""
    if not isinstance(value, str):
        raise ValueError("Expected a project filename")
    path = PureWindowsPath(value)
    if (path.anchor or not path.parts or ".." in path.parts
            or any(part.endswith((" ", ".")) or re.search(r'[<>:"|?*\x00-\x1f]', part)
                   or re.fullmatch(r'(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?', part, re.I)
                   for part in path.parts)):
        raise ValueError(f"Expected a portable relative project path: {value!r}")
    return path.as_posix()


def regular(path):
    if (path.is_symlink() or path.is_junction()
            or not path.is_file() or not path.stat().st_size):
        raise ValueError(f"Expected a nonempty local file without links: {path}")
    return path


def project_files(project, include=()):
    """Use the PrjPcb document list. Never sweep siblings, history or user settings."""
    if project.suffix.lower() != ".prjpcb":
        raise ValueError("Select an Altium .PrjPcb file")
    data = regular(project).read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        body = data.decode("utf-16")
    else:
        try:
            body = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            body = data.decode("cp1252")
    docs = {}
    section = None
    for line in body.splitlines():
        line = line.strip()
        if line.startswith("["):
            match = re.fullmatch(r"\[(Document[0-9]+)\]", line, re.I)
            section = match[1].lower() if match else None
            if section:
                if section in docs:
                    raise ValueError(f"Duplicate project section {section}")
                docs[section] = None
        elif section and line.partition("=")[0].strip().lower() == "documentpath":
            if docs[section] is not None:
                raise ValueError(f"Duplicate DocumentPath in {section}")
            name = line.partition("=")[2].strip()
            docs[section] = local_name(name[1:-1] if name.startswith('"') and name.endswith('"') else name)
    if None in docs.values():
        raise ValueError("Every project document needs a DocumentPath")
    kinds = [Path(name).suffix.lower() for name in docs.values()]
    if ".schdoc" not in kinds or kinds.count(".pcbdoc") != 1:
        raise ValueError("Expected at least one listed .SchDoc and exactly one .PcbDoc")
    files, seen = {}, set()
    for name in [local_name(project.name), *docs.values(), *map(local_name, include)]:
        if name.casefold() in seen:
            raise ValueError(f"Duplicate project path: {name}")
        seen.add(name.casefold())
        path = project.parent
        for part in Path(name).parts:
            path = path / part
            if path.is_symlink() or path.is_junction():
                raise ValueError(f"Linked project path: {path}")
        files[name] = regular(path)
    return files


def inventory(root):
    """Hash an exact tree. Reject links before descending, including Windows junctions."""
    result, seen = {}, set()

    def visit(folder):
        if folder.is_symlink() or folder.is_junction():
            raise ValueError(f"Linked directory in snapshot: {folder}")
        for path in sorted(folder.iterdir()):
            name = path.relative_to(root).as_posix()
            if path.name == ".DS_Store" and path.is_file() and not path.is_symlink():
                continue
            if local_name(name) != name or name.casefold() in seen:
                raise ValueError(f"Ambiguous snapshot path: {name}")
            seen.add(name.casefold())
            if path.is_dir():
                visit(path)
            else:
                result[name] = file_hash(regular(path))

    visit(root)
    return result


def copy_file(source, target):
    regular(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as reader, target.open("xb") as writer:
        shutil.copyfileobj(reader, writer)


def convert(root, destination, units, variant):
    return normalize(root / "original/bom.csv", root / "original/placements.csv",
                     destination, units=units, variant=variant)


def capture(args):
    dest = args.output.absolute()
    if dest.exists() or dest.is_symlink():
        raise ValueError("Use a new directory for each snapshot")
    sources = project_files(args.project, args.include)
    if dest.resolve().is_relative_to(args.project.parent.resolve()):
        raise ValueError("Keep the snapshot outside the source project directory")
    fab = args.fabrication
    if fab and fab.is_dir() and dest.resolve().is_relative_to(fab.resolve()):
        raise ValueError("Keep the snapshot outside the fabrication directory")
    metadata = {k: text(getattr(args, k), k) for k in ("revision", "variant", "origin", "designer_version")}
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        root = Path(tmp) / "release"
        for name, path in sources.items():
            copy_file(path, root / "project" / name)
        for name in ("bom", "placements"):
            copy_file(getattr(args, name), root / "original" / (name + ".csv"))
        if args.step:
            if args.step.suffix.lower() not in (".stp", ".step"):
                raise ValueError("Expected a populated STEP export")
            copy_file(args.step, root / "board.step")
        for label in ("erc", "drc"):
            report = getattr(args, label)
            if report:
                copy_file(report, root / "reports" / label / report.name)
        if fab:
            if fab.is_dir():
                names = inventory(fab)
                if not names:
                    raise ValueError("Empty fabrication directory")
                for name in names:
                    copy_file(fab / name, root / "fabrication" / name)
            elif fab.suffix.lower() == ".zip":
                copy_file(fab, root / "fabrication" / fab.name)
            else:
                raise ValueError("Supply a fabrication directory or ZIP")
        summary = convert(root, root, args.units, metadata["variant"])
        record = dict(schema=1, provider="altium", provenance=PROVENANCE, project=args.project.name,
                      include=list(map(local_name, args.include)), units=args.units,
                      components=summary, sha256=inventory(root), **metadata)
        (root / "manifest.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n",
                                            encoding="utf-8", newline="\n")
        (root / "manifest.sha256").write_text(file_hash(root / "manifest.json") + "\n",
                                             encoding="ascii", newline="\n")
        verify(root / "manifest.json", args.project)
        if dest.exists() or dest.is_symlink():
            raise ValueError("Destination appeared during capture")
        root.rename(dest)
    return record


def verify(manifest, live_project=None, expected_hash=None):
    """Check the saved bytes and independently reproduce both tables, even in a handoff."""
    if manifest.name != "manifest.json":
        raise ValueError("Select the Altium manifest.json")
    root = manifest.parent
    digest = file_hash(regular(manifest))
    if regular(root / "manifest.sha256").read_text(encoding="ascii").strip() != digest:
        raise ValueError("Altium manifest changed since capture")
    if expected_hash is not None and expected_hash.lower() != digest:
        raise ValueError("Snapshot differs from the expected manifest SHA-256")
    record = json.loads(manifest.read_text(encoding="utf-8"))
    keys = {"schema", "provider", "provenance", "project", "include", "units", "components",
            "sha256", "revision", "variant", "origin", "designer_version"}
    if (not isinstance(record, dict) or set(record) != keys or record["schema"] != 1
            or record["provider"] != "altium" or record["provenance"] != PROVENANCE
            or not isinstance(record["include"], list) or record["units"] not in (None, "mm", "mil")):
        raise ValueError("Expected an Altium supplied-export manifest")
    for key in ("project", "revision", "variant", "origin", "designer_version"):
        text(record[key], key)
    if "/" in local_name(record["project"]):
        raise ValueError("Invalid project filename")
    actual = inventory(root)
    del actual["manifest.json"]
    del actual["manifest.sha256"]
    if actual != record["sha256"]:
        raise ValueError("Altium snapshot files changed. Re-export and capture a fresh revision.")
    expected = {p.removeprefix("project/"): h for p, h in actual.items() if p.startswith("project/")}
    projects = [root / "project" / record["project"]]
    if live_project:
        projects.append(live_project)
    for project in projects:
        files = project_files(project, record["include"])
        if {name: file_hash(path) for name, path in files.items()} != expected:
            raise ValueError("Project differs from the saved Altium snapshot")
    with tempfile.TemporaryDirectory() as tmp:
        summary = convert(root, Path(tmp), record["units"], record["variant"])
        if summary != record["components"] or any(
                file_hash(Path(tmp) / name) != actual[name] for name in ("bom.csv", "placements.csv")):
            raise ValueError("Altium tables differ from the original exports")
    return record


def bind(recipe, item, hashes):
    """Bind the complete snapshot to a quote without promoting it to native verification."""
    if "native" in item:
        raise ValueError("Choose one of altium or native for a board")
    manifest = board_path(recipe, item["altium"])
    root = manifest.parent
    record = verify(manifest, expected_hash=text(item["altium_sha256"], "altium_sha256"))
    if (record["revision"] != item["revision"] or record["components"]["manual"] != item.get("manual", {})
            or board_path(recipe, item["bom"]) != root / "bom.csv" or "placements" not in item
            or board_path(recipe, item["placements"]) != root / "placements.csv"):
        raise ValueError("Use the captured Altium revision, BOM, placements and manual exceptions")
    files = {(root / name).relative_to(recipe).as_posix(): digest for name, digest in record["sha256"].items()}
    fab = (root / "fabrication").relative_to(recipe).as_posix() + "/"
    if set(hashes) != {name for name in files if name.startswith(fab)}:
        raise ValueError("Use exactly the captured Altium fabrication files")
    hashes.update(files)
    hashes[manifest.relative_to(recipe).as_posix()] = file_hash(manifest)
    checksum = root / "manifest.sha256"
    hashes[checksum.relative_to(recipe).as_posix()] = file_hash(checksum)
    return f"{PROVENANCE} Variant {record['variant']}. Origin {record['origin']}.", ""
