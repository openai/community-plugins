import { execFile } from 'node:child_process';
import { realpath } from 'node:fs/promises';
import { homedir } from 'node:os';
import { basename, isAbsolute, relative, resolve, sep } from 'node:path';
import { promisify } from 'node:util';

const run = promisify(execFile);
const logLimit = 120;
const mainReflogLimit = 80;
const headReflogLimit = 240;
const historyFormat = '%H%x00%P%x00%h%x00%at%x00%an%x00%s';
const gitEnv = Object.fromEntries(Object.entries(process.env).filter(([key]) => !key.startsWith('GIT_')));
Object.assign(gitEnv, { GIT_OPTIONAL_LOCKS: '0', GIT_TERMINAL_PROMPT: '0', GIT_NO_LAZY_FETCH: '1' });

export async function git(directory, args, timeout = 12_000) {
  const { stdout } = await run('git', [
    '-C', directory, '--no-pager', '-c', 'core.fsmonitor=false',
    '-c', 'core.untrackedCache=false', ...args
  ], { env: gitEnv, maxBuffer: 12 * 1024 * 1024, timeout });
  return stdout;
}

async function optionalGit(directory, args) {
  try {
    return await git(directory, args);
  } catch (error) {
    if (Number.isInteger(error.code)) return '';
    throw error;
  }
}

export async function repositoryRoot(input) {
  const directory = input === '~' || input.startsWith('~/') ? homedir() + input.slice(1) : input;
  if (!isAbsolute(directory)) throw new Error('请填写仓库或 worktree 的绝对路径。');
  try {
    const output = await git(directory, ['rev-parse', '--path-format=absolute', '--git-common-dir']);
    const common = await realpath(output.replace(/\n$/, ''));
    const bare = (await git(directory, ['rev-parse', '--is-bare-repository'])).trim() === 'true';
    if (bare) throw new Error('bare repository');
    const entries = await git(directory, ['worktree', 'list', '--porcelain', '-z']);
    const worktrees = parseWorktrees(entries);
    return { root: await realpath(worktrees[0].path), common, worktrees };
  } catch {
    throw new Error('这个目录无法读取为 Git 工作区。请检查路径和访问权限。');
  }
}

export async function removeWorktree(directory, targetPath, activeDirectory = '') {
  if (typeof targetPath !== 'string' || !isAbsolute(targetPath)) throw new Error('工作区路径无效。');
  const repository = await repositoryRoot(directory);
  const target = resolve(targetPath);
  const registered = repository.worktrees.find(tree => resolve(tree.path) === target);
  if (!registered) throw new Error('这个工作区不属于当前仓库，未执行清理。');
  if (registered.missing) throw new Error('此工作区目录已不存在；未清理 Git 元数据。');
  if (registered.locked) throw new Error('工作区已锁定，无法清理。');

  let realTarget;
  try {
    realTarget = await realpath(registered.path);
  } catch {
    throw new Error('工作区目录不可用，未执行清理。');
  }
  if (resolve(realTarget) !== target) throw new Error('工作区路径已变化，未执行清理。');
  if (realTarget === repository.root) throw new Error('不能清理主工作区。');
  const activeRoot = await worktreeRoot(activeDirectory);
  if (activeRoot && activeRoot === realTarget) throw new Error('当前聊天正在使用此工作区。');
  if (activeRoot && isWithinPath(realTarget, activeRoot)) {
    throw new Error('不能清理包含当前聊天工作区的目录。');
  }
  if (registered.detached) {
    throw new Error('游离 HEAD 工作区不能直接清理；请先将提交保存在分支上。');
  }

  let common;
  try {
    common = await git(realTarget, ['rev-parse', '--path-format=absolute', '--git-common-dir']);
    common = await realpath(common.replace(/\n$/, ''));
  } catch {
    throw new Error('无法重新验证工作区归属，未执行清理。');
  }
  if (common !== repository.common) throw new Error('工作区不再属于当前仓库，未执行清理。');

  const changes = await git(realTarget, [
    'status', '--porcelain=v1', '-z', '--untracked-files=all', '--ignore-submodules=none'
  ]);
  if (changes) throw new Error('工作区包含未提交改动，未执行清理。');

  try {
    await git(repository.root, ['worktree', 'remove', '--', realTarget]);
  } catch {
    throw new Error('Git 拒绝清理此工作区。请检查目录是否包含忽略文件或其他内容。');
  }
  return { removedPath: realTarget, branch: registered.branch || '', branchPreserved: true };
}

