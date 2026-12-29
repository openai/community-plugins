"""Synthetic Designer report and plot fixtures. No native program is run."""
from hashlib import md5, sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


SCRIPTS = Path(__file__).resolve().parents[3] / "plugins/altium/scripts"
ERC = [("Filename:", "erc.html"), ("Class", "Document", "Message"), ("Successful Compile; No Violations Found.",)]
DRC = [
    ("Elapsed Time:", "00:00:02"), ("Filename:", r"C:\pcb\board.PcbDoc"), ("Warnings:", "0"),
    ("Rule Violations:", "0"), ("Warnings", "Count"), ("Total", "0"), ("Rule Violations", "Count"),
    ("Clearance Constraint (Gap=0.2mm) (All),(All)", "0"), ("Short-Circuit Constraint (Allowed=No) (All),(All)", "0"),
    ("Un-Routed Net Constraint ( (All) )", "0"), ("Total", "0"),
]
PINS = "Net,Designator,Pin\nLED,R1,1\nLED,D1,2\n"
NC = "M48\n;FILE_FORMAT=4:4\nMETRIC\n;TYPE=PLATED\nT1F00S00C0.800\n%\nT01\nX010000Y020000\nM30\n"


def html(title, rows):
    table = ""
    for row in [("Date:", "08 Dec 2026"), ("Time:", "10:10:00"), *rows]:
        table += "<tr>" + "".join(f"<td>{field}</td>" for field in row) + "</tr>"
    return f"<html><body><h1>{title}</h1><table>{table}</table></body></html>"


def gerber(role, frame="test"):
    data = (f"%FSLAX45Y45*%\n%MOMM*%\n%TF.FileFunction,{role}*%\n%TF.SameCoordinates,{frame}*%\n"
            "%TF.Part,Single*%\n%ADD10C,0.100*%\nD10*\nX100Y200D03*\n")
    if role.startswith("Plated,"):
        data = data.replace("D03*", "D02*\nD03*")
    digest = md5(data.replace("\n", "").encode(), usedforsecurity=False).hexdigest()
    return data + f"%TF.MD5,{digest}*%\nM02*\n"


