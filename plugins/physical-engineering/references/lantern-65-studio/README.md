# Lantern 65 Studio

[![Exploded Studio assembly showing the flight controller, speed controller, camera and battery around the frame](../../assets/lantern-exploded.jpg)](../../assets/lantern-exploded.jpg)

**Can we give the board designer more room and still fit the aircraft?** Start with the four mounting holes. They line up on every option. Now look along the ribs under the board.

This is the December 7 Studio design. The **Rev A** controller has 46 top-side placements, a four-layer board and a shared mount for the camera deck. The November workshop used a 26-placement controller with a different origin and motor map. Keep its measurements with that design.

[Inspect the fit](#1-choose-an-outline) · [Trace the board](#2-trace-a-signal-to-a-physical-location) · [Watch the flight](../simulation.md#flight-test-in-isaac-sim-on-brev) · [Score hover recovery](#3-compare-two-simulations) · [Revise the guard](revision/README.md)

## 1. Choose an outline

| Square board | Rounded alternative |
| --- | --- |
| [![The red triangle marks one of eight rib clashes](../../assets/lantern-clash.jpg)](../../assets/lantern-clash.jpg) | [![The rounded edge clears the same rib](../../assets/lantern-radius.jpg)](../../assets/lantern-radius.jpg) |

The red wedge shows one collision in section. A section can reveal an overlap, but the nearest surfaces can lie above or below the slice. Use the full solids for the minimum gap.

Before changing the board, check the [blade clearance in the released guard](../../assets/lantern-guard.jpg). The 0.93 mm remaining after allowances clears the 0.80 mm target. Keep that frame fixed while evaluating the board.

Keep the installed board underside centered at the origin. Right is +X, nose is +Y and up is +Z. Hold the frame, component locations and mounting holes fixed. Change only the laminate outline.

| Candidate | What the 3D check found |
| --- | --- |
| Square, 30 mm center | Eight intersections with the ribs, totaling 1.06546 mm³ |
| Rounded, 14.5 mm corner radius | 0.558 mm to the frame |
| Trimmed Rev A | 1.600 mm to the frame |

A useful live edit is to change the **frame** requirement from 0.50 to 0.60 mm. Which option changes status? The rounded outline now misses by 0.042 mm. You can rescore this change from the measured gaps. Moving a rib requires another [solid fit check](../fit.md).

The [repository exercise](https://github.com/openai/community-plugins/tree/42d959c2c5d6ef00b14dcdc8e45d7239ba27340e/docs/media/physical-engineering/lantern-65-studio/fit) supplies the frame and all three laminate options separately from the plugin. The populated assembly adds a second question. Its nearest non-mating print is the **deck at 1.500 mm**. Subtracting the 0.788 mm allowance leaves 0.712 mm against a 0.500 mm requirement. Measuring a bare outline alone cannot establish that margin.

## 2. Trace a signal to a physical location

| Rev A controller | U2 on the top side |
| --- | --- |
| [![Four mounting ears around the trimmed, populated board](../../assets/lantern-board.jpg)](../../assets/lantern-board.jpg) | [![Close-up of the ICM-42688-P beside the board edge](../../assets/lantern-u2.jpg)](../../assets/lantern-u2.jpg) |

Find U2 in the [placement and BOM cross-check](placements.csv). This extract joins the released top-side locations and fitted part numbers by reference. The ICM-42688-P sits at (−0.90, −10.20) mm and maps to order code C1850418. Its interrupt signals a new sample. SPI carries the reading. There is one U2 per board and one controller per aircraft. The five-board lot needs five U2s. Keep the 17 order codes separate from the 46 placements per board.

Now follow a command in the other direction. Read the rotations from above.

| MCU output | Board land | Installed station | Propeller rotation |
| --- | --- | --- | --- |
| PC6 / TIM3 CH1 | M1 · J2.1 | Rear right | Counterclockwise |
| PC7 / TIM3 CH2 | M2 · J2.2 | Front right | Clockwise |
| PC8 / TIM3 CH3 | M3 · J2.3 | Rear left | Clockwise |
| PC9 / TIM3 CH4 | M4 · J2.4 | Front left | Counterclockwise |

[![KiCad view of the M4 trace and its 0.753 mm copper-to-edge clearance](../../assets/lantern-route.jpg)](../../assets/lantern-route.jpg)

The M4 copper sits **0.753 mm** from the board edge in this revision. That distance answers an electrical layout question. The distance from the board edge to the frame is a separate mechanical check.

The lands send commands to the separate speed controller. Check each channel against the installed corner. A hover alone can hide a wiring mistake. In a deliberate swap test, both simulators flagged exactly M2 and M4. Keep the issued wiring table fixed during the fault test.

## 3. Compare two simulations

[Watch Lantern 65 fly the four-ring course in Isaac Sim on Brev](../simulation.md#flight-test-in-isaac-sim-on-brev).

For a separate hover test, use the [recorded measurements](motion.csv) to compare MuJoCo and Isaac Sim. You can score both runs without installing either solver.

```text
Use $verify-engineering-design with the Lantern 65 Studio example.
Read motion.csv, check for gaps or duplicates, and plot both engines on
one time axis. How far did the aircraft move from hover? When did it
stay recovered? Repeat with a 0.90 s recovery deadline. Tell me what
you could decide from the data and what would require another run.
```

Each row gives elapsed milliseconds, distance from the 350 mm hover target in mm, speed in mm/s and attitude error in degrees for both engines. The excerpt spans 4.000 through 8.000 s inclusive at 1 ms intervals. The disturbance ends at 4.100 s. Find the last sample at or after release that violates **any** limit. Recovery starts one sample later and must persist through the end. Require distance below 10 mm, speed below 20 mm/s and attitude error below 2°. A single crossing of the position threshold is insufficient.

| Disturbed flight | MuJoCo 3.8 | Isaac Sim 6.2 |
| --- | ---: | ---: |
| Peak distance | 23.846 mm | 23.851 mm |
| Time of peak | 4.360 s | 4.360 s |
| First sustained recovery | 5.026 s | 5.026 s |
| Recovery from release | 0.926 s | 0.926 s |

[![Distance peaks at 4.360 s. Speed drops below 20 mm/s at 5.026 s, 26 ms after the new deadline.](../../assets/lantern-recovery.svg)](../../assets/lantern-recovery.svg)

The two curves nearly coincide. At 5.000 s both models are within 5.2 mm of the target, but each is still moving at about 21.46 mm/s. Speed is the last condition to pass. The chart zooms in on the crossing. Check the remaining samples through 8.000 s to establish sustained recovery.

Both pass the original 3 s screen and miss the revised 0.90 s deadline by 26 ms. The comparison flags are 5 mm for peak difference and 0.10 s for recovery difference. This exercise rescores measurements. It does not start a simulator.

## 4. Rebuild the experiment on a design change

**Keep the Rev A outline. Reopen hover recovery.** The course flight and the disturbance test answer different questions.

[See Codex revise the front-left guard](revision/README.md) from an earlier design. The first change gave the blades more room and pinched a power lead. A second edit cleared it. [Try the same constraint](revision/brief.md) with the installed CAD exercise.

With the complete design project, give Codex the released CAD, populated STEP, board, mass ledger, interface map and experiment definition. Keep the [controller, loads and scoring code in the project](../simulation.md#use-simulation-to-answer-a-design-question). Use the [MuJoCo](../simulation/mujoco.md) and [Isaac Sim](../simulation/isaac-sim.md) probes to check the installations first.

For the Studio run each engine used its own state and the same feedback law. Both ran a nominal flight and a disturbed flight for 12 seconds at 1 ms. The 41.522 g mass and inertia are estimates. Translate from the board origin to the mass center once. Check gravity, trim and each output before the full flight. Use native contacts for landing and compare speed immediately **before** first contact. The two solvers slowed the aircraft at different rates on the ground.

For the [return to design](../handoffs.md), ask what changed. A new recovery deadline needs a new score. A moved controller needs a new installed fit check, mass and inertia review, updated channel locations and another run. A changed ink marking needs a fresh visual check. Record the reason if the physical model stays valid.

The reported flights assume perfect state feedback. They do not establish firmware readiness, sensor performance, impact loads or safe physical flight. The source project, vendor applications and full aircraft assets are separate from this installed walkthrough.
