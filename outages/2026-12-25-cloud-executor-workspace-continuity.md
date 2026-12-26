# Postmortem: cloud workspace continuity regressed after reattachment

**Observed:** December 25, 2026, approximately 10:20–10:22 a.m. Pacific
(18:20–18:22 UTC).
**Status:** a replacement workspace was usable for reconstruction; the
original workspace and all of its local artifacts were not recovered or
verified at the last check.

## Impact and timeline

- The maintainer had completed two separate merges: [World #3], merged at
  `9b1e95b41b60e337c27c145e2a9ec6df39b955d8` at 18:18:56 UTC, and
  [Sugarkube #2957], merged at
  `8e759d9f0dcbd600b02011a620a655319c2d7e23` at 18:19:24 UTC.
  Their remote source and merge receipts remained intact.
- At approximately 18:20 UTC, a fresh isolated World source checkout
  encountered the error: `exec-server transport disconnected; failed to
  resume exec-server session: exec-server protocol error: executor key
  changed during session recovery`. One normal reattachment to the same
  listed cloud computer succeeded, but the previous populated workspace
  was absent. The observer also reported a read-only execution restriction;
  that restriction was respected, not treated as permission to bypass it.
- At approximately 18:21 UTC, an independent staging-runner handoff task
  attached successfully to the same listed computer and found its prepared
  handoff script directory missing. Its reported filesystem showed about
  48 KiB used and 19 GiB available. GitHub connector reads verified the
  merged Sugarkube source; reconstruction continued from retained source
  and conversation evidence, without executing Mac or cluster operations.
- A third read-only inspection at approximately 18:21 UTC found only
  newly reconstructed working directories, with about 1,008 KiB allocated
  on a 20 GiB filesystem. Several previously verified local checkouts and
  candidate patch files were absent. The repeated observations distinguish
  loss of workspace continuity from one missing shell process or path.
- The World merged source was fetched and reconciled to the expected tree.
  Original editable assets had previously been saved independently of
  the executor; their post-incident availability was not independently
  rechecked for this report. The published private preview remained
  reachable according to the observing task. Disappearance of a local
  checkout or package does not prove loss of a remote commit, independently
  saved artifact, or published site. The maintainer was notified promptly.

## Cause and mitigation

This is a new occurrence of the failure class documented on
[December 23](2026-12-23-cloud-executor-workspace-loss.md), with the additional
observed protocol error that the executor key changed during session recovery.
A common replacement environment is consistent with independent observations,
but the reason for the key change, the initiating cause, and the original
workspace's recoverability are unknown. The reported error is not evidence
of platform-wide outage, unauthorized access, or data deletion.

Successful attachment is not proof of workspace continuity. Reconcile the
expected source commit and complete tree, candidate patch hash and validation
receipt before resuming an interrupted task. The existing GitHub source and
independent artifacts may support reconstructing what is missing; assess each
separately. Requalify any candidate whose exact identity or relevant validation
receipt cannot be recovered. A reconstructed checkout or handoff does not
authorize an operational mutation, deployment, or replay. This occurrence is
distinct from an [authorization-refresh interruption](2026-12-23-cloud-execution-authorization.md)
and does not establish a recurrence of [GitHub authentication loss](2026-12-13-github-authentication-loss.md).

## Follow-up

The recovery design and proposed components in the December 23 report
remain the primary follow-up, not a second competing checkpoint system.
Extend that proposed `axel/execution_checkpoint.py` and
`tests/test_execution_checkpoint.py` to cover multi-task reattachment
and post-merge handoff reconstruction. The existing
[lifecycle foundation](../docs/design/lifecycle-foundation.md) and
[lifecycle store](../axel/lifecycle_store.py) define durable operation
identity and reconciliation, not a cloud workspace recovery interface.

| Owner | Action | Completion evidence |
| --- | --- | --- |
| Axel | **Detect:** distinguish successful attachment from verified workspace continuity, using expected candidate and artifact identities, including when the listed computer is unchanged. Deduplicate reports from tasks affected by the same observed interruption. | Proposed fixture simulates a transport disconnect and key change followed by healthy attachment to a workspace missing expected objects; two affected tasks produce one scoped incident without advancing either checkpoint. |
| Axel | **Prevent:** preserve authorized source and candidate manifests, artifact digest, validation evidence and post-merge handoff text independently of the execution workspace, without broadening access. | Proposed fixture restores a staged or merged exact source tree and handoff from a durable checkpoint after deletion of the simulated local workspace; mismatched or absent objects fail reconciliation. |
| Workflow operator | **Mitigate:** reconcile merged source, reconstruct only authorized local files, report individually which artifacts and validations survived, and hold live operations for their existing approval and evidence gates. | Exact input identity and reconstruction receipts, or explicit unresolved loss; a simulated missing handoff cannot trigger an installation or deployment automatically. |

These safeguards remain proposed. The original workspace has not been
recovered or comprehensively inventoried, and neither the cause nor the
duration of the incident is established.

[World #3]: https://github.com/democratizedspace/world/pull/3
[Sugarkube #2957]: https://github.com/futuroptimist/sugarkube/pull/2957
