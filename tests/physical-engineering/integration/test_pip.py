"""Run the published Pip walkthrough from a blank folder through KiCad and CAD."""

import csv
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import build123d as bd
import numpy as np

PLUGIN = Path(__file__).resolve().parents[3] / "plugins/physical-engineering"
sys.path.insert(0, str(PLUGIN / "scripts"))
try:
    import verify_assembly as verify
finally:
    sys.path.pop(0)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class ReleaseConsistency(unittest.TestCase):
    def release(self, folder, name):
        (folder / "gerbers").mkdir(parents=True)
        files = [
            "board.step",
            "bom.csv",
            "placements.csv",
            "fabrication.zip",
            f"gerbers/{name}-F_Cu.gbr",
        ]
        for file in files:
            (folder / file).write_bytes(b"original")
        manifest = {
            "command": "export",
            "project": name + ".kicad_pro",
            "status": "pass",
            "checks": {
                "erc": {"violations": 0},
                "drc": {"violations": 0, "unconnected_items": 0, "schematic_parity": 0},
            },
            "source_sha256": {},
            "sha256": {file: digest(folder / file) for file in files},
        }
        (folder / "manifest.json").write_text(json.dumps(manifest))

    def test_exports_replaced_between_validation_and_use(self):
        # Replace inputs exactly when CAD starts, without scheduling a racing process.
        with tempfile.TemporaryDirectory() as tmp, patch.object(sys, "path", sys.path.copy()):
            root = Path(tmp)
            eyes, fc = root / "eyes", root / "fc"
            self.release(eyes, "eyes")
            self.release(fc, "pip-fc")
            spec = importlib.util.spec_from_file_location(
                "pip_build", PLUGIN / "references/pip/build.py"
            )
            pip = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(pip)

            def geometry(eye_step, out, fc_step):
                (eyes / "board.step").write_bytes(b"replacement")
                (fc / "bom.csv").write_bytes(b"replacement")
                out.mkdir()
                shutil.copyfile(eye_step, out / "assembly.step")
                (out / "mounts.json").write_text("{}")

            def workbook(eye_dir, fc_dir, out):
                shutil.copyfile(fc_dir / "bom.csv", out / "bom.csv")
                if restore:
                    # Hashing the live files only at the start and end misses this swap.
                    (eyes / "board.step").write_bytes(b"original")
                    (fc / "bom.csv").write_bytes(b"original")

            with (
                patch.object(pip.airframe, "build", geometry),
                patch.object(pip.parts, "write", workbook),
                patch.object(pip, "static_assembly", return_value=1),
                patch.object(pip, "check", return_value={}),
                patch.object(pip, "build_viewers"),
            ):
                restore = True
                out = root / "restored"
                pip.build(eyes, fc, out)
                self.assertEqual((out / "assembly.step").read_bytes(), b"original")
                self.assertEqual((out / "bom.csv").read_bytes(), b"original")
                self.assertEqual(
                    read(out / "clearance.json")["boards"]["eyes"]["board_sha256"],
                    digest(eyes / "board.step"),
                )
                restore = False
                out = root / "changed"
                with self.assertRaisesRegex(ValueError, "changed during the build"):
                    pip.build(eyes, fc, out)
                self.assertFalse(out.exists())

                # Retry the same destination after restoring the checked exports.
                restore = True
                (eyes / "board.step").write_bytes(b"original")
                (fc / "bom.csv").write_bytes(b"original")
                pip.build(eyes, fc, out)
                self.assertEqual(read(out / "clearance.json")["final_clearance"], "pass")
                with self.assertRaises(FileExistsError):
                    pip.build(eyes, fc, out)

                # Preserve an actual measured failure for inspection.
                failed = root / "failed"
                with (
                    patch.object(pip, "check", return_value={"frame": {"status": "fail"}}),
                    self.assertRaisesRegex(SystemExit, "Final rotor clearance failed"),
                ):
                    pip.build(eyes, fc, failed)
                self.assertEqual(read(failed / "clearance.json")["final_clearance"], "fail")


