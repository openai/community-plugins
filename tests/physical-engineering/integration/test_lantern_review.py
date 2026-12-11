"""Check the downloadable Lantern tour against the design kit it presents."""

import hashlib
import json
import posixpath
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from shapely import MultiLineString
from support.lantern_review import build

ROOT = "Lantern-65-review"
REQUIRED = {
    "index.html",
    "views/assembly.html",
    "views/board.html",
    "views/preview.png",
    "views/board.png",
    "views/quote.png",
    "Aircraft/assembly.step",
    "Aircraft/print/frame.stl",
    "Flight-controller/design/Whoop-F405-A.kicad_sch",
    "Flight-controller/design/Whoop-F405-A.kicad_pcb",
    "Flight-controller/fabrication/Whoop-F405-A-Gerber-drill.zip",
    "Procurement/Lantern-65-BOM.xlsx",
}
SECTIONS = ("Corner overlap", "0.429 mm", "0.695 mm")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == "id":
                self.ids.add(value)
            if key in ("href", "src", "poster", "data-src") and value:
                self.targets.append((tag, urlsplit(value)))


def section(data):
    """Separate the CAD polylines from the labels, markers and viewport transforms."""
    svg = ET.fromstring(data)
    outlines = []
    for path in svg.findall(".//{*}path"):
        # The section writer uses closed M...Z rings in mm and an open dashed
        # outline in screen pixels for the old edge. The other marks are fixed.
        if "," not in path.get("d", ""):
            continue
        drawing = path.attrib.pop("d")
        tolerance = 0.004 if "Z" in drawing else 0.25
        rings = drawing.split("M")[1:]
        lines = [[tuple(map(float, p.split(","))) for p in r.rstrip("Z").split()] for r in rings]
        outlines.append((MultiLineString(lines), tolerance))
    return ET.tostring(svg), outlines


class LanternReview(unittest.TestCase):
    def test_standalone_review_preserves_source_licenses_and_credits(self):
        with (
            ZipFile(build.MEDIA / "Lantern-65-design-kit.zip") as kit,
            ZipFile(build.MEDIA / "Lantern-65-review.zip") as review,
        ):
            credits = review.read(f"{ROOT}/CREDITS.txt").decode()
            for name in (
                "Aircraft/source/LICENSE",
                "Aircraft/source/THIRD_PARTY_NOTICES.md",
                "Flight-controller/licenses/README.md",
                "Flight-controller/licenses/kicad-library-exception.txt",
                "Flight-controller/licenses/kicad-packages-3d.txt",
            ):
                with self.subTest(name=name):
                    self.assertIn(name, credits)
                    self.assertEqual(review.read(f"{ROOT}/{name}"), kit.read(f"Lantern-65/{name}"))

    def contents(self, archive):
        names = archive.namelist()
        self.assertEqual(len(names), len(set(names)))
        files = set()
        for name in names:
            rel = PurePosixPath(name).relative_to(ROOT)
            self.assertNotIn("..", rel.parts)
            if not name.endswith("/"):
                files.add(str(rel))
        self.assertEqual(REQUIRED - files, set())
        files.remove("SHA256SUMS")
        # Reading each member to EOF also verifies its ZIP CRC.
        hashes = {}
        for name in files:
            with archive.open(f"{ROOT}/{name}") as stream:
                hashes[name] = hashlib.file_digest(stream, "sha256").hexdigest()
        sums = archive.read(f"{ROOT}/SHA256SUMS").decode().splitlines()
        self.assertCountEqual(sums, [f"{digest}  {name}" for name, digest in hashes.items()])
        return hashes

    def test_download_matches_rebuild_and_resolves_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / f"{ROOT}.zip"
            comparison = build.build(output)
            with ZipFile(build.MEDIA / output.name) as shipped, ZipFile(output) as rebuilt:
                actual, expected = self.contents(shipped), self.contents(rebuilt)
                for page in [name for name in actual if name.endswith(".html")]:
                    links = Links()
                    html = shipped.read(f"{ROOT}/{page}").decode()
                    links.feed(html)
                    if page == "index.html":
                        # The revision picker sets these two links at runtime.
                        data, _ = json.JSONDecoder().raw_decode(html.split("const data = ", 1)[1])
                        self.assertEqual(len(data["studies"]), len(SECTIONS))
                        for study in data["studies"]:
                            self.assertIn(study["frame"], actual)
                            self.assertIn(study["report"], actual)
                    for tag, url in links.targets:
                        if url.scheme == "data" or (tag == "a" and url.scheme == "https"):
                            continue
                        self.assertFalse(url.scheme or url.netloc, (page, url))
                        if url.path:
                            path = posixpath.join(posixpath.dirname(page), unquote(url.path))
                            self.assertIn(posixpath.normpath(path), actual, (page, url))
                        elif url.fragment:
                            self.assertIn(unquote(url.fragment), links.ids, page)

                diagrams = [
                    (
                        (build.MEDIA / "frame-comparison.svg").read_bytes(),
                        comparison.encode(),
                        "0.50 mm",
                    )
                ]
                for i, label in enumerate(SECTIONS):
                    name = f"views/fit-{i}.svg"
                    actual.pop(name)
                    expected.pop(name)
                    diagrams.append(
                        (shipped.read(f"{ROOT}/{name}"), rebuilt.read(f"{ROOT}/{name}"), label)
                    )
                for saved_svg, new_svg, label in diagrams:
                    saved, a = section(saved_svg)
                    fresh, b = section(new_svg)
                    self.assertIn(label, " ".join(saved.decode().split()))
                    self.assertEqual(saved, fresh)
                    self.assertTrue(a)
                    # OCP can sample the same curve with different vertex counts.
                    for (left, tolerance), (right, _) in zip(a, b, strict=True):
                        self.assertLess(left.hausdorff_distance(right), tolerance, label)
                self.assertEqual(actual, expected)

    def test_rejects_swapped_processor_and_gyro_order_codes(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            ZipFile(build.MEDIA / "Lantern-65-design-kit.zip") as src,
        ):
            kit = Path(tmp) / "Lantern-65"
            for name in (
                "Flight-controller/fabrication/jlc/BOM.csv",
                "Flight-controller/fabrication/jlc/CPL.csv",
                "Procurement/controller-component-prices.csv",
            ):
                src.extract(f"Lantern-65/{name}", tmp)
            parts = build.parts(kit)
            self.assertEqual(len(parts), 26)
            self.assertEqual(parts["U2"]["code"], "C1850418")
            bom = kit / "Flight-controller/fabrication/jlc/BOM.csv"
            original = bom.read_bytes()
            # Both codes are still present and the part counts still agree.
            swapped = original.replace(b"C15742", b"TEMP").replace(b"C1850418", b"C15742")
            bom.write_bytes(swapped.replace(b"TEMP", b"C1850418"))
            with self.assertRaisesRegex(ValueError, "Supplier references"):
                build.parts(kit)
