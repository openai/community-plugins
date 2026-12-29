---
name: gitkb-code-intelligence
description: Use when Codex or a GitKB hook points you at GitKB for callers, definitions, references, usage analysis, blast radius, or symbol search.
---

# GitKB Code Intelligence

Use GitKB's AST-backed code intelligence for code relationships:

```bash
git-kb code symbols "<name>" --json
git-kb code symbols --file <path> --json
git-kb code callers "<symbol-or-id>" --json
git-kb code callees "<symbol-or-id>" --json
git-kb code impact <path> --json
```

To find committed KB documents (tasks, specs, decisions) by meaning — not source code:

```bash
git-kb semantic search "<query>" --json
```

When MCP tools are enabled, prefer the matching tools for structured output: the `gitkb-code` server has the code tools (`kb_symbols`, `kb_callers`, `kb_impact`, ...), `gitkb-semantic` has `kb_semantic`, and `gitkb` has the KB documents.

Raw `rg`, `grep`, `find`, and file reads are still appropriate for exact strings, logs, config, docs, generated output, snapshots, and one-off content checks.

`git-kb code` and `git-kb semantic` are extensions (`git-kb-code` and `git-kb-semantic` on `PATH`), not part of core `git-kb`. If `git-kb code --help` or `git-kb semantic --help` fails, or their MCP servers did not start, fall back to raw search and offer to install them: from GitKB 1.0.0, `curl -fsSL https://get.gitkb.com/install.sh | bash` installs `git-kb` with both extensions; otherwise put `git-kb-code` and `git-kb-semantic` from the release's `gitkb-code-<platform>.tar.gz` and `gitkb-semantic-<platform>.tar.gz` (https://github.com/gitkb/gitkb-releases/releases) on `PATH` beside `git-kb`.

If code intelligence returns no results for code that exists, run:

```bash
git-kb code doctor --json
git-kb code index
```
