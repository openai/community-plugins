# Lantern 65 · Front-left guard

In a new Codex chat, ask `$engineer-subsystem` to run the Lantern 65 guard challenge.

Start with [design.json](design.json) in this folder. Work on a copy in the user's workspace. The two editable dimensions are the guard's inner radius (17–18 mm) and the height of one power lead bend (2–4 mm). The 0.95 mm wall, shaft location, lead ends and bend radii stay fixed.

Run the baseline first. Leave at least **0.80 mm** between the guard and the blade sweep after allowances. The guard must not intersect the lead. Choose your own edits, rebuild and repeat both checks after each change. Keep each attempt. Stop on a verified pass or report what prevents one.

With the [CAD runtime](../../assembly-designs.md#prepare-the-runtime-once) ready, run from the workspace. Choose a new output directory inside that workspace for each attempt. The checker rejects output links and paths that lead outside the workspace.

```sh
lab="$PE_PLUGIN/references/lantern-65-studio/revision"
cp -n "$lab/design.json" .  # first run only
"$PE_RUNTIME/bin/python" -I -B "$lab/check.py" design.json run-01
```

[check.py](check.py) exports three STEP solids and calls the plugin's [fit checker](../../fit.md) on both pairs. The sweep includes 0.27 mm of radial and axial play plus 0.20 mm for printing and 0.45 mm for motion radially. Read `summary.json`. Open `lead/fit.step` for context and `lead/interference.step` for the exact overlap if one exists. Exit 2 with a summary means a measured failure. An incomplete run gives no verdict.

Report the changed dimensions, gaps and any overlap volume. This exercise isolates the front-left guard and lead. The rest of the frame and the flight model are outside the check.
