# Lantern 65 Studio

[![The controller and speed controller on the left, frame in the center, camera and battery on the right](../../../../plugins/physical-engineering/assets/lantern-exploded.jpg)](../../../../plugins/physical-engineering/assets/lantern-exploded.jpg)

**Give the PCB designer more routing room without moving the four screws.** Can the larger board still fit? Compare three outlines for the December 7 Studio design, trace a motor command in KiCad, then watch the aircraft fly.

[Measure the STEP files](fit/README.md) · [Follow the controller](../../../../plugins/physical-engineering/references/lantern-65-studio/README.md#2-trace-a-signal-to-a-physical-location) · [Watch the flight](#four-rings-and-a-roll) · [Download the hover data](../../../../plugins/physical-engineering/references/lantern-65-studio/motion.csv)

## Start with the airframe

| Blade tip and guard | Released controller |
| --- | --- |
| [![Blade tip inside the teal guard with 0.93 mm remaining after allowances](../../../../plugins/physical-engineering/assets/lantern-guard.jpg)](../../../../plugins/physical-engineering/assets/lantern-guard.jpg) | [![Populated Rev A board with trimmed sides and four mounting ears](../../../../plugins/physical-engineering/assets/lantern-board.jpg)](../../../../plugins/physical-engineering/assets/lantern-board.jpg) |

First reserve space for the moving parts. In the Studio design the guard leaves **0.93 mm** at the blade tip after the play, tolerance and flex allowances. That clears the 0.80 mm target. Now freeze the frame and its four mounts. How much space can the board designer use between them?

The [guard challenge](../../../../plugins/physical-engineering/references/lantern-65-studio/revision/brief.md) starts with the earlier, tighter design. The [board exercise](fit/README.md) uses the released frame.

## Run it in Codex

[Install Physical Engineering](../../../../plugins/physical-engineering/README.md#install). Choose where to start.

- **Plugin only.** [Trace the placements](../../../../plugins/physical-engineering/references/lantern-65-studio/placements.csv) and [score the flights](../../../../plugins/physical-engineering/references/lantern-65-studio/README.md#3-compare-two-simulations) from the included measurements. No solver or GPU is required.
- **Measure the CAD.** Open the [fit folder](fit/README.md) in Codex, or save [the archive](fit/outlines.zip) and [the runner](fit/run.py) together. Prepare the [CAD runtime](../../../../plugins/physical-engineering/references/assembly-designs.md#prepare-the-runtime-once) first.
- **Run a new simulation.** Bring a complete design project and a [configured solver](../../../../plugins/physical-engineering/references/simulation.md#use-simulation-to-answer-a-design-question). The public exercise includes recorded flights and bare board solids. The native flight runners and full assembly stay with the source project.

```text
Use $verify-engineering-design. Measure all three Studio board outlines
against the same frame with the supplied fit runner. Keep every hole
fixed. Show the interference solids and the closest points. Which
options meet 0.50 mm? What changes at 0.60 mm?
```

| Square board, one of eight clashes | Rounded board, same rib |
| --- | --- |
| [![Red section of board material inside a rib](../../../../plugins/physical-engineering/assets/lantern-clash.jpg)](../../../../plugins/physical-engineering/assets/lantern-clash.jpg) | [![Clearance between the curved edge and the rib](../../../../plugins/physical-engineering/assets/lantern-radius.jpg)](../../../../plugins/physical-engineering/assets/lantern-radius.jpg) |

After the [default run](fit/README.md#run-the-comparison), open `studio-fit/square/interference.step`. Look for eight separate regions of overlap where the square board meets the ribs. The rounded outline clears the ribs by 0.558 mm. Only the trimmed Rev A outline meets the tighter requirement. The released board has 1.600 mm to the frame, but the deck sits closer at 1.500 mm. The exercise measures the bare outlines. The deck result comes from the separate populated assembly check.

## Hand the result to electrical

Use the released four-layer Rev A board with **46 top-side placements**. Its underside center is the origin. Point the nose along +Y, with +X to the right and +Z up. The camera deck shares the four board fasteners.

| Read a sensor | Follow a command |
| --- | --- |
| [![U2 sensor on the assembled controller](../../../../plugins/physical-engineering/assets/lantern-u2.jpg)](../../../../plugins/physical-engineering/assets/lantern-u2.jpg) | [![KiCad highlighting the M4 route and the distance to the board edge](../../../../plugins/physical-engineering/assets/lantern-route.jpg)](../../../../plugins/physical-engineering/assets/lantern-route.jpg) |

U2 is the gyro and accelerometer. Match its part number to the placement list. On the right, the M4 trace clears the board edge by 0.753 mm. Which corner of the aircraft should respond when that signal reaches the speed controller?

```text
Use $prepare-engineering-handoff. Record which board outline passed
and which placements still need review. Trace U2 from the controller
into a five-board parts list. Follow M4 to the installed corner. What
would you check before reusing the previous motion results?
```

Use the [placement extract](../../../../plugins/physical-engineering/references/lantern-65-studio/placements.csv) to find the gyro and count the 17 distinct order codes. The [channel table](../../../../plugins/physical-engineering/references/lantern-65-studio/README.md#2-trace-a-signal-to-a-physical-location) gives the expected stations. The fault test exchanged two motor assignments in a copy of each model. Both engines flagged M2 and M4. Keep the failed evidence with the corrected mapping.

## Four rings and a roll

One flight in NVIDIA Isaac Sim on Brev. Watch the roll in slow motion or the full course in real time.

| [30 s preview](lantern-65-course.mp4) | [Uncut wide shot · 16.4 s](lantern-65-uncut.mp4) |
| --- | --- |
| [![Lantern 65 crossing the yellow ring](../../../../plugins/physical-engineering/assets/lantern-course.jpg)](lantern-65-course.mp4) | [![All four rings and the landing pad from the fixed camera](../../../../plugins/physical-engineering/assets/lantern-wide.jpg)](lantern-65-uncut.mp4) |

## Change the recovery requirement

In a separate hover test, how quickly does Lantern 65 recover after a disturbance?

| MuJoCo 3.8 at 4.320 s | Isaac Sim 6.2 at 4.320 s |
| --- | --- |
| [![MuJoCo view of the Studio aircraft with its orange canopy and populated controller](mujoco.png)](mujoco.png) | [![Isaac Sim RTX view of the same Studio assembly](isaac-sim.png)](isaac-sim.png) |

Both cameras move with the aircraft. MuJoCo rendered a saved pose from its own flight. Isaac Sim rendered its live state at the same elapsed time. Use these views to inspect the assembly and the [motion samples](../../../../plugins/physical-engineering/references/lantern-65-studio/motion.csv) to measure recovery.

```text
Use the installed Lantern 65 Studio motion.csv. Check every millisecond
from 4 through 8 seconds. Plot distance and speed for each solver.
After the pulse ends at 4.100 s, find the first sample when distance
stays below 10 mm, speed below 20 mm/s and attitude error below 2°
through 8.000 s. Does each flight pass at 3 s? What about 0.90 s?
```

[![The two distance curves peak together. A close-up of speed shows the 26 ms delay after the deadline.](../../../../plugins/physical-engineering/assets/lantern-recovery.svg)](../../../../plugins/physical-engineering/assets/lantern-recovery.svg)

**Both pass at 3 s and miss the tighter deadline by 26 ms.** The curves nearly overlap. At 5.025 s both are within 5 mm of the target, but both are still moving faster than 20 mm/s. One millisecond later they meet all three conditions and stay there. That puts recovery at **5.026 s**, or **0.926 s after release**.

## Return the decision to design

[Inspect two autonomous revisions](../../../../plugins/physical-engineering/references/lantern-65-studio/revision/README.md). Widening the guard fixed blade clearance but clipped a power lead. Codex rerouted the lead and rechecked the assembly.

| What changed? | What to hand back |
| --- | --- |
| Frame clearance increases to 0.60 mm | Send the CAD owner the existing gaps and the new verdict. The rounded board now fails. |
| Recovery time drops to 0.90 s | Give the controls owner the failed deadline and the speed samples at 5.025 and 5.026 s. |
| The controller moves on the deck | Recheck fit, component locations and mass properties. Update the model and rerun both flights before comparing them. |

Keep the [controller and solver adapters](../../../../plugins/physical-engineering/references/simulation.md#use-simulation-to-answer-a-design-question) in the project. The native trials used MuJoCo 3.8 and Isaac Sim 6.2 with independent state feedback. Model agreement does not clear hardware for flight.

## Which files go together?

This exercise includes the released frame, three laminate options and scalar motion measurements. The complete Studio production project, supplier session and solver installations are separate. The [November workshop](../lantern-65/README.md) remains available with its film, source kit and interactive tour. It uses a different controller and origin. Keep its board, CAD and results together.
