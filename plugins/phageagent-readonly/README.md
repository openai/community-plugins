# PhageAgent Read-Only

Check whether a manuscript or dashboard uses the right denominator for
PhageScope catalog counts. The bundled v2.2 snapshot works offline. A separate,
optional tool requests current catalog totals from PhageAgent.

## First use

Use Node.js 22.19 or later on the client's PATH. Install
`phageagent-readonly@community-plugins` from this marketplace and start a
new Codex session. No npm install, account or token is needed for this prompt.

> Check the claim that PhageScope v2.2 contains 2,576,926 annotated core
> genomes. Use the offline snapshot, show the difference and cite the source.

Expect 1,350,637 annotated core genomes. The reported figure counts **all**
indexed records, including 1,226,289 additional mapped records. The difference
is reported minus expected. A matching number alone cannot establish intent.

| Tool | Input | Result |
| --- | --- | --- |
| `catalog_overview` | None | Seven release counts, scope notes and [attribution](NOTICE.md) |
| `check_catalog_counts` | One `claims` object of metric names and non-negative integer counts | Expected values, differences and possible scope mix-ups |
| `live_catalog_counts` | None, explicit live request only | Current totals, retrieval time and snapshot check date when available |

For example, pass `{"claims":{"annotated_core_genomes":2576926,"collections":26}}`
to the checker. Unknown metrics, missing counts, fractions and extra arguments
are rejected. The fixed reference stays at v2.2 until a reviewed package update.
Do not use it to infer live coverage.

## Optional live access

Only enable live access if the user wants to contact the hosted service.
Use a dedicated personal token from the [PhageAgent account settings](https://phageagent.deepomics.org/extensions).
Provide it as `PHAGEAGENT_READONLY_TOKEN` in the environment that launches
Codex and restart the client. Never put credentials in prompts, tracked files
or command arguments. The plugin does not use `PHAGEAGENT_MCP_TOKEN`.

Ask for current PhageAgent catalog totals. Missing credentials stop locally.
A rejected credential, rate limit, redirect, timeout, invalid response or
unrecognized set of counters yields an error. Missing individual counters
are null. On failure, stop and report that live figures are unavailable.
Never silently substitute bundled values. Remove the environment variable,
restart the client and revoke the token in PhageAgent to disable access.

## Privacy and permissions

Codex launches `node ./server.mjs` in this package. It loads the bundled
modules and communicates over standard input and output. It has no install
hooks, runtime dependencies outside Node, file writes, shell execution,
telemetry or access to workspace documents. Results enter the host conversation.
The two offline tools never send claims or prompts to PhageAgent.

The live tool sends a single HTTPS POST to `https://phageagent.deepomics.org/mcp`
with a bearer credential and a fixed `catalog_overview` request with empty
arguments. The service sees normal connection metadata. No client request ID,
user filters, documents or conversation text are forwarded. The local server
rejects other operations, follows no redirects and returns only approved
numeric counters, a validated snapshot date when present and local retrieval metadata. It cannot submit, change
or cancel tasks. A personal token can have broader rights outside this plugin.
Keep it private and avoid configuring it when offline use is sufficient.

The [service privacy policy](https://github.com/yiyabo/phageagent-mcp/blob/d9172d347a4b92e25b08c8d4017879dc46036dca/PRIVACY.md)
describes account and token identifiers, call metadata, argument digests and
usage counters. Audit and usage records have no automatic expiry. Revocation
stops future use of that token. Contact the operator for deletion requests.

## Verify

From the repository root run `npm run test:phageagent-readonly`. The suite
copies the package to a clean directory, exercises MCP over stdio and tests
the live boundary with synthetic credentials and mocked responses. It needs
no network or account. For a safe failure, leave the dedicated variable unset
and request live counts. Expect a credential setup message without a network call.
