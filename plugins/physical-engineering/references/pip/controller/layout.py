"""KiCad 9 board writer. Project X/Y match design.py. The STEP export reverses Y."""

import json
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pcbnew as pcb

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from design import NAME, PADS, PARTS, G, V, outline, uid

mm = pcb.FromMM


def point(x, y):
    return pcb.VECTOR2I(mm(100 + x), mm(100 + y))


def libraries(project):
    local = project / "Pip.pretty"
    local.mkdir()

    def rect(x, y, layer):
        return f'(fp_rect(start {-x} {-y})(end {x} {y})(stroke(width .05)(type default))(fill none)(layer "{layer}"))'

    def write(name, body):
        (
            local / (name + ".kicad_mod")
        ).write_text(f'''(footprint "{name}"(version 20241229)(generator pcbnew)(layer "F.Cu")
(property "Reference" "REF**"(at 0 -2.6)(layer "F.SilkS")(effects(font(size .8 .8)(thickness .13))))
(property "Value" "{name}"(at 0 2.6)(layer "F.Fab")(effects(font(size .7 .7)(thickness .1))))
{body})
''')

    # TDK AN-000393 §2.2. Nominal 0.50 pitch, rectangular land and mask expansion.
    pads = []
    pads.extend([(-1.1625, t, 0.475, 0.25) for t in [-0.75, -0.25, 0.25, 0.75]])
    pads.extend([(t, 0.9125, 0.25, 0.475) for t in [-0.5, 0, 0.5]])
    pads.extend([(1.1625, t, 0.475, 0.25) for t in [0.75, 0.25, -0.25, -0.75]])
    pads.extend([(t, -0.9125, 0.25, 0.475) for t in [0.5, 0, -0.5]])
    imu = "(attr smd)" + rect(1.5, 1.25, "F.Fab") + rect(1.78, 1.5, "F.CrtYd")
    # Mark pin one outside the body so it stays visible after placement.
    imu += '(fp_circle(center -1.95 -.75)(end -1.78 -.75)(stroke(width .15)(type default))(fill solid)(layer "F.SilkS"))'
    for n, (x, y, w, h) in enumerate(pads, 1):
        imu += f'(pad "{n}" smd rect(solder_mask_margin .05)(at {x} {y})(size {w} {h})(layers "F.Cu" "F.Paste" "F.Mask"))\n'
    write("ICM-42688-P", imu)
    skip = "(attr exclude_from_pos_files exclude_from_bom)"
    write(
        "Wire_land_1p5mm",
        skip
        + rect(0.99, 0.99, "F.CrtYd")
        + '(pad "1" smd roundrect(at 0 0)(size 1.5 1.5)(roundrect_rratio .13)(layers "F.Cu" "F.Mask"))',
    )
    write(
        "Grommet_3mm",
        skip
        + '(fp_circle(center 0 0)(end 2.6 0)(stroke(width .05)(type default))(fill none)(layer "F.CrtYd"))'
        '(pad "" np_thru_hole circle(at 0 0)(size 3 3)(drill 3)(layers "*.Cu" "*.Mask"))',
    )


def new_board():
    board = pcb.BOARD()
    board.SetCopperLayerCount(4)
    s = board.GetDesignSettings()
    s.SetBoardThickness(mm(0.8))
    s.SetAuxOrigin(point(0, 0))
    s.SetGridOrigin(point(0, 0))
    s.m_CopperEdgeClearance = mm(0.30)
    s.m_TrackMinWidth = mm(0.15)
    s.m_MinClearance = mm(0.15)
    s.m_MinThroughDrill = mm(0.30)
    s.m_ViasMinAnnularWidth = mm(0.15)
    s.m_ViasMinSize = mm(0.65)
    nc = s.m_NetSettings.GetDefaultNetclass()
    nc.SetTrackWidth(mm(0.18))
    nc.SetClearance(mm(0.15))
    nc.SetViaDiameter(mm(0.65))
    nc.SetViaDrill(mm(0.3))
    edge = outline()
    for i, a in enumerate(edge):
        line = pcb.PCB_SHAPE(board)
        line.SetShape(pcb.SHAPE_T_SEGMENT)
        line.SetLayer(pcb.Edge_Cuts)
        line.SetWidth(mm(0.05))
        line.SetStart(point(*a))
        line.SetEnd(point(*edge[(i + 1) % len(edge)]))
        board.Add(line)
    return board


