import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { execFileSync } from "node:child_process";
import { fileURLToPath, pathToFileURL } from "node:url";

const repoRoot = fileURLToPath(new URL("../..", import.meta.url));
const pluginRoot = path.join(repoRoot, "plugins", "worktree-overview");
const repositoryModule = pathToFileURL(path.join(pluginRoot, "repository.mjs"));

function walk(root) {
  return fs.readdirSync(root, { withFileTypes: true }).flatMap((entry) => {
    const file = path.join(root, entry.name);
    const stat = fs.lstatSync(file);
    assert.equal(stat.isSymbolicLink(), false, `Unexpected symlink: ${file}`);
    return stat.isDirectory() ? walk(file) : [file];
  });
}

function resolveResource(root, from, target) {
  assert.equal(path.isAbsolute(target), false, `Absolute package reference: ${target}`);
  const resolved = path.resolve(from, target);
  const relative = path.relative(root, resolved);
  assert.ok(
    relative !== ".." && !relative.startsWith(`..${path.sep}`) && !path.isAbsolute(relative),
    `Reference escapes package: ${target}`,
  );
  assert.ok(fs.existsSync(resolved), `Missing package reference: ${target}`);
  return resolved;
}

function git(cwd, args) {
  return execFileSync("git", ["-C", cwd, ...args], {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
    env: { ...process.env, GIT_TERMINAL_PROMPT: "0" },
  });
}

function createRepository(t) {
  const temporaryRoot = fs.mkdtempSync(path.join(os.tmpdir(), "worktree-overview-test-"));
  t.after(() => fs.rmSync(temporaryRoot, { recursive: true, force: true }));
  const root = path.join(temporaryRoot, "repo with spaces");
  fs.mkdirSync(root);
  git(temporaryRoot, ["init", "-b", "main", root]);
  git(root, ["config", "user.name", "Worktree Overview Test"]);
  git(root, ["config", "user.email", "worktree-overview-test@example.invalid"]);
  fs.writeFileSync(path.join(root, "README.md"), "temporary fixture\n");
  git(root, ["add", "README.md"]);
  git(root, ["commit", "-m", "fixture"]);
  return { temporaryRoot: fs.realpathSync(temporaryRoot), root: fs.realpathSync(root) };
}

function addWorktree(root, temporaryRoot, branch) {
  const target = path.join(temporaryRoot, `${branch} worktree`);
  git(root, ["worktree", "add", "-b", branch, target]);
  return fs.realpathSync(target);
}

test("manifest and catalog describe a self-contained, local Codex plugin", () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(pluginRoot, ".codex-plugin/plugin.json"), "utf8"));
  const catalog = JSON.parse(fs.readFileSync(path.join(repoRoot, ".agents/plugins/marketplace.json"), "utf8"));
  const entry = catalog.plugins.find(({ name }) => name === "worktree-overview");
  assert.ok(entry, "Plugin must be discoverable in the marketplace");
  assert.equal(manifest.name, entry.name);
  assert.equal(manifest.license, "MIT");
  assert.equal(manifest.repository, "https://github.com/jinhefeng/codex-worktree-overview");
  assert.ok(manifest.author?.name);
  assert.deepEqual(entry.source, { source: "local", path: "./plugins/worktree-overview" });
  assert.deepEqual(entry.policy, { installation: "AVAILABLE", authentication: "ON_USE" });
  assert.deepEqual(manifest.interface.capabilities, ["Interactive", "Read", "Write"]);
  assert.equal(manifest.interface.defaultPrompt.length, 1);

  const mcpPath = resolveResource(pluginRoot, pluginRoot, manifest.mcpServers);
  const mcp = JSON.parse(fs.readFileSync(mcpPath, "utf8"));
  const server = mcp.mcpServers?.["worktree-overview"];
  assert.ok(server, "Expected the local stdio MCP server");
  assert.equal(server.command, "/bin/zsh");
  assert.deepEqual(server.args, ["./launch.sh"]);
  assert.equal(server.cwd, ".");
  assert.deepEqual(server.env_vars, ["CODEX_HOME"]);

  for (const key of ["logo", "composerIcon"]) {
    resolveResource(pluginRoot, pluginRoot, manifest.interface[key]);
  }
  assert.match(fs.readFileSync(path.join(pluginRoot, "LICENSE"), "utf8"), /MIT License/);
});

