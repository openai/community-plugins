'use strict';

const app = document.querySelector('#app');
const detailDialog = document.querySelector('#detail-dialog');
const detailTitle = document.querySelector('#dialog-title');
const detailBody = document.querySelector('#dialog-body');
const detailClose = document.querySelector('#dialog-close');
const i18n = window.WorktreeI18n;
const colors = ['#5682e5', '#13a88a', '#bf8042', '#9371e4', '#d56382', '#368fb7', '#789933'];
let formatterLocale = '';
let formatters = {};
const state = {
  data: null, directory: '', branchRef: '', loading: false, editing: false, search: '',
  notice: '', error: false, manualDirectory: false, bootstrapping: false, workspacesCollapsed: true,
  locatedTreePath: ''
};
let detailSession;
const icons = {
  worktree: '<path d="M7 3v18M7 12c4 0 4-5 10-5"/><circle cx="7" cy="3" r="1.8"/><circle cx="7" cy="12" r="1.8"/><circle cx="17" cy="7" r="1.8"/><circle cx="7" cy="21" r="1.8"/>',
  folder: '<path d="M3 6h7l2 2h9v11H3z"/>',
  history: '<path d="M3 5v5h5m-4-1a8 8 0 1 1-.5 6"/><path d="M12 7.5V12l3 2"/>',
  refresh: '<path d="M20 7v5h-5M20 12a8 8 0 1 0-2 5"/>',
  locate: '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3"/>'
};

function icon(name) {
  return '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' + icons[name] + '</svg>';
}

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);
}

function formatter(name, options) {
  const locale = i18n.locale();
  if (locale !== formatterLocale) {
    formatterLocale = locale;
    formatters = {};
  }
  return formatters[name] ||= new Intl.DateTimeFormat(locale, options);
}

function shortDate(value) {
  return Number.isFinite(value) && value > 0 ? formatter('date', { month: 'numeric', day: 'numeric' }).format(value) : '';
}

function clockTime(value) {
  return formatter('clock', { hour: '2-digit', minute: '2-digit' }).format(value);
}

function fullTime(value) {
  return formatter('full', {
    year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit'
  }).format(value);
}

function shortHash(oid) {
  return oid?.slice(0, 7) || '';
}

function chatName(name) {
  return name === '当前聊天' || name === '未命名聊天' ? i18n.text(name) : name;
}

function operationTime(time, compact = false) {
  if (!Number.isFinite(time)) return '';
  const value = compact ? shortDate(time) + ' ' + clockTime(time) : fullTime(time);
  return '<time datetime="' + new Date(time).toISOString() + '">' + escapeHtml(value) + '</time>';
}

function graphRows(commits, baseline) {
  const active = [];
  const rows = [];
  const identities = new Map(commits.map(commit => [commit.id, commit]));
  const baselineHistory = new Set();
  for (let id = baseline; identities.has(id); id = identities.get(id).parents[0]) baselineHistory.add(id);
  if (baselineHistory.has(baseline)) active[0] = { id: baseline, color: colors[0], pending: true };
  let greatestLane = 0;
  let colorIndex = 0;

  function claim(id, color, start) {
    let index = start;
    while (active[index]) index += 1;
    active[index] = { id, color };
    greatestLane = Math.max(greatestLane, index);
    return index;
  }

  for (const commit of commits) {
    let lane = active.findIndex(entry => entry?.id === commit.id);
    const incoming = lane >= 0 && !active[lane].pending;
    if (lane < 0) {
      if (baselineHistory.has(commit.id)) lane = claim(commit.id, colors[0], 0);
      else lane = claim(commit.id, colors[++colorIndex % colors.length], baselineHistory.size ? 1 : 0);
    }
    const color = active[lane].color;
    const rails = active.flatMap((item, index) => item && !item.pending && index !== lane ? [{ index, color: item.color }] : []);
    const joins = [];
    const links = [];
    active[lane] = null;
    commit.parents.forEach((id, index) => {
      const known = identities.has(id);
      let destination = active.findIndex(entry => entry?.id === id);
      const parentColor = index === 0 ? color : colors[++colorIndex % colors.length];
      if (index === 0 && lane === 0 && destination > 0 && baselineHistory.has(commit.id)) {
        const merging = active[destination];
        joins.push({ index: destination, color: merging.color });
        rails.splice(rails.findIndex(rail => rail.index === destination), 1);
        active[destination] = null;
        active[lane] = { id, color };
        destination = lane;
      }
      if (destination < 0) {
        destination = known ? claim(id, parentColor, index === 0 ? lane : 0) : lane;
      }
      if (known) active[destination].pending = false;
      links.push({ to: destination, missing: !known, color: active[destination]?.color || parentColor });
    });
    rows.push({ lane, color, rails, joins, links, incoming, merge: commit.parents.length > 1 });
  }
  return { rows, width: (greatestLane + 1) * 15 + 16 };
}

function drawGraph(graph, node, width, currentHead = false) {
  const height = 46;
  const x = index => 13 + index * 15;
  const c = x(node.lane);
  const center = height / 2;
  const lines = node.rails.map(item => '<path d="M' + x(item.index) + ' 0v' + height + '" stroke="' + item.color + '"/>');
  for (const join of node.joins) {
    const from = x(join.index);
    const path = 'M' + from + ' 0C' + from + ' ' + (height * .35) + ' ' + c + ' ' + (height * .62) + ' ' + c + ' ' + height;
    lines.push('<path d="' + path + '" stroke="' + join.color + '"/>');
  }
  if (node.incoming) lines.push('<path d="M' + c + ' 0v' + center + '" stroke="' + node.color + '"/>');
  for (const link of node.links) {
    const to = x(link.to);
    const d = 'M' + c + ' ' + center + 'C' + c + ' ' + (height * .72) + ' ' + to + ' ' + (height * .68) + ' ' + to + ' ' + height;
    lines.push('<path d="' + d + '" stroke="' + link.color + '"' + (link.missing ? ' stroke-dasharray="2 3"' : '') + '/>');
  }
  graph.innerHTML = '<svg width="' + width + '" height="' + height + '" aria-hidden="true"><g fill="none" stroke-width="1.45" opacity=".85">' +
    lines.join('') + '</g>' + (currentHead
      ? '<circle cx="' + c + '" cy="' + center + '" r="' + (node.merge ? '8' : '7') + '" fill="var(--current-worktree-bg)" stroke="var(--current-worktree)" stroke-width="2.2"/>'
      : '') +
    '<circle cx="' + c + '" cy="' + center + '" r="' + (node.merge ? '4.8' : '3.5') +
    '" fill="' + (node.merge ? 'var(--panel)' : node.color) + '" stroke="' + node.color + '" stroke-width="1.6"/>' +
    '<circle class="graph-node-hit" cx="' + c + '" cy="' + center + '" r="9" fill="transparent"/></svg>';
}

function registeredRefs(data, branch) {
  const byCommit = new Map();
  for (const ref of branch ? [branch] : data.branches) {
    const refs = byCommit.get(ref.oid) || [];
    refs.push(ref);
    byCommit.set(ref.oid, refs);
  }
  return byCommit;
}

function mainline(data) {
  return data.mainline || data.base || null;
}

function selectedBranch(data) {
  return data.branches.find(branch => (branch.ref || branch.name) === state.branchRef) || null;
}

function checkoutRef(tree) {
  if (tree.detached) return '';
  return tree.branchRef || (tree.branch ? 'refs/heads/' + tree.branch : '');
}

function commitsForView(data) {
  const branch = selectedBranch(data);
  if (!branch) return data.commits;
  const byId = new Map(data.commits.map(commit => [commit.id, commit]));
  const visible = new Set();
  const pending = [branch.oid];
  while (pending.length) {
    const id = pending.pop();
    if (!id || visible.has(id)) continue;
    visible.add(id);
    pending.push(...(byId.get(id)?.parents || []));
  }
  return data.commits.filter(commit => visible.has(commit.id));
}

function worktreesForView(data) {
  const branch = selectedBranch(data);
  const trees = data.worktrees.map((tree, index) => ({ tree, index }));
  if (!branch) return trees;
  return trees.filter(({ tree }) =>
    (tree.detached && tree.head === branch.oid) ||
    (branch.kind === 'remote' && (tree.upstream === branch.ref || tree.upstream === branch.name)) ||
    (branch.kind !== 'remote' && checkoutRef(tree) === (branch.ref || 'refs/heads/' + branch.name))
  );
}

