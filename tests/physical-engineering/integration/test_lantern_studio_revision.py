"""Check real STEP geometry against the independently measured assembly trial."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import build123d as bd


LAB = (Path(__file__).resolve().parents[3] / "plugins/physical-engineering"
       / "references/lantern-65-studio/revision")


class LanternRevision(unittest.TestCase):
    def run_checker(self, workspace, design, out, **kwargs):
        return subprocess.run(
            [sys.executable, "-I", "-B", LAB / "check.py", design, out],
            cwd=workspace, capture_output=True, text=True, timeout=600, **kwargs,
        )

    def test_fit_processes_ignore_workspace_startup_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            marker = workspace / "startup-ran"
            (workspace / "sitecustomize.py").write_text(
                "from pathlib import Path\nPath(__file__).with_name('startup-ran').touch()\n"
            )
            result = self.run_checker(tmp, LAB / "design.json", "baseline",
                                      env={**os.environ, "PYTHONPATH": tmp})
            self.assertFalse(marker.exists())
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertTrue((workspace / "baseline/summary.json").is_file())

    def test_outputs_must_stay_in_the_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "workspace"
            workspace.mkdir()
            for out in (root / "outside", "../outside"):
                with self.subTest(out=out):
                    result = self.run_checker(workspace, LAB / "design.json", out)
                    self.assertIn("workspace", result.stderr)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse((root / "outside").exists())

    def test_refuses_dangling_output_links_and_escaping_parents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workspace = root / "workspace"
            workspace.mkdir()
            try:
                (workspace / "linked").symlink_to(workspace / "unused", target_is_directory=True)
                (workspace / "escape").symlink_to(root, target_is_directory=True)
                (workspace / "dangling").symlink_to(root / "outside", target_is_directory=True)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"Directory symlinks unavailable: {exc}")
            for out in ("linked", "dangling", "escape/outside"):
                with self.subTest(out=out):
                    result = self.run_checker(workspace, LAB / "design.json", out)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("workspace", result.stderr)
                    self.assertFalse((workspace / "unused").exists())
                    self.assertFalse((root / "outside").exists())

    def test_clearance_limit_is_inclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            design = Path(tmp) / "design.json"
            for radius, expected in ((17.72, "pass"), (17.7199, "fail")):
                with self.subTest(radius=radius):
                    design.write_text(json.dumps({"guard_inner_radius_mm": radius, "lead_bend_z_mm": 2.90}))
                    out = Path("attempts") / str(radius)
                    result = self.run_checker(tmp, design, out)
                    self.assertEqual(result.returncode, 0 if expected == "pass" else 2,
                                     result.stdout + result.stderr)
                    summary = json.loads((tmp / out / "summary.json").read_text())
                    self.assertEqual(summary["lead"]["status"], "pass")
                    self.assertEqual(summary["sweep"]["status"], expected)
                    self.assertAlmostEqual(summary["sweep"]["measured_mm"], radius - 16.92, places=7)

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
                result = self.run_checker(tmp, design, out)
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
            result = self.run_checker(tmp, design, first)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("new directory", result.stderr)
            self.assertEqual((first / "summary.json").read_bytes(), original)
