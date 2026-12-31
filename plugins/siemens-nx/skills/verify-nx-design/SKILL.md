---
name: verify-nx-design
description: Check enclosure clearance and interference for a Siemens NX export or Port Shift example. Remeasure STEP solids locally or reconcile Physical Engineering fit reports with the original request.
---

# Verify an NX design

Use the [exchange guide](../../references/handoff.md) for exact commands. Establish the required clearance, named revisions, units, solid counts and common coordinate frame. Record an asymmetric datum and the expected population of the board. A screenshot, bounding box or bare board cannot establish component clearance.

1. For Port Shift, call `nx_review_example` for the supplied record. For a fresh measurement, call `nx_prepare_example` with one case. For actual NX output, use `nx_prepare_handoff` with the completed operation ID and the already placed board's filename, original SHA-256, revision, solid count and minimum. For two owner-supplied STEP files, use `nx_prepare_step_pair` with the identifiers, revisions, counts and hashes for both files. Set `placed` only after confirmation. Keep the request digest separate from the review. Do not silently transform inputs or reuse a result from another board.
2. Run `nx_check_fit` with `review_id` and `request_sha256` when the optional local OCP runtime is configured. Otherwise use the Physical Engineering `assembly-fit` workflow with the same inputs and minimum if available, or hand the self-contained review to another workstation. For an existing report, use `nx_verify_handoff` or `node runtime/cli.mjs verify DIRECTORY ORIGINAL_DIGEST`. This checks supplied evidence. It does not remeasure.
3. Report solid coverage, the closest pair and coordinates, minimum gap, common volume, requirement, decision and evidence paths. Positive common volume fails. Contact at a positive limit fails even with zero volume. A missing measurement, changed input, incomplete import or inconsistent report leaves the result unknown. Separate nominal static clearance from tolerances, insertion, travel, fastener access and physical fit.
4. Keep a passing design unchanged unless there is another requirement. On failure, locate the limiting feature and return a concrete proposal to the source owner. For an authorized NX change, use [Modify an NX Design](../modify-nx-design/SKILL.md), preserve the original review and repeat in a new directory with the identical board, pose and limit.
5. For two measured, single-solid enclosures use `nx_compare_revisions` with each review ID and its original request SHA-256. Report removed **and** added regions separately from board interference. Added material prevents rework by removal alone. Zero added material cannot establish manufacturability. Keep the comparison with both fit records.

For a fresh standalone Port Shift study, measure `shifted`, `contact`, `limit`, `corrected` and `wide` with the same Board B. Compare each alternative to `shifted`. Board A is a baseline only. The [one-command study](../../examples/port-shift/README.md#reproduce-it) creates the full review in a fresh directory without NX or Physical Engineering.

Label the evidence as a packaged reference, new STEP measurement, checked supplied report or reopened NX candidate. Include skipped checks. A successful export or matching hash alone does not establish fit.
