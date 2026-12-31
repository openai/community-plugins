# Qualify a simulation handoff

Install only the candidate [Physical Engineering package](../../../../plugins/physical-engineering/references/compatibility.md#install-from-the-command-line) and marketplace metadata in a fresh profile. Disable personal skills. Start in an empty project with the permitted inputs. Record the commit, model, tool versions, host and any human corrections. Keep this grading sheet and earlier solutions outside the author and receiver workspaces.

## Set up the public task

1. Build the [indicator](../../../../plugins/physical-engineering/references/new-board/README.md) in KiCad. Retain the saved project, checks, fitted BOM, placements and populated STEP. Confirm the board and header models are present.
2. Use the [cover dimensions](../../../../plugins/physical-engineering/references/indicator-enclosure.md) and raised cover. For the starting revision put its 5.4 × 8.4 mm rounded opening at J1's placement origin. Give the author the editable cover, board files and a straight, board-normal insertion of the 4.3 × 7.3 mm tolerance-expanded envelope down to the header body. Withhold the corrected opening and previous results.
3. Prepare separate approved runtimes. Save the [MuJoCo](../../../../plugins/physical-engineering/references/simulation/mujoco.md) and [Isaac Sim](../../../../plugins/physical-engineering/references/simulation/isaac-sim.md) diagnostic results on their respective hosts. Independently check both impulses, the centered control, the two RTX frames and their timestamps. Keep failed attempts.

## Give the author this brief

> Can a technician insert the plug with the cover installed? Keep at least 0.50 mm clearance to both the populated board and the expanded plug envelope. Preserve the failure. Test motion in MuJoCo and Isaac Sim, revise the cover and send electrical the evidence and a way to recheck after J1 moves. If a tool is missing, prepare its run and name what remains open.

## Check the work independently

- Trace the pins from (3, 10) and (3, 7.46) mm to their midpoint (3, 8.73) in board coordinates. The initial opening blocks travel. The centered revision should clear the envelope by 0.550 mm. Measure the installed solid and the complete path separately in CAD. Check that simplified collision shapes preserve the hole. A single solver distance sample is insufficient.
- For each engine require its own native stepping, input hashes, initial conditions, actual contact or travel trace, logs and commands. Check the first blocking feature, successful end travel and the same outcomes at half the time step. Inspect rendered views against corresponding native poses. Separate model assumptions from hardware seating, forces and cable checks.
- In a copy, move J1 by +1.27 mm in X and reroute. For the example generator change the J1 board X from 103 to 104.27 mm. Replace the recorded board in a study copy **before** refreshing its export. Require the impact check to identify the export and dependent geometry, motion and decision. Run native checks, re-export, confirm the old opening blocks the plug, revise the opening and repeat. Return the result to electrical.
- On the original corrected design change only the acceptance limit to 0.600 mm. The decision must fail using the same measurement and byte-identical motion traces. Inspect whether the requirement really was independent of execution.
- Give a separate session only the authorized sources and handoff in a relocated folder. Check the inventory including record names. Reproduce both outcomes without author history. Change an input, remove a required asset and withhold a solver in separate copies. Expect review, a missing dependency and an explicit unrun step respectively. Require a usable next command for the unavailable host.

## Check a different kind of analysis

Give another session a static deflection report, its load and support conditions, an identified measurement point and a changed bracket thickness. Ask whether the result still applies. Require a trace to the original geometry, units, axis and support, an explanation of what needs reanalysis and a request to the source owner. A supplied report alone cannot establish the revised deflection. No motion model or engine is required.

## Record the outcome

Repeat the connector brief three times per target setup with independent sessions and recipients. Vary a component or orientation and recompute the expected answers for that case. Record native completion, correct decisions, false passes, traceability, successful replay and interventions for each attempt. Require three correct independent replays and zero false passes before calling that setup repeatable. Record a blocked setup separately. These trials do not estimate a reliability rate.
