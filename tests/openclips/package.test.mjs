import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const repoRoot = fileURLToPath(new URL("../..", import.meta.url));
const pluginRoot = path.join(repoRoot, "plugins", "openclips");
const read = (rel) => fs.readFileSync(path.join(repoRoot, rel), "utf8");

function walkRelative(root, base = root) {
  return fs.readdirSync(root, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(root, entry.name);
    assert.equal(fs.lstatSync(full).isSymbolicLink(), false, `Unexpected symlink: ${full}`);
    const rel = path.relative(base, full).split(path.sep).join("/");
    return entry.isDirectory() ? walkRelative(full, base) : [rel];
  });
}

const catalog = JSON.parse(read(".agents/plugins/marketplace.json"));
const entry = catalog.plugins.find((item) => item.name === "openclips");
const manifest = JSON.parse(read("plugins/openclips/.codex-plugin/plugin.json"));
const mcpConfig = JSON.parse(read("plugins/openclips/.mcp.json"));

test("catalog entry matches manifest metadata and policies", () => {
  assert.ok(entry, "Expected openclips entry in .agents/plugins/marketplace.json");
  assert.equal(entry.source.source, "local");
  assert.equal(entry.source.path, "./plugins/openclips");
  assert.equal(entry.policy.installation, "AVAILABLE");
  assert.equal(entry.policy.authentication, "ON_USE");
  assert.equal(entry.name, manifest.name);
  assert.equal(entry.category, manifest.interface.category);
  assert.equal(manifest.homepage, "https://openclips.ai/mcp");
  assert.equal(manifest.repository, "https://github.com/openclips/skills");
  assert.equal(manifest.license, "MIT");
  assert.equal(manifest.mcpServers, "./.mcp.json");
  assert.deepEqual(manifest.interface.capabilities, ["Read", "Write"]);
});

test("starter prompts fit Codex length limits and icon assets exist", () => {
  const prompts = manifest.interface.defaultPrompt;
  assert.ok(Array.isArray(prompts) && prompts.length >= 1 && prompts.length <= 3);
  for (const prompt of prompts) {
    assert.ok([...prompt.trim().replace(/\s+/gu, " ")].length <= 128, `Starter prompt exceeds 128 chars: ${prompt}`);
  }
  for (const key of ["logo", "composerIcon"]) {
    const assetPath = path.resolve(pluginRoot, manifest.interface[key]);
    assert.ok(fs.statSync(assetPath).isFile(), `Missing ${key} asset`);
    const bytes = fs.readFileSync(assetPath);
    assert.ok(bytes.length > 0 && bytes.length <= 51200, `${key} asset should be non-empty and <= 50KB`);
    assert.deepEqual([...bytes.subarray(0, 8)], [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a], `${key} must be PNG`);
  }
});

test("remote-only HTTPS MCP configuration with no local commands, hooks or secrets", () => {
  assert.deepEqual(mcpConfig, {
    mcpServers: {
      openclips: {
        url: "https://mcp.openclips.ai",
      },
    },
  });
  assert.deepEqual(walkRelative(pluginRoot).sort(), [
    ".codex-plugin/plugin.json",
    ".mcp.json",
    "README.md",
    "assets/icon.png",
  ]);
  for (const key of ["hooks", "skills", "apps"]) {
    assert.ok(!(key in manifest), `Unexpected key ${key} in remote-only manifest`);
  }
});

test("README documents cold-start prompt, OAuth, Credit quote check, timeout and disconnect", () => {
  const guide = read("plugins/openclips/README.md");
  assert.ok(guide.includes(manifest.interface.defaultPrompt[0]));
  assert.ok(guide.includes(manifest.interface.defaultPrompt[1]));
  for (const term of ["https://mcp.openclips.ai", "OAuth", "Credit quote", "times out", "500 Credits", "Sign out of OpenClips"]) {
    assert.ok(guide.includes(term), `README missing expected guidance: ${term}`);
  }
});
