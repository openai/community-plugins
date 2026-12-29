# GitKB for Codex

GitKB is the knowledge layer for your agents. It keeps a project's tasks, specs and decisions as versioned Markdown documents beside the code, so Codex starts each task knowing what earlier sessions, and your other agents, already worked out.

It is a companion to Git, built for knowledge instead of code: documents have history, diffs and three-way merges, they link to each other and to commits, and they stay on your machine unless you choose to sync them.

## First Value

Install the plugin, then give the project a knowledge base, once per repository:

```bash
git-kb init
```

That writes a `.kb/` directory in the repository. It needs no account and contacts nothing. Start a new Codex task. A safe first prompt, which only reads:

```text
Show the GitKB board and tell me what is in flight.
```

More to try:

- "Write a task for adding rate limiting to the API, with acceptance criteria."
- "Pick up the active task and tell me what is left."
- "Record why we chose Postgres over SQLite as a decision."

Start a new task later and ask what is in flight. The answer comes from the documents, not from a transcript.

## Code questions

GitKB also keeps a call graph of the repository, and it works before `git-kb init`:

- "What calls `authenticate()`?"
- "What's the blast radius of changing `src/auth.rs`?"

Codex uses `git-kb code symbols`, `callers`, `callees`, `impact` and `dead` with `--json`, or the matching `gitkb-code` MCP tools. Raw text search remains right for exact strings, logs, config and generated output.

## Prerequisites

Install GitKB:

```bash
brew install gitkb/tap/gitkb
# or
curl -fsSL https://get.gitkb.com/install.sh | bash
```

The plugin needs `git-kb` on `PATH`: it runs every hook and the core MCP
server.

**MCP servers.** The code and semantic MCP servers need GitKB 1.0.0 or later
with its `git-kb code` and `git-kb semantic` extensions (the `git-kb-code` and
`git-kb-semantic` programs). From 1.0.0 the install script adds both. With an
install of `git-kb` alone, put them on `PATH` beside it from the release's
`gitkb-code-<platform>.tar.gz` and `gitkb-semantic-<platform>.tar.gz`. A
missing extension's MCP server does not start, and Codex can still guide
installation from the bundled skill. The core `gitkb` server starts only in a
project that ran `git-kb init`; see [When something is missing](#when-something-is-missing).

**Hooks.** Every hook runs `git-kb hook codex`. What the code-search guidance
events (`SessionStart`, `UserPromptSubmit`, `PostToolUse`) do depends on the
installed core:

- GitKB 0.2.19: `git-kb hook codex` still has its own built-in guidance.
- GitKB 1.0.0: these three events are silent and never block.
- A release with gitkb/gitkb-core#1767, plus `git-kb-code`: the guidance comes
  from the extension. Without the extension these events are silent and never
  block.
- No `git-kb` on `PATH`: every hook command fails to start, and Codex reports
  the failure. Install `git-kb` first.

## Optional Full KB Setup

When you want persistent tasks, project knowledge, sync, or the full repo-local Codex assets, initialize GitKB in the repo:

```bash
git-kb init
git-kb init codex
```

`git-kb init codex` remains the source of truth for canonical repo-local GitKB Codex assets. This marketplace plugin is a thin wrapper that delegates hooks to `git-kb hook codex`.

## What This Plugin Ships

- a knowledge skill for the working habit, and a focused code-intelligence skill;
- Codex lifecycle hooks that call `git-kb hook codex`: safety checks on
  `PreToolUse` and `PermissionRequest`, and code-search guidance on
  `SessionStart`, `UserPromptSubmit` and `PostToolUse`, which core forwards to
  `git-kb-code`;
- MCP configuration for `git-kb mcp`, `git-kb-code mcp` and `git-kb-semantic mcp`;
- inherited session activity context for the MCP process;
- no vendored copy of the full canonical `git-kb init codex` skill set.

## What the hooks block

On `PreToolUse` and `PermissionRequest`, for the `Bash` tool only, `git-kb hook
codex` reads the command Codex is about to run and denies four kinds, with the
reason shown to Codex:

| Command | Why it is denied |
|---|---|
| `git push --force` or `-f` | Use `--force-with-lease` instead. |
| `git reset --hard` | It discards local work. |
| `git clean` with a force flag | It removes untracked work. |
| Recursive `rm` of `/`, `.` or the current tree | It removes the tree. |

Every other command passes with no output. The check reads the command text and
nothing else: it does not run the command, read files, or call the network. If
the hook itself fails, it prints nothing, so it never blocks a tool call by
accident. To run a denied command, run it yourself in a terminal, or uninstall
the plugin.

`SessionStart`, `UserPromptSubmit` and `PostToolUse` only add guidance text to
the session. They cannot deny anything.

## Permissions and data

- **Runs:** `git-kb hook codex`, `git-kb mcp`, `git-kb-code mcp` and
  `git-kb-semantic mcp`, all from your `PATH`. The plugin ships no executable
  and downloads nothing.
- **Reads:** source files in the repository you open, to build the code index,
  and the documents in its `.kb/` directory.
- **Writes:** the code index and knowledge-base documents under the
  repository's `.kb/` directory. Nothing outside the repository.
- **Network:** none for hooks or code intelligence. The knowledge base talks to
  a remote only if the project configured one with `git-kb remote add`, and
  only when a sync command runs. `git-kb semantic init` downloads an embedding
  model, and only when you run it.
- **Authentication:** none to install or use the plugin. A project that syncs
  its knowledge base uses the token that project configured for `git-kb`. The
  plugin does not read, store or forward it.
- **Telemetry:** none from the plugin.

## When something is missing

- **No `git-kb` on `PATH`:** every hook command and MCP server fails to start,
  and Codex reports each failure. Nothing is blocked and nothing is denied.
  Install `git-kb`, then start a new task.
- **No knowledge base in the project** (`git-kb init` was never run): the
  `gitkb` MCP server exits with `No gitkb knowledge base found`, and Codex
  reports that one server as failed. The `gitkb-code` server and the
  `git-kb code` commands still work.
- **`git-kb` without its extensions:** the `gitkb-code` and `gitkb-semantic`
  servers do not start. The skill tells Codex to use text search and to offer
  the install step.
- **A stale or empty code index:** queries return nothing for code that exists.
  The skill tells Codex to run `git-kb code doctor --json` and
  `git-kb code index`.

## ATC Session Activity

When Codex runs through an ATC shim, the plugin forwards the parent's six
`SESSION_ACTIVITY_*` settings to `git-kb mcp`. It also forwards `ATC_ROOT` and
`ATC_CONFIG` when set, so the activity sink uses the same registry as the shim.
Codex filters the MCP environment; installing a newer `git-kb` or `atc` binary
alone does not update this plugin launch configuration.

Install the updated plugin (`0.1.3`) from your marketplace and restart or resume
Codex through the ATC shim to start a new MCP process. Existing MCP processes keep
the environment with which they started. Previously omitted activity records
are not backfilled by this update.

The configuration forwards variable names rather than fixed session values.
Without parent activity context, GitKB keeps its normal behavior. The plugin does
not forward API credentials, generic provider thread IDs, or a global ATC session
ID as a substitute for the activity contract.

## Documentation

- [Getting Started](https://gitkb.com/docs/getting-started/quick-start/)
- [Code Intelligence](https://gitkb.com/docs/core-concepts/code-intelligence/)
- [MCP Setup](https://gitkb.com/docs/getting-started/mcp-setup/)

## License

MIT
