---
name: engineer-subsystem
description: Design or revise mechanical parts, assemblies and PCBs. Use existing native projects, test fit and motion, and use simulation results to guide design changes.
---

# Engineer a subsystem

Start with the user's design decision. Identify existing sources and the tool that owns each one. Keep native projects editable. Work on copies or new revisions and preserve unrelated edits. Use only the steps the task needs.

Set `PE_PLUGIN` to the installed root, two directories above this skill directory. Write outputs in the user's workspace. Consult the [brief](../../references/brief-template.md) and [workflow](../../references/product-workflow.md). Resolve missing information from files and drawings first. Ask when ambiguity changes the design or acceptance criteria. Record provisional assumptions.

For the Lantern 65 guard challenge, start with the [brief and editable dimensions](../../references/lantern-65-studio/revision/brief.md). Choose edits from the measured failures. Consult the worked example only after the run.

## Choose the shortest useful path

- **Incoming work.** Read the [handoff](../../references/handoffs.md). Confirm the shared revision, what stays fixed and which native feature you own. Reconcile proposed changes before combining exports. Return the revised interface and evidence to the requester.
- **Simulation.** Follow the [analysis workflow](../../references/simulation.md). Reuse the project's model or author the smallest editable experiment that answers the question. Match solver inputs to the installed parts and signals. Use the findings to revise the owning source and repeat the original check.
- **Existing hardware files.** Follow the [exchange guide](../../references/tool-exchange.md). Respect the requested editor. Use available authorized native tools, or ask for the specific saved revision and exports needed. For FreeCAD, Onshape, Altium Designer and other editors, the packaged fit path takes solid STEP. Preserve native history, configuration and installation datums. Never imply a change to an external document from a local export.
- **Altium boards.** Keep the editable project with the board owner. Use the optional Altium plugin for Designer-specific work if available. For integration, [receive the saved files](../../references/tool-exchange.md#receive-an-altium-snapshot) and preserve the installation pose and board revision.
- **Fit only.** Inspect unfamiliar exports with `engineering.py inspect-step FILE`. Resolve incomplete models with the owning designer. Use [assembly-fit](../../references/fit.md) on the two installed solids with an explicit clearance requirement. Save the measured gap, closest points and any interference. No assembly recipe is required.
- **A board.** Identify the source editor first. For a KiCad project, use [KiCad circuit tools](../../references/circuit-authoring.md) for supported wiring and explicit routes. Keep the placed and routed revisions. [Check and export](../../references/board-design.md) using matching native tools. For other editors, keep the native project in its original tool and use the relevant [exports and reports](../../references/tool-exchange.md#choose-the-exchange). A purchased module can enter directly through its drawing and model.
- **A new assembly.** Write a [general recipe](../../references/assembly-designs.md) with the project's own geometry, placements, limits and catalog. Use the [imported display](../../references/imported-assembly.md) for external solids or [slot gauge](../../references/new-assembly.md) for an empty project. Only copy an example when requested. `assembly-init` copies a complete recipe.
- **A single solid.** Follow the [custom part contract](../../references/custom-part.md). Use the study commands below.
- **Supporting files from analysis, PLM or sourcing.** Use the user's approved tools and selected data. Preserve raw exports, explicit column mappings, configuration, units, date and assumptions. Review custom scripts before execution. When an external result matters, use `scripts/exchange.py record` to tie it to the actual inputs after producing or reviewing it. Recheck after edits. Map the installed items into the [purchasing workbook](../../references/procurement.md) if needed.

## Build and revise

For a new product, identify the constraint most likely to change the architecture. Estimate it early, compare feasible options where useful and show the tradeoff. For an existing product, establish the as-designed revision and any known as-built differences. Keep a baseline for comparison.

For CAD work, set `PE_RUNTIME` and prepare the [pinned runtime](../../references/assembly-designs.md#prepare-the-runtime-once) once. Review received executable code. Set axes, limits, tolerances and the source of each critical dimension before modeling. Keep estimated envelopes identifiable. Check at least one asymmetric feature and any missing package bodies.

For a multi-part design, keep selected external files in `inputs/`, board projects in `boards/` and the editable generator in `geometry/`. Review all attachments and set `"include_inputs": true` if the recipe uses `inputs/`. Declare installed occurrences and checks in `assembly.json`. For a [purely mechanical assembly](../../references/new-assembly.md), set `"mechanical_only": true` in `assembly.json` and omit `boards.md`. Otherwise include board notes in `boards.md`. Include unsupported requirements and how to assess them in `handoff.md`. Build in a fresh directory.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-build my-design delivery-a
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-verify delivery-a
```

For an existing single-part study, run `resume` first. Its `study.json` identifies the active requirements and selected run. For a new study, use an empty destination. Supply the project's validated requirements and implement them in `src/model.py`. Keep the brief in `src/brief.md`.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" init my-part --requirements requirements.json
# Author the model before building.
python3 "$PE_PLUGIN/scripts/engineering.py" build my-part
python3 "$PE_PLUGIN/scripts/engineering.py" verify my-part
```

New studies default to `mechanical-part`. Omitting requirements starts a sensor plate. For an agreed change, use `change my-part --requirements revised.json --reason "…"` and verify the existing geometry first. Only use the specialized [tray study](../../references/session-guide.md) or [Whoop assembly](../../references/whoop-65.md) when requested.

Check how parts are assembled, used and serviced. When parts move, check their travel. The [Pip example](../../references/pip/README.md) checks a populated controller’s insertion path and a moving blade near a second board. Keep tolerance and travel assumptions explicit. When an interface fails, keep the original result. Revise the owning feature and rerun the same check. Never weaken limits or edit a checker to obtain a pass. Trace dependent analyses, parts, exports and quotes. Distinguish authored work, imported files, replays and operations still needed in another tool.

Show the editable sources, actual view or measurement, revision and next decision. Use `verify-engineering-design` for independent checks and `prepare-engineering-handoff` for a reproducible delivery. Keep uploads, external messages, PLM writes and purchases within explicit authorization.
