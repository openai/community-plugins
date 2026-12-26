# Agent Task Hub

Use one conversation to decide what to work on next. A daily briefing groups
subtasks under their parents and separates reviews that need your attention
from those waiting on someone else. You can also ask to move a task, mark
it complete, or hand it off to a new thread.

## Install

Use a Codex client with plugin support. In a fresh Codex CLI profile, run

```sh
codex plugin marketplace add openai/community-plugins --ref main \
  --sparse .agents/plugins --sparse plugins/agent-task-hub
codex plugin add agent-task-hub@community-plugins
```

For an unmerged PR, use the contributor's fork and branch in place of
`openai/community-plugins` and `main`. Start a new conversation and select
**Manage Tasks** or invoke it by its full name. Implicit invocation is disabled.

## Try it with the bundled example

```text
Use $agent-task-hub:manage-tasks to brief me on the bundled example board. Make no changes.
```

The [fictional board](skills/manage-tasks/assets/example-board.md) should yield
two actions, in order. Verify CSV quoting (`EXP`), then review the updated search
filter (`REV`). The completed child `EXP-1` stays under `EXP`. The author has
the next step on `DOC` and the editor on `GUIDE`. No third action, external
lookup, or write is needed.

To check how the skill handles ambiguity, try a separate conversation.

```text
Use $agent-task-hub:manage-tasks with just this list. A and B are both called "Export". Mark Export done.
```

Expect a question asking which ID you mean. Neither task should change.

## Use your own tasks

- **Pasted list** — Ask for a briefing based only on the list. Each actionable
  parent gets one next step, in the language of your conversation.
- **Markdown** — Ask Codex to create a board from the
  [template](skills/manage-tasks/assets/task-board.md) at a workspace path
  you choose. For example, `Use $agent-task-hub:manage-tasks to create
  tasks.md with one task, EXP, to verify CSV quoting this week.` The skill
  reads back changes and keeps the board separate from the sidebar.
- **Codex sidebar** — In a client with thread and section tools, designate a
  hub conversation and provide links to the threads you want to manage.
  Section membership determines status. If a tool, identity, or permission
  is missing, expect a proposed change and a description of the gap.

## Access and privacy

This plugin contains skill instructions and Markdown examples. It installs no
scripts, hooks, servers, schedules, or runtime dependencies and requires no
plugin credentials. Your Codex session and configured model process the
supplied text, selected board, or relevant thread summaries. Daily reviews
are read-only. An explicit update can change the selected file or the
targeted sidebar entries through the client's existing permissions.

Only requested external checks use connected services, such as a GitHub PR
lookup or a calendar query. Those services receive the relevant identifier
or time range using your existing connection. The skill does not upload the
board, request tokens, post comments, or change external tasks. Unavailable
checks are reported as unverified.

## Verification and source

From the repository root with Node.js 22.19 or later, run
`npm run validate:marketplace` and `npm run test:agent-task-hub`. The tests
check a standalone package copy, its metadata, links, file types, and example
data. The prompts above are manual behavior checks.

Adapted from [mchades/agent-task-hub v0.1.0](https://github.com/mchades/agent-task-hub/tree/v0.1.0)
under [Apache-2.0](LICENSE). This edition uses a namespaced skill, adds the
offline example, and limits sidebar access to official client tools.
