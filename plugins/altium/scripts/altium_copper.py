"""Route a newly generated, two-layer EAGLE board with the Designer layout plan.

Only called on the in-memory output of altium_design.render. Distances are in mm.
Check copper contact and board bounds here. Designer owns fabrication clearances.
"""
from decimal import Decimal as D
import json
from xml.etree import ElementTree as ET

import altium_layout
from altium_route import unique_keys
from altium_wiring import coordinate, require


def xy(item):
    return D(item.attrib["x"]), D(item.attrib["y"])


def pads(board):
    packages = {p.get("name"): p for p in board.findall("libraries/library/packages/package")}
    for element in board.findall("elements/element"):
        x, y = xy(element)
        for pad in packages[element.get("package")]:
            if pad.tag not in ("smd", "pad"):
                continue
            u, v = xy(pad)
            hole = pad.tag == "pad"
            dx, dy = (D(pad.get("diameter")),) * 2 if hole else (D(pad.get("dx")), D(pad.get("dy")))
            for _ in range(int(element.get("rot")[1:]) // 90):
                u, v, dx, dy = -v, u, dy, dx
            yield (element.get("name"), pad.get("name")), ((x + u, y + v), dx / 2, dy / 2, D(pad.get("drill", "0")) / 2)


def distance2(p, a, b):
    """Squared distance from p to the finite segment [a,b], including a via point."""
    x, y = p[0] - a[0], p[1] - a[1]
    u, v = b[0] - a[0], b[1] - a[1]
    dot, length = x*u + y*v, u*u + v*v
    if dot <= 0:
        return x*x + y*y
    if dot >= length:
        return (x-u)**2 + (y-v)**2
    return (x*v - y*u)**2 / length


def touches(a, b, c, d, gap):
    def side(p, q, r):
        return (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])
    if side(a, b, c)*side(a, b, d) < 0 and side(c, d, a)*side(c, d, b) < 0:
        return True
    return min(distance2(a, c, d), distance2(b, c, d),
               distance2(c, a, b), distance2(d, a, b)) <= gap**2


def route_board(raw, layout):
    plan = json.loads(layout.decode("utf-8-sig"), parse_float=D, parse_int=D, object_pairs_hook=unique_keys)
    altium_layout.request(plan, "Design.PcbDoc")  # Identical route schema and units for both paths.
    require("routes" in plan, "Set initial placement in parts.json before routing")
    doc = ET.fromstring(raw)
    board = doc.find("drawing/board")
    size = [max(D(w.get(axis)) for w in board.findall("plain/wire")) for axis in ("x1", "y1")]
    contacts = dict(pads(board))
    signals = {s.get("name"): s for s in board.findall("signals/signal")}
    nets = {name: {(c.get("element"), c.get("pad")) for c in signal.findall("contactref")}
            for name, signal in signals.items()}
    # Obstacles are segments with a radius. A plated pad blocks both layers.
    copper, envelopes, drills = [], [], []
    for name, pins in nets.items():
        for pin in pins:
            (x, y), w, h, hole = contacts[pin]
            envelopes.append((name, hole, x, y, w, h))
            if hole:
                drills.append(((x, y), hole))
            corners = [(x-w, y-h), (x+w, y-h), (x+w, y+h), (x-w, y+h)]
            for a, b in zip(corners, corners[1:] + corners[:1]):
                copper.append((name, None if hole else 1, a, b, D(0)))

    def check(name, layer, a, b, radius):
        for p in (a, b):
            require(all(radius < value < extent-radius for value, extent in zip(p, size)),
                    f"{name} copper touches or crosses the board edge")
            # A through-via may land entirely inside a pad without crossing its perimeter.
            for other, hole, x, y, w, h in envelopes:
                if name != other and (hole or layer != 16):
                    require(abs(p[0]-x) > w or abs(p[1]-y) > h, f"{name} inside {other} pad envelope")
        for other, side, c, d, r in copper:
            if other != name and (side is None or layer is None or layer == side):
                require(not touches(a, b, c, d, r+radius), f"{name} touches {other} copper or pad envelope")
        copper.append((name, layer, a, b, radius))

    for item in plan["routes"]:
        name = item["net"]
        first, last = map(tuple, item["pins"])
        require(nets.get(name) == {first, last}, f"{name} must match the exact two schematic contacts")
        start, end = contacts[first][0], contacts[last][0]
        points = [tuple(p) for p in item.get("path_mm", item.get("bends_mm"))]
        if "path_mm" in item:
            # Match Designer's half-grid tolerance. Pad centers can be between grid points.
            for endpoint, pad in ((points[0], start), (points[-1], end)):
                require(all(abs(a-b) <= D("0.0005") for a, b in zip(endpoint, pad)),
                        f"{name} endpoints differ from pad centers")
            points[0], points[-1] = start, end
        else:
            points = [start, *points, end]
        require(len(set(points)) == len(points), f"Repeated pad or waypoint on {name}")
        layer = 1 if item["layer"] == "Top Layer" else 16
        width = item["width_mm"]
        vias = {v["at"]: v for v in item.get("vias", [])}
        signal = signals[name]
        require(layer == 1 or contacts[first][3], f"Start layer misses {first}")
        for index, (a, b) in enumerate(zip(points, points[1:]), 1):
            check(name, layer, a, b, width / 2)
            ET.SubElement(signal, "wire", x1=coordinate(a[0]), y1=coordinate(a[1]),
                          x2=coordinate(b[0]), y2=coordinate(b[1]), width=coordinate(width), layer=str(layer))
            if index in vias:
                via = vias[index]
                check(name, None, b, b, via["diameter_mm"] / 2)
                radius = via["hole_mm"] / 2
                require(all(distance2(b, c, c) > (radius+r)**2 for c, r in drills),
                        f"{name} via drill touches or overlaps another hole")
                drills.append((b, radius))
                ET.SubElement(signal, "via", x=coordinate(b[0]), y=coordinate(b[1]), extent="1-16",
                              drill=coordinate(via["hole_mm"]), diameter=coordinate(via["diameter_mm"]))
                layer = 17 - layer
        require(layer == 1 or contacts[last][3], f"End layer misses {last}")
    ET.indent(doc)
    return ET.tostring(doc, encoding="utf-8", xml_declaration=True) + b"\n"