class FirmwarePins(unittest.TestCase):
    def test_target_and_changed_motor_assignment(self):
        # This check also runs without KiCad or the cross compiler.
        with tempfile.TemporaryDirectory() as tmp:
            root = shutil.copytree(PLUGIN / "references/pip/controller", Path(tmp) / "controller")
            command = [sys.executable, "-B", "firmware/check.py"]
            subprocess.run(command, cwd=root, check=True, capture_output=True, timeout=30)
            config = root / "firmware/config.h"
            config.write_text(config.read_text().replace("MOTOR2_PIN PB7", "MOTOR2_PIN PB6"))
            result = subprocess.run(
                command, check=False, cwd=root, capture_output=True, text=True, timeout=30
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("MOTOR2_PIN", result.stderr)


@unittest.skipUnless(
    os.environ.get("PE_KICAD_CLI")
    and os.environ.get("PE_KICAD_PYTHON")
    and sys.platform == "darwin",
    "Requires the KiCad 9.0.2 macOS bundle",
)
class Pip(unittest.TestCase):
    def test_published_walkthrough(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plugin = shutil.copytree(PLUGIN, root / "installed plugin")
            installed = {p: digest(p) for p in plugin.rglob("*") if p.is_file()}
            guide = (plugin / "references/pip/README.md").read_text(encoding="utf-8")
            build = guide.split("## Build Pip\n", 1)[1].split("## What the measurements mean\n", 1)[
                0
            ]
            blocks = re.findall(r"^```sh\n(.*?)^```$", build, re.MULTILINE | re.DOTALL)
            self.assertTrue(blocks)
            env = {
                **os.environ,
                "PE_PLUGIN": str(plugin),
                "PE_RUNTIME": os.environ.get("PE_RUNTIME", sys.prefix),
            }
            run = subprocess.run(
                ["sh", "-eu", "-c", "\n".join(blocks)],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=900,
            )
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertEqual({p: digest(p) for p in plugin.rglob("*") if p.is_file()}, installed)

            project = root / "pip"
            board, model = project / "board", project / "model"
            for link in re.findall(r'(?:href|src)="([^"]+)"', (project / "index.html").read_text()):
                self.assertTrue((project / link).is_file(), link)
            self.check_circuit(board)
            self.check_controller(project, model)
            self.check_clearances(model, board / "release/board.step")
            self.check_models(model)
            self.check_viewer_and_parts(model)
            self.reject_missing_led(project)
            for folder, file in (
                ("board", "bom.csv"),
                ("fc", "placements.csv"),
                ("fc", "gerbers/pip-fc-F_Cu.gbr"),
                ("fc", "board.step"),
            ):
                with self.subTest(stale=file):
                    target = project / folder / "release" / file
                    original = target.read_bytes()
                    target.write_bytes(original + b"\n")
                    stale = subprocess.run(
                        [sys.executable, "-B", "build.py", "board/release", "fc/release", "stale"],
                        check=False,
                        cwd=project,
                        env=env,
                        capture_output=True,
                        text=True,
                        timeout=90,
                    )
                    target.write_bytes(original)
                    self.assertNotEqual(stale.returncode, 0)
                    self.assertIn(file + " differs from the KiCad export", stale.stderr)
                    self.assertFalse((project / "stale").exists())

    def check_controller(self, project, model):
        fc = project / "fc"
        release = fc / "release"
        report = read(release / "manifest.json")
        for name, checksum in report["source_sha256"].items():
            self.assertEqual(digest(fc / "project" / name), checksum)
        self.assertEqual(
            report["checks"],
            {
                "erc": {"violations": 0},
                "drc": {"violations": 0, "unconnected_items": 0, "schematic_parity": 0},
            },
        )
        with ZipFile(release / "fabrication.zip") as fab:
            self.assertIsNone(fab.testzip())
            for layer in ("F", "In1", "In2", "B"):
                self.assertTrue(any(p.endswith(f"-{layer}_Cu.gbr") for p in fab.namelist()))
            self.assertTrue(any(p.endswith(".drl") for p in fab.namelist()))
        interface = read(fc / "interface.json")
        for name, checksum in interface["sha256"].items():
            self.assertEqual(digest(fc / name), checksum)
        nets = {pad["ref"]: pad["net"] for pad in interface["pads"]}
        self.assertEqual(len(nets), 23)
        self.assertEqual(len(rows(release / "bom.csv")), 36)
        self.assertEqual([nets[f"TP{i}"] for i in range(1, 5)], [f"MOTOR{i}" for i in range(1, 5)])
        self.assertEqual((nets["TP21"], nets["TP22"]), ("V3P3", "GND"))
        page = (fc / "trace.html").read_text()
        self.assertIn(digest(fc / "project/pip-fc.kicad_pcb"), page)
        for net in ("SPI1_MISO", "IMU_INT1", "CRSF_RX", "MOTOR2"):
            self.assertIn(f'class="track" data-net="{net}"><path', page)
        self.assertTrue((fc / "schematic.pdf").read_bytes().startswith(b"%PDF"))
        poses = read(model / "poses.json")
        self.assertEqual(
            poses["motors_from_above"],
            {
                "rear_left": {"number": 1, "spin": "CW"},
                "front_left": {"number": 2, "spin": "CCW"},
                "rear_right": {"number": 3, "spin": "CCW"},
                "front_right": {"number": 4, "spin": "CW"},
            },
        )
        self.assertEqual(poses["controller_rotation_deg"], [0, 0, 180])
        original = bd.import_step(release / "board.step")
        expected = (
            bd.Pos(*poses["controller_mm"]) * bd.Rot(*poses["controller_rotation_deg"]) * original
        )
        installed = bd.import_step(model / "controller.step")
        self.assertAlmostEqual(expected.volume, installed.volume, places=4)
        np.testing.assert_allclose(verify.bounds(expected), verify.bounds(installed), atol=1e-5)
        mounts = read(model / "mounts.json")
        for mount in mounts["mounts"].values():
            self.assertLess(mount["max_offset_mm"], 0.001)
        collision = bd.import_step(model / "top-entry-interference.step")
        self.assertEqual(len(collision.solids()), 4)
        self.assertAlmostEqual(mounts["top_entry"]["volume_mm3"], collision.volume, places=5)
        self.assertGreaterEqual(mounts["controller_entry_lower_bound_mm"], 0.8199)
        self.assertAlmostEqual(mounts["controller_to_esc_mm"], 1.60, places=4)
        self.assertGreater(mounts["eye_leads"]["package_gap_mm"], 0.25)
        self.assertEqual(
            read(model / "clearance.json")["mounts_sha256"], digest(model / "mounts.json")
        )
        # A valid KiCad netlist can still disagree with the compiled pin assignments.
        xml = (fc / "netlist.xml").read_text()
        changed = fc / "miswired.xml"
        changed.write_text(xml.replace("SPI1_MISO", "WRONG_INPUT"))
        check = subprocess.run(
            [sys.executable, "-B", "controller/firmware/check.py", changed],
            check=False,
            cwd=project,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertNotEqual(check.returncode, 0)
        self.assertIn("SPI1_MISO", check.stderr)

    def check_circuit(self, board):
        for ext in ("pro", "sch", "pcb"):
            self.assertTrue((board / f"project/eyes.kicad_{ext}").is_file())
        wired = read(board / "wired/reports/manifest.json")
        self.assertEqual(
            wired["verified_pin_sets"],
            {
                "/V3V3": [["J1", "1"], ["R1", "1"], ["R2", "1"]],
                "/RETURN": [["D1", "1"], ["D2", "1"], ["J1", "2"]],
                "/LEFT": [["D1", "2"], ["R1", "2"]],
                "/RIGHT": [["D2", "2"], ["R2", "2"]],
            },
        )
        for net, count in (("left", 2), ("right", 1)):
            route = read(board / net / "reports/manifest.json")
            self.assertEqual(route["net"], "/" + net.upper())
            self.assertGreater(route["segments_added"], 0)
            self.assertEqual(route["drc_before"]["unconnected_items"], count)
            self.assertEqual(route["drc_after"]["unconnected_items"], count - 1)
        release = board / "release"
        manifest = read(release / "manifest.json")
        self.assertEqual(manifest["status"], "pass")
        self.assertEqual(manifest["checks"]["erc"]["violations"], 0)
        self.assertEqual(
            manifest["checks"]["drc"],
            {"violations": 0, "unconnected_items": 0, "schematic_parity": 0},
        )
        for name, key in (("bom.csv", "Reference"), ("placements.csv", "Ref")):
            self.assertCountEqual(
                [row[key] for row in rows(release / name)], ["D1", "D2", "R1", "R2"]
            )
        with ZipFile(release / "fabrication.zip") as plots:
            self.assertIsNone(plots.testzip())
            for suffix in (".drl", ".gbr"):
                self.assertTrue(any(name.endswith(suffix) for name in plots.namelist()), suffix)

    def check_clearances(self, model, board):
        report = read(model / "clearance.json")
        self.assertEqual(report["final_clearance"], "pass")
        for key, folder in (("eyes", board.parent), ("controller", model.parent / "fc/release")):
            revision = report["boards"][key]
            self.assertEqual(revision["board_sha256"], digest(folder / "board.step"))
            self.assertEqual(revision["manifest_sha256"], digest(folder / "manifest.json"))
        self.assertEqual(report["assembly_sha256"], digest(model / "assembly.step"))
        poses = read(model / "poses.json")
        # Check both placements against the populated KiCad export in its own coordinate system.
        source = bd.import_step(board)
        for name, origin in (("face-first", "face_first_mm"), ("face", "face_final_mm")):
            installed = bd.import_step(model / f"{name}.step")
            expected = bd.Pos(*poses[origin]) * bd.Rot(*poses["face_rotation_deg"]) * source
            np.testing.assert_allclose(verify.bounds(installed), verify.bounds(expected), atol=1e-5)
            self.assertAlmostEqual(installed.volume, source.volume, places=4)
        shift = np.subtract(poses["face_final_mm"], poses["face_first_mm"])
        np.testing.assert_allclose(shift, [0, 10, 0])
        rotors = poses["rotors_mm"]
        self.assertEqual(set(rotors), {"front_left", "front_right", "rear_left", "rear_right"})
        self.assertAlmostEqual(math.dist(rotors["front_left"], rotors["rear_right"]), 65)

        def fit(key, passed):
            measured = read(model / "checks" / key / "fit.json")
            for source in measured["inputs"].values():
                self.assertEqual(source["sha256"], digest(model / source["file"]))
            summary = measured["summary"]
            self.assertEqual(summary, report["checks"][key])
            self.assertEqual(summary["status"], "pass" if passed else "fail", key)
            self.assertEqual(summary["minimum_mm"], 0.5)
            self.assertEqual(summary["overlap_count"] == 0, passed, key)
            return measured

        parked = fit("parked", True)
        turned = fit("turned", False)
        self.assertEqual(parked["settings"]["rotate_deg"], [0, 0, 18])
        self.assertEqual(turned["settings"]["rotate_deg"], [0, 0, 36])
        self.assertEqual(parked["inputs"], turned["inputs"])
        self.assertAlmostEqual(parked["summary"]["measured_mm"], 1.26162, places=4)
        collision = bd.import_step(model / "checks/turned/interference.step")
        self.assertAlmostEqual(collision.volume, 0.342086, places=5)
        self.assertAlmostEqual(
            turned["summary"]["pairwise_overlap_mm3"], collision.volume, places=5
        )
        fit("face-first-frame", False)
        self.assertAlmostEqual(fit("face-frame", True)["summary"]["measured_mm"], 1.00806, places=4)
        for part in ("face-first", "face", "hood", "frame", "flight-stack"):
            for rotor, xyz in rotors.items():
                front = rotor.startswith("front")
                result = fit(f"{part}-{rotor}", not (part == "face-first" and front))
                settings = result["settings"]
                self.assertEqual(settings["translate_mm"], xyz)
                self.assertEqual(settings["sweep_radius_mm"], 15.5)
                self.assertEqual(settings["radial_play_mm"], 0.2)
                self.assertEqual(settings["axial_play_mm"], 0.2)
                if part == "frame":
                    self.assertAlmostEqual(result["summary"]["measured_mm"], 0.95, places=4)
                if part == "face" and front:
                    self.assertAlmostEqual(result["summary"]["measured_mm"], 3.06169, places=4)
                    self.assertIn("LED_D3", result["pairs"][0]["fixed"])

    def check_models(self, model):
        assembly = bd.import_step(model / "assembly.step")
        preview = verify.glb_bounds(model / "assembly.glb")
        for key, part, leaf in verify.nodes(assembly):
            if leaf:
                np.testing.assert_allclose(
                    preview.pop(key[1:]), verify.bounds(part), atol=0.15, err_msg=str(key)
                )
        # The preview adds solder lands and the smile. Check the lands against the
        # KiCad pad report independently of the Gerbers that drew them.
        for pad in read(model.parent / "fc/interface.json")["pads"]:
            bounds = preview.pop(("flight_controller", pad["ref"] + "_copper"))
            np.testing.assert_allclose(
                np.mean(bounds, axis=0)[:2], [-pad["x_mm"], -pad["y_mm"]], atol=0.001
            )
        self.assertEqual(set(preview), {("eyes", "smile_silkscreen")})

        def check(name, passed, actual, expected):
            self.assertTrue(passed, (name, actual, expected))

        for part in ("frame", "hood", "saddle"):
            verify.check_print(model / f"{part}.stl", bd.import_step(model / f"{part}.step"), check)

    def check_viewer_and_parts(self, model):
        page = (model / "turn.html").read_text(encoding="utf-8")
        data, _ = json.JSONDecoder().raw_decode(page.split("const data = ", 1)[1])
        self.assertNotIn("<!-- solids -->", page)
        self.assertIn('href="viewer.html"', page)
        self.assertEqual((data["start"], data["shift"], data["limit"]), (18, 10, 0.5))
        samples = data["samples"]
        self.assertEqual(len(samples), 19)
        self.assertAlmostEqual(samples[0]["gap"], 1.26162, places=4)
        self.assertGreater(samples[4]["gap"], data["limit"])
        self.assertLess(samples[5]["gap"], data["limit"])
        self.assertGreater(samples[8]["gap"], 0)
        self.assertGreater(samples[9]["volume"], 0)
        self.assertAlmostEqual(samples[-1]["volume"], 0.342086, places=5)
        self.assertAlmostEqual(data["sweep"]["gap"], 3.06169, places=4)
        self.assertTrue((model / "preview.png").is_file())
        html = (model / "viewer.html").read_text(encoding="utf-8")
        asset, _ = json.JSONDecoder().raw_decode(html.split("const asset = ", 1)[1])
        self.assertEqual(asset["focus"], "eyes")
        self.assertEqual(asset["views"]["detail0"]["group"], "flight_controller")
        camera = read(model / "checks/assembly.json")["display"]["camera"]
        self.assertAlmostEqual(asset["camera"]["yaw"], math.radians(camera["yaw_deg"]))
        self.assertAlmostEqual(asset["camera"]["pitch"], math.radians(camera["elevation_deg"]))
        self.assertEqual(asset["views"]["assembly"]["zoom"], camera["zoom"])
        groups = {g["name"]: g["explode"] for g in asset["groups"]}
        self.assertGreater(groups["hood"], groups["eyes"])
        parts = {row["ID"]: row for row in rows(model / "bom.csv")}
        for ref in ("M", "P"):
            self.assertEqual(parts[ref]["Qty"], "4")
        for i, side in enumerate(("Left", "Right"), 1):
            self.assertEqual(parts[f"EYE.D{i}"]["Part"], f"{side} eye LED (Yellow)")
            self.assertEqual(parts[f"EYE.R{i}"]["Part"], f"{side} LED current limit (680R)")
        self.assertEqual(parts["FC.U2"]["Part"], "Gyroscope and accelerometer")
        self.assertEqual(parts["FC.R8"]["Part"], "Motor 2 signal pull-down (100k)")
        self.assertIn("STM32F405RGT6", parts["FC.U1"]["Specification"])
        self.assertIn("ICM-42688-P", parts["FC.U2"]["Specification"])
        self.assertIn("0702SE II", parts["M"]["Part"])
        self.assertIn("Teeny1S", parts["ESC"]["Part"])
        for prefix, directory in (("FC", "fc"), ("EYE", "board")):
            fitted = rows(model.parent / directory / "release/bom.csv")
            self.assertCountEqual(
                [key for key in parts if key.startswith(prefix + ".")],
                [prefix + "." + r["Reference"] for r in fitted],
            )
            for item in fitted:
                self.assertTrue(item["MPN"])
                self.assertIn(item["MPN"], parts[prefix + "." + item["Reference"]]["Specification"])
        with ZipFile(model / "bom.xlsx") as book:
            self.assertIsNone(book.testzip())
            self.assertIn("xl/worksheets/sheet2.xml", book.namelist())

    def reject_missing_led(self, project):
        # A board can export successfully even if a footprint's mechanical model is missing.
        board = bd.import_step(project / "board/release/board.step")
        missing = next(p for p in board.children if p.label.startswith("LED"))
        partial = bd.Compound(children=[p for p in board.children if p is not missing])
        self.assertTrue(bd.export_step(partial, project / "partial.step"))
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                "airframe.py",
                "partial.step",
                "incomplete",
                "fc/release/board.step",
            ],
            cwd=project,
            capture_output=True,
            text=True,
            check=False,
            timeout=90,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("both LEDs", result.stderr)
        self.assertFalse((project / "incomplete/assembly.step").exists())
