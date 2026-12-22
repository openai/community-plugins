# Repeat the STEP exchange checks

These examples use exports from independent projects. They test what happens after a file leaves its editor. The placements below deliberately exercise the clearance checker. They have no design significance for the source projects.

Prepare the [CAD runtime](assembly-designs.md#prepare-the-runtime-once) and use a new workspace. Download the raw STEP from each linked revision you want to try. The plugin does not fetch these files.

## Fit a FreeCAD switch or an Onshape spacer

The [FreeCAD library switch](https://github.com/FreeCAD/FreeCAD-library/blob/abe9eaf5243196137c68b25dda740b30dae6a423/Electronics%20Parts/Buttons/SMD/sw_smd_6.0x3.8.step) and [Rhoban spacer](https://github.com/Rhoban/microban/blob/d0a128d180ecfce69eaaf31b295a0fce31280bfd/cad/step/spacer.step) identify FreeCAD and Onshape respectively in their STEP headers. Keep the original filenames. Make a flat cover with its lower face at Z = 3.25 mm.

```sh
"$PE_RUNTIME/bin/python" - <<'PY'
import build123d as bd
bd.export_step(bd.Pos(0, 0, 3.75) * bd.Box(20, 18, 1), "cover.step")
PY
pe="$PE_PLUGIN/scripts/engineering.py"
```

Inspect the bodies and place the part below the cover.

```sh
python3 "$pe" inspect-step sw_smd_6.0x3.8.step
python3 "$pe" assembly-fit cover.step sw_smd_6.0x3.8.step switch-a \
  --rotate-deg 0 0 90 --translate-mm 2 1 0 --min-mm 0.5
```

```sh
python3 "$pe" inspect-step spacer.step
python3 "$pe" assembly-fit cover.step spacer.step spacer-a \
  --translate-mm 0 12.35 -1.30 --min-mm 0.5
```

Repeat in fresh output directories, changing only the last translation coordinate. Both models start with a **0.75 mm** gap. Raising either one by 0.50 mm violates the clearance without producing a collision. Raising it another 0.35 mm produces an interference solid.

| Case | Switch Z (mm) | Spacer Z (mm) | Measured outcome |
| --- | ---: | ---: | --- |
| A | 0 | −1.30 | 0.75 mm, pass |
| B | 0.50 | −0.80 | 0.25 mm, fail |
| C | 0.85 | −0.45 | Overlap, fail. Reopened intersection volumes were 0.2710 mm³ for the switch and 4.4836 mm³ for the spacer. |

Read `fit.json` and open `fit.step`. Cases B and C return exit code 2. Only C produces `interference.step`.

## Detect surfaces in a board export

The public LimeSDR Mini Altium project includes [revision 2v0](https://github.com/myriadrf/LimeSDR-Mini-v2/blob/c90822b5d363bb6b4887dfb674109c91ac1bf882/hardware/2v0/Project%20Outputs%20for%20LimeSDR_Mini_2v0/LimeSDR_Mini_2v0_Rounded.step) and [revision 2v3](https://github.com/myriadrf/LimeSDR-Mini-v2/blob/c90822b5d363bb6b4887dfb674109c91ac1bf882/hardware/2v3/Project%20Outputs%20for%20LimeSDR-Mini_2v3/LimeSDR-Mini_2v3_Rounded.step) board exports. Inspect either file with `inspect-step`. Both contain surfaces outside closed solids. The inventory locates a separate surface under IC8 in 2v0. In 2v3 it finds 4,002 loose shells in a compound with 911 solids. The fit command refuses both files and explains which geometry needs review.

This matters even for a distance check. In a test pose with the second board translated up 0.50 mm, the nearest solid was **3.52 mm** from the cover. The full imported shape came within **0.25 mm**. Skipping the surfaces would pass a 0.5 mm requirement. The surface distance alone cannot establish interference volume.

To repeat that refusal, keep `pe` set as above. The first command creates the test cover. Expect exit 2 from inspection and exit 1 from the fit command. Run each separately if your shell stops on error. Inspect the reported issue before deciding what the surfaces represent.

```sh
"$PE_RUNTIME/bin/python" - <<'PY'
import build123d as bd
bd.export_step(bd.Pos(32, 16, 7.61761949) * bd.Box(110, 40, 1), "board-cover.step")
PY
python3 "$pe" inspect-step LimeSDR-Mini_2v3_Rounded.step
python3 "$pe" assembly-fit board-cover.step LimeSDR-Mini_2v3_Rounded.step board-check \
  --translate-mm 0 0 0.50 --min-mm 0.5
```

Go back to the native project. Export the required physical bodies as solids. Document any intentionally excluded annotations. Where a package model is missing, use a drawing-backed envelope with its uncertainty or leave the requirement open. Keep the original and the revised export.

These tests used published files. The [2v0 Output Job](https://github.com/myriadrf/LimeSDR-Mini-v2/blob/c90822b5d363bb6b4887dfb674109c91ac1bf882/hardware/2v0/OutputJobs/08_ExportStep3D.OutJob) and [2v3 Output Job](https://github.com/myriadrf/LimeSDR-Mini-v2/blob/c90822b5d363bb6b4887dfb674109c91ac1bf882/hardware/2v3/OutputJobs/08_ExportStep3D.OutJob) identify the source projects. Native editing and electrical checks require separate testing.

## Identify the exact files

Compare `shasum -a 256 FILE` to these source digests. The examples remain optional so normal builds and tests can run without downloading third-party models.

```text
abc2bab2542d1634e247d273105ab5ec96eb17252eca0861f9973da1eacf001d  sw_smd_6.0x3.8.step
ca63654ec6083a95a98a79ff05cffe4ed4057bf845655d27ffa93d5c1d48c645  spacer.step
fb0e344e28067981dc9984c52da783c06e9c0d1b312a5f4dc32ad904f687ebf3  LimeSDR_Mini_2v0_Rounded.step
af362f3cf36a842416380df444cef33231ca581a88c59c7b6ac91d9c0eb4de4c  LimeSDR-Mini_2v3_Rounded.step
```
