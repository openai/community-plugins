---
name: verify-engineering-design
description: Measure CAD and populated board fit, check native KiCad exports or Altium project snapshots and schematic pins, reconcile placements and purchases, and verify rebuilds.
---

# Verify an engineering design

For an Altium board alone, go directly to [Designer checks and snapshot verification](../../references/altium.md). Establish the authoritative project before comparing formats. The offline tools run without the mechanical runtime. Report live results separately from checks on supplied files.

## Multi-part assembly

Set `PE_PLUGIN` to the absolute installed root, two directories above this skill directory. Follow the [assembly guide](../../references/assembly-designs.md) for one-time runtime setup. From the workspace containing the delivery, use its actual directory name in place of `first-take`.

The rebuild executes the shell and Python code in the delivery. Review externally supplied code before running it. File hashes check consistency and do not establish trust.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-verify "$PWD/first-take"
sh "$PWD/first-take/rebuild.sh" "$PWD/rehearsal"
```

The first command checks the inventory, remeasures exported geometry, reopens the BOM and checks local delivery links. The second rebuilds the reviewed source in a fresh directory and compares the result. Report which interfaces the recipe actually checked and which still need testing.

For [installed fit](../../references/fit.md), retain the failed STEP pair, transform and overlap solids. A gap can still be too small after interference reaches zero. Recheck the original threshold. For moving parts, include the swept volume and specified play.

For KiCad, run the [native checks](../../references/board-design.md) on the saved revision. For Altium Designer, follow [the Altium checks](../../references/altium.md). Compare compiled pins to the independent reference, review native electrical and PCB reports, and run `altium.py verify` with the original project when available. Report unavailable checks as open. A consistent snapshot alone establishes no electrical result.

Inspect missing STEP models, origins, units, layer stack, exclusions and fabrication files. Reconcile fitted references with the [purchasing and placement records](../../references/procurement.md). The mechanical rebuild preserves board files. Repeat electrical and layout checks in the selected editor.

## Single part or two-part module

Set `PE_STUDY` to the study directory. Resume first and confirm the profile, selected geometry and active requirement revision.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" resume "$PE_STUDY"
python3 "$PE_PLUGIN/scripts/engineering.py" verify "$PE_STUDY"
```

The installed checker stays separate from editable model source. Keep its
hashes and acceptance limits. Measurements must come from actual exported
geometry, not source parameters, prose or a generated PASS label.

For `mechanical-part`, read the [measurement contract](../../references/custom-part.md).
Check the single solid's declared dimensions and placement, envelope, volume/mass,
requested Z-axis through bores and keepouts, and STEP/STL consistency. These
checks do not infer minimum wall thickness, strength or other undeclared features.

For `drone-module`, use the [example brief](../../references/drone-brief.md).
The specialized checker also measures assembly interfaces, battery clearance,
support, straight insertion with straps removed, interference and declared planar
walls. It reads the two parts in accumulated assembly coordinates.

Missing outputs, changed checkers, unresolved features, kernel errors or
incomplete measurements must remain failed/unknown. Report the source file and
applicable tolerance for each result. Required failed/unknown checks block a
passing handoff. A geometry pass does not resolve requirements outside the
profile's measurement scope.

Check a new requirement against the existing geometry before rebuilding when
assessing a change. Preserve the genuine result; an expected failure in a demo
must never be manufactured. Review CAD views and any drawing PDF for legibility
when presenting results; automated checks do not establish visual quality.

Return a concise measured pass/fail/unknown table, evidence paths and unresolved
requirements. Digital geometry checks do not qualify manufacture or hardware.
