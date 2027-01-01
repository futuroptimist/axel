# Postmortem: repository validation stopped by cloud network policy

**Observed:** December 31, 2026, approximately 4:09 p.m. Pacific
(January 1, 2027, 00:09 UTC).
**Status:** contained; the original full validation path has not been
verified recovered. The precise subprocess that requested GitHub access
is not yet established.

## Impact and timeline

- A documentation-only release-engineering candidate for
  [DSPACE] at public base
  `064ae1865a8f620137522da38e2da083c6097498` was being qualified.
  The frozen dependency installation and focused formatting, local
  links, spellcheck, applicable pre-commit hooks, scenario arithmetic,
  and Mermaid parsing completed successfully.
- The repository's required local suite was invoked through its normal
  `npm test` entry point. The documented browser-unavailable exception
  was used for end-to-end tests; it did not waive root unit tests.
  The retained 586-byte output progressed through the pretest process
  generator and displayed `Running root unit tests...`. The outer
  runner buffers the subprocess output; no specific failing test,
  completed count, or assertion result was observed.
- At approximately 00:09 UTC, the cloud execution result reported:
  `Unified exec process failed: Network access to "https://github.com:443" was blocked by policy.`
  The command ended without a final suite verdict. The candidate and
  successful targeted evidence were preserved. No branch, pull request
  (PR), merge, deployment, or credential change was made for this
  candidate.
- At approximately 00:10 UTC, the maintainer was notified of the
  interruption and received the completed draft separately. The
  uncompleted required gate was not relabelled as a pass or a test
  assertion failure. Exponentially backed-off retries were deliberately
  not attempted: an explicit deny is not evidence of transient
  congestion.
- Subsequent authenticated connector reads of six public repositories
  and four pending PR heads succeeded. A separate owner-private Site
  source sync and publication also succeeded. These are positive
  controls for different capabilities, not recovery of the affected
  subprocess or proof that its request was authorized.
- At approximately 00:38–00:39 UTC, local-only source and object
  inspection found a concrete hypothesis: the checkout is a partial
  clone and a root test reads historical Git trees and diffs. No
  live network request or denied command was retried for this inspection.

No application, production outage, authentication loss, or wider
platform outage was established. The known impact is interruption of
the candidate's mandatory qualification and delayed PR handoff. The
duration of the affected capability remains unknown.

## Cause and contributing conditions

The immediate cause is the explicit cloud policy denial of a request
to GitHub. The evidence does not identify the initiating child process,
why that request was attempted or denied, or whether the policy had
changed. There are distinct mechanisms in the earlier
[GitHub authentication incident](2026-12-13-github-authentication-loss.md)
and [execution authorization incident](2026-12-23-cloud-execution-authorization.md);
neither should be used as the diagnosis here.

The failed assumption was that an installed, exact, apparently local
checkout was sufficient for a hermetic root suite. A read-only
inspection of the preserved source at the public base found
`remote.origin.promisor=true`, `remote.origin.partialclonefilter=blob:none`,
and a non-shallow checkout. A local object inventory with lazy fetching
disabled returned 60,270 reachable local objects and 18,121 promised
missing objects. This count describes that checkout at inspection,
not every clone or an outage rate.

The exact [quest-history regression test] imports
[the quest-history generator], sets its reference to HEAD unless
already supplied, and executes the generator in a subprocess. The
generator examines three immutable historical commits and uses
`git diff --name-only --diff-filter=A` for each release interval.
Git's rename detection may require blob contents even when the output
contains only filenames. Pure local tree enumeration and intersection
with the missing object inventory gave these results:

| Reference | Unique quest blobs | Missing locally |
| --- | ---: | ---: |
| `fc840def24c5140411d2892f468960acb8250681` | 3 | 2 |
| `93a834691af174b3c8b9895e9a27ce72e10e8299` | 10 | 10 |
| `d956e807d49114da2d0ff28aacef91341813bf82` | 22 | 22 |
| HEAD at the inspected base | 248 | 0 |

The first historical interval has nine path additions, two deletions
and one changed common path. One deleted blob and all nine added
blobs are missing locally. The other two intervals include historical
blobs that are missing as well. This makes an implicit promisor fetch
during historical rename analysis a specific, testable hypothesis.
It does **not** establish that this test was executing when the
denial occurred or that the real checkout actually attempted the fetch.

A separate synthetic fixture then tested that mechanism, using only a
temporary local `file://` repository and never a live network endpoint.
It created two edited renames and seven unrelated additions, cloned with
`blob:none` and no checkout, and compared the same name-only additions
query against a complete local repository. The full and partial-clone
outputs matched exactly (seven added paths, excluding the two renames).
The partial clone had 12 promised missing objects before the query and
one afterward, and its local process trace recorded one lazy-fetch child.
This proves the mechanism can occur while preserving the intended rename
semantics. It is an independent local fixture, not a reproduction of
the original cloud denial, and does not prove the actual initiating
subprocess or recovery.

Other plausible triggers include a build or external dependency
inside the root suite. For example, the [build-output test] calls
the application build when the distribution directory is missing;
that directory was absent in the inspected checkout. The
[aggregate runner] does not identify which child was interrupted
until its buffered output is returned. The exact initiating process
and policy decision must remain unknown until directly attributable
evidence is available. Static paths and funding URLs are not proof
of actual execution or network access.

