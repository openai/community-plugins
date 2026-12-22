# What crosses a tool boundary

Keep the editable design in its native tool. Give Codex the revision, the exported files and the decision they need to support. A solid STEP is enough to ask whether a connector hits a wall. To move the connector, go back to the PCB layout. To order it, match its reference and package to an orderable part number.

[Lantern 65 Studio](lantern-65-studio/README.md) shows how a KiCad board outline affects frame clearance and how a motor signal maps to the assembled aircraft. For analysis, product lifecycle management (PLM) and supplier data, the plugin can keep track of files you supply. Live access and execution depend on separate tools.

## Choose the exchange

| Source | Bring into the workspace | What happens here | Where the next edit belongs |
| --- | --- | --- | --- |
| Siemens NX | Keep the native part with its owner. Take the placed enclosure and populated board STEP files, NX manifest, fit request and original request digest. | Inspect the asymmetric datum and solid counts. Run the [nominal fit](fit.md) with the requested minimum in a fresh directory and record both inputs. | For a failed fit, use the optional Siemens NX plugin or the NX owner to revise a copy and export again. No NX installation is needed here. |
| FreeCAD | Keep the FCStd document. [Export](https://www.freecad.org/manual/a-freecad-manual.pdf) the relevant solid bodies as STEP. | Measure fit directly or import the solids into a Python assembly. | Edit constraints and features in FreeCAD. Export the changed bodies again. |
| Onshape | Record the document version, tab and configuration. [Export](https://cad.onshape.com/help/Content/File/exporting_files.htm) the selected parts or assembly as STEP. | Check the installed pose against a board, fixture or keepout. | Make the change in the document. Save the new version and repeat the export. |
| Python CAD | Keep the build123d source, parameters and dependencies. | Generate editable designs, STEP, print meshes and an assembly viewer. Remeasure exports on rebuild. | Edit the source or requirements and build in a fresh directory. |
| KiCad | Keep the project, libraries and saved board together. | [Wire or route specified connections](circuit-authoring.md), run [native checks and exports](board-design.md) and carry the result into fit and purchasing. Requires KiCad. | Use the schematic and PCB editors for the rest of the design. Save refilled zones and rerun checks. |
| Altium Designer | Bring the saved variant, populated STEP, BOM, placements and native reports. If available, include the [reviewed snapshot](#receive-an-altium-snapshot) and its separate digest. | Check the snapshot, measure fit, reconcile purchasing and trace affected work. | Return edits, pin comparisons and rule checks to the board owner or the optional Altium plugin. |
| Other board editors | Bring populated STEP, variant, BOM, placements and native reports. | Measure mechanical fit and map supplied tables to [purchasing fields](procurement.md). | Check rules, connectivity, stack and outputs in the original editor. |
| Simulation or a custom calculation | Keep the exact geometry or dataset, mesh or input deck, loads, units, tool version, script and result. | [Prepare or review the analysis](simulation.md), run it where the solver is available and record the inputs and outputs. | Rerun the solver or script after relevant changes. Review assumptions, convergence and acceptance limits. |
| PLM and supplier systems | Export item IDs, revisions, variants, quantities and effectivity. Keep drawings, dated offers and original column names. | Map to the parts catalog, reconcile fitted and ordered quantities and prepare a local request for review. | Review substitutions, lifecycle state and changes in PLM. Release, upload and purchase separately with authorization. |

For a live edit outside KiCad, use the owning application or an authorized connector already available in the workspace. Record exactly what it read or changed. This package supplies file exchange for those tools. Keep a portable export for the next engineer. STEP carries shape. Preserve constraints, mates, tolerances and electrical intent in their original sources.

[Repeat the file checks](step-examples.md) with published FreeCAD and Onshape solids and two Altium project exports.

## Receive an Altium snapshot

For a fit question alone, use the approved [populated STEP](https://www.altium.com/documentation/altium-designer/design-tools-interfacing/mechanical-data-import-export), revision, installation transform and clearance limit. No other plugin is required. For a full internal review, the board owner can use the standalone Altium plugin to capture one saved variant and verify the normalized tables against the originals. Request the complete capture folder and the manifest SHA-256 retained separately at review. The fabrication ZIP and its receipt serve a different purpose.

From the recipe root, set `PE_PLUGIN` to this plugin's installed directory and `REVIEWED_SHA256` to that independent digest. Check the received files before using them.

```sh
python3.14 -IS "$PE_PLUGIN/scripts/assembly_catalog/altium_handoff.py" boards/rev-b/manifest.json --expect-sha256 "$REVIEWED_SHA256"
```

Match the returned revision, variant, origin and STEP hash to the request. Stop on a mismatch. Missing STEP leaves fit open. This checks the archived bytes only. Ask the board owner to recheck the current source, native rules, synchronization and model coverage in Designer.

For example, if J1 moves 2 mm, can we still insert the plug? Keep the original clearance requirement. [Measure the fit](fit.md) against the installed enclosure, [rebuild purchasing](procurement.md#bind-a-request-to-an-altium-snapshot) for that variant and [hand the decision back](handoffs.md) with the failing location and open checks. Keep source files and private libraries out of supplier packages.

## Check the mechanical boundary

1. Record units, origin, axes, configuration and which bodies are included. Confirm one known dimension and an asymmetric feature such as a pin-one corner. A mirrored board can have the same bounding box.
2. Run `engineering.py inspect-step FILE`. Compare the fitted parts list to the named occurrences, solid counts and bounds. Add a clearly labeled envelope from a drawing for any missing tall part, or leave that clearance open. Separate intended contacts such as standoffs from surfaces that must stay clear.
3. Use [assembly-fit](fit.md) for a pair of STEP solids. Save the transform, closest points and failed geometry. Return the measured gap and offending location to the designer. Export the revision and repeat at the original limit.
4. To carry that check into every assembly build, add it to `inspection.fits`. The [handheld display walkthrough](imported-assembly.md) shows the paths, a working recipe and a rebuild.

## Keep an export or analysis tied to its inputs

A saved report often survives the edit that made it obsolete. Use `scripts/exchange.py` immediately after generating or reviewing a result. It records your description and SHA-256 hashes of the named files. Run it in a plain project directory with Python, or use an [assembly recipe](assembly-designs.md) to carry the records into a delivery. Set `PE_PLUGIN` to the installed plugin root. Paths after `--input` and `--output` are relative to the project. Use a fresh ID for each reviewed revision. Existing records cannot be overwritten by the command.

Try this battery budget in an empty directory. Suppose a plant monitor must last **30 days** on **600 mAh of usable capacity**. That allows 600 / 720 = **0.833 mA** on average at the battery. A firmware change doubles the sampling time. Does the old estimate still justify the battery choice?

The example uses illustrative battery currents for two operating states. It needs only Python and the installed plugin.

```sh
mkdir -p monitor/inputs
cd monitor
printf 'active_ma,sleep_ma,active_s,period_s\n30,0.1,1,60\n' > inputs/modes.csv
cat > inputs/budget.py <<'PY'
import csv
from pathlib import Path
folder = Path(__file__).parent
with (folder / "modes.csv").open() as stream:
    row = next(csv.DictReader(stream))
fraction = float(row["active_s"]) / float(row["period_s"])
mean = float(row["active_ma"]) * fraction + float(row["sleep_ma"]) * (1 - fraction)
print(f"{mean:.3f} mA")
PY
python3 inputs/budget.py > inputs/mean.txt
cat inputs/mean.txt
python3 "$PE_PLUGIN/scripts/exchange.py" record . sampling-a \
  --source "Monitor A, two-state estimate, python3 inputs/budget.py" \
  --input inputs/modes.csv --input inputs/budget.py --output inputs/mean.txt
python3 "$PE_PLUGIN/scripts/exchange.py" check .
```

The result is **0.598 mA**. The check returns `files_match`. Now try a two-second sample in a copy so you keep the baseline.

```sh
cd ..
cp -R monitor monitor-b
cd monitor-b
printf 'active_ma,sleep_ma,active_s,period_s\n30,0.1,2,60\n' > inputs/modes.csv
python3 "$PE_PLUGIN/scripts/exchange.py" check .
```

The last command deliberately exits 1 and names `sampling-a` and `inputs/modes.csv`. Inspect the changed duty cycle, rerun the calculation and review **1.097 mA** before recording the new revision. Retire the old record in the working copy. The baseline directory retains the original inputs, report and record.

```sh
python3 inputs/budget.py > inputs/mean.txt
cat inputs/mean.txt
mv inputs/records/sampling-a.json ../sampling-a-before-change.json
python3 "$PE_PLUGIN/scripts/exchange.py" record . sampling-b \
  --source "Monitor B, two-state estimate, python3 inputs/budget.py" \
  --input inputs/modes.csv --input inputs/budget.py --output inputs/mean.txt
python3 "$PE_PLUGIN/scripts/exchange.py" check .
```

The original estimate fits the budget. The new one exceeds it by **0.264 mA**. Revisit the sampling schedule or battery before freezing the enclosure dimensions. On the bench, integrate current at the battery over representative sampling, radio and sleep cycles. Confirm usable capacity at the operating temperature and cutoff voltage.

The file check executes no supplied code. Matching hashes establish only that the named local files still match your record. They cannot tell if the original export was correct, if you omitted a dependency or if a cloud document has advanced.

## Trace a change through the project

`exchange.py check` compares each record directly with disk. Suppose one record links geometry to a mesh and another links that mesh to a deflection report. Editing the geometry leaves the old mesh and report untouched. The direct check flags the first record. The [impact tool](../tools/impact.py) follows both records using the recorded paths and hashes.

For an Altium board, record the source documents and variant inputs against the capture manifest, populated STEP, BOM and placements. Link the STEP and enclosure to the fit result, that result to dependent clearance studies, and the tables and sourcing data to the purchasing workbook. A board change can affect all four results. A supplier code edit alone should flag only purchasing. The impact tool follows explicit records and cannot infer these links from a snapshot.

Run `python3 "$PE_PLUGIN/tools/impact.py" "$PROJECT"` at the root containing `inputs/records/`. To preview a change, append `--changed bracket.step` with a project-relative path. Repeat the flag for other inputs. This only reads the project.

- Exit 2 calls for review. Follow each affected record's `reasons` and ordered `chain` back to the change. Resolve ambiguous relationships and unrecorded selections with the source owner.
- Exit 0 means no recorded impact. Check for omitted dependencies, renamed sources and later cloud revisions separately.
- Exit 1 indicates an error. Inspect the records before relying on the results.

Keep the previous evidence. For each affected decision, rerun the work, compare the original measurement with a new limit or document why the earlier result still applies. [Return the decision](handoffs.md) with its supporting comparison.

## Bring a simulation back into the design

Suppose a bracket changes thickness and the last deflection report still looks plausible. Keep the released geometry, mesh settings, material properties, contacts, supports, load case and solver version with the report. Identify the point, axis and load at which deflection matters.

For example, after running your solver and reviewing its output, adapt these paths to your working directory.

```text
python3 "$PE_PLUGIN/scripts/exchange.py" record . bracket-b \
  --source "Bracket B, static load case 2. Solver version and command in run.txt" \
  --input bracket.step --input mesh-settings.json --input material.csv \
  --input case-2.inp --input run.txt --input extract.py \
  --output displacement.csv --output report.pdf
```

After an edit, [trace the change](#trace-a-change-through-the-project). If the bracket thickness changed, rebuild the affected mesh, rerun the load case and compare displacement under mesh refinement. Check the result against a hand estimate or measured displacement at the same point and load. Record discrepancies, assumptions and the version of the extraction script. A stress plot by itself cannot answer a deflection requirement.

## Put the right files in the delivery

| Recipe path | Purpose |
| --- | --- |
| `inputs/` | Selected external sources, neutral solids, PLM extracts, scripts and evidence. Only include files you intend to deliver. The recipient finds these under `source/design/inputs/`. |
| `inputs/records/<id>.json` | One record per relationship. Use repeated input and output flags for all applicable files. Reserve this directory for records. The assembly builder and verifier check every record present. |
| `geometry/build.py` | Editable assembly generator. Read the supplied models relative to the recipe. Record the transform once and apply it consistently. |
| `boards/` | Native projects and actual procurement inputs, including manufacturing exports and any evidence referenced by the purchasing schema. |
| `catalog/parts.csv` and optional `catalog/procurement.json` | Installed items, breakdown, lot and supplier data. Keep a mapping from internal item and revision to catalog ID, board reference and manufacturer part number. |
| `handoff.md` | Link source revisions, assumptions, exclusions and acceptance results. Include the command, environment and responsible tool for each step that needs repeating elsewhere. |

After reviewing the entire `inputs/` directory, set `"include_inputs": true` in `assembly.json` to deliver it. The standalone check above needs no assembly configuration.

Use only files the recipe carries when recording relationships for a rebuild. The standalone command can record other project files, but a missing file in the packaged copy blocks the build. Leave secrets, private quotes and unrelated source trees out. Review any received code before execution. A source bundle may be appropriate for a teammate and unsuitable for a supplier.
