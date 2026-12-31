# Custom mechanical parts

Use `mechanical-part` to design one solid and check its exported STEP and
STL against saved requirements. You can check bounds, position, vertical
through bores, box keepouts, volume and estimated mass.

## Start from your brief

Prepare the [CAD runtime](assembly-designs.md#prepare-the-runtime-once). Keep `PE_PLUGIN` and `PE_RUNTIME` set in the same shell. Use a new working folder. Bare `init` selects `mechanical-part` and gives you an editable sensor plate to try.

```sh
export PE_STUDY="$PWD/plate-study"
pe() { "$PE_RUNTIME/bin/python" "$PE_PLUGIN/scripts/engineering.py" "$@"; }
pe init "$PE_STUDY"
pe build "$PE_STUDY"
pe verify "$PE_STUDY"
pe resume "$PE_STUDY"
```

To continue the plate exercise, [change the mounting pitch](#requirement-changes-and-handoff).
For your own part, prepare a requirements file using the contract below.
Initialize a separate study with the same `pe` command.

```sh
pe init "$PWD/my-part" --requirements /absolute/path/to/requirements.json
```

The default source is the [sensor plate starter](../fixtures/sensor-plate/model.py).
It uses the dimensions check for a rounded plate and subtracts declared bores.
For a spacer, bracket or other geometry, author a replacement `src/model.py`
using Text-to-CAD/build123d. Model any cutouts explicitly. The checker measures
keepout interference and volume on the exported geometry.

Review supplied source before executing it. Before building, save the brief
and unresolved requirements in `src/brief.md` so they travel with the source.
Run `pe build "$PWD/my-part"`, inspect the exported CAD, then run
`pe verify "$PWD/my-part"`. Strength and minimum wall thickness need separate
evidence even if the bounding dimensions pass.

## Requirements contract

Use the [complete sensor plate requirements](../fixtures/sensor-plate/requirements.json)
as a runnable starting point. The schema rejects unknown fields, unsupported
checks, duplicate identifiers, nonfinite values and invalid tolerances.

| Field | Meaning |
| --- | --- |
| `schema_version` | Integer `1` |
| `profile_id` | `mechanical-part-v1` |
| `units` | `mm` |
| `part_name` | Lowercase letter followed by up to 47 lowercase letters, digits, `_` or `-`. Also used as the solid label and export basename. |
| `envelope_max_mm` | Three positive maximum axis-aligned extents in X/Y/Z. Position is checked separately. |
| `density_g_per_cm3` | Positive uniform solid-material density used for the mass estimate |
| `mass_max_g` | Positive maximum solid-material mass |
| `checks` | One to 100 named checks including exactly one `dimensions` check |

Each check has a unique `id` following the `part_name` naming rules and a `type`. IDs `part_solid`, `envelope`,
`mass` and `hole_feature_count` are reserved. Omit `revision` in authored
briefs. The workflow assigns it.

| Type | Required fields | Actual measurement |
| --- | --- | --- |
| `dimensions` | `size_mm: [x,y,z]`, `center_mm: [x,y,z]`, `tolerance_mm` | World-space BRep bounds and their center. |
| `through_holes` | `centers_xy_mm: [[x,y],…]`, `diameter_mm`, `z_span_mm: [bottom,top]`, `tolerance_mm` | Complete inward cylindrical bores along Z spanning the full declared part height, with the declared location and diameter. |
| `keepout` | `size_mm`, `center_mm`, `max_overlap_mm3` | BRep intersection volume with the declared box. |
| `volume` | `min_mm3`, `max_mm3` | Solid BRep volume within a positive ordered range. |

Each tolerance must be positive and at most 0.5 mm. The dimensions tolerance
must also be less than half the smallest specified extent. A bore tolerance
must be less than half both its diameter and its span. Keepout allowance is
between 0 and 0.001 mm³ for numerical noise. Check that the required dimensions
fit within the envelope.

Each hole group accepts 1–100 centers. Every pair of centers, including pairs
in different groups, must be farther apart than the sum of their tolerances.
Each declared bore spans the full Z extent. When declaring holes, account for every
recognized bore. Angled, counterbored, threaded, partial
or blind holes need another measurement method. Do not describe them as verified
through bores. When no bore check is declared, hole geometry is not accepted by
an interface check.

The checker also requires one valid positive-volume solid, checks mass and
envelope, and compares the actual STL topology, bounds, volume and surface
against STEP. Individual STEP must match assembly STEP. Mesh tolerance is 0.02 mm
and the mesh-volume relative tolerance is 0.005. Surface samples are checked in
both directions. Reference sampling adds its recorded tessellation deflection
to the distance allowance. Whole mesh triangles are also checked against empty
complete bore interiors. Bounded sampling is not exact shape equivalence, and
these numerical comparisons do not establish fabrication tolerances.

## Source and export contract

The editable study contains `src/design.json`, `model.py` and `exports.py`.
`build` refreshes `design.json` from the active requirements, then snapshots and
executes the source. `verify` checks the selected geometry against the active
requirements without rebuilding it.

The [model starter](../fixtures/sensor-plate/model.py) exposes `design()` and a
Text-to-CAD `@model` function `component()`. Preserve these names when using the
included [export script](../fixtures/sensor-plate/exports.py). The part must be
one solid labeled with `part_name`. The checker accumulates nested assembly placements.
`cad run model.py OUTPUT_DIRECTORY` creates the document and optional UUID map
`documents.json`. The export contract for `cad run exports.py OUTPUT_DIRECTORY` requires three files.

- `assembly.step`, containing the single named part.
- `<part_name>.step`, the same measured geometry.
- `<part_name>.stl`, exported at the declared mesh precision.

Model source is executable Python. The plugin checks the exported artifacts
independently. A new built-in check type requires a tested verifier change.
Keep additional project analysis with its own inputs and results.

## Requirement changes and handoff

Return to the sensor plate in `$PE_STUDY`. Move the four mount centers from
X = ±30 to X = ±32 mm while keeping the Y pitch and plate size fixed.

```sh
"$PE_RUNTIME/bin/python" - "$PE_PLUGIN/fixtures/sensor-plate/requirements.json" <<'PY'
import json, sys
from pathlib import Path
requirements = json.loads(Path(sys.argv[1]).read_text())
mounts = next(c for c in requirements["checks"] if c["id"] == "mounts")
mounts["centers_xy_mm"] = [[-32 if x < 0 else 32, y] for x, y in mounts["centers_xy_mm"]]
with open("revised-requirements.json", "x") as out:
    json.dump(requirements, out, indent=2)
PY
pe change "$PE_STUDY" --requirements "$PWD/revised-requirements.json" \
  --reason "Move the mount pitch from 60 to 64 mm"
pe verify "$PE_STUDY"
```

The last command should fail with exit code 2. In the reported run's
`checks.json`, `overall_size` still passes but `mounts` fails.
Keep the failed run, then build the revised plate and reproduce its handoff.

```sh
pe build "$PE_STUDY"
pe verify "$PE_STUDY"
pe handoff "$PE_STUDY"
sh "$PE_STUDY/handoff/reproduce.sh" "$PWD/rebuilt-plate"
```

In `plate-study/handoff/checks.json`, look for four measured 3.2 mm bores
at X = ±32 mm and Y = ±15 mm. The starter reads the revised dimensions
and bore pattern directly. A custom model may need a source edit.

The handoff includes editable source, requirements, STEP/STL, the report,
a one-part BOM, pinned dependencies and the reproduction tools. Read
`rebuilt-plate/reproduction.json` and `rebuilt-plate/geometry-comparison.json`.
The comparison checks the named STEP solids in world coordinates, allowing
at most 0.001 mm³ of symmetric difference and 0.00001 mm of bounds drift.
That can catch shape changes even when overall volume and size agree.
Manufacturing, load and installation checks remain separate.
