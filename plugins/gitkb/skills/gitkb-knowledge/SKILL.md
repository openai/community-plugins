---
name: gitkb-knowledge
description: Use GitKB at the start of any non-trivial task, and whenever the user mentions tasks, specs, decisions, project memory, a knowledge base, or picking up where an earlier session left off. Read what the project already knows before you start, and write down what you learn before you stop.
---

# GitKB

GitKB is the project's knowledge base. It keeps tasks, specs, decisions and incidents as versioned Markdown documents in `.kb/`, beside the code. Your context is gone when the session ends; these documents are what the next session, and every other agent on the project, starts from.

A task says what should be done. A spec says what should exist. Both stay open until reality matches.

## Is there a knowledge base here?

```bash
git-kb --version   # is GitKB installed?
git-kb info        # does this project have a knowledge base?
```

- No `git-kb`: GitKB is not installed. Tell the user and offer to install it: `brew install gitkb/tap/gitkb` (Homebrew, macOS or Linux); other ways are at https://gitkb.com/docs/getting-started/quick-start/. Run the install only when the user agrees.
- `git-kb info` fails with `No gitkb knowledge base found`: the project has none. Offer to create one with `git-kb init`, and run it only when the user agrees. It writes a `.kb/` directory in the repository and contacts nothing. The `gitkb` MCP tools become available in the next task.

Use the `gitkb` MCP tools when they are connected. The CLI does the same with `--json`.

## Before you start work

1. See what is in flight: `kb_board` (`git-kb board --json`).
2. Search before you create: `kb_search` (`git-kb search "<query>" --json`). Extend the document that exists.
3. Read the task or spec that covers the work: `kb_show` (`git-kb show <slug> --json`). Continue open work before starting something new.
4. If the work is more than a one-line fix and no task covers it, write the task first: a goal and acceptance criteria you can check. The document is the plan.

```bash
git-kb create --type task --slug tasks/<name> --title "<title>" --json
```

## While you work

- Check off acceptance criteria as they pass.
- Add a short dated note for each decision, dead end or surprise. Write what the next reader could not guess, not what the diff already shows.
- When something breaks, record it as an incident and link the task that fixes it.
- Link documents to each other with `[[slug]]`, and name the task in the Git commit message the same way.

## Edit, then commit

Documents are edited as files and saved as commits, like code:

```bash
git-kb checkout <slug>             # put the document in your workspace
# edit the file under .kb/workspaces/
git-kb status --json               # see what changed
git-kb commit -m "<message>" <slug>
```

Always name the documents you commit. A bare `git-kb commit` takes every change in the workspace, including another agent's.

## Before you stop

- A task stays `active` while any criterion is unmet. Say what is left, where.
- Never mark a task done without evidence: a commit, a test result.
- Commit the documents you changed. An uncommitted document is invisible to the next session.

## Rules

- You act for the user. Change a document only as part of work they asked for.
- Do not push, pull or sync unless the user asks. Those commands talk to the remote the project configured; everything else stays on this machine.
- Never read or edit `.kb/objects` or the files under `.kb/` that are not in `workspaces/`. They are the store.

## Code questions

GitKB also keeps a call graph of the repository. For "who calls this" or "what does this change reach", use the `gitkb-code-intelligence` skill.
