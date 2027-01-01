# Autonomous blocker recovery: registry and triage contract

**Status: proposed phase 1 design only.** This document describes a durable,
owner-visible registry of recovery work. It does not implement a dispatcher,
register live dependencies, alter the board, or grant execution authority.
The eventual system should make routine recovery work self-starting while
leaving authorization and acceptance with their existing owners.

A status dashboard may correctly report that a capability is unhealthy
without knowing which task is affected, what would prove recovery, or
whether anyone is investigating. A red indicator is not executable work.
Conversely, a failed historical route or a stale observation is not proof
of a current blocker. The objective is to turn each *verified affected
gate* into accountable recovery work, not to maximize retries or keep all
workers busy.

## 1. Phases and boundaries

Deliver the following in independently reviewable increments.

| Phase | Deliverable | Acceptance boundary |
| --- | --- | --- |
| 1 | Canonical recovery registry and classification | Typed logical contract, synthetic reducer and integrity fixtures, then scoped read-only pilot |
| 2 | Autonomous dispatch and bounded recovery playbooks | Eligible selection, deduplication, event wake and periodic backstop; approved operations only |
| 3 | Verified downstream resumption and visible trace | Exact exit evidence, idempotent dependency reevaluation and private dashboard/queue projection |
| 4 | Recovery measurement and tuning | Qualified observed intervals, censored events, comparable baseline and owner-approved changes |

This design defines the first phase, its dependencies, and the contracts
the next phases must respect. Acceptance of the design is not acceptance
of the future reducer or live pilot. A phase 1 pilot may identify candidates
and present advisory next steps, but may not dispatch operations. A
source-only implementation later requires its own tested entry point and
review. Enabling real integrations or modifying permission boundaries
remains a separate decision.

Existing [lifecycle records](lifecycle-foundation.md) are a bounded,
synthetic local experiment. Their immutable evidence envelopes, revisions,
operation receipts and advisory readiness evaluator provide useful
precedent. The [dependency design](kanban-dependency-management.md)
distinguishes an accepted prerequisite from an informational link and
does not claim an available online dependency writer. Neither is a
production recovery registry. Readiness must not be upgraded to action
authorization merely by importing a reducer.

The [native execution evidence contract](native-execution-authorization.md),
[execution checkpoint contract](execution-checkpoint-contract.md) and
[sanitized service design](sanitized-kanban-contract.md) retain their
separate roles. The [workstream experiments](rune-workstream-wip-experiments.md)
are measurement guidance, not permission to change scope, capacity or
operating hours.

## 2. Authority, scope and the single registry

Maintain one authoritative recovery record for each scoped gate episode.
The board remains authoritative for task identity, revision, priority,
workflow status and acceptance. The approved queue registry, if available,
owns stream membership and step order. Neither should independently
duplicate the recovery registry's diagnosis, attempt history or next-check
state. A dashboard may cache a projection but is not a mutation API.

Prefer colocating the recovery journal and projection with an authenticated,
owner-visible storage boundary that supports revision-checked atomic
appends, receipt reconciliation and a coherent read of authorized records.
The registry references current board and queue revisions and source
evidence rather than copying approvals, card bodies or credentials.
A private local prototype with invented inputs may exercise the contract;
it is not the canonical live registry. Do not present a scratch file,
a chart, local database, static Site snapshot or prose report as the
authoritative online state. If the adapter does not support the intended
operations, expose that limitation and retain the existing reporting
surface. Do not improvise a second live writer.

For a live read, bind the selected task/gate to the authenticated workspace
and profile, source identity, applicable task/contract revision and
current audience. Scope every identifier, receipt, graph query and
projection. Only the owner and already authorized readers see operational
items; the public repository contains invented examples, no actual private
board IDs, queue contents, incident evidence, internal hostnames or
credentials. Store opaque evidence references, not command outputs or
unredacted operational records. References are not evidence truth or
authorization by themselves.

The existing board's column convention matters:

- **In progress** means scoped work is actually underway with an accountable
  worker or bounded active monitoring; a dormant wait does not consume WIP.
