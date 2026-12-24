# Git Graph verification

From the repository root, use Node.js 22.19+ and Python 3.9+ with `/usr/bin/git`:

```sh
npm run test:git-graph
```

The dependency-free `run.mjs` master runs all three Python unittest directories
sequentially. The same command is used by marketplace dispatch and plugin CI.
No package installation, real account, network service, desktop session, or
Codex configuration writes are needed. No tests are excluded from the master.

- `unit/`: cold canonical/compatibility manifests, assets/license, public package
  privacy hygiene, English controls with multilingual data preserved; recursive
  discovery/cache/budgets/linked worktrees; multi-branch paging and search, tracking
  status, working changes,
  commit patches, parent validation, cursor binding and read-only snapshots.
- `integration/`: a real isolated stdio MCP process, fake local metadata CLI,
  protocol initialization/tools/resources/error behavior, HTML/bridge rendering
  contracts, history pagination, status, working and patch round trips. The fake
  verifies `thread/read` never includes turns or starts/resumes a thread.
- `security/`: read-only Git execution, argument arrays and literal pathspecs,
  injected Git environment removal, external diff/textconv prevention, invalid
  object/file/path/scope rejection, untracked symlink target protection and
  loopback Host/Origin/token guards.
- `support/`: [fixture rules](support/README.md).

Tests create only temporary synthetic repositories with isolated identity,
HOME/global/system config, hooks/templates and maintenance. Synthetic commits use
`fast-import`; fixture setup can stage/reset or create linked worktrees only
inside those temporary repositories. Candidate repository history is unchanged.
All subprocesses started by the stdio test are reaped; its fake metadata helper
exits when the MCP server closes its input.

These are host functional and protocol checks. HTML/bridge contracts are not a
browser rendering test. They do not qualify native Codex desktop installation,
thread metadata compatibility against a live account, screenshot fidelity,
Windows/Linux, or every possible hostile local repository/configuration. macOS
is the known supported runtime; reviewers must separately verify the native
panel from a persisted local conversation on the target Codex version. Opt-in
browser service lifecycle is not started by this suite.
