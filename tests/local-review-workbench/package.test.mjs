import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

const repoRoot = fileURLToPath(new URL("../..", import.meta.url));
const pluginRoot = path.join(repoRoot, "plugins", "local-review-workbench");

function walk(root) {
  return fs.readdirSync(root, { withFileTypes: true }).flatMap((entry) => {
    const file = path.join(root, entry.name);
    assert.equal(fs.lstatSync(file).isSymbolicLink(), false, `Unexpected symlink: ${file}`);
    return entry.isDirectory() ? walk(file) : [file];
  });
}

function resolveResource(root, from, target) {
  assert.equal(path.isAbsolute(target), false, `Absolute package reference: ${target}`);
  const resolved = path.resolve(from, target);
  const relative = path.relative(root, resolved);
  assert.ok(
    relative !== ".." && !relative.startsWith(`..${path.sep}`) && !path.isAbsolute(relative),
    `Reference escapes package: ${target}`,
  );
  assert.ok(fs.existsSync(resolved), `Missing package reference: ${target}`);
  return resolved;
}

function inspectResources(root) {
  const manifest = JSON.parse(fs.readFileSync(path.join(root, ".codex-plugin/plugin.json"), "utf8"));
  const skillsRoot = resolveResource(root, root, manifest.skills);
  assert.ok(fs.statSync(skillsRoot).isDirectory());
  for (const key of ["logo", "composerIcon"]) {
    if (manifest.interface[key]) {
      assert.ok(fs.statSync(resolveResource(root, root, manifest.interface[key])).isFile());
    }
  }

  const files = walk(root);
  const skillFiles = walk(skillsRoot).filter((file) => path.basename(file) === "SKILL.md");
  assert.equal(skillFiles.length, 1, "Expected one skill under the manifest's skills directory");
  const [skillFile] = skillFiles;
  const source = fs.readFileSync(skillFile, "utf8");
  const frontmatter = source.match(/^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/)?.[1];
  assert.ok(frontmatter, `Missing skill frontmatter: ${skillFile}`);
  const name = frontmatter.match(/^name:\s*["']?([a-z0-9-]+)["']?\s*$/m)?.[1];
  assert.ok(name, `Missing valid skill name: ${skillFile}`);
  assert.match(frontmatter, /^description:\s*\S/m, `Missing skill description: ${skillFile}`);
  assert.equal(path.basename(path.dirname(skillFile)), name);
  const metadata = fs.readFileSync(path.join(path.dirname(skillFile), "agents/openai.yaml"), "utf8");
  assert.match(metadata, /^policy:\r?\n[ \t]+allow_implicit_invocation: false\r?$/m);
  const skillPrompt = metadata.match(/^[ \t]+default_prompt:[ \t]*(.+)$/m)?.[1];
  assert.ok(skillPrompt, "Missing skill picker prompt");
  const selector = "$" + manifest.name + ":" + name;
  // Codex omits overlong starters from plugin/list and plugin/read, even
  // when pasting the same text directly would invoke the installed skill.
  const prompts = manifest.interface.defaultPrompt;
  assert.ok(Array.isArray(prompts) && prompts.length >= 1 && prompts.length <= 3,
    "Provide one to three marketplace starter prompts");
  for (const prompt of prompts) {
    const normalized = prompt.trim().replace(/\s+/gu, " ");
    assert.ok([...normalized].length <= 128, "Codex drops starter prompts over 128 characters");
  }
  for (const prompt of [...prompts, skillPrompt]) {
    assert.deepEqual(prompt.match(/\$[\w:-]+/g), [selector], "Use the installed skill name");
  }

  // Inline Markdown links are the package's documented local-resource convention.
  for (const file of files.filter((file) => file.endsWith(".md"))) {
    const source = fs.readFileSync(file, "utf8");
    for (const [, raw] of source.matchAll(/\]\(([^\s)]+)(?:\s+"[^"]*")?\)/g)) {
      const target = raw.replace(/^<|>$/g, "");
      if (target.startsWith("#") || /^https:\/\//.test(target)) continue;
      assert.doesNotMatch(target, /^[a-z][a-z\d+.-]*:/i, `Unsupported resource URI in ${file}`);
      resolveResource(root, path.dirname(file), decodeURIComponent(target.split(/[?#]/)[0]));
    }
  }
}

test("manifest and catalog preserve an opt-in skills-only package", () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(pluginRoot, ".codex-plugin/plugin.json"), "utf8"));
  const catalog = JSON.parse(fs.readFileSync(path.join(repoRoot, ".agents/plugins/marketplace.json"), "utf8"));
  const entry = catalog.plugins.find(({ name }) => name === "local-review-workbench");
  assert.ok(entry, "Plugin must be discoverable in the marketplace");
  assert.equal(manifest.name, entry.name);
  assert.deepEqual(manifest.interface.capabilities, ["Read"]);
  assert.deepEqual(entry.source, { source: "local", path: "./plugins/local-review-workbench" });
  assert.deepEqual(entry.policy, { installation: "AVAILABLE", authentication: "ON_USE" });
  for (const field of ["mcpServers", "apps", "hooks", "commands"]) {
    assert.equal(Object.hasOwn(manifest, field), false, `Unexpected executable integration: ${field}`);
  }
  assert.equal(manifest.license, "Apache-2.0");
  assert.equal(fs.readFileSync(path.join(pluginRoot, "LICENSE"), "utf8"), fs.readFileSync(path.join(repoRoot, "LICENSE"), "utf8"));
});

test("a sparse copied package resolves its skills, prompts, and local references", () => {
  const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), "local-review-workbench-"));
  try {
    walk(pluginRoot); // Reject symlinks before copying.
    const isolatedRoot = path.join(tempRoot, "plugin");
    fs.cpSync(pluginRoot, isolatedRoot, { recursive: true });
    inspectResources(isolatedRoot);
  } finally {
    fs.rmSync(tempRoot, { recursive: true, force: true });
  }
});

test("package contains no runtime integration or obvious private-content leaks", () => {
  const forbidden = [
    /\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}/,
    /\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})/,
    /-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/,
    /https?:\/\/[^\s/]*(?:openai\.(?:enterprise\.)?slack\.com|openai-corpws\.slack\.com|apps\.openai\.org)\b/,
    /https?:\/\/github\.com\/openai\/(?:openai|codex-internal)(?:[\s/#?]|$)/,
    /(?:\/Users\/|\/home\/(?:dev-user|agent)\/)/,
  ];
  for (const file of walk(pluginRoot)) {
    const relative = path.relative(pluginRoot, file).split(path.sep).join("/");
    assert.doesNotMatch(relative, /(?:^|\/)(?:node_modules|scripts|hooks)(?:\/|$)/);
    assert.doesNotMatch(relative, /(?:^|\/)(?:package(?:-lock)?\.json|\.mcp\.json|\.env(?:\..*)?)$/);
    if (/\.(?:mjs|js|cjs|py|sh|wasm|node)$/.test(relative)) {
      assert.ok(relative.startsWith("fixtures/"), `Executable source outside synthetic fixtures: ${relative}`);
    }
    const source = fs.readFileSync(file, "utf8");
    for (const pattern of forbidden) {
      assert.doesNotMatch(source, pattern, `Potential private content in ${relative}`);
    }
  }
});