- **Backlog** may carry an unmet prerequisite, external wait or tooling hold
  plus a next actor and condition. It is not an owner request.
- **Blocked** requires a specific current owner action that unlocks work.
  Do not move an internal or external cause there merely because it delays
  a release.
- **Ready for review** requires a qualified artifact and its applicable
  acceptance evidence. A future, conditional owner action is not ready.
- Completion remains the card's accepted outcome; recovery of a prerequisite
  is not completion, a merged source patch is not runtime recovery, and
  none implies permission to merge or deploy.

The first pilot is observation-only and must reconcile its records against
exact board and source receipts. In later phases, an operation may be
eligible only after the real authority boundary rechecks it. A scheduler
observation or registry record cannot manufacture an approval.

## 3. Logical record and lifecycle

Define a versioned logical schema before assigning persistent wire names.
The following fields express the contract, not a new public API.

| Field group | Required content and constraints |
| --- | --- |
| Identity | Scope (workspace/profile), stable opaque gate ID, episode ID and contiguous record revision; gate references affected stable card/step identities, independent of titles and grouping |
| Binding | Exact relevant task and acceptance-contract revisions, artifact/source/head/environment identity, operation class and gate predicate; a changed required binding starts reevaluation |
| Cause | Stable cause episode ID when verified shared, affected-gate relations, causal confidence (confirmed, hypothesis, unknown), distinct original route and any alternate qualified route |
| Observation | Source adapter identity and revision/cursor, evidence reference/digest, result, source-event UTC if known, verified observation UTC, applicable expiry; observation time is not the start of a failure |
| Current state | Open, condition-waiting, action-eligible, attempting, verification-required, recovered, superseded or cancelled; retain prior revisions, never remove a failure silently |
| Classification | Recoverability category, missing constraint(s), whether an actual owner request is ready, accountable next actor, permitted next action/check, measurable exit predicate |
| Control | Work calendar/policy revision reference, WIP/lanes, existing approval reference or missing permission, attempt budget, exact retry class and next eligible observation window; control record is not the authority |
| Linkage | Required dependencies and reverse affected-gate projection, work episode, attempt and evidence references, accepted trace revision; relationships are distinct from a hierarchical queue |
| Audit | Actor provenance, operation key and payload digest, expected registry and affected-record revisions, causal event/revision, supersession and reason |

Observations are immutable. One gate episode starts when a scoped unmet
predicate is verified; if earlier onset is unknown, record that explicitly.
A recovery is an exact positive observation of the same bound exit
predicate, or an explicitly authorized change of the required route
followed by the new predicate's qualification. A release, scope or
requirement change may supersede an episode rather than falsely resolve
it. Reappearance after recovery creates a new episode linked to the old
one. A partial failure, stale evidence, lost receipt or process crash
requires reconciliation, not assumed success.

A registry reducer takes an explicit UTC evaluation instant, snapshot
revision, scoped authority observations, and the referenced dependency
snapshot; it performs no I/O and does not read the clock implicitly.
Reject source-event and observation timestamps later than the evaluation
instant, ambiguous timezones, contradictory binding or out-of-order
revisions. An expiry timestamp may be in the future; evidence becomes
stale at the exact expiry instant or later (evaluation time >= expiry).
A past expiry is stale evidence, not a malformed future observation.
An expiry before the known source event is inconsistent. If expiry is
missing or cannot be derived from the qualified observation policy,
freshness is unknown. An observation can expire before another item in
the same dashboard. The projection indicates source revision, current
observation age and whether coverage is partial. A global refresh time
cannot refresh an individual witness. A stale or missing record displays
unknown/revalidation required, never healthy or a zero-blocker claim.

Proposed event types include observed failure or unmet predicate,
classified, evidence attached, caused-by linked/unlinked, actor or next
condition revised, attempt reserved/started/finished or uncertain,
verification observed, recovered, superseded and cancelled. For each event
the actor, source identity and original revision must be retained.
Schema evolution must preserve the old interpretation of an event or
explicitly version the reducer; never retrospectively rewrite a recorded
trace.

