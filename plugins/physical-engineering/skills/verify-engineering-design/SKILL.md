---
name: verify-engineering-design
description: Check CAD fit, KiCad and Altium Designer exports, BOM evidence and simulation results. Trace the impact of revisions and independently verify requirements and rebuilds.
---

# Verify an engineering design

Identify the requirement, revision, configuration and source files before judging a result. Set `PE_PLUGIN` to the installed root, two directories above this skill directory. Use the [tool exchange guide](../../references/tool-exchange.md) to distinguish native operations, measurements on exports and supplied reports. Choose only the checks that apply.

For the [Lantern 65 Studio example](../../references/lantern-65-studio/README.md), the installed placement table and motion data support an offline review. Distinguish rescoring those samples from running a new flight.

## Existing projects and exports

- **Two solids.** Prepare the [CAD runtime](../../references/assembly-designs.md#prepare-the-runtime-once). Run `python3 "$PE_PLUGIN/scripts/engineering.py" inspect-step FILE` on each export. Check units, axes, datums, missing bodies and unsupported geometry, then use [assembly-fit](../../references/fit.md). Compare the measured minimum to the requirement even when intersection volume is zero. Inspect the nearest pair and retain failed poses and interference solids. Include required travel, play and tolerance extremes. Identify anything missing from the exported geometry.
- **Electronics.** For KiCad, run [native checks](../../references/board-design.md) on the saved project. Inspect parity, exclusions, routing, fills, placement origin, package coverage and stack. For a different editor, preserve its source revision and reports. State which checks need to run there. Inspect one connection against an independent pin assignment when tracing a part.
- **Altium Designer.** Follow [Designer checks](../../references/altium.md). Compare compiled pins with an independent baseline and inspect the native ERC, synchronization and DRC reports. Use the [release checks](../../references/altium-release.md) to compare independent schematic and PCB pins, check report summaries and recheck the snapshot against the saved project. Separate live results from file comparisons.
- **Simulation.** Follow the [analysis workflow](../../references/simulation.md). Check the solver's loaded properties against the design. Run a known case and a deliberate fault. Recompute the decision from raw evidence and identify which results came from native execution, playback or supplied reports.
- **External reports.** When records exist, run `python3 "$PE_PLUGIN/scripts/exchange.py" check PROJECT`. Review the named inputs, assumptions and configuration. A match covers the recorded bytes only. Recheck the current upstream revision separately. Inspect scripts before running them. Repeat the analysis with the specified runtime when possible. Report supplied results, independent reruns and missing evidence separately.
- **Purchasing.** [Reconcile](../../references/procurement.md) the variant, fitted references, exclusions, placements, manufacturer codes, lot sizes and supplier terms. Check the mapping back to internal item revisions. Confirm price dates and which files a quote covers.

## Recheck a delivery

For a [multi-part handoff](../../references/assembly-designs.md), use its actual location and a new rebuild directory. Read externally supplied shell, Python and project dependencies before executing them. Hashes detect changed files and cannot authenticate the author.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-verify delivery-a
sh delivery-a/rebuild.sh rebuilt-a
```

Inspect the measured interfaces, inventory, workbook, links and comparison. The mechanical rebuild preserves native board files and attached reports. List external checks separately. If a required check failed or could not run, keep that requirement open or failed even if the assembly command passed.

For a study, resume first. Confirm the selected geometry and active requirements in `study.json`. Verify an existing revision against changed requirements before rebuilding.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" resume my-part
python3 "$PE_PLUGIN/scripts/engineering.py" verify my-part
```

Use the installed checker independently of the model. For a [single solid](../../references/custom-part.md), check declared bounds, placement, bores, volume, density-based mass, keepouts and STEP/STL agreement as applicable. The [tray example](../../references/drone-brief.md) has separate assembly and insertion checks. Keep each study's frozen checker and limits intact.

## Return the decision

Match the measurement to the requirement. The closest three-dimensional pair can differ from a specified axial gap. Check installed pose, tolerance extremes and access through the motion. For changed inputs, use the [impact check](../../references/tool-exchange.md#trace-a-change-through-the-project) to follow recorded dependencies even if exports have yet to be regenerated. Explain which results need rerunning, which need only a new comparison and what evidence justifies reuse. [Return open decisions](../../references/handoffs.md) to the owner.

For each requirement show the limit, measured result and units, pass/fail/unknown, and a path to the evidence. Name the affected revision and smallest next test. Preserve genuine failures and flag missing models, stale inputs, unsupported features or incomplete checks. Inspect any presented CAD view and drawing for legibility. State what still needs physical or regulatory verification.
