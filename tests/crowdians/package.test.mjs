import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";

const read = file => readFileSync(new URL("../../" + file, import.meta.url), "utf8");
const catalog = JSON.parse(read(".agents/plugins/marketplace.json"));
const entry = catalog.plugins.find(item => item.name === "crowdians");
const root = "plugins/crowdians/";
const manifest = JSON.parse(read(root + ".codex-plugin/plugin.json"));

test("catalog resolves the remote plugin on demand", () => {
  assert.equal(entry.source.path, "./plugins/crowdians");
  assert.equal(entry.policy.authentication, "ON_USE");
  assert.equal(entry.name, manifest.name);
  assert.equal(manifest.repository, "https://github.com/Sang0424/crowdians-oss");
  assert.equal(entry.category, manifest.interface.category);
  assert.equal(manifest.mcpServers, "./.mcp.json");
  assert.deepEqual(manifest.interface.capabilities, ["Read", "Write"]);
});

test("only public HTTPS MCP configuration, no embedded credentials or commands", () => {
  assert.deepEqual(JSON.parse(read(root + manifest.mcpServers)), {
    mcpServers: { crowdians: { url: "https://mcp.crowdians.com/mcp" } }
  });
  assert.deepEqual(readdirSync(new URL("../../" + root, import.meta.url), {recursive:true}).sort(),
    [".codex-plugin", ".codex-plugin/plugin.json", ".mcp.json", "README.md"]);
  for (const key of ["hooks", "skills", "apps"]) assert.ok(!(key in manifest));
});

test("safe first prompt, review and disconnection instructions", () => {
  const guide = read(root + "README.md");
  assert.ok(guide.includes(manifest.interface.defaultPrompt[0]));
  for (const term of ["OAuth", "Read documents", "Submit drafts", "timeout", "Remove access"])
    assert.ok(guide.includes(term));
});
