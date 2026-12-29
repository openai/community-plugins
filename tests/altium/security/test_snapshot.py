"""Portable export contract. Opaque bytes exercise preservation, never native Designer."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[3] / "plugins/altium/scripts/altium.py"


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

    def test_variant_columns_must_agree_with_capture_and_replay(self):
        bom, pick = self.root / "bom.csv", self.root / "pick.csv"
        bom.write_text('Designator,Qty,Variant\n"R1,R2",2,Desk\nU1,1,Field\n')
        self.capture(error="BOM variant")
        self.assertFalse(self.dest.exists())
        bom.write_text(bom.read_text().replace("Field", "Desk"))
        rows = ("Designator,Center-X(mm),Center-Y(mm),Layer,Rotation,Variant\n"
                "U1,-4,5,Bottom,270,Desk\nR1,1,2,Top,90,Field\nR2,2,3,Top,0,\n")
        pick.write_text("Variant: Desk\n" + rows)
        self.capture(error="Placement variant")
        self.assertFalse(self.dest.exists())

        # A version-control revision in the report need not be the project revision.
        pick.write_text("Revision: 12345\n" + rows.replace("Field", "Desk"))
        self.capture()
        manifest = self.dest / "manifest.json"
        record = json.loads(manifest.read_text())
        record["variant"] = "Field"
        manifest.write_text(json.dumps(record))
        (self.dest / "manifest.sha256").write_text(hashlib.sha256(manifest.read_bytes()).hexdigest())
        self.run_tool("verify", manifest, error="BOM variant")
