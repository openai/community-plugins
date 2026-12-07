# Maintainer guide

CDE maintainers steward this public plugin collection, review contributions,
and triage issues and security reports. Support is best effort. Admission to
OpenAI's official Plugins Directory requires a separate review.

## Contribution and merge controls

- External contributors submit pull requests from forks and receive no direct
  write access. Grant write access only to verified OpenAI full-time employees
  responsible for maintaining this repository.
- Keep `CODEOWNERS` assigned to the responsible CDE maintainers. Protect the
  default branch with required pull requests and code-owner review, dismiss
  stale approvals after new changes, and require approval of the latest push
  by someone other than its author.
- Require the applicable OpenAI CLA, test, and security checks before merge.
  Verify the CLA integration and branch rules are configured and that each
  required check runs for relevant pull requests. A documented requirement or
  missing check is not active enforcement; hold merges until the controls are
  configured and verified, except for the reviewed one-time CLA bootstrap
  [described below](#ci-and-cla-configuration). Keep external contribution
  merges blocked throughout that bootstrap.
- Apply the [review checklist](review-and-publish.md) to code, skills, setup,
  dependencies, file access, off-machine data flows, and secrets. Protect
  `CODEOWNERS`, workflows, and this policy with the same review requirements.
- Enable GitHub private vulnerability reporting and verify the
  [reporting link](../SECURITY.md) works. Keep vulnerability details private
  during triage and remediation.

## CI and CLA configuration

Run PR tests only on GitHub-hosted runners with read-only tokens, no repository
secrets or internal-network access, and checkout credentials disabled. Require
maintainer approval for every external fork's workflow run. Pin third-party
Actions to full commit SHAs and enforce that setting at the repository level.
PR-generated artifacts are untrusted build candidates and must not feed a
privileged release or deployment job.

### Verify a contribution

[Verify CLA signatures](../.github/workflows/cla-verify.yml) runs on pull
requests with read-only access. It checks the current PR head, the agreement
on the base revision and up to 100 commits. Every primary author needs a
linked GitHub account. The PR opener must be one of those authors. Split
larger changes. Only the identified Dependabot and GitHub Actions bot
accounts are exempt. Review coauthors and third-party submissions separately.

The verifier matches numeric account IDs in `signatures/cla.json` on the
`cla-signatures` branch to original signing comments. If the evidence is
missing or the comment changed, ask the contributor to [sign again](../CONTRIBUTING.md).
Never sign for another person. Escalate agreement changes and questions
about existing signatures to Legal.

The [signature handler](../.github/workflows/cla.yml) runs separately from
the trusted default branch. A new signing comment records only its author's
signature. Concurrent writes retry against the latest register. A `recheck`
comment only requests verification. Neither path checks out PR code. A push
to main locks discussions whose merge commit matches the push.

For a pending fork, review and approve the workflow run first. If a retry
cannot identify a unique failed verifier or the required run stays pending,
rerun that job on the current head. Reopening the PR also triggers a fresh
check. A successful comment handler alone does not establish coverage.

### Enable and maintain enforcement

1. Keep external merges on hold during bootstrap. Confirm the approved
   [agreement](../CLA.md), the existing signature register and the reviewed
   verifier are available. Preserve the register during upgrades. Only a
   first installation uses an empty `{"signedContributors":[]}`.
2. In the organization ruleset for this repository's `refs/heads/main`,
   require the specific `.github/workflows/cla-verify.yml` from the public
   repository at a reviewed commit SHA. Keep existing branch protections.
   A check name alone can match a different workflow. Inspect the effective
   rules and the source revision of the required run.
3. Test a signed PR, an unsigned fork, signing followed by a successful
   recheck on the same head, and a new push. Confirm changing a PR's own
   workflow cannot replace the pinned check. Verify the default-branch
   signing handler after the reviewed bootstrap change lands.
4. Confirm active enforcement before accepting contributions. Refresh
   existing PRs to trigger the rule. When changing the verifier, review
   and update the pinned SHA as well. Keep a reachable copy of that commit.

Keep GitHub secret scanning, push protection, private vulnerability reporting,
and Dependabot alerts enabled. Require `Dependency review` on PRs; it covers
GitHub-recognized dependency manifests, so bundled source and binaries still
need the [plugin review checklist](review-and-publish.md). Weekly dependency
updates do not replace review of the resulting PRs.

## Transfer and access review

The current installation source is `tonyloehr/community-plugins`. A transfer
must follow the required approvals and an agreed receiving-owner procedure.
This guide does not assert that transfer or release approval is complete.

Immediately after a transfer to the OpenAI organization:

1. Remove **all outside collaborators**, including accounts with read-only
   access. They can continue contributing through forks of the public repo.
2. Audit effective access through direct grants, every team and parent team,
   organization base permissions, and privileged organization roles. Confirm
   every person with write, maintain, or admin access is a verified OpenAI
   full-time employee. Verify identity and employment through the organization's
   authoritative process; a `-oai` username or profile email alone is insufficient.
3. Remove unnecessary grants and resolve inherited access with organization
   owners. Keep the verification evidence in the appropriate private access
   review record, without publishing employee or identity details here.
4. Recheck branch rules, code-owner resolution, CLA integration, required test
   and security checks, and private vulnerability reporting at the destination.
   Review installed applications and automation permissions as well.
5. Update installation and reporting URLs only after confirming the destination
   repository and redirects work. Verify installation from a fresh checkout.

Repeat the access review when maintainers, team membership, or organization
permissions change. Keep merge and access controls enforced as the catalog
grows.
