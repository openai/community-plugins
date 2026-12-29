"""Exercise the isolated Altium archive, plus optional native KiCad import parity."""
from hashlib import sha256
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


SUITE = Path(__file__).resolve().parents[1]
REPO = SUITE.parents[1]
BUILDER = SUITE / "support/altium_kit.py"


class ImportKit(unittest.TestCase):
    def build_kit(self, root, *args):
        kit = root / "kit.zip"
        cmd = [sys.executable, "-IS", BUILDER, *args]
        result = subprocess.run([*cmd, kit], cwd=root, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt["sha256"], sha256(kit.read_bytes()).hexdigest())
        second = root / "repeat.zip"
        subprocess.run([*cmd, second], cwd=root, check=True, capture_output=True, timeout=30)
        self.assertEqual(kit.read_bytes(), second.read_bytes())
        with ZipFile(kit) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(receipt["files"], len(archive.namelist()))
            catalog = json.loads(archive.read(".agents/plugins/marketplace.json"))
            self.assertEqual(catalog["name"], "altium-preview")
            self.assertEqual([entry["name"] for entry in catalog["plugins"]], ["altium"])
            self.assertEqual(catalog["plugins"][0]["source"], {"source": "local", "path": "./plugins/altium"})
            package = {name for name in archive.namelist() if name.startswith("plugins/")}
            files = subprocess.check_output(["git", "ls-files", "-z", "--", "plugins/altium"], cwd=REPO)
            self.assertEqual(package, set(files.decode().split("\0")) - {""})
            for name in package:
                self.assertEqual(archive.read(name), (REPO / name).read_bytes())
            guide = archive.read("START-HERE.md").decode()
            for link in re.findall(r"\]\(([^:)]+)\)", guide):
                self.assertIn(link, archive.namelist())
            archive.extractall(root / "kit")
        offline = [sys.executable, "-IS", root / "kit/check_kit.py"]
        prep = subprocess.run(offline, cwd=root, capture_output=True, text=True, timeout=60)
        self.assertEqual(prep.returncode, 0, prep.stderr + prep.stdout)
        self.assertIn("Offline preparation passed", prep.stdout)
        return offline

    def test_repeatable_standalone_kit_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            offline = self.build_kit(root)
            self.assertFalse((root / "kit/control/kicad").exists())
            placed = root / "kit/import/placed/Design.sch"
            placed.write_bytes(placed.read_bytes() + b" ")
            changed = subprocess.run(offline, cwd=root, capture_output=True, text=True, timeout=60)
            self.assertNotEqual(changed.returncode, 0)
            self.assertIn("placed/Design.sch differs", changed.stderr)

    def test_extracted_kit_stages_each_plan_once_without_claiming_native_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.build_kit(root)
            kit = root / "kit"
            board = root / "placed/Indicator.PcbDoc"
            board.parent.mkdir()
            board.write_bytes(b"opaque board for staging only")
            # Use the EAGLE spelling, without changing the slash-prefixed control.
            control = json.loads((kit / "control/route.json").read_bytes())
            plan = root / "route.json"
            plan.write_text(json.dumps(dict(control, net="LED_A")), encoding="utf-8")
            for action, source in (("route", plan), ("layout", kit / "import/routed/layout.json")):
                with self.subTest(action=action):
                    dest = root / (action + "-review")
                    scripts = kit / "plugins/altium/scripts"
                    cmd = [sys.executable, "-IS", scripts / f"altium_{action}.py", board, source, dest]
                    run = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=15)
                    self.assertEqual(run.returncode, 0, run.stderr + run.stdout)
                    result = json.loads(run.stdout)
                    self.assertEqual(result["native_checks"], "not run")
                    self.assertEqual((dest / result["board"]).read_bytes(), board.read_bytes())
                    self.assertIn("LED_A", (dest / result["request"]).read_text().splitlines())
                    script = action.title() + ".pas"
                    self.assertEqual((dest / script).read_bytes(), (scripts / "altium_designer" / script).read_bytes())
                    repeat = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=15)
                    self.assertNotEqual(repeat.returncode, 0)
                    self.assertEqual(json.loads((dest / "prepared.json").read_bytes())["board"], result["board"])

    @unittest.skipUnless(os.environ.get("PE_KICAD_CLI") and os.environ.get("PE_KICAD_PYTHON")
                         and sys.platform == "darwin", "Requires the KiCad 9.0.2 macOS bundle")
    def test_kicad_import_parity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plugin = REPO / "plugins/physical-engineering"
            guide = (plugin / "references/new-board/README.md").read_text(encoding="utf-8")
            commands = re.findall(r"```sh\n(.*?)```", guide.split("## Create the project")[1], re.S)
            self.assertEqual(len(commands), 3)
            result = subprocess.run(["sh", "-eu", "-c", "\n".join(commands)], cwd=root,
                                    env={**os.environ, "PE_PLUGIN": str(plugin), "PE_PYTHON": sys.executable},
                                    capture_output=True, text=True, timeout=360)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            study = root / "indicator-study"
            self.build_kit(root, study)
            for name in ("board.step", "bom.csv", "placements.csv"):
                self.assertEqual((root / "kit/control" / name).read_bytes(), (study / "release" / name).read_bytes())
            compare = [sys.executable, "-IS", root / "kit/plugins/altium/scripts/altium.py",
                       "compare-nets", study / "wired/reports/after.xml", root / "kit/control/expected.csv"]
            diff = subprocess.run(compare, capture_output=True, text=True, timeout=30)
            self.assertEqual(diff.returncode, 0, diff.stderr + diff.stdout)
            self.assertEqual(json.loads(diff.stdout)["expected"]["pins"], 6)
            for mode in ("placed", "routed"):
                with self.subTest(mode=mode):
                    self.check_imported_board(root, study, mode)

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
