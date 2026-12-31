# Security

## Reporting a vulnerability

Please do not open a public issue for a suspected vulnerability, leaked secret,
or unsafe plugin behavior. Use this repository's
[private security advisory form](https://github.com/tonyloehr/community-plugins/security/advisories/new).
If that form is unavailable, open a public issue containing only “Security
contact requested”—no technical details—and a maintainer will arrange a private
channel.

Include:

- the affected plugin and version or commit;
- a minimal reproduction;
- expected and observed behavior;
- possible impact and any safe mitigation;
- whether credentials, customer data, or external systems may be involved.

Do not include real tokens, credentials, customer data, or private URLs in a
report. Redact them before sharing.

## Supported scope

CDE maintainers triage reports for the current `main` branch and the latest
published version of each plugin in this marketplace on a best-effort basis.
Older versions may be fixed only by upgrading. This repository has no
guaranteed security response or remediation timeframe.

Plugin authors should document capabilities, authentication, external
endpoints, and data boundaries in each plugin README and manifest. A plugin
must not silently broaden those boundaries in a routine update.

## Required security review

Reviewers must inspect executable code, skills, hooks, setup commands, and
dependency changes, including install-time behavior. For each plugin, identify
the commands it can execute, files it can read or write, and all off-machine
destinations and the data sent to them. Review credential handling, secret
storage and redaction, and the permissions and failure behavior of each
operation.

All required security checks must pass before merge. Automated scans alone
cannot establish that a plugin is safe. See the
[review checklist](docs/review-and-publish.md).

## Code-owner approval

A human [code owner](.github/CODEOWNERS) other than the PR author must
approve the latest revision. Tempest is advisory under [OWNERS](OWNERS).

For [future Tempest approval](TEMPEST_REVIEW), both the original PR author
and the latest pusher must be verified human code owners on the target
branch. If either is missing or ineligible, require human review. Forks,
new plugins and protected changes also require a human code owner.

[Activation](docs/maintainer-guide.md#enable-tempest-review) requires
independent enforcement. Keep CLA, CI, fork authorization, release checks
and branch protection. Tempest cannot merge or publish.
