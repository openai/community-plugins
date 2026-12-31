// Run only on an opted-in Windows desktop. No injected runner or saved fit input.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import {
  diagnostic, fresh, jsonFile, newId, packageRoot, parseJSON, read, requireThat,
  sha256, subdir, write, writeJSON,
} from "../../runtime/files.mjs";
import { Native } from "../../runtime/native.mjs";
import { registry, version } from "../../runtime/tools.mjs";

const near = (x, y, tolerance = 0.001) => Number.isFinite(x) && Math.abs(x - y) <= tolerance;
const match = (actual, expected) => actual.length === expected.length && expected.every((v, i) => near(actual[i], v));
const example = path.join(packageRoot, "examples", "port-shift");
const compareScript = path.join(packageRoot, "runtime", "compare_solids.py");
const native = new Native();
const tools = registry(native);

export function checkPanel(snapshot, center) {
  assert.equal(snapshot.body_count, 1);
  assert.equal(snapshot.feature_count, 7);
  assert.ok(match(snapshot.bounds_mm, [-24, 0, -10, 24, 2, 10]), "Unexpected panel envelope");
  const expression = snapshot.expressions.find(e => e.name === "port_center_x");
  assert.equal(expression?.editable, true);
  assert.equal(expression.value_mm, center);
  const left = center - 6.5, right = center + 6.5;
  const walls = [
    ["x", [left, 0, -4, left, 2, 4]], ["x", [right, 0, -4, right, 2, 4]],
    ["z", [left, 0, -4, right, 2, -4]], ["z", [left, 0, 4, right, 2, 4]],
  ];
  for (const [axis, box] of walls) {
    assert.ok(snapshot.planar_faces.some(f => f.axis === axis && match(f.bounds_mm, box)),
      "The reopened aperture differs from its required position or size");
  }
  const surfaces = [[-12, 6, 1, 0, 2]];
  for (const x of [-19, 19]) surfaces.push([x, 0, 1.6, 0.6, 2], [x, 0, 2.8, 0, 0.6]);
  for (const x of [-21, 21]) for (const z of [-7, 7]) surfaces.push([x, z, 3, 0, 2]);
  for (const [x, z, r, low, high] of surfaces) {
    assert.ok(snapshot.protected_cylinders.some(c => match(c.axis, [0, 1, 0])
      && match(c.center_mm, [x, 0, z]) && near(c.radius_mm, r) && match(c.span_mm, [low, high])),
    "The reopened bores, counterbores, datum or corner rounds differ from the drawing");
  }
}

function getManifest(operation, center) {
  assert.equal(operation.state, "completed");
  const folder = operation.folder;
  const file = path.join(folder, "nx-manifest.json");
  const manifest = jsonFile(file);
  assert.equal(sha256(read(file)), operation.manifest_sha256);
  assert.equal(sha256(read(path.join(folder, "candidate.prt"))), operation.candidate_sha256);
  assert.equal(sha256(read(path.join(folder, "enclosure.step"))), operation.step_sha256);
  assert.equal(manifest.operation_id, operation.operation_id);
  assert.equal(manifest.operation, center === 0 ? "fixture" : "edit");
  assert.equal(manifest.native_reopened, true);
  assert.equal(manifest.clean_on_reopen, true);
  assert.equal(manifest.candidate_sha256, operation.candidate_sha256);
  assert.equal(manifest.step_sha256, operation.step_sha256);
  checkPanel(manifest.snapshot, center);
  return manifest;
}

// A recentered aperture changes no net volume. Compare both Boolean differences
// as well as total volume to catch moved holes or a mirrored panel.
export function checkReference(shape, nominal, actualHash) {
  assert.equal(shape.before_sha256, nominal.sha256, "Reference panel digest changed");
  assert.equal(shape.after_sha256, actualHash, "Exported panel digest changed");
  assert.ok(Number.isFinite(nominal.volume_mm3) && nominal.volume_mm3 > 0
    && near(shape.before_volume_mm3, nominal.volume_mm3, 0.01)
    && near(shape.after_volume_mm3, nominal.volume_mm3, 0.01), "Panel volume differs from its reference");
  assert.ok([shape.removed_mm3, shape.added_mm3].every(x => Number.isFinite(x) && x >= 0)
    && shape.removed_mm3 + shape.added_mm3 <= 0.01, "NX STEP differs from the required placed panel");
}

