"""Editable 3.3 V indicator example for the KiCad 9.0.2 macOS bundle."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import uuid
from xml.etree import ElementTree

import pcbnew as pcb


WIDTH_MM, HEIGHT_MM = 24, 14
# Reference, stock symbol, value, stock footprint, sheet pose, board pose.
# Poses are (x mm, y mm, counterclockwise degrees).
PARTS = [
    ("J1", "Connector_Generic:Conn_01x02", "3V3 input",
     "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical", (142.24, 63.5, 0), (103, 84, 0)),
    ("R1", "Device:R", "680R", "Resistor_SMD:R_1206_3216Metric", (99.06, 67.31, 0), (110, 84, 0)),
    ("D1", "Device:LED", "RED", "LED_SMD:LED_1206_3216Metric", (99.06, 81.28, 90), (118, 84, 180)),
]
# Each path starts and ends at the actual schematic pin anchors.
SIGNALS = [
    ("VCC", ("J1", "1"), ("R1", "1"), [(99.06, 63.5), (137.16, 63.5)]),
    ("LED_A", ("R1", "2"), ("D1", "2"), [(99.06, 71.12), (99.06, 77.47)]),
    ("RETURN", ("D1", "1"), ("J1", "2"),
     [(99.06, 85.09), (99.06, 88.9), (125.73, 88.9), (125.73, 66.04), (137.16, 66.04)]),
]
STOCK = Path(os.environ["PE_KICAD_CLI"]).resolve().parents[1] / "SharedSupport"


def uid(label):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "indicator/" + label))


def save_plan(name, plan):
    Path(name).write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")


def stock_symbol(identifier):
    """Embed one standalone definition from the trusted, tab-indented KiCad 9 library."""
    library, name = identifier.split(":")
    text = (STOCK / "symbols" / (library + ".kicad_sym")).read_text(encoding="utf-8")
    header = '(symbol "' + name + '"'
    matches = list(re.finditer(r"(?m)^\t" + re.escape(header) + r"$", text))
    if len(matches) != 1:
        raise ValueError(f"Expected one stock KiCad 9 symbol named {identifier}")
    # Balance the record while skipping quoted strings, including escaped quotes.
    content = text[matches[0].end():]
    depth = 1
    for token in re.finditer(r'"(?:\\.|[^"\\])*"|[()"]', content):
        if token[0] == '"':
            break
        depth += (token[0] == "(") - (token[0] == ")")
        if depth == 0:
            record = content[:token.end()]
            if "(extends " in record:
                raise ValueError("This example needs standalone symbols")
            return "(symbol " + json.dumps(identifier) + record
    raise ValueError(f"Incomplete definition for {identifier}")


def symbol(ref, name, value, footprint, pose, _board):
    x, y, angle = pose
    return f'''(symbol (lib_id {json.dumps(name)}) (at {x} {y} {angle}) (unit 1)
      (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{uid(ref)}")
      (property "Reference" {json.dumps(ref)} (at {x+3.81} {y-1.27} 0)
        (effects (font (size 1.27 1.27)) (justify left)))
      (property "Value" {json.dumps(value)} (at {x+3.81} {y+1.27} 0)
        (effects (font (size 1.27 1.27)) (justify left)))
      (property "Footprint" {json.dumps(footprint)} (at {x} {y} 0)
        (effects (font (size 1.27 1.27)) (hide yes)))
      (pin "1" (uuid "{uid(ref+'1')}")) (pin "2" (uuid "{uid(ref+'2')}"))
      (instances (project "indicator" (path "/{uid('root')}"
        (reference {json.dumps(ref)}) (unit 1)))))'''


def sheet():
    root = Path("symbols")
    root.mkdir()
    libraries = "\n".join(stock_symbol(name) for name in sorted({part[1] for part in PARTS}))
    symbols = "\n".join(symbol(*part) for part in PARTS)
    (root / "indicator.kicad_pro").write_text("{}\n", encoding="utf-8")
    (root / "indicator.kicad_sch").write_text(f'''(kicad_sch
      (version 20250114) (generator "indicator") (uuid "{uid('root')}") (paper "A4")
      (title_block (title "3.3 V rail indicator") (rev "A"))
      (lib_symbols {libraries})
      {symbols}
      (sheet_instances (path "/" (page "1"))))\n''', encoding="utf-8")
    save_plan("wire.json", {"connections": [
        dict(net=name, pins=[a, b], paths_mm=[points]) for name, a, b, points in SIGNALS
    ]})


def xy(x, y):
    return pcb.VECTOR2I(pcb.FromMM(x), pcb.FromMM(y))


def place():
    root = Path("placed")
    shutil.copytree("wired/project", root)
    board = pcb.BOARD()
    board.SetCopperLayerCount(2)
    board.GetDesignSettings().SetAuxOrigin(xy(100, 80 + HEIGHT_MM))
    edge = pcb.PCB_SHAPE(board)
    edge.SetShape(pcb.SHAPE_T_RECT)
    edge.SetLayer(pcb.Edge_Cuts)
    edge.SetStart(xy(100, 80))
    edge.SetEnd(xy(100 + WIDTH_MM, 80 + HEIGHT_MM))
    edge.SetWidth(pcb.FromMM(.05))
    board.Add(edge)
    for label, y in [("+", 84), ("-", 86.54)]:
        mark = pcb.PCB_TEXT(board)
        mark.SetLayer(pcb.F_SilkS)
        mark.SetText(label)
        mark.SetPosition(xy(105.5, y))
        mark.SetTextSize(xy(1, 1))
        mark.SetTextThickness(pcb.FromMM(.16))
        board.Add(mark)

    # Use the netlist exported by KiCad after wiring, including actual pin types.
    pins = {}
    for net in ElementTree.parse("wired/reports/after.xml").findall("nets/net"):
        info = pcb.NETINFO_ITEM(board, net.attrib["name"])
        board.Add(info)
        for node in net.findall("node"):
            pins[node.attrib["ref"], node.attrib["pin"]] = info, node

    centers = {}
    for ref, _, value, footprint, _, (x, y, angle) in PARTS:
        library, name = footprint.split(":")
        part = pcb.FootprintLoad(str(STOCK / "footprints" / (library + ".pretty")), name)
        if not part:
            raise ValueError(f"Missing stock footprint {footprint}")
        part.SetReference(ref)
        part.SetValue(value)
        part.SetFPIDAsString(footprint)
        part.SetPath(pcb.KIID_PATH("/" + uid("root") + "/" + uid(ref)))
        part.SetPosition(xy(x, y))
        part.SetOrientationDegrees(angle)
        for pad in part.Pads():
            key = ref, pad.GetNumber()
            info, node = pins[key]
            pad.SetNet(info)
            pad.SetPinType(node.attrib["pintype"])
            pad.SetPinFunction(node.get("pinfunction", ""))
            pos = pad.GetPosition()
            centers[key] = [pcb.ToMM(pos.x), pcb.ToMM(pos.y)]
        board.Add(part)
    if not pcb.SaveBoard(str((root / "indicator.kicad_pcb").resolve()), board, True):
        raise RuntimeError("KiCad could not save the placed board")

    for name, a, b, _ in SIGNALS:
        start, end = centers[a], centers[b]
        bends = []
        if name == "RETURN":
            # Take the cathode below both packages and back to header pin 2.
            # Remove binary rounding noise before the routing grid check.
            bend_x = round(end[0] + 89 - end[1], 4)
            bends = [[start[0], 88], [start[0] - 1, 89], [bend_x, 89]]
        save_plan(name + ".json", dict(net="/" + name, pins=[a, b], layer="F.Cu",
                                       width_mm=.35, path_mm=[start, *bends, end]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("sheet", "place"))
    args = parser.parse_args()
    if pcb.GetBuildVersion() != "9.0.2":
        parser.error("Use the KiCad 9.0.2 bundled Python for this example")
    {"sheet": sheet, "place": place}[args.stage]()