## 4. Classify by recoverability, not color

Classification is a separate axis from whether the gate is currently
unmet, whether a card is eligible, and whether an owner action is
appropriate. Multiple constraints can coexist. Record all; do not
arbitrarily promote a single cause without evidence.

| Category | Evidence needed | Next actor and disposition | Exit condition |
| --- | --- | --- | --- |
| Eligible agent recovery | Verified obstacle; an applicable authorized diagnostic or corrective operation is available | Kepler or accountable worker; active only while actually working or bounded monitoring | Exact scoped verification of correction |
| External wait | Known unmet prerequisite or pending external event, no eligible corrective operation now | Named external source or dependency worker; wait in Backlog with a condition watch | Verified dependency/receipt at required revision |
| Tool or policy hold | Exact capability failure, missing supported path or explicit deny | Kepler investigates permitted evidence; defer unknown availability, never retry a hard denial by default | Original required capability and predicate verified by allowed means, or separate owner-approved replacement and qualification |
| Owner decision | A real, currently necessary action requiring the owner and an understandable verified handoff | Owner; specific action, impact and what it unlocks, only when ready and allowed | Actual decision or owner-provided receipt at correct scope |
| Unknown / stale | Missing, incompatible, expired or conflicting evidence | Revalidate using a permitted read or wait for a supported capability; no assertion of root cause | Fresh consistent evidence and reclassification |

A successfully authenticated read cannot prove write access, a supported
local operation cannot prove that another subprocess has permission,
and an alternate verified path cannot erase the failure of the original
required path. A policy denial is not a transient network timeout.
Use the [cloud validation postmortem](../../outages/2026-12-31-cloud-validation-network-policy.md)
and [GitHub authentication postmortem](../../outages/2026-12-13-github-authentication-loss.md)
for precise distinctions; neither authorizes a retry. The
[execution authorization incident](../../outages/2026-12-23-cloud-execution-authorization.md)
and [workspace continuity incident](../../outages/2026-12-25-cloud-executor-workspace-continuity.md)
illustrate why a successful separate attempt may qualify mitigation without
establishing original recovery.

When evidence completes a formerly ready owner action unsuccessfully, retire
the obsolete instruction immediately in the projection. Reclassify the
actual result, including any newly verified dependency; do not keep a
failed command visible as an actionable deferred handoff.

## 5. Shared causes and dependency reasoning

Treat an unmet gate as a scoped predicate, not a textual error string.
Two gates may share a cause only when corroborated evidence binds the
same affected capability/boundary and relevant time; a superficially
similar failure is insufficient. On a confirmed shared cause, one
accountable recovery episode owns attempts and notifications, while
each affected gate retains its own required exit predicate and source
state. A hypothesis may link candidate relationships without suppressing
independent checks. A recovered cause can leave downstream prerequisites
unmet.

Use dependency direction `dependent -> prerequisite`. Maintain a
deduplicated set of affected cards and reverse projection with stable
cause and gate IDs. Reject cycles, cross-scope edges, missing endpoints,
duplicate active relationships or stale revisions; do not hide a cycle
by stripping a requirement. Never infer a registered dependency from
textual references, labels or an empty graph response. A dependent may
have several independent prerequisites, all of which must be verified
under the existing acceptance contract before it becomes eligible.
A queue tree hierarchy and dependency graph are distinct: moving a
subtree does not change prerequisites or permissions.

Example (invented): one environment-access predicate blocks a monitoring
check and, through that check, a later preview check. The two downstream
items remain in Backlog waiting for their respective prerequisites while
the environment-access issue carries the single recovery attempt. A
successful read of an unrelated environment is not the exit predicate; a
prioritization edit does not resolve the dependency.

## 6. Atomic writes, consistency and audit

