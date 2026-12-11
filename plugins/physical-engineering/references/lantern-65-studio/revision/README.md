# Lantern 65 · The front-left guard

**Leave at least 0.80 mm at the blade tips after allowances. Keep the board and motors fixed.**

Codex widened all four guards. The blades cleared, but the front-left guard clipped a power lead.

| Wider guard | Lower bend |
| --- | --- |
| ![The power lead runs against the edge of the guard window](../../../assets/lantern-bend.png) | ![The wire bends lower with both ends fixed](../../../assets/lantern-rerouted.png) |
| ![Orange marks the intersection of lead and guard](../../../assets/lantern-lead-clash.png) | ![The same section with an open gap](../../../assets/lantern-lead-clear.png) |

The orange sliver marks the overlap. Without another prompt, Codex lowered one bend **0.52 mm** and kept both ends fixed.

| Assembly | Blade clearance | Power lead to frame |
| --- | ---: | ---: |
| Starting design | **0.68 mm** | 0.009 mm gap |
| Guard radius +0.25 mm | 0.93 mm | **0.002505 mm³ overlap** |
| Lead bend lowered | 0.93 mm | 0.225 mm gap |

An [independent STEP check](verification.json) found **zero overlaps across 720 solids** on the final export. The populated board kept **0.712 mm** of clearance after allowances through both edits. The closest point on the lead moved outside the section shown.

## Try it in Codex

[Install the plugin](../../../README.md#install) and start in an empty folder.

```text
Use $engineer-subsystem for the Lantern 65 guard challenge.
Measure the starting design, revise it until both checks pass
and show what changed. Keep the failed exports.
```

The [exercise](brief.md) isolates the guard and lead. In a [recorded run](attempts.json) with the [original checker](https://github.com/openai/community-plugins/blob/16e2b1f3a77e5fab8a21dfbdb104271570237122/plugins/physical-engineering/references/lantern-65-studio/revision/check.py), Codex widened the guard by **0.20 mm** and lowered the bend **0.42 mm**. Both checks passed on the third attempt.

## What still needs testing

The [recorded flights](../../simulation.md#flight-test-in-isaac-sim-on-brev) used the released Studio design. This trial started at checkpoint 11. Update mass and inertia before rerunning the flight tests. The [0.90 s recovery target](../README.md#3-compare-two-simulations) remains open.
