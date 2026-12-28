import assert from "node:assert/strict";
import { lstatSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

export const root = fileURLToPath(new URL("../../../", import.meta.url));
export const plugin = join(root, "plugins/cape");
export const read = (dir, name) => readFileSync(join(dir, name), "utf8");
export const manifest = (dir) => JSON.parse(read(dir, ".codex-plugin/plugin.json"));

// Always use forward slashes for the release digest, independent of the host.
export function files(dir, prefix = "") {
  assert.ok(lstatSync(dir).isDirectory(), dir);
  return readdirSync(dir).flatMap((entry) => {
    const path = join(dir, entry);
    const stat = lstatSync(path);
    if (stat.isDirectory()) return files(path, prefix + entry + "/");
    assert.ok(stat.isFile(), "Expected a regular file: " + path);
    return prefix + entry;
  }).sort();
}
