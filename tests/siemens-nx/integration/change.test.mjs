import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { sha256 } from "../../../plugins/siemens-nx/runtime/files.mjs";
import { cad, harness, plugin, readJSON, scratch } from "../support/harness.mjs";

const python = process.env.SIEMENS_NX_FIT_PYTHON;
const ocp = { skip: !python && "Optional standalone OCP interpreter" };
const pair = (a, b) => ({ before_review_id: a.review_id, before_request_sha256: a.request_sha256,
  after_review_id: b.review_id, after_request_sha256: b.request_sha256 });
const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-6, "Volume or clearance mismatch");

test("fixed Board B controls vary the cutout, including contact and the minimum", async t => {
  const { tools, jobs } = harness(t);
  const { results } = await tools.call("nx_review_example", {});
  const rows = Object.fromEntries(results.map(r => [r.id, r]));
  for (const [name, position, removed, added] of [
    ["shifted", 0, 0, 0], ["contact", 0.5, 8, 8], ["limit", 1, 16, 16],
    ["corrected", 2, 32, 32], ["wide", 0, 48, 0],
  ]) {
    const row = rows[name];
    assert.equal(row.board_sha256, sha256(cad("board-b")));
    assert.equal(row.connector_x_mm, 2);
    assert.equal(row.opening_x_mm, position);
    assert.equal(row.from_panel_a.removed_mm3, removed);
    assert.equal(row.from_panel_a.added_mm3, added);
  }
  const a = await tools.call("nx_prepare_example", { case_id: "shifted" });
  const b = await tools.call("nx_prepare_example", { case_id: "limit" });
  const compare = args => tools.call("nx_compare_revisions", args);
  await assert.rejects(compare(pair(a, a)), /distinct/);
  await assert.rejects(compare(pair(a, b)), /Measure both/);
  await assert.rejects(compare({ ...pair(a, b), before_request_sha256: "a".repeat(64) }), /stale/);
  await assert.rejects(compare({ ...pair(a, b), before_review_id: "../input" }), /Invalid argument/);
  await assert.rejects(compare({ ...pair(a, b), executable: "other" }), /Unknown tool argument/);
  assert.deepEqual(jobs, []);
});

test("two supplied STEP revisions require the same board, requirement and intact evidence", ocp, async t => {
  const { tools, root, env, jobs } = harness(t);
  env.SIEMENS_NX_FIT_PYTHON = python;
  delete env.SIEMENS_NX_ALLOW_EDIT;
  for (const name of ["panel-a", "panel-b", "board-a", "board-b"])
    fs.writeFileSync(path.join(root, "inputs", name + ".step"), cad(name));
  async function review(panel, board = "board-b", minimum_mm = 0.5, board_revision = "B") {
    const r = await tools.call("nx_prepare_step_pair", {
      enclosure: panel + ".step", enclosure_revision: panel, enclosure_solids: 1, enclosure_sha256: sha256(cad(panel)),
      board: board + ".step", board_revision, board_sha256: sha256(cad(board)), board_solids: 17,
      minimum_mm, placed: true,
    });
    await tools.call("nx_check_fit", { review_id: r.review_id, request_sha256: r.request_sha256 });
    return r;
  }
  const a = await review("panel-a"), b = await review("panel-b");
  const compare = (left, right) => tools.call("nx_compare_revisions", pair(left, right));
  const forward = await compare(a, b);
  assert.equal(forward.before.status, "fail");
  assert.equal(forward.after.status, "pass");
  close(forward.before.pairwise_overlap_mm3, 4);
  close(forward.after.measured_mm, 1.5);
  close(forward.added_mm3, 32);
  close(forward.removed_mm3, 32);
  assert.match(forward.material, /Removal alone cannot/);
  assert.equal(forward.before_sha256, sha256(cad("panel-a")));
  assert.equal(forward.after_sha256, sha256(cad("panel-b")));
  const reverse = await compare(b, a);
  assert.deepEqual(reverse.added_regions, forward.removed_regions);
  assert.deepEqual(reverse.removed_regions, forward.added_regions);
  await assert.rejects(compare(a, await review("panel-b", "board-a")), /same board/);
  await assert.rejects(compare(a, await review("panel-b", "board-b", 0.4)), /same board/);
  await assert.rejects(compare(a, await review("panel-b", "board-b", 0.5, "B2")), /same board/);
  fs.appendFileSync(path.join(b.folder, "exchange/enclosure.step"), " ");
  await assert.rejects(compare(a, b), /changed/);
  assert.deepEqual(jobs, []);
});

test("a detached installation creates a portable change review without PE or a native license", ocp, t => {
  const root = scratch(t), installed = path.join(root, "Standalone NX"), dest = path.join(root, "Change review");
  fs.cpSync(plugin, installed, { recursive: true });
  const env = Object.fromEntries(Object.entries(process.env).filter(([key]) =>
    !/^(SIEMENS_NX_|PE_|NX_|PYTHONPATH)/.test(key)));
  const run = (out, usePython = true) => spawnSync(process.execPath,
    [path.join(installed, "runtime/cli.mjs"), "study", out], { cwd: root, encoding: "utf8", timeout: 240000,
      env: usePython ? { ...env, SIEMENS_NX_FIT_PYTHON: python } : env });
  assert.equal(run(dest, false).status, 1);
  assert(!fs.existsSync(dest));
  const unsafe = path.join(installed, "write-here");
  assert.equal(run(unsafe).status, 1);
  assert(!fs.existsSync(unsafe));
  const result = run(dest);
  assert.equal(result.status, 0, result.stderr);
  const { report, measurements } = JSON.parse(result.stdout);
  const record = readJSON(measurements), md = fs.readFileSync(report, "utf8");
  assert.equal(record.native_nx_executed, false);
  assert.equal(Object.keys(record.fits).length, 6);
  assert.equal(Object.keys(record.differences).length, 4);
  assert.equal(new Set(Object.entries(record.fits).filter(([id]) => id !== "baseline")
    .map(([, fit]) => fit.board_sha256)).size, 1);
  for (const fit of Object.values(record.fits)) {
    assert.equal(fit.solid_pairs, 17);
    assert.equal(fit.fit_sha256, sha256(fs.readFileSync(path.join(dest, "reviews", fit.review_id, "fit/fit.json"))));
  }
  for (const [id, gap, removed, added] of [
    ["contact", 0, 8, 8], ["limit", .5, 16, 16], ["corrected", 1.5, 32, 32], ["wide", 1, 48, 0],
  ]) {
    const change = record.differences[id];
    close(change.removed_mm3, removed);
    close(change.added_mm3, added);
    close(change.after.measured_mm, gap);
    assert.equal(change.after.status, id === "contact" ? "fail" : "pass");
  }
  assert.match(md, /32.00 mm³ of material on the left/);
  assert.match(md, /No native NX session ran/);
  assert(!fs.readFileSync(measurements, "utf8").includes(root));
  for (const link of md.matchAll(/\]\(([^)]+)\)/g)) assert(fs.statSync(path.join(dest, link[1])).isFile());
  assert.equal(run(dest).status, 1);
  assert.equal(fs.readFileSync(report, "utf8"), md);
});