def place(board, project, stock):
    pins = {}
    for item in ET.parse("netlist.xml").findall("nets/net"):
        net = pcb.NETINFO_ITEM(board, item.get("name"))
        board.Add(net)
        for node in item.findall("node"):
            pins[node.get("ref"), node.get("pin")] = net, node
    for ref, p in PARTS.items():
        lib, name = p["footprint"].split(":")
        library = (project if lib == "Pip" else stock / "footprints") / (lib + ".pretty")
        fp = pcb.FootprintLoad(str(library), name)
        if not fp:
            raise ValueError(f"Missing footprint {lib}:{name}")
        fp.SetFPIDAsString(p["footprint"])
        fp.SetReference(ref)
        fp.Reference().SetVisible(False)
        fp.SetValue(p["value"])
        fp.SetPath(pcb.KIID_PATH("/" + uid("sheet") + "/" + uid(ref)))
        x, y, angle = p["position"]
        fp.SetPosition(point(x, y))
        fp.SetOrientationDegrees(angle)
        if p["mpn"]:
            fp.Models().clear()
            model = pcb.FP_3DMODEL()
            model.m_Filename = (
                (
                    "${KIPRJMOD}/models/"
                    if lib == "Pip"
                    else "${KICAD9_3DMODEL_DIR}/" + lib + ".3dshapes/"
                )
                + name
                + ".step"
            )
            fp.Add3DModel(model)
        for pad in fp.Pads():
            if p["kind"] == "HOLE":
                continue
            net, node = pins[ref, pad.GetNumber()]
            pad.SetNet(net)
            pad.SetPinFunction(node.get("pinfunction", ""))
            pad.SetPinType(node.get("pintype", "passive"))
        board.Add(fp)


def legend(board):
    def label(msg, x, y, size=0.74, front=False):
        text = pcb.PCB_TEXT(board)
        text.SetLayer(pcb.F_SilkS if front else pcb.B_SilkS)
        text.SetText(msg)
        text.SetTextSize(pcb.VECTOR2I(mm(size), mm(size)))
        text.SetTextThickness(mm(0.13))
        text.SetPosition(point(x, y))
        text.SetMirrored(not front)
        board.Add(text)

    label("PIP   F405", 0, -1.5, 1.45)
    label("A   /   1S", 0, 0.75, 0.95)
    label("FRONT", 0, -15.6, 0.8)
    label("FRONT", 0, -15.6, 0.8, True)
    # Top marks identify the two supplies and polarity before the underside is hidden.
    for mark, x, y in [
        ("5V", 5.4, -10.05),
        ("+", 0.86, -12.35),
        ("G", 3.6, -11.4),
        ("1S", 15.94, 1.85),
    ]:
        label(mark, x, y, 0.8, True)
    for _, mark, x, y in PADS:
        label(mark, x, y, 0.8)


