import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import test from "node:test";

const root = new URL("../../", import.meta.url);
const read = (name) => readFileSync(new URL(name, root), "utf8");
const rules = (name) => read(name).split(/\r?\n/).map((s) => s.trim())
  .filter((s) => s && !s.startsWith("#"));

// Guard the advisory rollout. Host-side enforcement needs separate staging tests.
test("every path retains human review with the same owners in both policies", () => {
  const [block, roster, ...automation] = rules("OWNERS");
  assert.equal(block, "[block(require-head-approval)]");
  assert.match(roster, /^\/( @[a-z0-9-]+)+$/i);
  assert.deepEqual(automation, ["[tempest::evaluate-only]", "/"]);

  const owners = roster.split(" ").slice(1);
  const native = rules(".github/CODEOWNERS");
  assert.equal(native[0], ["*", ...owners].join(" "));
  for (const rule of native) {
    assert.deepEqual(rule.split(/\s+/).slice(1), owners, rule);
  }
  const nested = execFileSync("git", ["ls-files", "--", "*/OWNERS"], {
    cwd: root, encoding: "utf8",
  });
  assert.equal(nested, "", "nested policies can override the root review mode");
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

test("the proposed main ruleset requires human review even if Tempest passes", () => {
  const policy = JSON.parse(read(".github/rulesets/tempest.json"));
  assert.equal(policy.enforcement, "active");
  assert.deepEqual(policy.bypass_actors, []);
  assert.deepEqual(policy.conditions.ref_name, { include: ["refs/heads/main"], exclude: [] });
  const review = policy.rules.find((rule) => rule.type === "pull_request").parameters;
  assert.ok(review.required_approving_review_count >= 1);
  assert.equal(review.require_code_owner_review, true);
  assert.equal(review.dismiss_stale_reviews_on_push, true);
  assert.equal(review.require_last_push_approval, true);
});
