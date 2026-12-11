"""Offline consistency checks against a trusted local board.py export receipt."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile


# The same board checker ships next to assembly_catalog in archived rebuilds.
# Never import code from the project being inspected.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from board import check_csv, confirm_parity, copper_layers, findings, inventory, read_artifact, require
finally:
    sys.path.pop(0)


def verify_export(project, manifest):
    root = manifest.parent
    record = json.loads(read_artifact(manifest))
    require(manifest.name == "manifest.json" and project.suffix == ".kicad_pro"
            and record.get("schema") == 1 and record.get("command") == "export"
            and record.get("status") == "pass" and record.get("project") == project.name,
            "Expected a successful native export manifest for this project")
    sources = inventory(project.parent, project=True)
    sch, pcb = (project.with_suffix(suffix) for suffix in (".kicad_sch", ".kicad_pcb"))
    require({project.name, sch.name, pcb.name} <= sources.keys() and sources == record.get("source_sha256"),
            "Native project differs from the exported source. Re-export the saved revision.")
    outputs = inventory(root)
    outputs.pop(manifest.name)
    outputs = {k: v for k, v in outputs.items() if Path(k).name != ".DS_Store"}
    require(outputs == record.get("sha256"), "Native outputs differ from the export manifest")
    # KiCad can write an empty parity list even when it skipped that check.
    confirm_parity(read_artifact(root / "drc.log"))
    commands = record.get("commands", [])
    require(all(c.get("exit_code") == 0 for c in commands), "Native export records a failed command")
    for kind, source, prefix in (("erc", sch, "sch"), ("drc", pcb, "pcb")):
        runs = [c["args"] for c in commands if c["args"][:2] == [prefix, kind]]
        flags = {"--severity-all", "--exit-code-violations"}
        if kind == "drc":
            flags.add("--schematic-parity")
        require(len(runs) == 1 and flags <= set(runs[0]) and runs[0][-1] == source.name,
                f"Missing complete native {kind} command")
        report = json.loads(read_artifact(root / (kind + ".json")))
        counts = findings(report, kind, source.name)
        require(not any(counts.values()) and counts == record.get("checks", {}).get(kind),
                f"Native {kind} findings are nonzero or inconsistent with the manifest")

    require(copper_layers(read_artifact(pcb)) == record.get("copper_layers"),
            "Native copper layers differ from the export manifest")
    require(check_csv(root / "bom.csv", record["bom_fields"]) == record.get("bom_rows"),
            "Native BOM row count differs from the export manifest")
    placement = record.get("placement", {})
    rows = check_csv(root / "placements.csv", ["Ref", "Val", "Package", "PosX", "PosY", "Rot", "Side"])
    require(placement.get("rows") == rows and placement.get("units") == "mm"
            and placement.get("origin") == "KiCad drill/place" and placement.get("bottom_negate_x") is False,
            "Unexpected native placement count or coordinate convention")
    plots = list((root / "gerbers").glob("*.gbr"))
    holes = list((root / "drill").glob("*.drl"))
    require(plots and holes, "Missing native Gerber or drill files")
    with ZipFile(root / "fabrication.zip") as archive:
        require(sorted(archive.namelist()) == sorted(p.name for p in plots + holes)
                and all(archive.read(p.name) == p.read_bytes() for p in plots + holes),
                "Native fabrication archive differs from the plotted files")
    return record
