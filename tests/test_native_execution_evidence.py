"""Authorization-change acceptance fixtures. No network or permission mutation."""

from dataclasses import replace

import pytest

from axel.execution_checkpoint import (
    Artifact,
    Manifest,
    SourceIdentity,
    ValidationObservation,
    digest,
    verify_receiver,
)
from axel.native_execution_evidence import (
    NATIVE_STAGES,
    Stage,
    StopReason,
    authorization_alert,
    classify_legacy_error,
    interruption_phase,
    qualification,
    result_digest,
    stage_completed,
)


@pytest.fixture
def observed():
    empty = digest(b"")
    identity = SourceIdentity(
        "fixture/native",
        "refs/heads/main",
        "detached",
        "a" * 40,
        "a" * 40,
        "b" * 40,
        "b" * 40,
        empty,
        empty,
    )
    payload = {
        "source.bundle": b"fixture",
        "index.patch": b"",
        "worktree.patch": b"",
        "validation-plan.json": b'["native validation"]',
    }
    manifest = Manifest(
        identity, tuple(Artifact.from_bytes(k, v) for k, v in payload.items())
    )
    receiver = verify_receiver(manifest, payload, authorized=True, independent=True)
    result = ValidationObservation(
        manifest.sha256,
        identity,
        identity,
        receiver,
        receiver,
        manifest.plan_sha256,
        True,
        0,
        digest(b"verified result"),
    )
    logs = {
        name: f"{name}: actual successful fixture\n".encode() for name in NATIVE_STAGES
    }
    stages = tuple(
        Stage(
            name,
            n * 3,
            n * 3 + 2,
            True,
            0,
            Artifact.from_bytes(f"{name}.log", logs[name]),
            True,
            attempt_digest="a" * 64,
            command_plan_sha256=manifest.plan_sha256,
        )
        for n, name in enumerate(NATIVE_STAGES)
    )
    result = replace(result, result_sha256=result_digest(stages))
    return manifest, receiver, result, stages, logs


def qualified(observed, *, current=True, attempt="a" * 64):
    return qualification(
        *observed, same_current_execution_scope=current, expected_attempt_digest=attempt
    )


def test_exact_historical_error_is_not_a_policy_denial():
    actual = (
        "Unified exec process failed: Automatic approval review failed: "
        "authorization changed before approval could be applied. "
        "The action did not run. Guardian could not complete its review because "
        "authorization changed; this is not a policy denial."
    )
    assert classify_legacy_error(actual) is StopReason.AUTHORIZATION_CHANGED
    assert classify_legacy_error("authorization changed") is StopReason.OTHER
    assert classify_legacy_error("Policy denied. " + actual) is StopReason.OTHER


def test_scope_recovered_with_all_exact_completed_native_stages(observed):
    assert qualified(observed)
    assert not qualified(observed, current=False)
    assert not qualified(observed, attempt="b" * 64)
    assert not qualified(observed, attempt="invalid")
    manifest, receiver, result, stages, logs = observed
    assert not qualified(
        (
            manifest,
            receiver,
            replace(result, result_sha256=digest(b"wrong")),
            stages,
            logs,
        )
    )
    assert not qualified(
        (manifest, receiver, replace(result, executed=False), stages, logs)
    )
    assert not qualified(
        (manifest, receiver, replace(result, exit_code=1), stages, logs)
    )


