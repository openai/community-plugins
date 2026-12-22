# Work with Altium Designer

For a new board, start with the [editable schematic and PCB example](altium-design.md).
For a revision, choose the saved project and build variant first. Keep the original intact.
For an existing Altium design, stay in Designer. For migration from KiCad,
keep both projects and run the [comparison exercise](altium-qualification.md).

| Task | Where it runs | Evidence to keep |
| --- | --- | --- |
| Create a schematic and placed or routed PCB | Python 3.14, then Designer EAGLE Import Wizard | Source plans, paired XML files, conversion logs and synchronized native project |
| Inventory project documents, compare pins, capture exports | Python 3.14, standard library | File hashes, pin differences, original and normalized tables |
| Read a live schematic and run electrical checks | Codex with the optional Designer MCP extension on Windows | Active project, variant, compiled nets, enabled checks and findings |
| Edit a schematic | Designer editor or opt-in experimental MCP tools when available | Saved revision and compiled pin comparison |
| Place parts, route and run PCB checks | Designer on Windows. Use the [layout script](altium-layout.md) for moves, bends and vias or the [single-track exercise](altium-routing.md). | Layout, synchronization review, repour and batch DRC reports |
| [Verify and package outputs](altium-release.md) | Designer Output Job, then Python 3.14 | Independent PCB and schematic pins, ERC and DRC reports, checked Gerber X2 and drills, BOM and placements |
| [Share a snapshot](#share-a-snapshot-with-physical-engineering) | Optional Physical Engineering plugin on the receiving host | Reviewed revision, digest, original files and normalized tables |

**Preview scope.** The offline workflow can run without a license. Live MCP,
import, scripts and native outputs need a licensed Windows test. The plugin never
interprets opaque SchDoc or PcbDoc bytes as an electrical result. It has no
general Altium autorouter. It does not install a server, change client
settings, upload projects or place orders.

## Identify the source

Set `ALTIUM_PLUGIN` to the absolute path of the installed Altium plugin.
From PowerShell at the plugin root, run `$env:ALTIUM_PLUGIN = (Get-Location).Path`
then change to your working directory. The examples use PowerShell and
Python 3.14. On macOS use `python3.14 -IS "$ALTIUM_PLUGIN/scripts/altium.py"` in
place of `py -3.14 -IS $ad`. Use trusted projects. Review project scripts before
opening them in Designer.

```powershell
$ad = Join-Path $env:ALTIUM_PLUGIN 'scripts/altium.py'
py -3.14 -IS $ad inspect .\project\Indicator.PrjPcb
```

This reads the PrjPcb document list and hashes the files. Use a local
copy with one PCB and one or more sheets. Document paths must be relative,
inside the project and free of links. Preserve filename case across hosts.
Use repeated `--include relative/path` arguments for additional local files
such as libraries, model files or an unlisted Output Job. Record any external
library and workspace revisions separately. Binary references inside sheets
and boards are opaque. Missing listed files block capture.

## Work in the live schematic

Follow [Altium's Codex setup](https://www.altium.com/documentation/altium-developer-center/quick-starts/ad-mcp).
Use Designer 26.5 or later, the MCP add-on license and Codex on the same
Windows machine. The operator installs the official MCP Server extension
and configures the Codex connection under **Preferences → Data Management → MCP Server**.
Restart the client as needed. A managed workspace is necessary for some
library and history functions. Keep the server local. Tool data used in
chat enters the configured Codex session. Only use projects approved for it.

Discover the actual [tools](https://docs.developer.altium.com/ad-mcp-docs/tools/)
before using them. Use their advertised schemas. Names can have a client prefix.
When the tools are absent, report that and continue with saved exports. Never
simulate a tool result or silently fall back to another editor.

1. Use `ad_design_project_list` and `ad_design_projectvariant_list`. Match
   the active instance, project and variant to the request. Stop on ambiguity.
   Record the build. Have the operator save a working copy before edits.
2. Run `ad_schematic_erc_run` to refresh the compiled model. Inspect
   `ad_schematic_erc_list` and `ad_schematic_erc_details` for disabled
   checks, exceptions and findings. Preserve the original reports.
3. Use `ad_schematic_summary_details` and read-only compiled queries with
   `ad_schematic_script_run`. Read all sheets and pages. Save the actual
   connected pins to `observed.csv` with header `Net,Designator,Pin` and
   one row per electrical pin number. Include power pins and single-pin
   nets. Use physical designators for repeated channels. Record filters and
   unassigned pins separately. Check coverage against the compiled counts.
4. For an authorized change, inspect the affected sheet and intended pin
   table. If experimental editing is already enabled, use the available
   component tools and `ad_schematic_wire_create` as appropriate, then
   `ad_schematic_sheet_verify` where present.
   Otherwise have the operator make the change in Designer. Leave permissions,
   rule settings, saving and publishing to the operator. Reopen the saved
   candidate, recompile and query the resulting pins again.
5. Compare against an independent specification, previous accepted revision
   adjusted for the requested change, or a KiCad XML netlist. Do not generate
   the observed table by copying the expectation. Keep both files and the diff.

## Compare a schematic export with or without MCP

In Designer, compile the selected project. In the schematic editor use
[Design → Netlist for Project](https://www.altium.com/documentation/altium-designer/interfacing-to-other-design-tools-overview)
and select **Protel**. Keep the project-wide export. The reader accepts
UTF-8 or ASCII flat [Protel v1](https://www.altium.com/documentation/altium-designer/scripting/script-example-analysis)
`.net` files with bracketed component records and parenthesized lists
of designator-pin connections. For Protel2, ambiguous names or other
formats, use the compiled CSV path above.

```powershell
py -3.14 -IS $ad compare-nets .\expected.csv .\Indicator.NET
```

Either side can be a Protel v1 file or a `Net,Designator,Pin` CSV. The first
file can also be a KiCad XML netlist. The Protel exporter can omit single-pin
nets. Investigate missing pins in Designer and retain the original difference.
Use `--rename '/LED_A=LED_A'` only for a confirmed name
change. A mismatch returns nonzero and lists missing and extra pins. A match
covers only the listed connections. Check aliases, unassigned pins and
component identities independently.

## Update the PCB and export one revision

Use Designer to synchronize the schematic and PCB. Inspect the proposed
engineering change order, resolve discrepancies and verify footprint links.
For a placement change or explicit copper paths, follow the [layout procedure](altium-layout.md).
Check placement and routing against the stack and constraints. Repour, save,
run batch DRC with unrouted checks enabled and review exclusions and waived
violations. Save the reports. Block release on failed or unknown required checks.

Use a [Designer Output Job](https://www.altium.com/documentation/altium-designer/preparing-for-manufacture/output-jobs)
and the same saved variant for the [two CSV reports](altium-csv.md),
fabrication and drill data, and a populated STEP export. Use a fresh output
directory. Inspect the plots, the parts actually fitted on each side, pin-one
orientation, origin and 3D model coverage. Record the actual version and
origin. Replace the example values below.

```powershell
$capture = py -3.14 -IS $ad capture .\project\Indicator.PrjPcb .\design\boards\rev-b `
  --revision B --variant Base --designer-version 26.5 `
  --origin 'Board origin, top view, positive rotation counterclockwise' `
  --bom .\out\bom.csv --placements .\out\pick.csv --step .\out\populated.step `
  --erc .\out\erc.html --drc .\out\drc.html --fabrication .\out\fab
if ($LASTEXITCODE -ne 0) { throw 'Inspect the capture error before proceeding' }
$capture
$reviewed = (($capture -join "`n") | ConvertFrom-Json).manifest_sha256
py -3.14 -IS $ad verify .\design\boards\rev-b\manifest.json --project .\project\Indicator.PrjPcb --expect-sha256 $reviewed
if ($LASTEXITCODE -ne 0) { throw 'Investigate changed inputs' }
```

For a checked release, preserve the original HTML filenames in the command
above and supply an unpacked fabrication folder. Follow [verify and export](altium-release.md)
to compare independent pin lists, check the native reports and package plots and drills.

For capture alone, only the project, metadata and two CSVs are mandatory. Reports, STEP and the
fabrication directory or ZIP are optional evidence. The tool preserves these
as supplied bytes. It does not parse report verdicts, check ZIP contents,
prove who generated the files or establish that they share a revision.
Keep unknowns visible. Put only intended outputs in the fabrication folder.

Capture creates a fresh directory containing the editable project snapshot,
original CSVs, normalized CSVs, optional evidence and `manifest.json`. Inspect
its file list before sharing. Verify recomputes hashes and regenerates both
tables. Keep the returned `manifest_sha256` separately in the review log.
Pass it to `verify --expect-sha256` when checking a transferred snapshot.
The adjacent checksum detects accidental metadata edits. Anyone able to
replace both files can recompute it. With `--project`, verification also
compares the selected external sources. Without that option it checks only
the archived copy. Re-export after changes.

## Share a snapshot with Physical Engineering

Keep the complete capture folder intact. Provide its reviewed `manifest_sha256`
through a separate trusted channel. Use the **snapshot** manifest here. The
fabrication package has its own receipt and omits the source project.
The snapshot includes editable files and may contain private libraries and
internal paths. Confirm who may receive it before sharing. For a fit-only
review, a separately approved populated STEP with its hash, revision, pose
and clearance requirement may suffice.

Include the revision and variant, placement origin, any `components.manual`
exceptions and excluded references, the actual stack and known gaps in
model coverage or native checks. Keep sourcing notes outside the snapshot.
The optional Physical Engineering plugin handles cross-tool fit measurements,
purchasing, revision impact and engineering handoff. After a board change,
capture a fresh revision and flag results based on the old files for review.