function selectionMarkup() {
  if (!state.editing) return '';
  return '<div id="repo-form" class="selection">' +
    '<label for="repo-path">仓库或 worktree 的本机路径</label><div class="control-pair">' +
    '<input class="field mono" id="repo-path" autocomplete="off" maxlength="4096" placeholder="~/Dev/your-repo" value="' + escapeHtml(state.directory) + '" required>' +
    '<button class="btn primary" id="open-repo" type="button">打开仓库</button></div></div>';
}

function divergenceMarkup(tree) {
  if (!tree.divergence) return '';
  return '<span class="mono" title="相对主线的提交数">↑' + tree.divergence.ahead + ' ↓' + tree.divergence.behind + '</span>';
}

function compactWorkspace(tree) {
  const branch = tree.branch || i18n.text(tree.detached ? 'Detached HEAD' : '分支未知');
  const changes = tree.changes?.total;
  const status = changes ? i18n.format('count.changes', { count: changes }) : i18n.text(changes === 0 ? '无改动' : '状态未知');
  return '<div class="workspace-summary" title="' + escapeHtml([tree.name, branch, status, tree.path].join(' · ')) + '">' +
    '<span class="workspace-summary-label workspace-summary-current">' + icon('folder') + i18n.text('当前') + '</span>' +
    '<strong class="workspace-summary-name truncate">' + escapeHtml(tree.name) + '</strong>' +
    '<span class="workspace-summary-divider" aria-hidden="true">·</span><span class="workspace-summary-branch truncate mono">' + escapeHtml(branch) + '</span>' +
    '<span class="workspace-summary-status' + (changes ? ' dirty' : '') + '">' + status + '</span></div>';
}

function worktreeRows(data, byHash) {
  // Keep every worktree selectable while the commit graph is filtered to one branch.
  const rows = data.worktrees.map((tree, index) => ({ tree, index }));
  return rows.map(({ tree, index }) => {
    const node = byHash.get(tree.head);
    const selected = state.locatedTreePath === tree.path;
    const title = tree.branch || (tree.head ? i18n.text('Detached HEAD') + ' · ' + (node?.short || shortHash(tree.head)) : i18n.text('暂无提交'));
    const changeText = tree.changes ? (tree.changes.total ? i18n.format('count.fileChanges', { count: tree.changes.total }) : i18n.text('工作区干净')) : i18n.text('工作区不可用');
    const type = tree.active ? '当前聊天' : tree.primary ? '主工作区' : tree.locked ? '已锁定' : '';
    const sessions = tree.chats || [];
    const sessionTitle = sessions.map(chat => chatName(chat.name)).join(' · ');
    const sessionLabel = sessions.length
      ? '<span class="tree-chat-prefix">' + i18n.text('会话') + ' · </span><span class="tree-chat-title truncate">' +
        escapeHtml(chatName(sessions[0].name)) + '</span>' +
        (sessions.length > 1 ? '<span class="tree-chat-more">+' + (sessions.length - 1) + '</span>' : '')
      : '<span class="tree-chat-empty">' + i18n.text(data.chatsAvailable === false ? '会话索引不可用' : '暂无关联会话') + '</span>';
    return '<article class="tree' + (tree.active ? ' current-workspace' : '') + (selected ? ' selected-worktree' : '') + '" data-worktree-card="' + index + '" tabindex="0"' +
      ' aria-label="' + escapeHtml(i18n.text('点击卡片切换插件视图') + ' · ' + tree.name) + '"' +
      ' title="' + escapeHtml(tree.path + (sessionTitle ? ' · ' + sessionTitle : '')) + '">' +
      '<div class="tree-head"><span class="tree-symbol" style="--marker:' + (node?.color || colors[index % colors.length]) +
      '">' + icon('folder') + '</span><span class="truncate">' + escapeHtml(tree.name) + '</span>' + (type ? '<small class="pill">' + type + '</small>' : '') +
      (selected ? '<small class="pill selected-pill">' + i18n.text('正在查看') + '</small>' : '') +
      '</div><div class="tree-meta mono truncate">' + escapeHtml(title) + '</div>' +
      '<div class="tree-chat" title="' + escapeHtml(sessionTitle || (data.chatsAvailable === false ? i18n.text('会话索引不可用') : i18n.text('暂无关联会话'))) + '">' + sessionLabel + '</div>' +
      '<div class="tree-state"><span class="' + (tree.changes?.total ? 'dirty' : tree.changes ? 'clean' : '') + '">' + changeText + '</span>' +
      divergenceMarkup(tree) + '</div><div class="tree-actions"><button class="btn" type="button" data-tree-detail="' + index + '">详情</button>' +
      cleanupButton(tree, index) + '</div></article>';
  }).join('');
}

function cleanupBlockedReason(tree) {
  if (tree.primary) return '不能清理主工作区。';
  if (tree.active) return '当前聊天正在使用此工作区。';
  if (tree.containsActive) return '不能清理包含当前聊天工作区的目录。';
  if (tree.detached) return '游离 HEAD 工作区不能直接清理；请先将提交保存在分支上。';
  if (tree.locked) return '工作区已锁定，无法清理。';
  if (!tree.changes) return '无法确认工作区是否干净。';
  if (tree.changes.total) return '请先处理未提交改动，再清理工作区。';
  return '';
}

function cleanupButton(tree, index) {
  const reason = cleanupBlockedReason(tree);
  const label = i18n.text('清理');
  return '<button class="btn destructive" type="button" data-tree-cleanup="' + index + '" aria-label="' +
    escapeHtml(label + ' · ' + tree.name + (reason ? ' · ' + i18n.text(reason) : '')) + '" title="' +
    escapeHtml(i18n.text(reason || '移除目录和 Git 工作区注册信息；保留分支。')) + '"' +
    (reason ? ' disabled' : '') + '>' + label + '</button>';
}

function worktreeMarker({ tree, index }) {
  const sessions = (tree.chats || []).map(chat => chat.name);
  const selected = state.locatedTreePath === tree.path;
  const status = tree.changes
    ? (tree.changes.total ? i18n.format('count.fileChanges', { count: tree.changes.total }) : i18n.text('工作区干净'))
    : i18n.text('工作区状态未知');
  const title = [tree.path, tree.branch || (tree.detached ? i18n.text('Detached HEAD') : ''), status, ...sessions].filter(Boolean).join(' · ');
  const label = [i18n.text('工作区') + ' ' + tree.name,
    tree.branch ? i18n.text('检出') + ' ' + tree.branch : i18n.text('Detached HEAD'),
    status].filter(Boolean).join(' · ');
  return '<button type="button" class="worktree-marker' + (tree.active ? ' current-worktree' : '') + (selected ? ' selected-worktree' : '') + '" data-tree-marker="' + index +
    '" aria-pressed="' + selected + '"' + (tree.active ? ' aria-current="location"' : '') + ' aria-label="' + escapeHtml(label + (selected ? ' · ' + i18n.text('正在查看') : '')) + '" title="' + escapeHtml(title) + '">' +
    icon('folder') + '<span class="workspace-name truncate">' + escapeHtml(tree.name) + '</span>' +
    (tree.changes?.total ? '<span class="marker-changes" aria-hidden="true">' + i18n.format('count.changes', { count: tree.changes.total }) + '</span>' : '') + '</button>';
}

function branchGroup(ref, trees, main, data) {
  const remote = ref.kind === 'remote';
  const isMain = ref.ref && ref.ref === main?.ref;
  const outstanding = !isMain && !remote && ref.merged === false && main;
  const outstandingLabel = outstanding ? i18n.format('branch.notMergedInto', { target: main.name }) : '';
  const title = [ref.name, isMain ? i18n.text('主线') : '', remote ? i18n.text('远端跟踪') : '',
    trees.length ? i18n.text('已检出') : '', outstandingLabel,
    ref.ref ? i18n.text('查看操作记录') : ''].filter(Boolean).join(' · ');
  const openLabel = ref.ref
    ? '<button type="button" class="ref-label ref-action" data-branch-detail="' + escapeHtml(ref.ref) + '" aria-haspopup="dialog" aria-label="' +
      escapeHtml(title) + '">'
    : '<span class="ref-label">';
  return '<span class="ref-group' + (trees.length ? ' has-checkout' : '') + (remote ? ' remote-ref' : '') +
    '" title="' + escapeHtml(title) + '"' + (ref.ref ? ' data-branch-ref="' + escapeHtml(ref.ref) + '"' : '') + '>' +
    openLabel + '<span class="branch-name truncate">' + escapeHtml(ref.name) + '</span>' +
    (isMain ? '<span class="ref-state">主线</span>' : '') +
    (outstanding ? '<span class="ref-outstanding">' + escapeHtml(outstandingLabel) + '</span>' : '') +
    (ref.ref ? '</button>' : '</span>') +
    [...trees].sort((a, b) => Number(b.tree.active) - Number(a.tree.active)).map(entry => worktreeMarker(entry)).join('') + '</span>';
}

