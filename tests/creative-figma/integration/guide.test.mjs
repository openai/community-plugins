import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, realpathSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";
import { cli, manifest, plugin, workspace } from "../support/cli.mjs";

test("a new user can locate the real Last Light recipe without opening Figma", t => {
  const run = workspace(t);
  assert.equal(run(["--version"]), manifest.version);
  const guide = run(["guide"]);
  assert.equal(guide.example.recipe, "last-light");
  const recipe = join(cli, "examples/last-light/posters.mjs");
  assert.equal(realpathSync(guide.example.path), realpathSync(recipe));
  const source = readFileSync(recipe);
  assert.equal(guide.example.sha256, createHash("sha256").update(source).digest("hex"));
  assert.match(source.toString(), /19:30/);
  assert.equal(run(["status"]).total, 0);
});

test("CAPE keeps in-place edits, additions and approved copies distinct", t => {
  const guide = workspace(t)(["guide"]);
  assert.equal(guide.principle, "Maximize expressive freedom. Minimize uncertainty about the consequences of actions.");
  for (const file of ["README.md", "skills/creative-figma/SKILL.md"]) {
    assert.ok(readFileSync(join(plugin, file), "utf8").includes(guide.principle));
  }
  assert.match(guide.continueWork.edit, /revise --from ID --baseline/);
  assert.match(guide.continueWork.add, /explore .*--destination PAGE_ID/);
  assert.match(guide.continueWork.copy, /promote .*--frame FRAME_ID --destination PAGE_ID/);
  assert.match(guide.editing, /separate page only when requested/);
});
