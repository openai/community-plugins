"""Build editable EAGLE XML sources for Designer import or check an edited schematic's pin delta."""

import argparse
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import tempfile
from xml.etree import ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from altium_copper import route_board
    from assembly_catalog.altium_nets import inventory
    from circuit import compare, coordinate, point, require, unique_keys, wiring
finally:
    sys.path.pop(0)


def load(path):
    require(path.is_file() and not path.is_symlink(), "Choose regular source files")
    raw = path.read_bytes()
    return json.loads(raw.decode("utf-8-sig"), parse_float=Decimal, object_pairs_hook=unique_keys), raw


def pair(values):
    return tuple(map(Decimal, point(values)))


def add(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {key: coordinate(v) if isinstance(v, Decimal) else str(v)
                                        for key, v in attrs.items()})


def line(parent, a, b, layer, width="0.1524"):
    add(parent, "wire", x1=a[0], y1=a[1], x2=b[0], y2=b[1], layer=layer, width=width)


def rectangle(parent, w, h, layer, width):
    corners = [(0, 0), (w, 0), (w, h), (0, h), (0, 0)]
    for a, b in zip(corners, corners[1:]):
        line(parent, a, b, layer, width)


def document(kind):
    root = ET.Element("eagle", version="7.7.0")
    drawing = add(root, "drawing")
    layers = add(drawing, "layers")
    for number, name in ((1, "Top"), (16, "Bottom"), (17, "Pads"), (18, "Vias"), (19, "Unrouted"),
                         (20, "Dimension"), (21, "tPlace"), (25, "tNames"), (27, "tValues"),
                         (29, "tStop"), (30, "bStop"), (31, "tCream"), (44, "Drills"),
                         (91, "Nets"), (93, "Pins"), (94, "Symbols"), (95, "Names"), (96, "Values")):
        add(layers, "layer", number=number, name=name, color=2 if number == 91 else 4, fill=1)
    return root, add(drawing, kind)


def identifier(name):
    require(isinstance(name, str) and re.fullmatch(r"[A-Z0-9_][A-Z0-9_.-]{0,63}", name),
            f"Expected a simple uppercase identifier, got {name!r}")


def package_shapes(packages, definitions):
    """One electrical pad per pin. Keep the actual package origin for board placement."""
    shapes = {}
    require(isinstance(definitions, dict) and definitions, "Supply named packages")
    for name, pads in definitions.items():
        identifier(name)
        require(isinstance(pads, dict) and pads, f"Missing pads for {name}")
        package = add(packages, "package", name=name)
        shapes[name] = {}
        for number, pad in pads.items():
            identifier(number)
            require(isinstance(pad, dict) and set(pad) - {"drill_mm", "shape", "roundness"} == {"at_mm", "size_mm"},
                    f"Expected pad position and dimensions for {name}.{number}")
            x, y = pair(pad["at_mm"])
            dx, dy = pair(pad["size_mm"])
            require(min(dx, dy) > 0, "Pad dimensions must be positive")
            if "drill_mm" in pad:
                require("roundness" not in pad, "Roundness applies to SMDs only")
                drill = Decimal(coordinate(pad["drill_mm"]))
                shape = pad.get("shape", "round")
                require(dx == dy and 0 < drill < dx and shape in ("round", "square"), "Invalid plated pad")
                add(package, "pad", name=number, x=x, y=y, diameter=dx, drill=drill, shape=shape)
            else:
                require("shape" not in pad, "Use rectangular top SMD pads")
                land = add(package, "smd", name=number, x=x, y=y, dx=dx, dy=dy, layer=1)
                if "roundness" in pad:
                    percent = pad["roundness"]
                    require(type(percent) is int and 0 <= percent <= 100, "Use integer roundness from 0 to 100")
                    if percent:
                        land.set("roundness", str(percent))
            shapes[name][number] = (x, y, dx, dy)
        top = max(y + dy / 2 for _, y, _, dy in shapes[name].values())
        add(package, "text", x=0, y=top + Decimal(".35"), size="1.1", layer=25, align="bottom-center").text = ">NAME"
    return shapes


