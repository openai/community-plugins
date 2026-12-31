# How Pip corrects a roll

Imagine Pip starts rolling right while the pilot holds the sticks still. To slow the roll, Pip needs more thrust on the right relative to the left. Follow one correction across the board.

In the built Pip folder, open `fc/trace.html` and switch between **Gyro**, **Radio** and **Motors**. The highlights come from the saved KiCad tracks and pads. Open `project/pip-fc.kicad_pro` to edit the board or `schematic.pdf` to follow the circuit on one sheet.

1. **Measure rotation.** U2 combines a gyro and accelerometer. Its INT1 line tells the F405 processor at U1 when a sample is ready. U1 selects the sensor on PA4, clocks SPI1 on PA5 and sends a register address on PA7. The measurements return on PA6.
2. **Compare with the pilot’s command.** The receiver sends commands on UART1. [Pip’s Betaflight target](firmware/README.md) maps the sensor axes and assigns the four motor outputs. In the component-side view with the nose up, U2 pin one is at the upper left. The sensor’s positive X points right, Y forward and Z up.
3. **Change thrust.** Follow PB7 to TP2, the front-right command. Four timer channels send digital throttle commands to the separate electronic speed controller (ESC). The ESC switches battery current through the motor windings. R7–R10 pull the command lines low during reset.

## Wire the board

Disconnect power. Point **FRONT** toward the eyes. Solder on top, using the underside legend or the numbered pads in the tour. Keep grounds common. Run the battery pair directly to the ESC and branch to the boost converter and sense leads. Left and right below assume you are looking down with the nose pointing away.

| Pads in order | Destination |
| --- | --- |
| TP19, TP20 | Regulated 5 V from the boost converter and ground |
| TP14, TP15 | Raw cell positive **for measurement only** and ground |
| TP21, TP22 | 3.3 V and ground to eye board J1 pins 1 and 2 |
| TP23, TP8 | 5 V feed to the receiver and ground |
| TP6, TP7 | UART1 TX to receiver RX and UART1 RX from receiver TX |
| TP1–TP4, TP5 | ESC inputs for rear right, front right, rear left and front left, then signal ground |
| TP9–TP13 | SWDIO, SWCLK, reset, target voltage reference and ground for programming. The probe senses voltage at TP12. |
| TP16–TP18 | UART2 TX to adapter RX, UART2 RX from adapter TX and ground for setup. Use 3.3 V logic and leave adapter power disconnected. |

Avoid driving an unpowered board. There is no reverse-polarity protection, charger or USB port. Read the [assembly order](../assembly.md) before closing the stack.

## First power

Follow the [bench sequence](../bench.md) with props off and the ESC disconnected for initial checks. Feed the converter and TP14 from the same current-limited supply so U4 has its input when logic power comes up. Check 5 V at TP19 and 3.3 V at TP12 relative to TP13 before programming.

For a direct SPI identity check in bank zero, hold chip select low, send `0xF5` and clock one more byte. Expect `0x47` on PA6. Keep INT2 disabled because pin 9 is grounded. Verify axis signs by rotating the board by hand. Physical performance remains untested.

## Electrical review

