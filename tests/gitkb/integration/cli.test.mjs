import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";

function sandbox(t) {
  const cwd = mkdtempSync(join(tmpdir(), "gitkb-"));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  const env = { PATH: process.env.PATH, HOME: cwd, USERPROFILE: cwd, TMPDIR: cwd };
  const probe = spawnSync("git-kb", ["--version"], { cwd, env, timeout: 15000 });
  if (probe.error?.code === "ENOENT") return t.skip("git-kb is not on PATH");
  assert.ifError(probe.error);

  return (command, args, input = "", expectFailure = false) => {
    const result = spawnSync(command, args, { cwd, env, input, encoding: "utf8", timeout: 15000 });
    assert.ifError(result.error);
    if (expectFailure) assert.ok(result.status > 0, result.stderr);
    else assert.equal(result.status, 0, result.stderr);
    return result;
  };
}

for (const event of ["PreToolUse", "PermissionRequest"]) {
  test(`${event} denies destructive Bash commands and passes ordinary commands silently`, (t) => {
    const run = sandbox(t);
    if (!run) return;
    function hook(command) {
      const input = JSON.stringify({ hook_event_name: event, tool_name: "Bash", tool_input: { command } });
      return run("git-kb", ["hook", "codex"], input).stdout;
    }

    for (const command of [
      "git push --force", "git push -f", "git reset --hard", "git clean -fd",
      "rm -rf /", "rm -rf .", 'rm -rf "$PWD"',
    ]) {
      const { hookSpecificOutput: output } = JSON.parse(hook(command) || "{}");
      assert.equal(output?.hookEventName, event, command);
      const pre = event === "PreToolUse";
      assert.equal(pre ? output.permissionDecision : output.decision.behavior, "deny", command);
      assert.match(pre ? output.permissionDecisionReason : output.decision.message, /\S/, command);
    }
    for (const command of ["git status", "git push", "ls", "rm file.txt"]) {
      assert.equal(hook(command), "", command);
    }
  });
}

test("MCP requires init and a fresh server can read a task created by the first", (t) => {
  const run = sandbox(t);
  if (!run) return;
  run("git", ["init", "-q"]);
  assert.match(run("git-kb", ["mcp"], "", true).stderr, /No gitkb knowledge base found/);
  run("git-kb", ["init"]);

  function session(name, args) {
    const messages = [
      { id: 1, method: "initialize", params: {
        protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "test", version: "1" },
      } },
      { method: "notifications/initialized" },
      { id: 2, method: "tools/list", params: {} },
      { id: 3, method: "tools/call", params: { name, arguments: args } },
    ];
    const input = messages.map(message => JSON.stringify({ jsonrpc: "2.0", ...message })).join("\n") + "\n";
    const { stdout } = run("git-kb", ["mcp"], input);
    const replies = stdout.trim().split("\n").map(line => JSON.parse(line));
    const result = id => replies.find(reply => reply.id === id)?.result;
    assert.ok(result(1)?.capabilities.tools);
    assert.ok(result(2)?.tools.some(tool => tool.name === name));
    assert.ok(result(3) && !result(3).isError, JSON.stringify(result(3)));
    return JSON.parse(result(3).content[0].text);
  }

  const slug = "tasks/smoke";
  const task = session("kb_create", { slug, type: "task", title: "Smoke task", content: "Across sessions" });
  assert.equal(task.created, true);
  const [saved] = session("kb_show", { slug }).documents;
  assert.equal(saved.id, task.id);
  assert.equal(saved.type, "task");
  assert.match(saved.content, /Across sessions/);
});
