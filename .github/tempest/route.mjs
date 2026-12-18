// Run from a reviewed revision only. Read GitHub metadata, never PR code.
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

const repo = 'openai/community-plugins';
const repoId = 1342175101;
const validSha = /^[0-9a-f]{40}$/;

// Tempest still has to approve eligible changes. Everyone else needs a human owner.
export function route(pr, basePolicy, ownerIds, read, event = {}) {
  if (canUseTempest(pr, basePolicy, ownerIds, read)) return 'tempest';

  const reviews = read('pulls/' + pr.number + '/reviews?per_page=100', true);
  return humanApproval(pr, reviews, ownerIds, event) ? 'human' : 'pending';
}

function canUseTempest(pr, basePolicy, ownerIds, read) {
  if (basePolicy.advisory) return false;
  if (pr.head.repo?.id !== repoId) return false;
  if (!isOwner(pr.user, ownerIds)) return false;
  if (!latestPusherIsOwner(pr.head, ownerIds, read)) return false;

  const files = read('pulls/' + pr.number + '/files?per_page=100');
  const headTree = read('git/trees/' + pr.head.sha + '?recursive=1');
  return permittedFiles(files, pr.changed_files, basePolicy, headTree);
}

// Only the base revision can define owners and eligible paths.
export function check(event, read = github) {
  const { number, base, head } = event.pull_request;
  requireEvidence(Number.isSafeInteger(number) && number > 0);
  requireEvidence(validSha.test(head.sha) && validSha.test(base.sha));

  function readCurrentPullRequest() {
    const pr = read('pulls/' + number);
    requireEvidence(
      pr.state === 'open' && pr.number === number &&
      pr.base.repo.id === repoId && pr.base.ref === 'main' &&
      pr.base.sha === base.sha && pr.head.sha === head.sha &&
      Number.isSafeInteger(pr.user?.id) &&
      read('git/ref/heads/main').object.sha === base.sha
    );
    return pr;
  }

  function readTrustedFile(name) {
    const file = read('contents/' + name + '?ref=' + base.sha);
    requireEvidence(file.type === 'file' && file.encoding === 'base64');
    return Buffer.from(file.content, 'base64').toString('utf8');
  }

  const pr = readCurrentPullRequest();
  const basePolicy = policy(
    readTrustedFile('OWNERS'),
    readTrustedFile('.github/CODEOWNERS'),
    read('git/trees/' + base.sha + '?recursive=1')
  );

  const ownerIds = verifiedOwnerIds(basePolicy.logins, read);
  const result = route(pr, basePolicy, ownerIds, read, event);

  // Reject a decision if the PR or main moved during the check.
  const latestPr = readCurrentPullRequest();
  requireEvidence(
    latestPr.user.id === pr.user.id && latestPr.head.ref === pr.head.ref &&
    latestPr.head.repo?.id === pr.head.repo?.id
  );
  return result;
}

function verifiedOwnerIds(logins, read) {
  const ownerIds = new Set();
  for (const login of logins) {
    const { user, permission } = read('collaborators/' + login + '/permission');
    if (user?.login?.toLowerCase() === login && user.type === 'User' &&
        Number.isSafeInteger(user.id) && ['write', 'admin', 'maintain'].includes(permission)) {
      ownerIds.add(user.id);
    }
  }
  return ownerIds;
}

function requireEvidence(condition) {
  if (!condition) throw new Error('Incomplete or inconsistent trusted GitHub evidence');
}

function rules(text) {
  return text.split(/\r?\n/)
    .map(line => line.trim())
    .filter(line => line && !line.startsWith('#'));
}

// Support one base owner group covering the whole repository. Never silently
// interpret a new ownership grammar, team, nested roster or per-path override.
export function policy(owners, native, tree) {
  requireEvidence(tree.truncated === false && Array.isArray(tree.tree));
  requireEvidence(!tree.tree.some(t => /\/OWNERS$/i.test(t.path)));
  const [block, roster, fallback, root, mode, ...paths] = rules(owners);
  requireEvidence(block === '[block(require-head-approval)]' && /^\/( @[a-z0-9-]+)+$/.test(roster));
  requireEvidence(fallback === '[tempest::evaluate-only]' && root === '/');
  const suffix = roster.slice(1);
  const [all, ...rest] = rules(native);
  requireEvidence(all === '*' + suffix);
  const logins = suffix.trim().split(' ').map(x => x.slice(1));
  const aligned = s => s.includes(' ') && s.slice(s.indexOf(' ')) === suffix;
  if (!mode) {
    // During bootstrap this check can only accept a human approval.
    requireEvidence(rest.every(aligned));
    return { logins, advisory: true };
  }
  const split = paths.indexOf('[tempest::evaluate-only]');
  requireEvidence(mode === '[tempest::active]' && split > 0);
  // Each active scope must have a matching exception in CODEOWNERS.
  const active = paths.slice(0, split);
  const supported = ['/README.md', '/plugins/', '/tests/', '/docs/'];
  requireEvidence(active.every((path, i) => path === rest[i] && supported.includes(path)));
  requireEvidence(rest.slice(split).every(aligned));
  const deny = paths.slice(split + 1);
  requireEvidence(deny.length && deny.every(p => /^\/[a-zA-Z0-9_.*\/-]+$/.test(p)));
  return { logins, active, deny,
    files: new Set(tree.tree.filter(t => t.mode === '100644').map(t => t.path)) };
}

