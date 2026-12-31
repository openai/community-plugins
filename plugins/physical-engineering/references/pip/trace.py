"""Draw a small, offline tour from the saved KiCad copper. Run with pcbnew Python."""

import hashlib
import html
import json
import sys
from collections import defaultdict
from pathlib import Path

import pcbnew as pcb


def xy(v):
    return round(pcb.ToMM(v.x) - 100, 5), round(pcb.ToMM(v.y) - 100, 5)


def outline(board):
    # Edge.Cuts is a single polygon in this project. Follow the actual segments.
    edges = {}
    for edge in board.GetDrawings():
        if edge.GetLayer() != pcb.Edge_Cuts:
            continue
        a, b = xy(edge.GetStart()), xy(edge.GetEnd())
        if a in edges:
            raise ValueError("Unexpected branch in the Pip outline")
        edges[a] = b
    start = p = min(edges)
    points = []
    while p in edges:
        points.append(f"{p[0]},{p[1]}")
        p = edges.pop(p)
    if edges or p != start:
        raise ValueError("Expected a closed controller outline")
    return '<polygon points="' + " ".join(points) + '" fill="#173938"/>'


def drawing(board):
    tracks, pads, silk = defaultdict(list), defaultdict(list), []
    holes = []
    for track in board.GetTracks():
        net = track.GetNetname().lstrip("/")
        x, y = xy(track.GetStart())
        width = pcb.ToMM(
            track.GetWidth(pcb.F_Cu) if isinstance(track, pcb.PCB_VIA) else track.GetWidth()
        )
        if isinstance(track, pcb.PCB_VIA):
            pads[net].append(f'<circle cx="{x}" cy="{y}" r="{width / 2}"/>')
            holes.append(f'<circle cx="{x}" cy="{y}" r="{pcb.ToMM(track.GetDrillValue()) / 2}"/>')
        else:
            a, b = xy(track.GetEnd())
            side = "back" if track.GetLayer() == pcb.B_Cu else "front"
            tracks[net].append(
                f'<path class="{side}" d="M{x} {y}L{a} {b}" stroke-width="{width}"/>'
            )
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        x, y = xy(fp.GetPosition())
        if ref.startswith("H"):
            r = pcb.ToMM(next(iter(fp.Pads())).GetDrillSize().x) / 2
            silk.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#e7eeec"/>')
            continue
        if ref in {"U1", "U2"}:
            tag = "F405" if ref == "U1" else "IMU"
            size = 1.45 if ref == "U1" else 0.49
            silk.append(f'<text x="{x}" y="{y}" font-size="{size}">{tag}</text>')
        for pad in fp.Pads():
            net = pad.GetNetname().lstrip("/")
            x, y = xy(pad.GetPosition())
            w, h = pcb.ToMM(pad.GetSize().x), pcb.ToMM(pad.GetSize().y)
            angle = -pad.GetOrientationDegrees()
            title = html.escape(f"{ref}.{pad.GetNumber()}  {net}")
            pads[net].append(
                f'<rect transform="translate({x},{y}) rotate({angle})" '
                f'x="{-w / 2}" y="{-h / 2}" width="{w}" height="{h}" rx=".075">'
                f"<title>{title}</title></rect>"
            )
            if ref.startswith("TP"):
                pads[net].append(f'<text class="number" x="{x}" y="{y}">{ref[2:]}</text>')
    for net in (
        "IMU_INT1",
        "SPI1_SCK",
        "SPI1_MOSI",
        "SPI1_MISO",
        "IMU_CS",
        "CRSF_RX",
        "CRSF_TX",
        "MOTOR1",
        "MOTOR2",
        "MOTOR3",
        "MOTOR4",
    ):
        if not tracks[net] or not pads[net]:
            raise ValueError(f"Missing routed signal {net}")

    def groups(items, kind):
        return "".join(
            f'<g class="{kind}" data-net="{html.escape(net, quote=True)}">{"".join(items[net])}</g>'
            for net in sorted(items)
        )

    return (
        outline(board)
        + "<g>"
        + groups(tracks, "track")
        + "</g><g>"
        + groups(pads, "pads")
        + "</g>"
        + '<g fill="#12302f">'
        + "".join(holes)
        + "</g>"
        + "".join(silk)
    )


def build(folder):
    source = folder / "project/pip-fc.kicad_pcb"
    sha = hashlib.sha256(source.read_bytes()).hexdigest()
    record = json.loads((folder / "release/manifest.json").read_text())
    if sha != record["source_sha256"].get(source.name):
        raise ValueError("Re-export the changed board before tracing it")
    page = Path(__file__).with_name("trace.template.html").read_text(encoding="utf-8")
    page = page.replace("<!-- revision -->", sha).replace(
        "<!-- copper -->", drawing(pcb.LoadBoard(str(source)))
    )
    (folder / "trace.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