## Hypotheses and safe investigation

| Hypothesis | Current evidence | Discriminating evidence |
| --- | --- | --- |
| Historical Git diff triggers a lazy fetch | Partial clone; missing old blobs; real history-dependent test and rename candidates; synthetic local-only lazy-fetch mechanism demonstrated. | Preserve a sanitized caller receipt during an independently permitted normal validation; strengthen fixture with mocked classification and required object set. Never induce a live policy denial. |
| Build or another dependency performs an unexpected live acquisition | Missing distribution at inspection; build-output test calls build when absent. | Trace declared build inputs and mocked subprocess invocations; inventory required local objects and dependency artifacts before qualification. |
| Authorization or platform policy changed during an otherwise permitted operation | Error identifies explicit policy denial, but not initiating rule or request identity. | Obtain an authorized platform diagnostic with stage, target class, policy category and time. Do not infer configuration changes from connector health or request a policy exception. |

The first hypothesis is the strongest current source-level lead.
Before any recovery claim, capture a sanitized stage-level process
receipt from a permitted normal validation attempt. Distinguish a
previously permitted operation interrupted by policy, an operation
that never had permission, an implicit undeclared dependency
acquisition, and transient transport failures. Do not expose raw
environment variables, credentials, private checkout paths, or
unrelated request data.

## Containment and follow-up

The completed local document, source identity and targeted test
receipts were retained independently of the interrupted process.
Keep those receipts scoped: they do not imply success for the full
suite. The approved [execution checkpoint design and implementation]
is an existing pure validation mechanism, not a source of additional
authorization. Prefer extending its evidence model rather than
introducing a second incompatible incident mechanism.

| Owner | Action | Completion evidence |
| --- | --- | --- |
| Axel | **Detect:** record bounded stage ID, expected source identity and input manifest, start/end time, sanitized failure class, partial output completeness, and whether an original-path retry is permitted. | Synthetic fixtures classify explicit denial (no retry), authorization change, 429/temporarily unavailable transport (bounded backoff where permitted), test assertion failure, and interrupted/no-verdict separately. A partial output cannot become a pass; one incident produces one notification. |
| Axel and repository maintainers | **Prevent:** inventory historical Git objects needed by tests, plus pinned dependency/build inputs, before declaring a source checkpoint qualification-ready. Avoid undeclared lazy fetches; require complete reviewed input closure before normal validation. | A missing-history fixture fails early at source-input qualification. A complete independently verified synthetic fixture exercises the unchanged semantic checks without undeclared egress. Legitimate renames and new quests are distinguished; no blanket `--no-renames` change, skipped stage, or relaxed assertion. |
| DSPACE maintainers | **Diagnose:** preserve per-stage progress and sanitized subprocess failure provenance instead of relying solely on buffered suite output. Keep test-required history distinct from optional refresh behavior. | A fixture interrupts during metadata generation, Vitest history checking and build; each identifies the actual stage without exposing sensitive values or turning an incomplete check into green. |
| Axel | **Recover:** preserve exact candidate bytes and independent checks, and reconcile policy and required inputs before resuming. Retry transient failures only with explicit permitted classification, bounded exponential backoff and jitter, and a stop budget. | Negative fixtures demonstrate that a policy denial, unknown authorization, mismatched source or unavailable prerequisite cannot schedule a retry or be relabelled as recovered. |
| Workflow operator | **Verify:** run the original required suite only when the original execution path and required input acquisition are genuinely permitted. Qualify the exact resulting candidate and unchanged mandatory hosted gates. | Actual attributable successful normal-path receipt, full required local and hosted checks and fresh review on the exact head, without weakened checks. A successful unrelated connector or Site operation is not a recovery receipt. |

The preventive design should first be exercised with deterministic,
synthetic fixtures. Any repository-specific change to the way
historical inputs are represented must preserve documented quest
classification semantics and go through ordinary review. Prepared
inputs and their provenance are proposed workflow improvements, not
permission to reattempt or reroute the denied request. A maintainer
should not have to perform repeated manual permission or credential
changes to get a routine validation through.

At the time of this report, the candidate remains unqualified and
the affected root suite has not recovered. The follow-up proposals
are not implemented by this report.

[DSPACE]: https://github.com/democratizedspace/dspace
[quest-history regression test]: https://github.com/democratizedspace/dspace/blob/064ae1865a8f620137522da38e2da083c6097498/tests/newQuestsList.test.ts
[the quest-history generator]: https://github.com/democratizedspace/dspace/blob/064ae1865a8f620137522da38e2da083c6097498/scripts/update-new-quests.mjs
[build-output test]: https://github.com/democratizedspace/dspace/blob/064ae1865a8f620137522da38e2da083c6097498/tests/buildOutputValidation.test.ts
[aggregate runner]: https://github.com/democratizedspace/dspace/blob/064ae1865a8f620137522da38e2da083c6097498/run-tests.js
[execution checkpoint design and implementation]: https://github.com/futuroptimist/axel/pull/286
