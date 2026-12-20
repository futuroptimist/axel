# Postmortem: GitHub authentication loss stalled automated PR delivery

**Incident window:** December 13–19, 2026 (Pacific time); earlier write friction
observed December 9–12. **Status as of December 19, about 6:57 p.m. PT:**
authenticated reads and direct PR publication were verified for Axel. Review
follow-through, fleet-wide recovery, and upstream cause remain open.

## Summary and impact

The assistant's connected GitHub path stopped authenticating across multiple
repositories. The assistant could still prepare and test patches, but could not
reliably publish them or manage review using its own access. Moving pushes and
PR creation to the maintainer's terminal kept individual changes moving but
turned a normally unattended workflow into a serial handoff. Release decisions,
merges, deploys, and credentials remained with the maintainer throughout.

A public GitHub search returned 20 account-authored public PRs for December
1–7 and 4 for December 13–19 (GitHub search dates, UTC). The profile showed
zero contributions from December 15–18 and one on December 19 at observation
time. These are different metrics: neither measures assistant-only output, the
public figures omit private work, and the UTC search window ends before the
December 19 Pacific-evening creation of Sugarkube #2950. The counts show a drop,
not what share the incident caused. Compare eligible-work throughput and
manual handoffs rather than targeting contribution volume or streaks.

## Timeline

