# Test the Altium plugin with Designer on Windows

This preview uses a small 3.3 V indicator as a reference. Keep the extracted
kit intact. Record results on your Windows installation using the
[qualification checklist](../../../../plugins/altium/references/altium-qualification.md).
The kit self-check needs only Python 3.14. For the complete workflow,
use Codex CLI and licensed Designer 26.5 or later with scripting and EAGLE
import. The live schematic tools also require the separate Designer MCP
extension and license. You can do the manual checks without MCP.

## Install from the extracted folder

Extract the entire ZIP to a short writable path. Open PowerShell in the
folder containing this file. Review the plugin and scripts before running
them. These commands register the folder as a local Codex marketplace and
install its preview. Keep the folder in place.

```powershell
$kit = (Get-Location).Path
$env:ALTIUM_PLUGIN = Join-Path $kit 'plugins\altium'
$ad = Join-Path $env:ALTIUM_PLUGIN 'scripts\altium.py'
$control = Join-Path $kit 'control'
py -3.14 -IS .\check_kit.py
if ($LASTEXITCODE -ne 0) { throw 'Stop and check kit integrity and Python' }
codex plugin marketplace add $kit
codex plugin add altium@altium-preview
codex plugin list --marketplace altium-preview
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

The local check above rebuilds both pairs and checks their pins against
the six-pin reference. For the first native test, use **File → Import Wizard →
EAGLE Projects and Designs**. Select both `Design.sch` and `Design.brd`
from `import\routed`. Follow the [import guide](../../../../plugins/altium/references/altium-design.md).
Use an empty destination, retain the log and review the component links
and synchronization. The commands below assume you named the saved project
`project\Indicator.PrjPcb`. Substitute your actual paths if they differ.

Check the two-layer 24 × 14 mm outline, header holes, polarity, placement,
six copper segments and zero opens. The import contains generic test
footprints. Add approved 3D models in Designer before comparing a populated STEP.

Every kit includes `control\expected.csv` and `control\route.json`. If
`control\kicad` is present, the kit also includes independent KiCad 9.0.2
results. Compare the imported board with `control\board.step`, `control\bom.csv`
and `control\placements.csv` in that case. Otherwise record this comparison
as skipped.

## Check the Windows result

Follow the [Designer connection and export guide](../../../../plugins/altium/references/altium.md).
Compile the project. Export **Design → Netlist for Project → Protel**
to the work folder as `Indicator.NET`. With MCP, also compare an independent
table of compiled pins by substituting `observed.csv` below. Use UTF-8
and the header `Net,Designator,Pin`. Keep the observed data independent.
The example below assumes Designer dropped all three leading slashes.
Omit each rename whose original spelling was retained.

```powershell
py -3.14 -IS $ad inspect .\project\Indicator.PrjPcb
py -3.14 -IS $ad compare-nets "$control\expected.csv" .\Indicator.NET `
  --rename '/VCC=VCC' --rename '/LED_A=LED_A' --rename '/RETURN=RETURN'
```

Require a match on three nets and six pins. Investigate every difference.

## Route a second copy

Import the pair from `import\placed` into a different project. Check for
exactly three unrouted connections. Review `layout.json` against the
imported pad locations and net names. Save and close the board. Adjust
the example path to point to this **unrouted** PcbDoc.

```powershell
py -3.14 -IS "$env:ALTIUM_PLUGIN\scripts\altium_layout.py" .\placed\Indicator.PcbDoc .\layout.json .\layout-review
```

Follow the [layout exercise](../../../../plugins/altium/references/altium-layout.md).
On the staged copy, use `InspectLayout`, then `ApplyLayout`. Test cancellation,
Undo and persistence on reopening. Compare with the first board. Require
the same three nets, six segments, zero opens and clean native checks.

## Verify and package the accepted revision

Complete the [Windows checklist](../../../../plugins/altium/references/altium-qualification.md)
including the schematic edit on a separate copy. Collect the actual PCB
pins with `ExportPcbPins`. Generate the native Output Job reports, BOM,
placements, Gerber X2 and drills. Follow [verify and export](../../../../plugins/altium/references/altium-release.md)
to check the accepted project and create the local package. Record the
Designer build, disabled rules and any untested steps. Keep results local.

The optional KiCad project uses [KiCad stock library data](https://www.kicad.org/libraries/license/).
Install any needed tools, libraries and models separately. The optional
STEP is a comparison model. No Designer project or native test result is
included.
