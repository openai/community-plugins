# GitKB plugin tests

`npm run test:gitkb` is the master suite. It needs Node only: no `git-kb`
binary, no network and no dependencies.

- `unit/` checks that the folder, the marketplace entry and the manifest agree,
  that the manifest's components and both skills exist, and that the README states what a
  cold-started user must know.
- `security/` checks that every MCP server and hook is a local `git-kb`
  command, that no credential variable is forwarded, that the hooks able to
  deny a tool call match `Bash` only, and that the package holds text files
  with no executable bit, symlink, credential or personal path.

Not covered here: the behaviour of the `git-kb` binary the hooks and servers
run. That is tested in GitKB itself; the plugin README lists the commands the
hook denies.
