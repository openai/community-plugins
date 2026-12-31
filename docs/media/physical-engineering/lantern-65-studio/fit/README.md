# Which board clears the Lantern 65 Studio frame?

Four screws line up on all three boards. Would you keep the extra routing area of the square board? Measure the solids in their installed positions before choosing.

[Download the four STEP solids](outlines.zip) and [save the runner](run.py) in the same folder. If you have the repository, both files are already here. The archive holds the released frame and three bare laminates from the December 7 Studio fit study. Only the **release** outline belongs to the final controller. The square and rounded options explore added laminate without rerouting the board.

| Square edge | Rounded edge |
| --- | --- |
| [![One red overlap in section where the square edge cuts a rib](../../../../../plugins/physical-engineering/assets/lantern-clash.jpg)](../../../../../plugins/physical-engineering/assets/lantern-clash.jpg) | [![The rounded board clears the rib](../../../../../plugins/physical-engineering/assets/lantern-radius.jpg)](../../../../../plugins/physical-engineering/assets/lantern-radius.jpg) |

Look for the red wedge. The section shows one rib. The three-dimensional check below counts intersections across the entire frame.

## Run the comparison

Prepare the plugin’s [CAD runtime](../../../../../plugins/physical-engineering/references/assembly-designs.md#prepare-the-runtime-once). Set `PE_PLUGIN` to the [installed Physical Engineering directory](../../../../../plugins/physical-engineering/references/compatibility.md#install-from-the-command-line). From the folder containing `run.py`, choose a new output location.

```sh
export PE_RUNTIME="${PE_RUNTIME:-$HOME/.cache/physical-engineering/runtime}"
export PE_PYTHON="$PE_RUNTIME/bin/python"
"$PE_PYTHON" -B run.py --plugin "$PE_PLUGIN" --out "$PWD/studio-fit"
```

The script verifies the archive, unpacks just the four solids and calls [`assembly-fit`](../../../../../plugins/physical-engineering/references/fit.md) three times. A completed comparison keeps both passes and failures. Read `studio-fit/summary.json` for the actual decisions. Each option has a `fit.step` for inspection and a `fit.json` with the closest points, input hashes and measurements.

| Laminate | Minimum 3D gap | Overlap | At 0.500 mm |
| --- | ---: | ---: | --- |
| 30 mm square body with ears | 0 mm | 1.06546 mm³ across eight regions | Fail |
| Same stock with R14.5 corners | 0.55836 mm | None | Pass |
| Released outline | 1.60000 mm | None | Pass |

Open `studio-fit/square/interference.step` to see all eight clashes at the ribs. The rounded option passes by only 0.058 mm. Its nearest point lies outside the mid-thickness section, so measure the full solids.

## Change the requirement

Ask Codex to compare the same three options at **0.600 mm**. Which board changes status without any change in geometry? Reuse the saved measurements first. Then check that decision with a fresh run.

```sh
"$PE_PYTHON" -B run.py --plugin "$PE_PLUGIN" --min-mm 0.60 --out "$PWD/studio-fit-060"
```

The rounded option now fails. Compare the `inputs` hashes between both sets of reports. They should be identical.

## What stays fixed

The board underside is at the origin. Right is +X, nose is +Y and up is +Z. All dimensions are in millimeters. Apply no extra transform. The 0.800 mm laminates retain the same 67 via bores and four 3 mm mounting holes, with centers at (±18.384776, 0) and (0, ±18.384776).

This exercise checks laminate against frame only. The 1.600 mm gap does not describe the entire assembly. Components, the deck, flexible wiring, fabrication tolerances and motion need their own checks. Changing the outline also requires electrical review before reuse.

**Next, [hand the outline to electrical](../README.md#hand-the-result-to-electrical).** Carry forward the Rev A outline, the four hole locations and the reported minimum gap. Find U2 and M4 on the populated board.
