import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileName, parseJSON, read, workspace } from "../../../plugins/siemens-nx/runtime/files.mjs";
import { delta, harness, plugin } from "../support/harness.mjs";

test("reject traversal, devices, alternate streams, command text and nonregular files", async t => {
  const { native, root, source, jobs } = harness(t);
  for (const name of ["../test.prt", "..\\test.prt", "a;echo.prt", "a/b.prt", "test:stream.prt",
    "LPT1.prt", "aux.prt", "CON .prt", "COM1.part.prt", "folder\\bad.prt", "a.prt\n", "Z:\\x.prt", "x.stp", null]) {
    assert.throws(() => fileName(name, ".prt"));
    await assert.rejects(native.inspect(name));
  }
  assert.throws(() => workspace(plugin));
  assert.throws(() => workspace(path.parse(root).root));
  fs.linkSync(source, path.join(root, "inputs", "other.prt"));
  assert.throws(() => read(source), /links/);
  if (process.platform !== "win32") {
    fs.symlinkSync(source, path.join(root, "inputs", "link.prt"));
    await assert.rejects(native.inspect("link.prt"), /links/);
    fs.symlinkSync(root, path.join(root, "reviews"));
    assert.throws(() => workspace(path.join(root, "reviews")));
  }
  assert.deepEqual(jobs, []);
});

test("one process cannot take over a busy or abandoned workspace", async t => {
  const { native, root, jobs } = harness(t);
  const lock = path.join(root, ".siemens-nx.lock");
  fs.writeFileSync(lock, '{"pid":-1}');
  await assert.rejects(native.inspect(delta.part), /busy/);
  assert.equal(fs.readFileSync(lock, "utf8"), '{"pid":-1}');
  assert.equal(jobs.length, 0);
});

test("concurrent requests cannot publish a second result during an active write", async t => {
  const ready = Promise.withResolvers(), resume = Promise.withResolvers();
  const { native } = harness(t, async ({ operation }) => {
    if (operation === "edit") { ready.resolve(); await resume.promise; }
  });
  const plan = await native.plan(delta);
  const change = native.apply(plan.operation_id);
  await ready.promise;
  try { await assert.rejects(native.execute("export", delta.part), /busy/); }
  finally { resume.resolve(); }
  assert.equal((await change).state, "completed");
});

test("malformed or ambiguous evidence fails closed", () => {
  for (const bad of ['{"value":2,"value":3}', '{"ok":true,"\\u006fk":false}', '{"x":{"p":1,"p":2}}',
    '{"x":1e999}', '{"a": NaN}', Buffer.from([0xff, 0xff])]) assert.throws(() => parseJSON(bad));
  assert.deepEqual(parseJSON('[{"a":"{}:"},{"a":"\\\"a\\\":"}]'), [{ a: "{}:" }, { a: '"a":' }]);
});

test("tool arguments cannot supply a path, code, interpreter or approval", async t => {
  const { tools, jobs } = harness(t);
  for (const name of ["nx_run_journal", "nx_shell", "__proto__", "constructor", "toString"])
    await assert.rejects(tools.call(name, {}), /Unknown/);
  for (const entry of tools.list()) {
    assert.equal(entry.inputSchema.additionalProperties, false);
    assert(!Object.keys(entry.inputSchema.properties).some(key => /script|file_path|runner|approved|command|python/.test(key)));
  }
  await assert.rejects(tools.call("nx_create_fixture", { destination: "/tmp" }));
  await assert.rejects(tools.call("nx_inspect", { part: "a.prt", journal: "start.py" }));
  await assert.rejects(tools.call("nx_apply_change", { operation_id: "0".repeat(32), approved: true }));
  assert.deepEqual(jobs, []);
});
