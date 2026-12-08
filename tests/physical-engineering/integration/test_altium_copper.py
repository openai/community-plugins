"""Exercise the installed design CLI, including rejection before it publishes a board."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

PLUGIN = Path(__file__).resolve().parents[3] / "plugins/physical-engineering"
EXAMPLE = PLUGIN / "references/altium-indicator"


class Copper(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.routes = json.loads((EXAMPLE / "layout.json").read_bytes())["routes"]

    def build(self, routes, error=None):
        path, output = self.root / "layout.json", self.root / "result"
        path.write_text(json.dumps({"routes": routes}))
        proc = subprocess.run([sys.executable, "-IS", PLUGIN / "scripts/altium_design.py", "build",
                               EXAMPLE / "parts.json", EXAMPLE / "wire.json", output, "--layout", path],
                              cwd=self.root, capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, 2 if error else 0, proc.stderr + proc.stdout)
        result = json.loads(proc.stdout)
        if error:
            self.assertIn(error, result["error"])
            self.assertFalse(output.exists())
            return
        self.assertEqual(result["native_checks"], "not run")
        for name, digest in result["sha256"].items():
            self.assertEqual(sha256((output / name).read_bytes()).hexdigest(), digest)
        self.assertEqual((output / "layout.json").read_bytes(), path.read_bytes())
        return {s.get("name"): s for s in ET.parse(output / "Design.brd").findall(".//signal")}

    def test_routed_pair_resolves_rotated_package_and_all_bends(self):
        signals = self.build(self.routes)
        self.assertEqual({k: len(s.findall("wire")) for k, s in signals.items()},
                         {"LED_A": 1, "VCC": 1, "RETURN": 4})
        self.assertEqual(signals["LED_A"].find("wire").get("x2"), "16.6")
        self.assertEqual([(w.get("x1"), w.get("y1"), w.get("x2"), w.get("y2"))
                          for w in signals["RETURN"].findall("wire")],
                         [("19.4", "10", "19.4", "6"), ("19.4", "6", "18.4", "5"),
                          ("18.4", "5", "5.46", "5"), ("5.46", "5", "3", "7.46")])

    def test_bottom_start_and_through_via_end_on_smd_side(self):
        route = dict(self.routes[0], layer="Bottom Layer", bends_mm=[[6, 10]],
                     vias=[{"at": 1, "hole_mm": .3, "diameter_mm": .6}])
        signals = self.build([route])
        self.assertEqual([w.get("layer") for w in signals["VCC"].findall("wire")], ["16", "1"])
        self.assertEqual(signals["VCC"].find("via").attrib,
                         dict(x="6", y="10", extent="1-16", drill="0.3", diameter="0.6"))
        self.assertIsNone(signals["LED_A"].find("wire"))

    def test_reject_wrong_contact_layer_endpoint_or_obstacle(self):
        vcc, led, ret = self.routes
        wrong = dict(vcc, path_mm=[[3, 10], [8, 10]])
        del wrong["bends_mm"]
        for routes, message in [
            ([dict(vcc, pins=[["J1", "2"], ["R1", "1"]])], "two schematic contacts"),
            ([wrong], "endpoints"),
            ([dict(vcc, bends_mm=[[3, 10]])], "Repeated"),
            ([dict(led, layer="Bottom Layer")], "Start layer"),
            ([dict(vcc, layer="Bottom Layer")], "End layer"),
            ([dict(vcc, bends_mm=[[1, .1]])], "board edge"),
            ([dict(vcc, bends_mm=[[3, 7.46]])], "RETURN"),
            ([ret, dict(vcc, bends_mm=[[7, 4]])], "RETURN"),
        ]:
            with self.subTest(routes=routes):
                self.build(routes, message)

    def test_vias_cannot_hide_in_a_foreign_pad_or_overlap_drills_on_the_same_net(self):
        vcc, _, ret = self.routes
        def vias(count):
            return [{"at": i + 1, "hole_mm": .3, "diameter_mm": .6} for i in range(count)]

        self.build([dict(vcc, layer="Bottom Layer", vias=vias(3),
                         bends_mm=[[16.6, 9.65], [16.6, 10.35], [7.8, 11.3]])], "LED_A")
        self.build([dict(ret, vias=vias(2), bends_mm=[[19.4, 6], [19.4, 5.999]])], "overlaps another hole")
        self.build([dict(vcc, layer="Bottom Layer", vias=vias(1), bends_mm=[[3.1, 10]])],
                   "overlaps another hole")

    def test_explicit_grid_endpoints_snap_to_fractional_pad_centers(self):
        vcc, led, _ = self.routes
        for route, path in [(vcc, [[3, 10], [8.538, 10]]), (led, [[11.462, 10], [16.6, 10]])]:
            del route["bends_mm"]
            route["path_mm"] = path
        signals = self.build([vcc, led])
        self.assertEqual(signals["VCC"].find("wire").get("x2"), "8.5375")
        self.assertEqual(signals["LED_A"].find("wire").get("x1"), "11.4625")
