# Codex Watch qualification

From the repository root, run `npm run test:la-watch` with Node.js 22.19+ and Python 3 on PATH. The suite uses Node and Python standard libraries. CI runs the copied-package checks first on Ubuntu with Python 3.12, then the full suite on Node 22.19, 24 and 26 in one job.

- Unit tests check the local catalogue entry and its skill and assets.
- Integration tests copy the plugin to a fresh directory, check both hook commands and invoke the packaged helper. They cover untrusted hook refusal, deadline delivery, same-chat admission, replay, saved definitions and cancellation by ordinary input.
- Security tests exercise rejection of fabricated events, public state directories and symlinked state. The permission fixture explicitly sets its mode so a restrictive umask cannot turn it into a valid private directory.

The lifecycle fixture runs the worker inline with a fake queue executable, a temporary Codex home, simulated hook inventory and desktop notifications disabled. It never schedules a native service, contacts a provider or sends a real prompt. These checks do not qualify systemd, launchd, live daemon connectivity or a particular user's hook trust.

For a read-only manual check, install the plugin in a disposable Codex profile and inspect the two hook definitions before trusting them. Ask Codex to run the installed Watch helper's `doctor` command. Check the reported next action before starting any wait. See the [skill's operational notes](../../plugins/la-watch/skills/watch/references/operations.md).
