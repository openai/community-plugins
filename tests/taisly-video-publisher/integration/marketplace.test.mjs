import assert from "node:assert/strict";
import { cpSync, mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { manifest, name, root } from "../support/package.mjs";

test("a sparse checkout resolves the catalog entry and all packaged resources", (t) => {
  const catalog = JSON.parse(readFileSync(join(root, ".agents/plugins/marketplace.json"), "utf8"));
  const matches = catalog.plugins.filter((entry) => entry.name === name);
  assert.equal(matches.length, 1);
  const [entry] = matches;
  assert.deepEqual(entry.source, { source: "local", path: "./plugins/" + name });
  assert.deepEqual(entry.policy, { installation: "AVAILABLE", authentication: "ON_USE" });
  assert.equal(entry.category, manifest.interface.category);

  const checkout = mkdtempSync(join(tmpdir(), "taisly-package-"));
  t.after(() => rmSync(checkout, { recursive: true, force: true }));
  const dir = join(checkout, entry.source.path);
  cpSync(join(root, entry.source.path), dir, { recursive: true });
  const load = (...paths) => readFileSync(join(dir, ...paths), "utf8");
  const installed = JSON.parse(load(".codex-plugin/plugin.json"));
  assert.equal(installed.name, entry.name);
  assert.equal(installed.license, "MIT");
  assert.match(load("LICENSE"), /MIT License/);
  assert.match(load(installed.skills, "cross-post-video", "SKILL.md"), /name: cross-post-video/);
  assert.ok(JSON.parse(load(installed.mcpServers)).mcpServers.taisly.url);
  for (const path of [installed.interface.logo, installed.interface.composerIcon]) {
    const icon = readFileSync(join(dir, path));
    assert.equal(icon.subarray(0, 8).toString("hex"), "89504e470d0a1a0a");
    assert.equal(icon.readUInt32BE(16), icon.readUInt32BE(20));
  }
});
