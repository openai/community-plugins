# Before Pip flies

Pip is a line-of-sight quad. You need a compatible 2.4 GHz ExpressLRS transmitter, a 1S LiHV charger, a current-limited supply, a meter, an SWD probe and a 3.3 V USB-to-serial adapter. A scope helps catch short supply dips and check the motor signals. Keep the props off the aircraft through step 4. Disconnect power before changing wiring.

## 1. Check the hardware before ordering

Open the [assembly notes](assembly.md) and the [flight controller schematic and pad guide](controller/README.md). Confirm parts and tolerances against the exact revisions you can get. The [Teeny1S](https://www.happymodel.cn/index.php/2018/07/31/teeny1s-6a-dshot-four-integrated-brushless-electrically-controlled-blheli_s-1s-traversing-machine-match/) is an older four-channel electronic speed controller (ESC). Confirm availability, pad access, component height and 3.3 V signal compatibility early. A replacement needs the same checks. The motor drivers, receiver, converter and cell use simplified geometry.

Check both PCB stackups, mask, paste, drill sizes, regulator thermal path, gyro orientation and the assembly house’s rotation conventions. Dry fit the frame, saddle, isolators, wiring and actual parts. Check battery restraint and balance about both axes. Test lead reach with the saddle off and on. CAD includes the two eye leads. Leave clearance for the rest of the harness and its solder joints.

## 2. Power one branch at a time

| From | To | First measurement |
| --- | --- | --- |
| Single cell, via BT2.0 | ESC battery pads, converter input and TP14 voltage tap | Verify polarity and common ground. Keep motor current on the ESC path. |
| [Boost converter](https://www.pololu.com/product/2564) output | TP19 and ground TP20 | Check 5 V before connecting the controller. |
| Controller regulator U3 | Processor, gyro and face | Check 3.3 V at TP21 relative to TP22. Connect these to J1 pins 1 and 2 respectively. |
| TP23 and TP8 | [Receiver](https://betafpv.com/products/elrs-lite-receiver) power and ground | Check 5 V under load. TP6 goes to receiver RX and TP7 to receiver TX. |
| Raw cell tap | U4, R5/R6 and PA0 | At 4.20 V input expect about 2.10 V at PA0 with logic powered. Compare the firmware reading to the meter. |

Start with the motors, ESC and battery disconnected. Check for shorts. Power the logic through a current-limited supply and bring up the converter first. Increase the load in stages. Stop on an unexpected current rise, heating, oscillation or a rail outside tolerance. Test startup and shutdown with both branches attached before using the cell. The board has no reverse-polarity protection.

## 3. Read the gyro

Follow the [Betaflight target and setup](controller/firmware/README.md). Program and verify over SWD. Configure over UART2. Leave adapter power disconnected. With the frame level, calibrate the accelerometer. Check gyro detection, sample timing, axis signs, motor timer resources and battery reading. Roll right, pitch forward and yaw by hand. The displayed aircraft must follow each motion. Fix any discrepancy before running a motor.

## 4. Check the command path

Bind the receiver. Confirm channel mapping, throttle range, disarm and link loss. Check the four DShot waveforms and logic levels, including through reset. Connect each output to its own ESC input with TP5 as signal ground. Secure the aircraft. Use individual low motor test commands with props removed. Check motor number and direction from above with the nose pointing away.

| Position | Command pad | Rotation |
| --- | --- | --- |
| Rear right | TP1 | Clockwise |
| Front right | TP2 | Counterclockwise |
| Rear left | TP3 | Counterclockwise |
| Front left | TP4 | Clockwise |

Verify the intended arm switch and immediate disarm deliberately. Confirm the configured radio failsafe stops the motors in normal control mode. A manual motor test can bypass normal arming and failsafe behavior. Check vibration and gyro noise with the motors spinning. Save the configuration and results against the board revision.

## 5. Measure the lift budget

Weigh the complete aircraft with its cell. For a **35 g example**, level hover takes about **8.75 gram-force per motor** at equal load. A provisional 2× total thrust target would need **17.5 gram-force per motor**. Substitute the measured mass and set the margin for the intended flight.

Here is where that example comes from. The published masses for four [0702SE II 27000 KV motors](https://betafpv.com/products/0702-ii-brushless-motors), a [set of 1219S props](https://betafpv.com/products/gemfan-1219s-3-blade-propellers-1-0mm-shaft), the [300 mAh cell](https://betafpv.com/products/lava-1s-300mah-75c-battery-5pcs), ESC, receiver and converter add up to about **17.8 g**. The three printed solids total **7.40 cm³** in `mounts.json`. At an assumed 1.0 g/cm³ that adds **7.4 g**, leaving about **9.8 g** for both populated boards, wiring, attachment and uncertainty within 35 g. Replace these assumptions with scale readings.

Use a guarded thrust stand with the selected motor, prop and guard. Measure thrust, pack voltage, current, temperature and vibration across the usable loaded voltage range. Repeat under combined load. The motor vendor’s peak figure alone cannot establish hover margin. Include the regulator load in total current. The [BT2.0 pigtail](https://betafpv.com/products/bt2-0-1s-whoop-cable-pigtail) is rated at 9 A continuous for the entire aircraft. Check the lowest limit across the cell, leads, connector, ESC and motors. Reduce the allowed output or change hardware if necessary, then remeasure the lift margin.

Proceed to a controlled low hover only after checking the real blade clearances, thrust reserve, temperatures, radio range, failsafe and control response. Log any resets or oscillation. Pip has no flight-qualified tune or measured endurance yet.
