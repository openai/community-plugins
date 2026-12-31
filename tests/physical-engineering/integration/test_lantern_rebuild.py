"""Exercise the published editable design against the shipping plugin, then its delivery."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from .test_procurement_lantern import BOARD, KIT, ROOT, add_lantern_procurement, records


# This test runs Python design source. Review any replacement before updating the digest.
REVIEWED = "12611edd420a19b85a1fed6812c8255ee03bce611682c1f5fa398e4e8b81d6df"


def prepare(recipe):
    with KIT.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != REVIEWED:
            raise ValueError("Review the changed design kit before executing its recipe")
        stream.seek(0)
        with ZipFile(stream) as archive:
            for prefix, dest in (("Lantern-65/Aircraft/source/design/", recipe),
                                 (BOARD + "design/", recipe / "boards/controller/project")):
                for name in archive.namelist():
                    if not name.startswith(prefix) or name.endswith("/"):
                        continue
                    path = dest / name.removeprefix(prefix)
                    path.resolve().relative_to(dest.resolve())
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("xb") as out:
                        out.write(archive.read(name))
            (recipe / "boards/controller/populated.step").write_bytes(
                archive.read(BOARD + "assembly/Whoop-F405-A-mechanical.step"))
    add_lantern_procurement(recipe)
    contract = recipe / "assembly.json"
    data = json.loads(contract.read_text())
    data["inspection"]["fits"] = [dict(id="populated-board", fixed="components/frame.step",
                                       moving="boards/controller/populated.step",
                                       translate_mm=[0, 0, 6], min_mm=0.5)]
    contract.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def use_native(recipe, scratch, native, pcbnew_python):
    from .test_native_procurement import bind_native
    if pcbnew_python:
        from .test_circuit import restore_controller
        project = recipe / "boards/controller/project"
        original = scratch / "original"
        scratch.mkdir()
        project.rename(original)
        edited = restore_controller(original / "Whoop-F405-A.kicad_pro", scratch, native, pcbnew_python)
        shutil.copytree(edited.parent, project)
    exported = bind_native(recipe, native)
    # Fit, purchase quantities and fabrication inputs now use this exact revision.
    contract = recipe / "assembly.json"
    data = json.loads(contract.read_text())
    data["inspection"]["fits"][0]["moving"] = exported.resolve().relative_to(recipe.resolve()).as_posix()
    contract.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return exported


@unittest.skipUnless(os.environ.get("PE_TEST_FILM") == "1", "Full design rebuild runs once in the plugin workflow")
class PublishedDesign(unittest.TestCase):
    def test_build_and_reproduce_from_editable_sources(self):
        with tempfile.TemporaryDirectory(prefix="product-rebuild-") as tmp:
            root = Path(tmp).resolve()
            recipe, first, second = (root / name for name in ("recipe", "first", "second"))
            prepare(recipe)
            cli = ROOT / "plugins/physical-engineering/scripts/engineering.py"
            if native := os.environ.get("PE_KICAD_CLI"):
                import build123d as bd
                sys.path.insert(0, str(cli.parent))
                try:
                    from verify_assembly import symmetric_volume
                finally:
                    sys.path.pop(0)
                exported = use_native(recipe, root / "edits", native, os.environ.get("PE_KICAD_PYTHON"))
                original = recipe / "boards/controller/populated.step"
                before, after = bd.import_step(original), bd.import_step(exported)
                self.assertEqual(len(before.solids()), len(after.solids()))
                self.assertLessEqual(symmetric_volume(before, after), .001)
            for args in ([sys.executable, cli, "assembly-build", recipe, first],
                         ["sh", first / "rebuild.sh", second]):
                proc = subprocess.run(args, cwd=root, capture_output=True, text=True, timeout=2400)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            checks = json.loads((second / "measurements.json").read_text())["checks"]
            self.assertGreaterEqual(len(checks), 64)
            fit = next(c for c in checks if c["id"] == "fit-populated-board")
            self.assertAlmostEqual(fit["actual"]["measured_mm"], .694849, places=5)
            if native:
                installed = bd.import_step(second / "components/F405.step")
                self.assertLessEqual(symmetric_volume(bd.Pos(0, 0, 6) * after, installed), .001)
            for name, count in (("references", 26), ("purchases", 11)):
                self.assertEqual(len(records((second / "procurement" / (name + ".csv")).read_bytes())), count)
            manifest = json.loads((second / "manifest.json").read_text())
            compared = manifest["reproduction"]["step_comparison"]["files"]
            self.assertEqual(sum(name.startswith("features/") for name in compared), 4)
            self.assertIn("components/frame.step", compared)
            self.assertIn("assembly.step", compared)
