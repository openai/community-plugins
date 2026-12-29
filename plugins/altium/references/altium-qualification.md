# Qualify a Windows Designer installation

Use the small [indicator project](altium-design.md#build-the-indicator) first. It has a header,
one resistor and one LED. There is no need for customer data or a supplier
account. Keep a clean original, use fresh directories and record each manual
step. This is a test procedure. Record actual results for each machine.

## What to have ready

- A Windows workstation with a licensed Altium Designer 26.5 or newer.
  Enable scripting and the EAGLE importer. Record the exact build. Add the
  KiCad Importer only for the optional migration trial.
- Codex on that PC with this plugin version. For live schematic tools, enable
  the separately licensed [Designer MCP connection](altium.md). Confirm that
  experimental schematic editing is permitted before testing writes.
- Python 3.14, a writable local test folder and this standalone Altium plugin.
  If using the Windows kit, extract it first and follow `START-HERE.md`.

You can exercise the import, native script and saved-output workflow without
MCP. Record the live schematic checks as pending in that case. Keep credentials
and license keys on the machine.

## 1. Establish the control

Use the [six reference pins](altium-indicator/expected.csv) or the Windows
kit's `control/expected.csv`. The kit prefixes net names with a slash. The
optional KiCad control adds a BOM, placements, populated STEP and project
files. Neither the standard kit nor the instructions below require KiCad.

Import the matched schematic and board from the kit's `import/routed` folder
or [generate the pair](altium-design.md). Preserve the conversion log.
Check the resulting project against the control. Expect a vertical two-pin 2.54 mm header J1,
a 680 Ω 1206 resistor R1 and a red 1206 LED D1 (pin 2 anode). Verify J1.1
to R1.1 (VCC), R1.2 to D1.2 (LED_A) and D1.1 to J1.2 (RETURN). Synchronize
the schematic to a two-layer 24 × 14 mm PCB. Check footprints and polarity.
Match placement against [parts.json](altium-indicator/parts.json), accounting for library origins. Keep
both LED_A pads on top with a clear straight path. Confirm all three nets are routed,
save, reopen and retain clean reports before testing changes.

**Optional KiCad import test.** The extended control uses KiCad 9.0.2.
Check the [supported formats](https://www.altium.com/documentation/altium-designer/design-tools-interfacing)
for the installed Designer version. If testing the
[Import Wizard](https://www.altium.com/documentation/altium-designer/design-tools-interfacing/kicad-import),
use a separate destination. Record the build, conversion log and warnings.
Inspect layers, rules, footprints, links and models, then repeat the comparison.
Report importer support separately. Never edit file version markers to force import.

## 2. Read the live design

Start a fresh Codex session on the Windows machine. Use this prompt.

> Use $verify-altium-design with Altium Designer. Identify the open
> indicator project, active variant and available tools. Query the compiled
> pins into observed.csv using Net,Designator,Pin. Run ERC and report disabled
> checks. Compare the observed table to the six reference pins with
> altium.py compare-nets. Stop on differences and show the exact pins. Keep
> everything local and leave the original unchanged.

Also export the project-wide [Protel v1 netlist](altium.md#compare-a-schematic-export-with-or-without-mcp)
and compare it directly. Without MCP, use this export, run ERC in Designer
and mark live automation untested. Check three connected nets and six pins.
Explain any net name changes before mapping them.
Change one pin in a **copy of the expectation** and confirm a nonzero
comparison with the missing and extra memberships. Keep the original comparison.

## 3. Exercise edits on a disposable revision

> Use $modify-altium-design on the disposable Altium copy. Show the connection
> from R1 pin 2 to D1 pin 2 and the tools available for editing. If schematic
> editing is enabled, remove and restore that wire. Pause for me to save
> each revision.
> Show the compiled change, recheck all pins and rerun ERC. Stop if the active
> project, pin identities or tools differ. Do not modify libraries or publish.

Use the [schematic edit check](altium-design.md#verify-a-native-schematic-edit)
on the separate saved revisions. Record whether editing was manual or automated.

Import the placed pair from the kit's `import/placed` or your own `placed`
folder into a new project. Confirm the three opens. Follow [native placement and routing](altium-layout.md) on a copy.
Test a move and Undo before routing. Use the example layout to add all six
segments. Check the three specific connections close, no new errors appear
and the geometry matches after reopening. Compare against the routed import.
Keep the layout inspection reports and the native DRC before and after.

For a smaller regression on the original routed import, compare schematic and PCB, including changes proposed during
synchronization. Resolve differences. On a fresh copy remove just the LED_A
copper segment. Confirm the new unrouted connection. Use the [route guide](altium-routing.md)
with the saved net's actual spelling and the approved width. Test cancel,
apply, undo and reapply. Save and reopen the candidate. Confirm persistence,
no duplicate on repeat, correct net assignment and zero unintended changes.
Return the accepted board to a **copy** of the matching project using Designer.
Repour, review synchronization and run full batch DRC. Keep before and after
reports. Investigate disabled rules, violations, waivers or unexplained changes.

## 4. Close the loop

> Use $verify-altium-design. Walk me through exporting the saved
> Altium variant and native reports. Capture the project and original exports,
> verify against the saved project and tell me which native checks still need
> review. Keep the files local. Do not publish or contact a supplier.

Use [the capture commands](altium.md) and [verify and export](altium-release.md).
Compare the compiled schematic and PCB pad inventory independently against
the control and retain the Output Job reports and package digest. Expect three fitted references and
account for each placement or hand-fit exception. Check origin, polarity and
side against the board. Compare the actual STEP outline, holes and fitted models
to the approved geometry if available. Record missing models. Repeat on an
independent native Altium project with a bottom-side component and a variant
before extending the compatibility claim.

Record the Designer and plugin builds, visible MCP tools, import warnings,
pin comparison, edits, screenshots, ERC settings/results, DRC before and after,
STEP coverage, placement review, snapshot manifest and package receipt. Mark
each step passed, failed or untested. Share only sanitized results approved
for review. No upload, order or public release is needed.
