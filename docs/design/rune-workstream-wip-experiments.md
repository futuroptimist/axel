# Empirical workstream and WIP experiments

**Status: proposed design only.** RUNE (Rolling Updates, Next steps, Evidence)
is a reporting interface, not a scheduler or permission system. This document
proposes measurement and decision rules for choosing a sustainable workstream
roster, active work-in-progress (WIP) target and execution capacity. It changes no
live roster, limit, automation, workflow, approval, or deployment.

The goal is more accepted outcomes with less avoidable owner waiting and
rework, rather than more activity. A roster that is too narrow may leave
capacity idle during CI or reviews; one that is too broad may increase
context switching and queue age. Both are testable hypotheses, not facts.

## 1. Separate the capacity knobs

| Variable | Meaning | Example (synthetic) |
| --- | --- | --- |
| Roster | Number of named outcome streams in the update, including waiting streams | 8 |
| Active WIP | Distinct eligible cards with an accountable active worker or bounded active monitoring | Target 4 or 5, hard maximum 6 |
| Execution lanes | Simultaneous resource-consuming validation jobs, not named streams or cards | At most 2 heavy jobs |
| Review queue | Qualified artifacts awaiting a specific owner action | 3 PRs |
| Eligible capacity | Approved project-work time and available verified capabilities | 4 hours |

Measure actual values, not configured ceilings. A stream can contain several
cards; a card can have several artifacts; a single artifact can require multiple
jobs. Do not count an artifact or job as an extra card. A waiting stream can stay
on the roster without consuming active WIP. Distinguish an actively observed
gate from a dormant wait. A shortage of eligible work is not a reason to invent
work or widen scope.

Honor the tenant and action boundaries in the
[sanitized kanban contract](sanitized-kanban-contract.md),
the [effort rubric](kanban-subtickets-effort.md), and the
[execution evidence contract](execution-checkpoint-contract.md).
Only an owner-approved policy may change the roster or limits. Existing work
hours, permissions, manual gates and repository requirements remain hard constraints.

## 2. Event and evidence contract

Use a versioned, append-only private analysis dataset with stable opaque IDs
for the board, stream, card, work episode, artifact and observation. Prefer
authoritative lifecycle events and actual acceptance receipts over snapshots.
A revision or source cursor must identify each event; deduplicate by source
and stable event identity before deriving intervals. Store event time in UTC,
observation time separately, and use the declared local work calendar for
eligible-hours denominators. A policy version records its effective time,
roster size, WIP target/cap, lane cap and scoped exceptions. Record every
change, including window boundaries, without rewriting older data.

A work episode begins at the first verified start of scoped action for a
card revision and ends at acceptance, explicit cancellation, scope
supersession or the reporting censor time. Reopening starts a new episode
linked to its predecessor. An artifact becomes ready only after its
applicable exact qualification gates. Owner acceptance and subsequent release
verification are separate when the scope requires both. Record results,
not merely attempts. Preserve original acceptance semantics across policy
versions; never reclassify a merge as a deployed outcome.

For each eligible episode track the exclusive critical-path state:

- active work (including necessary review fixes);
- waiting for CI or an external service;
- waiting for an owner action (qualified review, approval or other named action);
- blocked by verified unavailable tooling or unmet dependencies;
- unknown (insufficient evidence).

Intervals are half-open and clipped to the declared observation window.
Split intervals at state, policy and eligibility changes. Parallel episodes
may overlap; within one episode intervals must not overlap. Separate
concurrent lane utilization from episode elapsed time, and never sum card
hours as if they were wall-clock hours. If simultaneous causes cannot be
ordered, record the set of causes and mark the primary cause unknown rather
than arbitrarily assigning a full interval to each. Unknown is not zero.
Use the same classification in every comparison.

Keep the eligible work calendar explicit, including pauses and approved
exceptions. Retain holidays, access incidents and missing source intervals
as annotations rather than quietly deleting data. A known ineligible period
is excluded from eligible active-hour denominators, but remains visible in
calendar lead time. The
[GitHub authentication loss](../../outages/2026-12-13-github-authentication-loss.md),
[Slack history access degradation](../../outages/2026-12-22-slack-history-access.md)
and [cloud execution interruption](../../outages/2026-12-23-cloud-execution-authorization.md)
illustrate why source visibility, capability availability and actual
completion are different observations.

