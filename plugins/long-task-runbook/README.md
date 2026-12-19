# Long Task Runbook

A skill for keeping checkpoints, resuming interrupted agent tasks, and checking deliverables against evidence.

First prompt: “Use $long-task-runbook to organize this multi-step task into checkpoints. Before editing, tell me what evidence will count as done.”

The skill has no bundled executable, hooks, MCP server, external service, or account requirement. It guides the host to read task-relevant files and to write checkpoints in the user-approved workspace when requested. If the handoff is stale or evidence is missing, check the current state rather than treating prior claims as proof. This package does not change host permissions or authorize external actions.

Source: [v0.4.0](https://github.com/Ethereal-Space-one/long-task-runbook/releases/tag/v0.4.0), MIT. The companion test uses synthetic local fixtures and needs Python 3 and Git; neither is a runtime dependency of the skill itself.