| Pacific time | Evidence and significance |
| --- | --- |
| November 29–December 6 | The assistant directly opened changes including [Sugarkube #2942](https://github.com/futuroptimist/sugarkube/pull/2942) and [#2948](https://github.com/futuroptimist/sugarkube/pull/2948). The maintainer did not normally publish the assistant's patches. |
| December 9–12 | Some DSPACE writes already needed the maintainer's terminal. The maintainer opened [#4966](https://github.com/democratizedspace/dspace/pull/4966) and pushed review fixes for [#4967](https://github.com/democratizedspace/dspace/pull/4967); the assistant could still verify CI and review. These handoffs preceded the public December 13 incident and are not proven to have had the same cause. |
| December 13, 9:15 p.m. | Last verified authenticated merge-monitor sweep covering 25 repos. This bounds that specific read path, not the last successful cloud push. |
| December 13, 10:48 p.m. | A DSPACE patch passed focused checks, but the assistant reported it could not push and handed publishing back to the maintainer. |
| December 14–19 | Authenticated verification remained incomplete; the monitor preserved its last verified position rather than recording unknown work as checked. The maintainer's terminal could still update [DSPACE #4969](https://github.com/democratizedspace/dspace/pull/4969). |
| December 19 | Basic authenticated reads for Sugarkube, DSPACE, and Axel returned the same reauthentication-required error. The cloud CLI had no active GitHub login, and the cloud browser was signed out. The maintainer's existing terminal session successfully pushed and opened [Sugarkube #2950](https://github.com/futuroptimist/sugarkube/pull/2950) from the already-tested patch. Reconnection was requested; full recovery was not yet demonstrated. |
| December 19, about 6:52 p.m. | An authenticated connector read for Axel succeeded and reported push permission. This verifies read access to Axel and reported permission, not an actual push, a recovered browser session, or recovery across the repo fleet. |

### Observed duration

- **About 5 days, 20 hours** elapsed between the dated December 13,
  10:48:44 p.m. report that the assistant could not push and December 19,
  about 6:52 p.m., when an authenticated read succeeded. This is the observed
  degradation-to-read-recovery span, not a measured write outage duration: the
  two checks used different stages and repositories.
- **About 5 days, 21 hours, 36 minutes** elapsed between the last verified
  healthy 25-repo monitor sweep (December 13, 9:15:42 p.m.) and that successful
  Axel read. These checkpoints bracket the observed degradation, not exact
  outage bounds; they do not locate the moment access was invalidated.
- Earlier DSPACE handoffs may represent a separate issue. Access was not
  checked continuously. The first verified autonomous publishing milestone
  is recorded below. Exact downtime and fleet-wide recovery time are unknown.

### Verified connector write recovery

* December 19, 6:55:44 p.m. Pacific: the assistant used the restored GitHub
  connection to create the commit, branch, and [Axel #272](https://github.com/futuroptimist/axel/pull/272)
  as a draft. No Mac publishing step was needed. This was **5 days, 20 hours,
  7 minutes** after the first explicit push-blocker report, an elapsed milestone
  interval rather than proof of continuous write downtime.
* At about 6:57 p.m., the assistant verified four green hosted workflows on the
  initial head and marked the PR ready through the same connection. Every new
  head still requires applicable CI and fresh review. These milestones establish
  connected PR publication and ready-state writes, not CLI authentication,
  fleet-wide recovery, or the cause of the original disconnect.

## What broke and why

**Confirmed immediate cause:** the assistant's connection required
reauthentication and its cloud environment had no other verified authenticated
write path. Identical read failures across repositories under two owners, and
a successful push and draft open via the maintainer's existing session, make
an individual repo's branch protection, lint rules, or general GitHub outage
poor explanations for the current cross-repo symptom. Read access and write
access are separate: a successful public lookup, or even an authenticated
read, does not establish branch-push or PR-mutation permission.

**Why the connection became invalid is not confirmed.** The error indicates
the current connection cannot authenticate, not whether an authorization
expired or was revoked, an installation or account changed, or a provider-side
transition invalidated it. The assistant compared its saved project, PR,
approval, and work-hours instructions with the earlier version and found no
relevant change. No evidence currently attributes the loss to a maintainer
change or to an OpenAI release. The precise first failure of the previously
working autonomous write path is still unverified.

[OpenAI's December 13–14 status report](https://status.openai.com/incidents/01M9RNR3B60NGC52DM88NQ673R)
covers Dots and Codex and overlaps the broad deterioration; it cannot explain
the earlier DSPACE handoffs on its own. The separate
[December 18 disruption](https://status.openai.com/incidents/01MA5BNV2RZZF6BR4WXDGV5ECD)
affected Codex PR reviews, event-triggered automations and Dots; its timing and
symptoms do not establish the cause of a connection failure that was already
present. A resolved public incident does not establish account-level recovery.

**Contributing process gap:** the assistant flagged some individual failures,
but kept offering terminal workarounds rather than explicitly raising loss of
the normal publishing path as a workflow incident. It lacked a shared runbook
and a reliable distinction between “we can read PRs,” “we can publish and
manage PRs,” and “the full workflow is healthy.”

## Recovery and prevention

| Priority | Owner | Action | Done when |
| --- | --- | --- | --- |
| P0 | Maintainer + assistant | Use the supported GitHub connection and check expected identity and exact repository access. Initial read and reported push permission are verified for Axel. Do not move credentials between browsers or environments. | Check the intended repo and then verify an authorized mutation; reconnect, an authenticated read, and reported permission are not closure. |
| P0 | Assistant | Use a real, eligible PR to verify branch creation, draft creation and ready-state readback. Axel #272 demonstrated those writes; finish latest-head CI and fresh review. Continue #2950 separately under its own release and review gates. | Draft link is sent immediately; ready state, CI and fresh AI review on the final head are verified before a separate final human-review handoff. No synthetic PR solely to test publishing. |
| P0 | Assistant | **Report the first confirmed normal-path failure immediately.** Include repo, stage, sanitized exact error, last known success, work continuing independently, and any specific maintainer action. Diagnose together. Do not wait for the routine ten-minute update or silently switch to the maintainer's terminal. | A failed authentication preflight or authorized write produces one timely, actionable alert. Repeated identical failures update the incident rather than flooding chat. |
| P0 | Assistant + maintainer | Isolate the failing path. If reconnect restores reads but not writes, compare the same repo and permission on an existing approved repository-backed Codex environment. Check provider-visible authorization and installation history where available. If still unexplained, use [OpenAI Support](https://help.openai.com/en/articles/6614161-how-can-i-contact-support) with UTC timestamps, safe error text, operation and correlation details where available, and a control result. | Record exactly which path failed and whether the comparison or provider evidence confirms a cause; leave unknowns open, not guessed. |
| P1 | Assistant | Maintain an owner-private workflow wiki with the why, normal lifecycle, owner boundaries, and failure runbook. Keep historical incident evidence versioned, separate from current operating policy. | A new session can follow the process without relying on weeks-old conversation; work-hours and required approvals remain in force. |
| P1 | Axel | Add a scoped authentication/permission preflight and resumable PR checkpoints. Record stage timestamps and safe failure categories, reconcile known branch and PR identities before replay, and report queue age and owner handoffs. | A broken connection is detected early, no duplicate PR results from retry, no review handoff is falsely marked ready, and reconciliation resumes from the last verified head. |

### Controls added December 19

- The existing hourly GitHub monitor now uses an authenticated repository read
  as a health check during permitted project hours. It records the last healthy
  read and first observed failure, alerts once per new disconnect, and reports
  confirmed read recovery separately from write recovery. Its alert delivery
  still needs verification on a real incident; do not deliberately revoke access.
- The standing workflow now requires immediate notification when a normal path
  fails, regardless of the routine progress-update cadence. The private Wiki
  holds the operating goal, runbook, and feature inventory with healthy signals.
- The official [Dots website sign-in guide](https://learn.chatgpt.com/docs/dots/computers-and-apps#sign-in-to-a-website)
  supports human takeover of the cloud browser. That browser session is
  independent of the restored GitHub app connection and is not proof of CLI auth.

## Design implications for Axel

The goal is one durable interface where the maintainer can give an authorized
task, receive a draft link as soon as it exists, and get the PR back only after
applicable CI and fresh AI-review findings have been handled. Local terminal
commands are useful for genuinely local evidence or a deliberate exception,
not for routine branch pushes. Reusable repo-backed Codex environments were
previously useful; the later Dots-only workflow worked well enough that a
separate chat stopped being necessary. Keep the maintainer-facing workflow
intact when switching execution environments.

OpenAI's [Dots task documentation](https://learn.chatgpt.com/docs/dots/tasks-and-memory)
describes handling tested draft PRs, and its
[connection guide](https://learn.chatgpt.com/docs/dots/computers-and-apps)
distinguishes Cloud browser sessions from a personal browser. This supports
the workflow and the observed separation of access paths; it is not evidence
that a continuous multi-repo queue is typical usage. Public anecdotes are
not representative adoption data.

If the hosted path still needs human publishing after reconnection and one
real eligible end-to-end test, accelerate Axel with a one-repo pilot before
fleet-wide rollout. Acceptance: one approved change moves from implementation
and focused tests through push, draft link, ready state, applicable CI and AI
review repair, and final human review without a terminal handoff. A simulated
auth loss produces the immediate actionable alert and preserves checkpoints;
recovery resumes without a duplicate PR. The maintainer retains final review,
merge, deployment, credentials and sharing. Neither retry nor use of another
environment may bypass those boundaries or the configured work-hours pause.

## Closure criteria

Close operational recovery when a normal authorized PR completes the full
loop and no unexpected manual publish step was needed. For the next active
work periods, track unaided draft openings, time from test-ready to draft,
and auth-related owner handoffs against actual eligible work. Close root-cause
investigation separately only when the initiating failure is supported by
evidence, or document what evidence was unavailable and who owns follow-up.
