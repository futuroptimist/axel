# Postmortem: local workspace missing after a successful cloud attachment

**Observed:** December 27, 2026, approximately 01:29–01:33 Pacific
(09:29–09:33 UTC).
**Status:** remote source and independently saved artifacts remained
available; recovery of the original workspace and its uncommitted
changes was not established.

## Impact and timeline

- The maintainer merged [World #18] at
  `4c016465e4ffc6c826b45960d596cf53d0739857` at 09:17:58 UTC.
  A private preview was successfully published from the corresponding
  candidate, whose local test run recorded 65 passing tests. Signed-in
  live rendering remained unverified.
- At approximately 09:29 UTC, a worker attempted to branch from its
  previously verified World checkout. Git reported that the repository
  did not exist. A read-only check found preceding local project
  directories, an unmerged candidate, and tool caches absent.
  A fresh checkout of the public GitHub source succeeded. The unmerged
  candidate's exact prior bytes were not recovered; reconstruction
  continued from retained design evidence and separately saved assets.
- An independent project wiki worker also reported its preceding
  local checkout missing after reattachment. Published private sites
  and independently saved artifacts remained available. The wiki
  worker's source reconstruction was still in progress.
- At approximately 09:33 UTC, a separate attachment to the same listed
  cloud computer succeeded, but the previously validated Axel
  [December 25 report] checkout, draft pair, and local test log were
  absent. Current storage showed approximately 1.8 GiB used and 17 GiB
  available after reconstruction was already underway. The merged
  [Axel #281] source remained available at
  `c967a97d8684226f70e9e749bd895c793994aff7`.
- A third project worker recovered the exact saved private-site source
  through the supported source retrieval interface, including its
  original model assets, renderer and test files. The live site was
  unchanged. Recovery was independent of the missing local workspace.
  No maintainer device action or live operational replay was required.

## Cause and mitigation

This is a distinct recurrence of the continuity failure documented on
[December 23](2026-12-23-cloud-executor-workspace-loss.md) and
[December 25](2026-12-25-cloud-executor-workspace-continuity.md).
The observed symptom is missing previously verified local content
despite healthy attachment. The precise transport and initiating cause,
time of original workspace loss, and recoverability of the original
workspace remain unknown. In contrast to December 25, no executor-key
change error was established in this occurrence. Healthy GitHub reads
and source recovery do not establish workspace continuity or prove
platform-wide failure, deletion or unauthorized access.

Verify the expected checkout objects and independent checkpoint
receipts before resuming work. Keep three states distinct: exact
merged source restored, independently saved artifacts recovered, and
uncommitted local candidate reconstructed. The last state is not an
exact-byte recovery unless its expected identity is verified.
Requalify rebuilt candidates under the repository's normal gates;
never carry a previous validation receipt onto different source.
Preserving or recovering an existing private publication is not
evidence of signed-in live behavior or authorization to republish.

## Follow-up

Reuse the proposed `axel/execution_checkpoint.py` component and
`tests/test_execution_checkpoint.py` regression suite described in
the earlier reports; neither is implemented by this report. Add the
following additional recovery criteria to that design, rather than
introducing a separate checkpoint mechanism.

| Owner | Action | Completion evidence |
| --- | --- | --- |
| Axel | **Detect:** reconcile the expected checkout, candidate identity, and saved artifacts before using a reattached workspace; deduplicate independent affected-task observations. | Proposed fixture returns a healthy attachment with missing local checkout objects and an available remote commit, reports one scoped interruption, and does not advance validation. |
| Axel | **Prevent:** preserve authorized immutable source, binary assets, candidate patches and validation receipts outside transient workspace storage. | A simulated deletion restores exact saved inputs, distinguishes an absent uncommitted patch from a recovered one, and never exposes private artifacts or broadens access. |
| Workflow operator | **Recover:** report exact restored objects and outstanding evidence separately, requalify reconstructed candidates and keep preview/deployment operations within their existing authorization. | A reconstruction fixture fails closed on a candidate-hash mismatch and cannot mark an unverified private preview as live-validated. |

Original workspace recovery remains unverified. Public GitHub source
and private-site recoveries are evidence of separate supported paths,
not evidence that the prior workspace was restored.

[World #18]: https://github.com/democratizedspace/world/pull/18
[Axel #281]: https://github.com/futuroptimist/axel/pull/281
[December 25 report]: 2026-12-25-cloud-executor-workspace-continuity.md