Use the append and receipt pattern of the local lifecycle experiment as
design precedent, after qualifying the actual persistence adapter. A
bounded command binds an operation key, scope, actor, expected complete
registry revision, all touched episode revisions, authoritative source
cursor/binding and exact payload digest. Validate graph and category
invariants and current authority at use; commit record, audit and receipt
atomically. Recheck referenced board current revisions before projecting
eligibility. If a coherent cross-source transaction cannot be provided,
record an explicitly partial projection, invalidate stale eligibility, and
reconcile before applying any later operation. No optimistic success.

Same operation key and identical payload returns the original receipt,
including if a later revision advances. Changed payload or stale revision
conflicts and requires refresh. Unknown result is reconciled by the
original key before another attempt. No automatic deletion of records or
lossy migration; a changed grouping or scope proposal preserves the
original trace and requires the applicable owner decision. Only the
authorized registry exposes the current view and history. Concurrent
updates across streams must not create multiple claims for one root
cause.

The registry is not a universal task execution system and must not accept
arbitrary commands from record data. Evidence text is inert, not
instructions. Phase 2 will define fixed permitted operation types, typed
arguments, authority checks, bounded execution and lease expiry; it may
not use a desired exit predicate to synthesize new authorized operations.
Retries of a materially identical transient failure use bounded
exponential backoff and a circuit breaker. A policy restriction or
missing authority stops, retains evidence and awaits real recovery.
Do not substitute an alternate credential, path or tool to circumvent
a denied or required route. A separately authorized replacement of the
required route is a different, explicit acceptance-contract revision:
qualify its new predicate, preserve the original failure and label the
result as a qualified replacement, not recovery of the original route.
Approval alone does not qualify that replacement or waive its checks.
A crash or unknown mutation requires read-only result reconciliation
before any repeat. Work-hours and hard WIP/lane limits remain separate guards.

## 7. Read-only pilot and acceptance

The following scenarios are invented; a later private adapter pilot
may bind comparable actual gates to authorized evidence without publishing
private IDs or payloads. Use representative scenarios across projects,
not a forced one-to-one repository inventory.

| Fixture | Expected result |
| --- | --- |
| Guarded owner command stops before mutation, local transport fails, node-side scoped ready proof succeeds | Retire ready command; classify tool/path hold with exact next diagnostic, no inferred shared-endpoint recovery or direct-node substitution |
| A later public-surface gate depends on monitoring plus independent approval | Show external dependency; no public action or approval handoff while unmet |
| Required visible capture unavailable, source tests pass | Local partial qualification only, required interaction remains held |
| Bot dependency branch unchanged after requested refresh | External wait with next observed head change condition; no repeated bot action |
| Explicit network policy deny during mandatory local test, linked connector reads succeed | Tool/policy hold, distinct route, no retry or synthetic bypass; report not an assertion failure |
| Actual owner review qualified, then head changes | Invalidate prior readiness, no stale owner request until new exact qualification |
| Multiple gates same confirmed cause, one uncertain attempt | One recovery episode and original receipt reconciliation, preserve all affected gate exit predicates |
| Stale partial dashboard and newly added unknown gate | No claim clear, no freshness inferred from render or other items |
| Known observation at evaluation time; expiry one second later, then evaluation exactly at expiry | Fresh until expiry; stale at equality; a future observation is rejected even if expiry is valid |
| Original required route denied; separately approved replacement predicate satisfies its own immutable contract | Replacement qualified, original failure retained; approval without verification or unapproved workaround remains held |
| Approved regrouping moves a stable task into a different stream | Current projection follows approved revision; historical replay retains original branch, actor and skip reason |
| Two conflict writers or attempted cross-profile relation | Fail closed, unchanged prior committed data, exact receipt or conflict |

For phase 1 implementation, start with pure deterministic reducer fixtures
and append/receipt fault tests using invented data. Prove category and
state independence, absence of cycles and orphaned references, source
revision binding, observation expiry, owner request retirement, immutable
history, conflict handling and no implied authorization. Test wrong
bindings, changed task or policy, partial source coverage, owner handoff
already handled, negative exit evidence, and stale/missing graph data.
Use a correct source-declared dependency relation and owner-specific
status in all examples. An observation passing a schema alone does not
qualify its truth.