function parseWorktrees(output) {
  const worktrees = [];
  let entry;
  for (const field of output.split('\0')) {
    const space = field.indexOf(' ');
    const key = space < 0 ? field : field.slice(0, space);
    const value = field.slice(space + 1);
    if (key === 'worktree') {
      entry = { path: value, branch: '', branchRef: '', detached: false, head: '', locked: false, missing: false };
      worktrees.push(entry);
    } else if (key === 'branch') {
      entry.branchRef = value;
      entry.branch = value.replace(/^refs\/heads\//, '');
    } else if (key === 'HEAD' && !/^0+$/.test(value)) entry.head = value;
    else if (key === 'detached') entry.detached = true;
    else if (key === 'locked') entry.locked = true;
    else if (key === 'prunable') entry.missing = true;
  }
  return worktrees;
}

function parseChanges(output) {
  const fields = output.split('\0');
  const counts = { staged: 0, modified: 0, untracked: 0, conflicts: 0, total: 0, files: [] };
  const conflicts = new Set(['DD', 'AU', 'UD', 'UA', 'DU', 'AA', 'UU']);
  for (let index = 0; index < fields.length; index += 1) {
    const field = fields[index];
    if (!field) continue;
    const code = field.slice(0, 2);
    const path = field.slice(3);
    const previous = /[RC]/.test(code) ? fields[++index] : undefined;
    if (conflicts.has(code)) counts.conflicts += 1;
    else if (code === '??') counts.untracked += 1;
    else {
      if (code[0] !== ' ') counts.staged += 1;
      if (code[1] !== ' ') counts.modified += 1;
    }
    counts.total += 1;
    if (counts.files.length < 120) counts.files.push({ code, path, ...(previous ? { previous } : {}) });
  }
  return counts;
}

function parseRefs(output) {
  return output.split('\n').filter(Boolean).flatMap(line => {
    const [ref, oid, upstream, symref] = line.split('\0');
    if (!ref || !oid || symref) return [];
    const remote = ref.startsWith('refs/remotes/');
    const name = ref.replace(/^refs\/(heads|remotes)\//, '');
    return [{
      ref, name, oid, upstream: upstream || '', kind: remote ? 'remote' : 'local',
      ...(remote ? { remote: name.split('/')[0] } : {})
    }];
  });
}

function mainlineRef(branches, symbolicHeads) {
  const find = ref => branches.find(branch => branch.ref === ref) || null;
  const priorities = [
    find('refs/heads/main'),
    find('refs/remotes/origin/main'),
    ...symbolicHeads.map(ref => find(ref)),
    find('refs/heads/master'),
    ...branches.filter(branch => branch.kind === 'remote' && branch.name.endsWith('/master'))
  ];
  return priorities.find(Boolean) || null;
}

async function branchMergedSet(root, mainline) {
  if (!mainline) return null;
  try {
    const output = await git(root, ['for-each-ref', '--merged=' + mainline.oid, '--format=%(refname)', 'refs/heads', 'refs/remotes']);
    return new Set(output.split('\n').filter(Boolean));
  } catch {
    return null;
  }
}

async function branchMergeStatus(root, branch, mainline, shallow) {
  if (!mainline) return { state: 'unknown', reason: '没有可用主线' };
  try {
    await git(root, ['merge-base', '--is-ancestor', branch.oid, mainline.oid]);
    return { state: 'merged', ahead: 0 };
  } catch (error) {
    if (error.code !== 1) return { state: 'unknown', reason: 'Git 无法判断提交关系' };
  }
  if (shallow) return { state: 'unknown', reason: '仓库历史不完整' };
  try {
    const ahead = Number((await git(root, ['rev-list', '--count', mainline.oid + '..' + branch.oid])).trim());
    return Number.isFinite(ahead) ? { state: 'ahead', ahead } : { state: 'unknown', reason: '无法计算提交数' };
  } catch {
    return { state: 'unknown', reason: '仓库历史不完整' };
  }
}

async function worktreeRoot(directory) {
  if (!directory || !isAbsolute(directory)) return null;
  try {
    const output = await git(directory, ['rev-parse', '--path-format=absolute', '--show-toplevel']);
    return await realpath(output.replace(/\n$/, ''));
  } catch {
    return null;
  }
}

function isWithinPath(parent, child) {
  const part = relative(parent, child);
  return part === '' || (!isAbsolute(part) && part !== '..' && !part.startsWith('..' + sep));
}

async function inspectWorktree(tree, root, mainline, activeRoot, lookup) {
  let realPath = tree.path;
  let changes;
  let divergence;
  try {
    realPath = await realpath(tree.path);
    const common = await git(realPath, ['rev-parse', '--path-format=absolute', '--git-common-dir']);
    const actualCommon = await realpath(common.replace(/\n$/, ''));
    if (actualCommon === lookup.common) {
      changes = parseChanges(await git(realPath, ['status', '--porcelain=v1', '-z', '--untracked-files=all', '--ignore-submodules=none']));
    }
  } catch {
    // An unavailable checkout can still have a registered commit.
  }
  if (mainline && tree.head) {
    const output = (await optionalGit(root, ['rev-list', '--left-right', '--count', mainline.oid + '...' + tree.head])).trim();
    const match = output.match(/^(\d+)\s+(\d+)$/);
    if (match) divergence = { behind: Number(match[1]), ahead: Number(match[2]) };
  }
  return {
    ...tree, path: realPath, name: basename(realPath), primary: realPath === root,
    active: realPath === activeRoot,
    containsActive: Boolean(activeRoot && isWithinPath(realPath, activeRoot)),
    changes, divergence
  };
}

async function boundedMap(items, worker) {
  const result = [];
  for (let start = 0; start < items.length; start += 6) {
    result.push(...await Promise.all(items.slice(start, start + 6).map(worker)));
  }
  return result;
}

async function readReflog(directory, ref, limit, options = []) {
  try {
    const output = await git(directory, [
      'reflog', 'show', '--date=iso-strict', '--format=%H%x00%gD%x00%gs', '-z',
      '--max-count=' + (limit + 1), ...options, ...(ref ? [ref] : []), '--'
    ], 2200);
    const fields = output.split('\0');
    const entries = [];
    for (let i = 0; i + 2 < fields.length; i += 3) {
      const [oid, selector, message] = fields.slice(i, i + 3);
      const stamp = selector.match(/^(.*)@\{([^}]+)\}$/);
      const time = Date.parse(stamp?.[2]);
      if (/^[a-f0-9]{40,64}$/.test(oid) && Number.isFinite(time)) entries.push({ oid, time, message, ref: stamp[1] });
    }
    return { entries, read: Boolean(entries.length) };
  } catch {
    return { entries: [], read: false };
  }
}

function workspaceEvents(log, path) {
  const events = [];
  let rebase = null;
  for (const [order, entry] of log.entries.slice(0, headReflogLimit).reverse().entries()) {
    const { time, oid, message } = entry;
    const checkout = message.match(/^checkout: moving from (\S+) to (\S+)$/);
    if (checkout && checkout[1] !== checkout[2]) {
      rebase = null;
      events.push({ kind: 'checkout', time, order, oid, from: checkout[1], to: checkout[2], path, raw: [{ time, message }] });
      continue;
    }
    const start = message.match(/^rebase \(start\): checkout (\S+)$/);
    if (start) {
      rebase = { time, onto: start[1], raw: [{ time, message }] };
      continue;
    }
    if (!rebase || !message.startsWith('rebase (')) continue;
    rebase.raw.push({ time, message });
    const finish = message.match(/^rebase \(finish\): returning to refs\/heads\/(.+)$/);
    if (finish) {
      events.push({ ...rebase, kind: 'rebase', time, startTime: rebase.time, order, oid, branch: finish[1], path });
      rebase = null;
    } else if (/^rebase \((abort|finish)\)/.test(message)) {
      rebase = null;
    }
  }
  return events;
}

async function checkoutActivity(repository, localBranches) {
  const results = await boundedMap(repository.worktrees, async tree => {
    try {
      const actualCommon = await git(tree.path, ['rev-parse', '--path-format=absolute', '--git-common-dir'], 1600);
      if (await realpath(actualCommon.replace(/\n$/, '')) !== repository.common) return { entries: [], read: false };
    } catch {
      return { entries: [], read: false };
    }
    const log = await readReflog(tree.path, 'HEAD', headReflogLimit);
    return { read: log.read, entries: workspaceEvents(log, tree.path) };
  });
  const events = results.flatMap(log => log.entries).sort((a, b) => b.time - a.time || b.order - a.order);
  const byBranch = new Map();
  const branchIndex = new Map(localBranches.flatMap(branch => [[branch.name, branch.ref], [branch.ref, branch.ref]]));
  for (const event of events) {
    const names = event.kind === 'rebase' ? [event.branch, event.onto] : [event.from, event.to];
    for (const name of new Set(names)) {
      const ref = branchIndex.get(name);
      if (!ref) continue;
      const known = byBranch.get(ref) || [];
      if (known.length < 16) known.push(event);
      byBranch.set(ref, known);
    }
  }
  return {
    worktreeByBranch: Object.fromEntries(byBranch),
    worktreeEvents: events.slice(0, 80),
    headLogsRead: results.filter(log => log.read).length,
    headLogsTotal: results.length,
    headLimit: headReflogLimit
  };
}

function mainUpdate(entry, previous, mainline) {
  const source = entry.message.match(/^merge (.+?):/)?.[1] || '';
  let kind = 'update';
  if (mainline.kind === 'remote') kind = 'tracking';
  else if (/^(merge|pull)[ :]/.test(entry.message) && /:\s*fast-forward$/i.test(entry.message)) kind = 'fast-forward';
  else if (/^(merge |commit \(merge\):)/.test(entry.message)) kind = 'merge';
  return { ...entry, previous: previous.oid, kind, source, target: mainline.name };
}

export async function mergeEvidence(root, oid) {
  // Exact HEAD matches in local branch logs can identify a merge on a side branch.
  const { entries } = await readReflog(root, '', 320, ['--branches', '--grep-reflog=^merge ']);
  return entries.filter(entry => entry.oid === oid && /:\s*Merge made by /i.test(entry.message))
    .slice(0, 5).map(entry => ({
      time: entry.time, oid, kind: 'merge', target: entry.ref.replace(/^refs\/heads\//, ''),
      source: entry.message.match(/^merge (.+?):/)?.[1] || '', message: entry.message
    }));
}

async function mainlineActivity(repository, mainline, localBranches) {
  const mainlog = mainline ? await readReflog(repository.root, mainline.ref, mainReflogLimit) : { entries: [], read: false };
  const updates = mainlog.entries.slice(0, -1).flatMap((entry, index) => {
    const previous = mainlog.entries[index + 1];
    return entry.oid === previous.oid ? [] : [mainUpdate(entry, previous, mainline)];
  });
  const waiting = new Map(localBranches.filter(branch => branch.merged && branch.ref !== mainline?.ref)
    .map(branch => [branch.ref, branch.oid]));
  const entered = new Map();
  const deadline = Date.now() + 2600;
  let incomplete = false;
  for (let start = 0; start < updates.length && waiting.size; start += 6) {
    const budget = deadline - Date.now();
    if (budget < 160) { incomplete = true; break; }
    const batch = updates.slice(start, start + 6);
    const found = await Promise.all(batch.map(update => git(repository.root, [
      'for-each-ref', '--merged=' + update.oid, '--no-merged=' + update.previous,
      '--format=%(refname)%09%(objectname)', 'refs/heads'
    ], Math.min(budget, 1000)).catch(() => null)));
    for (let index = 0; index < batch.length; index += 1) {
      // An unreadable transition can hide a newer entry, so don't attribute a still-unmatched tip to an older one.
      if (found[index] === null) { incomplete = true; break; }
      for (const line of found[index].split('\n')) {
        const [ref, oid] = line.split('\t');
        if (oid && waiting.get(ref) === oid) {
          entered.set(ref, batch[index]);
          waiting.delete(ref);
        }
      }
    }
    if (incomplete) break;
  }
  return {
    enteredByBranch: Object.fromEntries(entered), mainUpdates: updates.slice(0, 80), mainlogRead: mainlog.read,
    mainLimit: mainReflogLimit, incomplete
  };
}

async function readOperations(repository, mainline, branches) {
  const localBranches = branches.filter(branch => branch.kind === 'local');
  const [checkout, main] = await Promise.all([
    checkoutActivity(repository, localBranches), mainlineActivity(repository, mainline, localBranches)
  ]);
  return { ...checkout, ...main };
}

export async function snapshot(directory, activeDir, branchRef = '', offset = 0) {
  const repository = await repositoryRoot(directory);
  const { root, worktrees } = repository;
  const [activeRoot, refOutput] = await Promise.all([
    worktreeRoot(activeDir),
    git(root, ['for-each-ref', '--format=%(refname)%00%(objectname)%00%(upstream)%00%(symref)', 'refs/heads', 'refs/remotes'])
  ]);
  const branches = parseRefs(refOutput);
  const symbolicHeads = refOutput.split('\n').filter(Boolean).flatMap(line => {
    const [ref, , , symref] = line.split('\0');
    return ref?.startsWith('refs/remotes/') && ref.endsWith('/HEAD') && symref ? [symref] : [];
  });
  const mainline = mainlineRef(branches, symbolicHeads);
  const selectedBranch = branchRef
    ? branches.find(branch => branch.ref === branchRef) || branches.find(branch => branch.name === branchRef)
    : null;
  const refByLocal = new Map(branches.filter(branch => branch.kind === 'local').map(branch => [branch.ref, branch]));
  for (const tree of worktrees) {
    tree.upstream = refByLocal.get(tree.branchRef)?.upstream || '';
  }
  const selectedTips = selectedBranch
    ? [selectedBranch.oid]
    : [...branches.map(branch => branch.oid), ...worktrees.map(tree => tree.head)];
  const tips = [...new Set(selectedTips.filter(Boolean))];
  const safeOffset = Number.isInteger(offset) && offset >= 0 ? Math.min(offset, 1_000_000) : 0;
  const [mergedRefs, shallowOutput] = await Promise.all([
    branchMergedSet(root, mainline),
    optionalGit(root, ['rev-parse', '--is-shallow-repository'])
  ]);
  const shallow = shallowOutput.trim() === 'true';
  for (const branch of branches) {
    branch.merged = mergedRefs?.has(branch.ref) ? true : mergedRefs && !shallow ? false : null;
  }
  if (selectedBranch) selectedBranch.mergeStatus = await branchMergeStatus(root, selectedBranch, mainline, shallow);
  const inspectedWorktrees = boundedMap(worktrees, tree => inspectWorktree(tree, root, mainline, activeRoot, repository));
  const historyPromise = tips.length ? git(root, [
    'log', '--topo-order', '--ignore-missing', '--no-show-signature', '-z', '--format=' + historyFormat,
    '--max-count=' + (logLimit + 1), '--skip=' + safeOffset, ...tips, '--'
  ]) : Promise.resolve('');
  const [inspected, history, operations] = await Promise.all([
    inspectedWorktrees, historyPromise, safeOffset === 0 ? readOperations(repository, mainline, branches) : null
  ]);
  const historyPage = parseHistory(history);
  const recent = historyPage.slice(0, logLimit);
  const supplementalTips = safeOffset === 0 ? tips : [];
  const commits = await includeHeads(root, recent, supplementalTips);
  return {
    repo: basename(root), root, mainline, branches, selectedBranch: selectedBranch ? selectedBranch.ref : '',
    worktrees: inspected, commits, operations, offset: safeOffset,
    hasMore: historyPage.length > logLimit, nextOffset: safeOffset + recent.length,
    refreshed: Date.now()
  };
}

async function includeHeads(root, recent, tips) {
  const known = new Set(recent.map(commit => commit.id));
  const outsideWindow = [...new Set(tips)].filter(oid => oid && !known.has(oid));
  if (!outsideWindow.length) return recent;

  const found = await boundedMap(outsideWindow, async oid => {
    const output = await optionalGit(root, [
      'log', '--no-walk', '--no-show-signature', '-z', '--format=' + historyFormat, oid, '--'
    ]);
    const [commit] = parseHistory(output);
    return commit ? { ...commit, supplemental: true } : null;
  });
  const visible = [...recent, ...found.filter(Boolean)];
  const children = new Map();
  for (const commit of visible) {
    for (const parent of commit.parents) {
      if (!children.has(parent)) children.set(parent, []);
      children.get(parent).push(commit);
    }
  }

  // Insert supplemental HEADs before their visible parents without reversing the recent history.
  const ordered = [];
  const visited = new Set();
  function append(commit) {
    if (visited.has(commit.id)) return;
    visited.add(commit.id);
    for (const child of children.get(commit.id) || []) append(child);
    ordered.push(commit);
  }
  for (const commit of visible) append(commit);
  return ordered;
}

function parseHistory(history) {
  const fields = history.split('\0');
  const result = [];
  for (let index = 0; index + 5 < fields.length; index += 6) {
    const [id, parents, short, time, author, subject] = fields.slice(index, index + 6);
    if (/^[a-f0-9]{40,64}$/.test(id)) {
      result.push({ id, parents: parents.split(' ').filter(Boolean), short, time: Number(time) * 1000, author, subject });
    }
  }
  return result;
}

export async function commitFiles(root, oid) {
  if (!/^[a-f0-9]{40,64}$/.test(oid)) throw new Error('提交 ID 无效。');
  const output = await git(root, [
    'diff-tree', '--root', '-m', '-r', '--no-commit-id', '--name-status',
    '--no-ext-diff', '--no-textconv', '--no-renames', '-z', oid, '--'
  ]);
  const parts = output.split('\0');
  const files = new Map();
  for (let index = 0; index + 1 < parts.length; index += 2) {
    const [code, path] = parts.slice(index, index + 2);
    if (path && !files.has(path)) files.set(path, { code, path });
  }
  return { files: [...files.values()].slice(0, 120), total: files.size };
}
