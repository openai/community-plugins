# Build a 3.3 V indicator from an empty folder

Connect a red LED and a 680 Ω resistor in series across a two-pin header.
With 3.3 V on pin 1, return on pin 2 and an assumed 2.0 V LED drop, the
estimated current is 1.9 mA. The board is 24 × 14 mm with two copper layers.

The [editable example](indicator.py) places stock symbols, draws the outline
and assigns stock footprints using the wired schematic's netlist. The plugin
draws the wires and copper from explicit paths, checks each revision in KiCad
and exports the final board. You can open the native project after each step.

## Prepare the tools

This example uses the **macOS KiCad 9.0.2 bundle**, including its stock
libraries and matching `pcbnew` Python module. The example reads three
standalone definitions from that release's library format. For another
version, use the [general circuit workflow](../circuit-authoring.md).

Set `PE_PLUGIN` to the installed Physical Engineering directory. Set
`PE_PYTHON` to an absolute Python 3.14 executable for the plugin commands.
If you prepared the [CAD runtime](../assembly-designs.md#prepare-the-runtime-once),
use `export PE_PYTHON="$PE_RUNTIME/bin/python"`. The separate
`PE_KICAD_PYTHON` interpreter loads KiCad's own board editing tools.
For a standard macOS installation, set the native tools as follows.

```sh
app=/Applications/KiCad/KiCad.app/Contents
export PE_KICAD_CLI="$app/MacOS/kicad-cli"
export PE_KICAD_PYTHON="$app/Frameworks/Python.framework/Versions/Current/bin/python3"
```

## Create the project

Start in an empty writable directory outside the plugin. Run the blocks in
order in one shell. Stop if any command fails. The example uses new
project-local settings and library tables.

```sh
mkdir indicator-study && cd indicator-study
cp "$PE_PLUGIN/references/new-board/indicator.py" .
export KICAD_CONFIG_HOME="$PWD/settings"
mkdir -p "$KICAD_CONFIG_HOME/9.0"
stock="$(dirname "$PE_KICAD_CLI")/../SharedSupport/template"
cp "$stock/sym-lib-table" "$stock/fp-lib-table" "$KICAD_CONFIG_HOME/9.0/"
scripts="$PE_PLUGIN/scripts"
"$PE_KICAD_PYTHON" -I -B indicator.py sheet
"$PE_PYTHON" -B "$scripts/circuit.py" wire symbols/indicator.kicad_pro wire.json wired --kicad "$PE_KICAD_CLI"
```

Compare the original sheet with `wired/project/indicator.kicad_sch`.
Follow `LED_A` from resistor pin 2 to LED pin 2. Check all six pin memberships
in `wired/reports/after.xml` and review the electrical report.

## Place the parts and route three connections

```sh
"$PE_KICAD_PYTHON" -I -B indicator.py place
project=placed/indicator.kicad_pro
for signal in VCC LED_A RETURN; do
  "$PE_PYTHON" -B "$scripts/circuit.py" route "$project" "$signal.json" "routed-$signal" \
    --kicad "$PE_KICAD_CLI" || break
  project="routed-$signal/project/indicator.kicad_pro"
done
```

Inspect the placed board and each routed copy. The native reports should
show the open count fall from three to two, one and zero. The return path
bends around the packages. Check polarity against the pin numbers.

## Verify and export

```sh
final=routed-RETURN/project/indicator.kicad_pro
"$PE_PYTHON" -B "$scripts/board.py" verify "$final" checks --kicad "$PE_KICAD_CLI"
"$PE_PYTHON" -B "$scripts/board.py" export "$final" release --step --kicad "$PE_KICAD_CLI"
```

Open `release/board.step` and check for the substrate, header, resistor and
LED. Inspect the plots and drills in `release/fabrication.zip`. Cross-check
the three BOM and placement rows. The packages are generic. Manufacturer,
order code and datasheet are unassigned. Select real parts, check ratings,
polarity and shop constraints, and test brightness on a prototype.

## Design the cover

Continue with [the power connector and cover](../indicator-enclosure.md).
Use the actual J1 placement and populated STEP from this run. Compare two
covers, inspect the blocked insertion path and measure the revised opening.

## Change the design

Start a second study and edit its copy of `indicator.py` before the sheet
step. Change `WIDTH_MM`, `HEIGHT_MM` or the resistor value in `PARTS`.
If moving parts, review silkscreen positions and the return bends in
`place()`. If changing symbols, update the pin anchors in `SIGNALS` and
check footprint numbering. This example assumes two pins per part.
Run the checks again and keep both revisions.