def place(ref, part, pads, board, boxes, elements):
    x, y = pair(part["at_mm"])
    angle = part["rotation"]
    require(type(angle) is int and angle in (0, 90, 180, 270), "Use a quarter-turn rotation in degrees")
    for number, (u, v, dx, dy) in pads.items():
        for _ in range(angle // 90):
            u, v, dx, dy = -v, u, dy, dx
        left, bottom, right, top = x + u - dx / 2, y + v - dy / 2, x + u + dx / 2, y + v + dy / 2
        require(0 < left and right < board[0] and 0 < bottom and top < board[1],
                f"{ref}.{number} touches or exceeds the board boundary")
        for a, b, c, d, other in boxes:
            require(right < a or left > c or top < b or bottom > d,
                    f"{ref}.{number} overlaps the pad envelope of {other}")
        boxes.append((left, bottom, right, top, f"{ref}.{number}"))
    add(elements, "element", name=ref, library="PE", package=part["package"], value=part["value"],
        x=x, y=y, rot=f"R{angle}")


def symbol(ref, part, symbols, devices, instances, parts, anchors):
    # Input wire/symbol coordinates use the KiCad sheet convention. EAGLE Y points up.
    left, top = pair(part["symbol_mm"][:2])
    right, bottom = pair(part["symbol_mm"][2:])
    w, h = right - left, bottom - top
    require(0 < left < right < 297 and 0 < top < bottom < 210, f"Check A4 bounds for {ref}")
    name = "PE_" + ref
    graphic = add(symbols, "symbol", name=name)
    rectangle(graphic, w, -h, 94, "0.254")
    add(graphic, "text", x=w + 1, y=0, size="1.27", layer=95).text = ">NAME"
    add(graphic, "text", x=w + 1, y="-1.905", size="1.27", layer=96).text = ">VALUE"
    device = add(devices, "deviceset", name=name, prefix=re.match(r"[A-Z]+", ref)[0], uservalue="yes")
    add(add(device, "gates"), "gate", name="G$1", symbol=name, x=0, y=0)
    model = add(add(device, "devices"), "device", name="", package=part["package"])
    links = add(model, "connects")
    length = Decimal("2.54")
    for number, pin in part["pins"].items():
        require(isinstance(pin, list) and len(pin) == 3, "Use [side, offset_mm, direction] for each pin")
        side, offset, direction = pin
        offset = Decimal(coordinate(offset))
        locations = {"left": (-length, -offset, 0, h), "right": (w + length, -offset, 180, h),
                     "top": (offset, length, 270, w), "bottom": (offset, -h - length, 90, w)}
        require(side in locations and direction in ("in", "out", "io", "oc", "pwr", "pas", "hiz"),
                f"Check side and electrical direction on {ref}.{number}")
        x, y, rotation, limit = locations[side]
        anchor = left + x, top - y
        require(0 < offset < limit and anchor not in anchors, f"Invalid or shared pin anchor on {ref}.{number}")
        anchors[anchor] = ref, number
        add(graphic, "pin", name=number, x=x, y=y, rot=f"R{rotation}", visible="pad", length="short",
            direction=direction)
        add(links, "connect", gate="G$1", pin=number, pad=number)
    add(add(model, "technologies"), "technology", name="")
    add(parts, "part", name=ref, library="PE", deviceset=name, device="", value=part["value"])
    add(instances, "instance", part=ref, gate="G$1", x=left, y=210 - top)


def connect(plan, expected, anchors, nets, signals):
    used, edges = set(), []
    for item in plan["connections"]:
        name = item["net"]
        require(name.upper() == name and not item.get("use_existing_labels"),
                "Use uppercase net names and new labels on a new sheet")
        net = add(nets, "net", name=name)
        signal = add(signals, "signal", name=name)
        actual = set()
        for path in item["paths_mm"]:
            points = list(map(pair, path))
            seg = add(net, "segment")
            contacts = [p for p in points if p in anchors]
            require(contacts and all(p in (points[0], points[-1]) for p in contacts),
                    f"Use pin endpoints or separate labeled stubs for {name}")
            for p in contacts:
                ref, number = anchors[p]
                require(p not in used, f"Pin used twice at {p}")
                used.add(p)
                actual.add((ref, number))
                add(seg, "pinref", part=ref, gate="G$1", pin=number)
                add(signal, "contactref", element=ref, pad=number)
            for i, ((x, y), (u, v)) in enumerate(zip(points, points[1:])):
                a, b, c, d = min(x, u), min(y, v), max(x, u), max(y, v)
                require(0 <= a <= c <= 297 and 0 <= b <= d <= 210 and (a == c or b == d),
                        f"Draw orthogonal wires within the A4 sheet for {name}")
                require(all(p in ((x, y), (u, v)) or not (a <= p[0] <= c and b <= p[1] <= d)
                            for p in anchors), f"Wire crosses an unlisted pin on {name}")
                for j, (l, t, r, bot) in enumerate(edges):
                    overlap = max(a, l) <= min(c, r) and max(b, t) <= min(d, bot)
                    turn = i and j == len(edges) - 1 and (a == c) != (l == r)
                    require(not overlap or turn, f"Crossing or overlapping wires on {name}. Use labeled stubs.")
                edges.append((a, b, c, d))
                line(seg, (x, 210 - y), (u, 210 - v), 91)
            x, y = next((p for p in points if p not in anchors), points[0])
            add(seg, "label", x=x, y=210 - y, size="1.27", layer=95)
        require(actual == expected["/" + name], f"Wire endpoints do not match the specified pins on {name}")
    require(used == set(anchors), "All pins must be connected in this flat design")


def render(spec, plan):
    expected, _ = wiring(plan)
    require(isinstance(spec, dict) and set(spec) == {"board_mm", "packages", "components"},
            "Supply board_mm, packages and components")
    size = pair(spec["board_mm"])
    require(0 < min(size) and max(size) <= 1000, "Use a board from 0 to 1000 mm on each axis")
    sch, schematic = document("schematic")
    pcb, board = document("board")
    rectangle(add(board, "plain"), *size, 20, "0")
    lib = add(add(schematic, "libraries"), "library", name="PE")
    packages = add(lib, "packages")
    shapes = package_shapes(packages, spec["packages"])
    add(add(board, "libraries"), "library", name="PE").append(packages)
    symbols, devices = add(lib, "symbols"), add(lib, "devicesets")
    for doc in (schematic, board):
        add(add(doc, "classes"), "class", number=0, name="default")
    add(add(board, "designrules", name="two-layer"), "param", name="layerSetup", value="(1*16)")
    parts = add(schematic, "parts")
    sheet = add(add(schematic, "sheets"), "sheet")
    instances, elements = add(sheet, "instances"), add(board, "elements")
    anchors, boxes = {}, []
    require(isinstance(spec["components"], dict) and spec["components"], "Supply components by reference")
    for ref, part in spec["components"].items():
        require(re.fullmatch("[A-Z]+[0-9]+", ref) and isinstance(part, dict) and
                set(part) == {"value", "package", "symbol_mm", "at_mm", "rotation", "pins"},
                f"Check designator and fields for {ref}")
        value = part["value"]
        require(isinstance(value, str) and value.strip() and value.isprintable(), f"Invalid value for {ref}")
        require(part["package"] in shapes and isinstance(part["pins"], dict) and
                part["pins"].keys() == shapes[part["package"]].keys(), f"Check pin-to-pad map on {ref}")
        place(ref, part, shapes[part["package"]], size, boxes, elements)
        symbol(ref, part, symbols, devices, instances, parts, anchors)
    connect(plan, expected, anchors, add(sheet, "nets"), add(board, "signals"))
    rows = [f"{name[1:]},{ref},{pin}\n" for name, pins in sorted(expected.items()) for ref, pin in sorted(pins)]
    output = {"expected.csv": ("Net,Designator,Pin\n" + "".join(rows)).encode()}
    for filename, root in (("Design.sch", sch), ("Design.brd", pcb)):
        ET.indent(root)
        output[filename] = ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"
    return output


def build(parts, wire, directory, layout=None):
    require(not directory.exists() and not directory.is_symlink(), "Choose a new directory")
    spec, parts_bytes = load(parts)
    plan, plan_bytes = load(wire)
    files = render(spec, plan) | {"parts.json": parts_bytes, "wire.json": plan_bytes}
    if layout is not None:
        _, files["layout.json"] = load(layout)
        files["Design.brd"] = route_board(files["Design.brd"], files["layout.json"])
    result = {"status": "prepared", "native_checks": "not run", "format": "EAGLE XML 7.7",
              "sha256": {name: sha256(data).hexdigest() for name, data in files.items()}}
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        stage = Path(tmp) / "design"
        stage.mkdir()
        for name, data in files.items():
            (stage / name).write_bytes(data)
        (stage / "manifest.json").write_bytes((json.dumps(result, indent=2) + "\n").encode())
        require(not directory.exists() and not directory.is_symlink(), "Output directory appeared during build")
        stage.rename(directory)
    return result


def check(wire, before, after):
    plan, source = load(wire)
    targets, _ = wiring(plan)
    require(before.suffix.lower() in (".csv", ".net") and before.suffix.lower() == after.suffix.lower(),
            "Use two compiled pin CSV files or two Protel v1 netlists")
    require(all(p.is_file() and not p.is_symlink() for p in (before, after)) and not before.samefile(after),
            "Use two distinct, regular exports")
    start, old = inventory(before)
    end, new = inventory(after)
    compare(start, end, {name[1:]: pins for name, pins in targets.items()})
    return {"status": "listed_pins_match", "before": old, "after": new, "plan_sha256": sha256(source).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command, args in (("build", ("parts", "wire", "directory")), ("check", ("wire", "before", "after"))):
        action = sub.add_parser(command)
        for name in args:
            action.add_argument(name, type=Path)
        if command == "build":
            action.add_argument("--layout", type=Path, help="Optional explicit copper routes for the board")
    args = vars(parser.parse_args())
    try:
        result = {"build": build, "check": check}[args.pop("command")](**args)
    except (ValueError, OSError, TypeError, ArithmeticError, csv.Error) as exc:
        result = {"status": "fail", "error": str(exc)}
    print(json.dumps(result, indent=2))
    return 2 if result["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
