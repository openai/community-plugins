"""Build Pip around the KiCad export, check blade travel and make an offline viewer."""

import argparse
import itertools
import json
import os
import subprocess
import sys
from pathlib import Path

import build123d as bd

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SCRIPTS = Path(os.environ.get("PE_PLUGIN", HERE.parents[1])).resolve() / "scripts"
sys.path[:0] = [str(HERE), str(SCRIPTS)]
import airframe
import assembly_fit as fit
import motion
import parts
from engineering import digest


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def static_assembly(path):
    """Touching is expected at mounts. Reject shared material anywhere in the assembly."""
    solids = [
        (name, s, s.bounding_box())
        for name, part in fit.placed_leaves(bd.import_step(path), bd.Location(), "Pip")
        for s in part.solids()
    ]
    for (left, a, aa), (right, b, bb) in itertools.combinations(solids, 2):
        if any(x < y - 1e-6 for x, y in zip(aa.max, bb.min)) or any(
            x < y - 1e-6 for x, y in zip(bb.max, aa.min)
        ):
            continue
        if fit.measure_pair(a, b)[3]:
            raise ValueError(f"Installed parts overlap: {left} and {right}")
    return len(solids)


def check(out):
    poses = json.loads((out / "poses.json").read_text())
    checks = out / "checks"
    checks.mkdir()
    prop = out / "prop.step"
    results = {}

    def measure(key, part, keep, moving=prop, **pose):
        fixed = out / f"{part}.step"
        folder = checks / key
        folder.mkdir()
        report = fit.inspect(fixed, moving, dict(min_mm=0.5, **pose), folder if keep else None)
        report["inputs"] = {
            k: {"file": p.name, "sha256": digest(p)}
            for k, p in (("fixed", fixed), ("moving", moving))
        }
        save(folder / "fit.json", report)
        s = results[key] = report["summary"]
        print(
            f"{key:30} {s['status']:4}  {s['measured_mm']:.3f} mm gap"
            f"  {s['pairwise_overlap_mm3']:.3f} mm³ overlap",
            flush=True,
        )

    # First prove what happens to an actual blade when it turns another 18 degrees.
    for name, turn in (("parked", 0), ("turned", 18)):
        measure(
            name,
            "face-first",
            True,
            translate_mm=poses["rotors_mm"]["front_left"],
            rotate_deg=[0, 0, poses["front_left_deg"] + turn],
        )

    # Mirroring the prop to reverse pitch leaves radius and axial extent unchanged.
    # Keep representative STEP pairs for inspection. Every pair gets its own report.
    for part in ("face-first", "face", "hood", "frame", "flight-stack"):
        for rotor, xyz in poses["rotors_mm"].items():
            measure(
                f"{part}-{rotor}",
                part,
                rotor == "front_left",
                translate_mm=xyz,
                sweep_radius_mm=poses["sweep_radius_mm"],
                radial_play_mm=0.20,
                axial_play_mm=0.20,
            )
    for part in ("face-first", "face"):
        measure(f"{part}-frame", part, True, moving=out / "frame.step")
    return results


def checked_release(release, name):
    """Only consume the saved revision, even if a live KiCad project is open."""
    manifest = release / "manifest.json"
    record = json.loads(manifest.read_text(encoding="utf-8"))
    clean = {
        "erc": {"violations": 0},
        "drc": {"violations": 0, "unconnected_items": 0, "schematic_parity": 0},
    }
    if (
        record.get("command"),
        record.get("project"),
        record.get("status"),
        record.get("checks"),
    ) != ("export", name + ".kicad_pro", "pass", clean):
        raise ValueError(f"Expected a checked KiCad export for {name}")
    for file in (
        "board.step",
        "bom.csv",
        "placements.csv",
        f"gerbers/{name}-F_Cu.gbr",
        "fabrication.zip",
    ):
        if record.get("sha256", {}).get(file) != digest(release / file):
            raise ValueError(
                f"{file} differs from the KiCad export. Re-export the board and parts together."
            )
    return {
        "manifest_sha256": digest(manifest),
        "board_sha256": digest(release / "board.step"),
        "sources": record["source_sha256"],
    }


def build(eyes, controller, out):
    boards = {
        "eyes": checked_release(eyes, "eyes"),
        "controller": checked_release(controller, "pip-fc"),
    }
    airframe.build(eyes / "board.step", out, controller / "board.step")
    count = static_assembly(out / "assembly.step")
    results = check(out)
    passed = all(
        s["status"] == "pass"
        for key, s in results.items()
        if key not in ("parked", "turned") and not key.startswith("face-first-")
    )
    save(
        out / "clearance.json",
        {
            "final_clearance": "pass" if passed else "fail",
            "installed_solids": count,
            "boards": boards,
            "mounts_sha256": digest(out / "mounts.json"),
            "assembly_sha256": digest(out / "assembly.step"),
            "checks": results,
        },
    )
    parts.write(eyes, controller, out)
    offsets = {
        "hood": 1.55,
        "eyes": 1.05,
        "eye_leads": 0.54,
        "receiver": 0.37,
        "boost": 0.37,
        "flight_controller": -0.45,
        "mounts": -0.79,
        "esc": -1.08,
        "saddle": -1.45,
        "cell": -1.85,
    }
    for name in json.loads((out / "poses.json").read_text())["rotors_mm"]:
        offsets["motor_" + name] = 0.36
        offsets["prop_" + name] = 0.85
    display = {
        "title": "Pip",
        "subtitle": "65 mm quad · F405 flight controller and LED eyes",
        "details": {
            "flight_controller": {
                "label": "Flight controller",
                "camera": {"yaw_deg": 180, "elevation_deg": 72, "zoom": 1.23},
            }
        },
        "focus": "eyes",
        "focus_label": "Eye board",
        "explode": offsets,
        "camera": {"yaw_deg": 16, "elevation_deg": 19, "zoom": 1.45},
    }
    save(out / "checks/assembly.json", {"display": display})
    subprocess.run(
        [sys.executable, "-B", SCRIPTS / "assembly_display/build.py", out, out / "checks"],
        check=True,
    )
    motion.build(out, SCRIPTS.parent / "references/pip/turn.template.html")
    if not passed:
        raise SystemExit(
            "Final rotor clearance failed. Inspect clearance.json and revise the design."
        )
    print(
        f"Final clearances passed. Turn the blade in {out / 'turn.html'} or open {out / 'viewer.html'}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("eyes", type=Path, help="KiCad release directory produced by eyes.py")
    parser.add_argument(
        "controller", type=Path, help="KiCad release directory produced by controller/build.py"
    )
    parser.add_argument("out", type=Path, help="new output directory")
    args = parser.parse_args()
    build(args.eyes, args.controller, args.out)