function commitRefGroups(refs, entries, main, data) {
  const remaining = new Set(entries);
  const groups = [];
  function priority(items, fallback) {
    if (items.some(({ tree }) => tree.active)) return 0;
    if (items.some(({ tree }) => tree.path === state.locatedTreePath)) return 1;
    return fallback;
  }
  for (const ref of refs) {
    const localRef = ref.kind === 'remote' ? '' : ref.ref || 'refs/heads/' + ref.name;
    const matching = localRef ? [...remaining].filter(({ tree }) => checkoutRef(tree) === localRef) : [];
    for (const entry of matching) remaining.delete(entry);
    groups.push({ markup: branchGroup(ref, matching, main, data), ref,
      priority: priority(matching, ref.ref === main?.ref ? 2 : matching.length ? 3 : ref.merged === false ? 4 : ref.kind === 'remote' ? 6 : 5) });
  }
  for (const entry of remaining) {
    const { tree } = entry;
    const markup = tree.detached
      ? '<span class="ref-group detached-ref"><span class="ref-label"><span class="ref-state">Detached HEAD</span></span>' +
        worktreeMarker(entry) + '</span>'
      : branchGroup({ name: tree.branch || i18n.text('分支未知'), checkoutOnly: true }, [entry], main, data);
    groups.push({ markup, priority: priority([entry], 3) });
  }
  return groups.sort((a, b) => a.priority - b.priority);
}

function commitRows(data, refs, commits, visibleWorktrees, main, rowGroups, merges) {
  const treesByHead = new Map();
  const visibleHeads = new Set(commits.map(commit => commit.id));
  const withoutHead = [];
  visibleWorktrees.forEach(({ tree, index }) => {
    if (!visibleHeads.has(tree.head)) {
      withoutHead.push({ tree, index });
      return;
    }
    const atCommit = treesByHead.get(tree.head) || [];
    atCommit.push({ tree, index });
    treesByHead.set(tree.head, atCommit);
  });
  const unattached = withoutHead.length ? '<section class="unattached-worktrees" aria-label="当前图中没有 HEAD 节点的工作区">' +
    '<strong>当前图中没有 HEAD 节点</strong>' + withoutHead.map(({ tree, index }) =>
    '<button class="unattached-link" type="button" data-tree-detail="' + index + '">' +
    icon('folder') + escapeHtml(tree.name) + '<span class="muted">· ' +
    (tree.head ? 'HEAD 未显示' : '暂无提交') + '</span></button>').join('') + '</section>' : '';
  const rows = commits.map((commit, index) => {
    const groups = commitRefGroups(refs.get(commit.id) || [], treesByHead.get(commit.id) || [], main, data);
    rowGroups.set(commit.id, groups);
    const count = groups.length - 1;
    const labels = groups.length ? '<div class="row-refs" aria-label="分支与工作区">' + groups[0].markup +
      (count ? '<button type="button" class="refs-more" data-more-refs="' + index + '" aria-haspopup="dialog" aria-label="' +
        escapeHtml(i18n.format('commit.refsAtCommit', { count: groups.length })) + '">+' + count + '</button>' : '') + '</div>' : '';
    return '<div class="row"><div class="graph"></div><div class="commit-cell">' +
      '<button class="commit-link" type="button" data-commit="' + index + '" aria-haspopup="dialog" title="' +
      escapeHtml(commit.subject + ' · ' + commit.author + ' · ' + commit.short) + '"><span class="subject truncate">' +
      escapeHtml(commit.subject || i18n.text('无提交说明')) + '</span></button>' + mergeMarker(commit, merges.get(commit.id) || [], index) + '</div>' +
      labels + '<span class="hash mono">' + escapeHtml(commit.short) + '</span><span class="date mono">' +
      shortDate(commit.time) + '</span></div>';
  }).join('');
  const empty = commits.length ? '' : '<p class="single-label">这个分支范围内暂无提交。</p>';
  return unattached + rows + empty;
}

function fileList(data) {
  if (!data.files.length) return '<p class="note">这里暂无改动文件。</p>';
  return '<ul class="files">' + data.files.map(file => '<li><span class="pill">' + escapeHtml(file.code.trim()) +
    '</span><span>' + escapeHtml(file.previous ? file.previous + ' → ' + file.path : file.path) + '</span></li>').join('') +
    '</ul>' + (data.total > data.files.length ? '<p class="note">' + i18n.format('files.showing', { shown: data.files.length, total: data.total }) + '</p>' : '');
}

function workspaceDetailMarkup(data, tree) {
  const summaries = [['已暂存', 'staged'], ['未暂存', 'modified'], ['未跟踪', 'untracked'], ['冲突', 'conflicts']];
  const stats = tree.changes ? summaries.filter(([, key]) => tree.changes[key]).map(([label, key]) =>
    '<span class="pill' + (key === 'conflicts' ? ' danger' : '') + '">' + i18n.text(label) + ' ' + tree.changes[key] + '</span>').join('') : '';
  const head = data.commits.find(entry => entry.id === tree.head);
  const chats = (tree.chats || []).map((chat, index) => {
    const title = escapeHtml(chatName(chat.name));
    const link = chat.id ? 'codex://threads/' + encodeURIComponent(chat.id) : '';
    return '<div class="chat">' + (link ? '<a href="' + link + '" data-chat="' + index + '">' + title + '</a>' : '<cite>' + title + '</cite>') +
      (chat.updated ? '<cite>' + i18n.format('timestamp.updated', { date: shortDate(chat.updated * 1000) }) + '</cite>' : '') + '</div>';
  }).join('');
  return '<p class="subject">' + escapeHtml(tree.branch || i18n.text(tree.detached ? 'Detached HEAD' : '工作区')) + '</p>' +
    '<p class="path">' + escapeHtml(tree.path) + '</p>' +
    (head ? '<button class="btn file-link" id="jump-head" type="button"><span class="mono">' + escapeHtml(head.short) + '</span><span class="truncate">' + escapeHtml(head.subject) + '</span></button>' : '') +
    (stats ? '<div class="stat-row">' + stats + '</div>' : '') +
    (tree.changes ? fileList(tree.changes) : '<p class="note">无法读取工作区改动。</p>') +
    '<h2>Codex 聊天</h2>' + (chats ? '<div class="chats">' + chats + '</div>' :
    '<p class="note">' + (data.chatsAvailable === false ? '当前无法读取本机聊天索引。' : '这个目录暂无匹配的聊天。') + '</p>') +
    (data.chatsComplete === false && data.chatsAvailable ? '<p class="note">聊天索引已读取到 2,000 个活跃会话；更早的会话可能未显示。</p>' : '') +
    (tree.chats?.some(chat => chat.id) ? '<button class="btn" id="copy-chat" type="button">复制聊天链接</button>' +
      '<p id="copy-chat-status" class="note path" role="status" hidden></p>' : '');
}

function commitDetailMarkup(commit, mergeSection) {
  return '<p class="subject">' + escapeHtml(commit.subject || i18n.text('无提交说明')) + '</p>' +
    '<p class="path">' + escapeHtml(commit.short) + ' · ' + escapeHtml(commit.author) + ' · ' + shortDate(commit.time) + '</p>' +
    (mergeSection ? '<section class="detail-section" id="commit-merge-info">' + mergeSection + '</section>' : '') +
    '<h2>修改的文件</h2><div id="commit-files" aria-live="polite"><p class="note">正在读取…</p></div>';
}

