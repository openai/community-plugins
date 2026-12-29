import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(fileURLToPath(new URL("../../..", import.meta.url)));
const pluginRoot = path.join(repoRoot, "plugins", "gitkb");
const readJson = (...parts) => JSON.parse(fs.readFileSync(path.join(...parts), "utf8"));

const manifest = readJson(pluginRoot, ".codex-plugin", "plugin.json");
const marketplace = readJson(repoRoot, ".agents", "plugins", "marketplace.json");
const rootPackage = readJson(repoRoot, "package.json");

test("the folder, the marketplace entry and the manifest share one name", () => {
  const entry = marketplace.plugins.find((plugin) => plugin.name === "gitkb");
  assert.ok(entry, "marketplace entry gitkb");
  assert.deepEqual(entry.source, { source: "local", path: "./plugins/gitkb" });
  assert.equal(manifest.name, "gitkb");
});

test("the manifest states publisher, repository, licence and version", () => {
  assert.equal(manifest.license, "MIT");
  assert.match(manifest.version, /^\d+\.\d+\.\d+$/);
  assert.equal(manifest.repository, "https://github.com/gitkb/gitkb-codex-plugin");
  assert.equal(manifest.author.name, "GitKB");
  assert.match(fs.readFileSync(path.join(pluginRoot, "LICENSE"), "utf8"), /MIT License/);
});

test("the manifest points at components that exist in the package", () => {
  assert.equal(manifest.skills, "./skills/");
  assert.equal(manifest.mcpServers, "./.mcp.json");
  for (const name of ["gitkb-knowledge", "gitkb-code-intelligence"]) {
    const skill = path.join(pluginRoot, "skills", name, "SKILL.md");
    assert.match(fs.readFileSync(skill, "utf8"), new RegExp(`^---\\nname: ${name}\\n`));
  }
  assert.ok(manifest.interface.defaultPrompt.length > 0);
});

test("the root package exposes the one master suite the dispatcher calls", () => {
  assert.equal(typeof rootPackage.scripts["test:gitkb"], "string");
});

test("the README covers what a cold-started user must know", () => {
  const readme = fs.readFileSync(path.join(pluginRoot, "README.md"), "utf8");
  for (const heading of [
    "## First Value",
    "## Code questions",
    "## Prerequisites",
    "## What the hooks block",
    "## Permissions and data",
    "## When something is missing",
  ]) {
    assert.ok(readme.includes(heading), heading);
  }
});
