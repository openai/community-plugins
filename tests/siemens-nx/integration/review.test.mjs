import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { sha256, writeJSON } from "../../../plugins/siemens-nx/runtime/files.mjs";
import { example, exampleHandoff, verify } from "../../../plugins/siemens-nx/runtime/review.mjs";
import { delta, harness, readJSON, repo, cad, scratch } from "../support/harness.mjs";

test("analytic controls distinguish true overlap, contact, equality and no-change", () => {
  const cases = Object.fromEntries(example().results.map(row => [row.id, row]));
  assert.equal(cases.baseline.measured_mm, 1.5);
  assert.equal(cases.shifted.overlap_mm3, 4);
  assert.deepEqual(cases.shifted.decision, { action: "review", minimum_shift_mm: 1, recenter_shift_mm: 2, recentered_gap_mm: 1.5 });
  assert.equal(cases.corrected.measured_mm, 1.5);
  assert.equal(cases.contact.status, "fail");
  assert.equal(cases.contact.overlap_mm3, 0);
  assert.equal(cases.limit.status, "pass");
  assert.equal(cases.wide.decision.action, "keep");
  assert.equal(cases.wide.measured_mm, 1);
});

test("no report is unknown, two changed files with identical bounds are stale, and existing output is preserved", t => {
  const dir = path.join(scratch(t), "handoff");
  const result = exampleHandoff("shifted", dir);
  assert.equal(result.status, "unknown");
  assert.equal(verify(dir, result.request_sha256).files_match, true);
  assert.throws(() => verify(dir, "0".repeat(64)), /stale/);
  assert.throws(() => exampleHandoff("corrected", dir), { code: "EEXIST" });
  fs.writeFileSync(path.join(dir, "exchange/board.step"), cad("board-a"));
  assert.throws(() => verify(dir), /changed/);
  fs.writeFileSync(path.join(dir, "exchange/board.step"), cad("board-b"));
  fs.appendFileSync(path.join(dir, "evidence/nx-manifest.json"), " ");
  assert.throws(() => verify(dir), /stale/);
});

test("native receipts bind the reviewed export, omit unrelated expressions and require an explicit placed board", async t => {
  const { root, tools } = harness(t);
  const exported = await tools.call("nx_export", { part: delta.part });
  fs.writeFileSync(path.join(root, "inputs/b.step"), cad("board-b"));
  const args = { operation_id: exported.operation_id, board: "b.step", board_revision: "B",
    board_sha256: sha256(cad("board-b")), board_solids: 17, minimum_mm: 0.5, placed: true };
  for (const patch of [{ placed: false }, { board: "../b.step" }, { board_sha256: "a".repeat(64) }, { minimum_mm: -1 }])
    await assert.rejects(tools.call("nx_prepare_handoff", { ...args, ...patch }));
  const result = await tools.call("nx_prepare_handoff", args);
  const m = readJSON(path.join(result.folder, "evidence/nx-manifest.json"));
  assert.equal(m.operation_manifest_sha256, exported.manifest_sha256);
  assert.deepEqual(m.snapshot.expressions, []);
  assert.equal(m.kind, "nx-export");
  assert.deepEqual(fs.readdirSync(path.join(result.folder, "exchange")).sort(), ["board.step", "enclosure.step"]);
  assert.equal((await tools.call("nx_verify_handoff",
    { review_id: result.review_id, request_sha256: result.request_sha256 })).status, "unknown");
  fs.writeFileSync(path.join(exported.folder, "enclosure.step"), cad("panel-b"));
  await assert.rejects(tools.call("nx_prepare_handoff", args), /differs/);
  fs.appendFileSync(path.join(exported.folder, "nx-manifest.json"), " ");
  await assert.rejects(tools.call("nx_prepare_handoff", args), /identity/);
});

function supplied(t) {
  const { root, tools, env, jobs } = harness(t);
  fs.writeFileSync(path.join(root, "inputs/panel.step"), cad("panel-a"));
  fs.writeFileSync(path.join(root, "inputs/b.step"), cad("board-b"));
  return { tools, jobs, env, args: {
    enclosure: "panel.step", enclosure_revision: "A", enclosure_sha256: sha256(cad("panel-a")), enclosure_solids: 1,
    board: "b.step", board_revision: "B", board_sha256: sha256(cad("board-b")), board_solids: 17,
    minimum_mm: 0.5, placed: true,
  } };
}

test("supplied STEP works without an NX host, native receipt or permission to edit", async t => {
  const { tools, args, jobs, env } = supplied(t);
  delete env.SIEMENS_NX_ALLOW_EDIT;
  const result = await tools.call("nx_prepare_step_pair", args);
  assert.equal(result.kind, "supplied-step");
  assert.equal(result.status, "unknown");
  const manifest = readJSON(path.join(result.folder, "evidence/nx-manifest.json"));
  assert.equal(manifest.native_reopened, false);
  await assert.rejects(tools.call("nx_prepare_step_pair", { ...args, enclosure_sha256: args.board_sha256 }));
  await assert.rejects(tools.call("nx_prepare_step_pair", { ...args, enclosure: args.board, enclosure_sha256: args.board_sha256 }));
  assert.deepEqual(jobs, []);
});

