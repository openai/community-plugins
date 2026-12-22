"""Check editable sources and listed pin changes without claiming a Designer run."""

from decimal import Decimal
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET

PLUGIN = Path(__file__).resolve().parents[3] / "plugins/altium"
EXAMPLE = PLUGIN / "references/altium-indicator"
SCRIPT = PLUGIN / "scripts/altium_design.py"
sys.path.insert(0, str(SCRIPT.parent))
try:
    from altium_design import build, check, load, render
finally:
    sys.path.pop(0)


HEADER = "Net,Designator,Pin\n"
EXPECTED = HEADER + "LED_A,D1,2\nLED_A,R1,2\nRETURN,D1,1\nRETURN,J1,2\nVCC,J1,1\nVCC,R1,1\n"


class DesignerImport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.spec = load(EXAMPLE / "parts.json")[0]
        self.wire = load(EXAMPLE / "wire.json")[0]

    def test_cold_build_is_reproducible_and_retains_inputs(self):
        for name in ("a", "b"):
            path = self.root / name
            command = [sys.executable, "-IS", SCRIPT, "build", EXAMPLE / "parts.json", EXAMPLE / "wire.json", path]
            result = subprocess.run(command, check=True, cwd=self.root, capture_output=True, timeout=15)
            record = json.loads(result.stdout)
            self.assertEqual(record, json.loads((path / "manifest.json").read_bytes()))
            self.assertEqual(record["native_checks"], "not run")
            for key, digest in record["sha256"].items():
                data = (path / key).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
                self.assertEqual(data, (self.root / "a" / key).read_bytes())
                if key.endswith(".json"):
                    self.assertEqual(data, (EXAMPLE / key).read_bytes())
        self.assertEqual((path / "expected.csv").read_text(), EXPECTED)
        with self.assertRaisesRegex(ValueError, "new directory"):
            build(EXAMPLE / "parts.json", EXAMPLE / "wire.json", path)

    def test_wire_endpoints_resolve_to_declared_pins_and_board_contacts(self):
        files = render(self.spec, self.wire)
        sch = ET.fromstring(files["Design.sch"]).find("drawing/schematic")
        board = ET.fromstring(files["Design.brd"]).find("drawing/board")
        symbols = {n.get("name"): n for n in sch.findall(".//symbol")}
        devices = {n.get("name"): n for n in sch.findall(".//deviceset")}
        elements = {n.get("name"): n for n in board.findall("elements/element")}
        self.assertEqual(elements["D1"].get("rot"), "R180")
        self.assertEqual(len(board.findall("plain/wire")), 4)
        self.assertEqual(len(board.findall(".//pad")), 2)
        self.assertEqual(len(board.findall(".//smd")), 4)
        self.assertEqual(len(board.findall(".//signal/wire")), 0)
        anchors = {}
        for part in sch.findall("parts/part"):
            ref = part.get("name")
            instance = sch.find(f".//instance[@part='{ref}']")
            device = devices[part.get("deviceset")]
            self.assertEqual(device.find(".//device").get("package"), elements[ref].get("package"))
            for pin in symbols[device.find(".//gate").get("symbol")].findall("pin"):
                key = (ref, pin.get("name"))
                self.assertEqual(device.find(f".//connect[@pin='{key[1]}']").get("pad"), key[1])
                anchors[key] = tuple(Decimal(instance.get(axis)) + Decimal(pin.get(axis)) for axis in "xy")
        listed = set()
        for net in sch.findall(".//net"):
            name = net.get("name")
            for segment in net.findall("segment"):
                wires = segment.findall("wire")
                ends = {tuple(Decimal(wire.get(axis + i)) for axis in "xy")
                        for wire, i in ((wires[0], "1"), (wires[-1], "2"))}
                for pin in segment.findall("pinref"):
                    key = pin.get("part"), pin.get("pin")
                    self.assertIn(anchors[key], ends)
                    listed.add((name, *key))
        copper = {(signal.get("name"), pad.get("element"), pad.get("pad"))
                  for signal in board.findall(".//signal") for pad in signal.findall("contactref")}
        self.assertEqual(copper, listed)
        self.assertEqual(sorted(",".join(row) for row in listed), EXPECTED.splitlines()[1:])

    def test_reject_invalid_geometry_and_pin_aliases(self):
        for change in (
            lambda s, w: s["components"]["D1"].update(at_mm=[10, 10]),
            lambda s, w: s["components"]["R1"].update(at_mm=[1, 2]),
            lambda s, w: s["components"]["R1"].update(rotation=20),
            lambda s, w: s["components"]["R1"]["pins"].pop("2"),
            lambda s, w: s["packages"]["HEADER_2"]["1"].update(drill_mm=2),
            lambda s, w: s["packages"]["HEADER_2"]["1"].update(roundness=10),
            lambda s, w: s["packages"]["R_1206"]["1"].update(roundness=101),
            lambda s, w: s["packages"]["R_1206"]["1"].update(roundness=True),
            lambda s, w: w["connections"][0].update(paths_mm=[[[99.06, 63.5], [137.17, 63.5]]]),
            lambda s, w: w["connections"][1].update(paths_mm=[[[99.06, 71.12], [99.06, 88.9]]]),
            lambda s, w: w["connections"][0].update(use_existing_labels=True),
            lambda s, w: w["connections"][0].update(net="vcc"),
            lambda s, w: w["connections"].pop(),
        ):
            spec, wire = json.loads((EXAMPLE / "parts.json").read_bytes()), json.loads((EXAMPLE / "wire.json").read_bytes())
            change(spec, wire)
            with self.subTest(change=change), self.assertRaises(ValueError):
                render(spec, wire)

    def test_reject_ambiguous_wiring_before_creating_imports(self):
        for change, message in (
            (dict(net="VCC"), "unique simple local net"),
            (dict(pins=[["R1", "1"], ["D1", "2"]]), "Pin requested more than once"),
            (dict(paths_mm=[[[137.16, 63.5], [99.06, 63.5]]]), "repeated wire"),
            (dict(paths_mm=[[[99.06, 71.12001], [99.06, 77.47]]]), "0.0001 mm grid"),
        ):
            wire = load(EXAMPLE / "wire.json")[0]
            wire["connections"][1].update(change)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                render(self.spec, wire)

    def test_disjoint_labeled_stubs_and_escaped_value(self):
        self.wire["connections"][0]["paths_mm"] = [[[99.06, 63.5], [105, 63.5]], [[137.16, 63.5], [130, 63.5]]]
        self.spec["components"]["J1"]["value"] = 'Input & "load" <test>'
        doc = ET.fromstring(render(self.spec, self.wire)["Design.sch"])
        self.assertEqual(len(doc.findall(".//net[@name='VCC']/segment/label")), 2)
        self.assertEqual(doc.find(".//part[@name='J1']").get("value"), 'Input & "load" <test>')

    def test_no_partial_artifacts_on_duplicate_keys_or_invalid_input(self):
        source, dest = self.root / "parts.json", self.root / "result"
        for body in ('{"board_mm":[],"board_mm":[24,14]}', '{"bad":"input"}'):
            source.write_text(body)
            with self.assertRaises(ValueError):
                build(source, EXAMPLE / "wire.json", dest)
            self.assertFalse(dest.exists())

    def test_native_pin_delta_requires_real_gain_and_preserves_other_nets(self):
        wire = self.root / "wire.json"
        wire.write_text(json.dumps({"connections": [json.loads((EXAMPLE / "wire.json").read_bytes())["connections"][1]]}))
        before, after = self.root / "before.csv", self.root / "after.csv"
        old = EXPECTED.replace("LED_A,D1,2", "N1,D1,2").replace("LED_A,R1,2", "N2,R1,2")
        before.write_text(old)
        after.write_text(EXPECTED)
        self.assertEqual(check(wire, before, after)["status"], "listed_pins_match")
        for observed in (old, EXPECTED.replace("VCC", "VIN"), EXPECTED + "LED_A,R3,1\n"):
            after.write_text(observed)
            with self.assertRaises(ValueError):
                check(wire, before, after)
        before.write_text(EXPECTED)
        after.write_text(EXPECTED)
        with self.assertRaisesRegex(ValueError, "already connects"):
            check(wire, before, after)


if __name__ == "__main__":
    unittest.main()
