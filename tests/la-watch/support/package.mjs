import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const root = fileURLToPath(new URL("../../../", import.meta.url));
export const plugin = path.join(root, "plugins/la-watch");

export function readJson(file) {
  return JSON.parse(fs.readFileSync(file, "utf8"));
}

export function copyPackage(t) {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), "watch test "));
  t.after(() => fs.rmSync(home, { recursive: true, force: true }));
  const copy = path.join(home, "installed plugin");
  fs.cpSync(plugin, copy, { recursive: true, verbatimSymlinks: true });
  const script = path.join(copy, "skills/watch/scripts/watch.py");
  function run(args, payload) {
    const result = spawnSync("python3", ["-I", "-B", ...args], {
      cwd: home,
      env: {
        HOME: home,
        CODEX_HOME: path.join(home, "codex home"),
        TMPDIR: home,
        PATH: process.env.PATH,
      },
      input: payload === undefined ? "" : JSON.stringify(payload),
      timeout: 30000,
      encoding: "utf8",
    });
    assert.ifError(result.error);
    assert.equal(result.status, 0, result.stderr + result.stdout);
    return result.stdout.trim();
  }
  return { copy, script, run };
}
