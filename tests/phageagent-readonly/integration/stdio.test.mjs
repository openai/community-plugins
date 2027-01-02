import test from "node:test";
import assert from "node:assert/strict";
import { cpSync, mkdtempSync, readdirSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { spawnSync } from "node:child_process";

const rpc = (id, method, params = {}) => ({ jsonrpc: "2.0", id, method, params });
const init = rpc(1, "initialize", {
  protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "test", version: "1" },
});
const call = (id, name, args = {}) => rpc(id, "tools/call", { name, arguments: args });

function run(t, messages) {
  const cwd = mkdtempSync(join(tmpdir(), "catalog-"));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  cpSync(new URL("../../../plugins/phageagent-readonly/", import.meta.url), cwd, { recursive: true });
  const before = readdirSync(cwd, { recursive: true }).sort();
  const input = messages.map(m => typeof m === "string" ? m : JSON.stringify(m)).join("\n") + "\n";
  const child = spawnSync(process.execPath, ["./server.mjs"], {
    cwd, input, encoding: "utf8", timeout: 5000,
    env: { PHAGEAGENT_MCP_TOKEN: "must-not-be-used" },
  });
  assert.equal(child.status, 0, child.stderr);
  assert.equal(child.stderr, "");
  assert.doesNotMatch(child.stdout, /must-not-be-used|private-marker/);
  assert.deepEqual(readdirSync(cwd, { recursive: true }).sort(), before);
  return child.stdout.trim().split("\n").map(line => JSON.parse(line));
}

test("isolated cold package negotiates stdio and serves the full read-only contract", t => {
  const [hello, list, summary, check, missing, ping] = run(t, [
    init, rpc(undefined, "notifications/initialized"), rpc(2, "tools/list"),
    call(3, "catalog_overview"), call(4, "check_catalog_counts", { claims: { collections: 26 } }),
    call(5, "live_catalog_counts"), rpc("abc", "ping"),
  ]);
  assert.equal(hello.result.protocolVersion, init.params.protocolVersion);
  assert.deepEqual(hello.result.capabilities, { tools: {} });
  assert.deepEqual(list.result.tools.map(tool => tool.name),
    ["catalog_overview", "check_catalog_counts", "live_catalog_counts"]);
  for (const tool of list.result.tools) {
    assert.equal(tool.annotations.readOnlyHint, true);
    assert.equal(tool.annotations.destructiveHint, false);
    assert.equal(tool.inputSchema.additionalProperties, false);
    assert.equal(tool.annotations.openWorldHint, tool.name === "live_catalog_counts");
  }
  assert.deepEqual(JSON.parse(summary.result.content[0].text), summary.result.structuredContent);
  assert.equal(summary.result.structuredContent.counts.collections, 26);
  assert.equal(check.result.structuredContent.rows[0].matches, true);
  assert.equal(missing.result.isError, true);
  assert.match(missing.result.content[0].text, /PHAGEAGENT_READONLY_TOKEN/);
  assert.deepEqual(ping, { id: "abc", jsonrpc: "2.0", result: {} });
});

test("no arbitrary forwarding, state changes, extra inputs or notification calls", t => {
  const invalid = [
    ...["submit_analysis", "reply_analysis", "cancel_analysis", "tools/call", "constructor", "__proto__"]
      .map(name => call(2, name)),
    ...[{}, [], null, { secret: 1 }, { proteins: -1 }, { proteins: 2.5 }, { proteins: "1" },
      { proteins: 2 ** 54 }, { constructor: 1 }].map(claims => call(3, "check_catalog_counts", { claims })),
    call(4, "catalog_overview", { token: "private-marker" }),
    call(5, "live_catalog_counts", { url: "private-marker" }),
    rpc(6, "tools/call", { name: "live_catalog_counts", tool: "private-marker" }),
    call(7, "live_catalog_counts", null),
  ];
  const replies = run(t, [init, call(undefined, "live_catalog_counts"), ...invalid]);
  assert.equal(replies.length, invalid.length + 1);
  for (const reply of replies.slice(1)) assert.equal(reply.error.code, -32602);
});

test("invalid frames and pre-initialization calls do not break the next valid call", t => {
  const responses = run(t, ["{", [], call(1, "catalog_overview"), init, rpc(2, "tasks/create"), rpc(3, "ping")]);
  assert.deepEqual(responses.map(r => r.error?.code), [-32700, -32600, -32002, undefined, -32601, undefined]);
});
