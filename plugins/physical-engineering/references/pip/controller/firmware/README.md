# Set up Pip’s flight controller

Pip revision A has a local **PIPF405** target for [Betaflight 4.5.3](https://github.com/betaflight/betaflight/tree/0e533ba76cb9129458578f7fa2134df1449596ba). The [target header](config.h) tells the firmware where to find the gyro, receiver and motors. You can explore the CAD and both KiCad boards without compiling anything.

**Keep the props off.** This target needs hardware bring-up. Use it only with the matching circuit. The board has no USB socket. You need an SWD programmer to load the firmware and a 3.3 V USB-to-serial adapter for setup.

## What the target does

| Circuit | Firmware |
| --- | --- |
| U2, ICM-42688-P | Reads SPI1 on PA5–7, selects the gyro on PA4 and takes the ready interrupt on PB0. CW90 maps the sensor axes with the board’s FRONT mark pointing toward the eyes. Check all three axes by hand. |
| Receiver | UART1 carries CRSF on PA9/PA10. Cross TX and RX. |
| Four ESC signals | Quad X on PB6–9. TIM4 sends one-way DShot300 using a shared DMA burst, including channel four on PB9. Leave bidirectional DShot off. |
| Cell voltage | PA0 sees half the cell voltage. Scale 20 accounts for the divider. Check against a meter. There is no current sensor. |
| Setup | UART2 carries Betaflight’s configuration protocol (MSP) at 115200 baud on PA2/PA3. |

## Build a matching image

Start in the copied `pip` folder after the board build. Use Python 3.14 from the CAD runtime, GNU Make, Git, curl and an Arm bare-metal toolchain on PATH. The tested compiler is xPack Arm GNU Toolchain 10.3.1-2.3. Choose a fresh output directory.

```sh
"$PE_RUNTIME/bin/python" -B controller/firmware/check.py fc/netlist.xml
"$PE_RUNTIME/bin/python" -B controller/firmware/build.py firmware
```

The first command compares 14 signal assignments with the exported schematic and checks the gyro placement. Run it again after a board edit. The second downloads one pinned source archive from GitHub, checks SHA-256 and builds in a temporary directory. For an offline rebuild, pass `--archive /path/to/betaflight-4.5.3.tar.gz` using the copy saved under `firmware/source/`.

The builder compares the HEX bytes with the linked ELF, checks the reset vector and looks for the gyro, receiver, DShot and mixer code. Inspect `firmware/build.json` for identifiers and hashes. Keep `source/` and `COPYING` with the binaries under the Betaflight GPL terms. The local target header uses GPL-3.0-or-later.

### Optional check of the compiled settings

In a separate Python environment with `unicorn==2.1.4` and `pyelftools==0.32`, run the following on your own build. Unicorn needs permission to execute generated code.

```sh
python controller/firmware/defaults.py firmware/pip-fc.elf
```

This runs the linked parameter reset routine on an emulated Cortex-M4. It checks the resulting pin assignments, timer setup, battery scaling, mixer signs and arming defaults. The field offsets are specific to this build. Review them against the upstream structures if you change versions or features. The check ends before device startup and does not apply the CLI settings.

## First connection

1. **Check power.** Disconnect the ESC and receiver. Follow the [bench checks](../../bench.md) and [pad map](../README.md#wire-the-board). Power the controller from the regulated branch. The probe senses 3.3 V at TP12. Leave both tools’ power outputs disconnected.
2. **Load over SWD.** With power off, connect TP9 to SWDIO, TP10 to SWCLK, TP11 to reset, TP12 to target reference and TP13 to ground. Power up. In an STM32 programming tool identify the F405, program and verify `firmware/pip-fc.hex` at the addresses in the file. Reset. Use a fresh board or back up and clear any prior settings first.
3. **Connect over UART2.** With power off, wire TP16 to adapter RX, TP17 to adapter TX and TP18 to ground. Power up and connect at 115200 using Betaflight Configurator 10.10.x. Check `version`, `status`, `resource`, `timer` and `dma` against the table above. Stop if the gyro is missing or resources conflict.
4. **Apply [setup.cli](setup.cli)** to fresh Pip defaults. Review each command and check for errors before `save`. Reconnect and inspect `diff all`. This sets one 300 mAh cell, voltage thresholds, DROP failsafe and stick arming off. The 4.45 V setting is a detection ceiling. Follow the cell manufacturer’s charge limit.
5. **Verify control.** The target leaves the arm switch unassigned. With props still off, check sensor directions, bind and test the radio, configure a deliberate arm switch, then verify each motor, disarm and radio loss using the [bench sequence](../../bench.md#4-check-the-command-path). Save the settings with the board revision. Measure loaded thrust and vibration before attempting a hover. Pip has no validated flight tune.
