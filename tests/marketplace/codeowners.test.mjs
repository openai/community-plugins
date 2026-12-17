import assert from "node:assert/strict";
import test from "node:test";
import { directSelfAddition, selfAddition } from "../../scripts/check-codeowners.mjs";

const primary = ".github/CODEOWNERS";
const root = "CODEOWNERS";
const docs = "docs/CODEOWNERS";
const before = { [primary]: "* @owner\n" };

test("matches the opener's exact login in any CODEOWNERS location, including dormant files", () => {
  for (const path of [primary, root, docs]) {
    const after = { ...before, [path]: "*\t@owner\t@New-User\r\n" };
    assert.equal(selfAddition("new-user", before, after), true, path);
  }
});

test("ignores comments, teams, similar names and other owners", () => {
  const after = {
    [primary]: "  # @new\n* @owner @new-user @renew @new/team @org/new @another # @new\n",
  };
  assert.equal(selfAddition("new", before, after), false);
});

test("new email owners cannot bypass the login check", () => {
  const email = { [primary]: "* @owner alias@example.com\n" };
  assert.throws(() => selfAddition("new", before, email), /email owner/);
  assert.equal(selfAddition("new", email, email), false);
});

test("patterns with escaped spaces are distinct", () => {
  const original = { [primary]: "/one\\ file @new\n" };
  const expanded = { [primary]: "/one\\ file @new\n/one\\ more @new\n" };
  assert.equal(selfAddition("new", original, expanded), true);
});

test("an existing owner can add another owner but cannot claim a new pattern", () => {
  const after = { [primary]: "* @owner @new\n" };
  assert.equal(selfAddition("owner", before, after), false);
  assert.equal(selfAddition("new", before, after), true);
  assert.equal(selfAddition("owner", before, { [primary]: "* @owner\n/.github/ @owner\n" }), true);
});

test("removing the last duplicate rule can reveal a self-assignment", () => {
  const overridden = { [primary]: "* @new\n* @owner\n" };
  const exposed = { [primary]: "* @new\n" };
  assert.equal(selfAddition("new", overridden, exposed), true);
  assert.equal(selfAddition("new", exposed, overridden), false);
});

test("deleting a higher-priority file can activate an unchanged fallback", () => {
  const all = { ...before, [root]: "* @second\n", [docs]: "* @third\n" };
  const fallback = { [root]: all[root], [docs]: all[docs] };
  assert.equal(selfAddition("second", all, fallback), true);
  assert.equal(selfAddition("third", all, fallback), false);
  assert.equal(selfAddition("third", fallback, { [docs]: all[docs] }), true);
});

test("moderation requires a new exact login on a new pattern for that user", () => {
  for (const path of [primary, root, docs]) {
    const after = { ...before, [path]: "*\t@owner @New-User\r\n" };
    assert.equal(directSelfAddition("new-user", before, after), true, path);
    assert.equal(directSelfAddition("owner", before, after), false, path);
  }
  const expanded = { [primary]: "* @owner\n/.github/ @OWNER # review ✓\n" };
  assert.equal(directSelfAddition("owner", before, expanded), true);
});

test("moderation skips moves, deletions and overridden assignments", () => {
  const fallback = { [docs]: "* @new\n" };
  const overridden = { [primary]: "* @new\n* @owner\n" };
  const exposed = { [primary]: "* @NEW\n" };
  assert.equal(directSelfAddition("new", fallback, exposed), false);
  assert.equal(directSelfAddition("new", { ...before, ...fallback }, fallback), false);
  assert.equal(directSelfAddition("new", overridden, exposed), false);
  assert.equal(directSelfAddition("new", before, overridden), false);
  assert.equal(directSelfAddition("new", before, { [primary]: "* @owner\n* @new\n" }), true);
});

test("moderation leaves indirect, ambiguous and malformed edits for review", () => {
  for (const rule of [
    "# * @new", "* @owner # @new", "* @new-user @renew", "* @new/team @org/new",
    "* new@example.com", "* @owner, @new", "* @- @new", "!/exclude @new", "[ab] @new",
    "/two words @new", "*\u00a0@new", "* @new\0", "* @new\r* @owner",
  ]) {
    assert.equal(directSelfAddition("new", before, { [primary]: rule }), false, rule);
  }
  assert.equal(directSelfAddition("org/new", before, { [root]: "* @org/new" }), false);
});
