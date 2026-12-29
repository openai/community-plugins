"""Synthetic Altium report rows, converted without a CAD or procurement runtime."""
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[3] / "plugins/altium/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    import altium_csv
finally:
    sys.path.pop(0)


BOM = "Designator,Qty\nC1,1\n"
HEADER = "Designator,Mid X,Mid Y,Layer,Rotation\n"
PLACE = HEADER + "C1,1mm,-2mm,Top,30\n"


class AltiumCsv(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bom = self.root / "original-bom.csv"
        self.placements = self.root / "original-placements.csv"
        self.dest = self.root / "boards/export"
        self.dest.mkdir(parents=True)

    def convert(self, bom=BOM, placements=PLACE, units=None):
        self.bom.write_text(bom, encoding="utf-8", newline="")
        self.placements.write_text(placements, encoding="utf-8", newline="")
        return altium_csv.normalize(self.bom, self.placements, self.dest, units=units)

    def test_designer_report_banner_keeps_units_and_never_follows_the_printed_path(self):
        banner = ("Altium Designer Pick and Place Locations\r\n"
                  "D:\\Project, Revision B\\Pick Place for Light.csv\r\n\r\n"
                  "========================\r\nFile Design Information:\r\n\r\n"
                  "Date: 14/04/25\r\nTime: 17:09\r\nRevision: B\r\n"
                  "Variant: No variations\r\nUnits used: mm\r\n\r\n")
        rows = ('"Designator","Layer","Center-X(mm)","Center-Y(mm)","Rotation","Ref-Y(mm)"\r\n'
                '"C1","BottomLayer","90.0000mm","71.0000mm","180","-71.0000"\r\n')
        with self.assertRaises(ValueError):
            self.convert(placements=banner + "unrecognized line\r\n" + rows)
        with self.assertRaises(ValueError):
            self.convert(placements=banner.replace("used: mm", "used: mil") + rows)
        self.convert(placements=banner + rows)
        self.assertIn("C1,90,71,bottom,180", (self.dest / "placements.csv").read_text())

    def test_grouped_variant_and_manual_fit(self):
        bom = ("\ufeffDesignator,Quantity,Comment,Manufacturer 1,Manufacturer Part Number 1,Fitted,Manual Reason\r\n"
               '"R2, R1; R3 R4",4,10k,"Example, Inc.",00991,Fitted,\r\n'
               "J1,1,Connector,Example,C-01,Fitted,Fit after washing\r\n"
               "D1,0,,,,Not Fitted,\r\n")
        placements = ("\ufeffAltium Designer Pick and Place Locations\r\n\r\n"
                      "Filename,example.PcbDoc\r\nDate,2025-10-01\r\nTime,12:00\r\nRevision,A\r\n"
                      "Variant,Blue\r\nUnits,mil\r\n\r\n"
                      "Designator,Footprint,Mid X,Mid Y,Ref X,Ref Y,Pad X,Pad Y,Layer,Rotation,Comment\r\n"
                      "R1,0603,-100,0.5,50,50,60,60,Bottom Layer,-12.34567890123456789,10k\r\n"
                      "R2,0603,100mil,0,50,50,60,60,Top,360,10k\r\n"
                      "R3,0603,+100,0,50,50,60,60,T,0,10k\r\n"
                      "R4,0603,100,0,50,50,60,60,B,0,10k\r\n")
        summary = self.convert(bom, placements)
        self.assertEqual(json.loads(json.dumps(summary)), {
            "fitted": 5, "placed": 4, "units": "mil", "excluded_dnp": ["D1"],
            "manual": {"J1": "Fit after washing"}, "coordinate_columns": ["Mid X", "Mid Y"],
        })
        self.assertEqual(self.bom.read_bytes(), bom.encode())
        self.assertEqual(self.placements.read_bytes(), placements.encode())
        with (self.dest / "bom.csv").open(encoding="utf-8", newline="") as stream:
            parts = list(csv.DictReader(stream))
        self.assertEqual([row["Reference"] for row in parts], ["J1", "R1", "R2", "R3", "R4"])
        self.assertEqual([parts[1][k] for k in ("Manufacturer", "MPN", "Comment", "Footprint")],
                         ["Example, Inc.", "00991", "10k", "0603"])
        with (self.dest / "placements.csv").open(encoding="utf-8", newline="") as stream:
            poses = list(csv.DictReader(stream))
        self.assertEqual([poses[0][k] for k in ("X", "Y", "Side", "Rotation")],
                         ["-2.54", "0.0127", "bottom", "-12.34567890123456789"])
        self.assertEqual((poses[1]["X"], poses[1]["Rotation"]), ("2.54", "360"))

    def test_center_headers_and_part_fields(self):
        summary = self.convert(
            "RefDes,DNP,Value,MPN,Manufacturer,Supplier 1,Supplier Part Number 1,Pack,MOQ,Role\n"
            "C1,,1µF,00021,Example,Shop,00017,10,5,Filter\nC2,Yes,,,,,,,,\n",
            "Designator,Center-Y [mm],Center-X (mm),Layer,Rotation (deg)\n"
            "C1,.2,-1.23000 mm,BottomLayer,45.3125°\n")
        self.assertEqual(summary["excluded_dnp"], ["C2"])
        self.assertEqual(summary["coordinate_columns"], ["Center-X (mm)", "Center-Y [mm]"])
        self.assertEqual(summary["units"], "mm")
        with (self.dest / "bom.csv").open(encoding="utf-8", newline="") as stream:
            part = {k: v for k, v in next(csv.DictReader(stream)).items() if v and k != "Reference"}
        self.assertEqual(part, {"Quantity": "1", "Value": "1µF", "MPN": "00021", "Manufacturer": "Example",
                                "Supplier": "Shop", "OrderCode": "00017", "Pack": "10", "MOQ": "5",
                                "Role": "Filter"})
        with (self.dest / "placements.csv").open(encoding="utf-8", newline="") as stream:
            self.assertEqual(list(csv.DictReader(stream)),
                             [{"Reference": "C1", "X": "-1.23", "Y": "0.2", "Side": "bottom", "Rotation": "45.3125"}])

    def test_explicit_units_for_bare_coordinates_without_rounding(self):
        self.convert(placements=HEADER + "C1,123.45678901234567890123456789,-.5,T,+91.00001\n",
                     units="mil")
        with (self.dest / "placements.csv").open(newline="") as stream:
            self.assertEqual(next(csv.DictReader(stream))["X"], "3.135802440913580244091358024406")

    def test_single_cell_report_labels_and_repeatable_outputs(self):
        placements = ("Filename: example.PcbDoc\nUnits: mm\n" + HEADER + "C1,1,2,Top,0\n")
        (self.dest / "original").mkdir()
        first = self.convert(placements=placements)
        other = self.root / "repeat"
        other.mkdir()
        self.assertEqual(first, altium_csv.normalize(self.bom, self.placements, other, units="mm"))
        for filename in ("bom.csv", "placements.csv"):
            self.assertEqual((self.dest / filename).read_bytes(), (other / filename).read_bytes())

    def test_consolidated_quantities_cannot_be_treated_as_all_fitted(self):
        for columns in ("Qty@Desk,Qty@Field", "Desk - Qty,Field - Qty"):
            with self.subTest(columns=columns):
                with self.assertRaisesRegex(ValueError, "single variant"):
                    self.convert(bom=f"Designator,{columns}\nC1,0,1\n")
                self.assertEqual(list(self.dest.iterdir()), [])

    def test_order_quantity_is_not_a_variant_quantity(self):
        self.assertEqual(self.convert(bom="Designator,Qty,Order-Qty\nC1,1,500\n")["fitted"], 1)

    def test_reject_uncertain_bom_or_variant(self):
        for bom in (
            "Designator,Qty\nC1,0", "Designator,Qty\nC1,2", "Designator,Qty\nC1,",
            "Designator\nC1-C3", "Designator\nC1..C3", "Designator\nC1 C1",
            "Designator\nC1\nc1", "Designator\nC1\nC2", "Designator,Qty\n,1",
            "Designator,Fitted\nC1,Unknown", "Designator,Fitted\nC1,",
            "Designator,Fitted,DNP\nC1,Fitted,Yes", "Designator,DNP\nC1,Yes",
            "Designator,Manual\nC1,Hand solder", "Designator,Manual,DNP\nC1,,\nJ1,Fit later,1",
            "Designator,Manual\nC1,\nJ1,No",
            "Designator,MPN,Manufacturer Part Number 1\nC1,A,B",
            "Designator,Manufacturer 2\nC1,Example",
            "Designator,MPN\nC1, =2+3", "Designator,Comment\nC1,@SUM()",
            "Designator,Value\nC1,DNP", "Designator,Source\nC1,file:///private/file",
            'Designator,MPN\nC1,"A\nB"', "Designator,MPN\nC1,A\x00B",
            "Designator,Qty\nC1,1,extra", 'Designator,Comment\nC1,"unterminated',
            "Comment,Qty\nC1,1", "", "Designator\n",
        ):
            with self.subTest(bom=bom):
                with self.assertRaises(ValueError):
                    self.convert(bom=bom)
                self.assertEqual(list(self.dest.iterdir()), [])

    def test_reject_bad_placements_and_ambiguous_units(self):
        for placements, units in (
            (PLACE, "mil"), (PLACE, ""), (PLACE, "inch"),
            ("Units,mil\n" + PLACE, None),
            ("Units,mm\nUnits,mil\n" + PLACE, None),
            (HEADER.rstrip() + ",Units\nC1,1mm,2mm,Top,0,mil", None),
            (HEADER + "C1,1,2,Top,0", None),
            (HEADER + "C1,1mm,2,Top,0", None),
            (HEADER + "C1,1mm,2mil,Top,0", None),
            (PLACE.replace("Mid X", "Mid X (mil)"), None),
            (PLACE.replace("Mid X", "Center X"), None),
            (PLACE.replace("Mid", "Pad"), None), (PLACE.replace("Mid", "Ref"), None),
            (PLACE.replace("Mid Y", "Center X"), None),
            (PLACE.replace("Top", "Inner 1"), None),
            (PLACE.replace("30", "NaN"), None), (PLACE.replace("30", "-1+3"), None),
            (PLACE.replace("1mm", "+2+4mm"), None), (PLACE.replace("1mm", "1in"), None),
            (PLACE.replace("C1", "C2"), None), (PLACE.replace("C1", "C1 C2"), None),
            (PLACE + "C1,1mm,2mm,Top,0", None), (HEADER, None),
            (HEADER.rstrip() + ",Fitted\nC1,1mm,2mm,Top,0,Not Fitted", None),
        ):
            with self.subTest(placements=placements, units=units):
                with self.assertRaises(ValueError):
                    self.convert(placements=placements, units=units)
                self.assertEqual(list(self.dest.iterdir()), [])

    def test_reject_conflicting_part_fields_and_mixed_rows(self):
        with self.assertRaisesRegex(ValueError, "Conflicting Footprint"):
            self.convert("Designator,Footprint\nC1,0603", HEADER.rstrip() + ",Footprint\nC1,1mm,2mm,T,0,0402")
        with self.assertRaisesRegex(ValueError, "Mixed placement units"):
            self.convert("Designator\nC1 C2", PLACE + "C2,1mil,2mil,Top,0\n")

    def test_invalid_encoding_and_existing_output(self):
        self.bom.write_bytes(b"Designator\n\xff")
        self.placements.write_text(PLACE)
        with self.assertRaises(ValueError):
            altium_csv.normalize(self.bom, self.placements, self.dest)
        (self.dest / "placements.csv").write_text("keep")
        with self.assertRaises(ValueError):
            self.convert()
        self.assertEqual((self.dest / "placements.csv").read_text(), "keep")
        self.assertFalse((self.dest / "bom.csv").exists())


if __name__ == "__main__":
    unittest.main()
