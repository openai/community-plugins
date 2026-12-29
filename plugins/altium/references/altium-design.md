# Start an editable design in Altium Designer

Use this path for a **new, flat schematic and a rectangular two-layer board**.
It builds a matched EAGLE 7.7 XML schematic and PCB for Designer's
[Import Wizard](https://www.altium.com/documentation/altium-designer/design-tools-interfacing/eagle-import).
Only Python is needed to prepare the files. Designer performs the conversion
to editable SchDoc and PcbDoc documents. Check that conversion on your
installation before relying on the resulting project.

For an existing Designer project, keep the original native files and use
[the live workflow](altium.md). Avoid a round trip through another editor.

## Build the indicator

Set [`ALTIUM_PLUGIN`](altium.md#identify-the-source) to the Altium plugin directory.
Open PowerShell in a writable test folder. Use a fresh destination for each build.

```powershell
$design = Join-Path $env:ALTIUM_PLUGIN 'scripts/altium_design.py'
$example = Join-Path $env:ALTIUM_PLUGIN 'references/altium-indicator'
py -3.14 -IS $design build "$example/parts.json" "$example/wire.json" .\placed
if ($LASTEXITCODE -ne 0) { throw 'Inspect the placed design error' }
py -3.14 -IS $design build "$example/parts.json" "$example/wire.json" .\routed --layout "$example/layout.json"
```

Both folders contain `Design.sch`, `Design.brd`, the JSON inputs, an expected
pin CSV and their SHA-256 hashes in `manifest.json`. Stop on a nonzero exit.
The first board has three open connections. The second includes the three
planned routes. Each file pair belongs together. Keep the original sources
and export a separate copy of the imported project after any native edits.

1. In Designer, choose **File → Import Wizard → EAGLE Projects and Designs**.
   Enable the EAGLE feature if needed. Add the schematic and PCB from **one**
   folder. Retain all event, warning and error logs. Choose a new output
   directory. Review top and bottom copper, layer 20 (outline), drills,
   solder mask and paste mapping before finishing.
2. Keep both resulting documents together in one PCB project. Review
   [component links and synchronization](https://www.altium.com/documentation/altium-designer/sch-pcb/keeping-synchronized)
   before accepting changes. Match J1, R1 and D1, their exact pin numbers,
   packages, values and nets. Stop on proposed removal or replacement of
   parts, changes to pin membership or a different board outline.
3. Validate the project, inspect ERC and export the complete
   [Protel v1 netlist](altium.md#compare-a-schematic-export-with-or-without-mcp).
   For example, save the routed result as `observed.NET` and run the command
   below. The generated expectation detects conversion differences.
   Check the [reference pins](altium-indicator/expected.csv) or the optional
   Windows kit KiCad control. Verify J1.1 → R1.1, R1.2 → D1.2 (anode)
   and D1.1 (cathode) → J1.2. Verify the 680 Ω value and 3.3 V supply.
4. Check the 24 × 14 mm outline, two 1 mm plated holes at 2.54 mm pitch,
   pad orientation and component positions. Set the stack, rules and
   supplier constraints. Run batch DRC and inspect unconnected nets.
   For the placed board, use [native layout](altium-layout.md) to add
   the tracks. For the routed board, inspect the six existing 0.35 mm
   segments and the return bends. Never apply both routes on the same copy.
   Save, reopen and repeat the checks in [Windows qualification](altium-qualification.md).

```powershell
py -3.14 -IS "$env:ALTIUM_PLUGIN/scripts/altium.py" compare-nets .\routed\expected.csv .\observed.NET
```

The example supplies generic boxed symbols, test lands and designators.
Choose approved parts, reconcile pin types and polarity against datasheets,
add body outlines, silkscreen, courtyard, 3D models and manufacturer fields
before using the design for fit or production. No library or network service
is consulted during the build.

## Adapt the inputs

Copy all three example files to a new study. Change the inputs and rebuild in
another directory. Keep the same reference names across files.

- [parts.json](altium-indicator/parts.json) defines `board_mm` as width and
  height. Board and package coordinates are millimetres, X right, Y up from
  the board's lower left or the package origin. A component's `at_mm` places
  that origin. `rotation` is counterclockwise in 90° steps. Pads use local
  `at_mm` and `size_mm`. A positive `drill_mm` makes a round or square plated
  pad with equal X and Y dimensions. Other pads are rectangular top SMDs.
  Optional `roundness` is a whole percent of half the shorter pad dimension.
  For the control's 0.25 mm corner radii the closest EAGLE values give
  0.25 mm on D1 and 0.2475 mm on R1. Check the actual imported pads.
  The builder rejects touching or overlapping pad bounding boxes and pads
  reaching the outline. Run full clearance and manufacturing checks in Designer.
- Use uppercase package names and unique letter-plus-number references.
  Every schematic pin maps directly to a pad with the same identifier.
  `symbol_mm` gives the left, top, right and bottom edges on an A4 sheet,
  X right and **Y down**. A pin is `[side, offset_mm, direction]`. Measure
  the offset from the left on horizontal edges or the top on vertical edges.
  The terminal extends 2.54 mm outwards. Set the electrical direction using
  `in`, `out`, `io`, `oc`, `pwr`, `pas` or `hiz` according to the part.
- [wire.json](altium-indicator/wire.json) lists `connections`. Each entry needs
  an uppercase local `net` name, `pins` as pairs of reference and pin number
  strings, and `paths_mm` as lists of orthogonal sheet points. End each
  path at a pin or use separate labeled stubs for distant or branched
  connections. Every pin must appear once. Use native editing for crossings,
  intentional unconnected pins, existing labels, buses or multiple sheets.
- [layout.json](altium-indicator/layout.json) is optional. Use the
  [route schema](altium-layout.md) to select two-pad nets, specify bends,
  layers, widths and through-vias. Omit routes you want to draw in Designer.

## Verify a native schematic edit

For a small wiring addition, export the compiled pins before editing.
Use a plan containing **only the connections to add**, including every intended
pin on each target net. For the indicator, remove the LED_A wire and label on
a disposable copy, recompile and export the disconnected state. Then use this
plan to check the restoration. The coordinates describe the example source.
Read the actual terminal locations in Designer before drawing the wire.

```json
{"connections":[{"net":"LED_A","pins":[["R1","2"],["D1","2"]],"paths_mm":[[[99.06,71.12],[99.06,77.47]]]}]}
```

Save it as `restore.json`. With [experimental editing](https://docs.developer.altium.com/ad-mcp-docs/tools/editing/)
enabled and authorized on the copy, use this prompt. For manual testing,
draw the same connection in Designer and record how it was made.

> Confirm the active copy, sheet, variant and available tools. Inspect R1.2
> and D1.2 on the live sheet and stop if either already connects elsewhere.
> Restore just the wire and LED_A label between the two terminals. Check the
> sheet and rerun ERC. Show the compiled pin changes and leave saving to me.

Save the revision, reopen it, recompile and export the same inventory again.
Use two complete `Net,Designator,Pin` CSVs or two Protel v1 netlists. Keep
the ERC reports separately.

```powershell
py -3.14 -IS $design check .\restore.json .\before.csv .\after.csv
```

The check requires a gain in connectivity, exact target membership and
unchanged unrelated nets. It compares the listed pins only. Check missing
single-pin nets and unassigned pins separately, especially with Protel v1.
Review actual wire geometry, labels, ERC and board synchronization in Designer.
