import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const repoRoot = path.resolve(fileURLToPath(new URL("../../..", import.meta.url)));
const pluginRoot = path.join(repoRoot, "plugins", "gitkb");
const readJson = (...parts) => JSON.parse(fs.readFileSync(path.join(...parts), "utf8"));

const walk = (dir) =>
  fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    return entry.isDirectory() ? walk(full) : [full];
  });

const { mcpServers } = readJson(pluginRoot, ".mcp.json");
const { hooks } = readJson(pluginRoot, "hooks", "hooks.json");

test("every MCP server is a local git-kb command with no network address", () => {
  assert.deepEqual(Object.keys(mcpServers).sort(), ["gitkb", "gitkb-code", "gitkb-semantic"]);
  for (const [name, server] of Object.entries(mcpServers)) {
    assert.match(server.command, /^git-kb(-code|-semantic)?$/, name);
    assert.deepEqual(server.args, ["mcp"], name);
    assert.equal(server.url, undefined, name);
    assert.equal(server.env, undefined, name);
  }
});

test("MCP servers inherit only named session variables, never a credential", () => {
  const forwarded = Object.values(mcpServers).flatMap((server) => server.env_vars ?? []);
  for (const name of forwarded) {
    assert.match(name, /^(SESSION_ACTIVITY_[A-Z_]+|ATC_ROOT|ATC_CONFIG)$/, name);
    assert.doesNotMatch(name, /(TOKEN|KEY|SECRET|PASSWORD)/, name);
  }
});

test("every hook runs the one command `git-kb hook codex`", () => {
  const commands = Object.values(hooks)
    .flat()
    .flatMap((group) => group.hooks);
  assert.ok(commands.length > 0);
  for (const hook of commands) {
    assert.equal(hook.type, "command");
    assert.equal(hook.command, "git-kb hook codex");
  }
});

test("the hooks that can deny a tool call are scoped to Bash", () => {
  for (const event of ["PreToolUse", "PermissionRequest", "PostToolUse"]) {
    for (const group of hooks[event] ?? []) assert.equal(group.matcher, "Bash", event);
  }
});

test("the package ships text only: no script, binary, symlink or executable bit", () => {
  const allowed = new Set([".json", ".md", ""]);
  for (const file of walk(pluginRoot)) {
    const stat = fs.lstatSync(file);
    assert.ok(stat.isFile(), `not a regular file: ${file}`);
    assert.ok(allowed.has(path.extname(file)), `unexpected file type: ${file}`);
    if (process.platform !== "win32") assert.equal(stat.mode & 0o111, 0, `executable: ${file}`);
  }
});

test("no file holds a credential, a private key or a personal path", () => {
  for (const file of walk(pluginRoot)) {
    const text = fs.readFileSync(file, "utf8");
    assert.doesNotMatch(
      text,
      /(ghp_[A-Za-z0-9]{20}|sk-[A-Za-z0-9]{20}|BEGIN [A-Z ]*PRIVATE KEY|\/Users\/[a-z]|\/home\/[a-z])/,
      file,
    );
  }
});
