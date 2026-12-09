# Take a hardware design through review

Use as much of this workflow as the decision needs. A supplier substitution might need a drawing comparison and one measurement. A new instrument might need mechanical design, a board, firmware timing, thermal analysis, a build plan and bench data. Keep the decision traceable to the same revision across those tools.

The [Lantern 65 Studio walkthrough](lantern-65-studio/README.md) follows one controller from a rib collision through the parts list and into a flight comparison.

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

On [Pip](pip/README.md), KiCad defines the controller holes and the solder pads on both boards. CAD defines the frame, mounts and wire paths. Export each populated board and record its installed rotation and translation. That lets you try a different mount without redrawing the board.

When work splits across owners, [issue the same interface revision](handoffs.md) with the decision, limits and evidence owed. On receipt, check the returned revision against the current one. Resolve conflicts before integrating the changes.

## 3. Author or revise the design

- **Mechanical.** Start with a [parametric part](custom-part.md), a [new assembly](new-assembly.md) or [supplied solids](imported-assembly.md). Separate purchased geometry from features you control. Preserve material, process and tolerance notes alongside neutral exports.
- **Electronics.** Place constrained connectors and mounting features first. Check pin assignments against part data. In KiCad, use the [circuit commands](circuit-authoring.md) for supported edits and the editor for remaining work. Save filled copper, run [electrical and layout checks](board-design.md), inspect excluded rules and export one matching set of board, placement and fabrication files. For [Altium Designer](altium.md), keep the saved project and variant, compare compiled pins, synchronize the PCB, route on a copy and review native reports. Preserve the original exports in a snapshot before [rebuilding the workbook](procurement.md).
- **Integration.** Confirm the installed pose against at least one known dimension and an asymmetric feature. Compare the populated model with the fitted parts list. Account for cables, overhangs and missing bodies. Make the edit in the source tool and export a new revision.

## 4. Test the decision

**Measure the right quantity.** The [fit command](fit.md) measures the shortest distance between solids. For travel, check the space occupied through the motion. Separate intended contacts from required gaps. For a directional dimension, measure along the specified axis. Report nominal dimensions, variation and remaining margin separately.

**Keep the failure.** A stopped propeller can miss an obstruction that it hits a few degrees later. Save both poses and the intersecting solid. Check the revised design over the full motion, including the play you allowed.

**Check the analysis.** [Run or review a simulation](simulation.md) when behavior under load or over time matters. Return the result to the affected part, signal or operating condition. After a revision, [trace downstream effects](tool-exchange.md#trace-a-change-through-the-project) and repeat affected checks.

**Test the built unit.** Record the as-built revision, serial or lot, setup, instrument, conditions, readings and uncertainty. A CAD or solver result can inform a prototype decision. To establish performance, test the requirement under its stated conditions. If the bench disagrees with the model, return both results to the analyst with the test setup. Preserve the original prediction, investigate the assumptions and recheck any calibration against a separate measurement.

## 5. Prepare the build and close the change

[Reconcile the BOM](procurement.md) with the selected PLM revision, fitted references and exclusions. Compare make quantities, buy quantities, supplier minimums and pack sizes. Review materials, tolerances, inspection features, drawings and fabrication outputs with the intended process in mind. Confirm quote scope, date and availability.

For an assembly, [rebuild the handoff](assembly-designs.md) in a fresh directory. Report which checks repeated, which evidence came from other tools and which decisions remain open. Keep private design files separate from what a supplier needs.

For Pip, the decision is whether to keep the recessed mount for a prototype.

| Requirement | Evidence | Decision |
| --- | --- | --- |
| Keep the original board and motor spacing | The first position puts the board in the blade path. The same STEP moves back 10 mm. | Keep the board and revise the mount. |
| Leave 0.50 mm beyond the allowed propeller motion | All four modeled sweeps clear. The tightest gap is 0.95 mm at the guards. | Use the recessed position for a fit prototype. |
| Maintain clearance under load | Blade flex, build variation and cable routing still need measurements. | Check a physical assembly before powered use. |

Close each request against its original limits or identify the remaining blocker and owner. Return the decision, affected items, evidence and open tests to the team's change process. Keep quote requests local until authorized. Obtain separate approval for purchases and release changes. Safety-critical or regulated work also needs the applicable risk controls, verification records and independent approvals.
