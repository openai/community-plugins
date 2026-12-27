import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

export const plugin = resolve(import.meta.dirname, "../../../plugins/creative-figma");
export const cli = join(plugin, "node_modules/creative-figma");
export const json = path => JSON.parse(readFileSync(path, "utf8"));
export const manifest = json(join(plugin, ".codex-plugin/plugin.json"));

// Use only the locked development install, even if another CLI is on PATH.
export function workspace(t) {
  const cwd = mkdtempSync(join(tmpdir(), "creative-figma-"));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  const env = {
    HOME: cwd, USERPROFILE: cwd, TMPDIR: cwd, TEMP: cwd, TMP: cwd,
    CREATIVE_FIGMA_HOME: join(cwd, "private"),
  };
  if (process.platform === "win32") env.SystemRoot = process.env.SystemRoot;
  return function run(args, expectedExit = 0) {
    const result = spawnSync(process.execPath, [join(cli, "bin/creative-figma"), ...args], {
      cwd, env, encoding: "utf8", timeout: 15000,
    });
    if (result.error) throw result.error;
    assert.equal(result.status, expectedExit, result.stderr || result.stdout);
    if (args[0] === "--version") return result.stdout.trim();
    return JSON.parse(expectedExit ? result.stderr : result.stdout);
  };
}
