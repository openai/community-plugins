# How the controller gets into Pip

The four mounting holes line up to within 0.001 mm. Try lowering the controller into the bare frame and its corners catch on all four propeller guards.

Open `model/top-entry.step`. The controller is 12 mm above its seat. Open `model/top-entry-interference.step` to see exactly where the guards cut through it.

**Fit the controller from below.** The removable green saddle carries the motor driver and holds the controller against four soft mounts. Undo four nylon bolts to reach the boards.

The [mount check](mounts.py) reopens the STEP files, measures the holes and checks the whole straight approach from below. It extends a box around each package and the substrate down past the bare frame. Even those larger volumes clear it by **0.82 mm** or more. Once seated, the board clears the frame by **1.27 mm** and the motor driver envelope by **1.60 mm**. The target is 0.50 mm. See `model/mounts.json` for the measurements.

That approach check covers the populated board alone. The rubber flanges touch the frame by design. Try the fit with the isolators and wiring before bonding anything.

## Follow power to the eyes

Hide the frame and hood in `model/assembly.step`. The red lead runs from the controller’s **TP21** (3.3 V) to **J1 pin 1** on the face. The dark lead returns from **J1 pin 2** to **TP22** (ground).

The [lead model](leads.py) reads pad centers and net names from the two front copper Gerbers. The wires cross at different depths through the hood floor. The model allows a 0.65 mm outside diameter and 1.5 mm bend radius. The insulation passes about 0.46 mm above the processor. The two modeled paths measure about 36 and 38 mm. Leave extra length for stripping, bends and service. Check insulation, slack, retention and solder joints by hand. The rest of the harness is omitted from CAD.

## Dry fit with the battery disconnected and props off

1. **Print** `frame.stl`, `hood.stl` and `saddle.stl`. Consider powder-bed nylon for the overhangs. Clear the tunnels and test screw retention on a coupon.
2. **Fit the [0702SE II motors](https://betafpv.com/products/0702-ii-brushless-motors).** Three M1.4 screws sit on a 6.6 mm circle. A 3 mm screw through the 1.50 mm seat extends 1.50 mm into the motor. Measure usable thread depth first. Shorten or replace screws that could strike windings. Check each bell turns freely. Feed leads through the slots and secure them under the arms. Check reach before cutting plugs off the 35 mm leads.
3. **Populate the upper deck.** Put the bare [5 V converter](https://www.pololu.com/product/2564/specs) forward and the [flat receiver](https://betafpv.com/products/elrs-lite-receiver) aft, with the antenna exposed behind the hood. Check the undersides before applying insulating pads. Wire J1, slide the eye board into the hood from behind and feed the pair down through the deck. Bond the edges and locating pegs with removable adhesive after checking fit.
4. **Wire the controller** while its pads are accessible. Bring setup and debug leads out at the rear. Fit the isolators, then seat the board from below with components up and the forward mark toward the eyes.
5. **Fit the [Teeny1S driver](https://www.happymodel.cn/index.php/2018/07/31/teeny1s-6a-dshot-four-integrated-brushless-electrically-controlled-blheli_s-1s-traversing-machine-match/)** to the four inner saddle posts, long axis fore and aft. Check screw heads clear copper. Route the pack pigtail aft and strain-relieve it at the saddle.
6. **Close the stack.** Pass four nylon bolts up through saddle, isolators and frame. Secure the nuts without crushing the rubber. Thread soft bands through the tunnels. Test retention, balance and bolt clearance using a dummy cell before fitting a battery. Check that no screw head or sharp edge bears on the pouch.

## Dimensions to verify on samples

All dimensions below are in millimeters. The custom boards come from KiCad. Purchased hardware uses simplified envelopes.

| Interface | Assumptions |
| --- | --- |
| Controller | 26 × 26 pattern rotated 45°. Each isolator fits a Ø3 hole with a Ø2.9 neck, Ø2.1 bore, 0.8 groove and two Ø4.4 × 1.2 flanges. Check the finished PCB against the groove. KiCad models 0.73 of the nominal 0.8 thickness. |
| Stack bolts | M2 × 16 nylon, head 3.8 × 1.3, nut 4 across flats × 1.6 thick. Grip 13.9 before the nut. |
| Driver | 23 × 27, four Ø2 holes on a 16 × 16 pattern. Allow 2.1 on each face of an assumed 0.8 PCB outside a Ø4.2 area around each hole. M1.6 × 4 thread-forming screws, 3.2 × 1.1 heads, Ø1.3 pilots 3.5 deep. |
| Pads and bands | Two 6 × 6 × 0.5 insulating pads on the deck. Two 10 × 3 × 0.3 grip strips under the saddle. Bands shown at 2.5 × 0.35 under tension. |
| [300 mAh cell](https://betafpv.com/products/lava-1s-300mah-75c-battery-5pcs) | 63.5 × 11 × 6.4. Confirm connector and lead clearance. |
| [Gemfan 1219S](https://betafpv.com/products/gemfan-1219s-3-blade-propellers-1-0mm-shaft) | Ø1 bore, Ø31 disk. The model estimates blade contours and allows 0.20 between [motor shoulder](https://cdn.shopify.com/s/files/1/1778/6615/files/0702SE_II_dimensions_1024x1024.jpg?v=1734491988) and hub. Both rotate together. Confirm the installed hub height, runout and blade flex before relying on rotor clearance. |

## Match motor numbers before fitting the props

Look down with the **nose pointing away** to check the Betaflight motor order. The CAD names describe the opposite view, facing Pip’s eyes. Follow the number from the [controller pad](controller/README.md#wire-the-board) to the matching ESC input.

| Pad | Motor | Position, nose away | Rotation from above | CAD station |
| --- | --- | --- | --- | --- |
| TP1 | M1 | Rear right | Clockwise | `rear_left` |
| TP2 | M2 | Front right | Counterclockwise | `front_left` |
| TP3 | M3 | Rear left | Counterclockwise | `rear_right` |
| TP4 | M4 | Front left | Clockwise | `front_right` |

See `model/poses.json` for the matching coordinates. Verify motor order, direction and radio failsafe with props removed. Weigh the assembly and check loaded thrust on a guarded stand before flight.

## Check the weight

The frame, hood and saddle contain **7.40 cm³** of material in CAD. At an assumed finished density of 1.0 g/cm³, those three prints alone would weigh **7.4 g**. Substitute the density of your process or weigh the prints. The module envelopes reserve space and would give misleading masses if treated as solid material.

Weigh the wired quad with its flight battery. Divide that mass in grams by four for the average thrust in grams-force each motor must sustain in level hover. Check the complete guarded propulsion system under load, including voltage sag, current, heating and spare thrust for corrections.