### Happy Paths as a diagnostic layer

Join only authenticated, scoped capability-failure and recovery observations
to affected work episodes, with exact evidence, time bounds, and the
capability required by that step. Distinguish a current blocking failure,
historical/recovered failure, an alternate verified path, and unknown
availability. If a capability observation is stale or no affected episode
can be established, it is not an active blocker. An incident at a reporting
source can make the dataset incomplete without preventing project execution.
If multiple incidents overlap, take the union of intervals for affected
eligible time; do not double-count lost capacity. Publish no causal claim
from temporal correlation alone. Compare similarly available intervals or
report stratified results; retain both unadjusted and availability-qualified
results instead of excluding inconvenient failures after the fact.

## 3. Metrics and views

Use the existing cumulative and sliding-window reporting cadence as an
illustrative projection of the measurement contract; no live integration
is included here. For each chart carry measurement version, last verified
source cursor, coverage percentage, window dates and sample counts.
Publish 7-day and 30-day descriptive views plus the complete historical
view, without confusing overlapping rolling windows with independent
experimental samples.

| Metric | Definition and interpretation |
| --- | --- |
| Accepted throughput | Count distinct scoped accepted episodes per eligible day and per eligible hour. Show raw count and denominator; count terminal canceled/superseded work separately. Do not use PR count as the primary outcome. |
| Time-weighted WIP | Sum duration times number of active cards, divided by eligible observed time; report maximum, target distribution and time above hard ceiling. Unknown intervals stay unknown. |
| Cycle and owner wait | Median and 75th percentile of elapsed time for completed cohorts, plus active, CI/tooling, owner and other/unknown slices. Report open episode age and right-censored count separately; completed-only statistics can be biased. |
| Review queue | Count exact ready, unresolved artifacts; show median and upper-quartile age, oldest age, inflow and outflow. Separate intentional release holds, unqualified drafts and accepted artifacts. |
| Quality and rework | Reopened episodes, failed first qualification, repeated review fixes, post-acceptance regressions and incidents by comparable exposure period. Rework is not new throughput. |
| Availability and lane use | Verified active/idle lanes during eligible work time; workload demand, missing data, capability holds and owner-review waits; distinguish monitoring from resource-heavy work. |
| Scope mix | Counts by predeclared project/outcome class, priority and effort band; never add ordinal effort bands or convert them to numeric hours. |

Show uncertainty and provenance beside each comparison. A short useful
interpretation may suggest a hypothesis or next experiment, never a
mandatory policy change. A ready-for-owner artifact must stay visible in
the operational update whether or not a reporting experiment is underway.

## 4. Experiment design

Start with a prospective baseline at the currently approved settings.
Do not assign experimental settings to historical data retroactively.
Record a trial plan before the first eligible observation, including exact
policy versions, one independent variable, outcome class mix, analysis
windows, exclusions, success criteria, minimum data and stopping rules.

Example sequence (all values illustrative, not proposed live settings):

1. Observe the current roster and active WIP/lane target for at least 14
   calendar days, with data from at least 10 eligible days.
2. Hold the roster and lane limit fixed. Compare a lower WIP target of 4
   with a target of 5 under the same hard cap of 6; allow ordinary
   eligible pipeline work, do not manufacture enough cards to hit a target.
3. If that comparison is informative, hold the preferred WIP and lane
   target fixed. Compare neighboring roster sizes (e.g. 7 and 8) only by
   explicit owner choice of which streams and scope to defer or add.
4. If heavy-lane contention rather than WIP explains waits, separately
   compare lane limits under unchanged roster and WIP. Never deliberately
   induce contention, outage, denied access, or bypass a gate.