function updateLabel(kind) {
  return i18n.text({ 'fast-forward': '快进合并', merge: '合并', tracking: '远端跟踪更新', update: '主线引用更新' }[kind] || '合并');
}

function isMerge(event) {
  return event.kind === 'merge' || event.kind === 'fast-forward';
}

function updateKey(event) {
  return [event.time, event.oid, event.previous].join('/');
}

function enteredTogether(data, update) {
  const key = updateKey(update);
  return data.branches.filter(branch => {
    const entry = data.operations?.enteredByBranch?.[branch.ref];
    return entry && updateKey(entry) === key;
  });
}

function mergeMarker(commit, events, index) {
  if (!events.length && commit.parents.length < 2) return '';
  const first = events[0];
  const label = i18n.text(first?.kind === 'fast-forward' ? '快进' : '合并');
  const direction = first?.source ? first.source + ' → ' + first.target : '';
  const title = [first ? updateLabel(first.kind) : i18n.text('合并提交'),
    direction, i18n.text('查看合并方向')].filter(Boolean).join(' · ');
  return '<button type="button" class="merge-marker" data-merge-marker="' + index + '" title="' + escapeHtml(title) +
    '" aria-label="' + escapeHtml(title) + '" aria-haspopup="dialog"><span>' + label + '</span>' +
    (first && first.kind !== 'fast-forward' ? '<span class="merge-marker-time">' + operationTime(first.time, true) + '</span>' : '') +
    (direction ? '<span class="merge-marker-direction truncate">' + escapeHtml(direction) + '</span>' : '') + '</button>';
}

function rawOperations(items) {
  if (!items.length) return '';
  return '<details class="raw-operations"><summary>操作明细</summary><ul class="operation-list">' + items.map(item =>
    '<li class="operation-item"><div class="operation-meta">' + operationTime(item.time) + '</div><p class="path">' +
    escapeHtml(item.message) + '</p></li>').join('') + '</ul></details>';
}

function mergeDetailMarkup(data, commit, events) {
  const confirmed = events.filter(event => event.source);
  const rows = events.map(event => {
    const direction = (event.source || i18n.text('来源分支未知')) + ' → ' +
      (event.target || mainline(data)?.name || i18n.text('目标分支未知'));
    const via = enteredTogether(data, event).filter(branch => branch.name !== event.source && branch.ref !== event.source);
    const movement = event.previous ? shortHash(event.previous) + ' → ' + shortHash(event.oid) : '';
    let detail = movement;
    if (via.length) detail += (detail ? '\n' : '') + i18n.format('merge.otherBranches', {
      branches: i18n.list(via.map(branch => branch.name))
    });
    return operationItem(event.time, updateLabel(event.kind), direction, detail, event.kind !== 'fast-forward');
  });
  const parents = commit.parents.length > 1 ? '<h3>该提交的父提交</h3><dl class="merge-parents">' + commit.parents.map((parent, index) =>
    '<div><dt>' + (index === 0 ? '第一父提交' : '父提交 ' + (index + 1)) +
    '</dt><dd class="mono" title="' + escapeHtml(parent) + '">' + shortHash(parent) + '</dd></div>').join('') + '</dl>' : '';
  return '<h2>合并方向</h2>' + (rows.length ? '<ul class="operation-list">' + rows.join('') + '</ul>' : '') +
    (confirmed.length ? '' : '<p class="note">现有 Git 记录无法确认完整的分支名称。' + (parents ? '下面是可确认的父提交。' : '') + '</p>') +
    parents + rawOperations(events.filter(event => event.message));
}

function operationItem(time, label, summary, detail, showTime = true) {
  return '<li class="operation-item"><div class="operation-meta"><span class="operation-kind">' + escapeHtml(label) +
    '</span>' + (showTime ? operationTime(time) : '') + '</div><p class="operation-summary">' + escapeHtml(summary) + '</p>' +
    (detail ? '<p class="path">' + escapeHtml(detail) + '</p>' : '') + '</li>';
}