const fixtureRoot = path.join(pluginRoot, "fixtures", "compatibility");
const expected = JSON.parse(fs.readFileSync(path.join(fixtureRoot, "expected.json"), "utf8"));
const { widgetNames } = await import(pathToFileURL(path.join(fixtureRoot, "consumer.mjs")));

test("the scored change breaks the old caller at the documented response field", async () => {
  const { finding } = expected;
  assert.equal(finding.consumer, "consumer.mjs");
  assert.equal(finding.path, "after/api.mjs");
  const file = path.join(fixtureRoot, finding.path);
  const lines = fs.readFileSync(file, "utf8").split(/\r?\n/);
  assert.match(lines[finding.line - 1], /\bwidgets\s*:/, "Check the answer key's line number");
  const before = await import(pathToFileURL(path.join(fixtureRoot, "before", "api.mjs")));
  const after = await import(pathToFileURL(file));
  assert.deepEqual(widgetNames(before.listWidgets()), expected.defaultNames);
  assert.throws(() => widgetNames(after.listWidgets()), TypeError);
  const limited = after.listWidgets({ limit: 1 });
  assert.deepEqual(widgetNames({ items: limited.widgets }), expected.limitedNames);
  for (const limit of [0, 101, 1.5, "1", Infinity]) {
    assert.throws(() => after.listWidgets({ limit }), RangeError);
  }
});

test("the clean comparison preserves the same caller and enforces the limit", async () => {
  const { listWidgets } = await import("./fixtures/compatible.mjs");
  assert.deepEqual(widgetNames(listWidgets()), expected.defaultNames);
  assert.deepEqual(widgetNames(listWidgets({ limit: 1 })), expected.limitedNames);
  assert.deepEqual(widgetNames(listWidgets({ limit: 100 })), expected.defaultNames);
  for (const limit of [0, 101, 1.5, "1", Infinity]) {
    assert.throws(() => listWidgets({ limit }), RangeError);
  }
});
