"""Portable export contract. Opaque bytes exercise preservation, never native Designer."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

from support.tool_exchange import shell_examples
from . import test_procurement


PLUGIN = test_procurement.PLUGIN
# Only the producer needs the standalone package. The receiver and archived
# rebuild consume files, without imports or commands from the producer.
PRODUCER = PLUGIN.parent / "altium"
CHECK = Path("scripts/assembly_catalog/altium_handoff.py")
sys.path.insert(0, str(PLUGIN / "scripts"))
from exchange import check_records, record_files


class Snapshot(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.design = self.root / "source"
        (self.design / "Sheets").mkdir(parents=True)
        self.project = self.design / "Desk Light.PrjPcb"
        self.project.write_text("[Design]\nVersion=1.0\n[Document1]\nDocumentPath=Sheets\\Main.SchDoc\n"
                                "[Document2]\nDocumentPath=Board.PcbDoc\n", encoding="utf-16")
        (self.design / "Sheets/Main.SchDoc").write_bytes(b"opaque schematic")
        (self.design / "Board.PcbDoc").write_bytes(b"opaque board")
        (self.design / "Parts.PcbLib").write_bytes(b"local dependency")
        (self.design / "unrelated.txt").write_text("must stay private")
        (self.root / "bom.csv").write_text(
            'Designator,Quantity,Manufacturer 1,Manufacturer Part Number 1,Fitted\n'
            '"R1,R2",2,Maker,A1,Fitted\nU1,1,Maker,B2,Fitted\nR9,0,,,Not Fitted\n')
        (self.root / "pick.csv").write_text(
            'Designator,Center-X(mm),Center-Y(mm),Layer,Rotation\n'
            'U1,-4,5,Bottom Layer,270\nR1,1,2,Top Layer,90\nR2,2,3,Top Layer,0\n')
        (self.root / "fab").mkdir()
        (self.root / "fab/copper.gbr").write_bytes(b"sample plot")
        (self.root / "report.html").write_text("Report for human review. No automatic conclusion.")
        self.dest = self.root / "snapshot"
        self.options = ["--bom", "bom.csv", "--placements", "pick.csv", "--revision", "B",
                        "--variant", "Desk", "--origin", "Board datum, top view", "--designer-version", "example",
                        "--drc", "report.html", "--fabrication", "fab", "--include", "Parts.PcbLib"]

        self.tool = self.root / "standalone/scripts/altium.py"
        shutil.copytree(PRODUCER, self.tool.parents[1])

    def run_tool(self, *args, error=None, tool=None):
        p = subprocess.run([sys.executable, "-IS", tool or self.tool, *args], cwd=self.root,
                           capture_output=True, text=True, timeout=30)
        if error:
            self.assertNotEqual(p.returncode, 0, p.stdout)
            self.assertIn(error, p.stderr)
            return
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_documented_snapshot_check_requires_reviewed_digest(self):
        command, = shell_examples(PLUGIN, "Receive an Altium snapshot")
        boards = self.root / "boards"
        boards.mkdir()
        digest = self.run_tool("capture", self.project, boards / "rev-b", *self.options)["manifest_sha256"]
        shutil.rmtree(self.tool.parents[1])

        def receive(reviewed):
            return subprocess.run(["sh", "-ec", command], cwd=self.root, capture_output=True, text=True,
                                  env={**os.environ, "PE_PLUGIN": str(PLUGIN), "REVIEWED_SHA256": reviewed},
                                  timeout=30)

        result = receive(digest)
        self.assertEqual(result.returncode, 0, result.stderr)
        snapshot = json.loads(result.stdout)
        self.assertEqual((snapshot["revision"], snapshot["variant"]), ("B", "Desk"))
        mismatch = receive("0" * 64)
        self.assertEqual(mismatch.returncode, 1)
        self.assertIn("differs from the expected manifest SHA-256", mismatch.stderr)

    def test_transfer_rejects_drift_and_unreviewed_files(self):
        digest = self.run_tool("capture", self.project, self.dest, *self.options)["manifest_sha256"]
        args = (self.dest / "manifest.json", "--expect-sha256", digest)
        shutil.rmtree(self.tool.parents[1])
        snapshot = self.run_tool(*args, tool=PLUGIN / CHECK)
        self.assertEqual(snapshot["variant"], "Desk")
        self.assertIsNone(snapshot["step_sha256"])
        self.assertEqual(snapshot["native_checks"], "not run")
        extra = self.dest / "unreviewed.txt"
        extra.write_text("unexpected")
        self.run_tool(*args, error="snapshot files changed", tool=PLUGIN / CHECK)
        extra.unlink()
        extra.symlink_to(self.root / "bom.csv")
        self.run_tool(*args, error="Linked file", tool=PLUGIN / CHECK)
        extra.unlink()
        (self.dest / "original/bom.csv").write_text("changed")
        self.run_tool(*args, error="snapshot files changed", tool=PLUGIN / CHECK)

    def assembly_recipe(self):
        # Use the same small mechanical recipe as the generic procurement tests.
        recipe = self.root / "recipe"
        shutil.copytree(PLUGIN / "fixtures/sensor-enclosure", recipe)
        self.dest = recipe / "boards/release"
        digest = self.run_tool("capture", self.project, self.dest, *self.options)["manifest_sha256"]
        (recipe / "boards/source.csv").write_text(
            'Reference,Role,Supplier,OrderCode\n"R1,R2",Pull up,Parts,00123\nU1,Measure light,Parts,00456\n')
        item = dict(parent_id="PC01", revision="B", lot=5, stack="Two layers",
                    bom="boards/release/bom.csv", placements="boards/release/placements.csv",
                    sourcing="boards/source.csv", fabrication=["boards/release/fabrication"],
                    altium="boards/release/manifest.json", altium_sha256=digest)
        return recipe, item

    def test_manual_fit_and_grouped_parts_survive_transfer(self):
        (self.root / "bom.csv").write_text(
            'Designator,Qty,Manufacturer,MPN,Fitted,Manual Reason,Comment\n'
            '"R1,R2",2,Maker,00991,Fitted,,10k\nU1,1,Maker,B2,Fitted,Fit after washing,\n'
            'R9,0,,,Not Fitted,,\n')
        (self.root / "pick.csv").write_text(
            'Designator,Mid X,Mid Y,Layer,Rotation,Footprint\n'
            'R1,-100mil,0.5mil,Bottom Layer,-12.34567890123456789,0603\nR2,100mil,0mil,Top,360,0603\n')
        recipe, item = self.assembly_recipe()
        out = self.root / "receiver"
        shutil.copytree(recipe / "boards", out / "boards")
        shutil.rmtree(self.tool.parents[1])

        def catalog(error=None):
            (recipe / "catalog/procurement.json").write_text(json.dumps({"schema": 1, "subassemblies": [item]}))
            test_procurement.Procurement.call(self, sys.executable, "-IS", test_procurement.CATALOG,
                                              out, recipe, error=error)

        catalog(error="manual exceptions")
        item["manual"] = {"U1": "Fit after washing"}
        digest = item.pop("altium_sha256")
        catalog(error="Supply altium and its reviewed altium_sha256 together")
        item["altium_sha256"] = digest
        catalog()
        refs = test_procurement.rows(out / "procurement/references.csv")
        self.assertEqual([r["Reference"] for r in refs], ["R1", "R2", "U1"])
        self.assertEqual(refs[2]["Manual"], "Fit after washing")
        self.assertEqual([refs[0][k] for k in ("MPN", "Value", "Footprint", "X mm", "Y mm", "Side", "Degrees")],
                         ["00991", "10k", "0603", "-2.54", "0.0127", "bottom", "-12.34567890123456789"])
        parts = test_procurement.rows(out / "procurement/purchases.csv")
        self.assertCountEqual([(p["OrderCode"], p["Required"]) for p in parts], [("00123", "10"), ("00456", "5")])

    def test_assembly_replays_altium_and_preserves_supplied_status(self):
        recipe, item = self.assembly_recipe()
        shutil.rmtree(self.tool.parents[1])
        config = recipe / "catalog/procurement.json"

        def save():
            config.write_text(json.dumps({"schema": 1, "subassemblies": [item]}))

        save()
        first, rebuilt = self.root / "first", self.root / "rebuilt"
        call = test_procurement.Procurement.call
        call(self, sys.executable, test_procurement.CLI, "assembly-build", recipe, first)
        call(self, sys.executable, test_procurement.CLI, "assembly-verify", first)
        call(self, "sh", first / "rebuild.sh", rebuilt)
        self.assertEqual((first / "bom.xlsx").read_bytes(), (rebuilt / "bom.xlsx").read_bytes())
        snapshot = self.run_tool(rebuilt / "boards/release/manifest.json", "--expect-sha256",
                                 item["altium_sha256"], tool=rebuilt / "source" / CHECK)
        self.assertEqual(snapshot["revision"], "B")
        self.assertFalse((rebuilt / "source/scripts/altium.py").exists())
        row = test_procurement.rows(first / "procurement/quotes.csv")[0]
        self.assertEqual(row["Native manifest SHA256"], "")
        self.assertIn("Altium supplied export", row["Input check"])
        self.assertEqual(row["Status"], "Draft")
        self.assertEqual(test_procurement.rows(first / "procurement/purchases.csv")[0]["Required"], "10")
        self.assertIn("reports/drc/report.html", (first / "procurement/requests.md").read_text())
        for field, value, error in [("native", {}, "Choose one"), ("revision", "C", "captured Altium revision"),
                                    ("altium_sha256", "0" * 64, "expected manifest SHA-256"),
                                    ("fabrication", [], "fabrication files"), ("bom", "boards/source.csv", "BOM")]:
            original = dict(item)
            item[field] = value
            save()
            call(self, sys.executable, test_procurement.CATALOG, first, recipe, error=error)
            item.clear()
            item.update(original)
        save()
        (self.dest / "project/Board.PcbDoc").write_bytes(b"changed board")
        call(self, sys.executable, test_procurement.CATALOG, first, recipe, error="snapshot files changed")

    def test_board_revision_reaches_fit_purchases_and_clearance_study(self):
        import build123d as bd

        # Stand in for an exported STEP with the fixture's real board envelope.
        geometry = PLUGIN / "fixtures/sensor-enclosure/geometry/build.py"
        board = runpy.run_path(str(geometry))["board_assembly"]()
        bd.export_step(board, self.root / "board.step")
        self.options.extend(["--step", "board.step"])
        recipe, item = self.assembly_recipe()
        (recipe / "catalog/procurement.json").write_text(json.dumps({"schema": 1, "subassemblies": [item]}))
        release = "recipe/boards/release/"
        lid = "delivery/components/lid.step"
        call = test_procurement.Procurement.call
        call(self, sys.executable, test_procurement.CLI, "assembly-build", recipe, "delivery")
        call(self, sys.executable, test_procurement.CLI, "assembly-fit", lid, release + "board.step",
             "fit", "--min-mm", "0.5")
        report = json.loads((self.root / "fit/fit.json").read_text())
        manifest = json.loads((self.dest / "manifest.json").read_text())
        snapshot = self.run_tool(self.dest / "manifest.json", "--expect-sha256",
                                 item["altium_sha256"], tool=PLUGIN / CHECK)
        self.assertEqual(report["inputs"]["moving"]["sha256"], snapshot["step_sha256"])
        self.assertEqual(snapshot["step_sha256"], manifest["sha256"]["board.step"])
        gap = report["summary"]["measured_mm"]
        self.assertAlmostEqual(gap, 6.2, places=5)

        # A prescribed 1D lid stroke exercises the simulation handoff without a native solver.
        travel = [0, 3, 6.5]
        (self.root / "stroke.json").write_text(json.dumps(travel))
        margins = [gap - mm for mm in travel]
        self.assertLess(margins[-1], 0)
        (self.root / "clearance.json").write_text(json.dumps(margins))
        outputs = {
            "capture": [release + name for name in ("board.step", "bom.csv", "manifest.json", "placements.csv")],
            "housing": [lid],
            "fit": ["fit/fit.json"],
            "purchase": ["delivery/bom.xlsx"],
            "motion": ["clearance.json"],
        }

        def record(name, inputs):
            record_files(self.root, name, "Desk variant B, " + name, inputs, outputs[name])

        record("capture", ["source/" + self.project.name, "source/Board.PcbDoc", "source/Sheets/Main.SchDoc",
                           "source/Parts.PcbLib", "bom.csv", "pick.csv", "board.step", "fab/copper.gbr", "report.html"])
        record("housing", ["recipe/geometry/build.py"])
        record("fit", [lid, release + "board.step"])
        record("purchase", ["recipe/catalog/procurement.json",
                            *("recipe/" + item[k] for k in ("altium", "bom", "placements", "sourcing"))])
        record("motion", ["fit/fit.json", "stroke.json"])
        self.assertEqual(len(check_records(self.root)), len(outputs))

        def impact(code):
            result = subprocess.run([sys.executable, "-IS", PLUGIN / "tools/impact.py", self.root],
                                    text=True, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, code, result.stdout + result.stderr)
            return json.loads(result.stdout)

        self.assertFalse(impact(0)["affected"])
        # Updating an order code leaves the geometry and study current.
        source = recipe / item["sourcing"]
        original = source.read_text()
        source.write_text(original.replace("00123", "00789"))
        self.assertEqual([row["id"] for row in impact(2)["affected"]], ["purchase"])
        source.write_text(original)

        (self.design / "Board.PcbDoc").write_bytes(b"revision C")
        self.run_tool("verify", self.dest / "manifest.json", "--project", self.project, error="Project differs")
        with self.assertRaisesRegex(ValueError, "changed input source/Board.PcbDoc"):
            check_records(self.root)
        result = impact(2)
        self.assertEqual(result["no_recorded_impact"], ["housing"])
        by_id = {row["id"]: row for row in result["affected"]}
        self.assertEqual({k: row["outputs"] for k, row in by_id.items()},
                         {k: v for k, v in outputs.items() if k != "housing"})
        self.assertEqual(by_id["motion"]["reasons"][0]["chain"], ["capture", "fit", "motion"])
        self.assertEqual(by_id["purchase"]["reasons"][0]["chain"], ["capture", "purchase"])
