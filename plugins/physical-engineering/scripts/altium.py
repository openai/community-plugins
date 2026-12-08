"""Inspect a local Altium project, capture supplied exports, or recheck a snapshot offline."""

import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from assembly_catalog.altium_release import capture, project_files, verify
from assembly_catalog.procurement import file_hash


def parser():
    cli = argparse.ArgumentParser(description=__doc__, epilog=(
        "In the full plugin, use altium_design.py for schematics and PCB imports, "
        "altium_layout.py for staged edits and altium_release.py to verify and package outputs. "
        "See references/altium.md for native Designer MCP, Output Job settings and review. "
        "No command here runs an electrical check, opens Designer or sends files."))
    sub = cli.add_subparsers(dest="action", required=True)
    inspect = sub.add_parser("inspect", help="List project documents and selected dependencies")
    save = sub.add_parser("capture", help="Copy one saved revision and normalize its exported tables")
    for cmd in (inspect, save):
        cmd.add_argument("project", type=Path, help="Local single-board .PrjPcb")
        cmd.add_argument("--include", action="append", default=[], metavar="FILE",
                         help="Additional file relative to the project, e.g. a local library. Repeat as needed.")
    save.add_argument("output", type=Path, help="Fresh snapshot directory outside the project")
    save.add_argument("--bom", required=True, type=Path, help="Altium BOM CSV")
    save.add_argument("--placements", required=True, type=Path, help="Altium pick and place CSV")
    save.add_argument("--units", choices=("mm", "mil"), help="Declare placement units if omitted by the export")
    save.add_argument("--revision", required=True, help="Saved design revision")
    save.add_argument("--variant", required=True, help="Actual build variant, e.g. Base")
    save.add_argument("--origin", required=True, help="Placement origin, axes and rotation convention")
    save.add_argument("--designer-version", required=True, help="Designer version that generated the files")
    save.add_argument("--step", type=Path, help="Populated board STEP for a separate mechanical fit check")
    save.add_argument("--fabrication", type=Path, help="Folder of fabrication outputs or a ZIP, preserved as supplied")
    for kind in ("erc", "drc"):
        save.add_argument("--" + kind, type=Path, help="Archive the native report for human review")
    check = sub.add_parser("verify", help="Rehash the snapshot and reproduce its normalized tables")
    check.add_argument("manifest", type=Path)
    check.add_argument("--project", type=Path, help="Also compare the original project and selected dependencies")
    check.add_argument("--expect-sha256", help="Compare against a separately retained manifest digest")
    nets = sub.add_parser("compare-nets", help="Compare every listed schematic pin against an independent table")
    nets.add_argument("expected", type=Path, help="Pin CSV, Protel v1 .net or KiCad XML netlist")
    nets.add_argument("observed", type=Path, help="Designer Protel v1 .net or compiled Net,Designator,Pin CSV")
    nets.add_argument("--rename", action="append", default=[], metavar="OLD=NEW",
                      help="Explicit expected-to-observed net name mapping. Repeat for each renamed net.")
    return cli


def main():
    args = parser().parse_args()
    try:
        if args.action == "compare-nets":
            from assembly_catalog.altium_nets import compare
            result = compare(args.expected, args.observed, args.rename)
            print(json.dumps(result, indent=2))
            return 0 if result["status"] == "match" else 1
        if args.action == "inspect":
            files = project_files(args.project, args.include)
            result = {"status": "document inventory only", "native_checks": "not run",
                      "sha256": {name: file_hash(path) for name, path in files.items()}}
        else:
            if args.action == "capture":
                record = capture(args)
                manifest = args.output / "manifest.json"
            else:
                manifest = args.manifest
                record = verify(manifest, args.project, args.expect_sha256)
            result = {"status": "snapshot consistent", "manifest": str(manifest),
                      "manifest_sha256": file_hash(manifest),
                      "compared_project": str(args.project) if args.project else None,
                      "native_checks": "not run", "review": record["provenance"],
                      "files": sorted(record["sha256"]),
                      **{key: record[key] for key in ("revision", "variant", "origin", "components")}}
        print(json.dumps(result, indent=2))
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
