# Can you plug in the board with the cover on?

The [KiCad indicator](new-board/README.md) has a two-pin power header, J1. The electrical checks pass. Now design a clear cover that lets a technician connect power from above without removing it. Keep **0.50 mm** between the cover and both the populated board and the space needed to insert the plug.

![Section through J1. A flat cover blocks the plug. An opening clears the insertion envelope by 0.55 mm on each side.](../assets/connector-access.svg)

## Follow J1 out of KiCad

Finish the indicator walkthrough. Stay in `indicator-study/` with the [CAD runtime](assembly-designs.md#prepare-the-runtime-once) ready. Run these blocks in order in one shell. You can also give Codex this task with your own board, cover and limits.

```text
Trace the power connector from the schematic through the fitted BOM,
placement and populated STEP. Show me whether I can plug it in with the
cover installed. Keep the failed design. Change the cover, show the new
clearance including tolerances, and tell me what to measure on a prototype.
```

```sh
pe() { python3 "$PE_PLUGIN/scripts/engineering.py" "$@"; }
cat release/bom.csv release/placements.csv
pe inspect-step release/board.step
```

| Evidence in this export | What it tells you |
| --- | --- |
| Schematic and `wired/reports/after.xml` | J1 pin 1 feeds the resistor on VCC. Pin 2 is the return. |
| `release/bom.csv` | J1 is a vertical 1×2 header on 2.54 mm pitch. The manufacturer part number is blank. |
| `release/placements.csv` | The footprint origin is (3, 10) mm on the top side. In this footprint that is pin 1. |
| STEP inventory and board layout | Pin 2 lies at (3, 7.46). Center the opening between pins at **(3, 8.73)**. The pin tips reach Z = 10.135 mm. |

The STEP label names a footprint. Match it to J1 by location and package. Centering the opening on the placement row would shift it **1.27 mm**, more than the available clearance. Check origins, rotation and side again for any other export.

## Test the flat cover

The board stays in its exported coordinates. The flat cover starts at Z = 10.50 mm. The example assumes a rectangular plug that moves straight down to the top of the header body. Reserve its path through the cover. The actual mating part is still to be selected.

Save the editable cover and insertion geometry. Dimensions are in millimeters.

```sh
mkdir access
cat > access/cover.py <<'PY'
from pathlib import Path
import build123d as bd

out = Path(__file__).parent
center = bd.Pos(3, 8.73, 11)
cover = bd.Pos(12, 7, 11) * bd.Box(32, 22, 1)
cut = bd.Box(5.4, 8.4, 3)
cut = bd.fillet(cut.edges().filter_by(bd.Axis.Z), radius=0.5)
# Maximum plug body 4.1 x 7.1, plus 0.10 relative offset each way in X and Y.
path = bd.Pos(3, 8.73, 4.135 + 8) * bd.Box(4.3, 7.3, 16)
for name, part in [("flat", cover), ("open", cover - center * cut), ("path", path)]:
    bd.export_step(part, out / (name + ".step"))
PY
"$PE_RUNTIME/bin/python" access/cover.py
```

Run each comparison separately. A measured failure returns **2** and saves the geometry. Exit **1** means the check did not finish.

```sh
pe assembly-fit release/board.step access/flat.step access/bare --min-mm 0.50
```

The gap is **0.365 mm**. Raising the cover by 0.50 mm clears the bare pins. Try the same change against the plug path.

```sh
pe assembly-fit release/board.step access/flat.step access/raised --translate-mm 0 0 0.50 --min-mm 0.50
```

```sh
pe assembly-fit access/path.step access/flat.step access/blocked --translate-mm 0 0 0.50 --min-mm 0.50
```

The board clears by **0.865 mm**. Open `access/blocked/interference.step` to see where the cover still blocks insertion.

## Cut an opening and repeat both checks

Keep the original cover height. Use a minimum finished opening of 5.4 × 8.4 mm with a maximum inside corner radius of 0.5 mm. The assumed maximum plug is 4.1 × 7.1 mm. Allow ±0.10 mm total relative misalignment along either axis. Expanding the plug by 0.10 mm on every side covers those offsets for straight insertion. Check the rounded corners in CAD as well as the widths on paper.

```sh
pe assembly-fit release/board.step access/open.step access/board-clear --min-mm 0.50
pe assembly-fit access/path.step access/open.step access/plug-clear --min-mm 0.50
```

Open the two `fit.step` files. Read `pairs[0]` in each `fit.json` to find what sets the limit. The insertion path deliberately includes space occupied by the pins. Test it against the cover only.

| Comparison | Minimum distance | Decision against 0.50 mm |
| --- | ---: | --- |
| Original cover to bare board | 0.365 mm | Fail |
| Raised cover to bare board | 0.865 mm | Pass |
| Raised cover to insertion path | 0 mm | Fail with 31.39 mm³ of overlap |
| Revised opening to bare board | 2.437 mm | Pass |
| Revised opening to insertion path | 0.550 mm | Pass under the assumed limits |

The insertion path sets the tighter limit. The arithmetic agrees with CAD. **(5.4 − 4.3) / 2 = 0.55 mm** per side, leaving **0.05 mm** beyond the requirement.

## Record what would change the decision

```sh
python3 "$PE_PLUGIN/scripts/exchange.py" record . cover-access \
  --source "Indicator, straight insertion, cover.py and assembly-fit at 0.50 mm" \
  --input release/board.step --input release/placements.csv --input release/bom.csv \
  --input access/cover.py --input access/open.step --input access/path.step \
  --output access/board-clear/fit.json --output access/plug-clear/fit.json
python3 "$PE_PLUGIN/scripts/exchange.py" check .
```

**Decision.** Carry the opening into the prototype. Keep purchasing open. Those plug dimensions and alignment limits are design assumptions. Select a matched header and plug, enter their part numbers and drawing revisions in the [parts records](procurement.md), and rerun with their actual limits. Add latch travel, permitted tilt and cable bend space as needed. Check mounting, retention, board underside and cover strength separately.

On the first article, measure the finished opening, corner radii and offset from the pin pair. Check the tightest gap through insertion and removal, including measurement uncertainty. Record the unit ID, component lot, method and result against the same limit. A plug that mates can still miss the clearance requirement.

For a repeatable product build, edit the cover in its owning CAD project, export the revision and carry both comparisons into [assembly checks](fit.md#keep-the-requirement-in-the-handoff). Attach the measurements and outstanding decisions to the matching change in your team's review process.
