# Build and verify a multi-part assembly

Use this workflow for an enclosure, fixture, or other assembly with multiple fitted parts and a bill of materials. Start with the user's brief and a directory in their workspace. The builder runs the CAD source you write, checks its exports against your declared limits and packages the result.

## Prepare the runtime once

Use the installed plugin root containing `scripts/engineering.py` as `PE_PLUGIN`. From the workspace, substitute the actual absolute installation path below. The supported host is macOS arm64 with Python 3.14 and uv. Setup downloads the pinned packages. Skip the setup command when that runtime is already prepared.

```sh
export PE_PLUGIN="/absolute/path/to/physical-engineering"
export PE_RUNTIME="${PE_RUNTIME:-$HOME/.cache/physical-engineering/runtime}"
python3 "$PE_PLUGIN/scripts/engineering.py" setup --runtime "$PE_RUNTIME"
```

## Start a new design

Record the mating features, coordinate system and measurable limits from the brief. The [display and window walkthrough](imported-assembly.md) starts with a supplied STEP and part record. The [two-jaw gauge walkthrough](new-assembly.md) builds both parts from scratch. Each gives the contents of a complete recipe.

```sh
mkdir -p "$PWD/my-design/geometry" "$PWD/my-design/catalog"
```

Once you have authored the files, build and inspect a first delivery, then repeat from just that delivery.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-build "$PWD/my-design" "$PWD/first-take"
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-verify "$PWD/first-take"
sh "$PWD/first-take/rebuild.sh" "$PWD/rehearsal"
```

Use a new or empty output directory for each build. Open **viewer.html** for the assembly, exploded view, isolated component and underside. Open **bom.xlsx** for the formatted parts and support sheets. The generated files work locally after setup.

To open on the working face of a design, set `display.camera` in `assembly.json`. For example, [Pip](pip/README.md) faces −Y in CAD. Use `{"yaw_deg": 16, "elevation_deg": 19, "zoom": 1.45}` to see its eyes. In the viewer a zero yaw looks from GLB +Z, and positive yaw moves toward +X. Elevation must be above 0° and below 90°. The still uses the same direction and frames the whole model. Zoom scales the assembly and underside views and must be positive and at most 4.

For a second close-up, add `"details": {"controller": {"label": "Controller", "camera": {"yaw_deg": 180, "elevation_deg": 72, "zoom": 1.2}}}` to `display`. Each key names another top-level GLB group. The viewer centers the selected group and hides the rest. Omit its camera to inherit the assembly direction and fit the group to the view.

To adapt an existing example, run this in a fresh workspace. `assembly-init` copies the entire recipe. Omitting `--from` selects the sensor enclosure. Use `--from whoop-65` for the reference aircraft.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-init "$PWD/my-design" --from sensor-enclosure
```

## Author a design

| Input | What the designer supplies |
| --- | --- |
| assembly.json | Design ID, display title, component to isolate, exploded-view offsets, BOM worksheet names and inspection requirements |
| geometry/build.py | Editable CAD generator. Its single argument is the output directory. Export a named assembly.step and matching assembly.glb, installed-coordinate component STEP files under components/, and bed-oriented STL files under print/. Use unique node names among siblings. The viewer reads named groups directly below the single GLB root. |
| catalog/parts.csv | Stable ID, scope, group, part, fitted quantity and unit, purchasing or make instructions, specification and source. Use the first configured scope for fitted items. Include hardware, connectors, wiring and applied materials. Classify supporting supplies in the other scope. A local source link names a file shipped in the handoff. |
| Optional `inputs/` | With `"include_inputs": true` in assembly.json, package selected external files, such as an enclosure STEP, supplier drawing, parts export, analysis script or solver report. The handoff preserves these under `source/design/inputs/`. |
| `boards.md` and optional `boards/` | For a [purely mechanical assembly](new-assembly.md), set `"mechanical_only": true` in `assembly.json` to omit `boards.md`. Otherwise record the board revision, mounting datums, connectors and service space. Document which details come from a manufacturer, a measurement or an assumption. Place supplied native ECAD sources in boards/ to carry them into the delivery. Electrical fabrication readiness requires its own design checks. |
| handoff.md | Assembly notes, open physical tests, and instructions specific to this design. This becomes the delivered README. |

Review externally supplied code before building. The builder runs `geometry/build.py` and copies the recipe's geometry modules under `source/design/geometry/`. Write geometry exports to the output directory. The builder manages the board attachments, BOM, viewer, preview, measurement report, README, rebuild script and manifest.

A mechanical-only recipe can still include notes in `boards.md`. The builder preserves and checks any notes you supply. If you add `boards/` or `catalog/procurement.json`, remove `mechanical_only` and include `boards.md`.

For a custom board, follow the [product workflow](product-workflow.md) to author the schematic and layout, run native checks and export fabrication files. KiCad has dedicated commands. Other editors can supply the equivalent files. Carry the revision, native sources, local libraries and reports in `boards/`. Add [procurement data](procurement.md) in `catalog/procurement.json` to trace each installed reference to a purchase line and a local quote request. Omit that file to keep the original two-sheet workbook. Review actual supplier terms separately.

## Bring in work from other tools

Keep native designs in their authoring tools. Copy the exact files this revision needs into `inputs/`. A STEP export supplies solids for measurement. Its editable feature history stays in the native project. Record the revision, configuration, units and placement datums in `handoff.md`. Include native files only when the recipient needs them and may receive them.