// Build a deliberately minimal report double to exercise reconciliation even on
// a machine with just Node. Real solid coverage runs separately below and in Python.
test("report reconciliation rejects incomplete, stale, inconsistent or differently placed evidence", async t => {
  const { tools, args } = supplied(t);
  const { folder, request_sha256 } = await tools.call("nx_prepare_step_pair", { ...args, board_solids: 2 });
  const fit = path.join(folder, "fit");
  fs.mkdirSync(fit);
  fs.writeFileSync(path.join(fit, "fit.step"), cad("panel-a"));
  const base = {
    inputs: { fixed: { file: "enclosure.step", sha256: args.enclosure_sha256 }, moving: { file: "board.step", sha256: args.board_sha256 } },
    settings: { min_mm: 0.5, translate_mm: [0, 0, 0], rotate_deg: [0, 0, 0], sweep_radius_mm: null, radial_play_mm: 0, axial_play_mm: 0 },
    summary: { minimum_mm: 0.5, measured_mm: 1, overlap_count: 0, pairwise_overlap_mm3: 0, status: "pass" },
    pairs: [1, 2].map(i => ({ fixed: "fixed", moving: "moving", solid_indices: [1, i], distance_mm: i,
      closest_mm: [[0, 0, 0], [i, 0, 0]], intersections: [] })),
  };
  const report = path.join(fit, "fit.json");
  writeJSON(report, base);
  assert.equal(verify(folder, request_sha256).status, "pass");
  const collision = structuredClone(base);
  for (const pair of collision.pairs) {
    pair.distance_mm = 0;
    pair.closest_mm = [[0, 0, 0], [0, 0, 0]];
  }
  const bounds = [[6.5, 0, -2], [7, 2, 2]];
  collision.pairs[1].moving = "moving/J1[1]";
  collision.pairs[1].intersections.push({ volume_mm3: 4, bounds_mm: bounds });
  Object.assign(collision.summary, { measured_mm: 0, status: "fail", overlap_count: 1, pairwise_overlap_mm3: 4 });
  fs.writeFileSync(path.join(fit, "interference.step"), cad("panel-a"));
  fs.writeFileSync(report, JSON.stringify(collision));
  const failure = verify(folder, request_sha256);
  assert.equal(failure.limiting_pair[1], "moving/J1[1]");
  assert.deepEqual(failure.first_interference_bounds_mm, bounds);
  collision.pairs[1].intersections[0].bounds_mm.reverse();
  fs.writeFileSync(report, JSON.stringify(collision));
  assert.throws(() => verify(folder, request_sha256), /interference/);
  fs.unlinkSync(path.join(fit, "interference.step"));
  for (const mutate of [r => r.pairs.pop(), r => { r.pairs[1] = r.pairs[0]; }, r => { r.pairs[1].fixed = "extra"; },
    r => { r.summary.status = "fail"; }, r => { r.settings.min_mm = 0.1; }, r => { r.settings.rotate_deg[2] = 180; },
    r => { r.pairs[0].distance_mm = -1; }, r => { r.pairs[0].closest_mm[0][0] = 4; },
    r => { r.inputs.moving.sha256 = "a".repeat(64); }, r => { r.summary.measured_mm = 0; }]) {
    const bad = structuredClone(base);
    mutate(bad);
    fs.writeFileSync(report, JSON.stringify(bad));
    assert.throws(() => verify(folder, request_sha256));
  }
});

test("owner-supplied STEP goes through the installed OCP checker and detects altered output geometry",
  { skip: !process.env.SIEMENS_NX_FIT_PYTHON && "optional OCP interpreter unavailable" }, async t => {
    const { tools, args, env, jobs } = supplied(t);
    env.SIEMENS_NX_FIT_PYTHON = process.env.SIEMENS_NX_FIT_PYTHON;
    const { folder, review_id, request_sha256 } = await tools.call("nx_prepare_step_pair", args);
    const result = await tools.call("nx_check_fit", { review_id, request_sha256 });
    assert.equal(result.status, "fail");
    assert.deepEqual(result.first_interference_bounds_mm, [[6.5, 0, -2], [7, 2, 2]]);
    assert(Math.abs(result.pairwise_overlap_mm3 - 4) < 1e-7);
    assert.deepEqual(jobs, []);
    fs.appendFileSync(path.join(folder, "fit/interference.step"), " ");
    assert.throws(() => verify(folder, request_sha256), /digest/);
  });

test("a Physical Engineering CLI measurement of the portable handoff reconciles on the NX side",
  { skip: !process.env.NX_EXAMPLE_PE_RUNTIME && "optional Physical Engineering runtime unavailable" }, t => {
    const dir = path.join(scratch(t), "PE handoff");
    const initial = exampleHandoff("shifted", dir);
    const proc = spawnSync(process.env.NX_TEST_PYTHON || "python3", ["-B", path.join(repo, "plugins/physical-engineering/scripts/engineering.py"),
      "assembly-fit", "exchange/enclosure.step", "exchange/board.step", "fit", "--min-mm", "0.5",
      "--runtime", process.env.NX_EXAMPLE_PE_RUNTIME], { cwd: dir, timeout: 180000, encoding: "utf8" });
    assert.equal(proc.status, 2, proc.stderr);
    const result = verify(dir, initial.request_sha256);
    assert.equal(result.status, "fail");
    assert.equal(result.limiting_pair[1], "moving/J1[1]");
    assert(Math.abs(result.pairwise_overlap_mm3 - 4) < 1e-7);
  });

test("a substituted saved candidate cannot be represented as the reopened NX revision", async t => {
  const { root, tools } = harness(t);
  const receipt = await tools.call("nx_create_fixture", {});
  fs.writeFileSync(path.join(root, "inputs/b.step"), cad("board-b"));
  const args = { operation_id: receipt.operation_id, board: "b.step", board_revision: "B",
    board_sha256: sha256(cad("board-b")), board_solids: 17, minimum_mm: 0.5, placed: true };
  assert.equal((await tools.call("nx_prepare_handoff", args)).kind, "nx-export");
  fs.writeFileSync(path.join(receipt.folder, "candidate.prt"), "replaced");
  await assert.rejects(tools.call("nx_prepare_handoff", args), /candidate differs/);
});
