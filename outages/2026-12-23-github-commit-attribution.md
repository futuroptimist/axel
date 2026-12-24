# Postmortem: connected GitHub commit attribution mismatched repository rules

**Observed:** December 23, 2026, late afternoon Pacific.
**Status:** publication through an alternate authenticated route was in
progress; the original connector's attribution capability was unverified.

## Impact and timeline

- Earlier December 23, the authorized repository-backed route produced
  correct commit attribution on [DSPACE #4971](https://github.com/democratizedspace/dspace/pull/4971).
- During a subsequent docs-only DSPACE change, the connected GitHub route
  produced an unreferenced commit,
  `2dbd6d89b4e84ae7f06fe5416f82a5b79b5397a6`, with the expected account and
  exact intended tree, but both author and committer names were
  `futuroptimist` rather than the repository-mandated `Daniel Smith`.
- Verification stopped the publication step before creating a branch.
  No incorrectly attributed branch or PR was published. The maintainer
  received a scoped failure notification.
- The correct local candidate (`c0201db8`) was preserved. The exact object
  was transferred read-only to the existing authorized DSPACE environment
  for normal, correctly attributed publication. The resulting publication
  had not been verified at the time of this report.

## Cause and mitigation

The observed mismatch is between the connected commit creation capability
and the repository's explicit identity requirement, not a loss of GitHub
authentication. The earlier healthy authenticated route does not establish
that the connected route previously met that same identity requirement.
Classify this as an attribution capability mismatch (possibly recurring
friction), not proven regression or recurrence of
[the December 13 authentication loss](2026-12-13-github-authentication-loss.md).
No initiating upstream cause is established.

The failed assumption was that the correct authenticated account and
intended file tree were sufficient for publication. An exact-tree match
does not certify both commit identity fields. Inspect the object before
publishing references and leave an unreferenced object unreferenced if
it fails repository requirements. Use an existing authorized
repository-backed alternative only when it preserves all normal checks and
the exact intended parent and tree.

## Follow-up

| Owner | Action | Completion evidence |
| --- | --- | --- |
| Axel | **Prevent:** include repository-defined author and committer identity in the proposed PR publication preflight, separate from authentication and push permission. | Given a valid account, intended tree, and mismatched author or committer, a fixture refuses to update the branch or create a PR. |
| Axel | **Mitigate:** reconcile candidate commit parent, complete tree, attribution and target reference before a retry or alternate route. | A fixture proves a matching tree alone cannot pass the publication gate, and the alternate route checks both identity fields before publishing without duplicate PRs. |
| Workflow operator | **Recover:** record the exact published head on the authorized route and verify both identity fields, parent, full tree and PR association. Track connector capability separately. | Correctly attributed publication verified; original connector recovery requires a separate eligible, authorized result with matching identity rather than merely a healthy read. |

These are proposed safeguards, not completed implementation. The original
connector's ability to meet DSPACE's attribution requirements and the
upstream reason for the mismatch remain unknown.
