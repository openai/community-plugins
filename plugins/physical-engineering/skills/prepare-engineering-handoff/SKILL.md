---
name: prepare-engineering-handoff
description: Request, receive or return work between CAD, PCB, simulation and test teams. Preserve revisions and open decisions across sessions. Rebuild deliveries, check exports and reconcile the BOM.
---

# Prepare an engineering handoff

Identify the recipient, requested decision, revision and variant. Set `PE_PLUGIN` to the installed root, two directories above this skill directory. Keep original sources and failed revisions intact. Package only the files needed and permitted for this recipient.

## Transfer work in progress

Use the [request and return template](../../references/handoffs.md) when another discipline, workstation or session will continue the work. Issue the agreed interface and the evidence needed for a decision. On receipt, check revisions, orientation, limits and dependencies before integrating changes. Return findings, blockers and the next action to the source owner.

For [simulation](../../references/simulation.md), test the instructions in a fresh directory. If the target runtime is unavailable, leave the prepared files, exact next command and unverified steps. Keep evolving notes beside sealed deliveries. Rebuild a delivery only when needed.

## Preserve the engineering context

Use the [product workflow](../../references/product-workflow.md) and [exchange guide](../../references/tool-exchange.md). For a board-only delivery, fit review or analysis, deliver the specific project and evidence directly. A mechanical assembly is optional.

- Name each native source, revision, owning tool, units, installation transform and export settings. Record dependencies and exact manual steps needed to repeat unavailable operations. Keep authorized links to cloud versions when native sources cannot travel.
- For an [Altium snapshot](../../references/tool-exchange.md#receive-an-altium-snapshot), preserve the reviewed digest, variant and measured fit. Include applicable purchasing records and return open checks to the board owner. Limit the full source snapshot to authorized recipients.
- Keep selected PLM rows, supplier drawings, solver inputs, reviewed analysis code and reports together. Record the input/output relationships for reviewed results with `scripts/exchange.py`. Check existing records and investigate mismatches. Never refresh hashes to disguise stale evidence. State which calculations were rerun.
- For a board, retain the native project, model coverage, variant and checks. Use the [KiCad export guide](../../references/board-design.md) for KiCad projects. For other tools, collect the relevant [native reports, STEP and placement files](../../references/tool-exchange.md#choose-the-exchange). [Trace parts](../../references/procurement.md) from installed items through fitted references to order quantities and exact supplier files. Identify exclusions, dated terms and substitutions that need review.

## Rebuild an assembly

Follow the [assembly guide](../../references/assembly-designs.md) for runtime setup. Put selected attachments in `inputs/` and source mappings and remaining tests in `handoff.md`. For a purely mechanical project, set `"mechanical_only": true` in `assembly.json` to omit `boards.md`. For board projects, retain `boards.md` and any board and procurement files under `boards/`. Review the entire inputs directory before setting `"include_inputs": true` in `assembly.json`. Everything in that directory travels apart from ignored sidecars. Link delivered attachments under `source/design/inputs/`. Inspect supplied code before execution.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-build my-design delivery-a
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-verify delivery-a
sh delivery-a/rebuild.sh rebuilt-a
```

Open the viewer, workbook and measurements. Inspect the comparison and inventory. The rebuild repeats the assembly generator and its declared checks. Native CAD feature histories, board validation, simulations and supplier state require their own evidence.

## Rebuild a single-part study or specialized study

With `PE_RUNTIME` set, run `resume` and confirm the requirements and selected run. Resolve failed or unknown required measurements before claiming a passing handoff.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" resume my-part
python3 "$PE_PLUGIN/scripts/engineering.py" handoff my-part
sh my-part/handoff/reproduce.sh rebuilt-study
```

Inspect STEP/STL, any drawing, requirements and measurement comparisons. Preserve the receipt and note the [profile's coverage](../../references/compatibility.md). Use a separately prepared runtime when testing a cold installation. Leave other studies and their CAD servers alone.

## Deliver

When prototype data exists, identify the as-built unit, substitutions, test conditions, method and uncertainty. Compare readings to predictions and record unexplained differences. For a first build, name the measurement that could change the decision and where to take it.

Link the selected revision, rebuild instructions, results and unresolved requirements. Distinguish measurements made now, supplied reports, planned tests and approvals. A failed design can be useful as a documented review result. Never call it ready for release.

Inspect the whole bundle for private source, licensed data, supplier terms, credentials, personal paths and viewer tokens. Separate the internal rebuild package from a supplier subset. Keep requests local until authorized to share the specific files. Obtain separate authorization for purchases and external release changes.
