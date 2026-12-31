"""Reconcile modeled counts and measured stock through the installed assembly workflow."""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PLUGIN = Path(__file__).resolve().parents[3] / "plugins/physical-engineering"
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))
from verify_assembly import installed_quantity


class AssemblyQuantities(unittest.TestCase):
    def test_counts_retain_legacy_report_and_require_exact_equality(self):
        for value in ("1", "1.0", "1.000"):
            ok, measured = installed_quantity({"ID": "P", "Qty": value}, [{"node": "part"}])
            self.assertTrue(ok)
            self.assertEqual(measured, {"step": 1, "bom": 1})
        for value in ("0.4", "1.01", "2"):
            self.assertFalse(installed_quantity({"ID": "P", "Qty": value}, [{"node": "part"}])[0])

    def test_amounts_are_exact_and_explicit(self):
        row = {"ID": "R", "Qty": "0.3", "Unit": "m"}
        pieces = [{"node": "r1", "amount": "0.1"}, {"node": "r2", "amount": "0.2"}]
        ok, measured = installed_quantity(row, pieces)
        self.assertTrue(ok)
        self.assertEqual(measured["declared_total"], "0.3")
        self.assertEqual(measured["unit"], "m")
        self.assertEqual(measured["declared_amounts"], {"r1": "0.1", "r2": "0.2"})
        pieces[1]["amount"] = "0.200000000000000000000000000001"
        self.assertFalse(installed_quantity(row, pieces)[0])
        del pieces[1]["amount"]
        with self.assertRaisesRegex(ValueError, "every occurrence"):
            installed_quantity(row, pieces)
        for invalid in (None, True, 0, -1, "0.0", "nan", "Infinity", "1e-3", 0.2):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "positive decimal"):
                installed_quantity(row, [{"node": "r1", "amount": invalid}])

    def test_stock_quantity_survives_build_verification_and_rebuild(self):
        runtime = os.environ.get("PE_RUNTIME", sys.prefix)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            design, output, regenerated = (root / name for name in ("design", "output", "regenerated"))
            shutil.copytree(PLUGIN / "fixtures/sensor-enclosure", design)
            config = json.loads((design / "assembly.json").read_text())
            # Account for the four 4 mm shanks by their combined length for this example.
            for occurrence in config["inspection"]["parts"]["BS01"]:
                occurrence["amount"] = "0.004"
            (design / "assembly.json").write_text(json.dumps(config))
            catalog = design / "catalog/parts.csv"
            with catalog.open(newline="") as stream:
                rows = list(csv.DictReader(stream))
            next(row for row in rows if row["ID"] == "BS01").update(Qty="0.016", Unit="m")
            next(row for row in rows if row["ID"] == "BA01").update(Qty="1.0")

            def write_catalog():
                with catalog.open("w", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(rows)

            def call(*args, success=True):
                result = subprocess.run(args, cwd=root, capture_output=True, text=True, timeout=240,
                                        env={**os.environ, "PE_RUNTIME": runtime})
                self.assertEqual(result.returncode == 0, success, result.stderr + result.stdout)
                return result

            write_catalog()
            cli = (sys.executable, SCRIPTS / "engineering.py")
            call(*cli, "assembly-build", design, output)
            call(*cli, "assembly-verify", output)
            call("sh", output / "rebuild.sh", regenerated)
            report = json.loads((regenerated / "measurements.json").read_text())
            modeled = next(c["actual"]["modeled"] for c in report["checks"] if c["id"] == "installed-bom")
            self.assertEqual(modeled["BS01"]["declared_total"], "0.016")
            self.assertEqual(modeled["BA01"], {"step": 1, "bom": 1})
            next(row for row in rows if row["ID"] == "BS01").update(Qty="0.015")
            write_catalog()
            failure = call(*cli, "assembly-build", design, root / "wrong", success=False)
            self.assertIn("installed-bom", failure.stderr + failure.stdout)
            self.assertFalse((root / "wrong").exists())


if __name__ == "__main__":
    unittest.main()
