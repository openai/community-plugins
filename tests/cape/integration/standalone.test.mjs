import assert from "node:assert/strict";
import { cpSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, posix } from "node:path";
import test from "node:test";
import { files, manifest, plugin, read } from "../support/package.mjs";

test("the isolated package resolves every skill link, including chapter anchors", (t) => {
  files(plugin); // Reject links before copying.
  const temp = mkdtempSync(join(tmpdir(), "cape-plugin-"));
  t.after(() => rmSync(temp, { recursive: true, force: true }));
  const copy = join(temp, "cape");
  cpSync(plugin, copy, { recursive: true });
  const { skills } = manifest(copy);
  assert.equal(skills, "./skills/");
  const dir = join(copy, skills, "cape");
  const docs = new Map(files(dir).map((path) => [path, read(dir, path)]));
  const skill = docs.get("SKILL.md");
  assert.match(skill, /^---\r?\nname: cape\r?\ndescription: \S/);
  const linked = new Set();
  for (const [file, body] of docs) {
    for (const [, href] of body.matchAll(/\]\(([^)]+)\)/g)) {
      if (href.startsWith("https://")) continue;
      const [path, anchor] = href.split("#");
      const target = posix.join(posix.dirname(file), path);
      assert.ok(docs.has(target), file + " → " + href);
      if (file === "SKILL.md") linked.add(target);
      if (!anchor) continue;
      const text = docs.get(target);
      const headings = [...text.matchAll(/^#+ (.+)$/gm)].map(([, title]) =>
        title.toLowerCase().replace(/[·.]/g, "").replaceAll(" ", "-"));
      assert.ok(text.includes('id="' + anchor + '"') || headings.includes(anchor), href);
    }
  }
  assert.deepEqual(linked, new Set([...docs.keys()].filter((path) => path !== "SKILL.md")));
  const recipes = [...skill.matchAll(/\[([^\]]+)\]\((references\/recipe-[^)]+)\)/g)];
  assert.equal(recipes.length, 7);
  for (const [, title, path] of recipes) {
    assert.equal(docs.get(path).split(/\r?\n/)[0], "# " + title);
    assert.match(docs.get(path), /conclusions\.md#conclusion-\d\d/);
  }
});

test("a lost reply leads to a recovery decision before a retry", () => {
  const dir = join(plugin, "skills/cape");
  const skill = read(dir, "SKILL.md");
  assert.match(skill, /reply went missing .*use \*Diagnose an agent failure\* before retrying/);
  const route = skill.match(/\[Diagnose an agent failure\]\(([^)]+)\)/);
  assert.equal(route?.[1], "references/recipe-diagnose-agent-failure.md");
  const recipe = read(dir, route[1]);
  assert.match(recipe, /B completed .* \| Verify the existing effects\. Leave B alone\./);
  assert.match(recipe, /B is pending, .* \| Withhold a fresh replacement\./);
  assert.match(recipe, /B failed before any effect .*can never take effect \| If .*still authorized and valid, replace B alone\./);
});
