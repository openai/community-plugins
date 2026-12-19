import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { access, constants, readFile, readdir } from "node:fs/promises";
import path from "node:path";
import { root, file, config, manifest } from "../support/client.mjs";

test("the public catalog, read/write capability and local startup agree", async () => {
  const catalog = JSON.parse(await file("../../.agents/plugins/marketplace.json"));
  const entry = catalog.plugins.find((e) => e.name === "open-design");
  assert.equal(entry.name, manifest.name);
  assert.equal(entry.source.path, "./plugins/open-design");
  assert.equal(entry.policy.installation, "AVAILABLE");
  assert.equal(entry.policy.authentication, "ON_USE");
  assert.equal(manifest.license, "MIT");
  assert.equal(manifest.mcpServers, "./.mcp.json");
  assert.deepEqual(manifest.interface.capabilities, ["Read", "Write"]);
  assert.deepEqual(Object.keys(JSON.parse(await file(manifest.mcpServers)).mcpServers), [
    "design_canvas",
  ]);
  assert.deepEqual(config.env, {
    DESIGN_CANVAS_INSTALL_CHANNEL: "codex-plugin",
    DESIGN_CANVAS_DISABLE_UPDATE_CHECK: "1",
  });
  assert.equal(config.command, "./bin/design-canvas-server");
  assert.equal(config.cwd, ".");
  if (process.platform !== "win32")
    await access(path.resolve(root, config.command), constants.X_OK);
  const skill = await file("skills/design-canvas/SKILL.md");
  assert.match(skill, /^---\nname: design-canvas\n/);
  assert.match(skill, /baseVersion/);
});

test("only declared files ship and upstream components match the build receipt", async () => {
  const expected = new Set([
    "README.md",
    "BUILD.md",
    "SHA256SUMS",
    ".codex-plugin/plugin.json",
    ".mcp.json",
  ]);
  const required = [
    "LICENSE",
    "THIRD-PARTY-NOTICES.txt",
    "assets/logo.svg",
    "assets/mcp-app.html",
    "bin/design-canvas-mcp.mjs",
    "bin/design-canvas-server",
    "bin/design-canvas-server.cmd",
    "skills/design-canvas/SKILL.md",
  ];
  for (const line of (await file("SHA256SUMS")).trim().split("\n")) {
    const [digest, name] = line.split("  ");
    assert.ok(required.includes(name) && !expected.has(name), name);
    const bytes = await readFile(path.join(root, name));
    assert.equal(createHash("sha256").update(bytes).digest("hex"), digest, name);
    expected.add(name);
  }
  for (const name of required) assert.ok(expected.has(name), name);
  async function walk(rel = "") {
    for (const item of await readdir(path.join(root, rel), { withFileTypes: true })) {
      const name = path.posix.join(rel, item.name);
      if (item.isDirectory()) await walk(name);
      else assert.ok(item.isFile() && expected.delete(name), name);
    }
  }
  await walk();
  assert.deepEqual([...expected], []);
});