| Where you refer to an input | Example |
| --- | --- |
| Python in `geometry/build.py` | `Path(__file__).resolve().parents[1] / "inputs/vendor/display.step"` |
| An `inspection.fits` path, a `catalog/parts.csv` Source, or a link in `handoff.md` | `source/design/inputs/vendor/display.step` |
| An [exchange record](tool-exchange.md) created against the recipe | `inputs/vendor/display.step` |

For a thermal report, record the exact CAD export, solver deck, script and output together. A change to one of those files invalidates the record. Build and verification list the IDs they checked under `exchange_records`, separately from the geometry checks. Storing a report leaves the solver run to you. Record its version, settings, assumptions and results. Identify any conclusions still awaiting review.

**Review the contents, then set `"include_inputs": true` at the top level of `assembly.json`.** A recipe with an `inputs/` directory stops before packaging unless you opt in. The builder copies regular files recursively, including files without exchange records. Remove secrets, private supplier terms and unrelated exports. Symlinks and hidden paths are refused. The copy skips Finder's `.DS_Store` files and Python `__pycache__` directories. Keep generated results outside `inputs/` while building. The board purchasing workflow expects its own exports under `boards/` as described in the [procurement guide](procurement.md).

## Describe what to measure

For the general inspector, declare the actual STEP occurrence paths for each installed BOM ID under `inspection.parts`. Declare the world-coordinate bounding-box center in millimeters, the associated component STEP or print path where applicable, and measured gaps between named parts. A component pair can have the correct size while being in the wrong location. Define placement datums and limits from the brief before checking the exports. Use `inspection.unmodeled` to give reasons for installed items represented only in the BOM. The sensor enclosure recipe gives a complete example.

Choose the measurement that matches the requirement. Both checks measure the shortest three-dimensional separation between solids. Overlap counts as zero clearance, including material buried inside another solid.

| Check | Geometry and limits |
| --- | --- |
| `inspection.gaps` | Use two named nodes in their installed positions in `assembly.step`. Supply a positive minimum and an upper limit. See the [slot gauge](new-assembly.md). |
| [`inspection.fits`](fit.md#keep-the-requirement-in-the-handoff) | Use two STEP files with a minimum clearance. Positive overlap always fails. Apply the installation transform explicitly if needed. The viewer does not supply it. A conservative full-turn envelope is optional. |

Run standalone `assembly-fit` when you need the individual pairs, closest points and intersection solids for diagnosis. Keep the original limit when revising a failed interface.

The Whoop 65 recipe selects an aircraft-specific inspector for rotor sweep, motor mounts, controller mounting, latch engagement and battery support. A design with different geometry can use the general inspector and declare its own parts and limits. Additional required properties beyond those checks should remain explicitly unresolved until a suitable measurement exists.

For each printed occurrence, the default print pose preserves the installed orientation, centers its bounds in X and Y and places the bottom at Z = 0. If a different face should sit on the bed, declare `"print_rotation_deg": [90, 0, 0]` (or the required angles) alongside its `print` path and export the STL in that pose. The inspector applies right-handed rotations about fixed world X, then Y, then Z before centering and lowering the part onto the bed.

## Reproduce the result

On a new machine, inspect the delivered source and scripts first. From the delivery directory set `PE_RUNTIME` to an absolute path outside the delivery. If needed, run `python3 source/scripts/engineering.py setup --runtime "$PE_RUNTIME"` with uv available. Export `PE_RUNTIME` in the shell that runs verification and rebuild.

The build snapshots the design and tools into **source/**, checks the actual exports, reopens the workbook, and inventories the delivered files by SHA-256. A failed step leaves the last completed delivery intact. To remeasure an archived delivery using its own checker, run `python3 source/scripts/engineering.py assembly-verify .` from the delivery directory.

Use **rebuild.sh** to generate a separate output from the delivered source. It remeasures the original delivery, checks the file inventory, and compares the placed solids in the original and rebuilt assembly and component STEP files. For each named leaf, it checks the solid count, bounding box and volume of material that differs in either direction. The new manifest records the baseline manifest hash, tolerances and worst differences per STEP file under `reproduction.step_comparison`.

You can export intermediate design stages under `features/*.step`. Reproduction compares those solids too. STEP headers can contain different export timestamps. In `reviews/*.json`, a field ending in `sha256` may track a changed digest only when it matches the corresponding compared export. All other review values must agree.

The print meshes, colored assembly, viewer, still image, board guide, BOM, source and supplied inputs must match byte for byte. Keep physical measurements and electrical tests with the revision you tested.

## Account for cut stock and other measured quantities

By default each modeled occurrence contributes one unit to its BOM line. One bracket with `Qty` set to `1.0` counts the same as `1`. For a line bought by length, mass or another measured unit, give every occurrence on that line an `amount` in the BOM's `Unit`. For example, these two rail pieces use `0.3` m of stock in total.

```json
"RAIL": [
  {"node": "short_rail", "center_mm": [50, 0, 5], "amount": "0.1"},
  {"node": "long_rail", "center_mm": [100, 20, 5], "amount": "0.2"}
]
```

Put that entry inside `inspection.parts` and set the RAIL catalog row to `Qty=0.3`, `Unit=m`. Use positive decimal strings or positive integers for amounts. The verifier sums them exactly and compares the total to the catalog quantity. It checks your accounting against the named STEP occurrences. The amounts are design inputs. Measure actual stock use separately, including any cutting loss. Items with no modeled occurrence still need an explanation in `inspection.unmodeled`.
