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

    def check_imported_board(self, root, study, mode):
        # Run the independent EAGLE reader in KiCad's bundled Python. The importer
        # can create a rules file alongside its input, so work on a separate copy.
        source = root / "kit/import" / mode / "Design.brd"
        board = root / f"{mode}.kicad_pcb"
        native = study / "routed-RETURN/project/indicator.kicad_pcb"
        shutil.copyfile(source, root / "Design.brd")
        program = """
import json, pcbnew as pcb, sys

def geometry(board):
    edges = []
    for drawing in board.GetDrawings():
        if drawing.GetLayer() != pcb.Edge_Cuts:
            continue
        a, b = drawing.GetStart(), drawing.GetEnd()
        if drawing.GetShape() == pcb.SHAPE_T_RECT:
            c, d = pcb.VECTOR2I(b.x, a.y), pcb.VECTOR2I(a.x, b.y)
            edges.extend(((a, c), (c, b), (b, d), (d, a)))
        elif drawing.GetShape() == pcb.SHAPE_T_SEGMENT:
            edges.append((a, b))
        else:
            raise ValueError("Expected the indicator's rectangular outline")
    # Normalize to the lower-left outline centerline, preserving exact integer nm.
    left = min(v.x for edge in edges for v in edge)
    bottom = max(v.y for edge in edges for v in edge)
    def xy(point):
        return point.x - left, bottom - point.y
    def segment(a, b):
        return sorted((xy(a), xy(b)))
    def net(item):
        return item.GetNetname().removeprefix("/")
    return dict(layers=board.GetCopperLayerCount(), outline=sorted(segment(*e) for e in edges),
                pads=sorted((fp.GetReference(), pad.GetNumber(), net(pad), xy(pad.GetPosition()),
                             pad.GetSize().x, pad.GetSize().y, pad.GetShape(), pad.GetAttribute(),
                             pad.GetDrillSize().x, pad.GetDrillSize().y, pad.IsOnLayer(pcb.F_Cu),
                             pad.IsOnLayer(pcb.B_Cu)) for fp in board.GetFootprints() for pad in fp.Pads()),
                radii=sorted((fp.GetReference(), pad.GetNumber(), pad.GetRoundRectCornerRadius())
                             for fp in board.GetFootprints() for pad in fp.Pads()
                             if pad.GetShape() == pcb.PAD_SHAPE_ROUNDRECT),
                tracks=sorted((net(t), t.GetLayer(), t.GetWidth(), segment(t.GetStart(), t.GetEnd()))
                              for t in board.GetTracks()))

control = geometry(pcb.LoadBoard(sys.argv[1]))
imported = pcb.PCB_IO_MGR.Load(pcb.PCB_IO_MGR.EAGLE, sys.argv[2])
if not pcb.SaveBoard(sys.argv[3], imported, True):
    raise RuntimeError("Could not save the imported EAGLE board")
print(json.dumps([control, geometry(pcb.LoadBoard(sys.argv[3]))]))
"""
        env = {**os.environ, "KICAD_CONFIG_HOME": str(study / "settings")}
        result = subprocess.run([env["PE_KICAD_PYTHON"], "-IB", "-c", program, native, root / "Design.brd", board],
                                capture_output=True, text=True, cwd=root, env=env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        control, imported = json.loads(result.stdout)
        self.assertEqual((control["layers"], len(control["outline"]), len(control["pads"]),
                          len(control["tracks"])), (2, 4, 6, 6))
        # EAGLE expresses roundness as an integer percentage of half the shorter side.
        radii = control.pop("radii")
        self.assertEqual(len(radii), 4)
        for want, got in zip(radii, imported.pop("radii"), strict=True):
            self.assertEqual(want[:2], got[:2])
            self.assertAlmostEqual(want[2], got[2], delta=2500)  # nm
        if mode == "placed":
            control["tracks"] = []
        self.assertEqual(imported, control)
        report = root / "import-drc.json"
        result = subprocess.run([env["PE_KICAD_CLI"], "pcb", "drc", "--severity-all", "--all-track-errors",
                                 "--format", "json", "--output", report, board],
                                capture_output=True, text=True, cwd=root, env=env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        findings = json.loads(report.read_bytes())
        self.assertEqual(findings["source"], board.name)
        self.assertEqual(findings["violations"], [])
        opens = findings["unconnected_items"]
        if mode == "placed":
            self.assertEqual(len(opens), 3)
            names = [re.findall(r"\[(.*?)\]", item["description"]) for gap in opens for item in gap["items"]]
            self.assertCountEqual(names, [["VCC"], ["LED_A"], ["RETURN"]] * 2)
        else:
            self.assertEqual(opens, [])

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
                offline = [sys.executable, "-IS", root / "kit/check_kit.py"]
                prep = subprocess.run(offline, capture_output=True, text=True, timeout=60)
                self.assertEqual(prep.returncode, 0, prep.stderr + prep.stdout)
                self.assertIn("Offline preparation passed", prep.stdout)
                placed = root / "kit/import/placed/Design.sch"
                placed.write_bytes(placed.read_bytes() + b" ")
                changed = subprocess.run(offline, capture_output=True, text=True, timeout=60)
                self.assertNotEqual(changed.returncode, 0)
                self.assertIn("placed/Design.sch differs", changed.stderr)
                compare = [sys.executable, "-IS", root / "kit/plugins/physical-engineering/scripts/altium.py",
                           "compare-nets", study / "wired/reports/after.xml", root / "kit/control/expected.csv"]
                diff = subprocess.run(compare, capture_output=True, text=True, timeout=30)
                self.assertEqual(diff.returncode, 0, diff.stderr + diff.stdout)
                self.assertEqual(json.loads(diff.stdout)["expected"]["pins"], 6)
                for mode in ("placed", "routed"):
                    with self.subTest(mode=mode):
                        self.check_imported_board(root, study, mode)
            with self.subTest("Connector access on the exported board"):
                self.check_access(plugin, study)
                self.assertEqual({p: p.read_bytes() for p in plugin.rglob("*") if p.is_file()}, installed)
