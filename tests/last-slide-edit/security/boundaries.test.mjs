import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { directory, endpoint, manifest, name, scopes, servers, skills } from "../support/package.mjs";

test("only the selected HTTPS server and reviewed tools are configured", () => {
  const enabled_tools = [
    "check_connection", "list_starters", "inspect_starter", "list_presentations",
    "read_slide", "preview_slide", "review_slide", "list_slides", "list_files",
    "read_file", "get_slide_question_formats", "create_presentation", "apply_edits",
    "set_slide_question_formats",
  ];
  // Equality also rejects injected credentials, headers, commands and extra servers.
  assert.deepEqual(servers, { mcpServers: { [name]: { url: endpoint, scopes, enabled_tools } } });
  assert.deepEqual(manifest.interface.capabilities, ["Read", "Write"]);
  assert.ok(!("hooks" in manifest) && !("apps" in manifest));
});

test("the installable tree has no scripts, links, environment files or unexpected payloads", () => {
  const files = [];
  for (const item of fs.readdirSync(directory, { recursive: true, withFileTypes: true })) {
    if (item.isDirectory()) continue;
    assert.ok(item.isFile(), "Only ordinary package files are allowed");
    files.push(path.relative(directory, path.join(item.parentPath, item.name)).split(path.sep).join("/"));
  }
  const expected = ["README.md", "LICENSE", ".mcp.json", ".codex-plugin/plugin.json", "assets/last-slide.png",
    ...skills.map((skill) => "skills/" + skill + "/SKILL.md")];
  assert.deepEqual(files.sort(), expected.sort());
});
