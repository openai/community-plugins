# Rebuild the Port Shift reference

[Port Shift](../../../plugins/siemens-nx/examples/port-shift/) uses seven original, synthetic STEP files. The example is self-contained. Rebuilding the solids and measuring them again requires the [Physical Engineering test runtime](../../physical-engineering/README.md). No Siemens installation or production CAD is used in this check.

From the repository root, set `PE_RUNTIME` to that prepared environment and run the master suite.

```sh
NX_EXAMPLE_PE_RUNTIME="$PE_RUNTIME" npm run test:siemens-nx
```

The portable checks always verify the input digests, panel volume and six expected decisions. With the runtime set, the suite also rebuilds in a temporary directory, checks the bore positions and depths, and measures all six pairs of **shipped** solids with Physical Engineering. It reopens the fitted assemblies and the interference solid, traces a board change to a downstream review, and verifies that replacing the board or changing the clearance requirement invalidates the recorded result.

For a retained build, use a new or empty output directory.

```sh
output=$(mktemp -d)
"$PE_RUNTIME/bin/python" -E -s -B tests/siemens-nx/geometry/generate.py "$output"
reference=plugins/siemens-nx/examples/port-shift
diff -ru "$reference/step" "$output/step"
diff -u "$reference/cases.json" "$output/cases.json"
```

The generator fixes the STEP header date and orders the presentation records by representation context. A different exporter or kernel can change the bytes. Review any differences against the part dimensions, occurrence names, volumes and measurements before replacing a reference. The provenance in `cases.json` identifies the versions and checker used for that snapshot.

## Reading a failed pair

Board B moves J1 and its eight pads 2 mm to the right of their positions on Board A. All five cases after the baseline use the **identical Board B STEP file**. The 13 × 8 mm cutout moves from X = 0 to +0.50 mm for contact, +1.00 mm at the clearance limit, and +2.00 mm for the centered design. The wider control uses a 16 × 8 mm cutout at X = 0.

The nominal signed margin along X is `(opening width − 10) / 2 − |J1 X − opening X|`. A negative margin gives the penetration depth for this rectangular section. In the shifted case the shared solid spans X 6.5 to 7, Y 0 to 2 and Z −2 to 2 mm, giving 4 mm³. The contact case also measures zero separation, but has zero shared volume. Both fail the 0.5 mm minimum.

With the standalone OCP interpreter configured, the [panel check](measure_panels.py) builds the drawing from slabs and cylinders, then subtracts each shipped panel from its expected shape and vice versa. Both residuals must be empty. The test also compares each panel to Panel A. A +1 mm shift removes 16 mm³ on the right and adds 16 mm³ on the left. A +2 mm shift doubles both quantities. Neither shift can be made by cutting an existing panel alone. The wide control removes two 24 mm³ strips and adds no material. Changing the opening width requires a separate design decision.

This comparison exercises one CAD kernel and a separate analytic calculation. It leaves NX translation, manufacturing tolerances, insertion paths and physical fit unverified.
