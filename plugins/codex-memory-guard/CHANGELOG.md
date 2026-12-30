# Changelog

## 2.3.13 — 2026-12-30

- Rename the project to **Codex RAM Guard** so Windows users can distinguish RAM monitoring from conversation memory. The repository, plugin ID, command, settings and Windows task retain their original identifiers.
- Separate packaged Codex desktop and renderer processes from the Windows app server. A standalone CLI still contributes to total memory.
- Verify the existing launch task through the Windows Task Scheduler API if the command-line query fails. Refuse changes when the task cannot be verified.
- Reject `watch --state-dir DIR autostart` with guidance for manual monitoring. A scheduled launch uses the default state directory.

- Pin shared workspace queries to the client that supplies the first successful roots response. Overlapping requests use the same client. Conflicting change notifications or the departure of the established owner close the shared connection.
- Keep separate tool connections for independent projects. Shared mode is optional and has no effect on the desktop watcher's selection rules.

## 2.3.12 — 2026-12-30

- Stop an unused shared tool after the last client leaves, even when the tool keeps sending logs or pings. Connected clients remain protected.
- Continue checking other tools if an idle worker fails to stop. `mux status` reports the failure count and a short error category. An explicit shutdown attempts every worker and surfaces failures.

## 2.3.11 — 2026-12-30

- Cancel unfinished requests when a client disconnects from an optional shared tool. The remaining chat can receive prompts once the server acknowledges cancellation. Shared initialization and other clients' calls remain active.

## 2.3.10 — 2026-12-30

- Explain why Auto Clean skipped older tool groups. Status now shows available RAM, the pressure threshold and aggregate counts for the first check each group failed. Selection rules are unchanged.
- Check other profiles recorded in the default sharing registry before removing a personal installation. Restore any dependent launchers first.
- Let an in-flight unsubscribe finish when the final listener disconnects. If the abandoned request fails, attempt cleanup once more without interrupting the other clients.

## 2.3.9 — 2026-12-30

- Reject elevated Windows desktop monitoring even when a custom state directory precedes the desktop command.
- Preserve each shared tool's own OS defaults when a previous tool has overridden its home directory. Keep explicitly configured values separate.
- Include verified workers of a standalone Windows multiplexer in memory audits when the first snapshot lacks its command line. Only the registered daemon is checked, using its owner and creation time.
- Preserve npm configuration overrides regardless of key casing, including lowercase `npm_config_prefix`. Ordinary POSIX environment names stay case-sensitive.
- Document the four-chat Windows activity and reuse test from 2.3.8.

## 2.3.8 — 2026-12-30

- Keep prompts with the initiating subscriber and preserve case-sensitive POSIX environment variables.
- Windows Codex chats keep independent tools when no standalone multiplexer is running. An explicitly started daemon survives closure of the first client.
- Route workspace root queries to the client that announced the change. Recognize owned Windows tasks for removal after the Python interpreter moves.
- Preserve unreadable registries and count verified shared workers after their first bridge exits. On supported Linux hosts, wait for detached same-user descendants still holding the backend output pipe.
- Preserve symlinks to configuration files. Forward a pending subscription cancellation once its last waiter has left.
- Keep personal launchers usable across upgrades with retained cache versions. Allow removal of an owned disabled Windows task. Refuse incompatible MCP client capabilities and protocol versions.
- Refuse unowned prompts while cancelled subscriptions are pending. Disconnect when an overloaded backend cannot accept a client notification.
- Keep the correct profile when tools override their home directories. Reload changed working directories and environment settings after the last active client leaves.
- Honor the bridge working directory, answer heartbeats and keep each resource subscription until the last subscriber leaves.
- If a cancelled call has no final response, close affected connections before a new call can run against an unexpected empty session. Only tools explicitly registered with `mux enable --stateless` can restart transparently when idle.
- Isolate new Python bridge commands from the tool's `PYTHONHOME` and `PYTHONPATH` settings while preserving the tool's own configured environment.
- Add a Windows comparison of one trimmed MCP process and two untouched processes after four calls each.

## 2.3.7 — 2026-12-30

- On Windows, wait for owned child processes to exit before reporting a shared backend shutdown.
- Preserve project-owned npm executables in both shared mode and launcher repair, even without a local `.bin` directory.
- Keep newly shared MCP servers available after a native plugin upgrade. The saved launcher selects the single enabled version from its original marketplace.
- Stop the personal monitor and confirm exit before removing its runtime. Preserve a different installation's monitor. If ownership is unclear, leave the files in place.
- Retire cancelled request IDs and reject late prompts. Before handing an unanswered cancellation to a different caller, initialize a fresh idle backend without replaying the cancelled call.
- Serialize shared registry and profile changes across processes so two simultaneous updates preserve both original launchers.
- Ignore late replies to a cancelled call even when the client reuses its local request ID. Keep the existing transport-failure behavior if cancellation cannot be queued.

## 2.3.6 — 2026-12-30