function operationRef(name) {
  if (/^[a-f0-9]{40,64}$/.test(name)) return i18n.text('提交 ') + shortHash(name);
  return name.replace(/^refs\/heads\//, '');
}

function worktreeOperationText(event) {
  if (event.kind === 'rebase') return i18n.format('activity.rebase', {
    branch: operationRef(event.branch), onto: operationRef(event.onto)
  });
  return i18n.format('activity.switchWorktree', {
    from: operationRef(event.from), to: operationRef(event.to)
  });
}

function worktreeOperationItem(event) {
  return operationItem(event.time, i18n.text(event.kind === 'rebase' ? '变基' : '工作区切换'), worktreeOperationText(event), event.path);
}

function groupWorktreeHistory(events) {
  const byTimeAndPath = new Map();
  for (const event of events.slice().sort((a, b) => a.time - b.time || (a.order ?? 0) - (b.order ?? 0))) {
    const key = JSON.stringify([event.time, event.path]);
    const group = byTimeAndPath.get(key) || [];
    group.push(event);
    byTimeAndPath.set(key, group);
  }
  return [...byTimeAndPath.values()].flatMap(group => {
    if (!group.some(event => event.kind === 'rebase') || group.length === 1) {
      return group.map(event => ({ time: event.time, markup: worktreeOperationItem(event) }));
    }
    const [first] = group;
    return [{ time: first.time, markup: '<li class="operation-item"><div class="operation-meta"><span class="operation-kind">' + i18n.text('切换与变基') + '</span>' +
      operationTime(first.time) + '</div><p class="path">' + escapeHtml(first.path) + '</p><ol class="operation-steps">' +
      group.map(event => '<li>' + escapeHtml(worktreeOperationText(event)) + '</li>').join('') + '</ol></li>' }];
  });
}

function updateItem(event, main, detail = event.message) {
  const target = main?.name || '主线';
  const refs = (event.source ? event.source + ' → ' : '') + target;
  const transition = shortHash(event.previous) + ' → ' + shortHash(event.oid);
  return operationItem(event.time, updateLabel(event.kind), refs + ' · ' + transition, detail);
}

function logRange(operations) {
  if (!operations) return '<p class="note">本次没有读取到 Git 操作日志。</p>';
  return '<p class="note">' + i18n.format('activity.reflogNotice') +
    (operations.incomplete ? ' ' + i18n.format('activity.reflogIncomplete') : '') + '</p>';
}

function branchActivityMarkup(data, branch) {
  const main = mainline(data);
  const operations = data.operations;
  const remote = branch.kind === 'remote';
  const trees = remote ? [] : data.worktrees.filter(tree => checkoutRef(tree) === branch.ref);
  const worktreeEvents = operations?.worktreeByBranch?.[branch.ref] || [];
  const entered = operations?.enteredByBranch?.[branch.ref];
  const target = main?.name || i18n.text('主线');
  const mergeState = branch.merged === true ? i18n.format('branch.mergedInto', { target }) :
    branch.merged === false ? i18n.format('branch.notMergedInto', { target }) : i18n.text('合并状态未知');
  let outcome = '<p class="note">' + escapeHtml(mergeState) + '</p>';
  let arrival;
  if (main?.ref === branch.ref) {
    outcome = '<p class="note">这是用于比较的主线。查看「Git 操作记录」可以浏览它的更新。</p>';
  } else if (entered) {
    const direct = entered.source === branch.name || entered.source === branch.ref;
    const action = entered.kind === 'tracking' ? i18n.format('branch.remoteTrackingUpdate') :
      entered.source ? (direct ? i18n.format('branch.mergedDirectly', { target }) :
        i18n.format('branch.mergedAlongside', { target, source: entered.source })) :
      i18n.format('branch.tipEntered', { target });
    outcome = '<p class="branch-outcome">' + operationTime(entered.time) + ' · ' + escapeHtml(action) + '</p>';
    arrival = { time: entered.time, markup: updateItem(entered, main, '') };
  } else if (branch.merged === true && !remote) {
    outcome = '<p class="note">' + escapeHtml(i18n.format('branch.mergedIntoNoTime', { target })) + '</p>';
  }
  const process = groupWorktreeHistory(worktreeEvents);
  if (arrival) process.push(arrival);
  process.sort((a, b) => a.time - b.time);
  const raw = worktreeEvents.flatMap(event => event.raw || []);
  if (entered) raw.push(entered);
  raw.sort((a, b) => a.time - b.time);
  return '<p class="subject mono">' + escapeHtml(branch.name) + ' <span class="muted">' + escapeHtml(shortHash(branch.oid)) + '</span></p>' +
    '<h2>进入主线</h2>' + outcome +
    '<h2>当前检出</h2>' + (trees.length ? '<ul class="operation-list">' + trees.map(tree =>
      '<li class="operation-item"><strong>' + escapeHtml(tree.name) + '</strong><p class="path">' + escapeHtml(tree.path) + '</p></li>').join('') + '</ul>'
      : '<p class="note">' + (remote ? '这是一个远端跟踪分支。' : '当前没有工作区检出这条分支。') + '</p>') +
    '<h2>操作过程 <span class="muted">从早到晚</span></h2>' +
    (process.length ? '<ol class="operation-list">' + process.map(event => event.markup).join('') + '</ol>'
      : '<p class="note">' + (remote ? '工作区切换记录按本地分支显示。' : '已读取的本机日志里没有找到这条分支的操作记录。') + '</p>') +
    rawOperations(raw) + logRange(operations);
}

function repositoryActivityMarkup(data) {
  const operations = data.operations;
  const main = mainline(data);
  const mainEvents = (operations?.mainUpdates || []).map(event => {
    const branches = enteredTogether(data, event);
    const note = branches.length ? i18n.format('activity.branchHeadsIncluded', {
      branches: i18n.list(branches.map(branch => branch.name))
    }) : '';
    return { time: event.time, markup: updateItem(event, main, note) };
  });
  const events = [
    ...mainEvents,
    ...groupWorktreeHistory(operations?.worktreeEvents || [])
  ].sort((a, b) => a.time - b.time);
  const availability = main && !operations?.mainlogRead ? '<p class="note">本机没有可读的主线更新日志。</p>' : '';
  const raw = [...(operations?.mainUpdates || []), ...(operations?.worktreeEvents || []).flatMap(event => event.raw || [])];
  return '<p class="note">操作按时间从早到晚排列。</p>' + availability + (events.length
    ? '<ol class="operation-list">' + events.map(event => event.markup).join('') + '</ol>'
    : '<p class="note">当前没有可展示的主线更新或工作区切换记录。</p>') +
    rawOperations(raw.sort((a, b) => a.time - b.time)) + logRange(operations);
}

function render() {
  const data = state.data;
  const locateLabel = i18n.text('切换到当前聊天');
  const locate = data
    ? '<button class="btn primary" id="locate-current" type="button" title="' + locateLabel + '" aria-label="' + locateLabel +
      '"' + (state.loading ? ' disabled' : '') + '>' + icon('locate') + '<span class="label">' + locateLabel + '</span></button>'
    : '';
  const repo = data ? '<span class="repo-name mono truncate" title="' + escapeHtml(data.root) + '">' + escapeHtml(data.repo) + '</span>' : '<span>本机 Git 仓库</span>';
  app.innerHTML = '<header class="header"><div class="title"><span class="brand">' + icon('worktree') + '</span><div class="title-text">' +
    '<h1>Worktree 总览</h1><div class="repo-line">' + repo + '</div></div></div>' +
    '<div class="controls">' + locate + '<button class="btn" id="choose-repo" aria-expanded="' + state.editing + '" title="仓库" aria-label="选择仓库">' +
    icon('folder') + '<span class="label">仓库</span></button><button class="btn" id="refresh" title="刷新" aria-label="刷新"' +
    (state.loading ? ' disabled' : '') + '>' + icon('refresh') + '<span class="label">刷新</span></button></div></header>' +
    selectionMarkup() + '<div id="notice" aria-live="polite"></div><div id="content"></div>';
  i18n.apply(app);

  document.querySelector('#choose-repo').onclick = () => {
    state.editing = !state.editing;
    render();
    if (state.editing) document.querySelector('#repo-path')?.focus();
  };
  document.querySelector('#refresh').onclick = () => refresh();
  document.querySelector('#locate-current')?.addEventListener('click', () => {
    switchToCurrentChat();
  });
  const pathInput = document.querySelector('#repo-path');
  if (pathInput) {
    const open = () => {
      if (!pathInput.value) {
        setNotice('请输入仓库或 worktree 的本机路径。', true);
        pathInput.focus();
        return;
      }
      state.manualDirectory = true;
      refresh({ directory: pathInput.value, branchRef: '' });
    };
    document.querySelector('#open-repo').onclick = open;
    pathInput.onkeydown = event => {
      if (event.key === 'Enter' && !event.isComposing) open();
    };
  }
  setNotice(state.notice || (state.loading ? '正在读取工作区…' : ''), state.error);
  if (!data) return;

  const commits = commitsForView(data);
  const trees = worktreesForView(data);
  const currentHead = data.worktrees.find(tree => tree.active)?.head;
  const main = mainline(data);
  const graph = graphRows(commits, main?.oid);
  const byHash = new Map(commits.map((item, index) => [item.id, { ...graph.rows[index], short: item.short }]));
  const branch = selectedBranch(data);
  const refs = registeredRefs(data, branch);
  const rowGroups = new Map();
  const merges = new Map();
  for (const event of data.operations?.mainUpdates || []) {
    if (!isMerge(event)) continue;
    const events = merges.get(event.oid) || [];
    if (!events.some(item => updateKey(item) === updateKey(event))) events.push(event);
    merges.set(event.oid, events);
  }
  const branchOption = item => item.name + ' · ' + i18n.text(item.kind === 'remote' ? '远端' : '本地');
  const filteredOptions = data.branches.map(item => '<option value="' + escapeHtml(branchOption(item)) + '"></option>').join('');
  const branchValue = branch ? branchOption(branch) : '';
  const dirty = trees.filter(({ tree }) => tree.changes?.total).length;
  const activeTree = data.worktrees.find(tree => tree.active);
  const localBranches = data.branches.filter(item => item.kind !== 'remote').length;
  const remoteBranches = data.branches.filter(item => item.kind === 'remote').length;
  let branchSummary = main ? '' : i18n.text('未找到 main 或可识别的主线，无法判断合并状态');
  if (branch) {
    const status = branch.mergeStatus;
    const target = main?.name || i18n.text('主线');
    if (status?.state === 'merged' || (!status && branch.merged)) branchSummary = i18n.format('branch.mergedInto', { target });
    else if (status?.state === 'ahead') branchSummary = i18n.format('branch.commitsOutsideMain', { count: status.ahead, target });
    else if (status?.state === 'unknown') branchSummary = i18n.format('branch.mergeUnknown', { reason: i18n.text(status.reason) });
    else if (branch.merged === false) branchSummary = i18n.format('branch.tipNotInMain', { target });
    else branchSummary = i18n.text('合并状态暂不可用');
  } else if (main) {
    const openCount = data.branches.filter(item => item.kind === 'local' && item.merged === false).length;
    branchSummary = i18n.format('branch.mainlineSummary', {
      name: main.name, local: localBranches, remote: remoteBranches, unmerged: openCount
    });
  }
  const collapsed = state.workspacesCollapsed;
  const workspaceCards = worktreeRows(data, byHash);
  const dirtySummary = i18n.format('worktrees.withChanges', { count: dirty });
  const loadMore = data.hasMore
    ? '<div class="history-more"><button class="btn" id="load-older" type="button"' + (state.loading ? ' disabled' : '') + '>加载更早提交</button></div>' : '';
  document.querySelector('#content').innerHTML =
    '<section class="workspace-section" aria-label="工作区"><div class="section-label"><button class="section-toggle" id="toggle-workspaces" type="button" aria-controls="worktree-cards" aria-expanded="' + !collapsed + '">' +
    '<span class="chevron' + (collapsed ? '' : ' expanded') + '" aria-hidden="true">›</span><h2>工作区 <span class="muted">' + trees.length + '</span></h2>' +
    '<span class="toggle-label">' + (collapsed ? '展开' : '收起') + '</span></button>' +
    (collapsed && activeTree ? compactWorkspace(activeTree) : '<small class="workspace-total">' + (dirty ? dirtySummary : '均无未提交改动') + '</small>') + '</div>' +
    '<div class="worktrees" id="worktree-cards"' + (collapsed ? ' hidden' : '') + '>' + (workspaceCards || '<p class="single-label">当前分支没有关联工作区。</p>') + '</div></section>' +
    '<section class="history" aria-label="提交历史" style="--graph:' + graph.width + 'px">' +
    '<div class="toolbar"><h2>提交图</h2><button class="operation-button" type="button" id="open-operations" aria-haspopup="dialog">' + icon('history') + 'Git 操作记录</button></div>' +
    '<div class="filters"><input type="search" id="search" class="field search-field" placeholder="找工作区、提交或 SHA" aria-label="搜索提交和工作区" value="' + escapeHtml(state.search) + '">' +
    '<div class="branch-control"><label class="branch-filter"><span>分支</span><input id="branch-filter" class="field" list="branch-options" value="' + escapeHtml(branchValue) + '" placeholder="全部分支" aria-label="筛选分支" autocomplete="off"' + (state.loading ? ' disabled' : '') + '>' +
    '<datalist id="branch-options">' + filteredOptions + '</datalist></label>' +
    '<button class="btn" id="all-branches" type="button"' + (!branch ? ' hidden' : '') + (state.loading ? ' disabled' : '') + '>全部</button></div></div>' +
    '<div class="branch-summary"><span>' + escapeHtml(branchSummary) + '</span></div>' +
    '<div class="history-scroll"><div class="history-grid">' +
    '<div class="column-head"><span class="graph-head">图</span><span style="flex:1">提交</span><span class="column-meta"><span>SHA</span><span class="column-date-label"> · 日期</span></span></div>' +
    '<div id="rows">' + commitRows(data, refs, commits, trees, main, rowGroups, merges) + loadMore + '</div></div></div></section>' +
    '<footer class="foot"><span id="search-status" aria-live="polite"></span><span>' +
    (data.refreshed ? i18n.format('timestamp.updated', { date: clockTime(data.refreshed) }) : '') + '</span>' +
    '<a class="project-source" href="https://github.com/jinhefeng/codex-worktree-overview" target="_blank" rel="noopener noreferrer">' +
    '<svg aria-hidden="true" viewBox="0 0 24 24" focusable="false"><path d="M12 .9a11.1 11.1 0 0 0-3.51 21.63c.55.1.76-.24.76-.53v-1.86c-3.1.67-3.75-1.31-3.75-1.31-.5-1.28-1.24-1.62-1.24-1.62-1.01-.69.08-.68.08-.68 1.11.08 1.7 1.14 1.7 1.14.99 1.69 2.6 1.2 3.23.92.1-.72.39-1.2.71-1.48-2.48-.28-5.08-1.24-5.08-5.52 0-1.22.44-2.22 1.15-3-.11-.28-.5-1.42.11-2.96 0 0 .94-.3 3.05 1.14a10.6 10.6 0 0 1 5.55 0c2.11-1.44 3.05-1.14 3.05-1.14.61 1.54.23 2.68.12 2.96.72.78 1.15 1.78 1.15 3.01 0 4.29-2.61 5.24-5.1 5.51.4.35.76 1.04.76 2.1v3.12c0 .29.2.63.77.52A11.1 11.1 0 0 0 12 .9Z"/></svg>' +
    '<span>github.com/jinhefeng/codex-worktree-overview</span></a></footer>';
  i18n.apply(document.querySelector('#content'));

  document.querySelector('#toggle-workspaces').onclick = () => {
    state.workspacesCollapsed = !state.workspacesCollapsed;
    render();
    document.querySelector('#toggle-workspaces')?.focus({ preventScroll: true });
  };
  document.querySelector('#all-branches').onclick = () => {
    state.branchRef = '';
    refresh({ branchRef: '', offset: 0 });
  };
  document.querySelector('#branch-filter').addEventListener('change', event => {
    const value = event.target.value.trim();
    if (!value) return;
    const choice = data.branches.find(item => branchOption(item) === value || item.ref === value || item.name === value);
    if (!choice) {
      setNotice('没有匹配的本地分支或远端跟踪分支。', true);
      event.target.value = branchValue;
      return;
    }
    const checkedOut = data.worktrees.find(tree => checkoutRef(tree) === choice.ref);
    state.locatedTreePath = checkedOut?.path || '';
    refresh({ branchRef: choice.ref || choice.name, offset: 0 });
  });
  document.querySelector('#load-older')?.addEventListener('click', () => refresh({
    branchRef: state.branchRef, offset: data.nextOffset, append: true
  }));
  const operationsButton = document.querySelector('#open-operations');
  operationsButton.onclick = () => showDetail('Git 操作记录', repositoryActivityMarkup(data), operationsButton);
  bindRefActions(app, data);
  document.querySelectorAll('[data-more-refs]').forEach(element => {
    const commit = commits[Number(element.dataset.moreRefs)];
    element.onclick = () => {
      showDetail('此提交的分支与工作区', '<p class="subject">' + escapeHtml(commit.subject) + '</p>' +
        '<ul class="ref-options">' + rowGroups.get(commit.id).map(group => '<li>' + group.markup + '</li>').join('') + '</ul>', element);
      bindRefActions(detailBody, data);
    };
  });
  const visibleRows = [...document.querySelectorAll('[data-commit]')];
  visibleRows.forEach((element, index) => {
    const plot = element.closest('.row').querySelector('.graph');
    drawGraph(plot, graph.rows[index], graph.width, commits[index].id === currentHead);
    const open = () => openCommit(commits[index], element);
    element.onclick = open;
    plot.querySelector('.graph-node-hit').addEventListener('click', open);
  });
  document.querySelectorAll('[data-merge-marker]').forEach(element => {
    element.onclick = () => openCommit(commits[Number(element.dataset.mergeMarker)], element, true);
  });
  const search = document.querySelector('#search');
  const supplementalCount = commits.filter(commit => commit.supplemental).length;
  const recentCount = commits.length - supplementalCount;
  const applySearch = () => {
    state.search = search.value;
    const query = state.search.trim().toLowerCase();
    let matchingCount = 0;
    visibleRows.forEach((element, index) => {
      const commit = commits[index];
      const matchingRefs = (refs.get(commit.id) || []).filter(ref => query &&
        [ref.name, ref.ref].some(value => value?.toLowerCase().includes(query)));
      const matches = !query || matchingRefs.length > 0 || [commit.subject, commit.id, commit.short, commit.author]
        .some(text => text?.toLowerCase().includes(query));
      element.classList.toggle('nonmatch', !matches);
      element.classList.toggle('match', Boolean(query && matches));
      const row = element.closest('.row');
      const tag = row.querySelector('[data-branch-ref]');
      const extra = row.querySelector('[data-more-refs]');
      tag?.classList.toggle('ref-match', matchingRefs.some(ref => ref.ref === tag.dataset.branchRef));
      extra?.classList.toggle('ref-match', matchingRefs.some(ref => ref.ref !== tag?.dataset.branchRef));
      if (matches) matchingCount += 1;
    });
    const markers = [...document.querySelectorAll('[data-tree-marker]')];
    const matchedTrees = new Set();
    for (const row of markers) {
      const treeIndex = Number(row.dataset.treeMarker);
      const tree = data.worktrees[treeIndex];
      const matches = !query || [tree.name, tree.branch, tree.path, tree.head]
        .some(value => value?.toLowerCase().includes(query));
      row.classList.toggle('nonmatch', !matches);
      row.classList.toggle('match', Boolean(query && matches));
      if (matches) matchedTrees.add(treeIndex);
    }
    for (const card of document.querySelectorAll('[data-worktree-card]')) {
      const treeIndex = Number(card.dataset.worktreeCard);
      const tree = data.worktrees[treeIndex];
      const matches = !query || [tree.name, tree.branch, tree.path, tree.head]
        .some(value => value?.toLowerCase().includes(query));
      card.classList.toggle('nonmatch', !matches);
      card.classList.toggle('match', Boolean(query && matches));
      if (matches && !matchedTrees.has(treeIndex)) matchingCount += 1;
    }
    document.querySelector('#search-status').textContent = query
      ? i18n.format('search.matches', { count: matchingCount })
      : i18n.format('search.summary', {
        worktrees: trees.length, loaded: data.hasMore, commits: recentCount,
        supplemental: supplementalCount, main: main?.name || ''
      });
  };
  search.oninput = applySearch;
  search.onkeydown = event => {
    if (event.key !== 'Enter') return;
    let match = document.querySelector('#rows .match') ||
      (!state.workspacesCollapsed ? document.querySelector('.tree.match') : null);
    if (!match && state.workspacesCollapsed && document.querySelector('.tree.match')) {
      state.workspacesCollapsed = false;
      render();
      match = document.querySelector('.tree.match');
    }
    if (!match) return;
    const tag = match.closest('.row')?.querySelector('.ref-match');
    (tag || match).scrollIntoView({ block: 'center', inline: 'nearest' });
    (tag?.querySelector('button') || (tag instanceof HTMLButtonElement ? tag : match)).focus({ preventScroll: true });
  };
  applySearch();
}

function bindRefActions(container, data) {
  const branchByRef = new Map(data.branches.map(branch => [branch.ref, branch]));
  container.querySelectorAll('[data-branch-detail]').forEach(element => {
    const branch = branchByRef.get(element.dataset.branchDetail);
    if (branch) element.onclick = () => showDetail('分支操作记录', branchActivityMarkup(data, branch), element);
  });
  container.querySelectorAll('[data-tree-detail]').forEach(element => {
    const tree = data.worktrees[Number(element.dataset.treeDetail)];
    element.onclick = () => openWorkspace(tree, element);
  });
  container.querySelectorAll('[data-tree-marker]').forEach(element => {
    const index = Number(element.dataset.treeMarker);
    element.onclick = () => selectWorkspace(index, true);
  });
  container.querySelectorAll('[data-tree-cleanup]').forEach(element => {
    const tree = data.worktrees[Number(element.dataset.treeCleanup)];
    element.onclick = () => confirmWorktreeCleanup(tree, element);
  });
  container.querySelectorAll('[data-worktree-card]').forEach(card => {
    card.addEventListener('click', event => {
      if (event.target.closest('button, a, input, select, textarea')) return;
      selectWorkspace(Number(card.dataset.worktreeCard), true);
    });
    card.addEventListener('keydown', event => {
      if (event.target !== card || (event.key !== 'Enter' && event.key !== ' ')) return;
      event.preventDefault();
      selectWorkspace(Number(card.dataset.worktreeCard), true);
    });
  });
}

function setNotice(message, error = false) {
  const box = document.querySelector('#notice');
  box.className = message ? 'notice' + (error ? ' error' : '') : '';
  box.textContent = i18n.text(message);
}

function showDetail(title, markup, trigger) {
  const alreadyOpen = detailDialog.open;
  const session = { trigger: alreadyOpen ? detailSession?.trigger : trigger };
  detailSession = session;
  if (alreadyOpen) detailClose.focus({ preventScroll: true });
  detailTitle.textContent = i18n.text(title);
  detailBody.innerHTML = markup;
  i18n.apply(detailDialog);
  detailBody.scrollTop = 0;
  if (!alreadyOpen) detailDialog.showModal();
  return session;
}

detailClose.addEventListener('click', () => detailDialog.close());
detailDialog.addEventListener('click', event => {
  if (event.target !== detailDialog) return;
  const rect = detailDialog.getBoundingClientRect();
  const inside = event.clientX >= rect.left && event.clientX <= rect.right &&
    event.clientY >= rect.top && event.clientY <= rect.bottom;
  if (!inside) detailDialog.close();
});
detailDialog.addEventListener('close', () => {
  if (detailDialog.open) return;
  const trigger = detailSession?.trigger;
  detailSession = null;
  trigger?.focus({ preventScroll: true });
});

function openWorkspace(tree, trigger) {
  if (!tree) return;
  const data = state.data;
  const session = showDetail(i18n.format('worktree.detailsTitle', { name: tree.name }), workspaceDetailMarkup(data, tree), trigger);
  detailBody.querySelector('#jump-head')?.addEventListener('click', () => {
    const head = data.commits.find(commit => commit.id === tree.head);
    if (head) openCommit(head);
  });
  detailBody.querySelector('#copy-chat')?.addEventListener('click', async () => {
    const chat = tree.chats?.find(item => item.id);
    if (!chat) return;
    const link = 'codex://threads/' + encodeURIComponent(chat.id);
    let message = link;
    try {
      await navigator.clipboard.writeText(link);
      message = '已复制最近一条聊天链接。';
    } catch {}
    if (!detailDialog.open || detailSession !== session) return;
    const status = detailBody.querySelector('#copy-chat-status');
    status.hidden = false;
    status.textContent = i18n.text(message);
  });
}

function scrollToLocation(focus = false) {
  const tree = state.data?.worktrees.find(item => item.active);
  if (!tree) return;
  if (state.locatedTreePath !== tree.path) {
    state.locatedTreePath = tree.path;
    render();
  }
  scrollToWorktree(tree.path, focus);
}

function scrollToWorktree(path, focus = false) {
  const index = state.data?.worktrees.findIndex(tree => tree.path === path) ?? -1;
  const tree = state.data?.worktrees[index];
  if (!tree) return;
  const marker = app.querySelector('[data-tree-marker="' + index + '"]');
  if (!marker && tree.head && worktreesForView(state.data).some(item => item.index === index) &&
      commitsForView(state.data).some(commit => commit.id === tree.head)) {
    state.locatedTreePath = path;
    render();
  }
  const row = app.querySelector('[data-tree-marker="' + index + '"]') ||
    app.querySelector('.unattached-worktrees [data-tree-detail="' + index + '"]') ||
    app.querySelector('[data-worktree-card="' + index + '"]');
  if (!row) return;
  row.scrollIntoView({ block: 'center', inline: 'nearest', behavior: 'instant' });
  if (focus) row.focus({ preventScroll: true });
}

async function selectWorkspace(index, focus = false) {
  if (state.loading) return;
  const tree = state.data?.worktrees[index];
  if (!tree) return;
  const ref = checkoutRef(tree);
  const branch = ref ? state.data.branches.find(item => item.ref === ref) : null;
  const branchRef = branch?.ref || '';
  if (detailDialog.open) detailDialog.close();
  if (branchRef !== state.branchRef) {
    const previousPath = state.locatedTreePath;
    const previousSearch = state.search;
    state.locatedTreePath = tree.path;
    state.search = '';
    await refresh({ branchRef, offset: 0 });
    if (state.branchRef !== branchRef) {
      state.locatedTreePath = previousPath;
      state.search = previousSearch;
      render();
      return;
    }
  } else {
    state.locatedTreePath = tree.path;
    state.search = '';
    render();
  }

  if (!app.querySelector('[data-tree-marker="' + index + '"]') && state.workspacesCollapsed) {
    state.workspacesCollapsed = false;
    render();
  }
  scrollToWorktree(tree.path, focus);
}

function confirmWorktreeCleanup(tree, trigger) {
  if (!tree || cleanupBlockedReason(tree)) return;
  const chats = tree.chats || [];
  const branch = tree.branch || (tree.detached ? i18n.text('Detached HEAD') : i18n.text('分支未知'));
  const linkedChats = chats.length
    ? '<p class="cleanup-warning">' + escapeHtml(i18n.format('cleanup.linkedChats', { count: chats.length })) + '</p>' +
      '<ul class="cleanup-chats">' + chats.map(chat => '<li>' + escapeHtml(chatName(chat.name)) + '</li>').join('') + '</ul>'
    : '';
  showDetail('清理工作区', '<dl class="cleanup-details"><div><dt>' + i18n.text('工作区') + '</dt><dd>' + escapeHtml(tree.name) +
    '</dd></div><div><dt>' + i18n.text('分支') + '</dt><dd class="mono">' + escapeHtml(branch) + '</dd></div><div><dt>' +
    i18n.text('本机工作区路径') + '</dt><dd class="mono cleanup-path">' + escapeHtml(tree.path) + '</dd></div></dl>' +
    '<p>' + i18n.text('清理说明') + '</p>' + linkedChats +
    '<div class="dialog-actions"><button class="btn" type="button" data-cleanup-cancel>' + i18n.text('取消') + '</button>' +
    '<button class="btn destructive" type="button" data-cleanup-confirm>' + i18n.text('移除工作区') + '</button></div>' +
    '<p class="cleanup-error" role="alert" hidden></p>', trigger);
  detailBody.querySelector('[data-cleanup-cancel]').onclick = () => detailDialog.close();
  detailBody.querySelector('[data-cleanup-confirm]').onclick = async event => {
    const button = event.currentTarget;
    button.disabled = true;
    button.textContent = i18n.text('正在清理…');
    try {
      await read('remove_worktree', { directory: state.directory, path: tree.path });
      if (state.locatedTreePath === tree.path) state.locatedTreePath = '';
      detailDialog.close();
      await refresh({ branchRef: state.branchRef, offset: 0 });
      setNotice('工作区已清理。');
    } catch (error) {
      const errorBox = detailBody.querySelector('.cleanup-error');
      errorBox.textContent = i18n.text(error.message);
      errorBox.hidden = false;
      button.disabled = false;
      button.textContent = i18n.text('移除工作区');
    }
  };
  detailBody.querySelector('[data-cleanup-confirm]').focus({ preventScroll: true });
}

async function switchToCurrentChat() {
  if (state.loading) return;
  state.manualDirectory = false;
  state.editing = false;
  state.directory = '';
  state.branchRef = '';
  state.search = '';
  state.locatedTreePath = '';
  state.data = null;
  state.loading = true;
  state.error = false;
  state.notice = '';
  render();
  try {
    const context = await read('open_worktree_overview', {});
    seedDirectory = typeof context.cwd === 'string' ? context.cwd : '';
    if (!seedDirectory) {
      state.loading = false;
      state.notice = context.notice || '当前聊天没有可用的本机目录。请选择仓库。';
      state.editing = true;
      render();
      return;
    }
    state.loading = false;
    await refresh({ directory: '', branchRef: '', locate: true });
  } catch (error) {
    state.loading = false;
    state.notice = error.message;
    state.error = true;
    state.editing = true;
    render();
  }
}

async function openCommit(commit, trigger, mergeTrigger = false) {
  const data = state.data;
  const merges = (data.operations?.mainUpdates || []).filter(event => event.oid === commit.id && isMerge(event));
  const showMerge = merges.length || commit.parents.length > 1;
  const lookupMerge = commit.parents.length > 1 && !merges.some(event => event.kind === 'merge' && event.source);
  const summary = showMerge ? mergeDetailMarkup(data, commit, merges) : '';
  const session = showDetail(mergeTrigger ? '合并详情' : '提交详情', commitDetailMarkup(commit, summary), trigger);
  let markup;
  try {
    const files = await read('read_commit_files', { directory: data.root, commit: commit.id, merge: lookupMerge });
    markup = fileList(files);
    if (lookupMerge && files.merges?.length && detailDialog.open && detailSession === session) {
      const found = files.merges.filter(entry => !merges.some(event =>
        event.kind === entry.kind && event.source === entry.source && event.target === entry.target));
      detailBody.querySelector('#commit-merge-info').innerHTML = mergeDetailMarkup(data, commit, [...merges, ...found]);
      i18n.apply(detailBody.querySelector('#commit-merge-info'));
    }
  } catch (error) {
    markup = '<p class="note">' + escapeHtml(error.message) + '</p>';
  }
  if (!detailDialog.open || detailSession !== session) return;
  detailBody.querySelector('#commit-files').innerHTML = markup;
  i18n.apply(detailBody.querySelector('#commit-files'));
}

async function refresh({
  directory = state.directory, branchRef = state.branchRef, offset = 0,
  locate = false, append = false
} = {}) {
  if (state.loading) return;
  const hostDirectory = seedDirectory;
  const previousData = state.data;
  let located = false;
  state.loading = true;
  state.error = false;
  state.notice = '';
  render();
  try {
    const data = await read('read_worktree_overview', {
      ...(directory ? { directory } : {}),
      ...(hostDirectory ? { suggestedDirectory: hostDirectory } : {}),
      branchRef, offset
    });
    if (state.data?.root !== data.root) {
      state.search = '';
      state.locatedTreePath = '';
      if (detailDialog.open) detailDialog.close();
    }
    if (append && previousData?.root === data.root && state.branchRef === branchRef) {
      data.commits = window.mergeHistoryPages(previousData.commits, data.commits);
      data.operations ??= previousData.operations;
    }
    state.data = data;
    state.directory = directory;
    state.branchRef = data.selectedBranch || '';
    state.notice = data.notice || '';
    const active = data.worktrees.find(item => item.active);
    if (locate && active) {
      located = true;
    }
    state.editing = false;
  } catch (error) {
    state.notice = error.message;
    state.error = true;
    state.editing = !state.data || state.editing;
  } finally {
    state.loading = false;
  }
  if (locate && canUseHostContext() && seedDirectory && seedDirectory !== hostDirectory) {
    return refresh({ locate: true, branchRef: '' });
  }
  render();
  if (located) scrollToLocation();
}

const pending = new Map();
let nextId = 0;
let transport;
let seedDirectory = '';

function canUseHostContext() {
  return Boolean(transport && !state.manualDirectory && !state.editing);
}

function rememberHostContext(payload) {
  const data = payload?.structuredContent || payload;
  const cwd = data?.cwd;
  if (typeof cwd !== 'string' || !cwd || cwd.length > 4096 || cwd === seedDirectory) return;
  seedDirectory = cwd;
  if (canUseHostContext() && !state.loading && !state.bootstrapping) {
    refresh({ locate: true });
  }
}

function rpc(method, params) {
  return new Promise((resolve, reject) => {
    const id = ++nextId;
    const timer = setTimeout(() => {
      pending.delete(id);
      reject(new Error('Codex 面板连接超时，请重新打开面板。'));
    }, 24_000);
    pending.set(id, { resolve, reject, timer });
    window.parent.postMessage({ jsonrpc: '2.0', id, method, params }, '*');
  });
}

function parseResult(payload) {
  if (payload?.isError) throw new Error(payload.content?.[0]?.text || '读取失败。');
  if (payload?.structuredContent) return payload.structuredContent;
  if (payload?.content?.[0]?.text) {
    try { return JSON.parse(payload.content[0].text); } catch {}
  }
  if (payload && !payload.content) return payload;
  throw new Error('Codex 没有返回可用的数据。');
}

async function read(name, params) {
  const result = transport === 'legacy' ? await window.openai.callTool(name, params) :
    await rpc('tools/call', { name, arguments: params });
  return parseResult(result);
}

window.addEventListener('message', event => {
  if (event.source !== window.parent) return;
  const message = event.data;
  if (message?.jsonrpc !== '2.0') return;
  const request = pending.get(message.id);
  if (request) {
    pending.delete(message.id);
    clearTimeout(request.timer);
    if (message.error) request.reject(new Error(message.error.message || 'Codex 无法读取数据。'));
    else request.resolve(message.result);
  }
  if (message.method === 'ui/notifications/tool-result') rememberHostContext(message.params);
});

async function start() {
  document.title = i18n.text('Worktree 总览');
  i18n.apply(document.body);
  let appliedLocale = i18n.locale();
  new MutationObserver(() => {
    const nextLocale = i18n.locale();
    document.title = i18n.text('Worktree 总览');
    if (nextLocale !== appliedLocale) {
      appliedLocale = nextLocale;
      render();
      i18n.apply(detailDialog);
    }
  }).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  render();
  setNotice('正在连接 Codex…');
  state.bootstrapping = true;
  try {
    if (window.parent === window && !window.openai?.callTool) {
      setNotice('请从 Codex 打开面板。');
      return;
    }
    try {
  await rpc('ui/initialize', {
        appInfo: { name: 'worktree-overview', version: '0.9.15' },
        appCapabilities: {}, protocolVersion: '2026-01-26'
      });
      transport = 'standard';
      window.parent.postMessage({ jsonrpc: '2.0', method: 'ui/notifications/initialized' }, '*');
    } catch (error) {
      if (typeof window.openai?.callTool !== 'function') throw error;
      rememberHostContext(window.openai.toolOutput);
      transport = 'legacy';
    }
    const context = await read('open_worktree_overview', {});
    seedDirectory = typeof context.cwd === 'string' ? context.cwd : '';
    state.bootstrapping = false;
    if (!seedDirectory) {
      state.notice = context.notice || '没有读到当前聊天的工作目录。请在「仓库」中选择一个本机 Git 仓库。';
      state.error = false;
      state.editing = true;
      render();
      return;
    }
    await refresh({ locate: true });
  } catch (error) {
    state.bootstrapping = false;
    state.notice = error.message;
    state.error = true;
    render();
  }
}
start();