def route(board):
    for net, paths in json.loads((HERE / "copper.json").read_text()).items():
        target = board.FindNet("/" + net)
        if not target:
            raise ValueError("Unknown layout net " + net)
        for path in paths:
            if path[0] == "via":
                item = pcb.PCB_VIA(board)
                item.SetPosition(point(*path[1:]))
                item.SetWidth(pcb.F_Cu, mm(0.65))
                item.SetDrill(mm(0.30))
                item.SetNet(target)
                board.Add(item)
                continue
            layer, width, *points = path
            # KiCad 9.0.2 embeds Python 3.9 on macOS.
            for a, b in zip(points, points[1:]):  # noqa: RUF007
                track = pcb.PCB_TRACK(board)
                track.SetNet(target)
                track.SetLayer({"F": pcb.F_Cu, "B": pcb.B_Cu}[layer])
                track.SetWidth(mm(width))
                track.SetStart(point(*a))
                track.SetEnd(point(*b))
                board.Add(track)
    for layer, net in [(pcb.In1_Cu, G), (pcb.In2_Cu, V)]:
        zone = pcb.ZONE(board)
        zone.SetLayer(layer)
        zone.SetNetCode(board.FindNet("/" + net).GetNetCode())
        zone.SetLocalClearance(mm(0.2))
        zone.SetMinThickness(mm(0.2))
        zone.SetPadConnection(pcb.ZONE_CONNECTION_FULL)
        poly = zone.Outline()
        poly.NewOutline()
        for x, y in [(-22, -22), (22, -22), (22, 22), (-22, 22)]:
            poly.Append(point(x, y))
        # Keep internal copper out from beneath the MEMS package (TDK AN-000393).
        x, y, _ = PARTS["U2"]["position"]
        hole = poly.NewHole(0)
        for dx, dy in [(-1.50, -1.25), (-1.50, 1.25), (1.50, 1.25), (1.50, -1.25)]:
            poly.Append(point(x + dx, y + dy), 0, hole)
        board.Add(zone)


# The design stack is nominal. The board shop must confirm the actual layup.
STACK = """(stackup
 (layer "F.SilkS" (type "Top Silk Screen"))
 (layer "F.Paste" (type "Top Solder Paste"))
 (layer "F.Mask" (type "Top Solder Mask") (color "Green"))
 (layer "F.Cu" (type "copper") (thickness 0.035))
 (layer "dielectric 1" (type "prepreg") (thickness 0.105) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
 (layer "In1.Cu" (type "copper") (thickness 0.0175))
 (layer "dielectric 2" (type "core") (thickness 0.485) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
 (layer "In2.Cu" (type "copper") (thickness 0.0175))
 (layer "dielectric 3" (type "prepreg") (thickness 0.105) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
 (layer "B.Cu" (type "copper") (thickness 0.035))
 (layer "B.Mask" (type "Bottom Solder Mask") (color "Green"))
 (layer "B.Paste" (type "Bottom Solder Paste"))
 (layer "B.SilkS" (type "Bottom Silk Screen"))
 (copper_finish "ENIG") (dielectric_constraints no))
"""


