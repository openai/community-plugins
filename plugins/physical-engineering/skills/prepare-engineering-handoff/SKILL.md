---
name: prepare-engineering-handoff
description: Package an assembly or CAD study with source, measurements, KiCad or Altium board files and BOM. Rebuild the handoff in a fresh directory and compare results.
---

# Prepare an engineering handoff

For an Altium board alone, go directly to [capture and verification](../../references/altium.md). Preserve the project and selected variant, keep the reviewed manifest digest separately and list pending native checks. Skip assembly commands unless an assembly is requested.

## Multi-part assembly

Set `PE_PLUGIN` to the absolute installed root, two directories above this skill directory. Follow the [assembly guide](../../references/assembly-designs.md) for one-time runtime setup. From the workspace, use the user's authored recipe and fresh delivery directories.

For electronics, follow the [product handoff](../../references/product-workflow.md). Keep the project, exports, installed pose and remaining tests together. Use [KiCad verification](../../references/board-design.md) for KiCad. For Altium, [capture one saved revision and variant](../../references/altium.md), preserve its original exports and native reports, and bind the snapshot using `altium` in the [procurement breakdown](../../references/procurement.md). Document unresolved library dependencies and native checks. Recheck quantities and link the exact revision to supplier evidence. Stop at the draft request unless the user authorizes sending the selected files. Obtain separate authorization for an order.

```sh
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-build "$PWD/my-design" "$PWD/first-take"
python3 "$PE_PLUGIN/scripts/engineering.py" assembly-verify "$PWD/first-take"
sh "$PWD/first-take/rebuild.sh" "$PWD/rehearsal"
```

Present the regenerated viewer, board files when supplied, formatted workbook and measured results. Link each native board revision to its source and any ECAD checks actually run. If the user asks for the supplied aircraft, the [Whoop 65 guide](../../references/whoop-65.md) gives the reference command.

## Single part or two-part module

Set `PE_STUDY` to the selected study directory.
Read [compatibility](../../references/compatibility.md) for the profile's scope.

1. Run `python3 "$PE_PLUGIN/scripts/engineering.py" resume "$PE_STUDY"` and confirm active requirements and the selected run. Retain failed
   evidence; failed/unknown required checks block handoff.
2. Run `python3 "$PE_PLUGIN/scripts/engineering.py" handoff "$PE_STUDY"`. It rebuilds source and rechecks actual STEP/STL exports
   before packaging requirements, measurements, BOM and rebuild instructions.
   The drone profile also generates and checks its dimensioned PDF and assembly
   notes. The generic profile does not promise an engineering drawing.
3. Inspect the delivered geometry and any PDF. Trace each changed requirement to
   its measurement and exact file. Report solid-density mass separately from
   purchased components and unresolved physical requirements.
4. Execute `sh "$PE_STUDY/handoff/reproduce.sh" "$PWD/rebuilt-study"` with `PE_RUNTIME` set.
   Use a separate runtime too when qualifying a
   cold installation. Inspect received executable source before running it;
   hashes detect changed files but do not establish trust in the author.
5. Compare the new measurements within recorded tolerances and retain the
   receipt. Report what ran and any differences. Preserve original studies;
   never stop another study's CAD server.

State missing validation honestly. An automated rebuild does not establish a
physical assembly or a successful installed-Codex session. Demo recording and
facilitator exercises are optional companion activities, not prerequisites for
using this plugin on another project.

Before sharing evidence, inspect for private inputs, personal paths, credentials
and token-bearing viewer URLs. Publish or send only within the user's authorized
scope. A local engineering handoff and a plugin release are separate actions.
