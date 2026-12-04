# Check and export a KiCad project

For a Designer project use the [Altium workflow](altium.md). These commands expect KiCad source files.

Use the [circuit tools](circuit-authoring.md) or KiCad's editors to create the
schematic and layout. Before export, update the board from the schematic,
review the selected footprints, refill copper zones and save both files.
Check the stack, edge cuts, slots and drill rules against the chosen shop.
Keep a revision before any change to placement, tracks or filled planes.

## Set up native tools

Install KiCad separately. The scripts accept the KiCad 9 and 10 CLI families.
The repository exercises **9.0.2** with its matching stock libraries. Check
the reports on other releases. Use the CLI from the editor that saved your
project. On a fresh installation, initialize the stock symbol and footprint
tables in the editor. Missing library findings need investigation.

When opening a KiCad 9 project in 10, use a copy. Preserve the footprint
library revision and review the schematic-to-PCB update, including custom
manufacturer fields and datasheets. Library drift and missing fields can
produce real DRC and parity findings. Resolve them before comparing exports.

Set `PE_PLUGIN` to the installed plugin directory. Use Python 3.14. The scripts
look for `kicad-cli` on PATH and in the standard macOS application. Alternatively
append `--kicad /absolute/path/to/kicad-cli` to each command.

Keep the matching project, schematic and board together in a dedicated
directory. Include custom sheets, tables, footprints, rules and local models.
Use project-relative paths for portable designs. Snapshot any external
libraries separately and record their versions. Only open trusted projects.
The checker runs the installed CLI on a temporary copy and inventories the
local sources. It cannot freeze global libraries or repair broken references.

## Check a saved revision

```sh
python3 "$PE_PLUGIN/scripts/board.py" verify design/boards/control/project/control.kicad_pro checks/rev-b
```

Choose a fresh destination outside the native project. Read the JSON summary,
`manifest.json`, ERC and DRC reports and logs. The checker requires clean
reported sheets, board violations, connectivity and schematic parity,
including confirmation that KiCad actually ran parity. A nonzero result
blocks export. Saved ERC or DRC exclusions require a separate engineering
review outside automatic export. Inspect the ignored rules in the manifest,
filled zones and supplier constraints. Explain any accepted exceptions.
Never remove a rule or mark a pin unused just to get a clean result.

## Export one consistent set

```sh
python3 "$PE_PLUGIN/scripts/board.py" export design/boards/control/project/control.kicad_pro design/boards/control/export --step
```

Export repeats the checks. It records commands and hashes, checks the plotted
layer inventory and withholds manufacturing files if the run fails.

| Output | Review before using it |
| --- | --- |
| `fabrication.zip`, `gerbers/`, `drill/` | Inspect every copper layer, outline, masks, silkscreen, paste and metric drill registration in a Gerber viewer. The exporter expects a Gerber job file and drilled board. |
| `bom.csv` | One row per included reference. Set `--bom-fields Reference,Value,Footprint,Manufacturer,MPN,Datasheet` to the actual field names. Check blank values and excluded parts. |
| `placements.csv` | Check both sides, pin one, rotation, millimeters and drill/place origin. Bottom X retains the KiCad convention. Confirm supplier-specific rotations and fiducials. |
| Optional `board.step` | Uses the same origin, cuts via holes and omits parts marked do-not-populate. Check `step.log`, missing or substituted packages, heights, connectors and real overhangs against the placement list. |

An electrically clean report covers the saved rules. It leaves power integrity,
timing, thermal performance, firmware, model completeness and hardware tests
open. Record those separately. Use the populated export for the [fit check](fit.md)
and the exact saved revision for [purchasing and quote review](procurement.md).
If you convert supplier files, retain both versions and check each transformation.
No command here uploads a project, requests a quote or places an order.
