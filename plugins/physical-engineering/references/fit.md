# Measure two STEP files in their installed positions

Start here if you already have two solid models. Export STEP from the tools that own the parts, such as a housing from FreeCAD or Onshape and a populated board from your PCB editor. You can measure these files directly with the [CAD runtime](assembly-designs.md#prepare-the-runtime-once). No assembly recipe is required.

## Inspect each export

Check both inputs. In this example `housing.step` contains the cover and any obstructions that must stay clear of the board. Exclude intentional contacts such as mounting seats from this pair and check their fit separately.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" inspect-step housing.step
python3 "$PE_PLUGIN/scripts/engineering.py" inspect-step populated.step
```

The JSON inventory names occurrences, counts solids and reports bounds in millimeters after applying their placements in the file. Exit 0 means the imported bodies passed the solid checks. Exit 2 lists unsuitable geometry under `issues`. Exit 1 indicates an incomplete inspection. Review any flagged bodies before measuring fit. If an export mixes solid parts with loose faces, edges or points, inspect those entities in the native editor. Restore missing physical geometry and record any intentional omissions before exporting again. A valid set of solids can still omit a connector or represent the wrong variant.

[Repeat the checks](step-examples.md) with public exports from FreeCAD, Onshape and two Altium project revisions.

## Align the parts

Confirm units in millimeters, match each export to a known drawing dimension and record the origins. Keep each candidate in a separate directory. The first file stays fixed. The second rotates about its file origin around fixed X, then Y, then Z, and finally translates in the fixed file's coordinates. All transforms default to identity.

For example, the board underside is at Z = 0 in its export. Its installed seat is at Z = 6 mm in the housing coordinates. X, Y and rotation already match. The required clearance is 0.5 mm. Use the actual datums from your design. Omit the translation if the component export is already placed.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-fit housing.step populated.step "$PWD/fit-01" \
  --translate-mm 0 0 6 --rotate-deg 0 0 0 --min-mm 0.5
```

The command measures private copies of both exports. Before it saves the result, it compares the original files with the copies it measured. If either differs, repeat the check on the intended pair of revisions.

## Read the result

The minimum clearance is inclusive. The checker allows up to `1e-9` mm of STEP rounding error when comparing a positive gap with the minimum. It reports the original measurement. Contact still fails a positive minimum, and solid overlap always fails.

Open **fit.step** to confirm placement. In **fit.json**, check the source hashes and pose. The reported clearance is the **shortest three-dimensional distance** across all solid pairs between the files. A sidewall may set that distance even if you were interested in height above a chip. For a directional requirement, measure the specified faces along the drawing axis and over the relevant area.

- For separated parts, `pairs[0]` identifies a limiting pair and `closest_mm` gives two points in installed coordinates. Parallel faces can have many equally close points.
- For overlap, read `intersections` and open **interference.step**. A body wholly inside another solid also has zero clearance. In that case the closest surface points alone can be misleading. The reported volume sums the individual pairs. Overlapping members within an input can cause double counting.
- For moving parts, check the whole path. [Pip’s front blade](pip/README.md#watch-the-front-left-blade) clears the board at one angle and clips it 18° later.

An accepted fit exits 0. A measured failure exits 2 and keeps its evidence. A refused or incomplete run exits 1. Treat missing evidence as unknown. Review the nearest pair even when there is no interference. For a local relief, change the authored feature, preserve the mating datums and re-export. Run the same check in a new directory. Inspect the resulting wall, fastener seats, connector access and print orientation.

## Check motion

For a wheel, impeller or dial, supply the moving STEP with the shaft on its local Z axis. Set `--sweep-radius-mm` from the drawing or measured extreme. The checker rejects material outside that radius, encloses the full turn in a solid cylinder spanning the exported Z range, and expands the radius by `--radial-play-mm` and each end by `--axial-play-mm`. It applies the installation pose to that envelope. Compare it against each fixed obstruction. Exclude the intentional shaft interface by supplying the appropriate fixed geometry.

This conservative envelope can fill real openings. It models specified travel only. Measure guard height, deflection, tolerance stack and operating behavior separately. Include the dimensions, axis and uncertainty behind each allowance.

## Keep the requirement in the handoff

Use the general `declared` inspector for custom fit requirements. The specialized `whoop-65` example rejects a nonempty `inspection.fits` list. Run additional checks for that example separately and keep their reports outside the verified handoff.

For two nodes already placed in the assembly, [declare a gap](assembly-designs.md#describe-what-to-measure) with lower and upper limits. For two files, add the following `fits` member inside `inspection`. Both paths are relative to the delivery. You can mix generated components, board exports under `boards/` and supplied STEP files under `source/design/inputs/`. See the [display and window example](imported-assembly.md). Each entry takes the same settings as the command, with underscores in the field names. Give each check a unique ID.

```json
{
  "fits": [
    {
      "id": "housing-to-populated-board",
      "fixed": "components/housing.step",
      "moving": "boards/control/export/board.step",
      "translate_mm": [0, 0, 6],
      "min_mm": 0.5
    }
  ]
}
```

Build, verification and reproduction now remeasure this pair. Any positive intersection fails, including when a zero minimum allows touching. Verify that the board export includes all installed packages, connector bodies and overhangs. Missing geometry cannot collide in this test.
