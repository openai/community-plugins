import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test, { after, before } from "node:test";
import { fileURLToPath } from "node:url";

const repo = fileURLToPath(new URL("../..", import.meta.url));
const source = path.join(repo, "plugins/agent-task-hub");
const temp = fs.mkdtempSync(path.join(os.tmpdir(), "agent-task-hub-"));
const installed = path.join(temp, "plugin");
const skill = "skills/manage-tasks";
const files = new Set();
const read = (file) => fs.readFileSync(path.join(installed, file), "utf8");

after(() => fs.rmSync(temp, { recursive: true, force: true }));
before(() => {
  fs.cpSync(source, installed, {
    recursive: true,
    filter(file) {
      const stat = fs.lstatSync(file);
      if (stat.isDirectory()) return true;
      const name = path.relative(source, file).split(path.sep).join("/");
      assert.ok(stat.isFile(), `Unexpected link or special file: ${name}`);
      assert.equal(stat.mode & 0o111, 0, `Executable file: ${name}`);
      files.add(name);
      return true;
    },
  });
});

test("the catalog offers a skills-only package with explicit activation", () => {
  const catalog = JSON.parse(fs.readFileSync(path.join(repo, ".agents/plugins/marketplace.json"), "utf8"));
  const entry = catalog.plugins.find(({ name }) => name === "agent-task-hub");
  assert.ok(entry, "Missing marketplace entry");
  assert.deepEqual(entry.source, { source: "local", path: "./plugins/agent-task-hub" });
  assert.deepEqual(entry.policy, { installation: "AVAILABLE", authentication: "ON_USE" });

  const manifest = JSON.parse(read(".codex-plugin/plugin.json"));
  assert.equal(manifest.name, entry.name);
  assert.equal(manifest.license, "Apache-2.0");
  assert.equal(read("LICENSE").trim(), fs.readFileSync(path.join(repo, "LICENSE"), "utf8").trim());
  assert.equal(path.resolve(installed, manifest.skills), path.join(installed, "skills"));
  assert.deepEqual(manifest.interface.capabilities, ["Read", "Write"]);
  for (const key of ["hooks", "commands", "mcpServers", "apps", "dependencies"]) {
    assert.ok(!Object.hasOwn(manifest, key), `Unexpected manifest field: ${key}`);
  }

  const header = read(`${skill}/SKILL.md`).match(/^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/)?.[1];
  assert.match(header, /^name: manage-tasks\r?$/m);
  assert.match(header, /^description: \S/m);
  const metadata = read(`${skill}/agents/openai.yaml`);
  assert.match(metadata, /^policy:\r?\n[ \t]+allow_implicit_invocation: false\r?$/m);
  assert.doesNotMatch(metadata, /^dependencies:/m);
  const picker = metadata.match(/^[ \t]+default_prompt: (.+)$/m)?.[1];
  const prompts = manifest.interface.defaultPrompt;
  assert.ok(Array.isArray(prompts) && prompts.length >= 1 && prompts.length <= 3);
  for (const prompt of prompts) {
    assert.ok([...prompt.trim().replace(/\s+/gu, " ")].length <= 128, "Starter too long for Codex");
  }
  for (const prompt of [...prompts, picker]) {
    assert.deepEqual(prompt?.match(/\$[\w:-]+/g), ["$agent-task-hub:manage-tasks"]);
  }
});

test("only package metadata and non-executable skill documents ship", () => {
  const expected = new Set([
    "LICENSE", "README.md", ".codex-plugin/plugin.json",
    `${skill}/SKILL.md`, `${skill}/agents/openai.yaml`,
    `${skill}/assets/task-board.md`, `${skill}/assets/example-board.md`,
  ]);
  const credentials = /-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:gh[pousr]_|github_pat_|sk-)[\w-]{20,}/;
  for (const file of files) {
    if (!expected.has(file)) assert.match(file, /^skills\/manage-tasks\/references\/[a-z0-9-]+\.md$/);
    const text = read(file);
    assert.ok(!/\x00|^#!|\/(?:Users|home)\//.test(text), `Check package content: ${file}`);
    assert.ok(!credentials.test(text), `Possible credential: ${file}`);
  }
  for (const file of expected) assert.ok(files.has(file), `Missing file: ${file}`);
});

test("Markdown links resolve inside the copied plugin and reach all guides and boards", () => {
  const linked = new Set(["README.md", `${skill}/SKILL.md`]);
  // Iterating the set visits each newly discovered document once, including cycles.
  for (const file of linked) {
    if (!file.endsWith(".md")) continue;
    for (const [, target] of read(file).matchAll(/\]\(([^\s)]+)(?:\s+"[^"]*")?\)/g)) {
      if (/^(?:https:\/\/|#)/.test(target)) continue;
      const relative = decodeURIComponent(target.split(/[?#]/)[0]);
      assert.ok(!path.posix.isAbsolute(relative), `Absolute link in ${file}: ${target}`);
      const resolved = path.posix.join(path.posix.dirname(file), relative);
      assert.ok(files.has(resolved), `Broken link in ${file}: ${target}`);
      linked.add(resolved);
    }
  }
  for (const file of files) {
    if (file.endsWith(".md")) assert.ok(linked.has(file), `Unreachable resource: ${file}`);
  }
});

function taskTable(name) {
  const table = read(`${skill}/assets/${name}.md`).match(/(?:^\|.*\|\r?\n?)+/m)?.[0];
  assert.ok(table, `Missing task table in ${name}`);
  return table.trim().split(/\r?\n/).map((line) =>
    line.slice(1, -1).split(/(?<!\\)\|/).map((cell) => cell.trim()));
}

test("the sample board fits the template and has two tasks with next actions", () => {
  const template = taskTable("task-board");
  const [columns, divider, ...rows] = taskTable("example-board");
  assert.deepEqual(template, [columns, divider]);
  for (const row of rows) assert.equal(row.length, columns.length, `Malformed row: ${row[0]}`);
  assert.deepEqual(rows.map(([id]) => id).sort(), ["DOC", "EXP", "EXP-1", "GUIDE", "REV"]);
  const parent = columns.indexOf("Parent ID");
  for (const row of rows) assert.equal(row[parent], row[0] === "EXP-1" ? "EXP" : "");
  const next = columns.indexOf("Next action");
  assert.deepEqual(rows.filter((row) => row[next]).map(([id]) => id).sort(), ["EXP", "REV"]);
  const tasks = new Map(rows.map((row) => [row[0], row]));
  const section = columns.indexOf("Section");
  assert.equal(tasks.get("REV")[section], "PR Review");
  assert.equal(tasks.get("DOC")[section], "PR Review");
  assert.match(tasks.get("GUIDE")[section], /Waiting on Others/);
});
