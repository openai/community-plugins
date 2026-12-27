import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";
import { cli, json, manifest, plugin } from "../support/cli.mjs";

test("the marketplace ships the published skill and its license unchanged", () => {
  const pkg = json(join(plugin, "package.json"));
  const release = json(join(cli, "package.json"));
  assert.equal(manifest.name, "creative-figma");
  assert.equal(manifest.name, release.name);
  assert.equal(manifest.version, release.version);
  assert.equal(pkg.version, release.version);
  assert.deepEqual(pkg.devDependencies, { "creative-figma": release.version });
  assert.equal(manifest.license, release.license);
  assert.equal(manifest.skills, "./skills/");
  for (const file of ["skills/creative-figma/SKILL.md", "LICENSE"]) {
    assert.deepEqual(readFileSync(join(plugin, file)), readFileSync(join(cli, file)));
  }
});

test("the first prompt is offline and the interface discloses live write access", () => {
  const ui = manifest.interface;
  assert.equal(manifest.requires_local_executor, true);
  assert.deepEqual(ui.capabilities, ["Read", "Write"]);
  assert.match(ui.defaultPrompt[0], /offline guide/i);
  assert.match(ui.longDescription, /Autonomous/);
  assert.ok(ui.longDescription.includes("creative-figma@" + manifest.version));
  assert.equal(ui.privacyPolicyURL, manifest.repository + "/blob/main/PRIVACY.md");
  for (const file of [ui.logo, ui.composerIcon]) {
    assert.equal(file, "./assets/logo.png");
    assert.equal(readFileSync(join(plugin, file)).subarray(1, 4).toString(), "PNG");
  }
});
