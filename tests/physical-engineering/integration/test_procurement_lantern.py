"""Read the film's published shop data as a regression. No code from the kit runs."""
import csv
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[3]
CATALOG = ROOT / "plugins/physical-engineering/scripts/assembly_catalog/build.py"
KIT = ROOT / "docs/media/physical-engineering/lantern-65/Lantern-65-design-kit.zip"
BOARD = "Lantern-65/Flight-controller/"
SNAPSHOT = "Lantern-65/Procurement/controller-component-prices.csv"
FAB = "Whoop-F405-A-Gerber-drill.zip"


def records(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def add_lantern_procurement(recipe):
    """Add original inputs and a temporary sourcing overlay to a scratch copy of Aircraft/source/design."""
    board = recipe / "boards/controller"
    board.mkdir(parents=True, exist_ok=True)
    with ZipFile(KIT) as archive:
        for name in ("BOM.csv", "CPL.csv"):
            (board / name).write_bytes(archive.read(BOARD + "fabrication/jlc/" + name))
        (board / FAB).write_bytes(archive.read(BOARD + "fabrication/" + FAB))
        native = records(archive.read(BOARD + "assembly/kicad-bom.csv"))
        snapshot = {row["mpn"]: row for row in records(archive.read(SNAPSHOT))}
    # Supply short descriptions for this test. Only the historical part mappings
    # are used. No prices, availability or assembly allowances are inferred.
    roles = {"U1": "Microcontroller", "U2": "Motion sensor", "U3": "Voltage regulator",
             "Y1": "Clock crystal", "C": "Capacitor", "R": "Resistor"}
    with (board / "sourcing.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["Reference", "Role", "Manufacturer", "MPN", "Supplier", "OrderCode", "Source"])
        for part in native:
            ref = part["Reference"]
            link = snapshot[part["MPN"]]
            writer.writerow([ref, roles.get(ref, roles.get(ref[0])), part["Manufacturer"],
                             part["MPN"], "LCSC", link["lcsc"], link["url"]])
    item = {"parent_id": "FC01", "revision": "A", "lot": 5,
            "stack": "Four-layer 0.80 mm FR-4. Assemble the top side and supply individual boards.",
            "bom": "boards/controller/BOM.csv", "placements": "boards/controller/CPL.csv",
            "fabrication": ["boards/controller/" + FAB], "sourcing": "boards/controller/sourcing.csv"}
    (recipe / "catalog/procurement.json").write_text(
        json.dumps({"schema": 1, "subassemblies": [item]}, indent=2) + "\n", encoding="utf-8")


class PublishedShopFiles(unittest.TestCase):
    def test_all_fitted_positions_and_five_board_lot_match_the_published_kit(self):
        with tempfile.TemporaryDirectory() as tmp, ZipFile(KIT) as archive:
            recipe, output = Path(tmp) / "recipe", Path(tmp) / "delivery"
            (recipe / "catalog").mkdir(parents=True)
            for name in ("assembly.json", "boards.md", "catalog/parts.csv"):
                (recipe / name).write_bytes(archive.read("Lantern-65/Aircraft/source/design/" + name))
            add_lantern_procurement(recipe)
            shutil.copytree(recipe / "boards", output / "boards")
            for flags in ([], ["--check"]):
                subprocess.run([sys.executable, "-IS", CATALOG, output, recipe, *flags],
                               check=True, cwd=tmp, capture_output=True)

            folder = output / "procurement"
            refs = records((folder / "references.csv").read_bytes())
            purchases = records((folder / "purchases.csv").read_bytes())
            quotes = records((folder / "quotes.csv").read_bytes())
            self.assertEqual((len(refs), len(purchases), len(quotes)), (26, 11, 1))
            self.assertEqual(quotes[0]["Status"], "Draft")
            request = (folder / "requests.md").read_text(encoding="utf-8")
            self.assertIn(sha256(archive.read(BOARD + "fabrication/" + FAB)).hexdigest(), request)
            self.assertIn("U2 — TDK InvenSense ICM-42688-P, LCSC C1850418", request)

            positions = records(archive.read(BOARD + "fabrication/jlc/CPL.csv"))
            expected = {r["Designator"]: r for r in positions}
            self.assertEqual({r["Reference"] for r in refs}, expected.keys())
            for ref in refs:
                self.assertEqual((ref["Parent"], ref["Revision"]), ("FC01", "A"))
                original = expected[ref["Reference"]]
                self.assertEqual(ref["Side"], original["Layer"].lower())
                for key, source in (("X mm", "Mid X"), ("Y mm", "Mid Y"), ("Degrees", "Rotation")):
                    self.assertEqual(Decimal(ref[key]), Decimal(original[source].removesuffix("mm")))

            snapshot = {r["mpn"]: r for r in records(archive.read(SNAPSHOT))}
            self.assertEqual({r["MPN"] for r in purchases}, snapshot.keys())
            self.assertEqual(sum(int(r["Required"]) for r in purchases), 130)
            for part in purchases:
                known = snapshot[part["MPN"]]
                self.assertEqual(part["OrderCode"], known["lcsc"])
                self.assertEqual(set(part["References"].split(", ")), set(known["designators"].split(",")))
                self.assertEqual(part["Per parent"], known["qty_per_board"])
                self.assertEqual(part["Required"], known["installed_for_five"])

            # Follow the actual workbook relationships. Check every displayed
            # procurement cell against the independently inspected CSVs.
            with ZipFile(output / "bom.xlsx") as book:
                sheets = ET.fromstring(book.read("xl/workbook.xml")).findall(".//{*}sheet")
                rels = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
                targets = {r.get("Id"): r.get("Target").lstrip("/") for r in rels}
                self.assertEqual([s.get("name") for s in sheets],
                                 ["Installed", "Bench", "Component refs", "Purchase lots", "Quote log"])
                for sheet, rows in zip(sheets[2:], (refs, purchases, quotes), strict=True):
                    rid = sheet.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                    xml = ET.fromstring(book.read(targets[rid]))
                    cells = [[c.findtext("{*}v") for c in row] for row in xml.findall(".//{*}sheetData/{*}row")]
                    self.assertEqual(cells[2:], [list(rows[0]), *[list(r.values()) for r in rows]])
