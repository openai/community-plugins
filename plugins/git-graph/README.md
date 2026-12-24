# Git Graph

Browse local commits, merges, staged and unstaged changes in a native Codex side
panel. Select branches, search history, load older pages, choose merge parents,
and inspect file patches. Selecting a branch only changes the displayed history.
The plugin provides Read and Interactive capabilities; it has no repository
write tools. Version 1.0.11, by [yuyu5333](https://github.com/yuyu5333).

![Illustrative Git Graph preview](assets/preview.svg)

This original SVG illustrates fictional data; it is not a native screenshot.
This is an independent community plugin.

## First safe prompt

After installation, open a persisted local Codex conversation in a trusted
repository and ask:

> Open Git Graph for this conversation's workspace. Use the native plugin panel.
> If the connection or local prerequisites are unavailable, report the exact
> problem and stop. Do not change repositories or settings.

The skill calls `open_graph` with `{}`. The native panel displays its workspace
path and reads its repositories. An unavailable `graph` MCP connection needs a
host reload; installation alone does not establish that an existing conversation
has reconnected. Do not create a new conversation or substitute a browser silently.

## Prerequisites and installation

Known host support is macOS with native Codex MCP app panels, Python 3.9+ as
`python3`, `/usr/bin/git`, and the local `codex` CLI on PATH. Windows and Linux
are unverified. No pip/npm dependencies or build step are needed at runtime.
Use your existing Codex account and host authentication. The plugin adds no
OAuth flow, API key, credential store, or secret requirement.

From a checkout of this community marketplace:

```sh
codex plugin marketplace add /absolute/path/to/community-plugins
codex plugin add git-graph@community-plugins
```

Installation changes the host's plugin registration; keep the checkout stable.
Reload the plugin connection if required by your host, then use the first prompt.
No standalone marketplace installer is bundled in this package. The canonical
Codex manifest is `.codex-plugin/plugin.json` with `.mcp.json`; `plugin.json` and
`mcp.json` preserve the public source's Agent Plugins compatibility format.

## Discovery and use

The conversation panel includes a containing repository and discovers nested
repositories through depth five (workspace depth zero). Duplicate names use
relative paths. Discovery skips symlink directories and exact dependency/cache
names defined in `panel/repositories.py`. Its complete-scan cache covers up to
16 workspaces; freshness is two seconds. Scans have a five-second and 50,000
directory budget. Access errors or exhausted budgets report errors instead of
silently showing partial results. Empty workspaces never use saved repositories.

The default view follows HEAD. Click branch names to include or remove them.
A green dot marks each selection. Choose **All branches** to reset the filter,
then click a branch to see it alone. Shared commits appear once. Upstream
badges compare local refs without fetching. A missing upstream does not rule
out a remote branch.

The graph shows up to 12 lanes. Use the footer arrows or scroll horizontally
over the graph to reveal more. Drag the top edge of the details panel to resize it.
Search includes unloaded history across the selected branches.
Pages contain 12–100 commits. Cursors expire after
30 minutes. The visible panel checks metadata about every five seconds and on
focus. Updates preserve the history currently being read and offer refresh.

Working changes separate HEAD-to-index and index-to-worktree patches, including
untracked files. Commit and tracked patches show up to 450,000 decoded characters;
untracked text reads up to 450,001 bytes. Oversized patches show truncation.
Binary files have no text diff. Large searches may time out. Version 1.0.11 appears
in the footer. Repository content stays in its original language; controls use English.

The separate `open_configured_graph` global entrypoint reads an existing selection
from `~/Library/Application Support/Codex Git Graph/repositories.json`. To create
or replace that selection deliberately, pass explicit repository roots:

```sh
python3 -I -B /absolute/path/to/plugins/git-graph/panel/repositories.py --help
```

Pass repository roots as positional arguments only after deciding which
repositories to save, for example `python3 -I -B /absolute/path/to/plugins/git-graph/panel/repositories.py /absolute/path/to/project`. Regular `open_graph` never writes this selection.

## Data, commands and trust boundary

The stdio MCP server starts isolated Python (`-I -B`). It invokes `/usr/bin/git`
with argument arrays to read local metadata, refs, objects, status, index and
worktree files. It disables optional locks, lazy object downloads, network Git
protocols, fsmonitor and external diff/textconv in patch operations. It does not
stage, commit, checkout, reset, fetch, or alter Git history. Use trusted local
repositories: a repository's configuration, object complexity, large files and
local executable environment are not a sandbox boundary.

Workspace resolution starts `codex app-server --stdio` and calls `thread/read`
with `includeTurns:false`, retaining only cwd. It neither requests conversation
turns nor reads raw session files. A persisted local thread and working CLI are
required. The CLI follows the host's normal authentication and may perform its
normal host activity; the plugin itself has no remote API calls or telemetry.
The native UI declares empty external resource/connect domains. Git data is
returned in MCP app metadata for the panel, with empty model-visible content;
the Codex host still transports that metadata. Review screenshots before sharing.

Normal native use reads plugin assets, conversation cwd metadata, repositories,
and optionally saved selection. It writes no repository or selection files.
Explicit configuration writes the saved selection atomically. No secrets are
stored by the plugin. Missing metadata, invalid selections, stale cursors, path
validation errors and unreadable repositories yield visible errors; internal
protocol exceptions omit raw exception details. Some user-facing validation
errors include local paths; keep diagnostics private.

A separate browser viewer is opt-in only. It binds loopback, uses a random
per-service token for health/stop and validates Host/Origin for reads; this is a local convenience
boundary, not protection from malicious software on the same account. Explicit
browser use creates local service state and logs under `~/Library/Caches/codex-git-graph` on macOS (or an explicitly
configured `GIT_GRAPH_STATE_DIR`),
starts a background Python process, and must be stopped with the launcher's
`stop` command. Use only the Codex in-app browser (`iab`). Never fall back to it
when the native panel fails unless the user requests it. See
`python3 -I -B /absolute/path/to/plugins/git-graph/viewer/launch.py --help`.

## Verification and license

From the marketplace root, run `npm run test:git-graph` (Node 22.19+,
Python 3.9+, `/usr/bin/git`). The [companion test guide](../../tests/git-graph/README.md)
describes package, Python, stdio E2E, rendering contracts and security coverage.
Synthetic tests do not qualify native desktop rendering or other operating systems.

[MIT](LICENSE), copyright 2026 yuyu5333. Runtime code, icon and illustrative
preview originate from the author's public
[codex-git-graph v1.0.11](https://github.com/yuyu5333/codex-git-graph/tree/20fb7024455af928d453bf3efc9807d5b445a306).
No third-party dependencies or vendored assets are bundled. Git, Python and
Codex are external dependencies under their own licenses.
