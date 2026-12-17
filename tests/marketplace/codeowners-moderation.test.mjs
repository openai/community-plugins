import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import test from "node:test";
import { moderate, run } from "../../scripts/moderate-codeowners.mjs";

const repo = { id: 1342175101, full_name: "openai/community-plugins" };
const base = "a".repeat(40);
const head = "b".repeat(40);
const ancestor = "c".repeat(40);
const original = "* @maintainer\n";
const proposal = "* @maintainer @Contributor\n";

function fixture({ old = original, current = original, proposed = proposal } = {}) {
  const pr = {
    id: 17, number: 9, state: "open", merged: false, merged_at: null, locked: false,
    user: { type: "User", id: 7, login: "contributor" },
    base: { repo, ref: "main", sha: base },
    head: { repo: { id: 456 }, ref: "fix", sha: head },
  };
  const event = { repository: repo, workflow_run: {
    repository: repo, head_repository: pr.head.repo, head_branch: pr.head.ref, head_sha: head,
    workflow_id: 341459038, path: ".github/workflows/marketplace.yml", event: "pull_request",
    pull_requests: [], actor: { login: "someone-else" }, conclusion: "failure",
  } };
  const responses = new Map([
    ["pulls?state=open&per_page=100&page=1", [pr]],
    ["pulls/9/files?per_page=100&page=1", [{ filename: ".github/CODEOWNERS", status: "modified" }]],
    [`compare/${base}...${head}?per_page=1`, { base_commit: { sha: base }, merge_base_commit: { sha: ancestor } }],
  ]);
  for (const [commit, text] of [[ancestor, old], [base, current], [head, proposed]]) {
    const size = Buffer.byteLength(text);
    const sha = createHash("sha1").update(`blob ${size}\0${text}`).digest("hex");
    const entry = { sha, size, mode: "100644", type: "blob", path: ".github/CODEOWNERS" };
    responses.set(`git/trees/${commit}?recursive=1`, { sha: commit, truncated: false, tree: [entry] });
    responses.set(`git/blobs/${sha}`, { sha, size, encoding: "base64", content: Buffer.from(text).toString("base64") });
  }
  const writes = [];
  let live = structuredClone(pr);
  function api(path, method = "GET", body) {
    if (method === "GET") {
      if (path === "pulls/9") return structuredClone(live);
      assert.ok(responses.has(path), path);
      return structuredClone(responses.get(path));
    }
    writes.push([path, method, body]);
    if (method === "PATCH") {
      live.state = body.state;
      return structuredClone(live);
    }
    if (method === "PUT") live.locked = true;
  }
  return { api, pr, event, responses, writes };
}

const close = ["pulls/9", "PATCH", { state: "closed" }];
const lock = ["issues/9/lock", "PUT", {}];

test("fork with no PR linkage is resolved by repo, ref and SHA, closed once and locked without a label", async () => {
  const f = fixture();
  await run(f.api, "workflow_run", f.event);
  await run(f.api, "workflow_run", f.event);
  assert.deepEqual(f.writes, [close, lock]);
});

test("the scheduled sweep covers missing workflow events and paginates file listings", async () => {
  const f = fixture();
  const key = "pulls/9/files?per_page=100&page=";
  f.responses.set(key + "2", f.responses.get(key + "1"));
  f.responses.set(key + "1", Array(100).fill({ filename: "other" }));
  await run(f.api, "schedule", { repository: repo });
  assert.deepEqual(f.writes, [close, lock]);
});

test("wrong workflow, repo, ref, head or ambiguous PR cannot target a conversation", async () => {
  for (const change of [{ event: "push" }, { workflow_id: 8 }, { path: "other" }, { repository: { id: 7 } }]) {
    const f = fixture();
    Object.assign(f.event.workflow_run, change);
    await assert.rejects(run(f.api, "workflow_run", f.event));
    assert.deepEqual(f.writes, []);
  }
  for (const change of [{ head_sha: base }, { head_branch: "other" }, { head_repository: { id: 20 } }]) {
    const f = fixture();
    Object.assign(f.event.workflow_run, change);
    await run(f.api, "workflow_run", f.event);
    assert.deepEqual(f.writes, []);
  }
  const f = fixture();
  f.responses.values().next().value.push({ ...f.pr, number: 10 });
  await assert.rejects(run(f.api, "workflow_run", f.event));
  assert.deepEqual(f.writes, []);
});

test("unrelated check failures, previous or upstream assignments and aliases never trigger writes", async () => {
  for (const options of [{ old: proposal }, { current: proposal }, { proposed: "* @someone-else" },
    { old: "/a @contributor", current: "/b @contributor", proposed: "/a @contributor\n/b @contributor" },
    { proposed: "* contributor@example.com" }, { proposed: "* @maintainer # @contributor" }]) {
    const f = fixture(options);
    await run(f.api, "workflow_run", f.event);
    assert.deepEqual(f.writes, []);
  }
});

test("truncated trees, symlinks and corrupt API data cannot authorize writes", async () => {
  for (const change of [t => { t.truncated = true; }, t => { t.tree[0].mode = "120000"; },
    t => { t.sha = base; }, (t, f) => { f.responses.get("git/blobs/" + t.tree[0].sha).content = "AA=="; }]) {
    const f = fixture();
    change(f.responses.get(`git/trees/${head}?recursive=1`), f);
    await assert.rejects(moderate(f.api, f.pr));
    assert.deepEqual(f.writes, []);
  }
});

test("freshness checks stop immediately if the PR changes before close or lock", async () => {
  for (const when of [1, 2, 3]) {
    for (const change of [p => { p.head.sha = base; }, p => { p.base.ref = "other"; },
      p => { p.user.id++; }, p => { p.merged = true; }, p => { p.state = when === 3 ? "open" : "closed"; }]) {
      const f = fixture();
      let reads = 0;
      const api = (path, method, body) => {
        const value = f.api(path, method, body);
        if (path === "pulls/9" && !method && ++reads === when) change(value);
        return value;
      };
      if (when === 3) await assert.rejects(moderate(api, f.pr));
      else assert.equal(await moderate(api, f.pr), "skipped");
      assert.deepEqual(f.writes, when === 3 ? [close] : []);
    }
  }
});

test("a rejected close or an unconfirmed lock cannot be reported as success", async () => {
  for (const blocked of ["PATCH", "PUT"]) {
    const f = fixture();
    const api = (path, method, body) => {
      if (method === blocked) return null;
      return f.api(path, method, body);
    };
    await assert.rejects(moderate(api, f.pr));
    assert.deepEqual(f.writes, blocked === "PATCH" ? [] : [close]);
  }
});