- Queue shared MCP writes independently so a full pipe cannot lock out responses or shutdown.
- Keep progress specific to its originating request even when clients reuse the same token.
- Respect a server's PATH and working directory. Reload an idle launcher's configuration after registration changes.
- Isolate shared server environments and preserve npm helper lookup. Keep servers that require forwarded environment variables on their original transport.
- Refuse personal removal while active configuration entries still need the runtime. Restore launchers only in their original profile and preserve later edits.
- Reserve capacity for callback replies and cancellations. If a response cannot be delivered, close the affected transport instead of losing it silently.
- Report RSS and virtual size separately on Linux and macOS. POSIX JSON no longer labels address reservations as committed memory. Windows report fields are unchanged.

## 2.3.5 — 2026-12-29

- Preserve following tables and multiline values during plugin removal and launcher updates. Validate the intended change before replacing the configuration.
- Deliver interactive server requests to one client. Reject ambiguous routes and ignore duplicate or unrelated replies.
- Stop the shared tool's own process group on POSIX and its private job on Windows. A child inheriting standard output no longer blocks shutdown.
- Wait for the multiplexer to release its lock and remove its status file before reporting a successful stop.
- Leave non-JavaScript npm executables and unrecognized interpreter options on their original launcher.

## 2.3.4 — 2026-12-28

- Match one enabled launcher and its full arguments before cleanup. Heuristic groups are visible for diagnostics only. The `--servers` option requires at least one exact server key.
- Validate the current Windows process tree, creation times, owner and CPU samples. Terminate only through those same verified handles. Keep the entire group when verification is unavailable.
- Keep explicit npx executable selection and unfamiliar options on the original launcher.
- Disconnect clients when a shared backend exits. Close the bridge even when its input is idle. A new connection needs a fresh handshake.

## 2.3.3 — 2026-12-28

- Preserve following configuration keys when an MCP argument array has inline comments.
- Keep npx version pins intact in the doctor and multiplexer. Leave unverified tags, ranges and ambiguous executables on their original launch path.
- Never force-stop an unverified PID from stale multiplexer state.
- Serialize concurrent daemon startup, isolate client cancellation IDs, and keep shared initialization alive when its original caller disconnects.
- Add regression tests for the configuration and multiplexer review findings, including four independent processes racing to connect.

## 2.3.2 — 2026-12-28

- Declare the Python scripts directory in the plugin manifest. Catalogs that mirror only referenced paths now include the runtime as well as its skill. Native installation commands are unchanged.

## 2.3.1 — 2026-12-28

- Isolate the marketplace bundle under `plugins/codex-memory-guard/` so native installs do not copy the checkout, Git metadata or development tests. Keep the root Python command and ZIP workflow compatible.

## 2.3.0 — 2026-12-28

- Install the full plugin from the DZRWorks GitHub marketplace with two native Codex commands.
- Bind desktop monitoring to the enabled marketplace identity. A stable opt-in launcher follows version updates in that marketplace and stops resolving removed or disabled installations.
- Keep personal installs separate. Native install and removal paths no longer create or erase a second personal copy.
- Add private vulnerability reporting guidance and explicit local execution metadata.

## 2.2.0 — 2026-12-28

### Auto Clean for Windows

- Opt in with `watch auto-clean enable`. The desktop watcher can now trim the working sets of idle duplicate MCP runtimes under RAM pressure. It keeps the two newest identical launches per backend. It never closes a tool.
- Verify ownership, process creation time, CPU, I/O and child processes before a trim. Skip uncertain candidates and bound work per check. Measure private working set and commit separately.
- Keep the latest cleanup and alert visible in `watch status`. Alerts distinguish an acknowledged Windows display from a submitted request.
- Fix double counting and missed tools when one Codex backend launches another.
- Stage upgrades before replacing installed files. Preserve the previous personal plugin and refuse to overwrite a checkout or an unrecognized installation directory.

This is the first public release since 2.0.0. It includes the desktop integration tested locally in 2.1.0.

## 2.1.0 — 2026-12-28

- Added per-user event activation for Codex Desktop on Windows. The watcher refuses elevation, operates in preview mode and exits with the desktop main process. The built-in Administrator account uses an Explorer handoff.
- Added a single-instance lock, cooperative stop, native Windows sampling and shell notifications. The monitor no longer starts PowerShell on Windows 10 and 11.
- Corrected local marketplace source resolution and prioritized dedicated MCP executables over unrelated child arguments.

## 2.0.0 — 2026-12-01

First public release. Version 1.0.0 was a local predecessor.

### Changes from 1.0.0

- `audit --share` produces aggregate JSON for public reports. Detailed audit JSON omits raw process command lines.
- Launcher and multiplexer reports omit original commands, arguments and environment values. New multiplexer mappings read environment settings from the local Codex configuration.
- The watcher previews by default. Starting it with `--apply` explicitly enables cleanup. An older, idle process may still be serving a chat.
- Cleanup skips groups with incomplete CPU readings. Multiplexer state and configuration backups use private temporary files. Windows inherits access controls from the containing directory.
- The source distribution includes an English skill, usage guide, unit tests and an MIT license.

### Upgrading a local installation

Stop an existing 1.0.0 watcher or multiplexer before switching versions. If you use the multiplexer, restore the original launchers with the old version first. Install from the extracted 2.0.0 directory, review the new preview, then enable the mappings you need. Keep any old backups and registry files private.
