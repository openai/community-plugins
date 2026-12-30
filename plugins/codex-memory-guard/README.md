# Codex RAM Guard

Find duplicate MCP servers and trim idle RAM on Windows without closing your Codex chats.

Formerly **Codex Memory Guard**. The plugin ID stays `codex-memory-guard`.

## Install from this marketplace

```shell
codex plugin marketplace add openai/community-plugins
codex plugin add codex-memory-guard@community-plugins
```

From the repository root, run `npm run test:codex-memory-guard` for the package, privacy, runtime and integration tests. The Windows-only checks need a Windows host. This package retains its upstream MIT license. The [source release](https://github.com/DZRWorks/codex-memory-guard/releases/latest) includes the standalone distribution and full changelog.

## First run

Install the plugin from its marketplace in Codex and start a new local conversation. Python 3.11 or later is required. Ask **“Use Codex RAM Guard to report aggregate memory use only. Do not edit settings or stop processes.”**

From this bundle directory you can also run

```shell
python scripts/codex_memory_guard.py audit --share
python scripts/codex_memory_guard.py watch status
```

If Python is unavailable or the host blocks process inspection, stop and report the missing requirement. Do not bypass execution policies or elevated permissions. A missing or disabled installation cannot run an automatic desktop session.

## Optional monitoring

Installing the skill does not schedule a task. On a packaged Windows desktop, explicitly request monitoring to register a per-user launch trigger. Windows may require approval for task registration. The watcher itself must not run elevated. Working-set trimming is a separate opt-in. It can slow the first call after an idle period. Automatic desktop cleanup does not terminate tools. Manual `reap --apply` and `watch start --apply` can interrupt live tools.

## Permissions and local data

No API keys or login are needed for diagnostics. Audits read local process metadata, memory counters and Codex configuration. Detailed results and configuration backups can contain sensitive local information. Share only reviewed aggregate output. Monitoring settings, local state, logs, the optional launcher and temporary files are stored in the Codex profile. A per-user task can launch the watcher on Windows. Optional launcher edits affect Codex configuration. The optional multiplexer listens on loopback, shares a tool between clients and stores private state locally.

The core audit and monitor do not send reports to a server. If explicitly requested, package installation can contact npm. Configured tools can contact their own providers. Do not use a shared backend for unrelated credentials or separate browser contexts. Disable the launch task from the same installed copy before removing it through Codex.

[Source](https://github.com/DZRWorks/codex-memory-guard) · [Setup and removal](https://github.com/DZRWorks/codex-memory-guard/blob/main/docs/guide.md) · [Privacy](https://github.com/DZRWorks/codex-memory-guard/blob/main/PRIVACY.md) · [Support](https://github.com/DZRWorks/codex-memory-guard/blob/main/SUPPORT.md) · [MIT](LICENSE)
