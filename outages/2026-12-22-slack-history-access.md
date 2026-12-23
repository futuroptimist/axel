# Postmortem: Slack history access degraded during merge announcements

**Observed:** December 22, 2026, approximately 4:20–4:37 p.m. Pacific.
**Status at the last check:** announcements verified; the normal history read
was still degraded. Exact onset and recovery time are unknown.

## Impact and timeline

- Around 4:20–4:22 p.m., the normal Slack history read reported that no Slack
  workspace was selected despite separate verification of the expected
  workspace and conversation membership. The workflow lacked its usual
  delivery and duplicate checks.
- The original bot sender remained available. The workflow independently
  verified each of four actual merge announcements with an authorized
  read-only Slack path; the fourth was confirmed around 4:27 p.m. No missed
  or duplicate announcement was observed in those four verified sends.
- At 4:35 p.m., the normal history read returned the same workspace error.
  Around 4:37 p.m., four later incident follow-up announcements were
  independently verified as sent by the same bot.
- No Slack settings or reauthentication changes were made. The workflow did
  not fall back to sending as the maintainer.

## Cause and mitigation

The history reader could not resolve a workspace in this execution context;
the sender and separate read-only path still worked. This isolates the
observed failure to the normal history path, not all Slack access. The upstream
reason is unknown: the error does not establish revoked permissions, broken
membership, or a wider Slack outage. Verified delivery is not evidence that
the normal history route recovered.

## Follow-up

Axel's [chat operations contract](../docs/design/chat-operations-contract.md)
defines the Delivery v1 receipt and requires reconciliation for ambiguous
sends. Apply that contract to the proposed Slack adapter
(`axel/slack_delivery.py`) and regression fixture
(`tests/test_slack_delivery.py`); neither exists yet. In the fixture, return
“no workspace selected” from the native history reader while the bot send
succeeds. Verify the alternate reader can confirm the same destination,
sender and delivery key. Then make both readers unavailable and assert that
the checkpoint is unchanged and the sender is called only once. Restore a
reader and verify reconciliation advances the checkpoint without resending.

| Owner | Action | Completion evidence |
| --- | --- | --- |
| Axel | **[Prevent (K-533)](https://kepler-projects.futuroptimist.chatgpt.site/#K-533):** Keep bot sending and authorized history reads separate. The alternate read must verify the intended destination without inheriting permission to send. Never send as the maintainer to recover a bot failure. | A capability fixture verifies healthy sender with degraded native history, rejects an unverified destination, and preserves bot identity. |
| Axel | **[Mitigate (K-534)](https://kepler-projects.futuroptimist.chatgpt.site/#K-534):** Reconcile uncertain delivery before retrying. Advance the checkpoint only with verified delivery; if neither authorized history path is available, preserve the checkpoint and stop rather than guess. | Tests cover verified alternate read, uncertain send, both readers unavailable, and duplicate-free resumption. |
| Workflow operator | **[Detect and recover (K-535)](https://kepler-projects.futuroptimist.chatgpt.site/#K-535):** Probe native history against the expected workspace and an allowlisted destination. Report the first confirmed failure and distinguish read from send; retain sanitized diagnostics for authorized escalation if it persists. | Record a successful scoped native read or a repeat failure with timestamp and safe error. Mark native history recovered only after its own successful verification. |
