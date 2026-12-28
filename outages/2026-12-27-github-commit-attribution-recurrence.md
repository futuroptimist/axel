# Postmortem: DSPACE written attribution policy mismatch recurred

**Observed:** December 27, 2026, approximately 3:43 p.m. Pacific.
**Classification:** repeat of the [December 23 observed attribution
mismatch](2026-12-23-github-commit-attribution.md). The later maintainer
clarification identified incorrect written repository policy, not an
authentication outage or an established connector regression.

## Historical impact and evidence (before policy clarification)

The DSPACE integration change could be prepared and validated locally, but
the connected publication route could not publish a commit satisfying the
[repository's identity contract](https://github.com/democratizedspace/dspace/blob/main/CONTRIBUTING.md#agent-commit-identity-contract).
The authenticated connector created the intended tree. A read of the raw
Git commit returned that same tree, but the author and committer names
were both the GitHub login rather than the human name then required by
the written policy. The correct
email did not make either name field pass. No candidate branch reference
was moved to that object, and no PR was opened from it.

Direct HTTPS Git from a fresh cloud checkout had no usable authentication.
That was a separate route failure, not evidence of connector authentication
loss. An existing authorized repository-backed environment later verified
the expected account and push permission, an up-to-date Git dry run,
and both effective identity fields. [DSPACE #4978](https://github.com/democratizedspace/dspace/pull/4978)
is a prior result satisfying the then-written policy on the alternate route,
not a receipt
for this candidate. A dry run is not proof of publication or connector recovery.

## Maintainer clarification (December 27, approximately 4:04 p.m. Pacific)

The maintainer clarified that `futuroptimist`, not `Daniel Smith`, is the
intended display name for both author and committer. The original raw
connector result therefore matched the intended identity. The historical
mismatch was real relative to the written rule, but the rule was mistaken.
The [DSPACE fix-forward PR #4979](https://github.com/democratizedspace/dspace/pull/4979)
proposes correcting the contributor guidance and advisory name check, together
with a historical display mapping. At this record's update, the PR is open;
its raw commit author and committer use `futuroptimist`. Do not infer that the
policy change is merged or deployed, or that the original integration
candidate has been published. The fresh-checkout HTTPS authentication failure
remains a separate observation.

## Follow-up and verification

Finish the repository policy correction before publishing candidates under the
corrected contract, then verify the exact parent, complete tree, target ref,
both identity fields and resulting PR. Do not require an alternate route just
because the original route matched intended policy instead of the old mistaken
rule. Track authentication, applicable policy and publication receipts
separately; a preflight or dry run is still not a publication receipt.

Extend the December 23 proposed publication preflight, rather than creating
a parallel guard. Proposed home: `axel/pr_publication.py` with
`tests/test_pr_publication.py`; neither is an existing safeguard. Give the
fixture an authoritative, versioned repository identity policy and a healthy
connector with matching tree and email. Test genuinely wrong author or
committer display names independently and together, and explicitly test a
maintainer-approved policy correction before applying the new name. Assert
zero reference moves and zero PR creations. Then supply a correctly attributed
candidate through a verified authorized route and require an exact remote
receipt before marking publication complete. Include a dry-run-only case
that does not mark recovery. Record only sanitized observations in alerts.
