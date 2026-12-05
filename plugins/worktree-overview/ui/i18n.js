'use strict';

(() => {
  const english = {
    'Worktree 总览': 'Worktree Overview',
    '关闭': 'Close',
    '仓库或 worktree 的本机路径': 'Local repository or worktree path',
    '打开仓库': 'Open repository', '相对主线的提交数': 'Commits ahead / behind main',
    '分支未知': 'Unknown branch', '无改动': 'No changes', '状态未知': 'Status unknown', '当前': 'Current',
    '暂无提交': 'No commits yet', '工作区干净': 'Clean', '工作区不可用': 'Worktree unavailable',
    '工作区状态未知': 'Worktree status unknown', '当前聊天': 'Current chat',
    '主工作区': 'Primary worktree', '已锁定': 'Locked', '会话索引不可用': 'Chat index unavailable',
    '暂无关联会话': 'No linked chats', '详情': 'Details', '在图中定位': 'Locate in graph',
    '正在查看': 'Viewing', '清理': 'Clean', '清理工作区': 'Remove worktree',
    '点击卡片切换插件视图': 'Click this card to switch the plugin view',
    '移除工作区': 'Remove worktree', '正在清理…': 'Removing…', '工作区已清理。': 'Worktree removed.', '取消': 'Cancel',
    '不能清理主工作区。': 'The primary worktree cannot be removed.', '当前聊天正在使用此工作区。': 'This worktree is used by the current chat.',
    '不能清理包含当前聊天工作区的目录。': 'This directory contains the repository used by the current chat and cannot be removed.',
    '游离 HEAD 工作区不能直接清理；请先将提交保存在分支上。': 'A detached worktree cannot be removed safely. Save any commits on a branch first.',
    '工作区已锁定，无法清理。': 'Unlock this worktree before removing it.', '无法确认工作区是否干净。': 'Could not verify that this worktree is clean.',
    '请先处理未提交改动，再清理工作区。': 'Commit or discard changes before removing this worktree.',
    '工作区路径无效。': 'Invalid worktree path.', '这个工作区不属于当前仓库，未执行清理。': 'This worktree does not belong to the selected repository. Nothing was removed.',
    '此工作区目录已不存在；未清理 Git 元数据。': 'This worktree directory is already missing. Git metadata was not pruned.',
    '工作区目录不可用，未执行清理。': 'The worktree directory is unavailable. Nothing was removed.',
    '工作区路径已变化，未执行清理。': 'The worktree path changed. Nothing was removed.',
    '工作区不再属于当前仓库，未执行清理。': 'This worktree no longer belongs to the selected repository. Nothing was removed.',
    '无法重新验证工作区归属，未执行清理。': 'Could not revalidate the worktree. Nothing was removed.',
    '工作区包含未提交改动，未执行清理。': 'The worktree has uncommitted changes. Nothing was removed.',
    'Git 拒绝清理此工作区。请检查目录是否包含忽略文件或其他内容。': 'Git refused to remove this worktree. Check for ignored files or other contents.',
    '移除目录和 Git 工作区注册信息；保留分支。': 'Remove the directory and Git worktree registration; keep the branch.',
    '清理说明': 'Git will remove the entire worktree directory, including ignored files, and its registration. The branch and commits will remain.',
    '本次操作失败：': 'This operation failed: ',
    '当前会话': 'Current chat', '主线': 'Main line', '远端跟踪': 'Remote tracking', '已检出': 'Checked out',
    '查看操作记录': 'View activity', '检出': 'Checks out', 'HEAD 未显示': 'HEAD not shown', '分支与工作区': 'Branches and worktrees',
    '当前图中没有 HEAD 节点': 'No HEAD commits in this graph',
    '当前图中没有 HEAD 节点的工作区': 'Worktrees whose HEAD commits are not in this graph',
    '无提交说明': 'No commit message', '这个分支范围内暂无提交。': 'No commits in this branch history.',
    '这里暂无改动文件。': 'No changed files.', '已暂存': 'Staged', '未暂存': 'Unstaged', '未跟踪': 'Untracked',
    '冲突': 'Conflicts', '无法读取工作区改动。': 'Could not read worktree changes.', '工作区': 'Worktrees',
    'Codex 聊天': 'Codex chats', '当前无法读取本机聊天索引。': 'The local chat index is unavailable.',
    '这个目录暂无匹配的聊天。': 'No matching chats in this directory.',
    '聊天索引已读取到 2,000 个活跃会话；更早的会话可能未显示。': 'The index contains up to 2,000 active chats; older chats may not appear.',
    '复制聊天链接': 'Copy chat link', '修改的文件': 'Changed files', '正在读取…': 'Loading…',
    '快进合并': 'Fast-forward', '合并': 'Merge', '远端跟踪更新': 'Remote-tracking update',
    '主线引用更新': 'Main ref update', '快进': 'Fast-forward', '合并提交': 'Merge commit',
    '查看合并方向': 'View merge direction', '操作明细': 'Raw Git activity', '来源分支未知': 'Unknown source branch',
    '目标分支未知': 'Unknown target branch', '同次进入的其他分支 · ': 'Other branches included in the same update · ',
    '进入主线': 'Into mainline', '当前检出': 'Current checkouts',
    '该提交的父提交': 'Commit parents', '第一父提交': 'First parent', '父提交 ': 'Parent ', '合并方向': 'Merge direction',
    '现有 Git 记录无法确认完整的分支名称。': 'The available Git records do not confirm the full branch names.',
    '下面是可确认的父提交。': 'The confirmed commit parents are shown below.', '提交 ': 'Commit ',
    '变基': 'Rebase', '工作区切换': 'Worktree switch', '切换与变基': 'Switch and rebase',
    '操作过程 ': 'Activity ', '从早到晚': 'Oldest to newest',
    '本次没有读取到 Git 操作日志。': 'No Git activity was read.', '本机检测到远端跟踪分支更新': 'A remote-tracking branch update was detected locally',
    '合并状态未知': 'Merge status unknown', '这是用于比较的主线。查看「Git 操作记录」可以浏览它的更新。': 'This is the comparison branch. Open “Git activity” to review its updates.',
    '直接并入 ': 'Merged directly into ', '未并入 ': 'Not merged into ', '已并入 ': 'Merged into ',
    '当前没有工作区检出这条分支。': 'No worktree currently checks out this branch.',
    '这是一个远端跟踪分支。': 'This is a remote-tracking branch.',
    '工作区切换记录按本地分支显示。': 'Worktree switch history is shown under local branches.',
    '已读取的本机日志里没有找到这条分支的操作记录。': 'No activity for this branch was found in the available local logs.',
    '本机没有可读的主线更新日志。': 'No readable local mainline update log is available.',
    '操作按时间从早到晚排列。': 'Activity is listed from oldest to newest.',
    '当前没有可展示的主线更新或工作区切换记录。': 'There are no mainline updates or worktree switches to show.',
    '切换到当前聊天': 'Switch to current chat',
    '本机 Git 仓库': 'Local Git repository', '选择仓库': 'Choose repository', '仓库': 'Repository', '刷新': 'Refresh',
    '请输入仓库或 worktree 的本机路径。': 'Enter a local repository or worktree path.', '正在读取工作区…': 'Reading worktrees…',
    '未找到 main 或可识别的主线，无法判断合并状态': 'No main or recognizable base branch was found; merge status is unavailable',
    '无法判断合并状态：': 'Could not determine merge status: ', '合并状态暂不可用': 'Merge status is temporarily unavailable',
    '当前未检测到该分支头已并入 ': 'This branch tip is not in ', '历史中': ' history',
    ' 个提交不在 ': ' commits are outside ', ' 历史中': ' history',
    ' 个本地分支 · ': ' local branches · ', ' 个远端跟踪分支': ' remote-tracking branches',
    ' 个未并入主线': ' not merged into main',
    '加载更早提交': 'Load older commits', '展开': 'Expand', '收起': 'Collapse', '均无未提交改动': 'All worktrees are clean',
    '当前分支没有关联工作区。': 'No worktrees are linked to this branch.', '提交历史': 'Commit history', '提交图': 'Commit graph',
    '找工作区、提交或 SHA': 'Find a worktree, commit, or SHA', '搜索提交和工作区': 'Search commits and worktrees',
    '分支': 'Branch', '全部分支': 'All branches', '筛选分支': 'Filter branches', '全部': 'All',
    'Git 操作记录': 'Git activity', '图': 'Graph', '提交': 'Commit', 'SHA · 日期': 'SHA · Date',
    '没有匹配的本地分支或远端跟踪分支。': 'No matching local or remote-tracking branch.',
    '此提交的分支与工作区': 'Branches and worktrees at this commit', '分支操作记录': 'Branch activity',
    '工作区详情 · ': 'Worktree details · ', '已复制最近一条聊天链接。': 'Copied the latest chat link.',
    '合并详情': 'Merge details', '提交详情': 'Commit details', 'Codex 面板连接超时，请重新打开面板。': 'The Codex panel connection timed out. Reopen the panel.',
    '读取失败。': 'Could not read data.', 'Codex 没有返回可用的数据。': 'Codex returned no usable data.',
    'Codex 无法读取数据。': 'Codex could not read the data.', '正在连接 Codex…': 'Connecting to Codex…',
    '请从 Codex 打开面板。': 'Open this panel from Codex.',
    '当前聊天没有可用的本机目录。请选择仓库。': 'No local directory is available for this chat. Choose a repository.',
    'Codex 已提供项目标识，但项目索引中没有唯一匹配的本机仓库。请在「仓库」中选择本机 Git 仓库。': 'Codex provided a project ID, but it did not match one local repository. Choose a local Git repository from “Repository”.',
    'Codex 没有向插件提供当前目录或项目标识。请在「仓库」中选择本机 Git 仓库。': 'Codex did not provide a local directory or project ID. Choose a local Git repository from “Repository”.',
    'Codex 没有向插件提供当前目录或可匹配的项目标识。请在「仓库」中选择本机 Git 仓库。': 'Codex did not provide a local directory or a matching project ID. Choose a local Git repository from “Repository”.',
    '当前聊天目录无法读取为本机 Git 仓库。请使用「仓库」选择一个本机 Git 仓库。': 'The current chat directory is not a readable local Git repository. Choose one from “Repository”.',
    '请填写仓库或 worktree 的绝对路径。': 'Enter an absolute path to a repository or worktree.',
    '这个目录无法读取为 Git 工作区。请检查路径和访问权限。': 'This directory is not a readable Git worktree. Check the path and access permissions.',
    '没有可用主线': 'No comparison branch is available', 'Git 无法判断提交关系': 'Git could not determine the commit relationship',
    '仓库历史不完整': 'The repository history is incomplete', '无法计算提交数': 'Could not calculate the commit count',
    '提交 ID 无效。': 'Invalid commit ID.', '未知工具。': 'Unknown tool.', '未知页面。': 'Unknown page.',
    'Worktree 总览读取失败。': 'Worktree Overview could not read the repository.', '未命名聊天': 'Unnamed chat',
    '没有读到当前聊天的工作目录。请在「仓库」中选择一个本机 Git 仓库。': 'No local working directory was found for this chat. Choose a local Git repository from “Repository”.',
    '当前会话没有向插件提供本机目录。项目中即使配置了目录，插件也可能拿不到该路径。请在「仓库」中选择或输入本机 Git 仓库路径。': 'This chat did not provide a local directory to the plugin. A project may have a configured folder that the plugin cannot pass through. Choose or enter a local Git repository path from “Repository”.',
    '仓库路径无效。': 'Invalid repository path.',
    '请先刷新仓库，再选择提交。': 'Refresh the repository before selecting a commit.',
    'Git 读取失败。仓库可能已移动，或者读取超时。': 'Git could not read the repository. It may have moved or the request timed out.',
    '本机工作区路径': 'Local worktree path', '更新于 ': 'Updated ', '远端': 'Remote', '本地': 'Local',
    ' · 远端': ' · remote', ' · 本地': ' · local', '· 日期': '· Date', '主线：': 'Main line: ',
    '会话': 'Chat', 'Detached HEAD': 'Detached HEAD'
  };

  // Each locale owns its copy. Add locale-specific catalogs and message templates
  // here; missing entries in a new locale fall back to English.
  const catalogs = {
    en: english,
    'zh-CN': { 'Detached HEAD': '游离 HEAD' }
  };

  const messages = {
    en: {
      'count.changes': ({ count }) => `${count} ${count === 1 ? 'change' : 'changes'}`,
      'count.fileChanges': ({ count }) => `${count} ${count === 1 ? 'file changed' : 'files changed'}`,
      'timestamp.updated': ({ date }) => `Updated ${date}`,
      'worktree.detailsTitle': ({ name }) => `Worktree details · ${name}`,
      'cleanup.linkedChats': ({ count }) => `${count} linked ${count === 1 ? 'chat may' : 'chats may'} no longer be able to use this directory.`,
      'commit.refsAtCommit': ({ count }) => `View ${count} branches and worktrees at this commit`,
      'files.showing': ({ shown, total }) => `Showing ${shown} of ${total} files.`,
      'merge.otherBranches': ({ branches }) => `Other branches included in the same update · ${branches}`,
      'activity.rebase': ({ branch, onto }) => `Rebase ${branch} onto ${onto}`,
      'activity.switchWorktree': ({ from, to }) => `Switch worktree from ${from} to ${to}`,
      'activity.reflogNotice': () => 'Local Git reflog. Entries may expire or be removed by Git.',
      'activity.reflogIncomplete': () => 'Some mainline records could not be read.',
      'branch.mergedInto': ({ target }) => `Merged into ${target}`,
      'branch.notMergedInto': ({ target }) => `Not merged into ${target}`,
      'branch.remoteTrackingUpdate': () => 'A remote-tracking branch update was detected locally',
      'branch.mergedDirectly': ({ target }) => `Merged directly into ${target}`,
      'branch.mergedAlongside': ({ target, source }) => `Merged into ${target} along with ${source}`,
      'branch.tipEntered': ({ target }) => `This branch tip entered ${target} in this update`,
      'branch.mergedIntoNoTime': ({ target }) => `Merged into ${target}; the available local logs do not confirm when it entered.`,
      'branch.commitsOutsideMain': ({ count, target }) => `${count} commits are outside ${target} history`,
      'branch.mergeUnknown': ({ reason }) => `Could not determine merge status: ${reason}`,
      'branch.tipNotInMain': ({ target }) => `This branch tip is not in ${target}`,
      'branch.mainlineSummary': ({ name, local, remote, unmerged }) =>
        `Main line: ${name} · ${local} local · ${remote} remote${unmerged ? ` · ${unmerged} unmerged` : ''}`,
      'activity.branchHeadsIncluded': ({ branches }) => `Branch heads included in the same update · ${branches}`,
      'worktrees.withChanges': ({ count }) => `${count} ${count === 1 ? 'worktree' : 'worktrees'} with changes`,
      'search.matches': ({ count }) => `${count} ${count === 1 ? 'match' : 'matches'}`,
      'search.summary': ({ worktrees, loaded, commits, supplemental, main }) =>
        `${worktrees} ${worktrees === 1 ? 'worktree' : 'worktrees'} · ${loaded ? 'Loaded ' : ''}${commits} ${commits === 1 ? 'commit' : 'commits'}` +
        (supplemental ? ` · ${supplemental} supplemental ${supplemental === 1 ? 'HEAD' : 'HEADs'}` : '') +
        (main ? ` · Main line ${main}` : '')
    },
    'zh-CN': {
      'count.changes': ({ count }) => `${count} 个改动`,
      'count.fileChanges': ({ count }) => `${count} 个文件有改动`,
      'timestamp.updated': ({ date }) => `更新于 ${date}`,
      'worktree.detailsTitle': ({ name }) => `工作区详情 · ${name}`,
      'cleanup.linkedChats': ({ count }) => `有 ${count} 个关联会话，清理后这些会话可能无法再使用此目录。`,
      'commit.refsAtCommit': ({ count }) => `查看此提交的 ${count} 个分支和工作区`,
      'files.showing': ({ shown, total }) => `显示前 ${shown} 个文件，共 ${total} 个。`,
      'merge.otherBranches': ({ branches }) => `同次进入的其他分支 · ${branches}`,
      'activity.rebase': ({ branch, onto }) => `将 ${branch} 的提交接到 ${onto} 之后`,
      'activity.switchWorktree': ({ from, to }) => `工作区从 ${from} 切换到 ${to}`,
      'activity.reflogNotice': () => '读取本机 Git reflog；记录可能过期或被 Git 清理。',
      'activity.reflogIncomplete': () => '部分主线记录无法读取。',
      'branch.mergedInto': ({ target }) => `已并入 ${target}`,
      'branch.notMergedInto': ({ target }) => `未并入 ${target}`,
      'branch.remoteTrackingUpdate': () => '本机检测到远端跟踪分支更新',
      'branch.mergedDirectly': ({ target }) => `直接并入 ${target}`,
      'branch.mergedAlongside': ({ target, source }) => `随 ${source} 一起进入 ${target}`,
      'branch.tipEntered': ({ target }) => `当前分支头的提交在这次更新中进入 ${target}`,
      'branch.mergedIntoNoTime': ({ target }) => `已并入 ${target}，在已读取的本机日志里未能确认进入时间。`,
      'branch.commitsOutsideMain': ({ count, target }) => `有 ${count} 个提交不在 ${target} 历史中`,
      'branch.mergeUnknown': ({ reason }) => `无法判断合并状态：${reason}`,
      'branch.tipNotInMain': ({ target }) => `当前未检测到该分支头已并入 ${target}`,
      'branch.mainlineSummary': ({ name, local, remote, unmerged }) =>
        `主线：${name} · 本地 ${local} · 远端 ${remote}${unmerged ? ` · 未并入 ${unmerged}` : ''}`,
      'activity.branchHeadsIncluded': ({ branches }) => `同次进入的分支头 · ${branches}`,
      'worktrees.withChanges': ({ count }) => `${count} 个有改动`,
      'search.matches': ({ count }) => `${count} 条匹配`,
      'search.summary': ({ worktrees, loaded, commits, supplemental, main }) =>
        `${worktrees} 个工作区 · ${loaded ? '已加载 ' : ''}${commits} 条提交` +
        (supplemental ? ` · 补充 ${supplemental} 个 HEAD` : '') +
        (main ? ` · 主线 ${main}` : '')
    }
  };

  function locale() {
    const hostLocale = document.documentElement.lang || navigator.language || 'zh-CN';
    return hostLocale;
  }

  function language() {
    const hostLocale = locale().toLowerCase().replace('_', '-');
    if (hostLocale.startsWith('zh')) return 'zh-CN';
    const base = hostLocale.split('-')[0];
    return Object.hasOwn(catalogs, hostLocale) ? hostLocale : Object.hasOwn(catalogs, base) ? base : 'en';
  }

  function format(key, values = {}) {
    const message = messages[language()]?.[key] ?? messages.en[key];
    if (typeof message === 'function') return message(values);
    return typeof message === 'string' ? message.replace(/\{(\w+)\}/g, (_, name) => String(values[name] ?? '')) : key;
  }

  function list(values) {
    try { return new Intl.ListFormat(language(), { style: 'long', type: 'conjunction' }).format(values); }
    catch { return values.join(', '); }
  }

  function text(value) {
    const source = String(value ?? '');
    const selectedLanguage = language();
    const table = catalogs[selectedLanguage] || catalogs.en;
    if (Object.hasOwn(table, source)) return table[source];
    const match = source.match(/^(\s*)([\s\S]*?)(\s*)$/);
    const [, leading, core, trailing] = match;
    const translated = Object.hasOwn(table, core) ? table[core] : selectedLanguage === 'zh-CN' ? core : (english[core] ?? core);
    return leading + translated + trailing;
  }

  function apply(root) {
    if (!root) return;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (!node.nodeValue.trim()) continue;
      if (node.parentElement?.closest('.truncate, .subject, .path, .hash, .chat a, .repo-name')) continue;
      node.nodeValue = text(node.nodeValue);
    }
    const attrs = ['title', 'aria-label', 'placeholder', 'aria-description'];
    for (const element of root.querySelectorAll?.('*') || []) {
      for (const name of attrs) {
        if (element.hasAttribute(name)) element.setAttribute(name, text(element.getAttribute(name)));
      }
    }
    if (root instanceof Element) {
      for (const name of attrs) {
        if (root.hasAttribute(name)) root.setAttribute(name, text(root.getAttribute(name)));
      }
    }
  }

  window.WorktreeI18n = { locale, language, format, list, text, apply };
})();
