import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { checkStep, measure, operationStatus, validateResponse, validateSnapshot } from "../../../plugins/siemens-nx/runtime/native.mjs";
import { newId, sha256 } from "../../../plugins/siemens-nx/runtime/files.mjs";
import { cad, delta, harness, readJSON, snapshot } from "../support/harness.mjs";

test("a single change is inspected, bound, reopened and exported without changing its source", async t => {
  const { native, jobs, root, source, tools } = harness(t);
  const planned = await tools.call("nx_plan_change", delta);
  assert.deepEqual(jobs, ["inspect"]);
  assert.equal(planned.source_sha256, sha256("0"));
  assert.deepEqual(planned.dependencies.referenced_by, ["p9", "p10"]);
  const receipt = await tools.call("nx_apply_change", { operation_id: planned.operation_id });
  assert.deepEqual(jobs, ["inspect", "inspect", "edit", "inspect", "export"]);
  assert.equal(receipt.state, "completed");
  assert.equal(receipt.engineering_result, "unverified");
  assert.equal(fs.readFileSync(source, "utf8"), "0");
  assert.equal(fs.readFileSync(path.join(receipt.folder, "candidate.prt"), "utf8"), "2");
  const manifest = readJSON(path.join(receipt.folder, "nx-manifest.json"));
  assert.equal(manifest.step_sha256, sha256(cad("panel-b")));
  assert.equal(manifest.snapshot.expressions[0].value_mm, 2);
  assert.equal(manifest.native_reopened, true);
  assert.deepEqual(measure(manifest.snapshot).spans_mm, [48, 2, 20]);
  assert.equal(operationStatus(root, planned.operation_id).manifest_sha256, receipt.manifest_sha256);
  assert.equal(fs.existsSync(path.join(root, ".siemens-nx.lock")), false);
  await assert.rejects(native.apply(planned.operation_id), /consumed/);
});

test("a read-only export has no native copy and fixture creation never consumes an input", async t => {
  const { native, env, source, tools } = harness(t);
  delete env.SIEMENS_NX_ALLOW_EDIT;
  await assert.rejects(native.plan(delta), /disabled/);
  const out = await tools.call("nx_export", { part: delta.part });
  assert.equal(fs.existsSync(path.join(out.folder, "candidate.prt")), false);
  assert.equal(out.source_sha256, out.candidate_sha256);
  const fixture = await tools.call("nx_create_fixture", {});
  assert.equal(fixture.source_sha256, null);
  assert.notEqual(fixture.folder, out.folder);
  assert.equal(fs.readFileSync(source, "utf8"), "0");
});

test("inspection is paged and all pages identify the same source", async t => {
  const { tools } = harness(t, ({ result }) => {
    for (let i = 0; i < 25; i++) result.snapshot.expressions.push({ name: "v" + i, editable: false, value_mm: i });
  });
  const args = { part: delta.part };
  const a = await tools.call("nx_inspect", args);
  const b = await tools.call("nx_inspect", { ...args, page: a.next_page });
  assert.equal(a.items.length, 25);
  assert.equal(a.source_sha256, b.source_sha256);
  assert.equal(b.items.length, 2);
  assert.equal(b.next_page, null);
  await assert.rejects(tools.call("nx_inspect", { ...args, page: 2 }), /outside/);
});

test("reject incomplete, managed, ambiguous and unsupported native snapshots", () => {
  const s = snapshot();
  for (const patch of [{ units: "in" }, { managed: true }, { managed: undefined }, { nx_version: "2606" },
    { body_count: 0 }, { bodies: [null] }, { expressions: [...s.expressions, s.expressions[0]] },
    { protected_cylinders: [{}] }, { bounds_mm: [1, 2, 3, 0, 2, 3] }, { planar_faces: [null] }])
    assert.throws(() => validateSnapshot({ ...s, ...patch }));
  const req = { schema: 1, operation: "inspect", request_id: newId() };
  assert.throws(() => validateResponse({ ...req, status: "ok", request_id: newId(), snapshot: s }, req), /identity/);
  assert.throws(() => validateResponse({ ...req, status: "error", error_code: "managed_session" }, req), /managed_session/);
  assert.throws(() => checkStep(Buffer.from("ISO-10303-21;" + " ".repeat(200) + "END-ISO-10303-21;")), /solid/);
  assert.throws(() => checkStep(cad("panel-a").subarray(0, -20)), /complete/);
});

