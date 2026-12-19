import assert from "node:assert/strict";
import { cpSync, lstatSync, mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";

const root = join(import.meta.dirname, "..", "..");
const name = "i-am-human";
const plugin = join(root, "plugins", name);
const skill = "draft-and-edit-prose";
const languages = ["ar", "de", "en", "es", "et", "fr", "he", "it", "pl", "ru", "uk", "zh"];
const read = (dir, file) => readFileSync(join(dir, file), "utf8");

test("the marketplace offers the skill by its installed name", () => {
  const catalog = JSON.parse(read(root, ".agents/plugins/marketplace.json"));
  const entry = catalog.plugins.find((item) => item.name === name);
  assert.deepEqual(entry.source, { source: "local", path: "./plugins/i-am-human" });
  assert.deepEqual(entry.policy, { installation: "AVAILABLE", authentication: "ON_USE" });
  const manifest = JSON.parse(read(plugin, ".codex-plugin/plugin.json"));
  assert.equal(manifest.name, name);
  assert.equal(manifest.skills, "./skills/");
  assert.equal(manifest.license, "MIT");
  assert.match(read(plugin, "LICENSE"), /MIT License/);
  const prompts = manifest.interface.defaultPrompt;
  assert.ok(prompts.length >= 1 && prompts.length <= 3);
  for (const prompt of prompts) {
    assert.ok([...prompt].length <= 128);
    assert.deepEqual(prompt.match(/\$[\w:-]+/g), ["$" + name + ":" + skill]);
  }
});

test("the installed package is instruction-only and contains no executable integrations", () => {
  const manifest = JSON.parse(read(plugin, ".codex-plugin/plugin.json"));
  assert.deepEqual(manifest.interface.capabilities, ["Read"]);
  for (const key of ["hooks", "commands", "mcpServers", "apps", "extensions"]) {
    assert.ok(!Object.hasOwn(manifest, key), key);
  }
  const files = [];
  for (const file of readdirSync(plugin, { recursive: true })) {
    const stat = lstatSync(join(plugin, file));
    if (stat.isDirectory()) continue;
    assert.ok(stat.isFile(), file);
    files.push(file);
  }
  assert.deepEqual(files.sort(), [
    "LICENSE", "README.md", join(".codex-plugin", "plugin.json"),
    join("skills", skill, "SKILL.md"),
    ...languages.map((code) => join("skills", skill, "references", code + ".md")),
  ].sort());
});

test("all 12 language links resolve in a standalone copy of the plugin", (t) => {
  const temp = mkdtempSync(join(tmpdir(), "i-am-human-"));
  t.after(() => rmSync(temp, { recursive: true, force: true }));
  const copy = join(temp, name);
  cpSync(plugin, copy, { recursive: true });
  const dir = join(copy, "skills", skill);
  const source = read(dir, "SKILL.md");
  assert.match(source, /^---\r?\nname: draft-and-edit-prose\r?\ndescription: .+\r?\n---/);
  const links = [...source.matchAll(/\]\(([^)]+)\)/g)].map((match) => match[1]);
  assert.deepEqual(links.sort(), languages.map((code) => "references/" + code + ".md"));
  for (const link of links) {
    const guide = read(dir, link);
    assert.match(guide, /^# .+/, link);
    const code = link.slice("references/".length, -3);
    assert.ok(guide.split("\n", 1)[0].includes(code), link);
    assert.doesNotMatch(guide, /\uFFFD/u, link);
  }
});
