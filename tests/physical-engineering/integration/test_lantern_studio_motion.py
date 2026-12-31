"""Recompute the Studio walkthrough decisions from the installed data, without solvers."""
import csv
import math
from pathlib import Path
import unittest


EXAMPLE = Path(__file__).resolve().parents[3] / "plugins/physical-engineering/references/lantern-65-studio"


class LanternStudioMotion(unittest.TestCase):
    def test_released_controller(self):
        with (EXAMPLE / "placements.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        parts = {row["reference"]: row for row in rows}
        self.assertEqual(len(rows), 46)
        self.assertEqual(len(parts), 46)
        self.assertEqual({row["side"] for row in rows}, {"Top"})
        self.assertEqual(len({row["order_code"] for row in rows}), 17)
        self.assertEqual((parts["U2"]["mpn"], parts["U2"]["order_code"]), ("ICM-42688-P", "C1850418"))
        self.assertEqual((float(parts["U2"]["x_mm"]), float(parts["U2"]["y_mm"])), (-0.9, -10.2))

    def test_peak_and_sustained_recovery(self):
        with (EXAMPLE / "motion.csv").open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            rows = list(reader)
        self.assertEqual([int(row["time_ms"]) for row in rows], list(range(4000, 8001)))
        for engine, peak in (("mujoco", 23.846), ("isaac", 23.851)):
            with self.subTest(engine=engine):
                samples = [
                    tuple(float(row[f"{engine}_{field}"]) for field in ("error_mm", "speed_mm_s", "attitude_deg"))
                    for row in rows
                ]
                self.assertTrue(all(math.isfinite(x) and x >= 0 for sample in samples for x in sample))
                index = max(range(4000), key=lambda i: samples[i][0])
                self.assertEqual(index + 4000, 4360)
                self.assertAlmostEqual(samples[index][0], peak, places=3)
                last_bad = max(
                    ms for ms, (error, speed, angle) in enumerate(samples[100:], 4100)
                    if error >= 10 or speed >= 20 or angle >= 2
                )
                self.assertEqual(last_bad + 1 - 4100, 926)
                self.assertLess(samples[last_bad - 4000][0], 10)
                self.assertGreaterEqual(samples[last_bad - 4000][1], 20)
