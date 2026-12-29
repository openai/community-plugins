# Check and package Altium Designer outputs

Use `scripts/altium_release.py` with Python 3.14 to check a saved [Designer
snapshot](altium.md) against independent pin data and native reports. Run
Designer on Windows to generate the inputs. The checker runs offline. It
cannot launch validation, determine which rules were disabled, or prove that
a file came from a particular design revision. Keep the project unchanged
between validation, generation and capture. Never reuse a previous output
folder.

## Collect evidence in Designer

1. Save the project. Check the selected variant, review the schematic-to-PCB
   comparison and resolve all proposed changes. Repour and save the board.
   Review the rule scopes, exclusions, waivers and unrouted checks. Keep an
   independent expected pin table, such as the [indicator reference](altium-indicator/expected.csv).
2. Export the compiled [schematic netlist](altium.md) in flat Protel v1 format
   or use a UTF-8 CSV with the header `Net,Designator,Pin`. Use the actual
   project nets. Confirm that all power and single-pin nets are represented.
3. Reopen the saved board. Review the supplied
   [PCB pin reader](../scripts/altium_designer/Netlist.pas) and run
   **File → Run Script** with
   [Netlist.PrjScr](../scripts/altium_designer/Netlist.PrjScr) and
   `ExportPcbPins`. Check the board name in the save dialog. Choose a fresh
   `pcb.csv`, then inspect the reported number of free or unassigned pads.
   This script reads connected component pads and does not edit the PCB.
   It supports printable ASCII names without double quotes. If necessary,
   provide an independently exported UTF-8 PCB pin CSV or a compatible flat
   [PCB netlist](https://www.altium.com/documentation/altium-designer/pcb/understanding-connectivity).
   Investigate duplicate pad numbers and omissions. Never copy the schematic
   table to satisfy this step.
4. In the [Output Job](https://www.altium.com/documentation/altium-designer/preparing-for-manufacture/output-jobs/validation-reports)
   run **Electrical Rules Check** and **Design Rules Check**. Retain the
   original English HTML filenames. Include all-board clearance, short-circuit
   and unrouted checks. Review the enabled rules in this Output Job, which
   can differ from the interactive settings. Confirm successful compilation,
   zero warnings, violations and waivers, and that all expected checks ran.
   The parser rejects unknown report layouts. Preserve unsupported reports
   for manual review and keep automatic export blocked.
5. Generate the [BOM and placements](altium-csv.md) for the selected variant.
   Include all designators, including explicitly marked unfitted parts. For
   `export`, also generate the [fabrication files](https://www.altium.com/documentation/altium-designer/preparing-for-manufacture/output-jobs/fabrication-data)
   below. Include a populated STEP if checking mechanical fit.
6. Run [capture](altium.md) with `--erc`, `--drc` and the original files. Use
   `--fabrication` with a flat folder of plots and drills, and `--step` for a
   STEP file. Review the snapshot, especially the filenames, dates, stack,
   variant, part counts and plot registration, then keep its
   `manifest_sha256` separately from the files.

## Verify and export

Open PowerShell at the test folder. Set `ALTIUM_PLUGIN` to the extracted plugin
directory and `$control` to the kit's control directory. If using the bundled
indicator without the kit, set `$control` to the `references/altium-indicator`
folder and omit all three `--rename` pairs when the names already agree.
Use the digest, paths, layer count and confirmed net names for this board.

```powershell
$release = Join-Path $env:ALTIUM_PLUGIN 'scripts/altium_release.py'
$manifest = '.\design\boards\rev-b\manifest.json'
$reviewed = Read-Host 'Reviewed snapshot SHA-256'
$inputs = @(
  '--project', '.\project\Indicator.PrjPcb',
  '--expect-sha256', $reviewed,
  '--expected', "$control\expected.csv",
  '--schematic', '.\Indicator.NET',
  '--pcb', '.\pcb.csv',
  '--rename', '/VCC=VCC', '--rename', '/LED_A=LED_A', '--rename', '/RETURN=RETURN'
)
py -3.14 -IS $release verify $manifest @inputs
if ($LASTEXITCODE -ne 0) { throw 'Investigate Designer reports and net differences' }
py -3.14 -IS $release export $manifest .\package-b @inputs --layers 2
if ($LASTEXITCODE -ne 0) { throw 'No release package approved' }
```

`verify` compares the original project with the captured revision, reproduces
the normalized tables, checks report summaries and rule counts, compares
expected pins with the schematic and then compares the schematic with the
PCB. It checks the PCB references against the BOM, including excluded parts.
The comparisons cover listed pins only. Review unconnected pins, free pads,
footprint links and synchronization in Designer. Inspect the report dates
and independently confirm all inputs belong to the same run.

Add `--layers N` to verify the plot inventory too. `export` requires it and
repeats the checks before publishing a new folder containing the normalized
`bom.csv` and `placements.csv`, optional `board.step`, `fabrication.zip` and
a `manifest.json` receipt. The ZIP contains only the selected fabrication
files. Retain the source snapshot and three pin inventories separately with
the receipt. Use the original snapshot manifest for [review in Physical Engineering](altium.md#share-a-snapshot-with-physical-engineering).

## Fabrication profile

Use a single board and a single coordinate origin. Select **Gerber X2**.
Include every copper layer, the board profile, and top and bottom solder
mask, paste and legend. Export empty paste or legend layers when appropriate.
Use a common `TF.SameCoordinates` identifier and unit system. Supply either
X2 through-drill layers or Altium Excellon NC drill files with tool definitions
and coordinates. For NC, use absolute drill hits: select a defined tool
before each group, start with both X and Y, and select again after `T00`.
Subsequent hits may omit an unchanged axis. Routed slots, rapid moves and
other unsupported NC commands stop automatic export. Use supported X2
outputs or review the complete job manually; never omit holes or slots to
pass the check. Check the drill
registration in a viewer. Keep unrelated files and subdirectories out of the
fabrication folder. Use simple filenames and Gerber extensions beginning
with `.g`, or `.txt`, `.drl` or `.xln` for NC files.

The checker inspects the X2 file functions, stack order, coordinate identifiers,
units, termination, draw or flash markers on copper, profile and drill files,
and file checksums when present. It checks NC headers, tools and coordinates
and the STEP envelope when supplied. It cannot infer the actual stack from
the opaque PCB, detect a missing separate drill job, or check geometry,
clearances, mask polarity, aperture coverage, part orientation or supplier
compatibility. Inspect every plot and the populated model before sharing.
The preview excludes legacy plots without X2 metadata, panels and blind or
buried drills. Never strip unsupported features to make a check pass.
