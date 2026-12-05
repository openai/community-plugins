# Worktree Overview tests

Run `npm run test:worktree-overview` from the repository root. The suite uses
Node's built-in test runner and the locally installed Git executable. Functional
checks create and remove only temporary Git repositories under the operating
system's temporary directory. No user repository, Codex chat, network service,
credential, or external provider is used.

Coverage includes package metadata and local references, MCP tool visibility
and destructive-action annotations, Git argument handling, and cleanup guards
for primary, active, locked, dirty, unrelated, and clean worktrees.