Before an owner-private pilot, demonstrate the adapter's actual
capabilities and access isolation, coherent source reads, exact accepted
operation/receipt identities and rollback of any experimental data through
the supported owner control path. Confirm no unrelated changes to board,
workflow, approval or Site audience. Display all selected pilot gates
with stable identifiers, actor, source and next condition, while
explicitly labeling untriaged or unavailable coverage; a partial pilot
never asserts full portfolio health. Review coverage of the five fixture
classes before moving to real autonomous dispatch. Design and prototype
success must not be advertised as a live recovery mechanism.

### Initial observation baseline (read-only onboarding)

The selected private pilot exposed a distinction the initial episode journal
cannot represent by itself. Thirteen selected current observations covered
all five recoverability classes: four met, six unmet and three unknown.
A direct advisory snapshot represented all thirteen; only four independent,
actually unmet observations were admitted to a local journal. Exact receipt
lookup, identical replay, changed-payload rejection, expiry, binding mismatch
and incomplete-coverage controls passed. Admission of an initially met or
unknown predicate was correctly rejected. Current next-action metadata also
disagreed with two newer source observations; those discrepancies required
reconciliation, not fabricated owner readiness. These are aggregate
results of a scoped, read-only experiment, not public operational records,
proof of live persistence, a complete portfolio inventory or phase 1
acceptance.

Do not weaken fresh-unmet episode admission to import preexisting state.
Instead, propose a separately versioned, immutable **observation baseline**
for initial read-only onboarding. A baseline is not an episode, attempt,
recovery, approval, or journal operation. It captures the selected scope,
explicit coverage manifest and independent current observations, including
met and unknown without an invented prior unmet predicate. Keep it distinct
from the append journal and from the authoritative board. A later coherent
snapshot supersedes a baseline projection by reference; it does not delete
or retrospectively reinterpret old observations. The baseline is an
advisory, derived observation until a real adapter is qualified. Do not
claim that a local file or synthetic digest is authenticated provenance.

A baseline has a separate identity namespace: scoped stable gate and
selection-series identity, an opaque baseline record ID and a contiguous
baseline revision within that series. This sequence is independent of
provider/source revisions, registry revisions, and episode/journal record
revisions. An immutable successor references the prior baseline identity
and revision; it never consumes an episode ID, episode revision or journal
operation key. Baseline observations reuse only the applicable non-episode
binding and observation fields from section 3: source identity and exact
source cursor or revision, actual observation and source-event times
(unknown when absent), evidence reference and digest, explicit result and
qualified expiry policy. No episode ID or episode-only identity, revision,
receipt or attempt field is inherited. Record the selected gate manifest,
declared dependencies and any unavailable coverage. Bind policy,
task/contract, artifact, environment and dependency revisions; a read
adapter returns observations and capability limitations, not permission
to operate. Re-read independently observed current bindings
and source revisions before the projection. Preserve unresolved conflicts
and reject mixed, stale or incompatible sources; if a coherent selected
snapshot cannot be verified, label it partial and suppress readiness.
A read receipt freshness window does not establish continuous runtime
health; an unknown or expired witness remains unknown. Do not infer a
dependency or an owner handoff from a title, board text, report or the
mere presence of an observation.

Only an independently verified, current, unmet predicate with a fresh
observation may start a new episode using the existing append contract.
Record the observed onset as such, with earlier onset explicitly unknown;
the new episode may reference the baseline without promoting it into a
prior failure or silently reversing its original result. If an initially
met baseline later becomes unmet, use the actual new verified observation
and ordinary fresh-unmet admission. Initially unknown evidence requires
revalidation; unknown becoming met resolves an observation uncertainty,
not a failure episode. Only an actual episode with a qualified bound exit
can contribute recovery credit. Existing journal replay, source-order,
supersession, cause-witness, scope and exact receipt semantics stay
unchanged. No baseline field grants dispatch or a write capability.

