import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(fileURLToPath(new URL("../..", import.meta.url)));
const pluginDir = path.join(repoRoot, "plugins", "otterly");
const skills = ["otterly-lucky", "otterly-daily", "otterly-health"];

test("manifest matches marketplace entry", () => {
  const manifest = JSON.parse(
    fs.readFileSync(path.join(pluginDir, ".codex-plugin", "plugin.json"), "utf8"),
  );
  const marketplace = JSON.parse(
    fs.readFileSync(path.join(repoRoot, ".agents", "plugins", "marketplace.json"), "utf8"),
  );
  const entry = marketplace.plugins.find((p) => p.name === "otterly");
  assert.ok(entry, "marketplace entry exists");
  assert.equal(manifest.name, entry.name);
  assert.equal(entry.source.path, "./plugins/otterly");
  assert.equal(manifest.interface.category, entry.category);
});

test("each skill has SKILL.md with matching name and no paid funnel", () => {
  for (const skill of skills) {
    const text = fs.readFileSync(
      path.join(pluginDir, "skills", skill, "SKILL.md"),
      "utf8",
    );
    assert.match(text, new RegExp(`^name: ${skill}$`, "m"));
    assert.doesNotMatch(text, /capafy|US\$|full version/i);
    const yaml = fs.readFileSync(
      path.join(pluginDir, "skills", skill, "agents", "openai.yaml"),
      "utf8",
    );
    assert.match(yaml, /^interface:$/m);
  }
});

test("sleep_score.py runs and scores a good night higher than a bad one", () => {
  const script = path.join(
    pluginDir, "skills", "otterly-health", "scripts", "sleep_score.py",
  );
  const run = (args) =>
    execFileSync("python3", [script, ...args], { encoding: "utf8" });
  const good = run(["--hours", "8", "--regularity", "90", "--interruptions", "0"]);
  const bad = run(["--hours", "4.5", "--regularity", "30", "--interruptions", "6"]);
  const score = (out) => Number(out.match(/\d+(?:\.\d+)?/)?.[0]);
  assert.ok(Number.isFinite(score(good)), good);
  assert.ok(score(good) > score(bad), `${good} vs ${bad}`);
});

test("no credentials or personal paths in the package", () => {
  const walk = (dir) =>
    fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
      e.isDirectory() ? walk(path.join(dir, e.name)) : [path.join(dir, e.name)],
    );
  for (const file of walk(pluginDir)) {
    if (!/\.(md|json|yaml|py)$/.test(file)) continue;
    const text = fs.readFileSync(file, "utf8");
    assert.doesNotMatch(text, /\/home\/|api[_-]?key\s*[:=]|Bearer\s+\S+/i, file);
  }
});
