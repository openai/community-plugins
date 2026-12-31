# Build Pip, a palm-sized quadcopter

Pip has two custom boards. The one you can see gives Pip a face. The one under the frame reads motion and tells four motors how to respond.

[![Pip with mint propeller guards and a smiling orange hood](../../assets/pip.png)](airframe.py)

The motors sit **65 mm apart diagonally**. This is a prototype design. You can inspect both circuits, build the flight firmware and measure the assembly. The hardware still needs [bench and flight tests](bench.md).

## Try it in Codex

[Install Physical Engineering](../../README.md#install), prepare the tools below and open a writable folder.

```text
Use $engineer-subsystem to build Pip from references/pip.
Suppose the pilot wants to hover and Pip starts rolling right.
Show me how the gyro tells the F405 and trace the command for
the front-right motor on the actual KiCad board.

Can we install that board from above? Try it in CAD. Show me
where it catches and how the removable bottom solves it.
Then follow the two wires to Pip’s eyes and turn the front prop.
Finish with the exploded drone and the checks left before flight.
```

## Follow a correction

<img src="../../assets/pip-fc.png" width="380" alt="KiCad top view of Pip’s populated four-layer controller, with the processor in the center and the gyro below it">

Open `fc/trace.html`. Choose **Gyro** and zoom to the highlighted signal. The ICM-42688-P measures how fast Pip rolls. The STM32F405 reads that rate over SPI. Choose **Radio** to see where the pilot’s command enters.

Now choose **Motors**. To arrest a right roll, Pip needs more thrust on the right relative to the left. Follow one output from processor pin **PB7** to pad **TP2**. A wire carries that digital command to a separate electronic speed controller (ESC), which drives the front-right motor. Motor names here assume a top view with the nose pointing away.

The [controller guide](controller/README.md) has the schematic connections, four-layer layout and wiring table. The [Betaflight target](controller/firmware/README.md) assigns the same pins in software. The trace view reads the saved layout. It shows the signal paths, with the board’s inner planes hidden.

## Can you get the board into the frame?

All four mounting holes line up. Try lowering the populated board through the prop guards.

![A diagonal section through the measured STEP solids. The board hits opposite guards above its seat and fits from below.](../../assets/pip-entry.svg)

At 12 mm above its seat, **all four corners hit**. Open `model/top-entry.step` and `model/top-entry-interference.step` to inspect the shared material. In `model/viewer.html`, choose **Exploded** and **Flight controller**. A removable saddle lets the board go in from below. The straight approach to the bare frame clears by at least **0.82 mm**. Once seated, the board clears the ESC envelope by **1.60 mm**.

## Follow power to the eyes

[![The eye board has two LEDs, two resistors and a smile on the silkscreen](../../assets/pip-board.png)](eyes.py)

Trace the red wire from TP21 through the frame to J1 on the **20 × 10 mm** face. TP22 is the return. Each eye has a 680 Ω resistor. A [Kingbright yellow LED](https://www.kingbrightusa.com/images/catalog/SPEC/WP710A10LYD.pdf) typically drops 1.85 V at 2 mA, giving roughly 2.1 mA per eye from 3.3 V. The amber glow in the render illustrates the lights. The smile costs no power.

## Watch the front left blade

Face Pip for this view. The prop on your left is motor **2** on the wiring diagram. Open `model/turn.html`.

![The parked blade clears, the turned blade clips the face, and moving the board back clears the full turn.](../../assets/pip-clearance.svg)

1. At **18°**, the parked blade clears the first eye board position by **1.26 mm**.
2. Turn the blade. At **23°** the gap drops below 0.50 mm. At **27°** you see the first collision in the one-degree samples. At **36°** the tip cuts **0.342 mm³** into the board.
3. Choose **10 mm back**. The same board now clears the full front sweep by **3.06 mm**. Across the four propellers, the closest modeled obstacles are the guards at **0.95 mm**.

## Prepare the tools

Set `PE_PLUGIN` to the [installed plugin root](../compatibility.md#install-from-the-command-line) and prepare the [CAD runtime](../assembly-designs.md#prepare-the-runtime-once) at `PE_RUNTIME`. This walkthrough uses macOS, KiCad 9.0.2, its stock libraries and the matching Python. Adjust the application path if needed. Compiling firmware is an optional separate step.

```sh
app=/Applications/KiCad/KiCad.app/Contents
export PE_KICAD_CLI="$app/MacOS/kicad-cli"
export PE_KICAD_PYTHON="$app/Frameworks/Python.framework/Versions/Current/bin/python3"
```

## Build Pip

Run these blocks in order in a fresh workspace. Stop if a command fails. The supplied design includes the controller’s routing paths. The generator builds the editable schematic and board, applies those paths and reruns KiCad’s checks.

```sh
mkdir pip && cd pip
cp "$PE_PLUGIN"/references/pip/*.py "$PE_PLUGIN"/references/pip/trace.template.html .
cp "$PE_PLUGIN/references/pip/assembly.md" "$PE_PLUGIN/references/pip/bench.md" .
cp -R "$PE_PLUGIN/references/pip/controller" .
cp "$PE_PLUGIN/references/pip/index.template.html" index.html
cp "$PE_PLUGIN/assets/pip.png" .
"$PE_RUNTIME/bin/python" -B controller/build.py fc
"$PE_RUNTIME/bin/python" -B controller/firmware/check.py fc/netlist.xml
```

Open `fc/project/pip-fc.kicad_pro`, `fc/schematic.pdf` or `fc/trace.html`. The firmware check compares the target settings with the circuit and exported pins. It does not flash a device.

```sh
"$PE_RUNTIME/bin/python" -B eyes.py board
"$PE_RUNTIME/bin/python" -B build.py board/release fc/release model
```

Open **`index.html`** in a browser to tour the result. Its cover shows the reference render. The signal, blade and assembly views use your build.

Open `board/project/eyes.kicad_pro`. The eye exercise keeps the intermediate symbols, wiring, rails and routed branches. Compare `board/left` with `board/right` to see the last open connection close.

| Output | What to inspect |
| --- | --- |
| `fc/release` and `board/release` | Each contains KiCad checks, populated STEP, BOM, placements, Gerbers and drills. Review the stackups and assembly conventions before fabrication. |
| `model/viewer.html`, `assembly.step` and `assembly.glb` | Installed parts, controller orientation and the eye wires. The GLB adds the smile and shows the 23 solder pads at their Gerber coordinates. |
| `model/bom.xlsx` and `bom.csv` | The first sheet lists the aircraft hardware. The second explains each fitted part and gives its manufacturer number. Find **FC.U2** for the gyro or **FC.R8** for the resistor that holds motor two’s signal low during reset. Confirm availability before ordering. |
| `model/frame.stl`, `hood.stl` and `saddle.stl` | The three printable parts. See the [assembly order and tolerances](assembly.md). |
| `model/mounts.json`, `poses.json` and `clearance.json` | Hole registration, insertion, board poses, input hashes and rotor results. The first layouts retain their failures. |

## What the measurements mean

The [fit check](../fit.md#check-motion) reserves a 15.50 mm radius over the modeled propeller height, plus 0.20 mm at the rim and each end for play. The 0.50 mm target applies outside that volume. The first blade study isolates the face and blade before the hood and guards are fitted. The final guards would also block that original face position.

Both installed boards come from KiCad. The model and parts workbook use the same verified copies of the exports. If an export differs at the final check, the build leaves the destination untouched so you can retry. A completed measurement that fails the clearance requirement keeps its evidence. The build derives the eye lead endpoints from copper, measures all four rotor envelopes and checks the installed solids for overlap. The straight entry check covers the populated controller against the bare frame. Purchased modules use simplified envelopes. Inspect the rest of the wiring, solder, real prop shape, print tolerances and assembly sequence on hardware.

After an edit, [export the changed board again](../board-design.md), check any changed pins against the firmware and rebuild the model from matching releases in a new folder. Keep the originals for comparison.

## Try one more change

In a copy, set `FINAL_Y` in `airframe.py` to −8 mm instead of −7. Run `build.py board/release fc/release model-forward` with the CAD Python. The front sweep still clears the LED by **2.64 mm**. Now check `checks/face-frame/fit.json`. The board-to-frame gap drops from **1.008 mm to 0.596 mm**. Which dimension would you check on the first print?

For another product, try the same checks with a fan, hinge or removable board. The [tool guide](../tool-exchange.md) explains how to bring in your own geometry. For Pip, the next useful data are measured mass, thrust, current and voltage sag. Those measurements could support a later flight simulation.
