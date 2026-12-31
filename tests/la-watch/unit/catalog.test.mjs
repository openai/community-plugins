import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { plugin, readJson, root } from "../support/package.mjs";

test("the catalogue selects a standalone plugin with local assets and one skill", () => {
  const catalog = readJson(path.join(root, ".agents/plugins/marketplace.json"));
  const entries = catalog.plugins.filter((entry) => entry.name === "la-watch");
  assert.equal(entries.length, 1);
  assert.equal(entries[0].source.source, "local");
  assert.equal(path.resolve(root, entries[0].source.path), plugin);
  const manifest = readJson(path.join(plugin, ".codex-plugin/plugin.json"));
  assert.equal(manifest.name, entries[0].name);
  assert.equal(manifest.mcpServers, undefined);
  const skills = path.resolve(plugin, manifest.skills);
  assert.deepEqual(fs.readdirSync(skills), ["watch"]);
  for (const asset of ["composerIcon", "logo", "logoDark"]) {
    assert.ok(fs.statSync(path.resolve(plugin, manifest.interface[asset])).isFile());
  }
  assert.ok(fs.statSync(path.join(skills, "watch/SKILL.md")).isFile());
});
