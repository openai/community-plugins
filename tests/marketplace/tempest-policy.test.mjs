import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import test from "node:test";
import { check } from "../../.github/tempest/route.mjs";

const root = new URL("../../", import.meta.url);
const read = (name) => readFileSync(new URL(name, root), "utf8").replaceAll("\r\n", "\n");
const owners = read("OWNERS");
const native = read(".github/CODEOWNERS");
const logins = owners.match(/@[a-z0-9-]+/g).map(name => name.slice(1));
const repo = { id: 1342175101 };
const base = "b".repeat(40), head = "a".repeat(40);
const alice = { type: "User", id: 1 }, bob = { type: "User", id: 2 };
const outsider = { type: "User", id: 123 }, bot = { type: "Bot", id: 1 };
const approved = { id: 101, state: "APPROVED", commit_id: head, user: bob };
const filename = "plugins/example/src/local.js";
const regular = path => ({ path, mode: "100644" });

// Exercise the actual event handler. Only GitHub's responses are simulated.
function fixture(author = alice, pusher = alice) {
  const pr = {
    number: 1, state: "open", user: author, changed_files: 1,
    head: { repo, sha: head, ref: "topic" }, base: { repo, sha: base, ref: "main" },
  };
  const tree = [regular(filename), regular("plugins/example/.codex-plugin/plugin.json")];
  const d = {
    pr, owners, native, permission: "write", main: [base, base], reviews: [],
    baseTree: { truncated: false, tree }, headTree: { truncated: false, tree: structuredClone(tree) },
    files: [{ filename, status: "modified" }],
    history: [{ ref: "refs/heads/topic", actor: pusher, after: head, activity_type: "push" }],
    run: event => check({ action: "synchronize", pull_request: structuredClone(pr), ...event }, api),
  };
  function api(path, paginate) {
    if (path === "pulls/1") return pr;
    if (path === "git/ref/heads/main") return { object: { sha: d.main.shift() ?? base } };
    if (path === "git/trees/" + base + "?recursive=1") return d.baseTree;
    if (path === "git/trees/" + pr.head.sha + "?recursive=1") return d.headTree;
    if (path === "pulls/1/files?per_page=100") return d.files;
    if (path === "pulls/1/reviews?per_page=100") {
      assert.equal(paginate, true);
      return d.reviews;
    }
    if (path === "activity?per_page=1&direction=desc&ref=refs%2Fheads%2Ftopic") {
      if (!d.history) throw Error("Activity unavailable");
      return d.history;
    }
    if (path.startsWith("contents/")) {
      assert.ok(path.endsWith("?ref=" + base));
      const source = path.includes("CODEOWNERS") ? d.native : d.owners;
      return { type: "file", encoding: "base64", content: Buffer.from(source).toString("base64") };
    }
    if (path.startsWith("collaborators/")) {
      const login = path.split("/")[1];
      return { permission: d.permission, user: { type: "User", login, id: logins.indexOf(login) + 1 } };
    }
    assert.fail(path);
  }
  return d;
}

test("Tempest requires both the original author and the latest pusher to be owners", () => {
  for (const [author, pusher, expected] of [
    [alice, alice, "tempest"], [alice, bob, "tempest"],
    [alice, outsider, "pending"], [outsider, bob, "pending"], [outsider, outsider, "pending"],
    [bot, bob, "pending"], [alice, bot, "pending"],
  ]) {
    assert.equal(fixture(author, pusher).run(), expected);
  }
});

test("only a new owner push can restore eligibility on an owner PR", () => {
  const d = fixture(alice, outsider);
  assert.equal(d.run(), "pending");
  assert.equal(d.run({ sender: bob }), "pending");
  d.pr.head.sha = "c".repeat(40);
  d.history.unshift({ ...d.history[0], activity_type: "force_push", actor: bob, after: d.pr.head.sha });
  assert.equal(d.run(), "tempest");
  d.pr.user = outsider;
  assert.equal(d.run(), "pending");
});

test("branch creation must match the exact head", () => {
  const d = fixture();
  d.history[0].activity_type = "branch_creation";
  assert.equal(d.run(), "tempest");
  d.history[0].after = base;
  assert.equal(d.run(), "pending");
});

test("forks and incomplete evidence require independent human review", () => {
  for (const change of [
    d => d.pr.head.repo = { id: 99 }, d => d.pr.head.repo = null,
    d => d.history[0].actor = null, d => d.history[0].ref = "refs/heads/other",
    d => d.history[0].activity_type = "branch_deletion", d => d.history.pop(),
    d => d.history = null,
    d => d.pr.changed_files++, d => d.files[0].previous_filename = "OWNERS",
    d => d.headTree.tree[0].mode = "120000", d => d.headTree.truncated = true,
  ]) {
    const d = fixture();
    change(d);
    assert.equal(d.run(), "pending", String(change));
    d.reviews = [approved];
    assert.equal(d.run(), "human", String(change));
  }
});

test("one protected or ambiguous path blocks the whole owner exception", () => {
  for (const path of ["OWNERS", ".github/CODEOWNERS", "docs/maintainer-guide.md",
    "plugins/example/OWNERS", "plugins/example/Credentials/x", "docs/../README.md",
    "plugins/example/package.json", "tests/example/security/test_x.py", "plugins/example/skills/cloud-sync/x",
    "tests/marketplace/tempest-policy.test.mjs", "plugins/new/README.md"]) {
    const d = fixture();
    d.files.push({ filename: path, status: "added" });
    d.pr.changed_files++;
    d.headTree.tree.push(regular(path));
    assert.equal(d.run(), "pending", path);
  }
});

