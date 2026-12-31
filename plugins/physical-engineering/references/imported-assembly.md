# Check a replacement display in a handheld device

A supplier offers a thicker display. Can the team keep the existing window? Start with the part record and the supplier's STEP. Check the model against the specified thickness, then measure the gap in the installed position. Keep at least **0.5 mm** between the display and window.

![Window section. The original display leaves 1.0 mm. Its thicker replacement leaves 0.3 mm, below the 0.5 mm limit.](../assets/display-clearance.svg)

Set `PE_PLUGIN` and `PE_RUNTIME` using the [assembly setup](assembly-designs.md#prepare-the-runtime-once). Run the blocks in order in a fresh workspace. The example uses two rectangular solids so you can check the arithmetic. It covers nominal fit. A real handheld also needs mounts, tolerances, cable space and a check for window deflection.

## Bring in the part

This block creates sample inputs so you can run the walkthrough without a supplier account. For a real project, copy your selected STEP and parts export here. Match the export to a specific part revision and check the datum. Here the origin is the display center and positive Z points toward the window. All lengths are in millimeters.

```sh
mkdir -p display/inputs/vendor display/geometry display/catalog
"$PE_RUNTIME/bin/python" - <<'PY'
import build123d as bd
bd.export_step(bd.Box(32, 20, 2), "display/inputs/vendor/display.step")
PY
printf 'item,revision,thickness_mm\nD1,B,2.0\n' > display/inputs/parts.csv
```

## Check the supplier model

Use a short project script to check part D1 against its specified thickness within 0.01 mm. The [exchange record](tool-exchange.md) ties its report to the script, parts export and STEP. If any file changes, the next check flags the stale record.

```sh
cat > display/inputs/analysis.py <<'PY'
import csv
from math import isclose
from pathlib import Path
import build123d as bd

here = Path(__file__).resolve().parent
with (here / "parts.csv").open() as stream:
    part, = [row for row in csv.DictReader(stream) if row["item"] == "D1"]
model = bd.import_step(here / "vendor/display.step")
thickness = model.bounding_box().size.Z
if not isclose(thickness, float(part["thickness_mm"]), abs_tol=0.01):
    raise ValueError("Check the display revision and export orientation")
(here / "report.txt").write_text(f"{part['item']} rev {part['revision']}, STEP thickness {thickness:.2f} mm\n")
PY
"$PE_RUNTIME/bin/python" display/inputs/analysis.py &&
python3 "$PE_PLUGIN/scripts/exchange.py" record display display-review \
  --source "Display B, thickness checked with inputs/analysis.py" \
  --input inputs/vendor/display.step --input inputs/parts.csv \
  --input inputs/analysis.py --output inputs/report.txt
```

## Place the window

Keep the supplier geometry in its original coordinates. The window center is 3 mm above the display center. Read inputs relative to the script so the recipient can rebuild in another directory.

```sh
cat > display/geometry/build.py <<'PY'
import sys
from pathlib import Path
import build123d as bd

out = Path(sys.argv[1])
inputs = Path(__file__).resolve().parents[1] / "inputs"
display = bd.import_step(inputs / "vendor/display.step")
display.label = "display"
display.color = bd.Color("#173F4B")
window = bd.Pos(0, 0, 3) * bd.Box(34, 22, 2)
window.label = "window"
window.color = bd.Color("#B4E8E0")
(out / "components").mkdir()
bd.export_step(window, out / "components/window.step")
assembly = bd.Compound(children=[display, window], label="panel")
bd.export_step(assembly, out / "assembly.step")
bd.export_gltf(assembly, out / "assembly.glb", binary=True)
PY

cat > display/assembly.json <<'JSON'
{
  "schema": 1,
  "id": "display",
  "include_inputs": true,
  "display": {
    "title": "Handheld panel", "subtitle": "Window clearance",
    "focus": "display", "focus_label": "Display", "explode": {"window": 0.5}
  },
  "bom": {"title": "Handheld panel", "scopes": ["Fitted", "Tools"]},
  "inspection": {
    "parts": {
      "D1": [{"node": "display", "center_mm": [0, 0, 0]}],
      "C1": [{"node": "window", "center_mm": [0, 0, 3], "component": "components/window.step"}]
    },
    "unmodeled": {}, "gaps": [],
    "fits": [{
      "id": "window", "min_mm": 0.5,
      "fixed": "components/window.step",
      "moving": "source/design/inputs/vendor/display.step"
    }]
  }
}
JSON

cat > display/catalog/parts.csv <<'CSV'
ID,Scope,Group,Part,Qty,Unit,Supply,Specification,Source
D1,Fitted,Electronics,Display,1,ea,Buy,Rev B,source/design/inputs/parts.csv
C1,Fitted,Case,Window,1,ea,Cut,Clear,components/window.step
CSV
echo 'Panel study only. Board and flex cable remain open.' > display/boards.md
echo '[Supplier thickness check](source/design/inputs/report.txt)' > display/handoff.md
```

## Inspect the result and rebuild

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-build display panel-b
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-verify panel-b
sh panel-b/rebuild.sh panel-b-rebuilt
```

Open `panel-b/viewer.html` and isolate the display. In `measurements.json`, `fit-window` should show **1.0 mm**. The display top is at Z = 1 and the underside of the window is at Z = 2. In `bom.xlsx`, follow D1 to its parts record. The copied analysis and report are under `source/design/inputs/`. Rebuilding remeasures the fit and checks the recorded files. Run the analysis separately to reproduce the thickness report.

## Evaluate a thicker replacement

Keep revision B intact. Try a **3.4 mm** display at the same center. Measure it directly against the delivered window with [`assembly-fit`](fit.md).

```sh
"$PE_RUNTIME/bin/python" - <<'PY'
import build123d as bd
bd.export_step(bd.Box(32, 20, 3.4), "candidate.step")
PY
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-fit \
  panel-b/components/window.step candidate.step candidate-fit --min-mm 0.5
```

Expect exit code **2**. The top moves to Z = 1.7. The solids still clear each other, but `candidate-fit/fit.json` shows only **0.3 mm**. The design needs another **0.2 mm** of nominal clearance to accept the replacement. If you change the window or mounting datum, check the revised model against the original limit. Keep the new part record, analysis and exchange record together in the next recipe.

## How much should the window move?

Suppose the panel stays centered, supplied thickness can be 0.08 mm above nominal and the window underside can sit 0.06 mm low. The extra thickness costs **0.04 mm** on this side. Moving the window up 0.35 mm would leave **0.30 + 0.35 − 0.04 − 0.06 = 0.55 mm** in this stack. That gives just 0.05 mm for all other effects, including flex. A rear-mounted display would lose the full thickness increase. Confirm the actual locating surfaces and drawing tolerances before machining the seat.
