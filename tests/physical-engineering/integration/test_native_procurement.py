"""Follow a fresh KiCad export through the actual supplier join and quote draft."""
from __future__ import annotations

from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

if __package__:
    from .test_procurement_lantern import BOARD, CATALOG, KIT, SNAPSHOT, add_lantern_procurement, records
else:
    from test_procurement_lantern import BOARD, CATALOG, KIT, SNAPSHOT, add_lantern_procurement, records


def run(root, *args):
    result = subprocess.run([sys.executable, "-IS", *args], cwd=root, capture_output=True,
                            text=True, timeout=600)
    if result.returncode:
        raise AssertionError(result.stdout + result.stderr)


def bind_native(recipe: Path, cli: str | Path) -> Path:
    """Export the scratch project's current PCB and bind the existing draft to its outputs."""
    recipe = recipe.resolve()
    controller = recipe / "boards/controller"
    release = controller / "export"
    source = controller / "project/Whoop-F405-A.kicad_pro"
    run(recipe.parent, CATALOG.parents[1] / "board.py", "export", source, release, "--step", "--kicad", cli)
    config = recipe / "catalog/procurement.json"
    data = json.loads(config.read_text())
    data["subassemblies"][0].update(
        native={"project": source.relative_to(recipe).as_posix(), "manifest": "boards/controller/export/manifest.json"},
        bom="boards/controller/export/bom.csv", placements="boards/controller/export/placements.csv",
        fabrication=["boards/controller/export/fabrication.zip"])
    config.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return release / "board.step"


@unittest.skipUnless(os.environ.get("PE_KICAD_CLI"), "Set PE_KICAD_CLI to run the native supplier handoff")
class NativeProcurement(unittest.TestCase):
    def test_export_to_supplier_matches_every_fitted_reference(self):
        with tempfile.TemporaryDirectory(prefix="native-procurement-") as tmp, ZipFile(KIT) as archive:
            root = Path(tmp)
            recipe, output = root / "design", root / "delivery"
            (recipe / "catalog").mkdir(parents=True)
            for name in ("assembly.json", "boards.md", "catalog/parts.csv"):
                (recipe / name).write_bytes(archive.read("Lantern-65/Aircraft/source/design/" + name))
            add_lantern_procurement(recipe)
            controller = recipe / "boards/controller"
            project = controller / "project"
            prefix = BOARD + "design/"
            for name in archive.namelist():
                if name.startswith(prefix) and not name.endswith("/"):
                    path = project / name.removeprefix(prefix)
                    path.resolve().relative_to(project.resolve())
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(archive.read(name))

            step = bind_native(recipe, os.environ["PE_KICAD_CLI"])
            self.assertTrue(step.is_file())
            release = step.parent
            manifest = release / "manifest.json"
            receipt = json.loads(manifest.read_text())
            self.assertEqual(receipt["status"], "pass")
            self.assertEqual((receipt["bom_rows"], receipt["placement"]["rows"]), (26, 26))
            shutil.copytree(recipe / "boards", output / "boards")
            run(root, CATALOG, output, recipe)
            run(root, CATALOG, output, recipe, "--check")

            # Names, values and exact identities must originate in the fresh
            # native BOM, even where the sourcing overlay repeats an MPN.
            fitted = records((output / "procurement/references.csv").read_bytes())
            fresh = {r["Reference"]: r for r in records((release / "bom.csv").read_bytes())}
            known = {r["Reference"]: r for r in records(archive.read(BOARD + "assembly/kicad-bom.csv"))}
            positions = {r["Designator"]: r for r in records(archive.read(BOARD + "fabrication/jlc/CPL.csv"))}
            snapshot = {r["mpn"]: r for r in records(archive.read(SNAPSHOT))}
            self.assertEqual(len(fitted), 26)
            self.assertEqual({part["Reference"] for part in fitted}, known.keys())
            self.assertEqual(fresh.keys(), known.keys())
            for part in fitted:
                ref = part["Reference"]
                for field in ("Value", "Manufacturer", "MPN", "Footprint"):
                    self.assertEqual(fresh[ref][field], known[ref][field], (ref, field))
                    self.assertEqual(part[field], known[ref][field], (ref, field))
                self.assertEqual(part["OrderCode"], snapshot[part["MPN"]]["lcsc"])
                self.assertEqual(part["Side"], positions[ref]["Layer"].lower())
                for field, shop in (("X mm", "Mid X"), ("Y mm", "Mid Y"), ("Degrees", "Rotation")):
                    self.assertEqual(Decimal(part[field]), Decimal(positions[ref][shop].removesuffix("mm")), ref)
            purchases = records((output / "procurement/purchases.csv").read_bytes())
            self.assertEqual({p["MPN"]: p["Required"] for p in purchases},
                             {mpn: r["installed_for_five"] for mpn, r in snapshot.items()})
            quote, = records((output / "procurement/quotes.csv").read_bytes())
            self.assertEqual(quote["Status"], "Draft")
            self.assertEqual(quote["Native manifest SHA256"], sha256(manifest.read_bytes()).hexdigest())
            request = (output / "procurement/requests.md").read_text(encoding="utf-8")
            for name in ("bom.csv", "placements.csv", "fabrication.zip"):
                self.assertIn(sha256((release / name).read_bytes()).hexdigest(), request)


if __name__ == "__main__":
    unittest.main()
