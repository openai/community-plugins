# Present Lantern 65 in Codex Desktop

## Change the clearance live

[Watch the six-minute film](https://github.com/openai/community-plugins/pull/65#lantern-65) or start with the [interactive review](Lantern-65-review.zip). Unzip it and open `Lantern-65-review/index.html` in a browser. The diagrams and files work offline. Orbit and separation use WebGL 2. The complete film archive and the supplier links need a connection.

1. **Aircraft.** Choose **Exploded**, then **Controller**. Ask whether four aligned holes are enough to release this board.
2. **Board.** Follow the clock out of U1, the gyro data back from U2 and a motor command out to the speed controller. Open the included schematic or the editable KiCad project.
3. **Fit.** Step through all three frames at 0.50 mm. Stop on **Four pockets**. There are zero collisions. Would you print it? Show the 0.429 mm nose gap. Select **Nose relief**, then raise the limit to 0.70 mm. The slider applies a new limit to the saved measurements.
4. **Quote.** Find U2 in the placement file and supplier BOM. Show what the five-board cart covers. Open the aircraft workbook for the separate motor, camera and radio purchases.
5. **Try it.** Make a fourth frame in front of the audience. Open the extracted review folder as the project in Codex Desktop. [Install Physical Engineering](../../../../plugins/physical-engineering/README.md#install) and [prepare its CAD runtime](../../../../plugins/physical-engineering/references/assembly-designs.md#prepare-the-runtime-once) before the demo. No KiCad install or supplier account is needed for the fit change. Send these prompts one at a time.

```text
Use $verify-engineering-design. The frame now needs 0.70 mm clearance to the populated controller. Measure Aircraft/components/frame.step against Flight-controller/assembly/Whoop-F405-A-mechanical.step with the board translated (0, 0, 6) mm and no rotation. Run assembly-fit on the solids. Show the closest points, the gap and the decision. Save the evidence in a new folder.
```

```text
Use $engineer-subsystem. Keep the board, screw axes, motor seats and guards fixed. Inspect Aircraft/source/design/geometry/aero_frame.py and edit a copy. Change only the radius of the cut beside the two front canopy screws to clear 0.70 mm with margin. Export a new STEP, reopen it and rerun the identical fit check. Show both gaps and how much wall remains between each pilot hole and the cut. Keep the original files.
```

<details>
<summary>Measured example and rehearsal commands</summary>

Increasing the relief radius from 3.00 to 3.10 mm took the measured gap from 0.694849 to 0.794849 mm. Both versions had zero collisions. The nominal wall beside each pilot shrank from 0.664 to 0.564 mm. The new frame meets the gap requirement. Check print tolerance and screw retention before accepting the thinner wall.

The nearest pair stays at the nose. In the height band where the cut and screw pilot overlap, the nominal wall in millimetres is `hypot(2.40, 22 − 18.3848) − relief_radius − 0.675`. This is a local geometric check. Part tolerances, flex, printed strength and flight still need testing.

For an exact rehearsal, set `PE_PLUGIN` to the installed plugin directory and `PE_RUNTIME` to the prepared CAD environment. Review the frame script first. From the unzipped review folder, use a fresh output directory.

```sh
(
set -eu
out=$(mktemp -d "$PWD/trial.XXXXXX")
py="$PE_RUNTIME/bin/python"
board=Flight-controller/assembly/Whoop-F405-A-mechanical.step
fit() {
  "$py" "$PE_PLUGIN/scripts/engineering.py" assembly-fit "$1" "$board" "$2" \
    --translate-mm 0 0 6 --min-mm 0.70 --runtime "$PE_RUNTIME"
}
# The measured shortfall returns 2. Inspect the report before cutting.
rc=0
fit Aircraft/components/frame.step "$out/before" || rc=$?
test "$rc" -eq 2 && test -s "$out/before/fit.json" || exit 1
sed 's/4\.90,3\.00,3\.20/4.90,3.10,3.20/' Aircraft/source/design/geometry/aero_frame.py > "$out/aero_frame.py"
"$py" "$out/aero_frame.py" "$out/frame.step"
fit "$out/frame.step" "$out/after"
printf 'Open the before and after fit.step files in %s\n' "$out"
)
```

</details>

## Recreate the film

Use **A** to create a flight controller and airframe from briefs. Pause whenever a new native artifact appears and inspect it in KiCad or the CAD viewer. Use **B** when you want the copper and frame contours to match the recorded aircraft exactly. Prepare the tools and downloads before the speaking slot. [Films, presenter script and design downloads](README.md)

## A. Author both designs from briefs

For a new design with the current Physical Engineering plugin, use the [installed workflow](../../../../plugins/physical-engineering/references/product-workflow.md) with the briefs below. Skip the pinned marketplace setup. The version numbers and setup in this section preserve the original recording environment.

In ChatGPT Desktop, select **Codex**, open a new local folder and choose **Physical Engineering 0.3.0-preview.2** and **PCBA Engineering 0.1.3** in the plugin picker. Prepare the CAD and KiCad runtimes using `Runtime/README.md` from the unpacked kit. Keep the kit, earlier design files and supplier correspondence outside the design workspace. Start with two empty folders, `Board/` and `Aircraft/`. The board and airframe can share a workspace. Open the native file at each pause before giving Codex the next task. [Desktop navigation](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)

<details>
<summary>Keep an existing community marketplace and add the rehearsal version alongside it</summary>

Use this one-time setup if Codex reports that `community-plugins` is already registered from a different source and its Physical Engineering version differs. Open Terminal in a persistent folder outside both the design kit and the blank project. The following creates a sparse checkout at the exact rehearsal revision, gives the local catalog its own name, and installs its two plugins. Choose both engineering plugins from **Lantern 65 demo** for this rehearsal. On subsequent runs, select the installed plugin.

```sh
(
set -eu
lantern_market="$PWD/lantern-65-marketplace"
test ! -e "$lantern_market"
git init -q "$lantern_market"
git -C "$lantern_market" sparse-checkout set .agents/plugins plugins/physical-engineering plugins/pcba-engineering
git -C "$lantern_market" fetch -q --depth=1 --filter=blob:none https://github.com/openai/community-plugins.git 4ae559565e4364680b7624660faa13d6f2069a1b
git -C "$lantern_market" checkout -q --detach FETCH_HEAD
node - "$lantern_market/.agents/plugins/marketplace.json" <<'JS'
const fs = require('node:fs');
const file = process.argv[2];
const catalog = JSON.parse(fs.readFileSync(file, 'utf8'));
catalog.name = 'lantern-65-demo';
catalog.interface.displayName = 'Lantern 65 demo';
catalog.plugins = catalog.plugins.filter(p => ['physical-engineering', 'pcba-engineering'].includes(p.name));
if (catalog.plugins.length !== 2) throw Error('Expected both engineering plugins');
fs.writeFileSync(file, JSON.stringify(catalog, null, 2) + '\n');
JS
codex plugin marketplace add "$lantern_market"
codex plugin add physical-engineering@lantern-65-demo
codex plugin add pcba-engineering@lantern-65-demo
codex plugin list --marketplace lantern-65-demo --json
)
```

The expected versions are Physical Engineering `0.3.0-preview.2` and PCBA Engineering `0.1.3`. Keep the `lantern-65-marketplace` directory where you created it. Codex uses that path as the local catalog source.

</details>

### Design the controller in native KiCad

Begin in the blank `Board/` folder. Use the following prompts one at a time. The shared interface is a 0.80 mm substrate and four Ø3.00 mm grommet holes on a 26 × 26 mm square, rotated 45° to the aircraft axes.

**Draw the circuit.** Have the schematic open while the audience still has one question to follow: how will a motion reading get from the sensor to the controller?

```text
Create the native KiCad schematic for a 1S indoor quad flight controller. Use an STM32F405RGT6, an ICM-42688-P inertial sensor on SPI, a 3.0 V regulated rail, an external clock, SWD programming, a receiver UART and four timer outputs to a separate four-in-one ESC. The ESC carries the motor current. Look up the manufacturers’ pin assignments and supply requirements. Select parts with exact order codes. Save the schematic and netlist, run ERC, then stop and open the schematic before placing anything.
```

In the released example, SPI1_SCK joins U1 pin 21 to U2 pin 13. MOTOR4 joins PB9 on U1 pin 62 to TP4 pad 1. Select those nets in Schematic Editor. If a fresh design uses a different pin assignment, follow its actual netlist.

**Place the parts.** This pause gives the audience a board that has a size and a mounting pattern, yet has no copper routes.

```text
Start a new native PCB from that netlist. Lay out a four-layer 0.80 mm board for top-side assembly. Hold four Ø3.00 mm mount holes on a 26 × 26 mm square, rotated 45° to aircraft X/Y. Place the regulator, MCU, inertial sensor, crystal, support parts and accessible solder lands. Mark the IMU orientation. Set the board rules, save a named placement checkpoint and run DRC with schematic parity. Show the board outline, the actual ratsnest and the report before starting to route.
```

In PCB Editor, zoom to the MCU and inertial sensor. Keep the project’s unconnected-item count visible. The number depends on the circuit; a pre-routing report is a baseline for the next check.

**Route, inspect and hand off.**

```text
Route this placed board using the actual netlist. Save the first routing result before final plane, return-path and stitching edits. Keep the motor output lands reachable. Show the IMU clock and one motor-output path in PCB Editor. Refill the zones, then run ERC and DRC with schematic parity and report open connections separately. Export Gerbers, plated and nonplated drills, a manufacturer BOM, top placements and the populated mechanical STEP. Use PCBA Engineering to check the designators against the assembly BOM and placement data.
```

For an audience, stop on the actual router result. Ask Codex to check both connectivity and copper-to-edge clearance. The filmed fresh solve connected all nets but placed two segments 0.26 mm from the edge where 0.30 mm was required. The fabrication package uses the separately validated production layout with two inner planes. Preserve a failed design and its DRC output before trying a fix.

Select the sensor clock to see which layers it uses. Open the populated STEP and find the mounting holes before importing it into the frame. For the exact released track routing, use the [source replay](#recreate-the-board-from-placement-and-the-saved-route). The [native MOTOR4 exercise](#open-and-repair-one-real-connection) demonstrates a new hand-routed connection on a separate scratch copy.

### Build the frame around the controller

```text
In the empty Aircraft/ folder, use Physical Engineering’s general assembly initializer and author a 65 mm indoor quad with four 0702SE II 27000 KV motors and Ø31 mm props. Check the motor supplier’s mount drawing. Build and export one drilled seat and wire exit, then all four seats, connecting arms and guards. Hold both opposing motor axes at 65 mm. Use the controller’s four-hole grommet interface. Save the editable source and separate STEP feature stages. Open the drilled-seat stage and the complete frame side by side.
```

### Test and revise the assembly

```text
Install the populated STEP just exported from Board/. Build the camera canopy and removable lower carrier. Reimport the actual assembly and test both diagonals, every motor hole pattern, and the full Ø31 mm rotor sweep across 0.50 mm lateral axis travel. Require ≥0.80 mm clearance to fixed structure and ≥0.50 mm rim above the blade envelope. Check every populated board leaf against the rigid frame for zero overlap and ≥0.50 mm separation, excluding intended grommet and fastener contact. Preserve failed exports and nearest points. Make local CAD changes and rerun unchanged checks.
```

### Deliver and price the prototype

```text
Build the source handoff, three print meshes, installed STEP, colored GLB, offline exploded viewer and procurement workbook. Separate installed quantities, supplier packs, bench items and the controller’s child BOM. Rebuild the aircraft and controller in fresh folders and compare the delivered artifacts. Prepare an RFQ draft for five depaneled top-assembled boards with the exact BOM and CPL. Specify 0.80 mm four-layer FR-4, 1 oz outer/0.5 oz inner copper, lead-free ENIG and itemized freight and taxes. Leave the request as a draft. Show the remaining power-off fit checks.
```

The prompts define acceptance limits. Let the fresh exports supply the measurements. The flight controller a new author produces can differ from the one in the film. [Motor specifications and dimension drawing](https://betafpv.com/products/0702-ii-brushless-motors)

## B. Rehearse the exact released design

Unpack [the design kit](Lantern-65-design-kit.zip). Open Terminal in its `Lantern-65/` folder, alongside `Aircraft` and `Flight-controller`. Follow `Runtime/README.md` to prepare the pinned Apple-silicon CAD runtime and KiCad 9.0.2 Docker image. For the interactive repair, also install **KiCad 9.0.2 with PCB Editor and kicad-cli**. The GUI and native CLI steps below use that version on your workstation. The kit’s container runner works without a local KiCad GUI for unattended rebuilds.

```sh
kit="$PWD"
work=$(mktemp -d "${TMPDIR:-/tmp}/lantern-stage.XXXXXX")
shasum -a 256 -c SHA256SUMS
cp -R Flight-controller "$work/FC-repair"
```

### Rebuild the two released sources

In the same shell, set `PE_RUNTIME` to the prepared CAD environment. Its default is `$HOME/.cache/physical-engineering/runtime`. Choose new destinations on each run.

```sh
export PE_RUNTIME="${PE_RUNTIME:-$HOME/.cache/physical-engineering/runtime}"
export PATH="$PE_RUNTIME/bin:$PATH"
sh Aircraft/rebuild.sh "$work/aircraft-from-source"
python3 "$work/aircraft-from-source/source/scripts/engineering.py" assembly-verify "$work/aircraft-from-source"
python3 Evidence/compare.py Aircraft "$work/aircraft-from-source" Flight-controller "$work/aircraft-receipt.json"
"$PE_RUNTIME/bin/python" Evidence/compare-solids.py Aircraft/assembly.step "$work/aircraft-from-source/assembly.step" "$work/solid-receipt.json"
sh Runtime/rebuild-flight-controller.sh Flight-controller "$work/controller-from-source"
```

The recorded public edition passed 63 checks and matched 96 installed solid boundaries. The released controller has 22 nets, 399 track segments, 51 vias, and 26 fitted devices across 11 manufacturer part numbers. Compare checks and solid geometry when STEP headers or serialization differ. For the native board, read `Flight-controller/evidence/independent-readback.json` and the new receipt at `$work/controller-from-source/evidence/independent-readback.json`.

For a local KiCad 9.0.2 installation with its standard libraries on the search path, the corresponding native board commands are `sh tools/export.sh` followed by `python3 tools/readback.py`. Run them from a separate copy of the `Flight-controller/` folder. To see the procurement/placement consistency check in Desktop, ask PCBA Engineering to run its `verify-handoff` command on `Flight-controller/assembly-documents/` and open the resulting checks beside `assembly-guide.html`.

### Wire the five gyro signals

Extract the [gyro wiring exercise](Gyro-wiring-exercise.zip) beside `Lantern-65/`. From their shared parent folder, copy the starting sheet to a fresh directory. Open `My-gyro/Gyro-interface.kicad_sch` in KiCad 9.0.2 Schematic Editor.

```sh
cp -R Gyro-wiring/Start My-gyro
```

On each row, hover over the driver pin, press **W**, click the matching receiver pin and press **Esc**. The clock runs from U1.21 to U2.13, and chip select runs from U1.20 to U2.12. MOSI carries data to the gyro. MISO and the data-ready interrupt return to the processor. The five pin pairs and their directions are listed in `Gyro-wiring/README.md`.

Save the sheet. With the kit’s KiCad Docker image prepared, this command exports a new netlist, compares the package pins with the full flight-controller circuit and runs electrical-rule checks.

```sh
sh ./Gyro-wiring/verify.sh ./My-gyro ./Lantern-65
```

For a quick rehearsal, substitute `./Gyro-wiring/Completed` for `./My-gyro`. The filmed start has zero of five connections and 20 findings. The saved result connects all five with zero findings. The full board also connects pull-up resistor R4.2 to the chip-select line.

### Rebuild the new design inputs

Extract the [F405 design inputs](F405-design-inputs.zip) beside the [main design kit](Lantern-65-design-kit.zip). You can immediately open `motor/FlightControl.kicad_sch` or `inspect/Gyro-interface/Gyro-interface.kicad_sch` inside the supplement. From the shared parent directory with the KiCad 9.0.2 image prepared, run this command. It creates a fresh `F405-authored/` output.

```sh
sh ./F405-design-inputs/replay.sh ./Lantern-65 ./F405-authored
```

1. Open the native motor-output study under `F405-authored/Motor-interface/` and the generated gyro sheet under `F405-authored/Gyro-interface/`. Follow TIM4 channel 4 from PB9 to TP4, and the gyro clock from PA5 to SCLK. The motor sheet uses a partial MCU symbol. Its four expected missing-unit/pin findings are recorded separately from the complete controller’s ERC.
2. Open the complete generated project under `F405-authored/Board/`. Its nine signal assignments and four Ø3.00 mm mounting bores come from the authored inputs. Compare the board with the placement checkpoint and the production layout using `reports/comparison.json`.
3. Compare `reports/trial-before.json` with `reports/trial-repaired.json`. Freerouting produced this separate connected trial from the regenerated placement. Two segments missed the 0.3000 mm board-edge rule at 0.2644 mm. Moving their shared vertex 0.05 mm cleared both findings while retaining connectivity. The alternate and the selected production routing remain separate. This replay imports the two saved sessions so an audience can inspect the same design decision.

### Recreate the board from placement and the saved route

Download the [F405 routing source replay](F405-source-replay.zip) and extract it beside `Lantern-65/`. With the pinned Docker image prepared above, run this from the parent directory that contains both extracted folders. Choose a fresh output name on each run.

```sh
sh F405-source-replay/replay.sh Lantern-65 F405-replay-output
```

The replay generates the schematic, footprints and placed board, imports the original saved routing session, and applies the plane and stitching edits. Inspect the intermediate boards in `F405-replay-output/Board/` and the electrical checks in `F405-replay-output/reports/`. The released PCB enters the container after generation for comparison. The saved session preserves the router’s original choices.

### Open and repair one real connection

Open **only the scratch copy** `$work/FC-repair/design/Whoop-F405-A.kicad_pro` in KiCad 9.0.2. Launch PCB Editor, select **F.Cu**, and zoom to **TP4** above the MCU. On the released board, MOTOR4 consists of two 0.15 mm front-copper segments and no vias. Hover over each segment away from its pad and delete the segment, one at a time; leave both pads in place. Save. The repair geometry is in the native board’s absolute millimetre coordinates:

| Feature | X | Y |
| --- | ---: | ---: |
| TP4 pad 1 | 101.500 | 87.700 |
| Released route bend | 95.350 | 93.850 |
| U1 pad 62, PB9 | 95.350 | 95.825 |

<details>
<summary>Prepare the exact open automatically before presenting</summary>

Use this instead of deleting the two tracks by hand. Close PCB Editor first. The script operates on the named scratch copy, verifies the released file digest, and removes only the two recorded segment IDs. Reopen the scratch project to show the failed DRC and route it live.

```sh
python3 - "$work/FC-repair/design/Whoop-F405-A.kicad_pcb" <<'PY'
from hashlib import sha256
from pathlib import Path
import re, sys

p = Path(sys.argv[1])
assert p.parent.parent.name == "FC-repair"
source = p.read_bytes()
assert sha256(source).hexdigest() == "bbed30bc884437d3f63e732b3ea802018facbd4d30c8c9785b105fc5a3fcd8b2"
segments = re.compile(rb"^\t\(segment\n(?:\t\t[^\n]+\n)+\t\)\n", re.M)
ids = [b"6211a643-4132-4ae5-a6b8-3fb0b8e285d2", b"da7fb062-4eb8-4fbb-af6b-afc7f7859391"]
for uid in ids:
    matches = [m.group() for m in segments.finditer(source) if uid in m.group()]
    assert len(matches) == 1 and b'(net 13)' in matches[0] and b'(layer "F.Cu")' in matches[0]
    source = source.replace(matches[0], b"", 1)
p.write_bytes(source)
PY
```

</details>

Run **Inspect → Design Rules Checker → Run DRC**; inspect **Unconnected Items**. For a machine-readable second check, run this in the same shell. The open version should return exit code 5 and exactly one missing connection linking U1 pad 62 with TP4 pad 1.

```sh
kicad-cli version
pcb="$work/FC-repair/design/Whoop-F405-A.kicad_pcb"
check_route() {
  kicad-cli pcb drc --all-track-errors --schematic-parity --severity-all \
    --exit-code-violations --format json -o "$1" "$pcb"
}
check_route "$work/motor4-open.json"
```

Close the DRC dialog. Hover over TP4 pad 1, press **X** to route a single track, follow the ratsnest to U1 pad 62, and click when KiCad snaps to the pad. Press **Esc** twice, save and rerun DRC.

```sh
check_route "$work/motor4-repaired.json"
python3 - "$work/motor4-open.json" "$work/motor4-repaired.json" <<'PY'
import json, sys
for path in sys.argv[1:]:
    with open(path) as stream:
        report = json.load(stream)
    print(path, {key: len(report[key]) for key in
                 ("unconnected_items", "violations", "schematic_parity")})
PY
```

The recorded repair returned exit code 0, with zero opens, violations and parity errors. KiCad restored two segments totaling 10.67241 mm. The other copper and all pad geometry matched the original. A different clean routing gesture may reach the same pads with another legal path.

### Show the fit, the exploded stack and the purchasing decision

Paste this in Codex Desktop with the extracted kit open. The measurements below are presenter cues and stay outside the prompt.

```text
Open Aircraft/features in order. Show where the guard meets the board on the first failing frame, then show the local repairs and compare the exported distances. Open Aircraft/viewer.html and select Exploded. Identify the five groups and the purchased envelopes. Open Procurement/Lantern-65-BOM.xlsx and the controller’s fabrication ZIP, BOM and CPL. Show how component order codes and board coordinates identify the IMU.
```

| Open from the kit | What to show |
| --- | --- |
| `Aircraft/features/`, then `Aircraft/boards/before-after.json` | Drilled seats, booms, spine and ducts. The recorded residual prop clearance increased from 0.30 to 0.90 mm at 0.50 mm offset; both shaft diagonals stayed at 65.00 mm. |
| `Aircraft/boards/pcb-frame-fit.json` and `Aircraft/boards/board-window-trial/` | Six original intersections, local wall reliefs, then a nose-post scallop. The intermediate 0.429 mm gap missed the 0.500 mm requirement. Final gap was 0.695 mm. |
| `Aircraft/viewer.html` → **Exploded** | Airframe, propulsion, flight control, camera pod and service carrier. The component STEP hierarchy preserves their installed coordinates. |
| `Procurement/Lantern-65-BOM.xlsx` and `Flight-controller/fabrication/jlc/` | 28 installed and 11 bench lines; 26 devices on the single controller. Compare U2, ICM-42688-P, order code C1850418, with its top-side placement at X +7.20, Y −3.10 mm relative to board center. |

In **Installed**, follow PF01, PC01 and PT01 to `Aircraft/print/frame.stl`, `canopy.stl` and `carrier.stl`. FC01 is one populated board. In **Controller**, follow U2 from one fitted part per board to five parts for five boards. The submitted assembly BOM supplies the ordering code, and the top-side CPL supplies position and rotation.

Open the public [LCSC sensor listing](https://www.lcsc.com/product-detail/C1850418.html) alongside the submitted `BOM.csv`. Read the manufacturer part number and distributor part number, then use the reference U2 to find the position in `CPL.csv`. The same procedure links the [processor listing](https://www.lcsc.com/product-detail/C15742.html) to U1. The captured part identities do not depend on live price or stock.

### Repeat the board-shop quote

Use the three files under `Lantern-65/Flight-controller/fabrication/`.

1. Upload `Whoop-F405-A-Gerber-drill.zip` to the JLCPCB PCB quote and inspect both sides of the parsed board. Verify four copper layers. Set five boards, 0.80 mm FR-4, 1 oz outer and 0.5 oz inner copper, and lead-free ENIG to match the released design.
2. Choose top-side assembly for all five. Supply `jlc/BOM.csv` and `jlc/CPL.csv`. Review parts matching, footprint orientation and top-side placement. U2 is ICM-42688-P, supplier code C1850418, at X +7.20 mm, Y −3.10 mm and 0°. Keep unresolved matches visible for review.
3. Record the selected stack and finish, assembled quantity, currency, total and outstanding charges. Distinguish a bare-board estimate from a populated-board quote. For a demo, save the reviewed configuration to the cart and record the subtotal, estimated shipping and any coupon before checkout.

On November 28, 2026, the filmed JLCPCB cart contained five depaneled, top-side assembled boards on four-layer, 0.80 mm FR-4 with an ENIG finish. All eleven component lines matched, including U2, C1850418. The configurator showed $25.20 for the PCBs and $252.74 for standard assembly, for $277.94 in merchandise. The saved cart added $25.51 estimated shipping and subtracted a $10.00 coupon, giving **$293.45 for the five-board lot**. Tax was not displayed. The recording ends with the cart saved, before payment or production. [See the saved JLCPCB cart](JLCPCB-cart-quote.png)

An earlier $237.32 estimate selected 1.60 mm and leaded HASL. It documents why the thickness and finish are checked again in the filmed cart. [Earlier quote and selected stack](Fabrication-quote.png)

**Close on the build decision.** If you have a physical sample, measure its thickness and dry-fit the unpowered board, grommets and fasteners. Check motor screw engagement and lead clearance, rotate each prop by hand, compare guard gaps, and weigh the printed frame. The 7.98 g figure comes from solid volume and a PA12 density assumption. For first electrical bring-up, remove the props and use the bench procedure in `Flight-controller/bench/README.md`. Its probe checks clock readiness and expects sensor identity 0x47. Record the hardware result before moving to motor, thermal or flight tests. [PA 2200 material data](https://www.epfl.ch/schools/sti/ateliers/wp-content/uploads/2019/07/sls_PA2200_EOS-1.pdf)