class Release(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "project/p.PrjPcb"
        self.project.parent.mkdir()
        self.project.write_text("[Document1]\nDocumentPath=a.SchDoc\n[Document2]\nDocumentPath=board.PcbDoc\n")
        for name in ("a.SchDoc", "board.PcbDoc"):
            self.project.with_name(name).write_bytes(b"opaque")
        self.fab = self.root / "fab"
        self.fab.mkdir()
        for name, function in [
            ("top", "Copper,L1,Top,Signal"), ("bottom", "Copper,L2,Bot,Signal"),
            ("edge", "Profile,NP"), ("drill", "Plated,1,2,PTH,Drill"),
        ]:
            (self.fab / f"{name}.gbr").write_text(gerber(function))
        for role in ("Soldermask", "Paste", "Legend"):
            for side in ("Top", "Bot"):
                (self.fab / f"{role}-{side}.gbr").write_text(gerber(f"{role},{side}"))
        (self.root / "erc.html").write_text(html("Electrical Rule Check Report", ERC))
        (self.root / "drc.html").write_text(html("Design Rule Verification Report", DRC))
        (self.root / "parts.csv").write_text("Designator,Quantity\nR1,1\nD1,1\n")
        (self.root / "pick.csv").write_text("Designator,Mid X (mm),Mid Y (mm),Layer,Rotation\nR1,1,1,Top,0\nD1,1,2,Bottom,90\n")
        (self.root / "expected.csv").write_text(PINS.replace("LED", "/LED"))
        (self.root / "pcb.csv").write_text(PINS)
        (self.root / "schematic.net").write_text("[\nR1\nR\nR\n]\n[\nD1\nD\nD\n]\n(\nLED\nR1-1\nD1-2\n)\n")
        self.manifest = self.root / "snap/manifest.json"
        self.options = ["--project", self.project, "--expected", "expected.csv", "--schematic", "schematic.net",
                        "--pcb", "pcb.csv", "--rename", "/LED=LED"]

    def cli(self, *args, tool="altium_release.py", error=None):
        process = subprocess.run([sys.executable, "-IS", SCRIPTS / tool, *args], cwd=self.root,
                                 capture_output=True, text=True, timeout=20)
        if error:
            self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
            self.assertIn(error, json.loads(process.stderr)["error"])
            self.assertFalse((self.root / "out").exists())
            return
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads(process.stdout)

    def capture(self, *extra):
        result = self.cli("capture", self.project, "snap", "--revision", "B", "--variant", "Base",
                          "--designer-version", "synthetic", "--origin", "board", "--bom", "parts.csv",
                          "--placements", "pick.csv", "--erc", "erc.html", "--drc", "drc.html",
                          "--fabrication", "fab", *extra, tool="altium.py")
        self.options.extend(["--expect-sha256", result["manifest_sha256"]])

    def export(self, error=None, dest="out"):
        return self.cli("export", self.manifest, dest, *self.options, "--layers", "2", error=error)

    def test_verified_package_is_reproducible_and_excludes_sources(self):
        self.capture()
        check = self.cli("verify", self.manifest, *self.options)
        self.assertEqual(check["native_checks"], "not run")
        self.assertEqual(check["checks"]["pcb"]["observed"]["pins"], 2)
        self.assertNotIn("fabrication", check["checks"])
        first = self.export()
        self.assertEqual(first, self.export(dest="again"))
        out = self.root / "out"
        self.assertEqual(sha256((out / "manifest.json").read_bytes()).hexdigest(), first["manifest_sha256"])
        self.assertEqual({p.name for p in out.iterdir()}, {"manifest.json", "bom.csv", "placements.csv", "fabrication.zip"})
        with ZipFile(out / "fabrication.zip") as archive:
            self.assertEqual(set(archive.namelist()), {p.name for p in self.fab.iterdir()})
            for p in self.fab.iterdir():
                self.assertEqual(p.read_bytes(), archive.read(p.name))

    def test_rejects_erc_finding_even_alongside_success(self):
        (self.root / "erc.html").write_text(html("Electrical Rule Check Report", ERC + [("Warning", "a", "finding")]))
        self.capture()
        self.export("Electrical Rule Check")

    def test_rejects_waivers(self):
        (self.root / "drc.html").write_text(html("Design Rule Verification Report", DRC[:4] +
                                                [("Waived Violations:", "50")] + DRC[4:]))
        self.capture()
        self.export("waived")

    def test_rejects_partial_unrouted_rule(self):
        (self.root / "drc.html").write_text(html("Design Rule Verification Report", DRC).replace("( (All) )", "( (GND) )"))
        self.capture()
        self.export("Un-Routed")

    def test_rejects_permitted_shorts(self):
        path = self.root / "drc.html"
        path.write_text(path.read_text().replace("Allowed=No", "Allowed=Yes"))
        self.capture()
        self.export("permits shorts")

    def test_rejects_different_board(self):
        (self.root / "drc.html").write_text(html("Design Rule Verification Report", DRC).replace("board.PcbDoc", "old.PcbDoc"))
        self.capture()
        self.export("this PCB")

    def test_rejects_mismatched_pins_and_aliased_inputs(self):
        self.capture()
        (self.root / "pcb.csv").write_text(PINS.replace("D1,2", "D1,1"))
        self.export("pcb pin mismatch")
        self.options[self.options.index("pcb.csv")] = "expected.csv"
        self.export("separate files")

    def test_rejects_unknown_component(self):
        for name in ("expected.csv", "pcb.csv", "schematic.net"):
            p = self.root / name
            p.write_text(p.read_text().replace("D1", "U1"))
        self.capture()
        self.export("absent from the BOM")

    def test_rejects_tampering_and_changed_project(self):
        self.capture()
        board = self.project.with_name("board.PcbDoc")
        board.write_bytes(b"changed")
        self.export("Project differs")
        board.write_bytes(b"opaque")
        (self.root / "snap/fabrication/top.gbr").write_text("changed")
        self.export("snapshot files changed")

    def test_rejects_bad_checksum(self):
        (self.fab / "top.gbr").write_text(gerber("Copper,L1,Top").replace("X100", "X999"))
        self.capture()
        self.export("checksum")

    def test_rejects_missing_profile(self):
        (self.fab / "edge.gbr").unlink()
        self.capture()
        self.export("Missing Gerber")

    def test_rejects_mixed_coordinate_identifiers(self):
        (self.fab / "top.gbr").write_text(gerber("Copper,L1,Top", "other"))
        self.capture()
        self.export("coordinate identifiers")

    def test_nc_drill_and_step(self):
        (self.fab / "drill.gbr").unlink()
        (self.fab / "holes.TXT").write_text(NC)
        (self.root / "sample.stp").write_text("ISO-10303-21;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n")
        self.capture("--step", "sample.stp")
        self.export()
        self.assertTrue((self.root / "out/board.step").is_file())

    def test_undefined_drill_tool(self):
        (self.fab / "drill.gbr").unlink()
        (self.fab / "holes.TXT").write_text(NC.replace("T01", "T05"))
        self.capture()
        self.export("undefined NC")

    def test_rejects_drilling_before_selection(self):
        (self.fab / "drill.gbr").unlink()
        (self.fab / "holes.TXT").write_text(NC.replace("T01", "X10Y20\nT01"))
        self.capture()
        self.export("active NC drill tool")

    def test_rejects_drilling_after_deselection(self):
        (self.fab / "drill.gbr").unlink()
        (self.fab / "holes.TXT").write_text(NC.replace("M30", "T00\nX30Y40\nT01\nM30"))
        self.capture()
        self.export("active NC drill tool")

    def test_rejects_modal_hit_without_tool(self):
        (self.fab / "drill.gbr").unlink()
        (self.fab / "holes.TXT").write_text(NC.replace("M30", "T00\nY40\nM30"))
        self.capture()
        self.export("active NC drill tool")

    def test_rejects_program_end_before_more_hits(self):
        (self.fab / "drill.gbr").unlink()
        (self.fab / "holes.TXT").write_text(NC.replace("M30", "M30\nX30Y40\nM30"))
        self.capture()
        self.export("NC drill command")

    def test_rejects_positioning_without_a_drill_hit(self):
        (self.fab / "drill.gbr").unlink()
        (self.fab / "holes.TXT").write_text(NC.replace("X010000", "G00X010000"))
        self.capture()
        self.export("NC drill command")

    def test_rejects_incomplete_first_hit_even_with_later_full_coordinates(self):
        (self.fab / "drill.gbr").unlink()
        (self.fab / "holes.TXT").write_text(NC.replace("T01", "T01\nX10"))
        self.capture()
        self.export("both X and Y")

    def test_rejects_changing_units_in_drill_program(self):
        (self.fab / "drill.gbr").unlink()
        (self.fab / "holes.TXT").write_text(NC.replace("T01", "M72\nT01"))
        self.capture()
        self.export("NC drill command")

    def test_nc_reselection_and_modal_coordinates(self):
        (self.fab / "drill.gbr").unlink()
        program = NC.replace("%\n", "T02C1.000\n%\nG90\nM71\nG05\n")
        program = program.replace("M30", "X+12.3\nT00\n; second tool\nT2\nX0Y-1.5\nY3\nT00\nM30")
        (self.fab / "holes.TXT").write_text(program)
        self.capture()
        self.export()
        with ZipFile(self.root / "out/fabrication.zip") as archive:
            self.assertEqual(archive.read("holes.TXT"), (self.fab / "holes.TXT").read_bytes())

    def test_rejects_zero_drill_size(self):
        (self.fab / "drill.gbr").unlink()
        (self.fab / "holes.TXT").write_text(NC.replace("0.800", "0.000"))
        self.capture()
        self.export("drill definition")

    def test_mixed_drill_sources(self):
        (self.fab / "holes.TXT").write_text(NC)
        self.capture()
        self.export("either X2 drills or NC")

    def test_reject_risky_destination(self):
        self.capture()
        self.export("outside", "project/nested")
        self.assertFalse((self.root / "project/nested").exists())


if __name__ == "__main__":
    unittest.main()