test("external review rejects self, app, stale and superseded approvals", () => {
  const d = fixture(alice, outsider);
  for (const reviews of [
    [{ ...approved, user: outsider }],
    [{ ...approved, user: alice }], [{ ...approved, user: bot }], [{ ...approved, commit_id: base }],
    [approved, { ...approved, state: "CHANGES_REQUESTED" }],
  ]) {
    d.reviews = reviews;
    assert.equal(d.run(), "pending");
  }
  d.reviews = [approved, { ...approved, state: "COMMENTED" }];
  assert.equal(d.run(), "human");
});

test("dismissal blocks even if the API still shows approval, and fresh approval restores it", () => {
  const d = fixture(alice, outsider);
  const dismissal = { action: "dismissed", review: { id: approved.id } };
  d.reviews = [approved];
  assert.equal(d.run({ action: "submitted" }), "human");
  assert.equal(d.run(dismissal), "pending");
  assert.equal(d.run({ action: "dismissed" }), "pending");
  d.reviews = [{ ...approved, state: "DISMISSED" }];
  assert.equal(d.run(dismissal), "pending");
  assert.equal(d.run(), "pending");
  d.reviews.push({ ...approved, id: 102 });
  assert.equal(d.run({ action: "submitted" }), "human");
  assert.equal(d.run(dismissal), "human");
});

test("require write access, current main and consistent ownership", () => {
  const d = fixture();
  d.permission = "read";
  assert.equal(d.run(), "pending");
  for (const change of [
    d => d.main = [head], d => d.main = [base, head],
    d => d.baseTree.tree.push(regular("docs/OWNERS")),
    d => d.native += "\n/tests/ @outsider", d => d.native = d.native.replace("/docs/", "/assets/"),
    d => { d.native = d.native.replace("/docs/", "/scripts/"); d.owners = d.owners.replace("/docs/", "/scripts/"); },
  ]) {
    const sample = fixture();
    change(sample);
    assert.throws(() => sample.run(), /GitHub evidence/);
  }
});

test("advisory bootstrap requires human review even for owners", () => {
  const d = fixture();
  d.owners = owners.split("[tempest::active]")[0];
  d.native = native.split("/README.md")[0];
  assert.equal(d.run(), "pending");
  d.reviews = [approved];
  assert.equal(d.run(), "human");
});

test("only the owner condition contains approval categories", () => {
  const guide = read("TEMPEST_REVIEW").replaceAll("\r\n", "\n");
  const blocks = [...guide.matchAll(/^> \*\*When:\*\* `([^`]+)`\n((?:>.*\n)+)/gm)];
  assert.deepEqual(blocks.map((match) => match[1]), ["not author_is_owner", "author_is_owner"]);
  const [external, owner] = blocks;
  assert.match(external[2], /Do not auto-approve/);
  assert.match(owner[2], /original PR author and the latest pusher against the base owner list/);
  assert.match(owner[2], /New plugins require human review/);
});

test("require native approvals, the pinned workflow and both app checks on main", () => {
  const policy = JSON.parse(read(".github/rulesets/tempest.json"));
  assert.equal(policy.enforcement, "active");
  assert.deepEqual(policy.bypass_actors, []);
  assert.deepEqual(policy.conditions.ref_name, { include: ["refs/heads/main"], exclude: [] });
  const review = policy.rules.find((rule) => rule.type === "pull_request").parameters;
  assert.ok(review.required_approving_review_count >= 1);
  assert.equal(review.require_code_owner_review, true);
  assert.equal(review.dismiss_stale_reviews_on_push, true);
  assert.equal(review.require_last_push_approval, true);

  assert.deepEqual(policy.conditions.repository_id.repository_ids, [repo.id]);
  const [workflow] = policy.rules.find(r => r.type === "workflows").parameters.workflows;
  assert.equal(workflow.repository_id, repo.id);
  assert.equal(workflow.path, ".github/workflows/tempest-route.yml");
  assert.match(workflow.sha, /^[a-f0-9]{40}$/);
  const status = policy.rules.find(r => r.type === "required_status_checks").parameters;
  assert.equal(status.strict_required_status_checks_policy, true);
  assert.deepEqual(status.required_status_checks, [
    { context: "codeownerous", integration_id: 3178515 },
    { context: "Tempest review state", integration_id: 15368 },
  ]);
});

test("recheck reviews with the same read-only pinned script", () => {
  const hash = execFileSync("git", ["hash-object", ".github/tempest/route.mjs"], {
    cwd: root, encoding: "utf8",
  }).trim();
  const yaml = read(".github/workflows/tempest-route.yml");
  assert.ok(yaml.includes("ROUTE_BLOB: " + hash));
  assert.ok(yaml.includes("    name: Tempest review state\n"));
  assert.match(yaml, /pull_request_review:\s+types: \[submitted, edited, dismissed\]/);
  assert.match(yaml, /pull_request:\s+branches: \[main\]/);
  assert.doesNotMatch(yaml, /: write|pull_request_target|actions\/checkout/);
});
