import { execFileSync } from "node:child_process";

// GitHub checks these locations in order. Also inspect inactive fallback files.
export const locations = Object.freeze([".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"]);

const username = value => typeof value === "string" && value.length <= 39 && /^[a-z0-9](?:-?[a-z0-9])*$/i.test(value);
const handle = owner => owner.startsWith("@") && (username(owner.slice(1)) ||
  /^@[a-z0-9](?:-?[a-z0-9])*\/[a-z0-9][a-z0-9_.-]*$/i.test(owner));

function assignments(login, text = "", strict = false) {
  if (strict && (typeof text !== "string" || /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]|\r(?!\n)/.test(text))) return null;
  const mentioned = new Set();
  const emails = new Set();
  const lastRule = new Map();
  for (const line of text.split(/\r?\n/)) {
    const uncommented = line.replace(/(?:^|\s)#.*$/, "");
    if (strict && /[^\t\x20-\x7e]/.test(uncommented)) return null;
    const rule = uncommented.trim();
    if (!rule) continue;
    const [pattern, ...owners] = rule.split(/(?<!\\)\s+/);
    // Automated moderation only handles unambiguous paths and GitHub handles.
    if (strict && (!/^(?:[a-zA-Z0-9_./*?-]|\\ )+$/.test(pattern) || !owners.every(handle))) return null;
    for (const owner of owners) {
      if (owner.indexOf("@") > 0) emails.add(pattern + "\0" + owner.toLowerCase());
    }
    const assigned = owners.some(owner => owner.toLowerCase() === "@" + login.toLowerCase());
    if (assigned) mentioned.add(pattern);
    lastRule.set(pattern, assigned);
  }
  // A later rule for the same pattern can override an earlier assignment.
  const effective = new Set([...lastRule].filter(([, assigned]) => assigned).map(([pattern]) => pattern));
  return { mentioned, effective, emails };
}

function expands(before, after) {
  return [...after].some(pattern => !before.has(pattern));
}

export function directSelfAddition(login, before, after, target = before) {
  if (!username(login)) return false;
  const previous = new Set();
  const next = new Set();
  for (const path of locations) {
    const old = assignments(login, before[path], true);
    const upstream = target === before ? old : assignments(login, target[path], true);
    const current = assignments(login, after[path], true);
    if (!old || !upstream || !current) return false;
    // Ignore moves between files and old assignments uncovered by a deletion.
    for (const pattern of old.mentioned) previous.add(pattern);
    for (const pattern of upstream.mentioned) previous.add(pattern);
    for (const pattern of current.effective) next.add(pattern);
  }
  return expands(previous, next);
}

export function selfAddition(login, before, after) {
  function added(old, next) {
    // A linked email can assign ownership without exposing the login in Git.
    if (expands(old.emails, next.emails)) throw new Error("Unverifiable email owner");
    return expands(old.mentioned, next.mentioned) || expands(old.effective, next.effective);
  }
  for (const path of locations) {
    if (added(assignments(login, before[path]), assignments(login, after[path]))) return true;
  }
  const active = files => assignments(login, files[locations.find(path => Object.hasOwn(files, path))]);
  return added(active(before), active(after));
}

function git(...args) {
  return execFileSync("git", args, { maxBuffer: 4 * 1024 * 1024, stdio: ["ignore", "pipe", "pipe"] });
}

function ownerFiles(revision) {
  const result = {};
  const entries = git("ls-tree", "-z", revision, "--", ...locations).toString().split("\0");
  for (const entry of entries.filter(Boolean)) {
    const [metadata, path] = entry.split("\t");
    const [mode, type, oid] = metadata.split(" ");
    if (!locations.includes(path) || !["100644", "100755"].includes(mode) || type !== "blob") {
      throw new Error("Unsupported ownership file");
    }
    // Read the Git object directly. Never follow a symlink or evaluate file contents.
    const bytes = git("cat-file", "blob", oid);
    if (bytes.length >= 3 * 1024 * 1024 || bytes.includes(0)) throw new Error("Invalid ownership file");
    result[path] = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  }
  return result;
}

export function checkMerge(login, expectedSha) {
  // GitHub's PR merge commit has the target as its first parent. Compare
  // the complete trees, independent of patch truncation and rename detection.
  const [sha, base, head, extra] = git("rev-list", "--parents", "-n", "1", "HEAD").toString().trim().split(" ");
  if (!base || !head || extra || sha !== expectedSha) throw new Error("Missing PR merge revision");
  const before = ownerFiles(base);
  const after = ownerFiles(sha);
  if (locations.every(path => before[path] === after[path])) return false;
  if (!login) throw new Error("Missing PR opener");
  return selfAddition(login, before, after);
}

if (import.meta.main === undefined) throw new Error("Use the repository's supported Node.js version.");
if (import.meta.main) {
  try {
    if (checkMerge(process.env.PR_AUTHOR, process.env.GITHUB_SHA)) {
      console.error("::error::This pull request adds its opener to CODEOWNERS. Remove the self-assignment and ask another maintainer to propose the ownership change separately.");
      process.exitCode = 1;
    } else {
      console.log("No new direct CODEOWNERS assignment to the PR opener.");
    }
  } catch (error) {
    console.error(error.message === "Unverifiable email owner"
      ? "::error::Use a GitHub login for new CODEOWNERS assignments so maintainers can verify the account."
      : "::error::Could not verify CODEOWNERS. Check the PR merge revision, author and ownership files.");
    process.exitCode = 1;
  }
}
