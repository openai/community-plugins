# Build a four-millimeter slot gauge in an empty workspace

The brief is to position two removable jaws with a 4.0 ± 0.1 mm opening. Each jaw is a separate print. This example checks the gap in the installed model. A physical gauge block would still have to pass between the mounted prints.

Prepare the runtime and set `PE_PLUGIN` and `PE_RUNTIME` as described in the [assembly guide](assembly-designs.md). Start in an empty workspace.

```sh
mkdir -p "$PWD/my-design/geometry" "$PWD/my-design/catalog"
```

Save the following four files under `my-design/`. The gauge is purely mechanical, so set `"mechanical_only": true` and omit `boards.md`. Set the acceptance limits before writing the model. The part IDs connect the inspection records, the print files and the parts list.

## assembly.json

```json
{
  "schema": 1,
  "id": "slot-gauge",
  "mechanical_only": true,
  "display": {
    "title": "Slot gauge", "subtitle": "Two removable jaws",
    "camera": {"yaw_deg": -167, "elevation_deg": 34, "zoom": 1},
    "focus": "right", "focus_label": "Right jaw", "explode": {"right": 0.5}
  },
  "bom": {"title": "Slot gauge", "scopes": ["Fitted", "Tools"]},
  "inspection": {
    "parts": {
      "J1": [{"node": "left", "center_mm": [-6, 0, 2], "component": "components/left.step", "print": "print/left.stl"}],
      "J2": [{"node": "right", "center_mm": [6, 0, 2], "component": "components/right.step", "print": "print/right.stl"}]
    },
    "unmodeled": {},
    "gaps": [{"id": "slot", "nodes": ["left", "right"], "min_mm": 3.9, "max_mm": 4.1}]
  }
}
```

## geometry/build.py

```python
import sys
from pathlib import Path
import build123d as bd

out = Path(sys.argv[1])
(out / 'components').mkdir()
(out / 'print').mkdir()
jaws = []
for name, x in [('left', -6), ('right', 6)]:
    jaw = bd.Pos(x, 0, 2) * bd.Box(8, 20, 4)
    jaw.label = name
    bd.export_step(jaw, out / 'components' / (name + '.step'))
    bd.export_stl(bd.Pos(-x, 0, 0) * jaw, out / 'print' / (name + '.stl'))
    jaws.append(jaw)
assembly = bd.Compound(children=jaws, label='gauge')
bd.export_step(assembly, out / 'assembly.step')
bd.export_gltf(assembly, out / 'assembly.glb', binary=True)
```

## catalog/parts.csv

```csv
ID,Scope,Group,Part,Qty,Unit,Supply,Specification,Source
J1,Fitted,Jaws,Left jaw,1,ea,Print,8 x 20 x 4 mm,print/left.stl
J2,Fitted,Jaws,Right jaw,1,ea,Print,8 x 20 x 4 mm,print/right.stl
G1,Tools,Inspection,Gauge block,1,ea,Borrow,4 mm,
```

## handoff.md

```text
Set the jaws on a flat surface with their centers 12 mm apart. Check the
printed slot with a 4 mm gauge block and measure the gap along its length.
Mounting hardware and print shrinkage still need to be evaluated.
```

## Build and check

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-build "$PWD/my-design" "$PWD/first-take"
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-verify "$PWD/first-take"
sh "$PWD/first-take/rebuild.sh" "$PWD/rehearsal"
```

Find `gap-slot` in `first-take/measurements.json`. The measured gap should be 4.0 mm. Open the two component STEP files to see their installed positions and the two STL files to see their individual print positions. The Fitted sheet links each jaw to its print. The Tools sheet lists the gauge block separately.
