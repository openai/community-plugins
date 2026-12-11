# Reviewing a Physical Engineering release

The installable [plugin](../plugins/physical-engineering/README.md) lives in
`plugins/physical-engineering/`. A sparse installation should be enough to
design a part, check exports from two tools, trace a purchased component and
rebuild an assembly. Tests, recordings and presentation dependencies live
outside the package.

## What to exercise

| Review question | Run | Evidence to inspect |
| --- | --- | --- |
| Can a clean board still fail in its assembly? | [Measure the Lantern 65 Studio outlines](media/physical-engineering/lantern-65-studio/fit/README.md). | Find eight clashes. Only the rounded outline changes status when the frame limit rises from 0.50 to 0.60 mm. |
| Can another session check a simulation decision? | [Rescore the Studio flights](../plugins/physical-engineering/references/lantern-65-studio/README.md#3-compare-two-simulations). | Recompute sustained recovery from the supplied measurements. Report native solver execution separately. |
| Can another editor supply the geometry? | [Inspect independent STEP exports](../plugins/physical-engineering/references/step-examples.md) and [measure installed clearance](physical-engineering-enclosure-runbook.md). | Named solids, units, placement, nearest points and the original acceptance limit. Scope results to the supplied exports and model coverage. |
| Does a supplier change affect assembly fit? | [Replace a handheld display](../plugins/physical-engineering/references/imported-assembly.md). | Part revision, specified thickness, failed gap and repeated check in the accepted assembly rebuild. |
| Would an old analysis still appear current? | [Record a script, inputs and output](../plugins/physical-engineering/references/tool-exchange.md), then change an input. | The check must detect changed bytes. Review solver assumptions, execution and result validity separately. |
| Can someone trace the electronics? | [Build the KiCad indicator](../plugins/physical-engineering/references/new-board/README.md) and review the [purchasing workflow](../plugins/physical-engineering/references/procurement.md). | Native project, electrical and layout reports, model coverage, designators, fitted quantities and supplier evidence for the selected revision. |
| Can someone reproduce the mechanical work? | [Build an assembly](../plugins/physical-engineering/references/assembly-designs.md) or [revise a single part](../plugins/physical-engineering/references/custom-part.md). | Editable source, actual exported geometry, retained failures, declared tolerances and a clean rebuild from the delivery. Report untested requirements. |

Use the [tool guide](../plugins/physical-engineering/references/tool-exchange.md)
to check the scope of each claim. For example, a successful fit using an
Onshape export says nothing about writing to the source document. Record the
exporting tool and revision. Cite a native run separately if claiming one.

## Simulation and handoff checks

Use the [qualification brief](../tests/physical-engineering/support/simulation/qualification.md) with a sparse installation. Record the commit, host, versions, skips and any manual corrections. Check an existing study and run ordinary CAD and board work with both solver settings unset.

- Check MuJoCo and Isaac Sim separately against the analytic force cases. Require native PhysX state and inspect both timestamped RTX images on Brev before claiming Isaac Sim qualification. Keep the change in draft while that evidence is missing.
- Follow a moved connector from a verified board through the affected CAD and motion results. Require blocked and clear runs, an independent replay and a limit-only change that reuses the trace.
- Withhold a solver and remove a required asset in separate trials. Check that each open requirement remains visible. Review a supplied static analysis without introducing a dynamics runtime.

## Upgrade checks

- Run [Pip](physical-engineering-demo-runbook.md) from an empty folder.
  Confirm that the actual front left blade clips the board at 36° in the
  first layout. Check all four revised sweeps, the closest part and the
  open hardware assumptions. In the viewer, check that the eyes face you
  and the board separates from its hood in the exploded view.
- For assemblies with nested solids, recheck earlier gap decisions using the
  current verifier. A buried component must fail a positive clearance limit.
- New `init` studies default to `mechanical-part`. Select
  `--profile drone-module` explicitly for the historical two-part exercise.
  Rebuild archived work with the tools shipped in its handoff.
- Review every file under an assembly recipe's `inputs/`. To include this
  directory, set top-level `"include_inputs": true` in `assembly.json`.
  Otherwise move it outside the recipe. Check the delivered
  `source/design/inputs/` and inventory before sharing. This option applies
  to assembly delivery. Standalone exchange records work independently.
- Distinguish a missing model, a failed measurement and a skipped native test.
  A clean geometry report covers only the parts and conditions it measured.

## Run the checks

Use the [test guide](../tests/physical-engineering/README.md) to prepare the
pinned runtime and configure KiCad. From the repository root, run the following
with `PE_RUNTIME` set. Enable `PE_TEST_FILM=1` for the full design rebuild.

```sh
export PE_PYTHON="$PE_RUNTIME/bin/python"
npm run validate:marketplace
npm run test:physical-engineering
npm run test:marketplace:runner
npm run validate
```

The [plugin workflow](../.github/workflows/physical-engineering.yml) runs the
same master suite sequentially on Node 22.19, 24 and 26. The first run adds
KiCad 9.0.2 and the full rebuild. The job checks tracked package files and
audits pinned dependencies. Record the commit, runtime, host and skips.
Install that revision into a clean Codex profile and confirm all three skills
load in a new chat. Inspect the viewer, workbook and any drawings separately.

## Review the delivery and publication

Check the [permissions](../plugins/physical-engineering/README.md#permissions),
[third-party notices](../plugins/physical-engineering/THIRD_PARTY_NOTICES.md) and any supplied scripts. Review executable source before
running it. Hashes let reviewers check consistency. They cannot authenticate
an author or determine whether a design is safe. PLM records, internal prices,
licensed models and analysis inputs may have different sharing restrictions.

A single-part study stages the handoff before promotion. An interrupted rename
can leave the prior handoff under `handoff-previous-*`. Preserve it for recovery.

Use current CI and the [publication checklist](review-and-publish.md) for
merge decisions. [Example recordings](media/physical-engineering/README.md)
and [archived rebuild reports](physical-engineering-assembly-rebuilds.md)
describe their own revisions. Physical tests, manufacturing approval and
official Plugins Directory submission each require independent review.
