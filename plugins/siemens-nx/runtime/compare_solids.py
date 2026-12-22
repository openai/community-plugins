"""Compare two placed, single-solid STEP revisions without modifying either file."""
import importlib.util
import json
import math
import sys
from pathlib import Path

# -I removes the script directory. Load only our own reader, never a user module.
spec = importlib.util.spec_from_file_location("check_fit", Path(__file__).with_name("check_fit.py"))
fit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fit)
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut  # noqa: E402


def regions(operation):
    fit.require(operation.IsDone() and not operation.Shape().IsNull()
                and fit.BRepCheck_Analyzer(operation.Shape()).IsValid(), "Incomplete solid operation.")
    it = fit.TopExp_Explorer(operation.Shape(), fit.TopAbs_SOLID)
    total, count, boxes = 0.0, 0, []
    while it.More():
        solid = it.Current()
        volume = fit.volume(solid)
        total += volume
        # Bound the tool response, but include every region in the total.
        if count < 16:
            boxes.append(dict(volume_mm3=volume, bounds_mm=fit.bounds(solid)))
        count += 1
        it.Next()
    return total, count, boxes


def compare(before, after):
    paths = (before, after)
    fit.require(all(p.is_absolute() and not str(p).startswith(("//", "\\\\")) and p.suffix == ".step"
                    for p in paths), "Use absolute local .step paths.")
    blobs = [fit.read(p) for p in paths]
    a, b = [fit.reopen(data, role, 1)[0][1] for data, role in zip(blobs, ("before", "after"))]
    va, vb = fit.volume(a), fit.volume(b)
    removed, nr, r = regions(BRepAlgoAPI_Cut(a, b))
    added, na, s = regions(BRepAlgoAPI_Cut(b, a))
    common, _, _ = regions(fit.BRepAlgoAPI_Common(a, b))
    # A failed or empty Boolean must not silently certify an equal-volume edit.
    fit.require(math.isclose(removed + common, va, rel_tol=1e-8, abs_tol=1e-6)
                and math.isclose(added + common, vb, rel_tol=1e-8, abs_tol=1e-6),
                "Material differences do not reconcile with the source solids.")
    fit.require(all(fit.read(p) == blob for p, blob in zip(paths, blobs)), "A revision changed during comparison.")
    return dict(engine="Open CASCADE via OCP " + fit.OCP.__version__,
                before_sha256=fit.sha(blobs[0]), after_sha256=fit.sha(blobs[1]),
                before_volume_mm3=va, after_volume_mm3=vb,
                removed_mm3=removed, added_mm3=added, common_mm3=common,
                removed_count=nr, added_count=na, removed_regions=r, added_regions=s)


if __name__ == "__main__":
    try:
        fit.require(len(sys.argv) == 3, "Expected a before and after STEP path.")
        fit.Message.DefaultMessenger_s().ChangePrinters().Clear()
        print(json.dumps(compare(Path(sys.argv[1]), Path(sys.argv[2])), allow_nan=False))
    except Exception as exc:
        reason = str(exc) if isinstance(exc, fit.Refused) else "Unable to compare the supplied solids."
        print(json.dumps(dict(status="unknown", reason=reason)))
        sys.exit(1)