Qualify the real read adapter against the selected source contracts before
using its observations outside a local report. Enumerate only supported
read operations, verified owner/profile/audience boundary, bounded
selection, pagination and source-version semantics. Record exact read
receipt IDs or explicit absence; do not treat a locally generated
digest as a provider receipt. Compare source metadata before and after
each bounded acquisition, re-read selected bindings independently, and
disclose non-atomic cross-source coverage. If evidence changes during
the read or the audience cannot be verified, force the affected current
projection to unknown and coverage to partial; retain the previous qualified
observation only as historical evidence with its original age, never as
current readiness even if its prior expiry has not elapsed. Never silently
retry a denied source. Retain only necessary evidence references. Discard
experimental local derivatives through their scoped local control path
without touching source data; verify that the original source record,
board, workflow, approval and audience remain unchanged. No live baseline
writer, adapter installation, dispatch, or permission expansion is
authorized by this design.

The next acceptance increment must demonstrate the following with
invented negative controls and an authorized selected read-only pilot:

| Case | Evidence required |
| --- | --- |
| Initially met, unknown and unmet | Preserve distinct baseline results and independent baseline identity/revision; no inherited episode fields, synthetic failure, recovery, duration or owner handoff; only a fresh unmet episode may enter the journal |
| A later observation changes a baseline predicate | Bind new receipt and exact source revision, retain prior baseline and source ordering; a newly verified unmet predicate starts an ordinary episode |
| Changed binding, source drift, missing source time/expiry or partial coverage | Re-read or display unknown; suppress readiness, no portfolio-wide clear claim |
| Conflicting owner-action metadata | Surface discrepancy without manufacturing eligibility; reconcile authoritative record and actual owner request before any handoff |
| Read-only adapter and experimental cleanup | Exact source/receipt identity, declared capability and audience unchanged, evidence of bounded local cleanup without any source mutation |
| Existing episode history | Existing journal admission and exact replay/lookup remain unchanged; no baseline-derived recovery credit or duplicate episode |

A later phase 2 dispatcher may consume only separately qualified
episode/eligibility records at their current binding and authority boundary.
It must not treat the baseline as an operation queue or use its state to
reserve a lease or wake a recovery playbook without the normal admission
and revalidation. Phase 3 can display baseline coverage and unresolved
discrepancies alongside actual trace history; phase 4 excludes all
baseline-only observations (met, unknown and unmet) from recovery,
time-to-recovery and avoided-intervention measures. Only a separately
admitted actual episode with a qualified measured interval and bound exit
can contribute those measures under the existing comparison rules.
A baseline-only discovery is not a recovered blocker. This increment
remains design-only pending separately reviewed implementation and a
qualified read-only adapter.

## 8. Later projections and measurement

The future dispatcher consumes the qualified registry, not the dashboard.
A relevant source event may make a condition eligible for reevaluation;
a periodic backstop catches missed events, and no-op checks remain quiet.
Capacity admits work only when its scoped action is already authorized,
the prerequisites are met and an accountable lane exists. A recovery
event triggers revalidation of its downstream closure rather than a
blind resume. Record exact selected/skipped reasons, decision-time
queue revision, attempts, verified exit and next-check condition. A
historical scheduler replay uses its decision-time tree, not current
grouping; a proposal preview does not alter live state. Distinguish
hypothetical animation from observed trace and provide a static,
accessible alternative. No display action dispatches work by itself.

For later measurement, distinguish elapsed time, eligible time, actual
work, owner wait and externally blocked intervals; unknown onset or
end is censored, not zero. A recovery rate counts verified exits under
the bound contract, not successful API calls, retries or merged PRs.
Owner interventions avoided require a defensible comparison rather than
guessing a counterfactual. Follow the
[workstream experiment design](rune-workstream-wip-experiments.md) for
prospective baselines, time strata, comparison gates and approval of
capacity/roster changes. A new dashboard metric must not change a
safety or test gate.

The phase 1 completion criterion is a reviewed contract and qualified
registry prototype/readonly pilot with truthful evidence and authority
boundaries. The owner should eventually be asked only for actions that
genuinely require them; additional phases deliver that capability and
demonstrate its utility, rather than claiming it on the strength of this
document.
