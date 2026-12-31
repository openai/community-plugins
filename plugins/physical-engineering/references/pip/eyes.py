"""Build Pip's two LED eyes in a fresh directory with KiCad 9.0.2 for macOS."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path
from xml.etree import ElementTree

HERE = Path(__file__).resolve()
PLUGIN = Path(os.environ.get("PE_PLUGIN", HERE.parents[2])).resolve()
LED = "LED_THT:LED_D3.0mm"
RESISTOR = "Resistor_SMD:R_0603_1608Metric"
PADS = "TestPoint:TestPoint_2Pads_Pitch2.54mm_Drill0.8mm"

# Stock symbol, value, footprint, sheet pose and board pose in mm and degrees.
# Board coordinates match STEP, measured right and up from the lower left.
# The LED origin is the cathode. Mirror the pair so both flats face out.
PARTS = {
    "J1": ("Connector_Generic:Conn_01x02", "3.3 V leads", PADS, (142.24, 63.5, 0), (8.73, 7.2, 0)),
    "R1": ("Device:R", "680R", RESISTOR, (99.06, 67.31, 0), (5, 8, 180)),
    "R2": ("Device:R", "680R", RESISTOR, (119.38, 67.31, 0), (15, 8, 0)),
    "D1": ("Device:LED", "Yellow", LED, (99.06, 81.28, 90), (3.73, 5, 0)),
    "D2": ("Device:LED", "Yellow", LED, (119.38, 81.28, 90), (16.27, 5, 180)),
}
# Each net lists all pins, followed by one or more wire paths on the sheet.
SIGNALS = {
    "V3V3": (["R1.1", "R2.1", "J1.1"], [(99.06, 63.5), (119.38, 63.5), (137.16, 63.5)]),
    "RETURN": (
        ["D1.1", "D2.1", "J1.2"],
        [
            (99.06, 85.09),
            (99.06, 90.17),
            (119.38, 90.17),
            (132.08, 90.17),
            (132.08, 66.04),
            (137.16, 66.04),
        ],
        [(119.38, 85.09), (119.38, 90.17)],
    ),
    "LEFT": (["R1.2", "D1.2"], [(99.06, 77.47), (99.06, 71.12)]),
    "RIGHT": (["R2.2", "D2.2"], [(119.38, 77.47), (119.38, 71.12)]),
}


def save_plan(name, plan):
    with Path(name).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(plan, indent=2) + "\n")


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "pip/eyes/" + label))


def symbol(ref):
    name, value, footprint, (x, y, angle), _ = PARTS[ref]
    fields = ""
    if ref != "J1":
        manufacturer, mpn, source = (
            (
                "Kingbright",
                "WP710A10LYD",
                "https://www.kingbrightusa.com/images/catalog/SPEC/WP710A10LYD.pdf",
            )
            if ref.startswith("D")
            else (
                "Yageo",
                "RC0603FR-07680RL",
                "https://www.yageo.com/en/Product/Index/rchip/generalpurpose",
            )
        )
        for key, data in (("Manufacturer", manufacturer), ("MPN", mpn), ("Datasheet", source)):
            fields += f'(property "{key}" "{data}" (at {x} {y} 0) (effects (font (size 1 1)) (hide yes)))\n'
    justify = "right" if angle == 90 else "left"
    # J1 consists of plated holes in the board. There is no connector to buy.
    return f'''(symbol (lib_id "{name}") (at {x} {y} {angle}) (unit 1)
      (in_bom {"no" if ref == "J1" else "yes"}) (on_board yes) (uuid "{uid(ref)}")
      (property "Reference" "{ref}" (at {x + 3.81} {y - 1.27} {angle})
        (effects (font (size 1.27 1.27)) (justify {justify})))
      (property "Value" "{value}" (at {x + 3.81} {y + 1.27} {angle})
        (effects (font (size 1.27 1.27)) (justify {justify})))
      (property "Footprint" "{footprint}" (at {x} {y} 0)
        (effects (font (size 1.27 1.27)) (hide yes)))
      {fields}
      (pin "1" (uuid "{uid(ref + ".1")}")) (pin "2" (uuid "{uid(ref + ".2")}"))
      (instances (project "eyes" (path "/{uid("root")}" (reference "{ref}") (unit 1)))))'''


def sheet():
    # The indicator tutorial already extracts standalone stock symbols from this bundle.
    sys.path.insert(0, str(PLUGIN / "references" / "new-board"))
    from indicator import stock_symbol

    root = Path("symbols")
    root.mkdir()
    libraries = "\n".join(stock_symbol(name) for name in sorted({p[0] for p in PARTS.values()}))
    symbols = "\n".join(symbol(ref) for ref in PARTS)
    (root / "eyes.kicad_pro").write_text("{}\n", encoding="utf-8")
    (root / "eyes.kicad_sch").write_text(
        f'''(kicad_sch
      (version 20250114) (generator "pip") (uuid "{uid("root")}") (paper "A4")
      (title_block (title "Pip | Two LED eyes") (rev "A")
        (comment 1 "Regulated 3.3 V on J1 pin 1. Return on pin 2."))
      (lib_symbols {libraries})
      {symbols}
      (junction (at 119.38 63.5) (diameter 0) (color 0 0 0 0) (uuid "{uid("supply-tap")}"))
      (junction (at 119.38 90.17) (diameter 0) (color 0 0 0 0) (uuid "{uid("return-tap")}"))
      (label "RETURN" (at 99.06 90.17 0)
        (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid "{uid("return-label")}"))
      (sheet_instances (path "/" (page "1"))))\n''',
        encoding="utf-8",
    )
    plan = {
        "connections": [
            {
                "net": name,
                "pins": [pin.split(".") for pin in pins],
                "paths_mm": paths,
                "use_existing_labels": name == "RETURN",
            }
            for name, (pins, *paths) in SIGNALS.items()
        ]
    }
    save_plan("wire.json", plan)


def place(pcb, stock):
    board = pcb.BOARD()
    board.SetCopperLayerCount(2)

    def xy(x, y):
        return pcb.VECTOR2I(pcb.FromMM(100 + x), pcb.FromMM(90 - y))

    board.GetDesignSettings().SetAuxOrigin(xy(0, 0))

    def stroke(layer, width, *points):
        item = pcb.PCB_SHAPE(board)
        item.SetLayer(layer)
        item.SetWidth(pcb.FromMM(width))
        if len(points) == 3:
            item.SetShape(pcb.SHAPE_T_ARC)
            item.SetArcGeometry(*(xy(*p) for p in points))
        else:
            item.SetShape(pcb.SHAPE_T_SEGMENT)
            item.SetStart(xy(*points[0]))
            item.SetEnd(xy(*points[1]))
        board.Add(item)

    # 2 mm corner radius. The middle point of each quarter arc lies on its diagonal.
    d = 2 - 2**0.5
    for points in [
        [(2, 0), (18, 0)],
        [(18, 0), (20 - d, d), (20, 2)],
        [(20, 2), (20, 8)],
        [(20, 8), (20 - d, 10 - d), (18, 10)],
        [(18, 10), (2, 10)],
        [(2, 10), (d, 10 - d), (0, 8)],
        [(0, 8), (0, 2)],
        [(0, 2), (d, d), (2, 0)],
    ]:
        stroke(pcb.Edge_Cuts, 0.05, *points)
    stroke(pcb.F_SilkS, 0.32, (8.5, 3.2), (10, 2.45), (11.5, 3.2))
    for x in (8.73, 11.27):
        stroke(pcb.B_SilkS, 0.18, (x - 0.4, 5.6), (x + 0.4, 5.6))
    stroke(pcb.B_SilkS, 0.18, (8.73, 5.2), (8.73, 6))

    pins = {}
    for net in ElementTree.parse("wired/reports/after.xml").findall("nets/net"):
        info = pcb.NETINFO_ITEM(board, net.attrib["name"])
        board.Add(info)
        for node in net.findall("node"):
            pins[node.attrib["ref"] + "." + node.attrib["pin"]] = info, node

    pads = {}
    for ref, (_, value, footprint, _, (x, y, angle)) in PARTS.items():
        library, name = footprint.split(":")
        part = pcb.FootprintLoad(str(stock / "footprints" / (library + ".pretty")), name)
        if not part:
            raise ValueError(f"Missing stock footprint {footprint}")
        part.SetReference(ref)
        part.Reference().SetVisible(False)
        part.SetValue(value)
        part.SetFPIDAsString(footprint)
        part.SetPath(pcb.KIID_PATH("/" + uid("root") + "/" + uid(ref)))
        part.SetPosition(xy(x, y))
        part.SetOrientationDegrees(angle)
        for pad in part.Pads():
            key = ref + "." + pad.GetNumber()
            info, node = pins[key]
            pad.SetNet(info)
            pad.SetPinType(node.attrib["pintype"])
            pad.SetPinFunction(node.get("pinfunction", ""))
            pads[key] = pad
        board.Add(part)

    # Draw the branched supply nets with pcbnew. The plugin then routes each
    # two-pad LED net separately and checks the change in unrouted connections.
    for layer, a, bends, b in [
        (pcb.F_Cu, "J1.1", [(7.93, 8)], "R1.1"),
        (pcb.F_Cu, "J1.1", [(9.93, 8.4), (13.775, 8.4)], "R2.1"),
        (pcb.B_Cu, "J1.2", [(7.37, 3.3), (5.43, 3.3)], "D1.1"),
        (pcb.B_Cu, "J1.2", [(14.07, 7.2)], "D2.1"),
    ]:
        points = [pads[a].GetPosition(), *(xy(*p) for p in bends), pads[b].GetPosition()]
        for start, end in zip(points, points[1:]):  # noqa: RUF007 - KiCad bundles Python 3.9.
            track = pcb.PCB_TRACK(board)
            track.SetNet(pads[a].GetNet())
            track.SetLayer(layer)
            track.SetWidth(pcb.FromMM(0.25))
            track.SetStart(start)
            track.SetEnd(end)
            board.Add(track)

    root = shutil.copytree("wired/project", "rails")
    if not pcb.SaveBoard(str(Path(root, "eyes.kicad_pcb").resolve()), board, True):
        raise RuntimeError("KiCad could not save the board")
    for net, bend in [("LEFT", (6.27, 5.905)), ("RIGHT", (13.73, 5.905))]:
        a, b = SIGNALS[net][0]
        path = [pads[a].GetPosition(), xy(*bend), pads[b].GetPosition()]
        plan = {
            "net": "/" + net,
            "pins": [a.split("."), b.split(".")],
            "layer": "F.Cu",
            "width_mm": 0.25,
            "path_mm": [[pcb.ToMM(p.x), pcb.ToMM(p.y)] for p in path],
        }
        save_plan(net + ".json", plan)


def build(out):
    cli = Path(os.environ["PE_KICAD_CLI"]).resolve(strict=True)
    native = Path(os.environ["PE_KICAD_PYTHON"]).absolute()
    stock = cli.parents[1] / "SharedSupport"
    out.mkdir(parents=True)
    settings = out / "settings"
    config = settings / "9.0"
    config.mkdir(parents=True)
    for table in ("sym-lib-table", "fp-lib-table"):
        shutil.copyfile(stock / "template" / table, config / table)
    env = dict(
        os.environ,
        PE_KICAD_CLI=str(cli),
        PE_PLUGIN=str(PLUGIN),
        KICAD_CONFIG_HOME=str(settings),
        KICAD9_SYMBOL_DIR=str(stock / "symbols"),
        KICAD9_FOOTPRINT_DIR=str(stock / "footprints"),
        KICAD9_3DMODEL_DIR=str(stock / "3dmodels"),
    )

    def run(*args):
        subprocess.run(args, cwd=out, env=env, check=True)

    circuit = PLUGIN / "scripts" / "circuit.py"
    run(native, "-I", "-B", HERE, "--stage", "sheet")
    run(
        sys.executable,
        "-B",
        circuit,
        "wire",
        "symbols/eyes.kicad_pro",
        "wire.json",
        "wired",
        "--kicad",
        cli,
    )
    run(native, "-I", "-B", HERE, "--stage", "place")
    for net, source in [("LEFT", "rails"), ("RIGHT", "left/project")]:
        run(
            sys.executable,
            "-B",
            circuit,
            "route",
            source + "/eyes.kicad_pro",
            net + ".json",
            net.lower(),
            "--kicad",
            cli,
        )
    shutil.copytree(out / "right/project", out / "project")
    run(
        sys.executable,
        "-B",
        PLUGIN / "scripts" / "board.py",
        "export",
        "project/eyes.kicad_pro",
        "release",
        "--step",
        "--kicad",
        cli,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, nargs="?", help="new output directory")
    parser.add_argument("--stage", choices=["sheet", "place"], help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.stage:
        if args.out:
            parser.error("Supply only the new output directory")
        import pcbnew

        if pcbnew.GetBuildVersion() != "9.0.2":
            parser.error("Use the KiCad 9.0.2 bundled Python")
        if args.stage == "sheet":
            sheet()
        else:
            place(pcbnew, Path(os.environ["PE_KICAD_CLI"]).parents[1] / "SharedSupport")
    elif args.out:
        for key in ("PE_KICAD_CLI", "PE_KICAD_PYTHON"):
            if not os.environ.get(key):
                parser.error(f"Set {key} to the executable in the macOS KiCad 9.0.2 bundle")
        try:
            build(args.out.expanduser().absolute())
        except (OSError, subprocess.CalledProcessError) as exc:
            parser.error(str(exc))
    else:
        parser.error("Supply a new output directory")
