# Lantern 65 · Presenter read-along

Start the stage film at 0:00. Read the spoken copy at each time mark. The italic lines describe the picture.

## 0:00–0:17 · An empty airframe project

*Open on the aircraft, then let the blank-project brief land.*

This quad measures 65 mm from one motor shaft to the opposite one. Inside those four guards sits a custom flight controller. How much room do its parts actually have?

## 0:17–0:34 · Build one motor seat

*Point to the notch after the three small holes appear.*

The airframe starts with four points and a motor drawing. Watch one corner. Three screws sit on a 6.6 mm bolt circle. The middle opening clears the shaft. The notch lets the motor wires out.

## 0:34–0:49 · Join four corners

*Follow one boom from the seat into the center.*

The same editable motor seat appears at all four corners. Tapered arms carry the loads back to the center. Codex cuts the screw holes after joining the ribs, so none of them gets plugged.

## 0:49–1:07 · Test a displaced propeller

*Hold through the original source diff and the measured result.*

The first guard gives a centered prop 0.80 mm. Shift the axis half a millimeter and only 0.30 mm remains. Codex widens the guard, then repeats the test. Every rotor now clears it by 0.90 mm.

## 1:07–1:19 · Give Codex the controller brief

*Leave the board ask on screen long enough to read.*

Ask Codex to design the gyro circuit. Wire it to the F405, then follow that same chip all the way to the five-board quote.

## 1:19–1:33 · Wire the clock and data lines

*Follow the native wiring gesture in both directions.*

Start with two unwired symbols. Processor pin 21 clocks sensor pin 13. The next wire sends commands to the gyro. This one brings readings back.

## 1:33–1:47 · Select the gyro and signal data ready

*Point to chip select and the interrupt wire, then hold on the check.*

Chip select tells the sensor when to listen. Data ready goes the other way. The gyro signals the processor when a fresh reading is ready. All five check out.

## 1:47–2:01 · Turn the drawing into a board

*Follow the drawing into the mounted PCB outline.*

The schematic tells KiCad which pins connect. The footprint tells it where each pin will land. Codex gives the board four mounting holes that match the frame, then places the components inside them.

## 2:01–2:14 · Place the components

*Point to the two chip footprints, then to the fine connection lines.*

The processor sits near the center, with the motion sensor beside it. The solder pads stay accessible around the edges. Those fine lines show connections the board still needs.

## 2:14–2:30 · Route the four-layer board

*Point to the edge-clearance finding, then to the selected production layout.*

The router makes every connection. Two copper segments come too close to the edge. We measure 0.26 mm. We need 0.30. The production layout passes, with inner planes for ground and power.

## 2:30–2:45 · Route the fourth motor command

*On the board copy, follow the pointer from TP4 to U1.*

KiCad flags one open connection on MOTOR4. Start at TP4, the signal pad for the external ESC. Follow the copper toward processor pin 62.

## 2:45–3:01 · Verify the new route

*Wait for the trace to land, then for the KiCad results.*

The track lands on U1. Two segments of top-layer copper span 10.67 mm. Save the board and check again. Zero opens. Zero rule violations. The layout matches the schematic.

## 3:01–3:20 · Inspect the populated board

*Follow U1, U2 and U3 on the installed-side board view.*

All 26 devices come into the frame with this board. Find the chip that measures rotation and acceleration. It’s the gyro we wired, right beside the processor. U1 computes. U2 senses motion. U3 supplies 3.0 V.

## 3:20–3:44 · Find the last collision

*Let the nose detail appear before reading the final gap.*

The first fit has six intersections. Four reliefs in the guard walls clear the overlap, but a nose post still sits too close. We asked for 0.500 mm. The gap is only 0.429. A scallop in that post takes it to 0.695 mm.

## 3:44–4:01 · Take the aircraft apart

*Let each group separate before naming the next.*

Follow the green board as the aircraft comes apart. The camera canopy lifts. The controller rises off four grommets. Below the frame, the removable carrier holds the speed controller and battery.

## 4:01–4:18 · Put the flight stack back

*Hold on the labeled stack, then follow the board down.*

The processor and motion sensor ride on the upper board. Motor power runs through the separate speed controller underneath. As the stack comes together, watch the green board settle onto the four mounts we just checked.

## 4:18–4:35 · Read the aircraft parts list

*Read the printed-part rows first, then the controller row and production meshes.*

The frame guards the props. The canopy holds the camera. Below is the electronics tray. The next row is one complete flight controller. These three printed parts each have a separate print file.

## 4:35–4:45 · Count the motor hardware

*Follow the fitted screw quantity to the motor pack.*

Four motors need twelve mounting screws. One motor pack supplies all twelve. The workbook counts the screws and names the pack.

## 4:45–5:03 · Match the gyro to its order code

*Match the catalog, the Controller worksheet and the submitted BOM row.*

At LCSC, the gyro is C1850418. The workbook lists the ICM-42688-P at U2. One per board means five for this job. That same code goes to the board shop.

## 5:03–5:13 · Open the shop files

*Follow the actual fabrication layers on screen.*

The board shop gets four copper layers, the board outline, and separate drill files for plated vias and the four unplated mounting holes.

## 5:13–5:23 · Identify U2 in both shop files

*Follow U2 from the submitted BOM to its matching placement row.*

The shop’s parts list gives U2 its order code. The placement file gives U2 its coordinates, on top at zero degrees.

## 5:23–5:39 · Build and save the supplier quote

*Follow the actual supplier match to the merchandise quote, then the five-board cart subtotal.*

JLCPCB matched all eleven parts. Five assembled boards on our 0.80 mm stack. The cart estimates $293.45 with shipping and the coupon.

## 5:39–5:48 · Source the rest of the electronics

*Read the motor, camera and receiver lines in the purchasing sheet.*

One pack supplies four motors. The camera gives you the view. The receiver listens to your sticks.

## 5:48–6:00 · Plan the first fit and power check

*Check four CAD mounts. The props-off identity test is the first planned electrical check.*

First, dry-fit all four mounts. With the props off and speed controller disconnected, ask the gyro who it is. Its answer should be 0x47.
