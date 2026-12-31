# Can we raise the sensor board by half a millimeter?

Suppose a supplier proposes a taller mounting stack for a plant monitor. The board
still clears the lid in the viewer. The recipe requires **at least 6.10 mm**
above the electronics. Can we accept the change?

Use this exercise to show how Codex checks a mechanical decision across
files from different tools. The bundled enclosure supplies both STEP files
so anyone can repeat it. The board is a mechanical envelope. No KiCad project,
supplier account or recording is needed.

## Run it in Codex

[Install Physical Engineering](../plugins/physical-engineering/README.md#install),
prepare its CAD runtime and open a new workspace. Give Codex these prompts in
order. Pause at each result.

**1. Establish the installed position**

```text
Use $engineer-subsystem. Copy the sensor-enclosure recipe into this workspace
and build a baseline. Open the exploded view. Show me the lid and the sensor
board, their STEP files and the clearance limits in the recipe.
Keep the baseline intact.
```

Point to the tallest package and the lid underside. The example model already
places both parts in the same coordinates. Applying the mounting height a
second time would invalidate the comparison.

**2. Test the supplier change**

```text
Use $verify-engineering-design. Measure the lid against the board STEP as
installed. Now test a proposed mounting stack that raises the whole board
0.50 mm along Z. Keep the same 6.10 mm minimum. Save both fits separately.
Show the closest points, the clearance margin and any overlap for each.
```

Read the values from the two `fit.json` reports. For the supplied geometry,
the tighter gap fails even though neither position produces a collision.

| Position | Measured gap | Margin above minimum | Decision |
| --- | ---: | ---: | --- |
| Installed | 6.20 mm | +0.10 mm | Meets the limit |
| Raised 0.50 mm | 5.70 mm | −0.40 mm | Reject the change |

The pairwise check tests the lower limit. The assembly recipe also checks
the 6.40 mm upper limit. Only the board moves in the proposed fit study.
A revised mount would also need fastener, tolerance and connector checks.

**3. Show what purchasing and the next engineer get**

```text
Use $prepare-engineering-handoff. Keep the original mount. Open bom.xlsx
and follow PC01 back to the board model. Identify the mounting hardware.
Rebuild the unchanged baseline from its delivered source into a fresh
directory. Show the comparison result. Leave the rejected fit report beside
the delivery and explain what still needs a physical test.
```

In the workbook, `PC01` identifies the modeled board and `BS01` calls for
four board screws. Neither row establishes supplier availability. Show
`manifest.json` in the rebuild and the failed fit beside it. A colleague can
now repeat the measurement and see why the proposed change was rejected.

## Rehearse from the command line

Set `PE_PLUGIN` to the installed plugin directory or the checkout's
`plugins/physical-engineering` directory. Export `PE_RUNTIME` as described
in the [assembly setup](../plugins/physical-engineering/references/assembly-designs.md#prepare-the-runtime-once).
Run this in a writable workspace. Each rehearsal gets a fresh directory.

```sh
demo=$(mktemp -d "$PWD/enclosure.XXXXXX")
pe() { python3 "$PE_PLUGIN/scripts/engineering.py" "$@"; }
pe assembly-init "$demo/recipe" --from sensor-enclosure
pe assembly-build "$demo/recipe" "$demo/baseline"
lid="$demo/baseline/components/lid.step"
board="$demo/baseline/components/sensor_board.step"
pe assembly-fit "$lid" "$board" "$demo/installed" --min-mm 6.1
```

The next command should exit **2** for a measured failure. An exit of **1**
indicates an incomplete check. Inspect the output before continuing.

```sh
pe assembly-fit "$lid" "$board" "$demo/raised" --translate-mm 0 0 0.5 --min-mm 6.1
```

Open `baseline/viewer.html` and select **Exploded**. Inspect the two
`fit.step` files in a CAD viewer. Then rebuild the accepted design.

```sh
sh "$demo/baseline/rebuild.sh" "$demo/rebuilt"
pe assembly-verify "$demo/rebuilt"
```

## Bring your own files

- **Already have a board and enclosure?** Start at the fit check. Export
  solid STEP from each editor. Confirm the variant, populated components,
  units and mounting datums. Save the transform and check both revisions
  against the same limit. See [independent STEP examples](../plugins/physical-engineering/references/step-examples.md).
- **Need the change to survive the next build?** The [handheld display example](../plugins/physical-engineering/references/imported-assembly.md)
  turns a supplier model into a repeated assembly check.
- **Need to revisit a solver report or purchasing decision?** The
  [tool exchange guide](../plugins/physical-engineering/references/tool-exchange.md)
  shows how to tie results to local files and detect changes. Revisit the
  analysis in its original tool and record the decision in your PLM system.

For a new circuit, [build the KiCad indicator](../plugins/physical-engineering/references/new-board/README.md).
For recorded examples, see the [media index](media/physical-engineering/README.md)
and [battery tray facilitator guide](physical-engineering-battery-tray-runbook.md).
