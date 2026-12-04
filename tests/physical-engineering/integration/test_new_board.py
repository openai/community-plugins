"""Run the shipped blank-board walkthrough with a clean project and real KiCad."""
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

import build123d as bd


PLUGIN = Path(__file__).resolve().parents[3] / "plugins/physical-engineering"


@unittest.skipUnless(os.environ.get("PE_KICAD_CLI") and os.environ.get("PE_KICAD_PYTHON")
                     and sys.platform == "darwin", "Requires the KiCad 9.0.2 macOS bundle")
class NewBoard(unittest.TestCase):
    def test_walkthrough_from_empty_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plugin = root / "installed plugin"
            example = plugin / "references/new-board"
            shutil.copytree(PLUGIN / "references/new-board", example)
            (plugin / "scripts").mkdir()
            for name in ("board.py", "circuit.py"):
                shutil.copyfile(PLUGIN / "scripts" / name, plugin / "scripts" / name)
            installed = {p: p.read_bytes() for p in plugin.rglob("*") if p.is_file()}
            guide = (example / "README.md").read_text()
            # Supply the same tools as CI instead of assuming the example install location.
            commands = re.findall(r"```sh\n(.*?)```", guide.split("## Create the project")[1], re.S)
            self.assertEqual(len(commands), 3)
            result = subprocess.run(["sh", "-eu", "-c", "\n".join(commands)], cwd=root,
                                    env={**os.environ, "PE_PLUGIN": str(plugin), "PE_PYTHON": sys.executable},
                                    capture_output=True, text=True, timeout=360)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual({p: p.read_bytes() for p in plugin.rglob("*") if p.is_file()}, installed)
            study = root / "indicator-study"
            sheet = json.loads((study / "wired/reports/manifest.json").read_text())
            self.assertEqual(sheet["verified_pin_sets"]["/LED_A"], [["D1", "2"], ["R1", "2"]])
            for count, name in enumerate(("VCC", "LED_A", "RETURN")):
                route = json.loads((study / f"routed-{name}/reports/manifest.json").read_text())
                self.assertEqual(route["drc_before"]["unconnected_items"], 3 - count)
                self.assertEqual(route["drc_after"]["unconnected_items"], 2 - count)
            release = study / "release"
            for name in ("checks", "release"):
                report = json.loads((study / name / "manifest.json").read_text())
                self.assertEqual(report["status"], "pass")
                self.assertEqual(report["checks"]["erc"]["violations"], 0)
                self.assertEqual(report["checks"]["drc"], dict(violations=0, unconnected_items=0, schematic_parity=0))
            for name in ("bom.csv", "placements.csv"):
                with (release / name).open(encoding="utf-8-sig", newline="") as stream:
                    self.assertEqual(sorted(row[0] for row in list(csv.reader(stream))[1:]), ["D1", "J1", "R1"])
            with ZipFile(release / "fabrication.zip") as plots:
                self.assertIsNone(plots.testzip())
                self.assertTrue(any(name.endswith(".drl") for name in plots.namelist()))
            model = bd.import_step(release / "board.step")
            self.assertEqual(len(model.solids()), 4)
            self.assertAlmostEqual(model.bounding_box().size.X, 24, places=4)
            self.assertAlmostEqual(model.bounding_box().size.Y, 14, places=4)

            # Only after KiCad finishes independently, exercise the portable
            # qualification kit against its real XML. Designer runs separately.
            with self.subTest("Altium test kit"):
                builder = Path(__file__).resolve().parents[1] / "support/altium_kit.py"
                kit = root / "kit.zip"
                result = subprocess.run([sys.executable, "-IS", builder, study, kit],
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                with ZipFile(kit) as archive:
                    self.assertIsNone(archive.testzip())
                    self.assertIn(".agents/plugins/marketplace.json", archive.namelist())
                    guide = archive.read("START-HERE.md").decode()
                    for link in re.findall(r"\]\(([^:)]+)\)", guide):
                        self.assertIn(link, archive.namelist())
                    archive.extractall(root / "kit")
                compare = [sys.executable, "-IS", root / "kit/plugins/physical-engineering/scripts/altium.py",
                           "compare-nets", study / "wired/reports/after.xml", root / "kit/control/expected.csv"]
                diff = subprocess.run(compare, capture_output=True, text=True, timeout=30)
                self.assertEqual(diff.returncode, 0, diff.stderr + diff.stdout)
                self.assertEqual(json.loads(diff.stdout)["expected"]["pins"], 6)
