# Worktree Overview for Codex

**A Codex desktop plugin for understanding local Git branches, commits, worktrees, and the chats using them.**

[English](#english) · [中文](#中文)

---

## English

### First safe prompt

Open the Worktree Overview panel for the current repository and summarize its
branches, commits, and worktrees. Do not remove or modify anything.

### Install from the Community Plugins marketplace

After this contribution is merged, install the catalog and plugin with:

```sh
codex plugin marketplace add openai/community-plugins --ref main \
  --sparse .agents/plugins \
  --sparse plugins/worktree-overview
codex plugin add worktree-overview@community-plugins
```

The plugin requires macOS, Codex CLI, Git, and Node.js 18 or later. It runs a
local MCP server and does not require an account connection or connect to a
separate external service. The server reads local Git state and Codex chat
metadata and returns it to Codex; any data processed by Codex is subject to
your Codex account and provider settings.

**Worktree Overview is a Codex desktop plugin** that places a visual graph of local Git branches, commits, and worktrees in the Codex chat plugin panel. It links Codex chats to worktrees so you can see which workspace a chat uses, which branch it checks out, and how branches reach the main line.

### Features

- Explore local branches, remote-tracking branches, and commit relationships in one graph, with `main` as the default main line.
- See each worktree beside its branch and HEAD commit, with the workspace for the current chat highlighted.
- Keep all worktree cards available while browsing a single branch; click a worktree card or graph marker to switch the plugin's graph view to that worktree's branch.
- Open a worktree card to inspect changed files, its HEAD commit, and linked Codex chats.
- Remove a clean worktree from its card after reviewing a confirmation dialog. The primary worktree, worktrees in use by the current chat or containing its worktree, locked or detached worktrees, and worktrees with changes are protected.
- Inspect merge direction and available local reflog records for branch switches, rebases, and main-line updates.
- The UI follows Codex’s language setting and currently includes Chinese and English. Additional languages can be added as separate locale catalogs.

### Built for Codex

The plugin runs through Codex’s plugin panel and a local MCP server. It is designed for local repositories and local Codex chats in the Codex desktop app. It is not a VS Code extension, a hosted web app, or a GitHub App.

### Install

For a local checkout of the source repository, run:

```sh
git clone https://github.com/jinhefeng/codex-worktree-overview.git
cd codex-worktree-overview
codex plugin marketplace add .
codex plugin add worktree-overview@local-worktree-tools
```

Enable **Worktree Overview** in Codex desktop plugin settings. To enable it only for a project, add this to that repository’s `.codex/config.toml`:

```toml
[plugins."worktree-overview@local-worktree-tools"]
enabled = true
```

Open the plugin panel from a Codex chat in a local project. The plugin uses the directory supplied by the current chat when available. If Codex does not provide a usable directory, choose a local Git repository in the panel.

### Data and limitations

- The plugin reads local Git state, commits, and available reflog entries. Selecting a worktree changes only the plugin's graph view; it does not run `git switch` or change the Codex chat directory.
- After confirmation, the plugin uses the selected worktree's absolute path to verify its Git repository and registration. It runs `git worktree remove` only for a clean, unlocked, branch worktree other than the primary worktree or the worktree used by or containing the current chat's worktree. Git removes the whole worktree directory, including ignored files, and its registration. The branch and its commits are kept.
- It uses the local Codex App Server to read titles and directories of non-archived chats, so it can associate chats with worktrees.
- Reflog entries can expire, be cleaned up, or be absent in a fresh clone. In those cases, activity history may be incomplete while current Git state remains available.
- Merge status is based on Git commit ancestry. Equivalent changes introduced by squash or rebase may still appear as not merged.

### Uninstall

From the Community Plugins marketplace:

```sh
codex plugin remove worktree-overview@community-plugins
codex plugin marketplace remove community-plugins
```

From the source repository's local marketplace:

```sh
codex plugin remove worktree-overview@local-worktree-tools
codex plugin marketplace remove local-worktree-tools
```

---

## 中文

### 首次安全提示词

打开当前仓库的 Worktree 总览面板，概述分支、提交和工作区。不要删除或修改任何内容。

**Worktree 总览是一款 Codex 桌面插件**，在 Codex 聊天旁的插件面板中，用一张提交图展示本机 Git 分支、提交和 worktree。它会关联 Codex 会话，帮助你看清当前聊天在哪个工作区、工作区检出了哪个分支，以及分支如何进入主线。

### 功能

- 在同一张图中查看本地分支、远端跟踪分支和提交关系，默认以 `main` 为主线。
- 将工作区标记放在对应提交和分支旁，并突出显示当前会话的工作区。
- 查看单个分支时仍保留全部工作区卡片；点击卡片或图中的工作区标记，可将插件提交图切换到该工作区的分支。
- 展开工作区卡片查看改动文件、HEAD 提交和关联的 Codex 会话。
- 可以从卡片确认后清理工作区。主工作区、当前聊天工作区及其上层工作区、已锁定、处于游离 HEAD 状态或有未提交改动的工作区受到保护。
- 查看 Git 合并方向，以及本机 reflog 中可读取的分支切换、变基和主线更新记录。
- 界面跟随 Codex 语言设置，提供中文和英文；其他语言可通过独立语言目录扩展。

### 它是 Codex 插件

插件通过 Codex 的插件面板和本地 MCP 服务运行，面向 Codex 桌面端的本机聊天与本机仓库。它不是 VS Code 扩展，也不是独立托管的网站或 GitHub 应用。

### 从 Community Plugins marketplace 安装

此贡献合并后，可以运行以下命令安装：

```sh
codex plugin marketplace add openai/community-plugins --ref main \
  --sparse .agents/plugins \
  --sparse plugins/worktree-overview
codex plugin add worktree-overview@community-plugins
```

需要 macOS、Codex CLI、Git 和 Node.js 18 或更新版本。插件在本机启动 MCP 服务，不需要账号连接，也不连接额外的外部服务。它读取本机 Git 状态和 Codex 聊天元数据并返回给 Codex；Codex 如何处理这些数据取决于你的账号和模型提供方设置。

### 安装

需要 macOS、Codex CLI、Git 和 Node.js 18 或更新版本。在终端运行：

```sh
git clone https://github.com/jinhefeng/codex-worktree-overview.git
cd codex-worktree-overview
codex plugin marketplace add .
codex plugin add worktree-overview@local-worktree-tools
```

在 Codex 桌面端的插件设置中启用 **Worktree Overview**。若希望只在某个项目中启用，可在仓库的 `.codex/config.toml` 添加：

```toml
[plugins."worktree-overview@local-worktree-tools"]
enabled = true
```

从本机项目中的 Codex 聊天打开插件面板。插件优先使用当前聊天提供的目录；如果 Codex 没有提供可用目录，可以在面板中选择 Git 仓库路径。

### 数据与限制

- 选择工作区只切换插件中的提交图视图，不会执行 `git switch`，也不会修改 Codex 聊天目录。
- 确认后，插件用所选工作区的绝对路径核对 Git 仓库归属和注册信息。清理仅适用于干净、未锁定且关联分支的工作区，并排除主工作区、当前聊天工作区及其上层工作区。Git 会移除整个工作区目录（包括被忽略的文件）及其注册信息，保留分支与提交。
- 插件通过 Codex 本机 App Server 读取未归档会话的标题和目录，用于把聊天关联到 worktree。
- 插件在本机通过 MCP stdio 启动，不连接额外的外部服务。它读取的本地数据会返回给 Codex，后续处理遵循你的 Codex 账号与模型提供方设置。
- Git reflog 可能过期、被清理，或在新克隆中不存在；此时历史操作记录可能不完整，但当前 Git 状态仍可查看。
- 合并状态依据 Git 提交祖先关系判断。Squash 或 rebase 后的等价改动可能仍显示为未并入。

### 卸载

从 Community Plugins marketplace 卸载：

```sh
codex plugin remove worktree-overview@community-plugins
codex plugin marketplace remove community-plugins
```

从源码仓库的本地 marketplace 卸载：

```sh
codex plugin remove worktree-overview@local-worktree-tools
codex plugin marketplace remove local-worktree-tools
```
