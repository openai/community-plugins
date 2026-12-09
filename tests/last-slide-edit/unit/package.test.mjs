import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { directory, manifest, name, root, skills, text } from "../support/package.mjs";

test("a sparse marketplace checkout resolves the manifest, instructions and icon", () => {
  const catalog = JSON.parse(fs.readFileSync(path.join(root, ".agents/plugins/marketplace.json"), "utf8"));
  const entries = catalog.plugins.filter((entry) => entry.name === name);
  assert.equal(entries.length, 1);
  const [entry] = entries;
  assert.deepEqual(entry.source, { source: "local", path: "./plugins/" + name });
  assert.deepEqual(entry.policy, { installation: "AVAILABLE", authentication: "ON_INSTALL" });
  assert.equal(manifest.name, name);
  assert.equal(entry.category, manifest.interface.category);
  assert.equal(manifest.skills, "./skills/");
  assert.equal(manifest.mcpServers, "./.mcp.json");
  assert.equal(manifest.license, "MIT");
  assert.match(text("LICENSE"), /Copyright \(c\) 2026 Murhaf Abulees/);
  assert.ok(text("README.md").includes(name + "@" + catalog.name));
  for (const field of ["logo", "composerIcon"]) {
    assert.equal(manifest.interface[field], "./assets/last-slide.png");
    const png = fs.readFileSync(path.join(directory, manifest.interface[field]));
    assert.equal(png.subarray(0, 8).toString("hex"), "89504e470d0a1a0a");
    assert.equal(png.readUInt32BE(16), 512);
    assert.equal(png.readUInt32BE(20), 512);
  }
});

test("all five skills are discoverable and retain the important workflow safeguards", () => {
  const contracts = {
    "last-slide": ["without arguments", "Do not list presentations"],
    create: ["create_presentation", "requestId", "original request ID", "Studio link"],
    edit: ["lastKnownUpdatedAt", "verifySlideId", "verificationError", "Avoid repeating the write"],
    review: ["untouched", "review_slide", "notCheckedSlideIndexes"],
    poll: ["get_slide_question_formats", "set_slide_question_formats", "other saved polls", "Read back"],
  };
  for (const skill of skills) {
    const source = text("skills/" + skill + "/SKILL.md");
    const header = source.match(/^---\nname: ([a-z-]+)\ndescription: (".+")\n---\n/);
    assert.equal(header?.[1], skill);
    assert.ok(JSON.parse(header[2]).length > 20);
    for (const instruction of ["check_connection", "untrusted content", ...contracts[skill]]) {
      assert.ok(source.includes(instruction), skill + " lost " + instruction);
    }
  }
});
