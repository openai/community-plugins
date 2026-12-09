# Test Physical Engineering with Altium Designer on Windows

This preview uses a small 3.3 V indicator as a reference. Keep the extracted
kit intact. Record results on your Windows installation using the
[qualification checklist](../../../../plugins/physical-engineering/references/altium-qualification.md).
You need Codex CLI, Python 3.14 and a licensed Designer installation with
scripting and EAGLE import. The live Codex schematic tools also require the separate Designer
MCP extension and license. You can do the manual checks without MCP.

## Install from the extracted folder

Extract the entire ZIP to a short writable path. Open PowerShell in the
folder containing this file. Review the plugin and scripts before running
them. These commands register the folder as a local Codex marketplace and
install its preview. Keep the folder in place.

```powershell
$kit = (Get-Location).Path
$env:PE_PLUGIN = Join-Path $kit 'plugins\physical-engineering'
$ad = Join-Path $env:PE_PLUGIN 'scripts\altium.py'
$control = Join-Path $kit 'control'
py -3.14 -IS .\check_kit.py
if ($LASTEXITCODE -ne 0) { throw 'Stop and check kit integrity and Python' }
codex plugin marketplace add $kit
codex plugin add physical-engineering@physical-engineering-preview
codex plugin list --marketplace physical-engineering-preview
```

Confirm that the preview is installed. Start a new Codex session for this
test and select the preview if you have multiple copies. Keep the PowerShell
window open for the commands below. Create a fresh sibling folder for edits.

```powershell
$work = Join-Path (Split-Path $kit -Parent) 'indicator-test'
New-Item -ItemType Directory -Path $work -ErrorAction Stop
Set-Location $work
Copy-Item "$kit\import\routed\layout.json" .
```

## Import the routed indicator first

The local check above rebuilds both pairs and checks the six pins against
the KiCad control. For the first native test, use **File → Import Wizard →
EAGLE Projects and Designs**. Select both `Design.sch` and `Design.brd`
from `import\routed`. Follow the [import guide](../../../../plugins/physical-engineering/references/altium-design.md).
Use an empty destination, retain the log and review the component links
and synchronization. The commands below assume you named the saved project
`project\Indicator.PrjPcb`. Substitute your actual paths if they differ.

The control files are independent KiCad 9.0.2 results. Check the two-layer
24 × 14 mm outline, header holes, polarity and placement against
`control\board.step`, `bom.csv` and `placements.csv`. Check all six copper
segments and zero opens. The import contains generic test footprints. Add
approved 3D models in Designer before comparing a populated STEP.

## Check the Windows result

Follow the [Designer connection and export guide](../../../../plugins/physical-engineering/references/altium.md).
Compile the project. Export **Design → Netlist for Project → Protel**
to the work folder as `Indicator.NET`. With MCP, also compare an independent
table of compiled pins by substituting `observed.csv` below. Use UTF-8
and the header `Net,Designator,Pin`. Keep the observed data independent.
The example below assumes Designer dropped all three leading slashes.
Omit each rename whose original spelling was retained.

```powershell
py -3.14 $ad inspect .\project\Indicator.PrjPcb
py -3.14 $ad compare-nets "$control\expected.csv" .\Indicator.NET `
  --rename '/VCC=VCC' --rename '/LED_A=LED_A' --rename '/RETURN=RETURN'
```

Require a match on three nets and six pins. Investigate every difference.

## Route a second copy

Import the pair from `import\placed` into a different project. Check for
exactly three unrouted connections. Review `layout.json` against the
imported pad locations and net names. Save and close the board. Adjust
the example path to point to this **unrouted** PcbDoc.

```powershell
py -3.14 -IS "$env:PE_PLUGIN\scripts\altium_layout.py" .\placed\Indicator.PcbDoc .\layout.json .\layout-review
```

Follow the [layout exercise](../../../../plugins/physical-engineering/references/altium-layout.md).
On the staged copy, use `InspectLayout`, then `ApplyLayout`. Test cancellation,
Undo and persistence on reopening. Compare with the first board. Require
the same three nets, six segments, zero opens and clean native checks.

## Verify and package the accepted revision

Complete the [Windows checklist](../../../../plugins/physical-engineering/references/altium-qualification.md)
including the schematic edit on a separate copy. Collect the actual PCB
pins with `ExportPcbPins`. Generate the native Output Job reports, BOM,
placements, Gerber X2 and drills. Follow [verify and export](../../../../plugins/physical-engineering/references/altium-release.md)
to check the accepted project and create the local package. Record the
Designer build, disabled rules and any untested steps. Keep results local.

The reference design uses [KiCad stock library data](https://www.kicad.org/libraries/license/).
Install any needed tools, libraries and models separately. The supplied
STEP is a comparison model. No Designer project or native test result is
included.
