"""Offline comparisons of supplied pin tables and synthetic KiCad XML."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[3] / "plugins/physical-engineering/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    from assembly_catalog.altium_nets import compare
finally:
    sys.path.pop(0)


HEADER = "Net,Designator,Pin\n"
TABLE = HEADER + "LED_A,U1,01\nLED_A,R1,2\n+3V3,U1,A1\n"
XML = """<?xml version="1.0" encoding="utf-8"?>
<export version="E">
  <components><comp ref="R1"/><comp ref="U1"/></components>
  <nets>
    <net code="1" name="/LED_A"><node ref="R1" pin="2"/><node ref="U1" pin="01"/></net>
    <net code="2" name="+3V3"><node ref="U1" pin="A1" pintype="passive"/></net>
  </nets>
</export>"""


class NetComparison(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.expected, self.xml, self.observed = root / "expected.csv", root / "pins.xml", root / "observed.csv"
        self.expected.write_text(TABLE)
        self.xml.write_text(XML)
        self.observed.write_bytes(("\ufeff" + TABLE.replace("\n", "\r\n")).encode())

    def test_xml_requires_explicit_mapping_and_hashes_input_bytes(self):
        result = compare(self.xml, self.observed, [])
        self.assertEqual(result["status"], "mismatch")
        pins = [["R1", "2"], ["U1", "01"]]
        self.assertEqual(result["missing"], {"/LED_A": pins})
        self.assertEqual(result["extra"], {"LED_A": pins})
        result = compare(self.xml, self.observed, ["/LED_A=LED_A"])
        self.assertEqual(json.loads(json.dumps(result)), {
            "status": "match", "missing": {}, "extra": {}, "renames": {"/LED_A": "LED_A"},
            "expected": {"nets": 2, "pins": 3, "sha256": sha256(self.xml.read_bytes()).hexdigest()},
            "observed": {"nets": 2, "pins": 3, "sha256": sha256(self.observed.read_bytes()).hexdigest()},
        })

    def test_pin_moves_and_case_changes_are_visible(self):
        self.observed.write_text(HEADER + "+3V3,U1,01\nLED_A,r1,2\n+3V3,U1,A1\nother,J1,1\n")
        result = compare(self.expected, self.observed, [])
        self.assertEqual(result["status"], "mismatch")
        self.assertEqual(result["missing"], {"LED_A": [["R1", "2"], ["U1", "01"]]})
        self.assertEqual(result["extra"], {"+3V3": [["U1", "01"]], "LED_A": [["r1", "2"]],
                                           "other": [["J1", "1"]]})

    def test_flat_protel_export_against_kicad_and_csv(self):
        observed = self.observed.with_suffix(".NET")
        source = ("[\nR1\n0603\n10k\n\n\n\n]\n[\nU1\nQFN\nIC\n]\n"
                  "(\nLED_A\nR1-2\nU1-01\n)\n(\n+3V3\nU1-A1\n)\n")
        observed.write_bytes(("\ufeff" + source.replace("\n", "\r\n")).encode())
        result = compare(self.xml, observed, ["/LED_A=LED_A"])
        self.assertEqual(result["status"], "match")
        self.assertIn("single-pin", result["observed"]["coverage"])
        self.assertEqual(compare(observed, self.expected, [])["status"], "match")
        observed.write_text(source.split("(\n+3V3")[0])
        self.assertEqual(compare(self.expected, observed, [])["missing"], {"+3V3": [["U1", "A1"]]})

    def test_protel_rejects_partial_unknown_duplicate_or_ambiguous_pins(self):
        observed = self.observed.with_suffix(".net")
        components = "[\nU1\nQFN\nIC\n]\n[\nU1-A\nQFN\nIC\n]\n"
        net = "(\nN\nU1-1\n)\n"
        for suffix in (net[:-2], net + net, net + "junk", net + components, "(\nN\n)\n",
                       "(\nN\nU1-1\n]\n", *[f"(\nN\n{x}\n)\n" for x in
                       ("U1-A-1", "R1-1", "U1-", "U1-1 Passive", "U1-1\nU1-1")]):
            observed.write_text(components + suffix)
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                compare(self.expected, observed, [])

    def test_csv_order_is_irrelevant_and_renames_are_simultaneous(self):
        self.assertEqual(compare(self.expected, self.observed, [])["status"], "match")
        self.observed.write_text(HEADER + "LED_A,U1,A1\n+3V3,R1,2\n+3V3,U1,01\n")
        result = compare(self.expected, self.observed, ["LED_A=+3V3", "+3V3=LED_A"])
        self.assertEqual(result["status"], "match")

    def test_reject_ambiguous_or_unused_renames(self):
        for renames in (["LED_A=+3V3"], ["LED_A=X", "+3V3=X"], ["LED_A=X", "LED_A=X"],
                        ["MISSING=X"], ["LED_A"], ["=X"], ["LED_A="], ["LED_A= X"], ["LED_A=X=Y"]):
            with self.subTest(renames=renames), self.assertRaises(ValueError):
                compare(self.expected, self.observed, renames)

    def test_reject_incomplete_or_ambiguous_csv(self):
        for table in ("", HEADER, TABLE + HEADER, TABLE.replace("Pin", "pin"),
                      HEADER + "A,R1", HEADER + "A,R1,2,3", HEADER + "A,,2", HEADER + "A,U?,2",
                      HEADER + 'A,R1,"broken', HEADER + "A,R1, 2", HEADER + "A,R1,\x00",
                      TABLE + "LED_A,R1,2", TABLE + "other,R1,2"):
            self.observed.write_text(table)
            with self.subTest(table=table), self.assertRaises(ValueError):
                compare(self.expected, self.observed, [])
        with self.assertRaises(ValueError):
            compare(self.expected, self.expected, [])
        with self.assertRaises(ValueError):
            compare(self.expected, self.xml, [])

    def test_reject_malformed_xml_or_duplicate_assignments(self):
        for xml in ("<export>", "<other/>", XML.replace("</export>", "<nets/></export>"),
                    XML.replace("</export>", '<node ref="R1" pin="1"/></export>'),
                    XML.replace('code="2"', 'code="1"'), XML.replace('name="+3V3"', 'name="/LED_A"'),
                    XML.replace('ref="R1"', 'ref="U1"'), XML.replace('ref="R1" pin', 'ref="J1" pin'),
                    XML.replace('pin="A1"', 'pin="01"'), XML.replace('pin="A1"', ''),
                    XML.replace("</nets>", '<net name="empty"/></nets>'),
                    XML.replace("<node ", "<unknown "), XML.replace("<export ", "<!DOCTYPE export><export ")):
            self.xml.write_text(xml)
            with self.subTest(xml=xml), self.assertRaises(ValueError):
                compare(self.xml, self.observed, [])


if __name__ == "__main__":
    unittest.main()
