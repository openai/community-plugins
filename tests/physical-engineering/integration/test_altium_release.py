"""Portable export contract. Opaque bytes exercise preservation, never native Designer."""
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

from . import test_procurement


PLUGIN = test_procurement.PLUGIN
TOOL = PLUGIN / "scripts/altium.py"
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

    def run_tool(self, *args, error=None, tool=TOOL):
        p = subprocess.run([sys.executable, "-IS", tool, *args], cwd=self.root,
                           capture_output=True, text=True, timeout=30)
        if error:
            self.assertNotEqual(p.returncode, 0, p.stdout)
            self.assertIn(error, p.stderr)
            return
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def capture(self, **kwargs):
        return self.run_tool("capture", self.project, self.dest, *self.options, **kwargs)

    def test_portable_snapshot_and_source_drift(self):
        names = self.run_tool("inspect", self.project)["sha256"]
        self.assertEqual(set(names), {"Desk Light.PrjPcb", "Sheets/Main.SchDoc", "Board.PcbDoc"})
        captured = self.capture()
        self.assertEqual(captured["components"]["excluded_dnp"], ["R9"])
        self.assertEqual(captured["native_checks"], "not run")
        self.assertIn("reports/drc/report.html", captured["files"])
        self.assertFalse((self.dest / "project/unrelated.txt").exists())
        manifest = self.dest / "manifest.json"
        self.capture(error="new directory")
        self.run_tool("verify", manifest, "--project", self.project)
        (self.design / "Parts.PcbLib").write_text("modified")
        self.run_tool("verify", manifest, "--project", self.project, error="Project differs")
        shutil.rmtree(self.design)
        self.run_tool("verify", manifest)
        bad = self.dest / "placements.csv"
        bad.write_text("forged\n")
        self.run_tool("verify", manifest, error="snapshot files changed")
        edited = json.loads(manifest.read_text())
        edited["sha256"][bad.name] = hashlib.sha256(bad.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(edited))
        (self.dest / "manifest.sha256").write_text(hashlib.sha256(manifest.read_bytes()).hexdigest())
        self.run_tool("verify", manifest, error="differ from the original")

    def test_metadata_changes_and_external_digest(self):
        digest = self.capture()["manifest_sha256"]
        manifest = self.dest / "manifest.json"
        self.run_tool("verify", manifest, "--expect-sha256", digest)
        record = json.loads(manifest.read_text())
        record["variant"] = "different fit"
        manifest.write_text(json.dumps(record))
        self.run_tool("verify", manifest, error="manifest changed")
        (self.dest / "manifest.sha256").write_text(hashlib.sha256(manifest.read_bytes()).hexdigest())
        self.run_tool("verify", manifest, "--expect-sha256", digest, error="expected manifest SHA-256")

    def test_reject_missing_external_and_linked_documents_without_partial_output(self):
        for path in (r"..\outside.SchDoc", r"C:\private.SchDoc", r"\\server\share\a.SchDoc", "missing.SchDoc"):
            self.project.write_text(f"[Document1]\nDocumentPath={path}\n[Document2]\nDocumentPath=Board.PcbDoc\n")
            self.capture(error="path" if path != "missing.SchDoc" else "nonempty local file")
            self.assertFalse(self.dest.exists())
        self.project.write_text("[Document1]\nDocumentPath=Linked/Main.SchDoc\n[Document2]\nDocumentPath=Board.PcbDoc\n")
        (self.design / "Linked").symlink_to(self.design / "Sheets", target_is_directory=True)
        self.capture(error="Linked project")
        self.assertFalse(self.dest.exists())

    def test_failed_conversion_is_atomic(self):
        (self.root / "pick.csv").write_text("Designator,Side\nR1,Top\n")
        self.capture(error="Center")
        self.assertFalse(self.dest.exists())

    def test_placement_variant_must_match_capture_when_reported(self):
        pick = self.root / "pick.csv"
        rows = pick.read_text().replace("Layer,Rotation", "T/B,Rotation")
        pick.write_text("Variant: Other\nUnits Used: mm\n" + rows)
        self.capture(error="Placement variant")
        self.assertFalse(self.dest.exists())
        pick.write_text("Variant: Desk\nUnits Used: mm\n" + rows)
        self.capture()

    def assembly_recipe(self):
        # Use the same small mechanical recipe as the generic procurement tests.
        recipe = self.root / "recipe"
        shutil.copytree(PLUGIN / "fixtures/sensor-enclosure", recipe)
        self.dest = recipe / "boards/release"
        digest = self.capture()["manifest_sha256"]
        (recipe / "boards/source.csv").write_text(
            'Reference,Role,Supplier,OrderCode\n"R1,R2",Pull up,Parts,00123\nU1,Measure light,Parts,00456\n')
        item = dict(parent_id="PC01", revision="B", lot=5, stack="Two layers",
                    bom="boards/release/bom.csv", placements="boards/release/placements.csv",
                    sourcing="boards/source.csv", fabrication=["boards/release/fabrication"],
                    altium="boards/release/manifest.json", altium_sha256=digest)
        return recipe, item

    def test_assembly_replays_altium_and_preserves_supplied_status(self):
        recipe, item = self.assembly_recipe()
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
        self.run_tool("verify", rebuilt / "boards/release/manifest.json", tool=rebuilt / "source/scripts/altium.py")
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
        self.assertEqual(report["inputs"]["moving"]["sha256"], manifest["sha256"]["board.step"])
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
