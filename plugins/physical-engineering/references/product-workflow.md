# Take a hardware design through review

Use as much of this workflow as the decision needs. A supplier substitution might need a drawing comparison and one measurement. A new instrument might need mechanical design, a board, firmware timing, thermal analysis, a build plan and bench data. Keep the decision traceable to the same revision across those tools.

In [Lantern 65 Studio](lantern-65-studio/README.md), trace a motor command from KiCad to the aircraft, [watch the flight](simulation.md#flight-test-in-isaac-sim-on-brev) and [inspect a failed revision](lantern-65-studio/revision/README.md) that caught a power lead.

## 1. Establish the requirements

Start with the intended use. Who installs the device, what connects to it, what loads or environments will it see, and how will someone service it? Write down the constraints that would change the design. Use the [brief](brief-template.md) if you need a starting point.

For a new design, estimate the quantities most likely to rule out an approach before detailing it. For example, compare a plant monitor's energy budget with its required sampling interval. Check how the enclosure affects the sensor reading. Pick the sealing and service strategy before placing a battery door or a vent.

For an existing design, identify the baseline, variant, proposed change and items that must stay interchangeable. Save a measurement or test on the baseline. Apply the same method and limit to the proposed revision.

## 2. Agree on the interfaces

Keep the native files editable. Decide where each dimension or value is controlled. Record enough to reconstruct the installed condition. The [tool guide](tool-exchange.md) lists the files to bring from each system.

| Interface | Decisions worth recording |
| --- | --- |
| Mechanical | Mounting datums, axes, units, tolerances, material, process, fasteners and assembly order. Allow space for tools, moving parts and service access. |
| Electrical | Rail limits, peak and idle loads, signal levels, pin numbers, return paths, connector orientation and the firmware configuration used in tests. |
| Purchased parts | Manufacturer part number, drawing revision, fitted variant, substitutions and which dimensions come from a model or estimate. |
| Analysis and test | Load cases, constraints, operating conditions, units, acceptance limit, measurement method and uncertainty. |

On Lantern 65, hold the four mounting holes fixed while comparing board outlines. Record the installed orientation too. Look down at the board with the nose pointing away. [M4 maps to the front-left motor](lantern-65-studio/README.md#2-trace-a-signal-to-a-physical-location). Check that same assignment in the simulation model.

When work splits across owners, [issue the same interface revision](handoffs.md) with the decision, limits and evidence owed. On receipt, check the returned revision against the current one. Resolve conflicts before integrating the changes.

## 3. Author or revise the design

- **Mechanical.** Start with a [parametric part](custom-part.md), a [new assembly](new-assembly.md) or [supplied solids](imported-assembly.md). Separate purchased geometry from features you control. Preserve material, process and tolerance notes alongside neutral exports.
- **Electronics.** Place constrained connectors and mounting features first. Check pin assignments against part data. In KiCad, use the [circuit commands](circuit-authoring.md) for supported edits and the editor for remaining work. Save filled copper, run [electrical and layout checks](board-design.md), inspect excluded rules and export one matching set of board, placement and fabrication files. In other editors keep the equivalent native reports.
- **Integration.** Confirm the installed pose against at least one known dimension and an asymmetric feature. Compare the populated model with the fitted parts list. Account for cables, overhangs and missing bodies. Make the edit in the source tool and export a new revision.

## 4. Test the decision

**Measure the right quantity.** The [fit command](fit.md) measures the shortest distance between solids. For travel, check the space occupied through the motion. Separate intended contacts from required gaps. For a directional dimension, measure along the specified axis. Report nominal dimensions, variation and remaining margin separately.

**Keep the failure.** All three Lantern 65 outlines share the same mounting holes. The square board still intersects eight regions of the frame. Save the intersecting solid alongside the measured gaps for the two alternatives.

**Check the analysis.** [Run or review a simulation](simulation.md) when behavior under load or over time matters. Return the result to the affected part, signal or operating condition. After a revision, [trace downstream effects](tool-exchange.md#trace-a-change-through-the-project) and repeat affected checks.

**Test the built unit.** Record the as-built revision, serial or lot, setup, instrument, conditions, readings and uncertainty. A CAD or solver result can inform a prototype decision. To establish performance, test the requirement under its stated conditions. If the bench disagrees with the model, return both results to the analyst with the test setup. Preserve the original prediction, investigate the assumptions and recheck any calibration against a separate measurement.

## 5. Prepare the build and close the change

[Reconcile the BOM](procurement.md) with the selected PLM revision, fitted references and exclusions. Compare make quantities, buy quantities, supplier minimums and pack sizes. Review materials, tolerances, inspection features, drawings and fabrication outputs with the intended process in mind. Confirm quote scope, date and availability.

For an assembly, [rebuild the handoff](assembly-designs.md) in a fresh directory. Report which checks repeated, which evidence came from other tools and which decisions remain open. Keep private design files separate from what a supplier needs.

For Lantern 65, record the fit and flight decisions separately.

| Requirement | Evidence | Decision |
| --- | --- | --- |
| Leave at least 0.60 mm between board and frame | The rounded outline leaves 0.558 mm. Rev A leaves 1.600 mm. | Keep the Rev A outline. |
| Leave 0.80 mm at the blade tips after allowances | [A wider guard caught a power lead](lantern-65-studio/revision/README.md). The rerouted assembly clears all four blades by 0.93 mm. | Accept the digital fit. Recheck mass and inertia before using the revised model. |
| Recover from a disturbance within 0.90 s | [Both models took 0.926 s](lantern-65-studio/README.md#3-compare-two-simulations). | Report the 26 ms miss to controls. Include the speed samples at 5.025 s and 5.026 s. |

A tighter deadline only changes the score. [Moving the controller](lantern-65-studio/README.md#4-rebuild-the-experiment-on-a-design-change) changes the assembly. Recheck clearance, mass properties and channel locations before rerunning the flight tests.

Close each request against its original limits or identify the remaining blocker and owner. Return the decision, affected items, evidence and open tests to the team's change process. Keep quote requests local until authorized. Obtain separate approval for purchases and release changes. Safety-critical or regulated work also needs the applicable risk controls, verification records and independent approvals.
