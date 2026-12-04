# Design a product around a real board

Keep editable mechanical inputs under `design/` and the selected electronics revision under `design/boards/`. Keep candidate runs outside the recipe. Set up the [CAD runtime](assembly-designs.md). Respect the requested editor and the native project already present. A purchased module can enter the fit check directly with its supplier model and drawing revision.

## 1. Start with the physical interfaces

Record units, axes, origins, mounting pattern, allowable envelope and acceptance limits before drawing. Check supplier drawings for actual hole, boss, shaft, connector and cable dimensions. Cite the exact part number and drawing revision. Use measured or explicitly provisional envelopes where drawings are incomplete.

Author the geometry in the project. Export inspectable stages as named solid STEP files under `features/` in the build output. For example, show a single mounting seat, its repeated pattern, the connected support, then the finished shell. Derive stages from the same parameters as the final print. Check enough off-axis features to catch mirrored or rotated parts. Use a full [swept envelope](fit.md) wherever motion matters.

## 2. Create and route the board

For a complete example, [build a new two-layer board](new-board/README.md) from a short parts list and explicit connections. Inspect the editable project at each step. Use your own constraints and topology for the actual product.

Start with the electrical brief, power budget, mechanical outline and connector access. Choose actual packages. Record manufacturer sources for pin functions, supply limits, decoupling, exposed pads, orientation and land patterns. Keep a short explanation of what each part does.

When the brief starts from an empty folder, author the project there. Save the script or editor steps that created it. Establish the board origin, sketch the closed outline and place mounting and keepout features from the same datums as the housing. Lay out the power path, place constrained parts and group bypass components with the pins they serve. Check the footprint pin numbers and rotations before routing. Use project-local symbols and models for custom parts.

Reopen generated files in the native editor. Compare the exported netlist to an independent pin table and the placed footprints to the schematic. If a native operation needs the user, name the exact step and resume from the saved result.

### Altium Designer

Follow the [Altium workflow](altium.md) for a new or existing Designer project. Use live schematic tools when available. Synchronize the PCB, review and route it in Designer, verify the saved revision and capture the exports for the installed variant. Continue at step 3.

### KiCad

Create an editable KiCad project. Follow the [circuit authoring guide](circuit-authoring.md) to place and wire symbols, inspect actual pin membership and route a signal on a working copy. Save the schematic, the placed board with its real open connections, the first routing candidate and the revision selected for fabrication. Use the native editor or a compatible routing tool for the rest of the board. Save router inputs and results separately. When demonstrating a fresh solve, run it and show the checks on its own output.

Refill zones and run [native ERC and DRC with schematic parity](board-design.md). Investigate clearance, missing connections and substitutions even if the viewer looks correct. Verify that the placement origin, board thickness, package heights, cutouts and mounting holes match the mechanical design. Export the populated STEP, fabrication layers, drill data, BOM and placements from the same revision.

## 3. Find the first failed interface

Place the populated board on the intended datums in the mechanical model. Preserve the transform. Run [assembly-fit](fit.md) on exported geometry, show the actual interference solids and identify the affected components. If the board misses its clearance, revise a feature and remeasure with the original limit. Keep the before and after reports. Add the accepted check to `inspection.fits` so the next build has to pass it too.

## 4. Deliver and source

Build the [assembly](assembly-designs.md). Inspect the assembled, exploded, isolated and underside views. Open the individual print meshes and cross-check orientation and feature dimensions. Include the editable board, native reports, model coverage and any local dependencies. Keep a populated board as one installed item. Use the [procurement guide](procurement.md) to break it down by reference designator, role, manufacturer part number, supplier code and location.

Pick a critical component and follow it from a schematic pin through a real trace, footprint, placement row and supplier order line. Verify available stock, minimums, pack sizes and substitutions against current supplier records when requested. Keep dates and URLs. Leave unknown entries open. Check a quoted stack and lot against the exact files, including whether shipping, tax, assembly and parts are covered. Prepare the draft locally. Ask before uploading files or contacting a shop and obtain separate approval before purchase.

## 5. Prove the handoff

Rebuild the delivery in a fresh directory and inspect its comparison report. The mechanical rebuild regenerates the assembly, checks declared interfaces and rebuilds the workbook. It preserves the native board project and manufacturing files. Repeat electrical and layout verification in the original editor. Document the selected router result and any manual operations.

Close with the next test that could invalidate the design. Examples include checking a printed mating coupon, weighing the fitted assembly, testing power rails on a current-limited supply, and reading a sensor identifier before connecting loads. Separate planned work from measured results.
