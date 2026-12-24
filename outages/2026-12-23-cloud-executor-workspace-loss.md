# Postmortem: cloud execution transport disconnected and workspace disappeared

**Observed:** December 23, 2026, approximately 9:05 p.m. Pacific.
**Status:** executor reattachment succeeded but returned an empty workspace;
original workspace recovery and publication of the retained candidate were
unverified at the last check.

## Impact and timeline

- A focused Jobbot3000 change had already completed full validation:
  1,768 unit tests and 52 browser tests passed. The tested candidate was
  `cf3e96a9ff728ebad17ad3243521f34da5029242`, tree beginning
  `47647bf7`, based on the observed main commit beginning `484755dc`.
  This was a validated local candidate, not a published pull request.
- A separate requested workflow action was denied by approval review. No
  branch or pull request was created from that action. The subsequent
  read-only reconciliation encountered an execution-server transport
  disconnect; the denial itself is not evidence that the workspace was lost.
- One normal reattachment succeeded. The previously populated workspace was
  absent; the freshly observed filesystem had approximately 48 KB used and
  19 GB free. Temporary files were absent and the out-of-memory event counter
  had reset. An independent read-only inspection confirmed the original
  workspace was not present. These observations are consistent with a fresh
  execution environment, not merely a lost terminal session or stale process.
- The GitHub read path remained healthy and remote main was unchanged.
  The immutable candidate payload and validation record were retained
  separately from the vanished workspace. The maintainer was notified
  promptly of both the denied operation and the confirmed access interruption.
- A separate, unpushed six-file local tooling-repair candidate, commit
  beginning `3aa0f08`, was being prepared to address
  [Gabriel #258](https://github.com/futuroptimist/gabriel/pull/258).
  That local candidate was absent after recovery. The actual remote PR
  remained a one-file Dependabot update of `actions/configure-pages`
  from 5 to 6 at head `d8dcce2a90e794944d2ddc7b135dca3e4d09d81f`, not
  the six-file local repair. Design and test notes survived, but no separately
  verified byte-identical local patch was identified. Rebuild from the verified
  remote base and requalify rather than attributing the earlier tests to
  a reconstructed, potentially different candidate.
- Independent read-only checks also found the old DSPACE preparation material
  and the unpushed Flywheel repair checkout absent. The DSPACE inventory
  block and ledger narrative had already been retained as exact text,
  so they can be reconstructed without repeating operational changes.
  No separately verified durable exact Flywheel patch was identified yet.
  The published private Observatory and project wiki remained intact.
  These are distinct retention outcomes: a missing workspace is not proof
  that every artifact, source change or deployed site was lost.

## Cause and mitigation

The immediate failure was an execution transport disconnect followed by
reattachment to an environment missing the prior checkout. The exact
initiating cause, reason for the reset and recoverability of the original
workspace remain unknown. A reset memory counter is not proof of an OOM
event, nor does a healthy GitHub read establish workspace recovery.

This incident is distinct from the earlier
[cloud execution authorization refresh](2026-12-23-cloud-execution-authorization.md),
where a checkout was preserved after interrupted commands. It is also not
evidence of a recurrence of
[GitHub authentication loss](2026-12-13-github-authentication-loss.md).
An approval denial is a separate outcome that must be honored; a workspace
loss is not authority to replay or bypass the denied action.

The failed assumption was that a reattached execution environment would
retain a fully validated checkout. Recovery must reconcile the exact
immutable candidate, its base and complete tree against surviving evidence,
then reconstruct only what is authorized. Do not mark local files or test
logs recovered because an attachment succeeded. Do not publish a partial
tree, generate a replacement commit with unverified contents, or treat
historical proof as evidence on a different candidate. A surviving candidate
can be qualified for an authorized publication path only after verifying its
identity, applicable repository requirements, and the current approval
boundary. Hosted validation and fresh review remain separate.

## Follow-up

Extend the proposed PR checkpoint work in the
[authentication incident](2026-12-13-github-authentication-loss.md) and
[execution authorization incident](2026-12-23-cloud-execution-authorization.md)
with durable candidate recovery that is independent of the execution
environment. The existing [lifecycle foundation](../docs/design/lifecycle-foundation.md)
and [lifecycle store](../axel/lifecycle_store.py) supply durable operation
identity and receipt reconciliation, but are not an execution interface.
Propose an execution checkpoint component `axel/execution_checkpoint.py`
and regression suite `tests/test_execution_checkpoint.py`; neither exists
yet. Keep candidate storage scoped to the authorized repository and
independent of the execution workspace. The proposed fixtures
`test_candidate_survives_workspace_loss`,
`test_reattach_empty_workspace_stops_publication`, and
`test_exact_tree_reconciliation_refuses_denied_or_stale_candidate` cover
the prevention, detection and mitigation rows below, respectively.

| Owner | Action | Completion evidence |
| --- | --- | --- |
| Axel | **Prevent:** retain an authorized immutable candidate envelope, including base, complete tree, commit identity and validation receipts, before non-local publication. Keep private source and evidence scoped to the authorized repository. | A fixture simulates workspace disappearance after local tests; retained candidate and evidence are independently recoverable without exposing private paths or credentials. |
| Axel | **Detect:** compare workspace identity and expected candidate objects after reconnect before resuming work; distinguish transport failure from a replacement workspace. | A reattach fixture returns healthy execution but an empty checkout; the workflow reports one scoped incident and does not advance the publication checkpoint. |
| Axel | **Mitigate:** validate reconstructed objects and current remote base/ref before an eligible authorized publication; refuse partial or mismatched tree, missing evidence, changed base, or denied operation. | Tests prove loss after validation does not produce duplicate PRs, an unverified commit or an approval bypass; full applicable hosted checks and review still gate handoff. |
| Workflow operator | **Recover:** record whether the exact candidate and evidence were restored, any revalidation required, and the resulting authorized branch/PR receipt. Record workspace recovery separately from GitHub access. | Verified base, complete tree, commit, validation and PR association, or an explicit remaining blocker; no claim that the vanished workspace itself recovered from a healthy replacement. |

These safeguards are proposed, not completed implementation. The previous
workspace and the recovered Jobbot candidate's publication remain unverified; no platform-wide
cause or outage duration can be inferred.
