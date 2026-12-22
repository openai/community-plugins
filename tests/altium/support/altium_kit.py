"""Build a standalone Windows test kit. Optionally include an independent KiCad indicator study."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PLUGIN = "plugins/altium"
MARKET = ".agents/plugins/marketplace.json"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / PLUGIN / "scripts"))
import altium_design
from altium_nets import inventory


def encoded(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def plugin_files():
    catalog = json.loads((ROOT / MARKET).read_text(encoding="utf-8"))
    entry, = (p for p in catalog["plugins"] if p["name"] == "altium")
    if entry["source"] != {"source": "local", "path": "./" + PLUGIN}:
        raise ValueError("Expected the local Altium marketplace entry")
    # The guide moves from tests/altium/support/altium to the ZIP root.
    guide = (HERE / "altium/START-HERE.md").read_bytes().replace(b"](../../../../plugins/", b"](plugins/")
    files = {MARKET: encoded({"name": "altium-preview",
                              "interface": {"displayName": "Altium Preview"},
                              "plugins": [entry]}),
             "START-HERE.md": guide,
             "check_kit.py": (HERE / "altium/check_kit.py").read_bytes()}
    names = subprocess.check_output(
        ["git", "ls-files", "-z", "--", PLUGIN], cwd=ROOT)
    for name in names.decode().split("\0"):
        if name:
            path = ROOT / name
            if path.resolve() != path or not path.is_file():
                raise ValueError(f"Expected a regular plugin file: {name}")
            files[name] = path.read_bytes()
    if PLUGIN + "/.codex-plugin/plugin.json" not in files:
        raise ValueError("Build from a Git checkout with the Altium package tracked")
    return files


def kicad_files(study, expected):
    # Only the optional control build needs the repository's independent checker.
    # Neither Physical Engineering nor KiCad is included in the extracted kit.
    sys.path.insert(0, str(ROOT / "plugins/physical-engineering/scripts"))
    try:
        from assembly_catalog.native_release import verify_export
    finally:
        sys.path.pop(0)

    project = study / "routed-RETURN/project"
    release = study / "release"
    record = verify_export(project / "indicator.kicad_pro", release / "manifest.json")
    if record["kicad_version"] != "9.0.2" or record["bom_rows"] != 3 or record["placement"]["rows"] != 3:
        raise ValueError("Use the completed stock KiCad 9.0.2 indicator walkthrough")
    # Check memberships here. The XML contains host paths, so leave it out of the ZIP.
    reports = study / "wired/reports"
    wired = json.loads((reports / "manifest.json").read_text(encoding="utf-8"))
    if wired.get("schematic_after_sha256") != record["source_sha256"]["indicator.kicad_sch"]:
        raise ValueError("The routed schematic differs from the wired reference")
    nets, _ = inventory(reports / "after.xml")
    if nets != expected:
        raise ValueError("KiCad netlist differs from the six reference pins")
    files = {}
    for suffix in ("pro", "sch", "pcb"):
        name = "indicator.kicad_" + suffix
        files["control/kicad/" + name] = (project / name).read_bytes()
    for name in ("bom.csv", "placements.csv", "board.step"):
        files["control/" + name] = (release / name).read_bytes()
    return files


def control_files(study):
    """Check both import sources against the reference, independently of the wiring plan."""
    example = ROOT / PLUGIN / "references/altium-indicator"
    pins, info = inventory(example / "expected.csv")
    if info["pins"] != 6 or set(pins) != {"VCC", "LED_A", "RETURN"}:
        raise ValueError("Expected the six-pin indicator reference")
    expected = {"/" + name: members for name, members in pins.items()}
    table = "Net,Designator,Pin\n" + "".join(
        f"{net},{ref},{pin}\n" for net in sorted(expected) for ref, pin in sorted(expected[net]))
    route = {"net": "/LED_A", "pins": [["R1", "2"], ["D1", "2"]], "layer": "Top Layer", "width_mm": 0.35}
    files = {"control/expected.csv": table.encode(), "control/route.json": encoded(route)}
    if study is not None:
        files.update(kicad_files(study, expected))
    with TemporaryDirectory() as tmp:
        for mode in ("placed", "routed"):
            out = Path(tmp) / mode
            layout = example / "layout.json" if mode == "routed" else None
            altium_design.build(example / "parts.json", example / "wire.json", out, layout)
            actual, _ = inventory(out / "expected.csv")
            if {"/" + name: pins for name, pins in actual.items()} != expected:
                raise ValueError(f"{mode} import differs from the six reference pins")
            for path in out.iterdir():
                files[f"import/{mode}/{path.name}"] = path.read_bytes()
    return files


def build(study, output):
    if output.suffix.lower() != ".zip" or output.exists() or output.is_symlink():
        raise ValueError("Choose a fresh .zip path")
    files = plugin_files() | control_files(study)
    for name, data in files.items():
        if re.search(rb"/(?:Users|home|private/var)/|[A-Z]:[\\/]Users[\\/]", data, re.I):
            raise ValueError(f"Check for machine-specific paths in {name}")
    with ZipFile(output, "x") as archive:
        for name, data in sorted(files.items()):
            info = ZipInfo(name)  # Fixed timestamp, platform and permissions for repeatable archives.
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)
    return {"files": len(files), "sha256": sha256(output.read_bytes()).hexdigest()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", nargs="?", type=Path, help="Optional KiCad indicator-study including release/")
    parser.add_argument("output", type=Path, help="New local ZIP file")
    args = parser.parse_args()
    try:
        print(json.dumps(build(args.study, args.output), indent=2))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
