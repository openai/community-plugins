// Privileged default-branch job. Treat everything from a PR as data, including
// workflow names, diffs, commits and account names. Never use PR artifacts.
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { directSelfAddition, locations } from "./check-codeowners.mjs";

const repository = "openai/community-plugins";
const repoId = 1342175101;
const marketplaceId = 341459038;
const oid = value => typeof value === "string" && /^[a-f0-9]{40}$/.test(value);
const positive = value => Number.isSafeInteger(value) && value > 0;

function requireProof(ok) {
  if (!ok) throw new Error("Incomplete GitHub evidence");
}

async function github(path, method = "GET", body) {
  const response = await fetch(`https://api.github.com/repos/${repository}/${path}`, {
    method, redirect: "error", signal: AbortSignal.timeout(20_000),
    headers: { Authorization: `Bearer ${process.env.GH_TOKEN}`, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  requireProof(response.status === (method === "PUT" ? 204 : 200));
  if (response.status !== 204) return response.json();
}

async function* pages(api, path) {
  for (let page = 1; page <= 30; page++) {
    const rows = await api(`${path}${path.includes("?") ? "&" : "?"}per_page=100&page=${page}`);
    requireProof(Array.isArray(rows));
    yield* rows;
    if (rows.length < 100) return;
  }
  throw new Error("Unverified inventory beyond GitHub pagination limit");
}

async function owners(api, sha) {
  requireProof(oid(sha));
  const tree = await api(`git/trees/${sha}?recursive=1`);
  requireProof(tree.sha === sha && tree.truncated === false && Array.isArray(tree.tree));
  const files = {};
  for (const entry of tree.tree.filter(item => locations.includes(item.path))) {
    requireProof(entry.type === "blob" && ["100644", "100755"].includes(entry.mode) &&
      oid(entry.sha) && entry.size >= 0 && entry.size < 3 * 1024 * 1024);
    const blob = await api(`git/blobs/${entry.sha}`);
    requireProof(blob.sha === entry.sha && blob.encoding === "base64" && blob.size === entry.size);
    const bytes = Buffer.from(blob.content, "base64");
    const hash = createHash("sha1").update(`blob ${bytes.length}\0`).update(bytes).digest("hex");
    requireProof(hash === entry.sha && !bytes.includes(0));
    files[entry.path] = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  }
  return files;
}

function snapshot(pr) {
  requireProof(positive(pr.number) && positive(pr.id) && pr.base.repo.id === repoId &&
    positive(pr.head.repo.id) && positive(pr.user.id) && pr.user.login &&
    pr.base.ref && pr.head.ref && oid(pr.base.sha) && oid(pr.head.sha));
  return JSON.stringify([pr.number, pr.id, pr.user.id, pr.user.login, pr.base.ref, pr.base.sha,
    pr.head.repo.id, pr.head.ref, pr.head.sha]);
}

export async function moderate(api, listed) {
  const expected = snapshot(listed);
  const route = `pulls/${listed.number}`;
  // File listings are only a filter. Never decide from a partial patch.
  let candidate = false;
  for await (const file of pages(api, route + "/files")) {
    if (locations.includes(file.filename) && file.status !== "removed") {
      candidate = true;
      break;
    }
  }
  if (!candidate) return "clear";

  const pr = await api(route);
  const matches = (value, state, locked) => snapshot(value) === expected && value.state === state &&
    value.merged === false && value.merged_at === null && value.locked === locked;
  if (!matches(pr, "open", false) || pr.user.type !== "User") return "skipped";
  const base = pr.base.sha;
  const head = pr.head.sha;
  const diff = await api(`compare/${base}...${head}?per_page=1`);
  requireProof(diff.base_commit.sha === base && oid(diff.merge_base_commit.sha));
  const ancestor = diff.merge_base_commit.sha;
  const previous = await owners(api, ancestor);
  const target = ancestor === base ? previous : await owners(api, base);
  const proposed = await owners(api, head);
  // The same assignment must be absent from both the common ancestor and
  // the target. An old fork may retain an owner removed upstream.
  if (!directSelfAddition(pr.user.login, previous, proposed, target)) return "clear";

  // Neither REST mutation accepts a head SHA precondition. Check the revision
  // immediately before each write and never lock an independently closed PR.
  if (!matches(await api(route), "open", false)) return "skipped";
  const closed = await api(route, "PATCH", { state: "closed" });
  requireProof(matches(closed, "closed", false));
  requireProof(matches(await api(route), "closed", false));
  await api(`issues/${pr.number}/lock`, "PUT", {});
  requireProof(matches(await api(route), "closed", true));
  return "closed and locked";
}

export async function run(api, eventName, event) {
  requireProof(event.repository.id === repoId && event.repository.full_name === repository);
  const run = event.workflow_run;
  if (eventName === "workflow_run") {
    requireProof(run.event === "pull_request" && run.workflow_id === marketplaceId &&
      run.path === ".github/workflows/marketplace.yml" && run.repository.id === repoId &&
      positive(run.head_repository.id) && run.head_branch && oid(run.head_sha));
  } else {
    requireProof(eventName === "schedule");
  }

  // Fork runs can have an empty pull_requests array. Resolve the source via
  // GitHub and finish pagination before mutating the open inventory.
  const candidates = [];
  for await (const pr of pages(api, "pulls?state=open")) {
    if (!pr.head.repo || pr.locked || pr.state !== "open") continue;
    if (eventName === "schedule" || (pr.head.repo.id === run.head_repository.id &&
        pr.head.ref === run.head_branch && pr.head.sha === run.head_sha)) candidates.push(pr);
  }
  if (eventName === "workflow_run" && candidates.length > 1) throw new Error("Ambiguous PR");
  let failed = false;
  for (const pr of candidates) {
    requireProof(positive(pr.number));
    try {
      const result = await moderate(api, pr);
      if (result !== "clear") console.log(`PR #${pr.number}: ${result}`);
    } catch {
      failed = true;
      console.error(`::error::Check PR #${pr.number} manually. Could not verify ownership or complete moderation. Check both the open and lock states.`);
    }
  }
  requireProof(!failed);
}

if (import.meta.main) {
  try {
    await run(github, process.env.GITHUB_EVENT_NAME, JSON.parse(readFileSync(process.env.GITHUB_EVENT_PATH, "utf8")));
  } catch {
    console.error("::error::CODEOWNERS moderation incomplete. Review permissions, open PRs and job errors.");
    process.exitCode = 1;
  }
}
