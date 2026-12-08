"""Frame the archived Lantern mesh for an offline, interactive design review."""

import json
import re
import struct
from pathlib import Path


def controller_range(glb: Path, groups: list[dict]) -> dict:
    """Find the board within Flight_control, which also contains mounting hardware.

    The archived viewer packed triangle indices in GLB scene order. Check each
    group boundary against that order before selecting the nested F405 span.
    """
    with glb.open("rb") as source:
        magic, version, _, length, chunk = struct.unpack("<4sIII4s", source.read(20))
        if (magic, version, chunk) != (b"glTF", 2, b"JSON"):
            raise ValueError("Expected a GLB 2 scene")
        scene = json.loads(source.read(length))

    spans = {}

    def walk(index, parent, first):
        node = scene["nodes"][index]
        path = (*parent, node["name"])
        end = first
        if "mesh" in node:
            for primitive in scene["meshes"][node["mesh"]]["primitives"]:
                end += scene["accessors"][primitive["indices"]]["count"]
        for child in node.get("children", []):
            end = walk(child, path, end)
        spans[path] = {"first": first, "count": end - first}
        return end

    (root,) = scene["scenes"][scene.get("scene", 0)]["nodes"]
    end = 0
    for child in scene["nodes"][root]["children"]:
        end = walk(child, (), end)
    expected = {path[0]: span for path, span in spans.items() if len(path) == 1}
    actual = {g["name"]: {"first": g["first"], "count": g["count"]} for g in groups}
    if expected != actual:
        raise ValueError("Archived viewer groups do not match the aircraft GLB")
    return spans["Flight_control", "F405"]


def viewer(kit: Path) -> str:
    """Use only mesh data from the archived page. No archived script is executed."""
    aircraft = kit / "Aircraft"
    page = (aircraft / "viewer.html").read_text(encoding="utf-8")
    marker = re.search(r"\bconst\s+asset\s*=\s*", page)
    if not marker:
        raise ValueError("No embedded assembly asset in the archived viewer")
    asset, _ = json.JSONDecoder().raw_decode(page, marker.end())
    data = {key: asset[key] for key in ("vertices", "indices", "groups")}
    data["controller"] = controller_range(aircraft / "assembly.glb", data["groups"])
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    template = Path(__file__).with_name("assembly.html").read_text(encoding="utf-8")
    return template.replace("/*__MESH__*/null", payload)