def inspect(path):
    """Reopen the saved board. Report solder locations in STEP coordinates."""
    board = pcb.LoadBoard(str(path))
    origin = board.GetDesignSettings().GetAuxOrigin()

    def xy(position):
        return (
            round(pcb.ToMM(position.x - origin.x), 6),
            round(pcb.ToMM(origin.y - position.y), 6),
        )

    if board.GetCopperLayerCount() != 4 or board.GetDesignSettings().GetBoardThickness() != mm(0.8):
        raise ValueError("Expected the four-layer 0.8 mm flight board")
    if sorted((z.GetLayer(), z.GetNetname()) for z in board.Zones()) != [
        (pcb.In1_Cu, "/" + G),
        (pcb.In2_Cu, "/" + V),
    ]:
        raise ValueError("Check ground and logic planes")
    footprints = {fp.GetReference(): fp for fp in board.GetFootprints()}
    if footprints.keys() != PARTS.keys() or len(board.GetFootprints()) != len(PARTS):
        raise ValueError("Board reference mismatch")
    # Check the entire package against the actual saved fills, rear tracks and vias.
    # Inset the test rectangle by 1 µm so a shared zone edge counts as touching.
    imu = footprints["U2"]
    if imu.IsFlipped() or imu.GetOrientationDegrees() != 0:
        raise ValueError("Check the firmware axis map before rotating the gyro")
    center = imu.GetPosition()
    w, h = mm(1.499), mm(1.249)
    window = pcb.SHAPE_RECT(center.x - w, center.y - h, 2 * w, 2 * h)
    if any(z.GetFilledPolysList(z.GetLayer()).Collide(window) for z in board.Zones()) or any(
        t.IsOnLayer(pcb.B_Cu) and t.GetEffectiveShape(pcb.B_Cu).Collide(window)
        for t in board.GetTracks()
    ):
        raise ValueError("Keep planes, back tracks and through vias out from under the gyro")
    for ref, part in PARTS.items():
        fp = footprints[ref]
        if part["kind"] == "HOLE":
            hole = next(iter(fp.Pads()))
            x, y, _ = part["position"]
            if (
                hole.GetAttribute() != pcb.PAD_ATTRIB_NPTH
                or hole.GetDrillSize().x != mm(3)
                or hole.GetDrillSize().y != mm(3)
                or max(abs(a - b) for a, b in zip(xy(hole.GetPosition()), (x, -y))) > 0.000002
            ):
                raise ValueError("Check mounting hole " + ref)
            continue
        connected = {
            int(p.GetNumber()): p.GetNetname()[1:]
            for p in fp.Pads()
            if p.GetNetname().startswith("/")
        }
        if connected != part["nets"]:
            raise ValueError("Layout pin mismatch on " + ref)
    pads = []
    for i, (net, mark, x, y) in enumerate(PADS, 1):
        ref = f"TP{i}"
        pad = footprints[ref].FindPadByNumber("1")
        u, v = xy(pad.GetPosition())
        if (u, v) != (x, -y) or pad.GetNetname() != "/" + net or not pad.IsOnLayer(pcb.F_Cu):
            raise ValueError("Check harness pad " + ref)
        pads.append({"ref": ref, "net": net, "legend": mark, "x_mm": u, "y_mm": v})
    # Vias are tented. Reject any drilled through a solder land, even on the same net.
    lands = [pad.GetEffectiveShape(pcb.F_Cu) for fp in footprints.values() for pad in fp.Pads()]
    vias = [t for t in board.GetTracks() if isinstance(t, pcb.PCB_VIA)]
    if any(shape.Collide(v.GetPosition(), v.GetDrillValue() // 2) for v in vias for shape in lands):
        raise ValueError("Via drilled into a pad")
    lengths = {}
    for t in board.GetTracks():
        if not isinstance(t, pcb.PCB_VIA):
            name = t.GetNetname().lstrip("/")
            lengths[name] = lengths.get(name, 0) + pcb.ToMM(t.GetLength())
    return {
        "pads": pads,
        "through_vias": len(vias),
        "planar_copper_mm": {name: round(length, 3) for name, length in sorted(lengths.items())},
    }


def build():
    if pcb.GetBuildVersion() != "9.0.2":
        raise ValueError("Use KiCad 9.0.2 and its bundled libraries")
    stock = Path(os.environ["PE_KICAD_CLI"]).parents[1] / "SharedSupport"
    project = Path("project").resolve()
    libraries(project)
    board = new_board()
    place(board, project, stock)
    legend(board)
    route(board)
    path = project / (NAME + ".kicad_pcb")
    if not pcb.SaveBoard(str(path), board):
        raise RuntimeError("Cannot save KiCad board")
    # Native fills require the saved project and its initialized rule engine.
    board = pcb.LoadBoard(str(path))
    pcb.ZONE_FILLER(board).Fill(board.Zones())
    if not pcb.SaveBoard(str(path), board):
        raise RuntimeError("Cannot save zone fills")
    content = path.read_text()
    if "(stackup" in content or content.count("(setup") != 1:
        raise ValueError("Review stackup serialization for this KiCad build")
    path.write_text(content.replace("(setup", "(setup " + STACK, 1))
    Path("layout.json").write_text(json.dumps(inspect(path), indent=2) + "\n")


if __name__ == "__main__":
    build()
