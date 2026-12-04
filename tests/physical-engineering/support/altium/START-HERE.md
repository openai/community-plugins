# Test Physical Engineering with Altium Designer on Windows

This preview uses a small 3.3 V indicator as a reference. Keep the extracted
kit intact. Record results on your Windows installation using the
[qualification checklist](../../../../plugins/physical-engineering/references/altium-qualification.md).
You need Codex CLI, Python 3.14 and a licensed Designer installation with
scripting. The live Codex schematic tools also require the separate Designer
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
py -3.14 $ad --help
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
Copy-Item "$control\route.json" .
```

## Make a disposable Designer project

The recommended path is to recreate the indicator in Designer. Use the
[qualification checklist](../../../../plugins/physical-engineering/references/altium-qualification.md)
and the files under `control` as the reference. Save the new project as
`project\Indicator.PrjPcb` with `Indicator.PcbDoc` beside it. Use your own
approved libraries. Check the 24 × 14 mm outline, two copper layers, header
holes and LED polarity against `board.step`, `bom.csv` and `placements.csv`.
The KiCad positions use the lower-left drill origin. Library origins and
rotations can differ. Keep the reference names and pin numbers.

**Optional import trial.** The routed project under `control\kicad` uses
KiCad 9.0.2. Altium's [published support table](https://www.altium.com/documentation/altium-designer/design-tools-interfacing)
lists KiCad through 8.x. The [26.11.1 release notes](https://www.altium.com/documentation/altium-designer/public-release-notes)
record a layer-mapping fix for newer files. If trying the importer, use a
copy on 26.11.1 or newer. Inspect layers, nets, models and warnings. Record
import results separately. Continue with native recreation if import fails.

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
Use the [routing procedure](../../../../plugins/physical-engineering/references/altium-routing.md)
on a saved copy with only the LED_A connection open. Edit your copy of
`route.json` to match the actual net spelling and review the 0.35 mm width.
Close the saved board before staging the script.

```powershell
py -3.14 "$env:PE_PLUGIN\scripts\altium_route.py" .\project\Indicator.PcbDoc .\route.json .\route-review
```

Continue in Designer with inspection, cancellation, apply, undo and reopen
checks. Verify the open count falls from one to zero and review full ERC and
DRC reports. Capture fresh **Designer** outputs using the export guide.
Report each untested step explicitly. Keep the results local.

The reference design uses [KiCad stock library data](https://www.kicad.org/libraries/license/).
Install any needed tools, libraries and models separately. The supplied
STEP is a comparison model. No Designer project or native test result is
included.
