"""Build Pip's flight controller in a new folder with the plugin and KiCad 9.0.2."""

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from design import NAME, PARTS
from sheet import PINS, draw

HERE = Path(__file__).resolve().parent


def gyro(path):
    """Nominal package plan, 1 mm tall, with a recessed pin-one mark."""
    import build123d as b

    path.parent.mkdir()
    body = b.Pos(0, 0, 0.5) * b.Box(3, 2.5, 1.0)
    mark = b.Pos(-1.05, 0.85, 1) * b.Cylinder(0.16, 0.12)
    case = body - mark
    case.color = b.Color("#202536")
    if not case.is_valid or not b.export_step(case, path):
        raise ValueError("Could not export ICM envelope")


def connections(path):
    """Check the exported nets, pin names and explicit no-connect markers, including unused I/O."""
    expected = {
        (ref, str(pin)): (name, part["nets"].get(pin))
        for ref, part in PARTS.items()
        for pin, name in enumerate(PINS[part["kind"]], 1)
    }
    actual = {}
    for group in ET.parse(path).findall("nets/net"):
        net = group.attrib["name"]
        nodes = group.findall("node")
        unused = net.startswith("unconnected-")
        if not nodes or (unused and len(nodes) != 1) or not (unused or net.startswith("/")):
            raise ValueError(f"Unexpected net {net}")
        for node in nodes:
            key = node.attrib["ref"], node.attrib["pin"]
            marked = "no_connect" in node.attrib["pintype"].split("+")
            if key in actual or marked != unused:
                raise ValueError(f"Duplicate pin or unexpected no-connect {key} {net}")
            actual[key] = node.get("pinfunction", "~"), None if unused else net[1:]
    if expected != actual:
        differences = set(expected.items()) ^ set(actual.items())
        raise ValueError(f"Wrong pin map {sorted(differences, key=str)}")


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def check_export(out):
    release = out / "release"
    record = json.loads((release / "manifest.json").read_text())
    if record.get("status") != "pass" or record["copper_layers"] != [
        "F.Cu",
        "In1.Cu",
        "In2.Cu",
        "B.Cu",
    ]:
        raise ValueError("Expected clean four-layer KiCad release")
    fitted = {r: p for r, p in PARTS.items() if p["mpn"]}
    for file, key in [("bom.csv", "Reference"), ("placements.csv", "Ref")]:
        rows = read_csv(release / file)
        if len(rows) != len(fitted) or {r[key] for r in rows} != set(fitted):
            raise ValueError("Fitted reference mismatch in " + file)
        for row in rows:
            p = fitted[row[key]]
            x, y, a = p["position"]
            if key == "Reference":
                if [row[k] for k in ("Value", "Footprint", "Manufacturer", "MPN", "Datasheet")] != [
                    p[k] for k in ("value", "footprint", "maker", "mpn", "source")
                ]:
                    raise ValueError(f"Wrong fitted data {row}")
            elif (
                row["Side"] != "top"
                or row["Package"] != p["footprint"].split(":")[1]
                or not math.isclose(float(row["PosX"]), x, abs_tol=1e-5)
                or not math.isclose(float(row["PosY"]), -y, abs_tol=1e-5)
                or (float(row["Rot"]) - a) % 360
            ):
                raise ValueError(f"Wrong placement {row}")

    def digest(name):
        return hashlib.sha256((out / name).read_bytes()).hexdigest()

    for folder, key, names in [
        ("project", "source_sha256", [NAME + ".kicad_sch", NAME + ".kicad_pcb"]),
        ("release", "sha256", ["board.step", "bom.csv", "placements.csv", "fabrication.zip"]),
    ]:
        for name in names:
            if digest(Path(folder) / name) != record[key][name]:
                raise ValueError(f"KiCad release does not match {name}")
    # The assembly builder identifies each individual package again by position.
    import build123d as b

    models = Counter(p["footprint"].split(":")[1].replace(".", "_") for p in fitted.values())
    models[NAME + "_PCB"] = 1
    if Counter(shape.label for shape in b.import_step(release / "board.step").children) != models:
        raise ValueError("STEP package inventory differs from BOM")
    report = dict(
        origin="KiCad drill/place center. Top view, +X right, +Y nose, millimeters.",
        sha256={
            name: digest(name)
            for name in [
                "netlist.xml",
                "release/manifest.json",
                "schematic.pdf",
                "trace.html",
                "layout.json",
            ]
        },
        **json.loads((out / "layout.json").read_text()),
    )
    (out / "interface.json").write_text(json.dumps(report, indent=2) + "\n")


def build(out):
    cli = Path(os.environ["PE_KICAD_CLI"]).resolve(strict=True)
    native = Path(os.environ["PE_KICAD_PYTHON"]).absolute()
    plugin = Path(os.environ["PE_PLUGIN"]).resolve(strict=True)
    stock = cli.parents[1] / "SharedSupport"
    out.mkdir(parents=True)
    project = out / "project"
    project.mkdir()
    cfg = out / "settings" / "9.0"
    cfg.mkdir(parents=True)
    for name in ("sym-lib-table", "fp-lib-table"):
        shutil.copyfile(stock / "template" / name, cfg / name)
    env = dict(
        os.environ,
        PE_KICAD_CLI=str(cli),
        KICAD_CONFIG_HOME=str(cfg.parent),
        KICAD9_SYMBOL_DIR=str(stock / "symbols"),
        KICAD9_FOOTPRINT_DIR=str(stock / "footprints"),
        KICAD9_3DMODEL_DIR=str(stock / "3dmodels"),
    )

    def run(*args):
        subprocess.run(args, env=env, cwd=out, check=True)

    draw(project)
    gyro(project / "models/ICM-42688-P.step")
    sheet = f"project/{NAME}.kicad_sch"
    run(cli, "sch", "export", "netlist", "--format", "kicadxml", "-o", "netlist.xml", sheet)
    # KiCad expands both the source sheet and its local symbol library to host paths.
    netlist = out / "netlist.xml"
    xml = ET.parse(netlist)
    for node in [xml.find("design/source"), *xml.findall("libraries/library/uri")]:
        node.text = Path(node.text).resolve().relative_to(out.resolve()).as_posix()
    xml.write(netlist, encoding="utf-8", xml_declaration=True)
    connections(netlist)
    run(cli, "sch", "export", "pdf", "-o", "schematic.pdf", sheet)
    run(native, "-I", "-B", HERE / "layout.py")
    run(
        sys.executable,
        "-B",
        plugin / "scripts/board.py",
        "export",
        f"project/{NAME}.kicad_pro",
        "release",
        "--step",
        "--kicad",
        cli,
    )
    run(native, "-I", "-B", HERE.parent / "trace.py", out)
    check_export(out)
    print(f"Open {project / (NAME + '.kicad_pro')} and inspect {out / 'interface.json'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new destination")
    args = parser.parse_args()
    try:
        build(args.out.expanduser().absolute())
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
