"""Check the installed two-way material comparison on the actual placed STEP fixtures."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import unittest

PACKAGE = Path(__file__).resolve().parents[2] / "plugins/siemens-nx"
EXAMPLE = PACKAGE / "examples/port-shift"
COMPARE = PACKAGE / "runtime/compare_solids.py"


@unittest.skipUnless(os.environ.get("SIEMENS_NX_FIT_PYTHON"), "Optional OCCT fit runtime")
class SolidComparison(unittest.TestCase):
    def compare(self, before, after):
        paths = [EXAMPLE / f"step/panel-{name}.step" for name in (before, after)]
        proc = subprocess.run([os.environ["SIEMENS_NX_FIT_PYTHON"], "-I", "-B", COMPARE, *paths],
                              capture_output=True, text=True, timeout=120, check=True)
        result = json.loads(proc.stdout)
        files = json.loads((EXAMPLE / "cases.json").read_bytes())["files"]
        for role, path in zip(("before", "after"), paths):
            reference = files["step/" + path.name]
            self.assertEqual(result[role + "_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(result[role + "_sha256"], reference["sha256"])
            self.assertAlmostEqual(result[role + "_volume_mm3"], reference["volume_mm3"], places=5)
        return result

    def test_coincident_shifted_and_wider_solids(self):
        for before, after, removed, added in (
                ("a", "a", 0, 0), ("b", "b", 0, 0),
                ("a", "contact", 8, 8), ("a", "limit", 16, 16), ("a", "b", 32, 32),
                ("a", "wide", 48, 0), ("wide", "a", 0, 48)):
            with self.subTest(before=before, after=after):
                result = self.compare(before, after)
                self.assertAlmostEqual(result["removed_mm3"], removed, places=5)
                self.assertAlmostEqual(result["added_mm3"], added, places=5)
                self.assertAlmostEqual(result["before_volume_mm3"] - removed,
                                       result["after_volume_mm3"] - added, places=5)
                for key, value in (("removed", removed), ("added", added)):
                    regions = result[key + "_regions"]
                    self.assertEqual(len(regions), result[key + "_count"])
                    self.assertAlmostEqual(sum(r["volume_mm3"] for r in regions), value, places=5)


if __name__ == "__main__":
    unittest.main()
