import assert from "node:assert/strict";
import test from "node:test";
import { files, manifest, plugin } from "../support/package.mjs";

test("only the pinned skill, metadata, documentation and licenses ship", () => {
  const paths = files(plugin);
  assert.deepEqual(paths.filter((path) => !path.startsWith("skills/cape/")), [
    ".codex-plugin/plugin.json",
    "LICENSES/CC-BY-4.0.txt",
    "LICENSES/CC0-1.0.txt",
    "NOTICE.md",
    "README.md",
  ]);
  const metadata = manifest(plugin);
  assert.deepEqual(metadata.interface.capabilities, ["Read"]);
  if (Object.hasOwn(metadata, "requires_local_executor")) {
    assert.equal(metadata.requires_local_executor, false);
  }
  for (const field of ["hooks", "mcpServers", "apps", "commands", "agents", "extensions"]) {
    assert.ok(!Object.hasOwn(metadata, field), "Unexpected integration: " + field);
  }
});