export function checkDelta(comparison) {
  // The XZ opening moves right. Only the two strips at its old edges may change.
  for (const [kind, expected] of [
    ["removed", [6.5, 0, -4, 8.5, 2, 4]],
    ["added", [-6.5, 0, -4, -4.5, 2, 4]],
  ]) {
    const regions = comparison[kind + "_regions"];
    assert.equal(comparison[kind + "_count"], 1);
    assert.equal(regions.length, 1);
    assert.ok(near(comparison[kind + "_mm3"], 32, 0.01)
      && near(regions[0].volume_mm3, 32, 0.01) && match(regions[0].bounds_mm.flat(), expected),
    "Expected one 2 × 2 × 8 mm strip of " + kind + " material at the opening");
  }
}

function compareReference(operation, folder, center) {
  const key = center === 0 ? "step/panel-a.step" : "step/panel-b.step";
  const nominal = jsonFile(path.join(example, "cases.json")).files[key];
  const reference = path.join(example, key);
  const panel = path.join(folder, "exchange", "enclosure.step");
  assert.equal(sha256(read(reference)), nominal.sha256);
  assert.equal(sha256(read(panel)), operation.step_sha256);
  const comparison = spawnSync(native.env.SIEMENS_NX_FIT_PYTHON,
    ["-I", "-B", compareScript, reference, panel],
    { shell: false, cwd: packageRoot, windowsHide: true, timeout: 300000 });
  assert.equal(comparison.status, 0, "The independent STEP comparison could not finish");
  const shape = parseJSON(comparison.stdout);
  checkReference(shape, nominal, operation.step_sha256);
  return { ...shape, reference: key, matches: true };
}

async function measure(operation, board, center) {
  const review = await tools.call("nx_prepare_handoff", { operation_id: operation.operation_id,
    ...board, board_revision: "B", board_solids: 17, minimum_mm: 0.5, placed: true });
  assert.equal(review.status, "unknown");
  const keys = { review_id: review.review_id, request_sha256: review.request_sha256 };
  const fit = await tools.call("nx_check_fit", keys);
  const check = await tools.call("nx_verify_handoff", keys);
  assert.equal(check.status, fit.status);
  assert.equal(check.kind, "nx-export");
  assert.equal(check.board_sha256, board.board_sha256);
  assert.equal(check.board_revision, "B");
  assert.equal(check.enclosure_sha256, operation.step_sha256);
  assert.equal(check.output_digests_verified, true);
  assert.equal(check.solid_pairs, 17);
  assert.deepEqual(check.limiting_pair, ["fixed", "moving/J1[1]"]);
  assert.deepEqual(check.expected_solids, [1, 17]);
  assert.equal(check.minimum_mm, 0.5);
  assert.equal(check.status, center === 0 ? "fail" : "pass");
  assert.equal(check.overlap_count, center === 0 ? 1 : 0);
  assert.ok(near(check.pairwise_overlap_mm3, center === 0 ? 4 : 0, 0.01), "Unexpected common volume");
  assert.ok(near(check.measured_mm, center === 0 ? 0 : 1.5), "Unexpected installed gap");

  const shape = compareReference(operation, review.folder, center);
  return { ...keys, ...check, shape, operation_id: operation.operation_id,
    fit_sha256: sha256(read(path.join(review.folder, "fit", "fit.json"))) };
}

