"""Build the offline review. Run as python -m support.lantern_review.build."""

import argparse
import csv
import hashlib
import html
import json
import shutil
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from . import assembly, board, fit

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parents[3] / "docs/media/physical-engineering/lantern-65"
ORIGINAL = "12611edd420a19b85a1fed6812c8255ee03bce611682c1f5fa398e4e8b81d6df"
STUDIES = ("intermediate-frame", "board-window-trial", "")
# Preserve the original paths, including the workbook's relative STEP and STL links.
INCLUDE = (
    "Aircraft/assembly.step",
    "Aircraft/components/F405.step",
    "Aircraft/components/frame.step",
    "Aircraft/source/LICENSE",
    "Aircraft/source/THIRD_PARTY_NOTICES.md",
    "Aircraft/source/design/geometry/aero_frame.py",
    "Aircraft/print/*.stl",
    "Aircraft/bom.csv",
    "Aircraft/boards/pcb-frame-fit.json",
    "Procurement/Lantern-65-BOM.xlsx",
    "Procurement/controller-component-prices.csv",
    "Flight-controller/design/**/*",
    "Flight-controller/licenses/*",
    "Flight-controller/assembly-documents/*",
    "Flight-controller/assembly/Whoop-F405-A-mechanical.step",
    "Flight-controller/fabrication/Whoop-F405-A-Gerber-drill.zip",
    "Flight-controller/fabrication/jlc/*.csv",
    "Flight-controller/evidence/schematic.pdf",
    "Flight-controller/evidence/erc.json",
    "Flight-controller/evidence/drc.json",
    "Flight-controller/evidence/independent-readback.json",
    "Flight-controller/bench/README.md",
    "Flight-controller/bench/probe.c",
    "Flight-controller/bench/flash.ld",
    "Flight-controller/bench/build.sh",
) + tuple(
    f"Aircraft/boards/{folder}/{name}"
    for folder in STUDIES
    if folder
    for name in ("frame.step", "aero_frame.py", "pcb-frame-fit.json")
)


def rows(file):
    with file.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def index(records, key):
    result = {r[key]: r for r in records}
    if len(result) != len(records) or "" in result:
        raise ValueError(f"Duplicate or empty {key}")
    return result


def parts(kit: Path):
    """Join shop files to the saved quote by order code AND fitted references."""
    jlc = kit / "Flight-controller/fabrication/jlc"
    prices = index(rows(kit / "Procurement/controller-component-prices.csv"), "lcsc")
    bom = index(rows(jlc / "BOM.csv"), "LCSC Part #")
    places = index(rows(jlc / "CPL.csv"), "Designator")
    if bom.keys() != prices.keys():
        raise ValueError("Supplier and board order codes differ")
    result = {}
    for code, item in bom.items():
        price = prices[code]
        refs = item["Designator"].split(",")
        if (
            sorted(refs) != sorted(price["designators"].split(","))
            or len(refs) != int(price["qty_per_board"])
            or len(refs) * 5 != int(price["installed_for_five"])
        ):
            raise ValueError(f"Supplier references or quantity differ for {code}")
        for ref in refs:
            if ref in result or ref not in places:
                raise ValueError(f"Duplicate or unplaced part {ref}")
            pos = places[ref]
            result[ref] = {
                "code": code,
                "mpn": price["mpn"],
                "value": item["Comment"],
                "footprint": item["Footprint"],
                "count": len(refs),
                "url": price["url"],
                "x": float(pos["Mid X"].removesuffix("mm")),
                "y": float(pos["Mid Y"].removesuffix("mm")),
                "side": pos["Layer"],
                "angle": float(pos["Rotation"]),
            }
    if result.keys() != places.keys():
        raise ValueError("Unmatched placement")
    return result


def review(kit: Path, dest: Path):
    views = dest / "views"
    views.mkdir(parents=True)
    for pattern in INCLUDE:
        files = [f for f in kit.glob(pattern) if f.is_file()]
        if not files:
            raise ValueError(f"Missing {pattern}")
        for file in files:
            target = dest / file.relative_to(kit)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)
    shutil.copyfile(HERE / "CREDITS.txt", dest / "CREDITS.txt")
    shutil.copyfile(kit / "Aircraft/preview.png", views / "preview.png")
    shutil.copyfile(kit / "Flight-controller/evidence/render/board-top.png", views / "board.png")
    shutil.copyfile(MEDIA / "JLCPCB-cart-quote.png", views / "quote.png")
    (views / "assembly.html").write_text(assembly.viewer(kit), encoding="utf-8")
    (views / "board.html").write_text(board.viewer(kit), encoding="utf-8")
    comparison = fit.render(kit, views)
    studies = []
    for folder in STUDIES:
        path = Path("Aircraft/boards") / folder / "pcb-frame-fit.json"
        report = json.loads((kit / path).read_text(encoding="utf-8"))
        studies.append(
            {
                "gap": report["minimum_clearance_mm"],
                "hits": report["overlap_count"],
                "report": path.as_posix(),
                "frame": (
                    path.with_name("frame.step").as_posix()
                    if folder
                    else "Aircraft/components/frame.step"
                ),
            }
        )
    data = json.dumps({"parts": parts(kit), "studies": studies}, allow_nan=False).replace(
        "<", "\\u003c"
    )
    page = (HERE / "index.html").read_text(encoding="utf-8")
    # Keep the two copy buttons in sync with the public presenter script.
    script = (
        (MEDIA / "Prompt-runbook.md").read_text(encoding="utf-8").split("## Recreate the film")[0]
    )
    prompts = [block.split("\n```", 1)[0] for block in script.split("```text\n")[1:]]
    answer = script.split("</summary>\n\n", 1)[1].split("\n\n", 1)[0]
    for marker, text in zip(
        ("__MEASURE__", "__REVISE__", "__RESULT__"), [*prompts, answer], strict=True
    ):
        page = page.replace(marker, html.escape(text))
    (dest / "index.html").write_text(page.replace("/*DATA*/null", data), encoding="utf-8")
    return comparison


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def build(output: Path):
    archive = MEDIA / "Lantern-65-design-kit.zip"
    if digest(archive) != ORIGINAL:
        raise ValueError("Review the source revision before rebuilding Lantern")
    with tempfile.TemporaryDirectory() as tmp:
        with ZipFile(archive) as src:
            src.extractall(tmp)
        dest = Path(tmp) / "Lantern-65-review"
        comparison = review(Path(tmp) / "Lantern-65", dest)
        files = sorted(f for f in dest.rglob("*") if f.is_file())
        manifest = dest / "SHA256SUMS"
        manifest.write_text(
            "".join(f"{digest(f)}  {f.relative_to(dest).as_posix()}\n" for f in files),
            encoding="utf-8",
        )
        with ZipFile(output, "w") as out:
            for file in [*files, manifest]:
                info = ZipInfo(file.relative_to(tmp).as_posix())
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                out.writestr(info, file.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    return comparison


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=MEDIA / "Lantern-65-review.zip")
    output = parser.parse_args().output
    output.with_name("frame-comparison.svg").write_text(build(output), encoding="utf-8")