// Use only positive exclusions with Git's own path matcher. No checkout,
// PR-controlled ignore files, or paths passed as shell arguments.
function protectedPath(paths, deny) {
  const cwd = mkdtempSync(join(tmpdir(), 'tempest-route-'));
  try {
    execFileSync('git', ['init', '--quiet', '--template='], { cwd });
    writeFileSync(join(cwd, '.gitignore'), deny.join('\n').toLowerCase() + '\n');
    const result = spawnSync('git', ['check-ignore', '--no-index', '--stdin', '-z'], {
      cwd, input: paths.join('\0').toLowerCase() + '\0',
    });
    requireEvidence(!result.error && [0, 1].includes(result.status));
    return result.status === 0;
  } finally {
    rmSync(cwd, { recursive: true, force: true });
  }
}

export function permittedFiles(files, count, base, headTree) {
  if (!count || files.length !== count) return false;
  if (new Set(files.map(file => file.filename)).size !== count) return false;
  if (headTree.truncated !== false) return false;

  const regular = new Set(headTree.tree.filter(t => t.mode === '100644').map(t => t.path));
  for (const { filename: path, status, previous_filename } of files) {
    // No deletions, renames, ambiguous paths or unexpected hidden directories.
    if (!['added', 'modified'].includes(status) || previous_filename) return false;
    if (typeof path !== 'string' || !/^[A-Za-z0-9_./-]+$/.test(path)) return false;
    if (path.split('/').some(part => !part || (part.startsWith('.') && part !== '.codex-plugin'))) return false;

    // Only an existing plugin's manifest can use the hidden-directory exception.
    if (path.includes('.codex-plugin') &&
        (status !== 'modified' || !/^plugins\/[a-z0-9-]+\/\.codex-plugin\/plugin\.json$/.test(path))) return false;

    const [dir, slug] = path.split('/');
    const scope = slug ? '/' + dir + '/' : '/' + dir;
    if (!base.active.includes(scope)) return false;
    if (!regular.has(path) || (status === 'modified' && !base.files.has(path))) return false;
    if (dir === 'plugins' && !base.files.has('plugins/' + slug + '/.codex-plugin/plugin.json')) return false;
  }
  // One protected file makes the whole PR ineligible for the Tempest route.
  return !protectedPath(files.map(f => f.filename), base.deny);
}

function isOwner(user, ids) {
  return user?.type === 'User' && Number.isSafeInteger(user.id) && ids.has(user.id);
}

// A rerun can be triggered by someone other than the latest pusher.
// Bind the newest activity to this branch and the exact PR head.
function latestPusherIsOwner(head, ids, read) {
  const ref = 'refs/heads/' + head.ref;
  let event;
  try {
    [event] = read('activity?per_page=1&direction=desc&ref=' + encodeURIComponent(ref));
  } catch {
    // Missing branch activity still permits independent human review.
    return false;
  }
  return event?.ref === ref && event.after === head.sha &&
    ['branch_creation', 'push', 'force_push'].includes(event.activity_type) &&
    isOwner(event.actor, ids);
}

function humanApproval(pr, reviews, ids, event) {
  // A dismissal can arrive before GitHub updates the list of reviews.
  if (event.action === 'dismissed') {
    const id = event.review?.id;
    if (!Number.isSafeInteger(id) || !reviews.some(r => r.id === id && r.state === 'DISMISSED')) {
      return false;
    }
  }

  const latest = new Map();
  for (const review of reviews) {
    if (!isOwner(review.user, ids) || review.user.id === pr.user.id ||
        ['COMMENTED', 'PENDING'].includes(review.state)) continue;
    latest.set(review.user.id, review);
  }
  return [...latest.values()].some(r => r.state === 'APPROVED' && r.commit_id === pr.head.sha);
}

function github(path, paginate = false) {
  const args = ['api', 'repos/' + repo + '/' + path];
  if (paginate) args.push('--paginate', '--slurp');
  const data = JSON.parse(execFileSync('gh', args, {
    stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 24 * 1024 * 1024, timeout: 45000,
  }));
  return paginate ? data.flat() : data;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    const event = JSON.parse(readFileSync(process.env.GITHUB_EVENT_PATH, 'utf8'));
    const result = check(event);
    console.log({
      tempest: 'The PR author and latest pusher are code owners. Tempest review is still required.',
      human: 'A non-author code owner approved this revision.',
      pending: 'External review required. A non-author code owner must approve this revision.',
    }[result]);
    if (result === 'pending') process.exitCode = 1;
  } catch {
    console.error('Unable to verify current review evidence. Merge remains blocked.');
    process.exitCode = 1;
  }
}
