"""Exercise the downloadable Studio fit study from a relocated project."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import build123d as bd


ROOT = Path(__file__).resolve().parents[3]
EXAMPLE = ROOT / "docs/media/physical-engineering/lantern-65-studio/fit"
PLUGIN = ROOT / "plugins/physical-engineering"


class LanternStudioFit(unittest.TestCase):
    def test_installed_frame_and_three_laminates(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "Studio study"
            project.mkdir()
            for name in ("run.py", "outlines.zip"):
                shutil.copyfile(EXAMPLE / name, project / name)
            output = project / "fit results"
            command = [sys.executable, "-B", project / "run.py", "--plugin", PLUGIN, "--out", output]
            env = dict(os.environ, PE_RUNTIME=os.environ.get("PE_RUNTIME", sys.prefix))
            result = subprocess.run(command, cwd=tmp, env=env, capture_output=True, text=True, timeout=600)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            rows = json.loads((output / "summary.json").read_text())
            self.assertEqual(set(rows), {"square", "round", "release"})
            holes = None
            for label, gap, count, volume in [
                ("square", 0.0, 8, 1.065456),
                ("round", 0.558363, 0, 0.0),
                ("release", 1.6, 0, 0.0),
            ]:
                with self.subTest(board=label):
                    row = rows[label]
                    self.assertEqual(row["status"], "fail" if count else "pass")
                    self.assertEqual(row["minimum_mm"], 0.50)
                    self.assertAlmostEqual(row["measured_mm"], gap, places=5)
                    self.assertEqual(row["overlap_count"], count)
                    self.assertAlmostEqual(row["pairwise_overlap_mm3"], volume, places=5)
                    self.assertTrue((output / label / "fit.step").is_file())
                    self.assertEqual((output / label / "interference.step").exists(), bool(count))

                    # Check the common drilling pattern independently of the fit outcome.
                    board = bd.import_step(output / "inputs" / f"{label}.step")
                    self.assertAlmostEqual(board.bounding_box().size.Z, 0.8, places=5)
                    face = max(board.faces(), key=lambda item: item.area)
                    boxes = [wire.bounding_box() for wire in face.inner_wires()]
                    pattern = sorted((round(box.center().X, 6), round(box.center().Y, 6),
                                      round(box.size.X, 6), round(box.size.Y, 6)) for box in boxes)
                    self.assertEqual(len(pattern), 71)
                    self.assertEqual([(x, y) for x, y, w, h in pattern if w == h == 3],
                                     [(-18.384776, 0), (0, -18.384776), (0, 18.384776), (18.384776, 0)])
                    if holes is None:
                        holes = pattern
                    self.assertEqual(pattern, holes)
            collision = bd.import_step(output / "square/interference.step")
            self.assertEqual(len(collision.solids()), 8)
            self.assertAlmostEqual(collision.volume, rows["square"]["pairwise_overlap_mm3"], places=5)
