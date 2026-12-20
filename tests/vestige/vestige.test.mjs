import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(fileURLToPath(new URL("../..", import.meta.url)));
const pluginDir = path.join(repoRoot, "plugins", "vestige");
const manifestPath = path.join(pluginDir, ".codex-plugin", "plugin.json");
const mcpPath = path.join(pluginDir, ".mcp.json");
const readmePath = path.join(pluginDir, "README.md");
const licensePath = path.join(pluginDir, "LICENSE");

test("vestige manifest pins v7.2.2 and required metadata", () => {
  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
  assert.equal(manifest.name, "vestige");
  assert.equal(manifest.version, "7.2.2");
  assert.equal(manifest.license, "AGPL-3.0-only");
  assert.equal(manifest.homepage, "https://github.com/samvallad33/vestige");
  assert.equal(manifest.skills, "./skills/");
  assert.equal(manifest.mcpServers, "./.mcp.json");
  assert.ok(Array.isArray(manifest.interface.defaultPrompt));
  assert.ok(manifest.interface.defaultPrompt.length >= 1);
});

test("vestige MCP config pins exact npm version over stdio with zero secrets", () => {
  const mcp = JSON.parse(fs.readFileSync(mcpPath, "utf8"));
  assert.ok(mcp.mcpServers && mcp.mcpServers.vestige);
  const srv = mcp.mcpServers.vestige;
  assert.equal(srv.type, "stdio");
  assert.equal(srv.command, "npx");
  assert.deepEqual(srv.args, ["-y", "vestige-mcp-server@7.2.2"]);
  assert.equal(srv.env, undefined);
});

test("vestige skills use the v7.2.2 3-tool frontier with zero stale tool names", () => {
  const expectedSkills = [
    "vestige-guardrails",
    "vestige-causal-debug",
    "vestige-proof-pr",
  ];
  for (const name of expectedSkills) {
    const skillFile = path.join(pluginDir, "skills", name, "SKILL.md");
    assert.ok(fs.existsSync(skillFile), `Missing ${skillFile}`);
    const body = fs.readFileSync(skillFile, "utf8");
    assert.ok(body.startsWith("---\n"), `${name} missing YAML frontmatter`);
    assert.ok(body.includes(`name: ${name}`), `${name} name mismatch`);
    assert.ok(!body.includes("@vestige/init"), `${name} references unpublished @vestige/init`);
    assert.ok(!body.includes("curate("), `${name} references removed curate tool`);
    assert.ok(!body.includes("precedent("), `${name} references removed precedent tool`);
    assert.ok(!body.includes("session("), `${name} references removed session tool`);
  }
  assert.ok(fs.existsSync(readmePath));
  assert.ok(fs.existsSync(licensePath));
});
