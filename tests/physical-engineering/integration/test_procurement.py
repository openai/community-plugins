"""Offline procurement from the installed assembly tool, with no shop or KiCad dependency."""
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

if __package__:
    from . import test_board_native
else:
    import test_board_native


PLUGIN = Path(__file__).resolve().parents[3] / "plugins/physical-engineering"
CATALOG = PLUGIN / "scripts/assembly_catalog/build.py"
CLI = PLUGIN / "scripts/engineering.py"


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


class Procurement(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.recipe, self.output = self.root / "design", self.root / "output"
        shutil.copytree(PLUGIN / "fixtures/sensor-enclosure", self.recipe)
        self.board = self.recipe / "boards/control"
        (self.board / "fab").mkdir(parents=True)
        (self.board / "fab/copper.gbr").write_text("example copper input\n")
        (self.board / "bom.csv").write_text(
            "Reference,Value,Footprint,Manufacturer,MPN,Datasheet\n"
            "R1,1k,Lib:0603,Maker,A1,\nR2,1k,Lib:0603,Maker,A1,\nU1,Light,Lib:QFN,Maker,B2,\n")
        (self.board / "placements.csv").write_text(
            "Ref,Val,Package,PosX,PosY,Rot,Side\n"
            "R1,1k,0603,1.20,0,0,top\nR2,1k,0603,2,3,180,top\nU1,Light,QFN,-4,5,-90,bottom\n")
        (self.board / "sourcing.csv").write_text(
            "Reference,Role,Supplier,OrderCode,Pack,MOQ,Source\n"
            '"R1,R2",Pull up,Parts,00123,4,13,https://parts.example/a\n'
            "U1,Measure light,Parts,00456,,,https://parts.example/b\n")
        self.item = dict(parent_id="PC01", revision="B", lot=5, stack="Two layers, 1.6 mm. Quote both sides.",
                         bom="boards/control/bom.csv", placements="boards/control/placements.csv",
                         sourcing="boards/control/sourcing.csv", fabrication=["boards/control/fab"])

    def config(self):
        (self.recipe / "catalog/procurement.json").write_text(json.dumps({"schema": 1, "subassemblies": [self.item]}))

    def call(self, *args, error=None):
        env = {**os.environ, "PE_RUNTIME": os.environ.get("PE_RUNTIME", sys.prefix)}
        result = subprocess.run(args, cwd=self.root, capture_output=True, text=True, timeout=240, env=env)
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stdout + result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def catalog(self, *args, error=None):
        self.config()
        shutil.copytree(self.recipe / "boards", self.output / "boards", dirs_exist_ok=True)
        self.call(sys.executable, "-IS", CATALOG, self.output, self.recipe, *args, error=error)

    def test_native_join_and_verified_source_only_rebuild(self):
        self.config()
        self.call(sys.executable, CLI, "assembly-build", self.recipe, self.output)
        self.call(sys.executable, CLI, "assembly-verify", self.output)
        copied = self.output / "source/design/catalog/procurement.json"
        self.assertEqual(copied.read_bytes(), (self.recipe / "catalog/procurement.json").read_bytes())
        shutil.rmtree(self.recipe)
        self.call("sh", self.output / "rebuild.sh", self.root / "rebuilt")
        self.assertEqual((self.output / "bom.xlsx").read_bytes(), (self.root / "rebuilt/bom.xlsx").read_bytes())
        folder = self.output / "procurement"
        sensor = rows(folder / "references.csv")[-1]
        self.assertEqual([sensor[k] for k in ("Parent", "Reference", "Role", "MPN", "OrderCode",
                                               "X mm", "Degrees", "Side")],
                         ["PC01", "U1", "Measure light", "B2", "00456", "-4", "-90", "bottom"])
        resistor, sensor = rows(folder / "purchases.csv")
        self.assertEqual([resistor[k] for k in ("References", "Per parent", "Parent lot", "Required", "Packs", "Buy units")],
                         ["R1, R2", "2", "5", "10", "4", "16"])
        self.assertEqual(sensor["Buy units"], "5")
        self.assertEqual(rows(folder / "quotes.csv")[0]["Status"], "Draft")
        draft = (folder / "requests.md").read_text()
        self.assertIn("U1 — Maker B2, Parts 00456, 5 required", draft)
        self.assertIn("boards/control/fab/copper.gbr", draft)
        with ZipFile(self.output / "bom.xlsx") as book:
            names = ET.fromstring(book.read("xl/workbook.xml")).findall(".//{*}sheet")
            self.assertEqual([s.get("name") for s in names],
                             ["Installed", "Bench", "Component refs", "Purchase lots", "Quote log"])
            sheet = ET.fromstring(book.read("xl/worksheets/sheet4.xml"))
            self.assertEqual(sheet.find(".//{*}c[@r='F4']").get("t"), "str")
            self.assertEqual(sheet.findtext(".//{*}c[@r='F4']/{*}v"), "00123")
            self.assertEqual(sheet.find(".//{*}c[@r='N4']").get("t"), "n")
            self.assertEqual(sheet.findtext(".//{*}c[@r='N4']/{*}v"), "16")
            rels = ET.fromstring(book.read("xl/worksheets/_rels/sheet3.xml.rels"))
            self.assertEqual(rels[-1].get("Target"), "https://parts.example/b")

    def test_shop_exports_manual_fit_and_evidence_bound_to_files_and_lot(self):
        (self.board / "bom.csv").write_text(
            "Comment,Designator,Footprint,LCSC Part #,Quantity\n"
            '1k,"R1, R2",0603,00123,2\nLight,U1,QFN,00456,1\n')
        (self.board / "sourcing.csv").write_text(
            "Reference,Role,Supplier,Manufacturer,MPN\n"
            '"R1,R2",Pull up,Parts,Maker,A1\nU1,Measure light,Parts,Maker,B2\n')
        (self.board / "placements.csv").write_text(
            "Designator,Mid X,Mid Y,Layer,Rotation\nR1,1.2mm,0mm,Top,0\nU1,-4 mm,5 mm,Bottom,270\n")
        self.item["manual"] = {"R2": "Install by hand after calibration"}
        self.catalog()
        folder = self.output / "procurement"
        self.assertIn("by hand", rows(folder / "references.csv")[1]["Manual"])
        digest = rows(folder / "quotes.csv")[0]["Request SHA256"]
        (self.board / "estimate.txt").write_text("Test evidence")
        self.item["quote"] = dict(request_sha256=digest, supplier="Assembly shop", date="2026-01-08",
                                  terms="Assembly only. Freight excluded.", evidence="boards/control/estimate.txt")
        self.catalog()
        record = rows(folder / "quotes.csv")[0]
        self.assertEqual(record["Status"], "Evidence supplied")
        self.assertEqual(len(record["Evidence SHA256"]), 64)
        path = self.output / "bom.xlsx"
        with ZipFile(path) as book:
            members = {name: book.read(name) for name in book.namelist()}
        with ZipFile(path, "w") as book:
            for name, data in members.items():
                if name == "xl/worksheets/sheet3.xml":
                    data = data.replace(b"Measure light", b"Incorrect role")
                book.writestr(name, data)
        self.catalog("--check", error="Workbook differs from the procurement recipe")
        self.catalog()
        (folder / "references.csv").write_text("changed")
        self.catalog("--check", error="Delivered procurement/references.csv differs")
        self.item["lot"] += 1
        self.catalog(error="Stale quote")
        self.item["lot"] -= 1
        (self.board / "fab/copper.gbr").write_text("changed")
        self.catalog(error="Stale quote")

    def test_reject_untraceable_joins_and_unsafe_inputs(self):
        self.item["parent_id"] = "TL01"  # A bench item.
        self.catalog(error="unique installed parent")
        self.item["parent_id"] = "PC01"
        self.item["lot"] = 0
        self.catalog(error="positive integer")
        self.item["lot"] = 5
        self.item["fabrication"] = ["boards/../assembly.json"]
        self.catalog(error="local path under boards/")
        self.item["fabrication"] = []
        path = self.board / "bom.csv"
        original = path.read_text()
        for value, error in [(original.replace("R1,", "R1-R4,"), "Expand reference range"),
                             ("Reference,Quantity\nR1,2\n", "Quantity disagrees"),
                             ("Reference,DNP\nR1,true\n", "without DNP")]:
            with self.subTest(error=error):
                path.write_text(value)
                self.catalog(error=error)
        path.write_text(original)
        path = self.board / "placements.csv"
        original = path.read_text()
        for value, error in [(original.replace("U1,", "U2,"), "Placement references"),
                             (original.replace("U1,", "R1,"), "duplicate reference"),
                             (original.replace("-90", "nan"), "Invalid placement Rotation"),
                             (original.replace("Light", "Wrong part"), "Conflicting Value"),
                             (original.replace("QFN", "BGA"), "Conflicting Footprint")]:
            with self.subTest(error=error):
                path.write_text(value)
                self.catalog(error=error)
        path.write_text(original)
        path = self.board / "sourcing.csv"
        original = path.read_text()
        for value, error in [(original.replace("00456,,,", "00123,4,13,"), "Conflicting manufacturer"),
                             (original.replace("Measure light", ""), "U1 Role"),
                             (original.replace("Measure light", "=2+3"), "spreadsheet-safe"),
                             (original.replace("https://parts.example/b", "file:///private"), "HTTPS Source")]:
            with self.subTest(error=error):
                path.write_text(value)
                self.catalog(error=error)

    def test_non_electronic_kit_without_placements_or_overlay(self):
        (self.board / "bom.csv").write_text(
            "Reference,Role,Manufacturer,MPN,Supplier,OrderCode\n"
            "seal,Keep water out,Gaskets,S1,Parts,0001\n")
        self.item = dict(parent_id="BA01", revision="1", lot=2, stack="Housing seal kit", bom=self.item["bom"])
        self.catalog()
        self.catalog("--check")
        self.assertEqual(rows(self.output / "procurement/purchases.csv")[0]["Required"], "2")
        self.assertIn("No native export checked", rows(self.output / "procurement/quotes.csv")[0]["Input check"])

    def test_native_binding_checks_the_saved_release_and_exact_quoted_inputs(self):
        # Exercise the real export writer with the same offline KiCad command
        # double as the board CLI tests. Native CLI qualification is separate.
        native = test_board_native.BoardTest()
        self.addCleanup(native.doCleanups)
        native.setUp()
        self.assertEqual(native.run_board()["status"], "pass")
        project = shutil.copytree(native.project.parent, self.board / "project")
        export = shutil.copytree(native.dest, self.board / "export")
        manifest = export / "manifest.json"
        (self.board / "sourcing.csv").write_text(
            "Reference,Role,Manufacturer,MPN,Supplier,OrderCode\nR1,Pull up,Maker,Resistor-10k,Parts,A01\n")
        self.item.update(
            stack="Four layers", bom="boards/control/export/bom.csv",
            placements="boards/control/export/placements.csv", fabrication=["boards/control/export/fabrication.zip"],
            native={"project": "boards/control/project/control.kicad_pro", "manifest": "boards/control/export/manifest.json"})
        self.catalog()
        self.catalog("--check")
        row = rows(self.output / "procurement/quotes.csv")[0]
        self.assertEqual(row["Native manifest SHA256"], sha256(manifest.read_bytes()).hexdigest())
        self.assertIn("Saved ERC and DRC reports checked", row["Input check"])
        self.item["fabrication"] = ["boards/control/export/gerbers", "boards/control/export/drill"]
        self.catalog()
        self.item["fabrication"] = ["boards/control/export/gerbers"]
        self.catalog(error="complete Gerber")
        self.item["fabrication"] = ["boards/control/export/fabrication.zip"]
        self.item["placements"] = "boards/control/placements.csv"
        self.catalog(error="original exported")
        self.item["placements"] = "boards/control/export/placements.csv"

        for path in (project / "control.kicad_sch", export / "erc.json", export / "fabrication.zip"):
            with self.subTest(path=path):
                saved = path.read_bytes()
                path.write_bytes(saved + b"\n")
                self.catalog(error="Native project differs" if path.parent == project else "Native outputs differ")
                path.write_bytes(saved)
        record = json.loads(manifest.read_text())
        record["status"] = "fail"
        manifest.write_text(json.dumps(record))
        self.catalog(error="successful native export")
        # Updating a report hash cannot turn an actual parity violation into a pass.
        record["status"] = "pass"
        path = export / "drc.json"
        report = json.loads(path.read_text())
        report["schematic_parity"].append({"severity": "error"})
        path.write_text(json.dumps(report))
        record["sha256"][path.name] = sha256(path.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(record))
        self.catalog(error="Native drc findings")
        # An empty parity list does not establish that KiCad actually ran it.
        report["schematic_parity"].clear()
        path.write_text(json.dumps(report))
        record["sha256"][path.name] = sha256(path.read_bytes()).hexdigest()
        log = export / "drc.log"
        log.write_text("Schematic parity check skipped.\n")
        record["sha256"][log.name] = sha256(log.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(record))
        self.catalog(error="parity")
