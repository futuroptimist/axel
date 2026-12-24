# Postmortem: cloud execution interrupted by authorization refresh

**Observed:** December 23, 2026, approximately 4:59–5:00 p.m. Pacific.
**Status:** affected execution path not yet verified recovered; GitHub
connector remained available.

## Impact and timeline

- At approximately 4:59 p.m., a serial native Python dependency installation
  for [the token.place repository](https://github.com/futuroptimist/token.place)
  was interrupted. The first attempt left a zero-byte log.
- At approximately 5:00 p.m., the second attempt stopped after
  `Installing build dependencies: started`. No native installation was
  verified and no live installation process remained.
- Both attempts reported: `Unified exec process failed: Automatic approval
  review failed: authorization changed before approval could be applied.
  The action did not run. Guardian could not complete its review because
  authorization changed; this is not a policy denial.`
- The maintainer was notified when the failure was confirmed. The checkout
  was preserved and repeated blind retries stopped. Focused JavaScript
  checks and a real relay test passed independently; native and full-suite
  validation were not claimed. No maintainer-terminal handoff was needed
  at the time of the alert.

## Cause and mitigation

The reported authorization change prevented the action from running or
continuing normally. The logs do not establish why authorization changed,
whether a wider incident occurred, or the continuous duration of the
degradation. The healthy GitHub connector is a control for a different
capability; it neither proves healthy cloud execution nor indicates lost
GitHub authentication. A separate browser download failure (HTTP 403 from
the official browser CDN, with no matching browser available) is independent
evidence and is not attributed to the authorization interruption.

The failed assumption was that a previously approved long-running command
would remain usable through validation. Preserve the last verified
checkpoint and distinguish a command that never ran from a partially
completed setup before resuming. An error that explicitly says it is not a
policy denial does not grant permission to bypass approval or repeat a
mutation through an unapproved path.

## Follow-up

Extend the proposed checkpoint and capability-preflight work in the
[GitHub authentication incident](2026-12-13-github-authentication-loss.md)
to execution authorization, rather than classifying all failures as
authentication loss.

| Owner | Action | Completion evidence |
| --- | --- | --- |
| Axel | **Detect:** record scoped execution identity, stage, start and end times, and sanitized failure categories in the execution checkpoint. | A fixture returns the authorization-changed error before a command runs and again after partial setup; the records distinguish those states and emit one alert per incident. |
| Axel | **Mitigate:** reconcile the process and exact checkout before a bounded resume; retain successful independent checks without upgrading incomplete checks to passed. | Simulate missing and truncated logs; neither advances the native or full validation gate. A verified resume uses current authorization, and preserves other successful evidence. |
| Workflow operator | **Recover:** verify the affected path with an eligible native validation command and record its result; keep browser acquisition and GitHub access separate. | A completed command with an attributable successful validation result establishes scoped recovery; if still interrupted, record the time and safe error without claiming recovery. |

These are proposed safeguards, not completed implementation. The exact
upstream cause and affected-path recovery remain unknown.
