# Lantern 65 · November workshop

For the December 7 aircraft, see [Lantern 65 Studio](../lantern-65-studio/README.md). This archived workshop uses the earlier 26-placement controller, frame and assembly datum. Use the downloads on this page only with the measurements below.

## Can we keep the flight controller?

[Watch six minutes in Codex](https://github.com/openai/community-plugins/pull/65#lantern-65) · [Download the interactive review](Lantern-65-review.zip) · [Run it live](Prompt-runbook.md#change-the-clearance-live)

The mounting holes line up. KiCad reports a clean board. Put the populated controller into the aircraft and four corners of the board and two resistors cut into the frame. A print of the first revision would catch on the electronics.

![Three measured frame sections. The first collides, the second misses the 0.50 mm requirement and the third passes.](frame-comparison.svg)

The stripes show one corner cutting into a propeller guard. Four pockets remove every collision. The closest point is now at the nose. The last two panels show the same canopy post at the same scale. The dashed line marks the material Codex removed to keep the original board.

## Take the tour

Unzip [Lantern-65-review.zip](Lantern-65-review.zip) and open `index.html`. The tour runs locally in a browser. Use WebGL 2 to orbit and separate the aircraft. The included design files open independently.

- **Aircraft.** Lift off the camera pod. Isolate the controller or the bare frame. Open the complete STEP assembly and the three printable meshes.
- **Board.** Follow the SPI clock, gyro data and fourth motor command on copper from the fabrication plots. Open `Flight-controller/design/Whoop-F405-A.kicad_pro` in KiCad to edit the board.
- **Fit.** Compare three cuts through the installed board. Move the required gap to **0.70 mm**. Even the last frame now falls short.
- **Quote.** Pick any of the 26 placements. Follow its order code into the board BOM and compare the five-board cart with the full aircraft workbook.
- **Try it.** [Give Codex a new clearance requirement](Prompt-runbook.md#change-the-clearance-live). Make a fourth frame, measure the exported solid and check how much wall is left beside the screw.

For a talk, use the [silent cut](https://github.com/user-attachments/assets/171a0850-5f33-4490-bc43-85146345cffd), [presenter script](Read-along.pdf) or [editable notes](Read-along.md). The [full source kit](Lantern-65-design-kit.zip) preserves the recorded design and rebuild evidence. The live exercise uses the current plugin.

[![Lantern 65 digital prototype with its guarded propellers and serviceable controller stack](Lantern-65.png)](https://github.com/openai/community-plugins/pull/65#lantern-65)

## Use the installed plugin on your own design

The [product workflow](../../../../plugins/physical-engineering/references/product-workflow.md) covers both new designs and changes to existing projects. For another CAD or board editor, see [what to exchange](../../../../plugins/physical-engineering/references/tool-exchange.md). The downloads below preserve the revisions shown on screen.

| In the film | How to do it on another project |
| --- | --- |
| Airframe and mounting features | Write a [new assembly recipe](../../../../plugins/physical-engineering/references/assembly-designs.md). Export the intermediate solids from the same dimensions as the final part. |
| Wire the sensor and lay copper | Place symbols and footprints in an editable KiCad project. Use the [circuit tools](../../../../plugins/physical-engineering/references/circuit-authoring.md) to add and check specified wires and tracks. Finish routing in KiCad or with a separate router. |
| Check the populated board | Run [native checks and exports](../../../../plugins/physical-engineering/references/board-design.md), inspect package model coverage and [measure fit](../../../../plugins/physical-engineering/references/fit.md). Keep failed candidates and apply the same clearance limit to each revision. |
| Explode the assembly and follow a part to the shop | Open the delivered viewer. Add [per-reference sourcing](../../../../plugins/physical-engineering/references/procurement.md), check placements, review the local request and record supplier evidence against that revision. Supplier submission requires permission. The recorded cart is historical. |

The [regression suite](../../../../tests/physical-engineering/README.md) rebuilds the published design and also exercises different parts and boards. A fresh design needs its own requirements, model coverage and engineering review.

## Open the board

Download and extract the [aircraft and flight-controller design kit](Lantern-65-design-kit.zip) and [board source replay](F405-source-replay.zip) beside each other. Prepare the KiCad 9.0.2 Docker image using `Lantern-65/Runtime/README.md`. From the directory containing both extracted folders, run the following with a new output name.

```sh
sh F405-source-replay/replay.sh Lantern-65 F405-replay-output
```

| Open in `F405-replay-output/` | What to look for |
| --- | --- |
| `Board/Whoop-F405-A.kicad_sch` | Follow the SPI clock from U1 pin 21 to the inertial sensor, U2 pin 13. Follow the fourth motor command from U1 pin 62 to TP4. The separate 1S speed controller drives the motors. |
| `Board/01-placed.kicad_pcb` | The four mounting features, 15 solder lands and 26 fitted parts are in position. KiCad counts 87 open connections before the first track. |
| `Board/02-saved-route.kicad_pcb` | The original saved router session adds 374 copper segments and 27 vias. Select a net in PCB Editor and follow it across the board. |
| `Board/Whoop-F405-A.kicad_pcb` | The finishing edits leave 399 segments, 51 vias and two filled inner planes. The exported clearance, connectivity, schematic-parity and electrical reports are in `reports/`. |
| `reports/comparison.json` | The rebuilt schematic matches the release byte for byte. The board matches independently for copper, pads and nets, part poses, outline and filled-plane boundaries. |

For the two new interface sheets, extracted native netlists, mounting pattern and alternate route exercise, download the [F405 design inputs](F405-design-inputs.zip). Run the supplement beside the main kit using the [tested design-input command](Prompt-runbook.md#rebuild-the-new-design-inputs).

The new timer-output sheet assigns TIM4 channels 1–4 to four solder lands. The gyro sheet resolves five digital signals to physical package pins. Both drive the complete board generator, alongside the four mounting-hole coordinates. A separate fresh autorouter solution connected the nets but left two copper segments 0.26 mm from the edge against the board’s 0.30 mm rule. The quoted fabrication files use the validated production routing.

To create a new board in front of an audience, use the staged [schematic, placement and routing prompts](Prompt-runbook.md#design-the-controller-in-native-kicad). The repeatable replay regenerates the board from source and imports the preserved router result. A fresh placement or router solve can produce different copper.

### Wire the gyro in KiCad

Download the [gyro wiring exercise](Gyro-wiring-exercise.zip) and extract it beside `Lantern-65/`. Open a copy of the starting sheet and wire the two packages using KiCad’s **W** tool. The supplied checker compares the five signal pairs with the complete aircraft netlist. The completed sheet in the archive is the one saved in the film. [Wiring instructions and verification command](Prompt-runbook.md#wire-the-five-gyro-signals)

## Follow it into the quad

| Open in `Lantern-65/` | Engineering decision |
| --- | --- |
| `Aircraft/features/` and `Aircraft/reviews/rotor.json` | The drilled seats, arms and guards share two 65.00 mm motor diagonals. Allowing 0.50 mm of shaft offset moved the worst prop-to-guard gap from 0.30 to 0.90 mm after the guard change. The drawing requires 0.80 mm. |
| `Aircraft/boards/pcb-frame-fit.json` and its saved candidates | Four PCB corners and two resistor bodies intersected the first frame. Four wall pockets removed all 15.189 mm³ of overlap. The remaining 0.429 mm nose gap still missed its 0.500 mm requirement. A local scallop opened it to 0.695 mm. |
| `Aircraft/viewer.html` | Pick **Exploded** to lift out the camera pod, controller and lower carrier. The frame, canopy and carrier each have their own printable mesh. |
| `Procurement/Lantern-65-BOM.xlsx` and `Flight-controller/fabrication/` | The workbook separates 28 aircraft lines and 11 bench lines. The controller’s 26 fitted parts map to 11 order codes. The Gerber/drill ZIP, assembly BOM and top-side placement file went into the request for five populated boards. |
| `Evidence/` | A fresh handoff rebuild passed 63 assembly checks. The print meshes, colored GLB and native BOM matched byte for byte. All 96 installed solid boundaries matched after STEP reimport. |

In the **Installed** worksheet, PF01, PC01 and PT01 are the frame, canopy and lower carrier. FC01 counts the populated controller once. Open **Controller** to see the parts that make up that one assembly.

The IMU is a TDK InvenSense ICM-42688-P, designator U2. Its distributor code C1850418 appears in the submitted BOM. The placement file puts U2 at X +7.20, Y −3.10 mm, top side, zero rotation. The same cross-check pairs U1 with ST’s STM32F405RGT6 and order code C15742. [LCSC sensor listing](https://www.lcsc.com/product-detail/C1850418.html) · [LCSC processor listing](https://www.lcsc.com/product-detail/C15742.html)

## Price five populated controllers

On November 28, 2026, JLCPCB matched all 11 component lines for five depaneled, top-side assembled controllers. The selected PCB had four layers, a thickness of 0.80 mm and an ENIG finish. The configurator showed $25.20 for PCB fabrication and $252.74 for standard assembly. The saved cart showed the following amounts in US dollars. [JLCPCB cart and configuration](JLCPCB-cart-quote.png) · [Quote rehearsal](Prompt-runbook.md#repeat-the-board-shop-quote)

| Cart item | Amount |
| --- | ---: |
| Merchandise for five populated controllers | $277.94 |
| Estimated shipping | $25.51 |
| Coupon | −$10.00 |
| **Cart subtotal** | **$293.45** |

Tax was not displayed. The demo stopped at the saved cart before checkout. No payment or order was placed. The historical $237.32 estimate selected 1.60 mm and leaded HASL. [Historical estimate and selected stack](Fabrication-quote.png)

The aircraft uses separate purchased electronics. In the **Installed** worksheet, one 0702SE II motor pack supplies all four motors (BETAFPV 01050021_2). One C03 V2 camera (01060022) captures the pilot’s view, and one flat ELRS receiver (01070004_2) receives the pilot’s commands. These aircraft items are outside the controller quote.

For the first physical check, dry-fit the populated controller on its four grommets. With the props removed and the speed controller disconnected, the kit’s current-limited bench procedure checks the clock and reads the sensor identity over SPI. The expected ID is `0x47`. The film shows the planned test in CAD. Fit on a printed part, the electrical result and flight behavior still need hardware.

**Design kit SHA-256** `12611edd420a19b85a1fed6812c8255ee03bce611682c1f5fa398e4e8b81d6df`

**Routing supplement SHA-256** `51a2bdf32d5c4fc0023664fad07a3d7a4930a5ce57b9482d1375dbf3295dca9f`

**Design inputs SHA-256** `49e94fad1160f9c8b58536777337314702b8b8f9cb34df031877f9e038a4e4b1`

**Gyro wiring exercise SHA-256** `e137cd4f0043150f3dadbe25b3e46a9cc76558836472eaebd83bd9d3c9504e2d`
