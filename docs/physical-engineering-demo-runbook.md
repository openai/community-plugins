# How Pip catches a roll

[![Pip, a 65 mm quad with a smiling LED face](../plugins/physical-engineering/assets/pip.png)](../plugins/physical-engineering/references/pip/README.md)

**Give the audience one motor to follow.** From above with the nose pointing away, motor 2 is front right. Turn Pip around to see the smile and that same motor is on your left.

Use the [Pip walkthrough](../plugins/physical-engineering/references/pip/README.md) for setup and commands. Start in an empty folder with the CAD runtime and KiCad 9.0.2 ready. Keep a completed build open for the slower CAD checks. The prompts rebuild the editable example. The firmware build is optional and separate.

## 1. Follow a correction

> I’m holding the sticks still and Pip starts rolling right. Which motor needs more thrust? Let’s follow one signal all the way out to the front-right prop.

```text
Use $engineer-subsystem. Copy the Pip example from references/pip into
this workspace. Build just the flight controller in fc and check its
firmware pin map against the KiCad netlist. Show me the schematic,
then open fc/trace.html. Start on the gyro.
```

Choose **Zoom to signal**. U2 measures rotation. Its interrupt tells the F405 a sample is ready. Follow the data line into PA6. Switch to **Radio** to see where the pilot’s command comes in. Then choose **Motors** and follow PB7 to **TP2**. Open the same net in `fc/project/pip-fc.kicad_pcb`.

> To stop that roll, we want more thrust on the right relative to the left. This tiny trace carries a digital command. The separate speed controller underneath handles the battery current.

## 2. Get the board into the frame

```text
Build the eye board and the assembly using both populated KiCad exports.
Show me the controller mounting holes. Try straight down through the
bare frame. Open the interference by itself. How do we get the board in?
```

![The guards block installation from above](../plugins/physical-engineering/assets/pip-entry.svg)

Open `model/top-entry.step` and `model/top-entry-interference.step`. All four holes line up. All four corners catch. In `model/viewer.html` choose **Exploded**, then **Flight controller**.

> We can leave the copper alone. Take the saddle off, lift the board in from underneath, then bolt the stack together. Even the boxes around the components clear the frame by 0.82 millimeters on the way up.

The straight approach check covers the bare frame. The [assembly notes](../plugins/physical-engineering/references/pip/assembly.md) show where to run leads before closing the stack.

## 3. Turn the same propeller

```text
Follow the two eye leads from the controller to the smile. Open
model/turn.html at the first layout. Leave the blade parked for me.
```

> Those two wires come from the pads we just saw. They light the eyes so you can tell which way Pip is pointing. Remember motor two? It’s right next to this board. We’ve got 1.26 millimeters to spare. Would you sign off?

Drag the slider. At **23°**, the gap drops below the half-millimeter target. At **27°**, you see the first overlap in the one-degree samples. At **36°**, the blade cuts into the corner. The little sliver in `model/checks/turned/interference.step` measures **0.342 mm³**.

Choose **10 mm back**. The revised mount puts the LED **3.06 mm** outside the full sweep, including the assumed play. The guards now set the tightest rotor gap at **0.95 mm**.

## 4. Put Pip back together

```text
Find the gyro in the parts workbook and the matching chip in the
schematic. Show me the firmware pin check and what still needs a bench.
Finish on the assembled drone in model/viewer.html.
```

Open **Parts list**. On **Board components**, find **FC.U2**. It’s the ICM-42688-P we started with. In **Assembly**, orbit back to the face.

> We’ve got the frame, two routed boards, the motor mapping and the parts to build it. We caught two problems just by asking what has to move. Next I want the props off, a scope on motor two, and the drone in my hand. When I roll it right, does the controller ask for the correction we expected?

See the [firmware instructions](../plugins/physical-engineering/references/pip/controller/firmware/README.md) and [bench plan](../plugins/physical-engineering/references/pip/bench.md). The walkthrough demonstrates geometry and circuit design. Physical assembly, powered control and flight remain untested.

## Optional live change

```text
In a fresh revision bring the eyes forward 1 mm. Keep both KiCad boards,
motor spacing and the 0.50 mm rotor target fixed. Rerun the checks.
How much room is left at the propeller and at the frame?
```

Expect **2.64 mm** to the sweep and **0.596 mm** to the frame. Ask which gap people would measure first on the print.

For a CAD-only session, use the [plant monitor enclosure](physical-engineering-enclosure-runbook.md). For another editor, see the [tool guide](../plugins/physical-engineering/references/tool-exchange.md).