function changeRecord({ before, after, comparison, nx_version, board_sha256, disposition }) {
  function row(label, review) {
    const operation = "../../operations/" + review.operation_id + "/";
    const fit = "../../reviews/" + review.review_id + "/fit/";
    const overlap = review.overlap_count
      ? "[" + review.pairwise_overlap_mm3.toFixed(2) + "](" + fit + "interference.step)" : "0.00";
    return "| " + label + " | [Part](" + operation + "candidate.prt) · [STEP](" + operation +
      "enclosure.step) | [Assembly](" + fit + "fit.step) | [" + review.status.toUpperCase() + "](" +
      fit + "fit.json) | " + review.measured_mm.toFixed(2) + " | " + overlap + " |";
  }
  return [
    "# Board B · panel change review",
    "",
    disposition,
    "",
    "NX " + nx_version + " · port_center_x from 0 to +2 mm · minimum clearance 0.50 mm",
    "",
    "| Revision | Panel | Fit model | Decision | Gap (mm) | Overlap (mm³) |",
    "| --- | --- | --- | --- | ---: | ---: |",
    row("Original fixture", before),
    row("Reopened candidate", after),
    "",
    "Both checks used the same 17-solid Board B. J1 limited the fit. The 13 × 8 mm opening moved right.",
    "The [solid difference](comparison.json) shows " + comparison.removed_mm3.toFixed(2) +
      " mm³ removed on the right and " + comparison.added_mm3.toFixed(2) + " mm³ restored on the left.",
    "The outside envelope, bores, counterbores and indexing hole were preserved.",
    "",
    "Board B SHA-256  " + board_sha256,
    "",
    "Require the [completion record](completed.json) for this run. NX authored and reopened the panels.",
    "Open CASCADE measured static STEP geometry. Manufacturing tolerances, insertion and hardware fit remain unverified.",
    "",
  ].join("\n");
}

