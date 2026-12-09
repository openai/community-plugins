import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { directory, endpoint, manifest, name, root } from "../support/package.mjs";

const executable = process.env.LAST_SLIDE_CODEX_BIN;

test("Codex installs from just the sparse paths, discovers the HTTP server and removes it", {
  skip: !executable && "Set LAST_SLIDE_CODEX_BIN to the absolute Codex executable path",
}, (t) => {
  assert.ok(path.isAbsolute(executable));
  const parent = fs.realpathSync(os.tmpdir());
  const home = fs.mkdtempSync(path.join(parent, "last-slide-codex-"));
  t.after(() => {
    assert.equal(fs.realpathSync(home), home);
    assert.equal(path.dirname(home), parent);
    fs.rmSync(home, { recursive: true });
  });
  const market = path.join(home, "marketplace");
  const catalog = ".agents/plugins/marketplace.json";
  fs.mkdirSync(path.dirname(path.join(market, catalog)), { recursive: true });
  fs.copyFileSync(path.join(root, catalog), path.join(market, catalog));
  fs.cpSync(directory, path.join(market, "plugins", name), { recursive: true });

  // Never consult a developer's profile, session, tokens or project config.
  const env = Object.fromEntries(Object.entries(process.env).filter(([key]) =>
    /^(path|pathext|systemroot|windir|comspec|lang)$/i.test(key)));
  Object.assign(env, {
    HOME: home, USERPROFILE: home, CODEX_HOME: path.join(home, ".codex"),
    APPDATA: home, LOCALAPPDATA: home, XDG_CONFIG_HOME: home, XDG_CACHE_HOME: home,
    TMPDIR: home, TEMP: home, TMP: home, DO_NOT_TRACK: "1",
  });
  fs.mkdirSync(env.CODEX_HOME);
  const run = (...args) => execFileSync(executable, args, {
    cwd: home, env, encoding: "utf8", windowsHide: true, timeout: 30000,
    stdio: ["ignore", "pipe", "pipe"],
  });
  const id = name + "@community-plugins";
  run("plugin", "marketplace", "add", market);
  const receipt = JSON.parse(run("plugin", "add", id, "--json"));
  assert.equal(receipt.version, manifest.version);
  assert.ok(JSON.parse(run("plugin", "list", "--json")).installed.some(
    (plugin) => plugin.pluginId === id && plugin.enabled));
  assert.ok(run("mcp", "get", name).includes(endpoint));
  run("plugin", "remove", id);
  run("plugin", "marketplace", "remove", "community-plugins");
  assert.deepEqual(JSON.parse(run("plugin", "list", "--json")).installed, []);
  assert.deepEqual(JSON.parse(run("plugin", "marketplace", "list", "--json")).marketplaces, []);
});
