# Use simulation to answer a design question

Start with the [decision and interface](handoffs.md). Record the baseline, proposed change, operating conditions, quantity to measure, units and acceptance rule before running. If no limit exists, report a comparison and leave acceptance open.

[Compare two flights on Lantern 65 Studio](lantern-65-studio/README.md#3-compare-two-simulations). Rescore the supplied MuJoCo and Isaac Sim measurements, then decide whether a shorter recovery deadline requires another run.

## Lantern 65 in Isaac Sim on Brev

[![Lantern 65 flying through the yellow ring](../assets/lantern-course.jpg)][preview]

**[30 s preview][preview]** · [Uncut wide shot · 16.4 s][wide]

Four rings, one roll and a landing on the pad.

[preview]: https://github.com/openai/community-plugins/raw/c3f8d59e38918bea19311499dae148a167b8c1f6/docs/media/physical-engineering/lantern-65-studio/lantern-65-course.mp4
[wide]: https://github.com/openai/community-plugins/raw/c3f8d59e38918bea19311499dae148a167b8c1f6/docs/media/physical-engineering/lantern-65-studio/lantern-65-uncut.mp4

## Choose the simplest useful check

- For a clearance, start with [installed solids and travel](fit.md). For a power budget, a [small calculation](tool-exchange.md#keep-an-export-or-analysis-tied-to-its-inputs) may answer the question.
- For an existing solver project, preserve its native inputs, settings and scripts. Inspect supplied and generated code, dependencies and side effects before execution. A supplied report can support review. Identify which results you reproduced.
- For a new analysis, write editable model preparation, execution and measurement code in the user's project. Use the requested solver when available. For dynamics, see the [MuJoCo](simulation/mujoco.md) and [Isaac Sim](simulation/isaac-sim.md) runtime checks. Each diagnostic checks one installation. Qualify the project model separately.
- If execution needs another workstation, prepare the native entry point and dependencies where possible. Mark unrun steps, missing inputs and the exact next command. Keep unrelated design work moving.

## Check what the solver sees

Trace the quantity of interest from the source to the loaded model. Check units, frame, a known dimension and an asymmetric location where applicable. Read back a relevant property such as mass, material, constraint, supply voltage or signal assignment. Document simplifications and distinguish measured values from estimates.

Predict one outcome independently and introduce a deliberate fault in a copy that the check should catch. For example, a simplified collision shape can fill a real aperture. Verify both a blocked path and a clear one against CAD. For a circuit, check polarity and a known operating point. Check sensitivity to mesh or time step when it could change the decision.

## Run and preserve the evidence

1. Resolve external assets, libraries and configuration. Stage the permitted inputs in a fresh snapshot and verify their hashes against the selected revision. Run from that copy with a new output directory. Record the exact commands, environment, versions and settings needed to repeat the experiment.
2. Save logs and raw measurements, including failures. Check that the snapshot stayed intact and compare the current sources again. If the sources advanced, keep the result tied to the revision tested. Reject a run that mixed revisions.
3. [Record the file relationships](tool-exchange.md#keep-an-export-or-analysis-tied-to-its-inputs) for each export, preparation, run and decision. Connect source files to their snapshot copies, then use those same paths as inputs to the next record. Include scripts, effective settings and referenced assets. Record a reporting limit with the scoring step when it has no effect on execution.
4. Recompute the decision from raw evidence. Across solvers, match physical inputs, initial conditions, control logic and measurement definitions. Each engine advances its own state. Label playback separately. Compare in a common frame with agreed tolerances. Investigate the first difference before adjusting the model.

## Transfer and return

For remote work, check permission to share the selected files and use the target compute. Leave a local package if a host is unavailable. Include relative paths, input digests, exact launch instructions and expected outputs. Test from a relocated directory. Use the approved transfer channel. Verify returned input identities, logs and raw data before scoring locally.

[Return the findings](handoffs.md) to the owner of the affected feature or signal. Report three things separately.

| Question | Example |
| --- | --- |
| What ran? | The solver completed on the named host. Camera capture failed. |
| Which evidence is current? | The trace matches the recorded board and cover. A newer placement needs review. |
| What passed? | The original design met the clearance requirement. The revised design remains unknown. |

A successful process, matching hashes or a rendered view alone cannot establish a requirement. Keep physical tests and approvals explicit.
