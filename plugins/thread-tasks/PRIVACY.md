# Thread Tasks privacy

Thread Tasks stores the titles, notes, timestamps and status changes that Codex or a panel action supplies. The host supplies the current chat identifier. The plugin uses it to select a JSON file and a lock file in `~/.thread-tasks/`. These files are local and unencrypted. Anyone with access to your operating system account may be able to read them.

The plugin has no telemetry, account system, remote service or direct network client. Codex receives tool results, including task text, and processes them under your Codex settings. Avoid credentials and sensitive information. The plugin rejects some common secret formats, but cannot identify every sensitive value.

Closing, renaming, dropping or undoing a task preserves its history. There is no automatic expiration. Uninstalling the plugin does not erase your files. To remove data, close any chats using the plugin, then remove the corresponding chat's JSON and lock files, or the entire task folder for all chats. This does not remove content already in Codex conversations or backups.

For privacy questions, use [GitHub Issues](https://github.com/Fuze5k/thread-tasks/issues) with synthetic examples. For sensitive security reports, use [private reporting](https://github.com/Fuze5k/thread-tasks/security/advisories/new).
