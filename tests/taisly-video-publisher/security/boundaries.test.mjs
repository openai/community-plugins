import assert from "node:assert/strict";
import { readdirSync } from "node:fs";
import { join, relative, sep } from "node:path";
import test from "node:test";
import { directory, manifest, read } from "../support/package.mjs";

test("the only transport is Taisly HTTPS without shell commands, headers or embedded credentials", () => {
  assert.equal(manifest.mcpServers, "./.mcp.json");
  assert.deepEqual(JSON.parse(read(manifest.mcpServers)), {
    mcpServers: { taisly: { type: "http", url: "https://app.taisly.com/mcp" } },
  });
  assert.deepEqual(manifest.interface.capabilities.toSorted(), ["MCP", "Read", "Skills", "Write"]);
  assert.equal(manifest.hooks, undefined);
  assert.equal(manifest.apps, undefined);
  assert.equal(manifest.skills, "./skills/");
});

test("the package contains only the reviewed non-executable files", () => {
  const paths = [];
  for (const entry of readdirSync(directory, { recursive: true, withFileTypes: true })) {
    if (entry.isDirectory()) continue;
    assert.ok(entry.isFile(), entry.name);
    const path = relative(directory, join(entry.parentPath, entry.name)).split(sep).join("/");
    paths.push(path);
    if (!path.endsWith(".png")) {
      assert.doesNotMatch(read(path), /(?:Bearer\s+\S+|-----BEGIN [A-Z ]*PRIVATE KEY|\/Users\/|\/home\/|[?&](token|signature|api_key)=)/i);
    }
  }
  assert.deepEqual(paths.sort(), [
    ".codex-plugin/plugin.json",
    ".mcp.json",
    "LICENSE",
    "README.md",
    "assets/icon.png",
    "skills/cross-post-video/SKILL.md",
    "skills/cross-post-video/agents/openai.yaml",
  ]);
});
