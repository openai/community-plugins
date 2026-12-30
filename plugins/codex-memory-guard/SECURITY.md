# Security policy

## Reporting a problem

Use [GitHub private vulnerability reporting](https://github.com/DZRWorks/codex-memory-guard/security/advisories/new) to report a suspected security issue privately to the maintainers. Include the application version, operating system, affected command, expected behavior and minimal steps using disposable processes. The latest published version is the supported line.

Avoid public reports with credentials, environment variables, raw command lines, private folders, chat content, local logs or configuration. An aggregate `audit --share` report usually suffices for memory comparisons.

## Local boundaries

Install only from a source you trust. Inspection and Auto Clean do not require network access. The optional Windows launch trigger can prompt for administrator approval during registration. The watcher must run without elevation. Ordinary Auto Clean trims working sets and does not terminate processes. Explicit `--apply` operations can disconnect clients or change configuration.

With the optional multiplexer, clients share one backend. Only share a tool between clients with the same trust boundary. Restrict access to local configuration, backups and the multiplexer state directory. Servers and package managers you choose may use the network.
