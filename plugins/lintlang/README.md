# LintLang

Could an agent pick **send** when the operator asked for a **lookup**?
Review a saved MCP `tools/list` result before enabling a connector. The
included example gives both operations the same description and requires a
field the sender never defines.

## Install

Use a fresh Codex profile for a fork preview. Substitute both the fork
repository and the PR branch for the source and ref below until merge.

```sh
codex plugin marketplace add openai/community-plugins --ref main \
  --sparse .agents/plugins --sparse plugins/lintlang
codex plugin add lintlang@community-plugins --json
```

GitHub supplies the plugin. Codex writes its marketplace and plugin cache.
Note the returned `installedPath`. The plugin installs no Python packages.

Use a trusted CPython 3.12 environment with LintLang 0.10.0 and PyYAML 6.0.4.
If you need one, review [the wheel hashes](requirements.txt) first. From
the installed plugin directory, run these commands yourself in an approved
environment. Choose an unused virtual environment path.

```sh
python3.12 -I -m venv "$HOME/.venvs/lintlang-tools"
"$HOME/.venvs/lintlang-tools/bin/python" -I -m pip install \
  --only-binary=:all: --require-hashes -r requirements.txt
```

This writes a virtual environment and may populate pip's cache. Your package
index receives package requests during setup. The pins cover macOS and
manylinux wheels on arm64 and x86-64. An administrator can supply the same
wheels offline. Leave credentials out of prompts and command lines.

## First review

Start a new task. If using another environment, give the absolute path to
its Python interpreter.

```text
Use $lintlang:review-tools to compare both invoice examples. Explain the risks and what the revision changes.
```

The draft reports **FAIL** with H1.5 (overlapping descriptions) and H3
(`invoice_ref` is required but absent from the declared properties). The
revision distinguishes lookup from delivery and uses `invoice_id` for both.
It returns **PASS**. Wording alone cannot enforce the approval requirement.

Try it directly from the plugin directory. Run the lines separately.

```sh
cd skills/review-tools/examples
PY="$HOME/.venvs/lintlang-tools/bin/python"
"$PY" -I -B ../scripts/review.py invoices.json
"$PY" -I -B ../scripts/review.py revised.json
"$PY" -I -B ../scripts/review.py .
```

Expect exits 1, 0 and 2. A directory returns **HOLD**. Missing dependencies,
a remaining page cursor and malformed JSON also mean the review is unavailable.

## Review your own export

```text
Use $lintlang:review-tools on tools.json in this directory. This sanitized export covers all pages from one server.
```

Use a filename such as `tools.json` starting with a letter, number, underscore or
hyphen. Use only ASCII letters, numbers, underscores, hyphens, dots and spaces.
Supply one stable, regular UTF-8 JSON file of at most 256 KiB with a
top-level `tools` array of 1–64 tools and optional `_meta`. Save the result
object only, without an RPC envelope or `nextCursor`. Use an object
`inputSchema` and a name of 1–128 ASCII letters, digits, dots, underscores
or hyphens per tool. Confirm pagination separately. The helper cannot
recognize a missing page if someone removed the cursor.

The helper runs the released [H1](https://github.com/hermes-labs-ai/lintlang/blob/v0.10.0/src/lintlang/detectors/h1.py)
tool ambiguity and [H3](https://github.com/hermes-labs-ai/lintlang/blob/v0.10.0/src/lintlang/patterns.py)
input field checks. It shows up to 20 findings in descending severity order and counts the rest.
**REVIEW** and **FAIL** exit 1. **PASS** can include low-severity findings.
These heuristics can miss defects or flag intentional aliases. They do not
validate all JSON Schema constructs, inspect implementations or test calls.

## Data and permissions

Explicit selection requires permission to run local Python and read the
selected file, helper and installed libraries. The helper prints JSON to
stdout without description excerpts. It makes no network requests or file
edits. No server, hooks, sign-in beyond Codex or additional secrets are
required. Codex can send prompts, paths, terminal results and session context
to its configured provider. Tool and field names can appear in output.
Use sanitized data approved for that boundary.

The plugin is Apache-2.0. [LintLang](https://pypi.org/project/lintlang/0.10.0/)
(Apache-2.0) and [PyYAML](https://pypi.org/project/PyYAML/6.0.4/) (MIT) are
separate installations. No dependency code is bundled.

From the source repository root, run `npm run test:lintlang` (Node 22.19+
and Python 3). Set `LINTLANG_PYTHON` to the prepared interpreter for the
release integration tests. The plugin workflow sets it. Without it, the
suite runs package and missing-dependency checks and reports the skips.
