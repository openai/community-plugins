# Author a connection in KiCad

Start with the electrical requirement. For a sensor interrupt, specify the exact
sensor output, input pin, voltage domain, polarity, pull resistor if needed and
firmware assignment. Check both package drawings and the relevant data sheet
tables. Record the source and page beside the pin choice. Carry one reference
through the schematic, copper, footprint and orderable BOM row.

## Start a new design

The [blank-board walkthrough](new-board/README.md) includes editable code for creating a schematic, placing footprints from its netlist and routing a complete small board.

1. In KiCad, create a project in its own directory. Place and annotate the
   symbols. Check symbol pin numbers against the ordered package, including
   power pins and any exposed pad. Assign footprints and manufacturer fields.
   Draw supply rails, bypass components, required straps and connectors. Mark
   deliberately unused pins only after checking their requirements.
2. Save the project. Keep a copy of this starting revision. Use the schematic
   editor directly for hierarchy, buses, junctions and complex edits. For a
   small addition to a flat sheet, Codex can write a wiring plan and apply it
   with `circuit.py wire`. Read the actual connection coordinates at pin ends.
3. Use Python 3.14 for the plugin commands and a trusted KiCad 9 or 10
   installation. Set `PE_PLUGIN` to the plugin directory. Add
   `--kicad /path/to/kicad-cli` if needed. Keep each output in a
   **new directory outside the input project**. Open the returned project for
   the next edit. The original stays unchanged.

## Draw schematic wires

For example, assume two test points with the contacts shown below. Replace
the coordinates and references with those in your own sheet. Save as
`wire.json`.

```json
{
  "connections": [{
    "net": "SENSE",
    "pins": [["TP1", "1"], ["TP2", "1"]],
    "paths_mm": [[[50.8, 50.8], [50.8, 55.88], [76.2, 55.88], [76.2, 50.8]]]
  }]
}
```

```sh
python3.14 "$PE_PLUGIN/scripts/circuit.py" wire input/probe.kicad_pro wire.json wired
```

List **every** intended reference and pin number, including any pull resistor.
Each path draws editable wires through its points and puts the same local label
at the first point. Separate labeled stubs can join distant pins. If the label
is already placed, set `"use_existing_labels": true` on that connection and
draw through its anchor. Use simple names such as `SENSE` or `DATA_READY`.
All coordinates are in millimeters, with up to four decimal places.

KiCad exports the netlist before and after the edit. The command checks that
each target gained connectivity, its exported pin set matches exactly and
other nets kept their names and members. Inspect `wired/reports/before.xml`,
`after.xml` and `erc.json`. Open `wired/project/probe.kicad_pro` and highlight
`/SENSE`. Check label legibility, dangling stubs, overlapping wires and all
electrical rules check (ERC) findings. A `wired` result can still have ERC
findings. The PCB is unchanged at this stage.

## Place and route actual copper

In PCB Editor use **Update PCB from Schematic**. Check the proposed footprint
links before accepting. Set the board stack, fabricator limits, net classes,
outline and keepouts. Place constrained interfaces first. Check pin 1, mating
access, decoupling loops and return paths. Save the placement. Highlight the
same net and inspect its unrouted pads.

Use KiCad's interactive router for general work, including vias and branched
nets. If using a separate router, keep its input, constraints and output,
import into a fresh copy and inspect what changed. Record which tool did the
routing. Preserve before and after views at the same zoom.

For one simple two-pad connection, Codex can instead add explicit straight
track segments on `F.Cu` or `B.Cu`. Use **board** coordinates. Read the pad
positions in PCB Editor or the native DRC report. Choose the width from the
electrical requirement and board rules. For example, if those pads are at
(60, 60) and (75, 65), save this path as `route.json`.

```json
{
  "net": "/SENSE",
  "pins": [["TP1", "1"], ["TP2", "1"]],
  "layer": "F.Cu",
  "width_mm": 0.25,
  "path_mm": [[60, 60], [65, 65], [75, 65]]
}
```

The exact board net name includes the leading slash for this local label.
Both the schematic and board must identify the same two contacts. The first
and last points must match the respective pad positions on one open connection
in native DRC. The command adds only the specified segments. It checks schematic
parity before and after, requires that exact open to disappear, preserves
unrelated opens and rejects new reported violations. Existing findings can
remain. Review the counts in `reports/manifest.json` inside your selected
output directory, the native reports and the highlighted copper in the saved project.

Choose one routing command. To save filled zones with KiCad 9, skip to
[Refill copper zones](#refill-copper-zones). Otherwise run the command below.
Keep the same shell for the final checks and stop on any command failure.

```sh
python3.14 "$PE_PLUGIN/scripts/circuit.py" route wired/project/probe.kicad_pro route.json routed
project=routed/project/probe.kicad_pro
```

## Refill copper zones

For a zoned board on KiCad 9, use the matching installation's Python with
`pcbnew`. Pass its absolute path explicitly. On macOS the 9.0.2 application
includes the interpreter below. On Debian or Ubuntu with the distribution's
KiCad 9 package, check `/usr/bin/python3` for the module. Verify the version
matches `kicad-cli version`.

```sh
export PE_KICAD_PYTHON=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
"$PE_KICAD_PYTHON" -I -c 'import pcbnew; print(pcbnew.GetBuildVersion())'
python3.14 "$PE_PLUGIN/scripts/circuit.py" route wired/project/probe.kicad_pro route.json routed-filled \
  --pcbnew-python "$PE_KICAD_PYTHON"
project=routed-filled/project/probe.kicad_pro
```

Use only a trusted interpreter. The helper runs it in isolated mode and
requires an exact KiCad 9 version match. Before each DRC it refills the board
copper zones, saves the working board and reopens it to check the fills. Use
PCB Editor for copper zones embedded in footprints. KiCad may normalize board
formatting. The input and project settings remain intact.
`reports/manifest.json` records both saved board hashes and filled zone IDs.

Without that option, a CLI supporting `--refill-zones` refreshes copper in
memory for both checks. The saved board can still contain stale fills, so
`reports/manifest.json` records `routed_pending_refill` even when DRC passes.
If the CLI cannot refill, routing a zoned board stops unless you explicitly
allow a draft with `--allow-pending-refill`. Both paths require you to
**refill and save in PCB Editor**, then check the saved revision before export.

## Close the review

Finish routing in the selected project. Review rules, exclusions, return paths,
edge clearance, footprint orientation and mechanical fit. Refill any zones
and save after the last edit. If you made another copy or opened a new shell,
set `project` to the final saved `.kicad_pro` before checking and exporting it.

```sh
python3.14 "$PE_PLUGIN/scripts/board.py" verify "$project" checks
python3.14 "$PE_PLUGIN/scripts/board.py" export "$project" fabrication --step
```

Inspect the [manufacturing files and populated STEP](board-design.md).
Keep the plan, original sheet or board and native reports alongside the
working copy. A passing connection check establishes the reported connectivity
under the project rules. Electrical performance and hardware behavior still
need engineering review and bench testing.

KiCad documents the [schematic records](https://dev-docs.kicad.org/en/file-formats/sexpr-schematic/),
[board records](https://dev-docs.kicad.org/en/file-formats/sexpr-pcb/) and CLI
options for [9](https://docs.kicad.org/9.0/en/cli/cli.html)
and [10](https://docs.kicad.org/10.0/en/cli/cli.html).
