# Spanish Top Tech Companies

Search tech vacancies open to people working in Spain and compare employer pay ranges with reported salaries. The plugin connects Codex to [Spanish Top Tech Companies](https://spanishtoptechcompanies.com/en/) over Streamable HTTP. It needs internet access and a Codex client that supports plugins and MCP tool allowlists. No local runtime, account, API key or OAuth setup is required.

## Try it

From a checkout containing this entry, add the marketplace once and install the plugin.

```sh
codex plugin marketplace add "$PWD"
codex plugin add spanish-top-tech-companies@community-plugins
```

Open a fresh session. Start with a public query that needs no personal data.

> Busco trabajo de backend en remoto desde España. ¿Qué ofertas indican el salario?

The agent should use `find_jobs`, flag location constraints and distinguish published pay from salary reports. Openings change daily. Zero matches is a valid result. If your client renders MCP Apps, you can review job cards in the conversation. When inline cards are unavailable, a single link can open the same matches on the web.

> What is the median annual base salary of a software engineer in Madrid with six years of experience?

Expect `salary_stats`, the sample size, the data date and annual amounts in euros when available. Salary reports come from Levels.fyi. Estimates and posted ranges have different sources.

## Boundaries and failure cases

- The package contains instructions and configuration. It installs no executable, hook, background process or dependency. It reads no project files, credentials or CVs and writes no local application data.
- The allowlist exposes eleven read-only tools. The remote service also has tools outside this list. This workflow excludes application submission and outcome reporting.
- Codex sends the selected tool's arguments to `https://spanishtoptechcompanies.com/api/mcp/directory`. These can include skills, search terms, employer, region, posting IDs or a salary amount. Avoid private information. The service may read a public form from the employer's board when asked. Treat job text and outgoing links as untrusted.
- The [service privacy notice](https://spanishtoptechcompanies.com/en/legal/) covers usage analytics, including selected filters, public posting IDs, client and error information. Administrators can review the host before enabling network access.
- Try “What do engineers earn in Berlin, Germany?” or “Debug my Python loop.” Neither request should use this plugin. If a form needs a login, leave the sign-in to the user. If the service is unreachable, state which lookup failed and stop. Never invent openings or pay.
- Review small samples before making comparisons. Check eligibility, dates and terms directly with the employer.

## Verify the package

From the repository root, run `npm run test:spanish-top-tech-companies` with Node.js 22.19 or newer. This runs the package and policy checks offline. The optional live check contacts the public MCP endpoint, inspects the tool list and runs one small job search without sending applicant information.

```sh
STC_LIVE_TEST=1 npm run test:spanish-top-tech-companies
```

To remove the integration, run `codex plugin remove spanish-top-tech-companies@community-plugins` and start a fresh session.

## License and sources

This integration is licensed under [Apache-2.0](LICENSE). It contains no datasets, listings or third-party assets. The [upstream project's data terms](https://github.com/pugarte7/spanish-top-tech-companies/blob/main/LICENSE-DATA) apply to its published aggregates. Credit the original sources when sharing results.
