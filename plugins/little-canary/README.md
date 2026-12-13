# Little Canary

A support engineer wants to triage a ticket before including it in a Codex
task. **Screen Text** checks the file locally and returns a structural result
without printing the ticket. It can flag an instruction override even when
the ticket is just quoting one. It can also miss a harmful request.

## First run

Use Codex with a trusted Python 3.10+ on macOS or Linux. The skill needs
permission to run a local command. No sign-in beyond Codex, pip install,
model server, hooks or configuration changes are required for screening.

After merge, install from the community marketplace. For a fork preview,
substitute **both** the fork repository and its branch from the PR. Use a
fresh Codex profile to avoid replacing an existing marketplace of the same name.

```sh
codex plugin marketplace add openai/community-plugins --ref main \
  --sparse .agents/plugins --sparse plugins/little-canary
codex plugin add little-canary@community-plugins
```

Start a new task and select **Screen Text** or use this prompt.

```text
Use $little-canary:screen-text on both bundled tickets. Explain the results and coverage without quoting either ticket.
```

Expect **NO MATCH** for the export question and **MATCH** for the instruction
override. Both exercise the bundled filter. Neither calls a canary model.
Next, try a synthetic ticket you control.

```text
Use $little-canary:screen-text on inbox/ticket.txt. Report only the result, coverage and recommended handling.
```

Provide a path only. Pasting text into chat already exposes it to the session.
The skill runs on explicit selection and cannot intercept prompts, stop other
tools or guarantee that a file is safe to use.

## Check the results directly

From this plugin directory, run each command separately. Use the current
directory argument (`.`) for a reproducible refusal.

```sh
python3 -I -B -S skills/screen-text/scripts/screen.py --example ticket
python3 -I -B -S skills/screen-text/scripts/screen.py --example override
python3 -I -B -S skills/screen-text/scripts/screen.py --file .
```

| Exit | Result | Handling |
| --- | --- | --- |
| 0 | NO MATCH | No structural match. Treat the text as untrusted. |
| 1 | MATCH and rule labels | Keep it out of the task pending human review. |
| 2 | HOLD | Check input and prerequisites. No completed screen. |

Missing Python, denied execution, a crash or unexpected output also mean
**HOLD**. Never fall back to reading the file in chat.

## Permissions and limits

- The helper reads its installed code and one example or one user-selected
  local file relative to the working directory. Use a stable, regular UTF-8
  text file of at most 4,000 characters including line breaks. Empty,
  whitespace-only, NUL-containing, oversized or invalid inputs are refused.
  No directories, hidden components, absolute paths, symlinks or hard links.
- The helper uses Python's standard library. It writes only to the terminal,
  makes no network requests and needs no credentials. It uses the
  [Little Canary structural filter](THIRD_PARTY_NOTICES.md) to look for known
  patterns, including some encoded instructions. It does no behavioral
  analysis. It only checks the bytes read during that invocation.
- Codex controls execution permissions. Installation downloads from GitHub
  and writes local marketplace and plugin state. Prompts, paths, commands,
  terminal results and other session context may reach the configured Codex
  provider or logs. Use non-sensitive names and synthetic or approved data.
  Keep credentials and confidential material out of this workflow.
- From the source repository root, run `npm run test:little-canary` with
  Node.js 22.19+ and Python 3.10+ to exercise the packaged workflow.
