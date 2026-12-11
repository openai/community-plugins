"""Compare rebuilt STEP exports by named, placed material, independent of STEP headers."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import build123d as bd
import numpy as np

from verify_assembly import bounds, nodes, symmetric_volume


MAX_BOUNDS_MM = 0.00001
MAX_RESIDUAL_MM3 = 0.001


def leaves(path):
    tree = bd.import_step(path)
    result = {}
    for key, shape, is_leaf in nodes(tree):
        if not is_leaf:
            continue
        solids = shape.solids()
        if key in result or not solids or not shape.is_valid or not all(
                np.isfinite(s.volume) and s.volume > 0 for s in solids):
            raise ValueError(f"Invalid or duplicate STEP leaf in {path.name}: {key}")
        result[key] = shape
    if not result:
        raise ValueError(f"No STEP leaves in {path.name}")
    return result


def compare_file(original, rebuilt):
    before, after = leaves(original), leaves(rebuilt)
    if before.keys() != after.keys():
        raise ValueError(f"Named STEP occurrences changed in {original.name}")
    max_drift = max_residual = 0.0
    for key, a in before.items():
        b = after[key]
        drift = float(np.max(abs(bounds(a) - bounds(b))))
        residual = symmetric_volume(a, b, MAX_BOUNDS_MM)
        if (len(a.solids()) != len(b.solids()) or not np.isfinite(drift)
                or drift > MAX_BOUNDS_MM or residual > MAX_RESIDUAL_MM3):
            raise ValueError(f"Rebuilt STEP differs in {original.name}, {'/'.join(key)}: "
                             f"bounds drift {drift:g} mm, symmetric difference {residual:g} mm³")
        max_drift = max(max_drift, drift)
        max_residual = max(max_residual, residual)
    return {"named_leaves": len(before), "max_bounds_drift_mm": max_drift,
            "max_symmetric_difference_mm3": max_residual}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rebuilt", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    names = ["assembly.step", *(p.relative_to(args.baseline).as_posix()
                               for directory in ("components", "features")
                               for p in sorted((args.baseline / directory).rglob("*.step")) if p.is_file())]
    files = {name: compare_file(args.baseline / name, args.rebuilt / name) for name in names}
    report = {"bounds_tolerance_mm": MAX_BOUNDS_MM, "symmetric_difference_tolerance_mm3": MAX_RESIDUAL_MM3,
              "files": files}
    args.report.write_text(json.dumps(report, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
