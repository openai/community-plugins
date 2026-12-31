# The 2 mm shift

**Can we keep the panels we already cut?** The controller board outline and mounting holes have not changed. J1 moved 2 mm right. The board designer wants to keep the new layout. Manufacturing has two panel variants in stock. The interface requires **at least 0.50 mm clearance** in the installed position.

[![Board B overlaps the original opening by 4 mm³. Recentering gives 1.50 mm of clearance.](overview.svg)](index.html)

Start with this request in Codex.

> Use $use-nx to review the 2 mm shift. Hold Board B fixed. Can we use either panel in stock? Compare the smallest passing cutout shift with a centered opening for our next batch. Can we machine an existing panel A into that new shape? Show your evidence and stop before editing.

## Make the decision

1. **Check ownership.** If J1 is fixed by the mechanical interface and its move has not been accepted, return the proposal to the board owner. For this exercise assume the new location is approved. Freeze Board B, the installed pose, the exterior, both counterbored mounts and the asymmetric indexing hole.
2. **Find the conflict.** Open the [interactive review](index.html), select the failed revision and switch to **Front**. The 10 × 4 mm connector ends at X = 7 mm. Panel A ends its opening at X = 6.50 mm. The shared solid spans X = 6.5 to 7, Y = 0 to 2 and Z = −2 to 2 mm. That is **0.50 × 2 × 4 = 4 mm³** of interference.
3. **Keep the board fixed.** Try +0.50, +1 and +2 mm on the slider. The first only reaches contact. The second exactly meets the limit. Centering the opening restores 1.50 mm per side and leaves 2 mm vertically. The slider is an analytic preview. Switch cases to see the recorded STEP results.
4. **Separate stock from new production.** The centered panel has the same volume as panel A. It needs 32 mm³ removed at the right **and 32 mm³ added at the left**. Cutting alone cannot make it from panel A. Use the existing 16 mm variant unchanged if that width is acceptable. Widening a narrow panel requires a separate design and manufacturing review.
5. **For a new 13 mm opening**, propose changing `port_center_x` from 0 to 2 mm on a new part revision. Check the approval boundary, dependencies and actual exported shape. Do not move the entire panel or the board to hide the collision.

## Check the measurements

The baseline uses Board A. Every other row uses the **same Board B file**, including the contact and limit cases. Removed and added volumes compare the panel with panel A. Overlap is shared material **between J1 and the panel**.

| Case | Cutout center X | Width | Gap | Overlap | Removed / added | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| [Baseline](step/panel-a.step) · `baseline` | 0 mm | 13 mm | 1.50 mm | 0 mm³ | — | Pass with Board A |
| [Original](step/panel-a.step) · `shifted` | 0 mm | 13 mm | 0 mm | 4 mm³ | — | Fail, interference |
| [Touching](step/panel-contact.step) · `contact` | +0.50 mm | 13 mm | 0 mm | 0 mm³ | 8 / 8 mm³ | Fail, contact |
| [Minimum](step/panel-limit.step) · `limit` | +1 mm | 13 mm | 0.50 mm | 0 mm³ | 16 / 16 mm³ | Pass at limit |
| [Centered](step/panel-b.step) · `corrected` | +2 mm | 13 mm | 1.50 mm | 0 mm³ | 32 / 32 mm³ | Pass for new panels |
| [Wide](step/panel-wide.step) · `wide` | 0 mm | 16 mm | 1.00 mm | 0 mm³ | 48 / 0 mm³ | Pass as supplied |

These original synthetic STEP files use a right-handed frame with +X right, +Y into the panel and +Z up. The panel spans Y = 0 to 2 mm. Check the Ø2 mm datum at (X, Z) = (−12, 6) mm and the counterbored mounts at (±19, 0) mm. [Board A](step/board-a.step) and [Board B](step/board-b.step) each have 17 solids. J1 is a simplified clearance envelope, without a vendor-specific mating plug. The [record](cases.json) identifies the generator, original measurement engine, STEP digests and closest points.

## Reproduce it

From the installed plugin root, `node runtime/cli.mjs example shifted` checks the packaged evidence with Node alone. For fresh measurements, set up the [standalone OCP environment](../../README.md#measure-a-pair-of-step-files). Run from the same root and choose a new directory outside the installation.

```sh
node runtime/cli.mjs study "$HOME/port-shift-review"
```

On Windows PowerShell use `node runtime/cli.mjs study "$env:USERPROFILE\port-shift-review"`. The command uses the configured fit interpreter. It needs no NX license, source checkout, Physical Engineering plugin or network connection. It creates these files.

- **change-review.md** links to six fitted assemblies, the clash solid and the individual fit records. A successful study includes the two expected failing designs.
- **change-review.json** records 102 solid-pair measurements by reference, the input and report digests, the first 16 regions per direction and their total volumes. It compares each candidate with the failed assembly using the same Board B digest, pose and threshold.
- **reviews/** holds the actual evidence. Open the `fit/fit.step` assemblies and the failed case’s `fit/interference.step` in a CAD viewer. No output replaces a prior study.

To check a single pair manually, use a new folder and keep the original request digest from the first command. The checker and verifier exit 2 for a measured failure, 0 for a pass and 1 for refused or incomplete checks.

```sh
work=$(cd "$(mktemp -d)" && pwd -P)
node runtime/cli.mjs handoff shifted "$work/shifted" > "$work/request.json"
REQUEST_SHA256=$(node -p 'require(process.argv[1]).request_sha256' "$work/request.json")
"$SIEMENS_NX_FIT_PYTHON" -I -B runtime/check_fit.py "$work/shifted" || test "$?" -eq 2
node runtime/cli.mjs verify "$work/shifted" "$REQUEST_SHA256" || test "$?" -eq 2
```

## Repeat the change in NX

On a licensed Windows NX 2512 workstation, follow the [operator instructions](../../references/nxopen.md#run-the-licensed-test). From the installed plugin, `node examples/port-shift/qualify.mjs` authors an editable NX panel, tests a declined plan, then requests approval to regenerate a separate copy. The resulting report links the reopened parts, both STEP exports, material differences and Board B fits. Only a successful licensed run establishes this workflow on that NX build.

The portable study evaluates nominal installed geometry. It does not check positional tolerances, cable or plug insertion, sealing, manufacturing access or physical fit. The licensed example edits one file-managed part. An NX assembly, PCB Exchange session, drawing update or Teamcenter release is outside its scope. For your own placed models see the [handoff guide](../../references/handoff.md).