- **Heat.** U3 drops 5 V to 3.3 V. At an assumed 100 mA including the eyes, that costs 0.17 W. The [TLV75533 data sheet](https://www.ti.com/lit/ds/symlink/tlv755p.pdf) gives 231.1 °C/W on a JEDEC board for this package, roughly a 39 °C rise there. Measure Pip under load. Check C12 and C13 effective capacitance at operating voltage.
- **Power budget.** Add the receiver separately. With 100 mA on each branch and 85% assumed converter efficiency, the electronics draw about 0.36 A from a 3.3 V cell before the motors. Check peaks, wiring drop and [converter limits](https://www.pololu.com/product/2564) at the lowest loaded cell voltage.
- **Battery sense.** The 3.3 V rail enables the [TPS22919](https://www.ti.com/lit/ds/symlink/tps22919.pdf) at U4. Switching off the divider removes a steady path to PA0 when logic is off. Check sequencing during transients. R5 and R6 are 10 kΩ each. Their parallel resistance and C19 give a 0.50 ms time constant.
- **Processor.** C7 and C8 are separate 2.2 µF VCAP capacitors. C5 and C17 bypass VDDA. MCU pin 1, named VBAT by ST, takes regulated 3.3 V. See the [LQFP64 pin map](https://www.st.com/resource/en/datasheet/stm32f405rg.pdf) and [power guidance](https://www.st.com/resource/en/application_note/dm00115714-getting-started-with-stm32f4xxxx-mcu-hardware-development-stmicroelectronics.pdf). The [8 MHz crystal](https://www.lcsc.com/datasheet/C2682775.pdf) targets a 12 pF load using two 16 pF capacitors and an estimated 4 pF of stray capacitance. Verify startup and frequency.
- **Motion sensor.** Both VDD and VDDIO use 3.3 V, within the 1.71–3.6 V range in TDK Table 3. Pin 7 and unused FSYNC go to ground. Pins 2, 3, 10 and 11 stay open. C9 bypasses VDDIO and C10/C11 bypass VDD. The inner planes have a window under U2. Check the SPI waveform, interrupt timing and vibration on hardware. See [TDK DS-000347, sections 3, 4 and 10](https://product.tdk.com/system/files/dam/doc/product/sensor/mortion-inertial/imu/data_sheet/ds-000347-icm-42688-p-v1.6.pdf) and [TDK assembly guidance](https://invensense.tdk.com/wp-content/uploads/documentation/AN-000393_TDK-InvenSense-IMU-PCB-Design-and-MEMS-Assembly-Guidelines.pdf).

## Rebuild and inspect

With the Pip tools set up, run `"$PE_RUNTIME/bin/python" -B controller/build.py fc` from the copied example. Choose a fresh output directory. The build draws the [sheet](sheet.py), places [components](design.py) and applies [explicit trace paths](copper.json) using [KiCad](layout.py). Each path gives layer F or B, width and points in mm. Moving a part requires revisiting its routes.

The build reads back pads, mounting holes and pin assignments, runs KiCad checks, and compares the fitted list with placements and STEP package counts. `interface.json` records the file hashes, pad coordinates from board center and planar track lengths including branches. Use the assembly check to verify each installed package position.

| Inside `release/` | Inspect before fabrication |
| --- | --- |
| `manifest.json`, `erc.json`, `drc.json` | Revision hashes, native checks and any findings |
| `board.step` | Populated board with a 3 × 2.5 × 1 mm gyro envelope and stock package models |
| `bom.csv`, `placements.csv` | 36 fitted references, proposed part numbers, top-side coordinates and angles. Confirm availability, substitutions, rotations and pin one with the assembler. |
| `fabrication.zip` | Gerbers and plated and unplated drills. Verify registration, paste, mask, panel rails and fiducials with the shop. |

Specify 0.8 mm FR-4, four layers, ENIG and top assembly. The outer signal layers use nominal 35 µm copper. The inner ground and 3.3 V planes use 17.5 µm. Confirm the shop’s layup, 0.15 mm track and space rules, 0.30 mm tented via drills and four 3 mm unplated mounting holes. Re-export and repeat fit checks after any edits.

Pip adapts the Apache-2.0 [Lantern F405](https://github.com/openai/community-plugins/tree/94584709c78d1c93f9697761b4730ec1b8370096/docs/media/physical-engineering/lantern-65) processor interface, gyro lands and mounting outline. It has its own power circuit, sense switch, serial setup, eye supply, placement and routing. The generator reads the installed KiCad 9.0.2 libraries. See the [library credits and design exception](https://www.kicad.org/libraries/license/) and the separate [firmware terms](firmware/README.md).
