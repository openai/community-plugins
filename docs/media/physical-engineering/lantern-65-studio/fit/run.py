"""Measure each Lantern 65 Studio laminate against the same released frame."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

ARCHIVE_SHA256 = "e9c598f8963124412eed23be4aa10f524e230cde540303cd89f331b6593f7067"
OPTIONS = ("square", "round", "release")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin", type=Path, required=True, help="Installed Physical Engineering directory")
    parser.add_argument("--out", type=Path, required=True, help="New directory for inputs and results")
    parser.add_argument("--min-mm", type=float, default=0.50, help="Required gap in mm (default 0.50)")
    args = parser.parse_args()
    cli = args.plugin.resolve() / "scripts" / "engineering.py"
    if not cli.is_file():
        parser.error(f"Missing {cli}")
    if not math.isfinite(args.min_mm) or args.min_mm < 0:
        parser.error("Use a finite, nonnegative clearance")
    out = args.out.resolve()
    if out.exists():
        parser.error("Choose a new output directory")

    inputs = out / "inputs"
    with Path(__file__).with_name("outlines.zip").open("rb") as stream:
        if hashlib.sha256(stream.read()).hexdigest() != ARCHIVE_SHA256:
            raise SystemExit("Studio geometry changed. Check the archive before comparing revisions.")
        inputs.mkdir(parents=True)
        with ZipFile(stream) as archive:
            for label in ("frame", *OPTIONS):
                path = inputs / f"{label}.step"
                path.write_bytes(archive.read(path.name))

    results = {}
    for label in OPTIONS:
        fixed, moving = inputs / "frame.step", inputs / f"{label}.step"
        result = out / label
        proc = subprocess.run(
            [sys.executable, "-B", cli, "assembly-fit", fixed, moving, result, "--min-mm", str(args.min_mm)],
            stdout=subprocess.PIPE, text=True, timeout=300,
        )
        if proc.returncode not in (0, 2):
            raise SystemExit(f"Measurement incomplete for {label}. Check the CAD runtime and inputs.")
        report = json.loads((result / "fit.json").read_text())
        for role, path in (("fixed", fixed), ("moving", moving)):
            if report["inputs"][role]["sha256"] != hashlib.sha256(path.read_bytes()).hexdigest():
                raise SystemExit(f"{label} measurement used a different {role} model")
        row = report["summary"]
        if row["status"] != {0: "pass", 2: "fail"}[proc.returncode]:
            raise SystemExit(f"Inconsistent result for {label}")
        results[label] = row
        print(f"{label:8} {row['status']:4}  gap {row['measured_mm']:.6f} mm  "
              f"overlap {row['pairwise_overlap_mm3']:.6f} mm³  regions {row['overlap_count']}")
    (out / "summary.json").write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