test("package files and Markdown links are self-contained", () => {
  const files = walk(pluginRoot);
  assert.ok(files.some((file) => file.endsWith("/README.md")));
  assert.ok(files.some((file) => file.endsWith("/THIRD_PARTY_NOTICES.txt")));
  for (const file of files.filter((candidate) => candidate.endsWith(".md"))) {
    const source = fs.readFileSync(file, "utf8");
    for (const [, raw] of source.matchAll(/\]\(([^\s)]+)(?:\s+"[^"]*")?\)/g)) {
      const target = raw.replace(/^<|>$/g, "");
      if (target.startsWith("#") || /^https:\/\//.test(target)) continue;
      assert.doesNotMatch(target, /^[a-z][a-z\d+.-]*:/i, `Unsupported URI in ${file}`);
      resolveResource(pluginRoot, path.dirname(file), decodeURIComponent(target.split(/[?#]/)[0]));
    }
  }
});

test("package contains no obvious credentials, private paths, or undeclared dependencies", () => {
  const forbidden = [
    /\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}/,
    /\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})/,
    /-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/,
    /https?:\/\/[^\s/]*(?:openai\.(?:enterprise\.)?slack\.com|openai-corpws\.slack\.com|apps\.openai\.org)\b/,
    /(?:\/Users\/[A-Za-z0-9._-]+|\/home\/[A-Za-z0-9._-]+)/,
  ];
  const files = walk(pluginRoot);
  for (const file of files) {
    const relative = path.relative(pluginRoot, file).split(path.sep).join("/");
    assert.doesNotMatch(relative, /(?:^|\/)(?:node_modules|tests|coverage)(?:\/|$)/);
    assert.doesNotMatch(relative, /(?:^|\/)(?:package(?:-lock)?\.json|\.env(?:\..*)?)$/);
    const source = fs.readFileSync(file);
    if (/\.(?:mjs|js|cjs|py|sh)$/.test(relative)) {
      for (const pattern of forbidden) {
        assert.doesNotMatch(source.toString("utf8"), pattern, `Potential private content in ${relative}`);
      }
    }
  }
  const mcp = JSON.parse(fs.readFileSync(path.join(pluginRoot, ".mcp.json"), "utf8"));
  const server = mcp.mcpServers["worktree-overview"];
  assert.equal(Object.hasOwn(server, "url"), false, "Plugin must not connect to an external MCP endpoint");
  assert.equal(fs.existsSync(path.join(pluginRoot, "package.json")), false, "Plugin bundles no npm dependencies");
  const repository = fs.readFileSync(path.join(pluginRoot, "repository.mjs"), "utf8");
  assert.match(repository, /promisify\(execFile\)/, "Git commands must use argument arrays without a shell");
  assert.doesNotMatch(repository, /shell\s*:\s*true/);
  assert.match(repository, /\['worktree', 'remove', '--', realTarget\]/, "Worktree path must follow the option terminator");
});

test("destructive cleanup is annotated and routed only through the plugin UI", async () => {
  const child = spawn(process.execPath, [path.join(pluginRoot, "server.mjs")], {
    cwd: pluginRoot,
    stdio: ["pipe", "pipe", "pipe"],
    env: { ...process.env, CODEX_HOME: os.tmpdir() },
  });
  const lines = createInterface({ input: child.stdout });
  const pending = new Map();
  lines.on("line", (line) => {
    try {
      const reply = JSON.parse(line);
      pending.get(reply.id)?.(reply);
      pending.delete(reply.id);
    } catch {
      // Ignore non-JSON output; MCP responses remain line-delimited JSON.
    }
  });
  const request = (id, method, params = {}) => new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(`Timed out waiting for ${method}`)), 3000);
    pending.set(id, (reply) => {
      clearTimeout(timer);
      resolve(reply);
    });
    child.stdin.write(JSON.stringify({ jsonrpc: "2.0", id, method, params }) + "\n");
  });
  try {
    const initialized = await request(1, "initialize", {
      protocolVersion: "2025-11-25",
      capabilities: {},
      clientInfo: { name: "worktree-overview-test", version: "1.0.0" },
    });
    assert.equal(initialized.result.serverInfo.name, "worktree-overview");
    const listed = await request(2, "tools/list");
    const remove = listed.result.tools.find(({ name }) => name === "remove_worktree");
    assert.ok(remove);
    assert.equal(remove.annotations.destructiveHint, true);
    assert.equal(remove.annotations.readOnlyHint, false);
    assert.deepEqual(remove._meta.ui.visibility, ["app"]);
    assert.deepEqual(Object.keys(remove.inputSchema.properties), ["path"]);
    assert.deepEqual(remove.inputSchema.required, ["path"]);
    assert.equal(remove.inputSchema.additionalProperties, false);
    assert.match(remove.description, /explicit confirmation/i);
    const panel = fs.readFileSync(path.join(pluginRoot, "ui/app.js"), "utf8");
    assert.match(panel, /function confirmWorktreeCleanup/);
    assert.match(panel, /data-cleanup-confirm/);
  } finally {
    child.kill();
    lines.close();
  }
});

test("cleanup refuses the primary, current, locked, and dirty worktrees", async (t) => {
  const { removeWorktree } = await import(repositoryModule);
  const { temporaryRoot, root } = createRepository(t);
  const active = addWorktree(root, temporaryRoot, "active");
  const locked = addWorktree(root, temporaryRoot, "locked");
  const dirty = addWorktree(root, temporaryRoot, "dirty");
  const unrelated = path.join(temporaryRoot, "unrelated directory");
  fs.mkdirSync(unrelated);
  fs.writeFileSync(path.join(dirty, "uncommitted.txt"), "keep me\n");
  git(root, ["worktree", "lock", locked]);

  await assert.rejects(removeWorktree(root), /不能清理主工作区/);
  await assert.rejects(removeWorktree(active, active), /当前聊天正在使用此工作区/);
  await assert.rejects(removeWorktree(locked), /工作区已锁定/);
  await assert.rejects(removeWorktree(dirty), /包含未提交改动/);
  await assert.rejects(removeWorktree(unrelated), /无法读取为 Git 工作区/);
  const childDirectory = path.join(active, "not a worktree root");
  fs.mkdirSync(childDirectory);
  await assert.rejects(removeWorktree(childDirectory), /请选择 Git 已登记的工作区根目录/);
  assert.equal(fs.existsSync(root), true);
  assert.equal(fs.existsSync(dirty), true);
});