test("reject stale old values, formulas, untrusted fields and edits outside the preview envelope", async t => {
  const { tools } = harness(t);
  for (const patch of [{ expected_mm: 0.0000001 }, { expression: "p9", expected_mm: -6.5 }, { expression: "a+b" },
    { expression: "missing" }, { expected_mm: 1 }, { value_mm: 0 }, { value_mm: 101 }, { value_mm: Infinity },
    { value_mm: "2" }, { expected_mm: true }, { journal: "evil.py" }, { approved: true }])
    await assert.rejects(tools.call("nx_plan_change", { ...delta, ...patch }));
});

test("a changed file, expired handle, second process or revoked edit switch cannot reuse the plan", async t => {
  const { native, source, env, jobs } = harness(t);
  const { operation_id } = await native.plan(delta);
  const other = harness(t);
  await assert.rejects(other.native.apply(operation_id), /consumed/);
  env.SIEMENS_NX_ALLOW_EDIT = "0";
  await assert.rejects(native.apply(operation_id), /disabled/);
  env.SIEMENS_NX_ALLOW_EDIT = "1";
  fs.writeFileSync(source, "1");
  await assert.rejects(native.apply(operation_id), /source has changed/);
  fs.writeFileSync(source, "0");
  const next = await native.plan(delta);
  const future = Date.now() + 610000;
  t.mock.method(Date, "now", () => future);
  await assert.rejects(native.apply(next.operation_id), /expired/);
  assert(!jobs.includes("edit"));
});

test("a changed snapshot, failed reopen, changed geometry or broken translator publishes no candidate", async t => {
  const faults = {
    "reinspection": ({ result, jobs }) => { if (jobs.length === 2) result.snapshot.feature_count++; },
    "external edit": ({ source, operation }) => { if (operation === "edit") fs.writeFileSync(source, "3"); },
    "rollback": ({ result, jobs }) => { if (jobs.length === 4) result.snapshot = snapshot(); },
    "datum": ({ result, jobs }) => { if (jobs.length === 4) result.snapshot.protected_cylinders[0].radius_mm++; },
    "envelope": ({ result, jobs }) => { if (jobs.length === 4) result.snapshot.bounds_mm[0]--; },
    "different reopen": ({ operation, result }) => { if (operation === "export") result.snapshot.feature_count++; },
    "empty export": ({ operation, result }) => { if (operation === "export") result.step = Buffer.alloc(0); },
    "translator": ({ operation }) => { if (operation === "export") throw new Error("private vendor text"); },
  };
  for (const [name, modify] of Object.entries(faults)) {
    const { native, root } = harness(t, modify);
    const plan = await native.plan(delta);
    await assert.rejects(native.apply(plan.operation_id), /Operation [a-f0-9]{32}/, name);
    const status = operationStatus(root, plan.operation_id);
    assert.equal(status.state, "failed", name);
    assert(!status.reason.includes("private vendor text"));
    assert.deepEqual(fs.readdirSync(status.folder).sort(), ["failed.json", "started.json"]);
    await assert.rejects(native.apply(plan.operation_id), /consumed/);
  }
});

test("the absolute plan deadline reaches the journal and expiry during a slow export blocks publication", async t => {
  const now = Date.now();
  let time = now, seen;
  t.mock.method(Date, "now", () => time);
  const { native, root } = harness(t);
  const run = native.run;
  native.run = async (...args) => {
    if (args[1] === "edit") seen = args[4].expires_ms;
    if (args[1] === "export") time = now + 600000;
    return run(...args);
  };
  const plan = await native.plan(delta);
  await assert.rejects(native.apply(plan.operation_id), /expired before publication/);
  assert.equal(seen, Date.parse(plan.expires_at));
  const receipt = operationStatus(root, plan.operation_id);
  assert.equal(receipt.state, "failed");
  assert(!fs.existsSync(path.join(receipt.folder, "candidate.prt")));
});

test("a timed-out inspection or write has a durable receipt and is never automatically replayed", async t => {
  const { Uncertain } = await import("../../../plugins/siemens-nx/runtime/native.mjs");
  for (const target of ["inspect", "edit"]) {
    const { native, root } = harness(t, ({ operation }) => {
      if (operation === target) throw new Uncertain("Native completion is unknown.");
    });
    const command = target === "inspect" ? native.inspect(delta.part) : native.apply((await native.plan(delta)).operation_id);
    await assert.rejects(command, /Operation [a-f0-9]{32}/);
    const lock = readJSON(path.join(root, ".siemens-nx.lock"));
    const status = operationStatus(root, lock.operation_id);
    assert.equal(status.operation, target);
    assert.equal(status.state, "uncertain");
    await assert.rejects(native.inspect(delta.part), /awaiting recovery/);
  }
});
