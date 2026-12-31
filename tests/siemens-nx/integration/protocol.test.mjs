import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fixture, plugin, readJSON, repo, scratch } from "../support/harness.mjs";

const rpc = (id, method, params = {}) => JSON.stringify({ jsonrpc: "2.0", id, method, params });
const initialize = rpc(1, "initialize", { protocolVersion: "2025-06-18", capabilities: {},
  clientInfo: { name: "smoke", version: "1" } });
const call = (id, name, args = {}) => rpc(id, "tools/call", { name, arguments: args });

function runServer(cwd, args, messages) {
  const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !k.startsWith("SIEMENS_NX_")));
  const child = spawnSync(process.execPath, args, {
    input: messages.join("\n") + "\n", encoding: "utf8", cwd, env, timeout: 30000, maxBuffer: 4 * 1024 * 1024,
  });
  assert.equal(child.status, 0, String(child.error || child.stderr));
  // MCP frames belong on stdout. Node 22 may report its host proxy warning on stderr.
  assert.doesNotMatch(child.stderr, /(?:^|\n)(?:SyntaxError|TypeError|ReferenceError|Error):/);
  return child.stdout.trim().split("\n").map(line => JSON.parse(line));
}

test("the catalog and a clean copied installation need no sibling or checked-out dependency", t => {
  const catalog = readJSON(path.join(repo, ".agents/plugins/marketplace.json"));
  const matches = catalog.plugins.filter(p => p.name === "siemens-nx");
  assert.equal(matches.length, 1);
  assert.deepEqual(matches[0].source, { source: "local", path: "./plugins/siemens-nx" });
  assert.deepEqual(matches[0].policy, { installation: "AVAILABLE", authentication: "ON_USE" });
  const root = scratch(t), installed = path.join(root, "Siemens NX installed");
  fs.cpSync(plugin, installed, { recursive: true });
  const manifest = readJSON(path.join(installed, ".codex-plugin/plugin.json"));
  const config = readJSON(path.join(installed, manifest.mcpServers));
  assert.equal(manifest.name, matches[0].name);
  assert.deepEqual(Object.keys(config.mcpServers), ["siemens-nx"]);
  const server = config.mcpServers["siemens-nx"];
  assert.equal(server.command, "node");
  assert.deepEqual(server.args, ["./runtime/server.mjs"]);
  assert.equal(server.cwd, ".");
  assert.deepEqual(fs.readdirSync(path.join(installed, manifest.skills)).sort(),
    ["modify-nx-design", "use-nx", "verify-nx-design"]);
  for (const skill of fs.readdirSync(path.join(installed, manifest.skills))) {
    const dir = path.join(installed, manifest.skills, skill);
    const skillText = fs.readFileSync(path.join(dir, "SKILL.md"), "utf8");
    assert(skillText.startsWith("---\nname: " + skill + "\ndescription: "));
    assert(fs.readFileSync(path.join(dir, "agents/openai.yaml"), "utf8").includes("$" + skill));
    assert(manifest.interface.defaultPrompt.some(prompt => prompt.includes("$" + skill)));
  }
  const messages = [initialize, rpc(undefined, "notifications/initialized"), rpc(2, "tools/list"),
    call(3, "nx_status"), call(4, "nx_review_example"), rpc(5, "ping")];
  const [hello, list, status, example, ping] = runServer(installed, server.args, messages);
  assert.equal(hello.result.serverInfo.version, manifest.version);
  assert.equal(hello.result.protocolVersion, "2025-06-18");
  assert.equal(new Set(list.result.tools.map(x => x.name)).size, 15);
  const comparison = list.result.tools.find(x => x.name === "nx_compare_revisions");
  assert.equal(comparison.annotations.readOnlyHint, true);
  assert.deepEqual(comparison.inputSchema.required.sort(),
    ["after_request_sha256", "after_review_id", "before_request_sha256", "before_review_id"]);
  assert.equal(status.result.structuredContent.native_edits_enabled, false);
  assert.equal(status.result.structuredContent.license, "not probed");
  const result = example.result.structuredContent;
  assert.equal(result.results.length, 6);
  assert.equal(result.viewer, path.join(installed, "examples/port-shift/index.html"));
  assert(fs.existsSync(result.viewer));
  assert.deepEqual(JSON.parse(example.result.content[0].text), result);
  assert.deepEqual(ping.result, {});
  const cli = spawnSync(process.execPath, [path.join(installed, "runtime/cli.mjs"), "example", "wide"],
    { cwd: root, encoding: "utf8" });
  assert.equal(cli.status, 0);
  assert.equal(JSON.parse(cli.stdout).results[0].decision.action, "keep");
  fs.appendFileSync(path.join(installed, "examples/port-shift/step/panel-a.step"), " ");
  const [, damaged] = runServer(root, [path.join(installed, "runtime/server.mjs")],
    [initialize, call(9, "nx_review_example", { case_id: "shifted" })]);
  assert(damaged.result.isError);
  assert.match(damaged.result.content[0].text, /digest mismatch/);
  assert(fs.existsSync(path.join(fixture, "step/panel-a.step")));
});

test("stdio survives invalid, oversized, duplicate, pre-init and unknown requests without accepting commands", t => {
  const replies = runServer(scratch(t), [path.join(plugin, "runtime/server.mjs")],
    [call(0, "nx_status"), "{", "[]", "x".repeat(1048577), initialize, rpc(2, "not/a/method"),
      call(3, "nx_export", { part: "x.prt", script: "evil" }), call(4, "nx_status", { runner: "other" }),
      call(5, "nx_run_journal"), call(6, "nx_review_example", { case_id: "__proto__" }),
      '{"jsonrpc":"2.0","id":7,"method":"tools/call","method":"ping"}',
      call(undefined, "nx_create_fixture"), rpc(8, "ping")]);
  assert.equal(replies.length, 12);
  assert.deepEqual(replies.slice(0, 4).map(x => x.error.code), [-32002, -32700, -32600, -32600]);
  assert.equal(replies[5].error.code, -32601);
  for (const value of replies.slice(6, 10)) assert.equal(value.result.isError, true);
  assert.equal(replies[10].error.code, -32700);
  assert.equal(replies[11].id, 8);
});

test("the shipped plugin contains no symlinks, generated caches, private paths or broken local documentation links", () => {
  for (const relative of fs.readdirSync(plugin, { recursive: true })) {
    const name = path.join(plugin, relative);
    const stat = fs.lstatSync(name);
    assert(!stat.isSymbolicLink());
    assert(!/(?:^|[\\/])(?:node_modules|__pycache__|\.venv|\.git|\.DS_Store)(?:[\\/]|$)/.test(relative));
    if (stat.isDirectory()) continue;
    assert(!/\.(?:exe|dll|prt|pyc|dylib|so|zip)$/i.test(name));
    const content = fs.readFileSync(name, "utf8");
    assert(!/\/Users\/tonyloehr|\.slack\.com\/archives|openai-internal|file:\/\/\/Users\//.test(content), relative);
    if (!name.endsWith(".md")) continue;
    for (const match of content.matchAll(/\]\(([^)\s]+)\)/g)) {
      if (/^(?:https:|#)/.test(match[1])) continue;
      const local = path.resolve(path.dirname(name), match[1].split("#")[0]);
      assert(local.startsWith(plugin + path.sep) && fs.existsSync(local), name + " -> " + match[1]);
    }
  }
});