async function qualify() {
  requireThat(process.env.NX_REQUIRE_LIVE === "1" && process.platform === "win32",
    "Live qualification requires NX_REQUIRE_LIVE=1 on a licensed Windows desktop.");
  requireThat(process.argv.length === 2, "This example accepts no arguments and only uses its synthetic fixture.");
  const status = await tools.call("nx_status", {});
  requireThat(status.runner_verified && status.workspace_configured && status.native_edits_enabled
    && status.fit_interpreter_configured, "Configure the licensed runner, workspace, edit opt-in and fit interpreter.");
  const root = native.root(), runId = newId();
  const output = fresh(path.join(subdir(root, "qualification", true), runId));
  const record = (name, data) => writeJSON(path.join(output, name + ".json"), data);
  const part = "qualification-" + runId + ".prt", board = "qualification-" + runId + ".step";
  const start = { run_id: runId, plugin_version: version, node: process.version, windows: os.release(),
    runner_sha256: native.env.SIEMENS_NX_RUNNER_SHA256.toLowerCase(),
    journal_sha256: sha256(read(path.join(packageRoot, "runtime", "nx_journal.py"))),
    started_at: new Date().toISOString(), part, board };
  record("started", start);
  console.log("Retaining qualification evidence in", output);

  let phase = "fixture";
  try {
    const inputs = subdir(root, "inputs", true);
    const sourcePath = path.join(inputs, part), boardPath = path.join(inputs, board);
    const boardBytes = read(path.join(example, "step", "board-b.step"));
    const boardHash = sha256(boardBytes);
    const boardRecord = jsonFile(path.join(example, "cases.json")).files["step/board-b.step"];
    assert.equal(boardHash, boardRecord.sha256);
    assert.equal(boardRecord.solid_count, 17);
    const fixture = await tools.call("nx_create_fixture", {});
    record("fixture", fixture);
    const before = getManifest(fixture, 0);
    const pristine = read(path.join(fixture.folder, "candidate.prt"));
    write(sourcePath, pristine);
    write(boardPath, boardBytes);
    const unchanged = () => {
      assert.ok(read(sourcePath).equals(pristine), "Original native input changed");
      assert.ok(read(boardPath).equals(boardBytes), "Board input changed");
      assert.ok(read(path.join(fixture.folder, "candidate.prt")).equals(pristine), "Original fixture changed");
    };
    phase = "inspect";
    const inspected = await native.inspect(part);
    assert.equal(inspected.source_sha256, fixture.candidate_sha256);
    assert.deepEqual(inspected.snapshot, before.snapshot);
    const pair = { board, board_sha256: boardHash };
    const change = { part, expression: "port_center_x", expected_mm: 0, value_mm: 2 };
    await assert.rejects(tools.call("nx_plan_change", { ...change, expected_mm: -1 }),
      /Unexpected old expression value/);
    unchanged();
    record("inspection", { ...inspected, stale_value_rejected: true });
    phase = "original-fit";
    const initial = await measure(fixture, pair, 0);
    record("original-fit", initial);
    console.log("Board B interferes with the original panel. J1 overlap (mm³)", initial.pairwise_overlap_mm3);

    phase = "operator-refusal";
    const first = await tools.call("nx_plan_change", change);
    assert.equal(first.source_sha256, fixture.candidate_sha256);
    assert.deepEqual(first.change, { expression: change.expression, expected_mm: 0, value_mm: 2 });
    record("decline-plan", first);
    console.log("First prompt — choose No. Check the operation and original SHA-256.", first);
    await assert.rejects(tools.call("nx_apply_change", { operation_id: first.operation_id }),
      /confirmation_declined/);
    const refused = await tools.call("nx_operation_status", { operation_id: first.operation_id });
    assert.equal(refused.state, "failed");
    assert.match(refused.reason, /confirmation_declined/);
    unchanged();
    record("declined", refused);

    phase = "authorized-change";
    const plan = await tools.call("nx_plan_change", change);
    assert.equal(plan.source_sha256, fixture.candidate_sha256);
    assert.deepEqual(plan.change, first.change);
    assert.notEqual(plan.operation_id, first.operation_id);
    record("edit-plan", plan);
    console.log("Second prompt — verify the plan below and choose Yes for the isolated fixture.", plan);
    const result = await tools.call("nx_apply_change", { operation_id: plan.operation_id });
    record("edit", result);
    const after = getManifest(result, 2);
    assert.equal(after.source_sha256, fixture.candidate_sha256);
    assert.deepEqual(after.change, plan.change);
    assert.notEqual(after.candidate_sha256, after.source_sha256);
    assert.equal(after.nx_version, before.nx_version);
    assert.deepEqual(after.snapshot.protected_cylinders, before.snapshot.protected_cylinders);
    await assert.rejects(tools.call("nx_apply_change", { operation_id: plan.operation_id }), /already consumed/);
    unchanged();

    phase = "corrected-fit";
    const corrected = await measure(result, pair, 2);
    record("corrected-fit", corrected);
    phase = "compare-revisions";
    const comparison = await tools.call("nx_compare_revisions", {
      before_review_id: initial.review_id, before_request_sha256: initial.request_sha256,
      after_review_id: corrected.review_id, after_request_sha256: corrected.request_sha256,
    });
    record("comparison", comparison);
    assert.equal(comparison.before_sha256, fixture.step_sha256);
    assert.equal(comparison.after_sha256, result.step_sha256);
    checkDelta(comparison);
    for (const review of [initial, corrected]) {
      const folder = subdir(subdir(root, "reviews"), review.review_id);
      assert.equal(sha256(read(path.join(subdir(folder, "fit"), "fit.json"))), review.fit_sha256);
    }
    unchanged();
    getManifest(fixture, 0);
    getManifest(result, 2);
    const outcome = { ...start, finished_at: new Date().toISOString(), nx_version: after.nx_version,
      result: "pass", original_unchanged: true, stale_value_rejected: true, declined_edit_rejected: true,
      replay_rejected: true, board_sha256: boardHash, change: plan.change,
      before: initial, after: corrected, comparison,
      disposition: "New panel candidate only. The shift restores material and cannot be made by removing stock alone.",
      scope: "One editable synthetic panel on this NX build, with the placed board B and a 0.5 mm minimum." };
    write(path.join(output, "change-review.md"), changeRecord(outcome));
    record("completed", outcome);
    console.log("Reopened candidate with Board B. J1 clearance (mm)", corrected.measured_mm);
    console.log("Material removed and added (mm³)", comparison.removed_mm3, comparison.added_mm3);
    console.log(outcome.disposition);
    console.log("Licensed panel test passed. Open", path.join(output, "change-review.md"));
  } catch (error) {
    record("failed", { phase, at: new Date().toISOString(),
      reason: error instanceof assert.AssertionError ? error.message.slice(0, 500) : diagnostic(error) });
    throw error;
  }
}

// Importing the geometry checks must never start an NX process.
if (import.meta.main ?? (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url)) {
  try {
    await qualify();
  } catch (error) {
    console.error(error instanceof assert.AssertionError ? error.message : diagnostic(error));
    process.exitCode = 1;
  }
}