Use non-overlapping evaluation periods for formal comparisons; allow a
predeclared transition interval for open episodes carried between policies.
Follow inception cohorts to their outcomes, recording policy at start and
changes during episode; also report acceptance during the window. Do not
drop old slow episodes or count backlog liquidation as sustainable speed.
If possible, repeat baseline/candidate windows in a different order to
reduce calendar and learning confounding. No random unsafe scheduling, no
deliberate denial of service, and no changes to work hours.

Use an illustrative minimum of 20 accepted outcomes per comparable
configuration, 10 eligible days and at least 90% coverage of relevant
eligible observation time. These are minimum data-quality gates, not a
claim of statistical power. If sparse or scope-mismatched, extend the
same window by a predeclared rule or conclude insufficient evidence.
For a small sample show raw counts, ranges and individual episode durations
privately; do not publish false precision or infer causality. If sample
size supports intervals, resample by eligible day or block rather than
treating dependent concurrent cards as independent. Include sensitivity
to known outages and changes in owner availability.

## 5. Decisions and safety

Predeclare practical margins before the trial. For example, require at
least 10% greater accepted throughput per eligible hour or 15% lower
median owner wait, while the other primary measure is no worse than 5%.
These example thresholds are not calibrated; agree them with the owner
before any real comparison. Also require no material deterioration in
upper-quartile cycle time, aged ready queue, regression/rework rate,
quality gate failures, or the owner's active review load (record as
measured minutes only when actually observed, otherwise unknown).

A hard cap violation, permissions or work-hour violation, or evidence
of quality-gate bypass stops the trial, not just the reporting window.
A safety incident is investigated independently of the experiment. If
increasing a knob clearly worsens a safeguard, recommend reverting
through the existing approved control path; do not make a silent policy
change. If inconclusive, keep the current safe configuration and explain
what information is missing. No one is required to change policy merely
because an experiment completes.

Any proposal in RUNE should state current and candidate values, exact
evidence windows and uncertainty, which streams or work would be
deferred, expected benefit and tradeoff, all quality and capacity
guardrails, and the next reviewed interval. Require a new explicit
owner decision before applying the changed setting; preserve old policy
and measurement versions for audit. This design grants no merge,
deployment, connector or approval authority.

## 6. Acceptance plan for a future implementation

Start with an offline pure replay and newly invented fixtures. Use
hand-calculated expected durations and counts, independent replay order,
and failure cases; no live board or production credentials are needed.

- A 10-hour fully observed interval with two active cards for six hours
  and four for four hours yields 28 card-hours and a time-weighted WIP
  of 2.8. Six accepted independent episodes are throughput six, not
  the number of commits, jobs or PRs.
- A card with parallel jobs and two PRs is one work episode; an exact
  green PR awaiting review contributes once to the ready queue.
- Duplicate or reordered source events yield identical projections;
  changed content under the same event identity, missing cursor ranges,
  contradictory revisions and overlapping primary states fail validation
  or mark the affected interval unknown, never reconstruct a false result.
- Reopened, superseded, canceled, multi-artifact and release-held
  episodes preserve scope and terminal classifications; censored episodes
  do not masquerade as completed or zero-duration.
- A capability outage prevents only mapped eligible steps; overlapping
  outages are counted once. Reporting-source loss makes coverage unknown,
  not zero throughput. Historical red capability and verified alternative
  alone never become an active blocker.
- Reproduce daylight saving boundaries, work-hour pauses, roster and
  limit changes, and incomplete observation windows without altering
  authorization or comparing unlike denominators.
- A synthetic high-throughput candidate with worse quality/owner queue
  fails the predeclared decision rule; an underpowered candidate yields
  inconclusive, and passing data yields a proposed change, not an
  automatic mutation.

Only after schema/replay tests pass should a separately reviewed,
authorized private read-only measurement pilot be considered. Reconcile
actual source data against sampled authoritative receipts and verify the
report visually. Publish definitions and invented aggregate examples to
the public repository; all private mappings, timestamps, task content,
operational evidence and identifiable dashboards stay in approved
private storage. Counts alone do not authorize disclosure. No production
analytics service, live automation, dashboard or policy change is
implemented by this document.
