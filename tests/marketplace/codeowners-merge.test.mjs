import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";

const guard = readFileSync(new URL("../../scripts/check-codeowners.mjs", import.meta.url));
const workflow = readFileSync(new URL("../../.github/workflows/marketplace.yml", import.meta.url), "utf8")
  .replaceAll("\r\n", "\n");
const step = workflow.split("name: Check for CODEOWNERS self-assignment\n")[1]
  .split("run: |\n")[1].split("\n      - ")[0].replace(/^          /gm, "");

// The required catalog job runs Bash on Ubuntu. Reproduce its two-parent
// checkout with the parent commits marked shallow, without fetching any PR.
test("catalog step applies the base policy to the PR merge tree", { skip: process.platform === "win32" }, t => {
  const cwd = mkdtempSync(join(tmpdir(), "ownership test "));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  const env = {
    PATH: process.env.PATH, HOME: cwd, GIT_CONFIG_NOSYSTEM: "1",
    RUNNER_TEMP: cwd, GIT_AUTHOR_NAME: "Test", GIT_COMMITTER_NAME: "Test",
    GIT_AUTHOR_EMAIL: "test@example.com", GIT_COMMITTER_EMAIL: "test@example.com",
  };
  const git = (args, input) => execFileSync("git", args, { cwd, env, input, encoding: "utf8" }).trim();
  git(["init", "--quiet", "--template="]);
  const blob = data => git(["hash-object", "-w", "--stdin"], data);
  const commit = (owners, script, parents = [], mode = "100644") => {
    git(["read-tree", "--empty"]);
    git(["update-index", "--add", "--cacheinfo", mode, blob(owners), ".github/CODEOWNERS"]);
    if (script) git(["update-index", "--add", "--cacheinfo", "100644", blob(script), "scripts/check-codeowners.mjs"]);
    return git(["commit-tree", git(["write-tree"]), ...parents.flatMap(sha => ["-p", sha])], "test\n");
  };
  const run = ({ owners = "* @owner @new\n", author = "New", policy = guard, mode, stale = false } = {}) => {
    const base = commit("* @owner\n", policy);
    const replacement = "process.exit(0);";
    const head = commit(owners, replacement, [base], mode);
    const merge = commit(owners, replacement, [base, head], mode);
    git(["update-ref", "HEAD", merge]);
    writeFileSync(join(cwd, ".git", "shallow"), [base, head, ""].join("\n"));
    const result = spawnSync("bash", ["-c", step], {
      cwd, encoding: "utf8", env: { ...env, GITHUB_SHA: stale ? head : merge, PR_AUTHOR: author },
    });
    assert.ifError(result.error);
    return { status: result.status, log: result.stdout + result.stderr };
  };
  const blocked = run();
  assert.equal(blocked.status, 1, blocked.log);
  assert.match(blocked.log, /adds its opener/);
  assert.equal(run({ author: "owner" }).status, 0);
  assert.equal(run({ owners: "* @owner\n", author: "" }).status, 0);
  assert.equal(run({ author: "" }).status, 1);
  assert.equal(run({ stale: true }).status, 1);
  assert.equal(run({ policy: null }).status, 1);
  assert.equal(run({ policy: null, owners: "* @owner\n" }).status, 0);
  const symlink = run({ mode: "120000", owners: "::warning::untrusted" });
  assert.equal(symlink.status, 1);
  assert.doesNotMatch(symlink.log, /untrusted/);
});
