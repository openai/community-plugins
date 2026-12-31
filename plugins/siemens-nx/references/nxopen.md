# NXOpen batch provider

**Qualification status**

The target is Siemens NX 2512 on Windows with the installed NXOpen Python bindings, modeling license and STEP translator. Portable journal tests use doubles. The optional live harness runs the actual NXOpen provider and an Open CASCADE reader. A licensed run on the target build is still required. An installed launcher or a successful offline example provides no evidence of native execution.

## What runs

The plugin launches the fixed [journal](../runtime/nx_journal.py) in a new Siemens batch process for each native operation. The journal receives one argument, the absolute path of a private job's `request.json`. The launcher places a byte copy in `part.prt`. It supplies no original path, command string, modeling formula, translator executable, network address or custom journal. The journal refuses interactive sessions and sessions with open parts. Closing the batch process releases the session. The launcher starts another process to inspect the saved bytes, then exports from a fresh open.

Use only trusted, self-contained parts in an approved installation. File staging protects the original from the journal's explicit save. It cannot sandbox NX or prevent a vendor extension, installed startup code or references embedded in an input part from accessing resources under the operator's account. NX may create its own temporary files and diagnostics under workstation policy. The journal writes its part, translation and response only in the private job. Treat expression names and any embedded CAD text as untrusted data.

## Scope and refusals

- The running session must report a 2512 build, native file mode and an empty batch environment. Component loading and interpart data loading are disabled before opening. Unsupported bindings fail closed.
- One clean, fully loaded, millimeter part must own all displayed and working geometry. Assemblies, unresolved loads, additional open parts, sheet bodies, NX feature errors or warnings, interpart expressions and references, external feature parents, and identified WAVE, link, extract or interpart features are refused. These checks cover the exposed NX relationships. They cannot prove that an arbitrary file has no external dependencies.
- The snapshot reports numeric millimeter expressions. Each row includes the names of direct referencing expressions and a count of directly using features. No NX tag is persisted as an identifier. Formula-driven, locked, unitless, unused, measurement, mass-managed and geometric expressions are ineligible for edits. A candidate must be an independent numeric literal with an ASCII identifier of at most 64 characters. Names of the form `p123` are excluded.
- One edit changes one value. The current and requested values must be finite, within ±10,000 mm and more than 0.000001 mm apart. The maximum change is 100 mm. The old value must match exactly. Only a numerical literal is sent to NX.
- An edit must carry the plan's absolute Unix deadline in integer milliseconds (`expires_ms`). Plans last at most ten minutes. The journal checks the same deadline before opening the part, before and after confirmation, immediately before editing and again before saving. Waiting at the prompt never extends the plan. If it expires, inspect the source and request a fresh plan.
- The Windows confirmation shows the expression, old and new values, request ID, expiry in UTC and SHA-256 of the staged part. Compare these against the plan. The default is **No**. If the prompt cannot be displayed, the edit fails. Changes to the staged bytes or inspected state during confirmation invalidate the edit.
- A named undo mark precedes regeneration. Update errors, changed solid or feature count, changed overall bounds or changed cylindrical faces stop the operation before saving. A save with unsaved parts or objects fails. The launcher also checks the independently reopened copy. Never rely on a failed job's temporary files as an approved revision.

## How to interpret geometry

Bounds are the union of axis-aligned face boxes reported by UF in the part's absolute coordinate frame. They may be conservative. Surface descriptors are rounded to seven decimal places for deterministic comparisons. The rounding precision does not establish model accuracy or a manufacturing tolerance.

`protected_cylinders` includes full cylinders and partial cylindrical surfaces such as corner rounds. The axis has unit length with its first significant component positive. The center is the point on that axis nearest the part origin. The span projects the face box onto that axis. This descriptor catches many bore, counterbore and round changes. It omits angular coverage and cannot establish complete shape equality. `planar_faces` records axis-aligned planar faces for checks such as locating the two sides of a rectangular opening.

The STEP request selects solid bodies, excludes curves, sheets and annotations, and requests AP242. The journal requires a complete Part 21 envelope plus solid B-rep and advanced face records. These are basic translator checks. Independently read the exported solid and measure it before claiming geometric agreement or fit.

## Run the licensed test

**Can a new panel clear Board B without moving the mounting pattern?** In this exercise the board owner has approved the new position of J1. Keep the populated board, placement, hole pattern, outside envelope and 13 × 8 mm opening size fixed. The proposed change is to move the opening 2 mm right in a new panel revision.

The [installed example](../examples/port-shift/qualify.mjs) uses NXOpen to build an editable panel, inspect it and regenerate a separate copy. It uses the standalone Open CASCADE checker to measure the two STEP exports against the same Board B. No repository checkout, Physical Engineering installation or existing CAD project is needed. This is a batch workflow. The Windows prompts are interactive, and the script never drives a running NX editor.

Start a fresh PowerShell session in the **installed Siemens NX plugin directory** on an interactive Windows NX 2512 workstation with Node.js 22.19 or later. Use the [setup guide](../README.md) to prepare a trusted launcher and a separate Python environment with the pinned [OCP dependency](../runtime/requirements.txt). Obtain the approved launcher SHA-256 independently from the NX administrator or verified installer. Substitute local paths and the approved digest below.

