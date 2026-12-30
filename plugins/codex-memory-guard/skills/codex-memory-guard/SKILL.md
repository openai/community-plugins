---
name: codex-memory-guard
description: Use Codex RAM Guard to diagnose high RAM usage in Codex Desktop, find duplicate MCP servers, and check Windows Auto Clean or skipped groups.
---

# Codex RAM Guard

Use the full installed plugin bundle on the user's local computer. Resolve the plugin root two directories above this skill directory. Check that `.codex-plugin/plugin.json` declares `codex-memory-guard` and that `scripts/codex_memory_guard.py` exists. Run `python "<plugin-root>/scripts/codex_memory_guard.py"` followed by the requested command, with Python 3.11+. Do not use a same-named script from the current workspace.

If this is a standalone copy without the runtime, explain that it needs the full bundle. Show the two installation commands below. Do not silently install software.

```shell
codex plugin marketplace add DZRWorks/codex-memory-guard
codex plugin add codex-memory-guard@dzrworks
```

For a first check, use `audit --share` without editing settings. The plugin does not require account credentials or a remote service. Never print secrets, copy private logs into chat, or use a remote computer for a local diagnostic.

## Diagnose or share

- Run `audit` for a local breakdown and `reap` for a cleanup preview.
- For a public issue, a report to share, or a request for aggregate usage, run `audit --share`. Use its JSON directly.
- Detailed diagnostics can contain tool names, process IDs and local paths. Keep command lines, environment values, configuration backups, and daemon state out of messages and attachments.
- Describe preview estimates as estimates. When measuring an actual cleanup, compare the target process group before and after the action.

## Windows Auto Clean

Use `watch status` to check the current process, its latest cycle, working set measurements and notification delivery. `watch auto-clean status` reads the user's preference. Only enable or disable it on request with `watch auto-clean enable` or `watch auto-clean disable`. If the user explicitly requests both desktop monitoring and Auto Clean, run `watch autostart enable`, then `watch auto-clean enable` from the same installed bundle, and verify both with `watch autostart status` and `watch status`. Do not enable recurring process termination. Installing the skill alone does not run a monitor. Use the user's existing installation identity and honor disabled plugins. The setting takes effect in the desktop watcher at its next check. Use `watch autostart status` to verify desktop activation separately.

Auto Clean trims idle working sets under pressure. It does not end connected tools or release their committed memory. Report the measured before and after values. Windows can bring pages back when a tool is used again. A notification marked submitted has not been confirmed displayed.

## Explicit process cleanup

Preview first. Apply cleanup only when the user asks to close the selected older instances. Use `reap --servers <name> --apply` to limit the operation. Keep the default age and newest-instance protections unless the user specifically requests a different setting. An idle tool can still have a live chat connection. The reaper cannot verify that a connection has been abandoned.

## Other commands

- `doctor` inspects launcher configuration. `doctor --fix-npx` rewrites eligible launchers and creates a local backup. Apply edits only when requested.
- `watch start` monitors in preview mode. `watch status` shows the latest cycle. `watch stop` ends the watcher. Starting with `--apply` permits recurring process termination and requires an explicit request.
- On Windows, use `watch autostart enable` or `watch autostart disable` only on request. Windows may require elevation to register or remove the task. The desktop watcher runs without elevation and exits with the desktop main process.
- `mux enable <name>` previews a shared launcher. Add `--apply` to enable it, or use `mux disable <name> --apply` to restore the original launcher. Share a backend only when its clients should share the same data and account context. Windows Codex needs `mux daemon` in a separate ordinary terminal for sharing. Without it each chat runs a private tool. Confirm sharing by the attached client count in `mux status`. Close the independent daemon with `mux stop` after clients disconnect. Auto Clean does not need it.