test("cleanup refuses a parent worktree that contains the active nested repository", async (t) => {
  const { removeWorktree } = await import(repositoryModule);
  const { temporaryRoot, root } = createRepository(t);
  const parent = addWorktree(root, temporaryRoot, "parent");
  const nested = path.join(parent, "ignored nested repository");
  fs.appendFileSync(path.join(root, ".git", "info", "exclude"), "\n/ignored nested repository/\n");
  fs.mkdirSync(nested);
  git(temporaryRoot, ["init", "-b", "main", nested]);
  git(nested, ["config", "user.name", "Nested Worktree Test"]);
  git(nested, ["config", "user.email", "nested-worktree-test@example.invalid"]);
  fs.writeFileSync(path.join(nested, "README.md"), "nested active repository\n");
  git(nested, ["add", "README.md"]);
  git(nested, ["commit", "-m", "nested fixture"]);

  await assert.rejects(removeWorktree(parent, nested), /包含当前聊天工作区/);
  assert.equal(fs.existsSync(parent), true);
  assert.equal(fs.existsSync(nested), true);
  assert.equal(git(parent, ["status", "--porcelain"]).trim(), "");
});

test("cleanup refuses detached worktrees that may hold unreferenced commits", async (t) => {
  const { removeWorktree } = await import(repositoryModule);
  const { temporaryRoot, root } = createRepository(t);
  const detached = path.join(temporaryRoot, "detached worktree");
  git(root, ["worktree", "add", "--detach", detached]);
  fs.writeFileSync(path.join(detached, "detached-only.txt"), "keep this commit reachable\n");
  git(detached, ["add", "detached-only.txt"]);
  git(detached, ["commit", "-m", "detached-only commit"]);
  const head = git(detached, ["rev-parse", "HEAD"]).trim();

  await assert.rejects(removeWorktree(detached), /游离 HEAD 工作区不能直接清理/);
  assert.equal(fs.existsSync(detached), true);
  assert.equal(git(detached, ["rev-parse", "HEAD"]).trim(), head);
  assert.equal(git(root, ["cat-file", "-e", `${head}^{commit}`]).trim(), "");
});

test("cleanup removes only the selected clean worktree and preserves its branch", async (t) => {
  const { removeWorktree } = await import(repositoryModule);
  const { temporaryRoot, root } = createRepository(t);
  const clean = addWorktree(root, temporaryRoot, "clean-feature");
  const result = await removeWorktree(clean);
  assert.equal(result.removedPath, clean);
  assert.equal(result.branch, "clean-feature");
  assert.equal(result.branchPreserved, true);
  assert.equal(fs.existsSync(clean), false);
  assert.match(git(root, ["branch", "--list", "clean-feature"]), /clean-feature/);
});

test("MCP cleanup selects the confirmed target across repositories with same-named worktrees", (t) => {
  const target = createRepository(t);
  const current = createRepository(t);
  const targetWorktree = addWorktree(target.root, target.temporaryRoot, "integration");
  const currentWorktree = addWorktree(current.root, current.temporaryRoot, "integration");

  function requestRemoval(worktreePath) {
    const output = execFileSync(process.execPath, [path.join(pluginRoot, "server.mjs")], {
      cwd: pluginRoot,
      input: JSON.stringify({
        jsonrpc: "2.0",
        id: 1,
        method: "tools/call",
        params: {
          name: "remove_worktree",
          arguments: { path: worktreePath },
          _meta: { cwd: currentWorktree },
        },
      }) + "\n",
      encoding: "utf8",
      timeout: 20_000,
    });
    const response = JSON.parse(output);
    assert.equal(response.error, undefined);
    return response.result;
  }

  const blocked = requestRemoval(currentWorktree);
  assert.equal(blocked.isError, true);
  assert.match(blocked.content[0].text, /当前聊天正在使用此工作区/);
  assert.deepEqual(requestRemoval(targetWorktree).structuredContent, {
    removedPath: targetWorktree,
    branch: "integration",
    branchPreserved: true,
  });
  assert.equal(fs.existsSync(targetWorktree), false);
  assert.ok(fs.existsSync(currentWorktree));
  assert.ok(fs.existsSync(target.root));
  assert.ok(!git(target.root, ["worktree", "list", "--porcelain"]).includes(targetWorktree));
  assert.ok(git(current.root, ["worktree", "list", "--porcelain"]).includes(currentWorktree));
  assert.match(git(target.root, ["branch", "--list", "integration"]), /integration/);
});