```powershell
$env:SIEMENS_NX_RUNNER = 'C:\Program Files\Siemens\NX2512\NXBIN\run_journal.exe'
$env:SIEMENS_NX_RUNNER_SHA256 = '<approved 64-character SHA-256>'
$env:SIEMENS_NX_FIT_PYTHON = 'C:\nx-fit\Scripts\python.exe'
$env:SIEMENS_NX_WORKSPACE = Join-Path $env:LOCALAPPDATA ('NX-qualification-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $env:SIEMENS_NX_WORKSPACE -ErrorAction Stop | Out-Null
$env:SIEMENS_NX_ALLOW_EDIT = '1'
$env:NX_REQUIRE_LIVE = '1'
try {
    node examples/port-shift/qualify.mjs
    if ($LASTEXITCODE -ne 0) { throw 'NX qualification failed. Inspect retained evidence.' }
} finally {
    Remove-Item Env:NX_REQUIRE_LIVE, Env:SIEMENS_NX_ALLOW_EDIT
}
```

The first prompt tests refusal. Verify the console's operation ID and part digest, then choose **No**. The second prompt uses a fresh operation ID. Verify the same original digest and the proposed 0 to +2 mm change to `port_center_x`. Choose **Yes** only for that synthetic fixture. An unexpected prompt, missing license, mismatched hash or failed translation is a reason to stop and inspect the run. A timeout leaves the operation unresolved. Follow [recovery](../README.md#recover-an-interrupted-operation) before retrying.

### Read the change record

The console prints a new `qualification/<run-id>` folder. Open `change-review.md` for links to the native parts, translated panels, fit assemblies and measurements. Check `completed.json` for a successful run or `failed.json` for a stopped phase. Missing completion evidence leaves the result unknown. Keep the original files in `inputs` and retain the whole workspace. The example uses new names for each run.

| Evidence | What to inspect |
| --- | --- |
| `fixture.json`, `inspection.json`, `edit.json` | Open the two `operations/<operation_id>/candidate.prt` files separately in NX. In Expressions, compare `port_center_x`. In Part Navigator, inspect the cut and its parents. Preserve the originals without saving. |
| `original-fit.json`, `corrected-fit.json` | Use each `review_id` to open `reviews/<review_id>/fit/fit.step`. All 17 board solids must be checked. Only the original review should contain `fit/interference.step`. J1 must go from 4 mm³ of interference to a 1.50 mm gap at the same 0.50 mm minimum. |
| `comparison.json` | The revised panel loses 32 mm³ on the right, from X = 6.5 to 8.5 mm. It gains 32 mm³ on the left, from X = −6.5 to −4.5 mm. Both strips span the full 2 mm wall and 8 mm aperture height. |

The net change in volume is zero, but the existing part cannot be converted by removal alone. Treat the result as a **new panel candidate**. Stock disposition, manufacturing tolerances, mating access and design release need their own review. Each exported panel must also agree with its placed reference solid to within 0.01 mm³ of combined missing and extra material. That numerical comparison threshold is specific to this example.

The repository's `npm run test:siemens-nx` command runs the same example after the portable suite when `NX_REQUIRE_LIVE=1`. Leave that flag unset for ordinary checks.

## Licensed acceptance

1. Record the exact NX and Windows builds, license features, launcher digest and plugin revision. Use a dedicated local workspace and an interactive Windows desktop for the prompt. Check the 2512 installation's Python reference for session, UF, expression, save and translator bindings.
2. Run the licensed test above. Its fixed fixture operation authors a new seven-extrusion panel in an empty job. The stock spans X = −24 to 24, Y = 0 to 2 and Z = −10 to 10 mm with R3 corners. Check the two Ø3.2 through bores at X = ±19, front Ø5.6 counterbores 0.6 mm deep and Ø2 datum at X = −12, Z = 6.
3. Reject the first edit in the Windows prompt and check the untouched original digest. Repeat with a fresh plan and authorize `port_center_x` from 0 to 2 mm. The 13 × 8 mm aperture's X limits must move from [−6.5, 6.5] to [−4.5, 8.5] mm. Confirm the saved native copy reopens with the same protected geometry.
4. Import the exported STEP into an independent reader. Check one solid, orientation, envelope, aperture, bores, counterbore depth and datum. Compare fit against the board revision in the example. An empty export, missing feature, shifted datum or failed read is a failed qualification even if NX exited successfully.
5. Separately exercise missing licensing, managed mode, assembly and linked inputs, stale expected values, regeneration errors and interrupted saves on disposable inputs. Keep unresolved operations isolated until reconciled. Record failures and skipped checks alongside successes.

## API references

Use the installed Siemens 2512 documentation as the authority for exact Python signatures. Public references for cross-checking include the [NXOpen session](https://nxopencsdocumentation.thescriptingengineer.com/SC2212/NXOpen.Session.html), [expression flags](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.Expression.html), [expression collection](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.ExpressionCollection.html), [load options](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.LoadOptions.html), [part save status](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.PartSaveStatus.html) and [STEP creator](https://nxopencsdocumentation.thescriptingengineer.com/SC2306/NXOpen.StepCreator.html). These earlier .NET references describe related interfaces. They do not certify a Python binding or translator on the target release.
