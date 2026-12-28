import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";
import { files, manifest, plugin, read, root } from "../support/package.mjs";

test("the catalog exposes one opt-in CAPE skill", () => {
  const catalog = JSON.parse(read(root, ".agents/plugins/marketplace.json"));
  const entries = catalog.plugins.filter(({ name }) => name === "cape");
  assert.equal(entries.length, 1);
  const [entry] = entries;
  assert.deepEqual(entry.source, { source: "local", path: "./plugins/cape" });
  assert.deepEqual(entry.policy, { installation: "AVAILABLE", authentication: "ON_USE" });
  assert.equal(entry.category, "Developer Tools");
  const metadata = manifest(plugin);
  assert.equal(metadata.name, entry.name);
  assert.equal(metadata.interface.category, entry.category);
  assert.equal(metadata.version, "1.0.0");
  assert.equal(metadata.license, "CC-BY-4.0 AND CC0-1.0");
  assert.equal(metadata.skills, "./skills/");
  const prompts = metadata.interface.defaultPrompt;
  assert.ok(prompts.length >= 1 && prompts.length <= 3);
  for (const prompt of prompts) {
    assert.match(prompt, /\$cape:cape\b/);
    assert.ok([...prompt].length <= 128);
  }
});

test("the skill and ten references match cape-principle v1.0.0 byte for byte", () => {
  const dir = join(plugin, "skills/cape");
  const paths = files(dir);
  assert.equal(paths.length, 11);
  const hash = createHash("sha256");
  for (const path of paths) {
    hash.update(path).update("\0").update(readFileSync(join(dir, path))).update("\0");
  }
  assert.equal(hash.digest("hex"), "db1542a11d22d7c269109b798d778a2c46176f9e1753f2c95eef19f3d33d2b03");
});
