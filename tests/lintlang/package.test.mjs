import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import {
  cpSync, linkSync, mkdtempSync, readFileSync, readdirSync, rmSync,
  symlinkSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const source = fileURLToPath(new URL("../../plugins/lintlang/", import.meta.url));
const python = process.env.LINTLANG_PYTHON;
const integration = { skip: python ? false : "Set LINTLANG_PYTHON to the pinned environment" };
const skill = "skills/review-tools";

function fixture(t) {
  const cwd = mkdtempSync(join(tmpdir(), "tool review-"));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  const installed = join(cwd, "installed plugin");
  cpSync(source, installed, { recursive: true });
  const script = join(installed, skill, "scripts/review.py");
  const examples = join(installed, skill, "examples");
  function run(file, status, dir = cwd, missing = false) {
    const proc = spawnSync(missing ? "python3" : python,
      ["-I", "-B", ...(missing ? ["-S"] : []), script, file],
      { cwd: dir, encoding: "utf8", timeout: 10000, env: { ...process.env, PYTHONPATH: cwd } });
    assert.ifError(proc.error);
    assert.equal(proc.stderr, "");
    assert.equal(proc.status, status, proc.stdout);
    return JSON.parse(proc.stdout);
  }
  return { cwd, examples, run };
}

test("one explicit, read-only skill and installed prompts", () => {
  const read = name => readFileSync(join(source, name), "utf8");
  const manifest = JSON.parse(read(".codex-plugin/plugin.json"));
  assert.deepEqual(manifest.interface.capabilities, ["Read"]);
  assert.equal(manifest.skills, "./skills/");
  assert.deepEqual(readdirSync(join(source, "skills")), ["review-tools"]);
  assert.match(read(skill + "/SKILL.md"), /^name: review-tools$/m);
  const policy = read(skill + "/agents/openai.yaml");
  assert.match(policy, /^  allow_implicit_invocation: false$/m);
  assert.ok(policy.includes(manifest.interface.defaultPrompt[0]));
  for (const prompt of manifest.interface.defaultPrompt) {
    assert.ok(prompt.startsWith("Use $lintlang:review-tools "));
    assert.ok(prompt.length <= 128);
  }
  assert.match(read("LICENSE"), /Apache License/);
});

test("cold copy without site packages stops before reviewing a file", t => {
  const { examples, run } = fixture(t);
  assert.deepEqual(run("revised.json", 2, examples, true),
    { verdict: "HOLD", reason: "check pinned Python environment" });
});

test("released checks find both invoice defects and clear the revision", integration, t => {
  const { examples, run } = fixture(t);
  const draft = run("invoices.json", 1, examples);
  assert.equal(draft.tools, 2);
  assert.equal(draft.verdict, "FAIL");
  assert.deepEqual(draft.findings, [
    { code: "H1.5", severity: "high", location: "tool:find_invoice vs tool:send_invoice" },
    { code: "H3", severity: "high", location: "tool:send_invoice.parameters.required", missing: "invoice_ref" },
  ]);
  assert.deepEqual(run("revised.json", 0, examples),
    { verdict: "PASS", tools: 2, findings: [], omitted: 0 });
});

test("review is advisory, leaves input intact and omits description text", integration, t => {
  const { cwd, run } = fixture(t);
  writeFileSync(join(cwd, "lintlang.py"), "raise RuntimeError('workspace import')");
  const file = "-single tool.json";
  const tool = { name: "audit", description: "Manage private test marker 8204", inputSchema: { type: "object" } };
  const bytes = JSON.stringify({ tools: [tool] });
  writeFileSync(join(cwd, file), bytes);
  const result = run(file, 1);
  assert.equal(result.verdict, "REVIEW");
  assert.equal(result.findings[0].code, "H1.3");
  assert.doesNotMatch(JSON.stringify(result), /8204/);
  assert.equal(readFileSync(join(cwd, file), "utf8"), bytes);
  writeFileSync(join(cwd, file), JSON.stringify({ tools: Array(10).fill(tool) }));
  const many = run(file, 1);
  assert.equal(many.findings.length, 20);
  assert.ok(many.omitted > 0);
  assert.equal(many.verdict, "FAIL");
});

test("show the reasons for failure before lower severity findings", integration, t => {
  const { cwd, run } = fixture(t);
  const properties = Object.fromEntries(Array.from({ length: 20 }, (_, i) =>
    ["field_" + i, { type: "string" }]));
  const tools = [
    { name: "lookup", description: "Retrieve the current customer balance.",
      inputSchema: { type: "object", properties } },
    { name: "send", description: "Email an invoice to a billing contact.",
      inputSchema: { type: "object", required: ["contact", "invoice_id", "hidden text"] } },
  ];
  writeFileSync(join(cwd, "tools.json"), JSON.stringify({ tools }));
  const report = run("tools.json", 1);
  assert.equal(report.verdict, "FAIL");
  assert.equal(report.omitted, 3);
  assert.deepEqual(report.findings.slice(0, 3).map(row => row.missing),
    ["contact", "invoice_id", undefined]);
  assert.doesNotMatch(JSON.stringify(report), /hidden text/);
  assert.equal(report.findings[3].severity, "medium");
});

test("hold on partial, ambiguous, unsupported and over-limit exports", integration, t => {
  const { cwd, examples, run } = fixture(t);
  const valid = JSON.parse(readFileSync(join(examples, "revised.json"), "utf8"));
  for (const value of [
    { ...valid, nextCursor: "more" }, { tools: [] }, { result: valid },
    { tools: [{ name: "a", inputSchema: { type: "object", properties: { amount: 123 } } }] },
    { tools: [...valid.tools, null] }, { tools: Array(65).fill(valid.tools[0]) },
    { tools: [{ name: "a", inputSchema: { type: "object", required: "id" } }] },
    '{"tools":[],"tools":' + JSON.stringify(valid.tools) + '}',
    '{"tools":' + JSON.stringify(valid.tools) + ',"_meta":{"value":1e400}}',
    "{", Buffer.of(255), " ".repeat(256 * 1024) + JSON.stringify(valid),
  ]) {
    const data = typeof value === "string" || Buffer.isBuffer(value) ? value : JSON.stringify(value);
    writeFileSync(join(cwd, "input.json"), data);
    assert.equal(run("input.json", 2).verdict, "HOLD");
  }
});

test("refuse links, hidden paths, traversal and directories", integration, t => {
  const { cwd, examples, run } = fixture(t);
  const example = join(examples, "revised.json");
  cpSync(example, join(cwd, ".hidden.json"));
  cpSync(example, join(cwd, "bad;name.json"));
  symlinkSync(example, join(cwd, "alias.json"));
  linkSync(join(examples, "invoices.json"), join(cwd, "linked.json"));
  for (const name of ["alias.json", "linked.json", ".hidden.json", "bad;name.json", "../revised.json", ".", example]) {
    assert.equal(run(name, 2).verdict, "HOLD");
  }
});
