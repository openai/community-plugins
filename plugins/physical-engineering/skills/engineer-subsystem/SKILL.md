---
name: engineer-subsystem
description: Design mechanical parts and assemblies. Author KiCad circuits or work with Altium Designer projects, schematics and PCB exports. Check fit, revise parts and trace a sourced BOM.
---

# Engineer a subsystem

For a board alone, start in the requested editor. Use the [Altium workflow](../../references/altium.md) for Designer and the [circuit tools](../../references/circuit-authoring.md) for KiCad. Confirm the source of truth if both projects exist. The assembly runtime is needed only for mechanical work and assembly outputs.

## Design a complete assembly

Set `PE_PLUGIN` to the absolute installed plugin root, two directories above this skill directory. Work in the user's project directory. Follow the [assembly guide](../../references/assembly-designs.md) to prepare the pinned runtime once.

For a new design, start with an empty recipe directory. Establish the parts, interfaces and acceptance limits with the user. Author the CAD generator, inspection requirements, parts catalog, board notes and handoff described in the guide. Cite manufacturer dimensions, distinguish measurements from assumptions, and include any native board sources with their provenance. Then build into a fresh directory.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-build "$PWD/my-design" "$PWD/first-take"
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-verify "$PWD/first-take"
```

For electronics, follow [the integrated workflow](../../references/product-workflow.md). Respect the requested editor and existing project. If both formats are present, identify the authoritative revision before changing either.

- For Altium Designer or `.PrjPcb`, `.SchDoc` and `.PcbDoc`, follow the [Altium workflow](../../references/altium.md). Start with a document inventory. Discover available Designer MCP tools, confirm the active project and variant, then compare actual pin membership before and after a requested edit. Use the guarded route preview only within its limits. If Designer is unavailable, work from supplied files and identify the next native step. Never silently convert projects.
- For KiCad or a new design without an editor preference, use the [native circuit tools](../../references/circuit-authoring.md) and [KiCad checks and exports](../../references/board-design.md).

Inspect the populated STEP in its installed pose using [assembly-fit](../../references/fit.md). Keep failed candidates. Trace the exact parts into the [purchasing workbook](../../references/procurement.md). Keep quotes local until the user authorizes disclosure.

Open the generated viewer and return the editable CAD, BOM, native sources and measured results. Distinguish a fresh design, a rebuild and a saved router replay. Use the same workflow on an unrelated product without borrowing example dimensions.

Use a reference when the user requests one. The following are independent starting points. The first two copy editable examples. The last builds the supplied [Whoop 65](../../references/whoop-65.md) unchanged.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-init "$PWD/enclosure" --from sensor-enclosure
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-init "$PWD/aircraft" --from whoop-65
python3 "$PE_PLUGIN/scripts/engineering.py" whoop-demo "$PWD/Whoop 65"
```

## Design a single part or the two-part module

Use the following study workflow for a custom mechanical part or the two-part drone module.
Read [the brief](../../references/brief-template.md) and
[compatibility](../../references/compatibility.md). Set `PE_PLUGIN` as above, and
set `PE_STUDY` to the absolute study directory. Export `PE_RUNTIME` for the study commands.

```sh
export PE_RUNTIME="${PE_RUNTIME:-$HOME/.cache/physical-engineering/runtime}"
```

## Establish the study

1. Resolve the user's goal, interfaces, material assumptions and acceptance
   limits. Record unresolved requirements. Choose `mechanical-part` for a custom
   single-solid part with supported measurements, or `drone-module` only for the
   two-part example. Do not force a new project into the drone dimensions.
2. Use `python3 "$PE_PLUGIN/scripts/engineering.py" --help`. New studies need an
   empty directory. Resume existing studies with `python3 "$PE_PLUGIN/scripts/engineering.py" resume "$PE_STUDY"`. `study.json`
   is authoritative and `context.md` is a generated summary.
3. Check Python 3.14 and `PE_RUNTIME`. If needed, explain the dependency download
   and use `python3 "$PE_PLUGIN/scripts/engineering.py" setup --runtime "$PE_RUNTIME"` in an authorized location. Preserve existing CAD
   installations and respect host permissions.
4. For a custom part, follow the [model and requirements contract](../../references/custom-part.md),
   then run `python3 "$PE_PLUGIN/scripts/engineering.py" init "$PE_STUDY" --profile mechanical-part --requirements "$PWD/requirements.json"`. Omitting
   the file provides a sensor plate starter. Save the functional brief and
   unresolved requirements in `src/brief.md` so handoffs retain them. Use `python3 "$PE_PLUGIN/scripts/engineering.py" init "$PE_STUDY" --profile drone-module`
   for the [drone brief](../../references/drone-brief.md).

## Author and revise

Implement the accepted brief in the study's `src/model.py` and export source.
The generic starter constructs a plate; replace it for another shape. Keep its
export contract. Use the separately installed Text-to-CAD authoring/viewing
capabilities for CAD work. Inspect externally supplied Python before execution.

Run `python3 "$PE_PLUGIN/scripts/engineering.py" build "$PE_STUDY"`, then use `verify-engineering-design`. Model declarations and
rendered appearance are not acceptance measurements. A property unsupported by
the checker needs a separate measurement method; retain it as unresolved.

For a custom part, save revised requirements, set `REASON` to the reason for the change and run
`python3 "$PE_PLUGIN/scripts/engineering.py" change "$PE_STUDY" --requirements "$PWD/revised-brief.json" --reason "$REASON"`. For the drone example, use
`--battery B` or `--frame-pitch-x 110`. Never edit the installed checker or weaken
acceptance limits to make geometry pass. A changed requirement does not update
old geometry: verify it first, retain the actual result, then revise and build.

Keep failed runs. Routine repairs within the brief need no further approval;
conflicting requirements need an explicit decision before alteration. Record
real interventions; unknown usage or cost stays unknown.

## Return

Summarize the selected profile/run, requirement revision, measured results and
next action. Show the actual CAD view when available. Use
`prepare-engineering-handoff` to regenerate deliveries. Distinguish the measured
geometry from unresolved manufacturing, structural and other physical checks.
