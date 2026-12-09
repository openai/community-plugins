"""Check real STEP geometry against the independently measured assembly trial."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import build123d as bd


LAB = (Path(__file__).resolve().parents[3] / "plugins/physical-engineering"
       / "references/lantern-65-studio/revision")


class LanternRevision(unittest.TestCase):
    def test_rebuilds_and_preserves_each_attempt(self):
        stages = json.loads((LAB / "verification.json").read_text())["stages"]
        self.assertEqual([stage["passed"] for stage in stages], [False, False, True])
        with tempfile.TemporaryDirectory() as tmp:
            design = Path(tmp) / "design.json"
            candidate = json.loads((LAB / "design.json").read_text())
            for index, stage in enumerate(stages):
                if index == 1:
                    candidate["guard_inner_radius_mm"] += 0.25
                if index == 2:
                    candidate["lead_bend_z_mm"] -= 0.52
                design.write_text(json.dumps(candidate))
                out = Path(tmp) / f"attempt {index}"
                command = [sys.executable, "-I", "-B", LAB / "check.py", design, out]
                result = subprocess.run(command, cwd=tmp, capture_output=True, text=True, timeout=600)
                self.assertEqual(result.returncode, 0 if stage["passed"] else 2, result.stdout + result.stderr)
                self.assertEqual(json.loads((out / "design.json").read_text()), candidate)
                summary = json.loads((out / "summary.json").read_text())
                sweep, lead = summary["sweep"], summary["lead"]
                self.assertEqual(sweep["minimum_mm"], 0.80)
                self.assertEqual(sweep["status"], "fail" if index == 0 else "pass")
                self.assertAlmostEqual(sweep["measured_mm"],
                                       stage["guards"]["clearance_after_allowances_mm"]["FL"], places=6)
                self.assertEqual(lead["status"], "fail" if index == 1 else "pass")
                self.assertAlmostEqual(lead["pairwise_overlap_mm3"],
                                       stage["boost_wire_to_frame"]["intersection_mm3"], places=8)
                clash = out / "lead/interference.step"
                self.assertEqual(clash.exists(), index == 1)
                if clash.exists():
                    self.assertAlmostEqual(bd.import_step(clash).volume, 0.00250489, places=8)
                if index == 2:
                    # The nearest full-frame surface is outside this isolated guard.
                    self.assertAlmostEqual(lead["measured_mm"], 0.294626, places=6)
            first = Path(tmp) / "attempt 0"
            original = (first / "summary.json").read_bytes()
            result = subprocess.run([*command[:-1], first], cwd=tmp, capture_output=True, text=True, timeout=60)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("new directory", result.stderr)
            self.assertEqual((first / "summary.json").read_bytes(), original)