@pytest.mark.parametrize(
    "stage, log, expected",
    [
        (
            Stage(
                "native-install",
                None,
                None,
                False,
                None,
                None,
                False,
                StopReason.AUTHORIZATION_CHANGED,
            ),
            b"",
            "before-start",
        ),
        (
            Stage(
                "native-install",
                3,
                None,
                True,
                None,
                None,
                False,
                StopReason.AUTHORIZATION_CHANGED,
            ),
            b"Installing build dependencies: started\n",
            "partial-or-interrupted",
        ),
        (
            Stage(
                "native-install",
                None,
                None,
                None,
                None,
                None,
                False,
                StopReason.AUTHORIZATION_CHANGED,
            ),
            None,
            "execution-unverified",
        ),
        (
            Stage(
                "native-install",
                None,
                None,
                False,
                None,
                None,
                False,
                StopReason.AUTHORIZATION_CHANGED,
            ),
            b"contradictory progress",
            "execution-unverified",
        ),
        (
            Stage(
                "native-install",
                None,
                None,
                False,
                None,
                None,
                False,
                StopReason.POLICY_DENIED,
            ),
            None,
            "not-authorization-change",
        ),
    ],
)
def test_before_start_partial_or_unverified(stage, log, expected):
    assert interruption_phase(stage, log) == expected
    assert not stage_completed(stage, log)


def test_missing_truncated_wrong_and_incomplete_native_logs_fail_closed(observed):
    manifest, receiver, result, stages, logs = observed
    name = "native-install"
    for candidate in (
        {k: v for k, v in logs.items() if k != name},
        {**logs, name: b""},
        {**logs, name: logs[name][:-1]},
        {**logs, name: b"x" * len(logs[name])},
        {**logs, "javascript": b"passed"},
    ):
        assert not qualified((manifest, receiver, result, stages, candidate))
    # A caller may record the digest of a truncated collection; it still
    # lacks EOF and cannot advance the gate even if bytes match that digest.
    truncated = logs[name][:-1]
    incomplete = replace(
        stages[1], log=Artifact.from_bytes(f"{name}.log", truncated), log_complete=False
    )
    assert not qualified(
        (
            manifest,
            receiver,
            result,
            (stages[0], incomplete, *stages[2:]),
            {**logs, name: truncated},
        )
    )


@pytest.mark.parametrize(
    "change",
    [
        {"started_at": None},
        {"ended_at": None},
        {"started_at": True},
        {"ended_at": 0},
        {"process_started": False},
        {"exit_code": False},
        {"exit_code": None},
        {"exit_code": 1},
        {"stop": StopReason.AUTHORIZATION_CHANGED},
        {"stop": StopReason.OTHER},
        {"log": None},
        {"attempt_digest": None},
        {"attempt_digest": "b" * 64},
        {"command_plan_sha256": None},
        {"command_plan_sha256": "b" * 64},
        {"log": Artifact.from_bytes("wrong.log", b"wrong")},
    ],
)
def test_invalid_process_receipts_cannot_be_recovered(observed, change):
    manifest, receiver, result, stages, logs = observed
    altered = replace(stages[1], **change)
    assert not qualified(
        (manifest, receiver, result, (stages[0], altered, *stages[2:]), logs)
    )


def test_javascript_success_and_stage_order_do_not_substitute(observed):
    manifest, receiver, result, stages, logs = observed
    substitute = replace(stages[1], name="javascript")
    assert not qualified(
        (manifest, receiver, result, (stages[0], substitute, *stages[2:]), logs)
    )
    assert not qualified((manifest, receiver, result, tuple(reversed(stages)), logs))
    overlapping = replace(stages[2], started_at=stages[1].ended_at - 1)
    assert not qualified(
        (manifest, receiver, result, (*stages[:2], overlapping, stages[3]), logs)
    )


def test_alert_once_per_trusted_interruption_even_across_tasks(observed):
    stage = replace(observed[3][1], stop=StopReason.AUTHORIZATION_CHANGED)
    env = "b" * 64
    first = authorization_alert(stage, env, "event-1", frozenset())
    assert first is not None
    seen = frozenset({first})
    assert authorization_alert(stage, env, "event-1", seen) is None
    assert (
        authorization_alert(replace(stage, name="other-task"), env, "event-1", seen)
        is None
    )
    assert authorization_alert(stage, env, "event-2", seen) != first
    assert authorization_alert(stage, "a" * 64, "event-1", seen) != first
    assert (
        authorization_alert(
            replace(stage, stop=StopReason.POLICY_DENIED), env, "event-1", seen
        )
        is None
    )
