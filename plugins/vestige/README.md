# Vestige for Codex

Deterministic nervous system for AI coding agents written in Rust. Replaces probabilistic guesswork with hard sub-millisecond code rules, signed Strata causal logs, and offline Ed25519 in-toto DSSE Proof-Carrying PR attestations.

## First safe prompt

Start with a read-only check before modifying any repository files:

```text
Use $vestige:vestige-guardrails to explain the 3-tool Vestige frontier and inspect active Strata rules via recall.
```

## Prerequisites

- Node.js with `npx` to launch the pinned `vestige-mcp-server@7.2.2` package, or `uvx vestige-mcp` from PyPI.
- No API keys, cloud accounts, or external endpoints required.

## Permissions and data boundaries

- **Execution:** Local `stdio` MCP server only. Zero cloud proxy and zero telemetry.
- **Files read and written:** Operates on local Strata state and repository paths supplied by the user when invoking `remember`, `recall`, or `causal_walk`.
- **Network destinations:** None at runtime. npm fetches the pinned `vestige-mcp-server@7.2.2` package only on initial launch.
- **Authentication:** None. Zero credentials are read, stored, or transmitted.

## Failure behavior

- If `npx` cannot fetch the pinned package offline, install `vestige-mcp-server@7.2.2` ahead of time or use `ghcr.io/samvallad33/vestige:7.2.2`.
- Operator gates fail closed and emit a signed receipt handle inspectable via `recall`.

## License

AGPL-3.0-only with commercial licensing available upstream: https://github.com/samvallad33/vestige/blob/main/LICENSE
