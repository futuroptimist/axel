# Postmortem: DSPACE commit attribution mismatch recurred

**Observed:** December 27, 2026, approximately 3:43 p.m. Pacific.
**Classification:** repeat of the [December 23 attribution capability
mismatch](2026-12-23-github-commit-attribution.md), not an observed loss of
connector authentication or a proven regression in the connector.

## Impact and evidence

The DSPACE integration change could be prepared and validated locally, but
the connected publication route could not publish a commit satisfying the
[repository's identity contract](https://github.com/democratizedspace/dspace/blob/main/CONTRIBUTING.md#agent-commit-identity-contract).
The authenticated connector created the intended tree. A read of the raw
Git commit returned that same tree, but the author and committer names
were both the GitHub login rather than the required human name. The correct
email did not make either name field pass. No candidate branch reference
was moved to that object, and no PR was opened from it.

Direct HTTPS Git from a fresh cloud checkout had no usable authentication.
That was a separate route failure, not evidence of connector authentication
loss. An existing authorized repository-backed environment later verified
the expected account and push permission, an up-to-date Git dry run,
and both effective identity fields. [DSPACE #4978](https://github.com/democratizedspace/dspace/pull/4978)
is a prior correctly attributed result on the alternate route, not a receipt
for this candidate. A dry run is not proof of publication or connector recovery.

## Follow-up and verification

Preserve the correctly attributed candidate and reuse the existing authorized
route only after rechecking parent, complete tree, target ref, and both identity
fields. Verify the published ref and PR against that exact head before calling
the alternate route recovered for this candidate. Track connector behavior
separately; the initiating reason and any change in capability remain unknown.

Extend the December 23 proposed publication preflight, rather than creating
a parallel guard. Proposed home: `axel/pr_publication.py` with
`tests/test_pr_publication.py`; neither is an existing safeguard. Give the
fixture a healthy connector, matching tree and email, and wrong author or
committer display name (test each independently and both together). Assert
zero reference moves and zero PR creations. Then supply a correctly attributed
candidate through the authorized alternate route and require an exact remote
receipt before marking publication complete. Include a dry-run-only case
that does not mark recovery. Record only sanitized observations in alerts.
