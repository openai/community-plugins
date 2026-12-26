# Thread Tasks

Track requests, review open items and keep the history of each task inside a local Codex chat. The interface and default task titles are in English.

## First run

Use Codex with local plugin support and Python 3.10+ on PATH as `python3`. After installing the plugin, start a fresh local chat and try this prompt.

> Use $track-tasks to add “Check the sample” and “Write the recap” to this chat. Show the panel and leave both items open.

Mark one item done, undo the click, and expand its title. In a second chat, ask to see the list. It should be empty. If the client has no panel, ask for a text summary.

## What runs

Codex starts `python3 -I -B` with this package's `server.py` over standard input and output. It loads the packaged Python modules, manifest, HTML and JavaScript. Python's standard library is sufficient. Installation requires no login to another service.

- `add_tasks` records one group of short titles. `update_task` appends a change with the current task ID and version.
- `list_tasks` returns current task details to Codex. `show_tasks` opens a thread-scoped MCP App with the history.
- The visible widget checks for changes every six seconds. Its controls use `refresh_tasks`, `set_task` and `undo_tick`.
- Missing or conflicting chat IDs stop the operation. A stale version leaves existing edits intact. Refresh before retrying.
- If the panel fails to connect, check that Codex can find `python3`, then retry in a new local chat. If data cannot be read, back up the affected JSON file before investigating it.

Read and write access is limited by design to the installed package and the local task files described in [Privacy](PRIVACY.md). Task histories are outside the working directory. The plugin reads no conversation log or project file. It sends no direct network requests.

[Project and installation](https://github.com/Fuze5k/thread-tasks) · [Report a problem](https://github.com/Fuze5k/thread-tasks/issues)

## License

[MIT](LICENSE) © 2026 Fuze5k.
