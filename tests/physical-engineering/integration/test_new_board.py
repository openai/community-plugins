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
    def check_access(self, plugin, study):
        guide = (plugin / "references/indicator-enclosure.md").read_text()
        blocks = re.findall(r"^```sh\n(.*?)^```$", guide, re.M | re.S)
        # Keep the shell function between steps and require both intended
        # failures to be measured failures (2), never an incomplete check (1).
        commands = []
        for block, expected in zip(blocks, [0, 0, 2, 0, 2, 0, 0], strict=True):
            commands.append(block if not expected else f'rc=0\n{block.rstrip()} || rc=$?\ntest "$rc" -eq 2\n')
        env = {**os.environ, "PE_PLUGIN": str(plugin), "PE_RUNTIME": os.environ.get("PE_RUNTIME", sys.prefix)}
        result = subprocess.run(["sh", "-eu", "-c", "\n".join(commands)], cwd=study, env=env,
                                capture_output=True, text=True, timeout=240)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        access = study / "access"
        for case, passed, gap in [("bare", False, .365), ("raised", True, .865), ("blocked", False, 0),
                                  ("board-clear", True, 2.43721665), ("plug-clear", True, .55)]:
            report = json.loads((access / case / "fit.json").read_text())
            summary = report["summary"]
            self.assertEqual(summary["status"], "pass" if passed else "fail", case)
            self.assertEqual(summary["minimum_mm"], .5)
            self.assertAlmostEqual(summary["measured_mm"], gap, places=5, msg=case)
            self.assertEqual((access / case / "interference.step").exists(), case == "blocked")
            if case in ("bare", "raised", "board-clear"):
                self.assertIn("PinHeader", report["pairs"][0]["fixed"])
        interference = bd.import_step(access / "blocked/interference.step")
        self.assertAlmostEqual(interference.volume, 4.3 * 7.3 * 1, places=5)
        record = json.loads((study / "inputs/records/cover-access.json").read_text())
        self.assertIn("release/board.step", record["inputs"])
        self.assertEqual(set(record["outputs"]), {"access/board-clear/fit.json", "access/plug-clear/fit.json"})

    def test_return_route_after_moving_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plugin = root / "plugin"
            shutil.copytree(PLUGIN, plugin)
            example = plugin / "references/new-board"
            script = example / "indicator.py"
            source = script.read_text()
            self.assertEqual(source.count("(103, 84, 0)"), 1)
            script.write_text(source.replace("(103, 84, 0)", "(104.27, 84, 0)"))
            guide = (example / "README.md").read_text().split("## Create the project")[1]
            commands = re.findall(r"```sh\n(.*?)```", guide, re.S)
            result = subprocess.run(["sh", "-eu", "-c", "\n".join(commands[:2])], cwd=root,
                                    env={**os.environ, "PE_PLUGIN": str(plugin), "PE_PYTHON": sys.executable},
                                    capture_output=True, text=True, timeout=180)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            study = root / "indicator-study"
            plan = json.loads((study / "RETURN.json").read_text())
            self.assertEqual(plan["path_mm"][-2], [106.73, 89])
            report = json.loads((study / "routed-RETURN/reports/manifest.json").read_text())
            self.assertEqual(report["drc_after"]["unconnected_items"], 0)

    def test_walkthrough_from_empty_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plugin = root / "installed plugin"
            example = plugin / "references/new-board"
            shutil.copytree(PLUGIN, plugin)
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
            with self.subTest("Connector access on the exported board"):
                self.check_access(plugin, study)
                self.assertEqual({p: p.read_bytes() for p in plugin.rglob("*") if p.is_file()}, installed)
