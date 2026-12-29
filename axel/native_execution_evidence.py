"""Transitional evidence rules for native validation interrupted by authorization.

Only inspect bounded caller-supplied observations. This module does not issue
approvals, resume commands, send notifications, or collect process logs.
"""

import json
import re
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Mapping

from axel.execution_checkpoint import (
    MAX_BYTES,
    Artifact,
    Manifest,
    ReceiverEvidence,
    ValidationObservation,
    digest,
    incident_key,
    validation_qualified,
)


class StopReason(str, Enum):
    NONE = "none"
    AUTHORIZATION_CHANGED = "authorization-changed"
    POLICY_DENIED = "policy-denied"
    OTHER = "other"


_AUTH_CHANGED = (
    "Unified exec process failed: Automatic approval review failed: "
    "authorization changed before approval could be applied. "
    "The action did not run. Guardian could not complete its review because "
    "authorization changed; this is not a policy denial."
)


def classify_legacy_error(message: str) -> StopReason:
    """Recognize the exact historical diagnostic; never retain raw tool text."""
    if message.strip() == _AUTH_CHANGED:
        return StopReason.AUTHORIZATION_CHANGED
    return StopReason.OTHER


@dataclass(frozen=True)
class Stage:
    name: str
    started_at: int | None
    ended_at: int | None
    process_started: bool | None
    exit_code: int | None
    log: Artifact | None
    log_complete: bool
    stop: StopReason = StopReason.NONE
    attempt_digest: str | None = None
    command_plan_sha256: str | None = None


_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


# The plan fixes the required stage inventory. Browser, GitHub and JavaScript
# checks have independent evidence; they cannot stand in for these stages.
NATIVE_STAGES = (
    "pip-bootstrap",
    "native-install",
    "installed-validation",
    "native-import",
)


def _times(stage: Stage) -> bool:
    return (
        type(stage.started_at) is int
        and type(stage.ended_at) is int
        and 0 <= stage.started_at <= stage.ended_at
    )


def stage_completed(stage: Stage, log: bytes | None) -> bool:
    """A final process observation and complete exact log are both required."""
    return (
        _times(stage)
        and stage.process_started is True
        and type(stage.exit_code) is int
        and stage.exit_code == 0
        and stage.stop is StopReason.NONE
        and isinstance(stage.attempt_digest, str)
        and bool(_SHA256.fullmatch(stage.attempt_digest))
        and isinstance(stage.command_plan_sha256, str)
        and bool(_SHA256.fullmatch(stage.command_plan_sha256))
        and stage.log_complete is True
        and isinstance(stage.log, Artifact)
        and stage.log.name == f"{stage.name}.log"
        and type(log) is bytes
        and 0 < len(log) <= MAX_BYTES
        and stage.log.size == len(log)
        and stage.log.sha256 == digest(log)
    )


def interruption_phase(stage: Stage, log: bytes | None) -> str:
    """Do not infer process start from a transport error or a missing log."""
    if stage.stop is not StopReason.AUTHORIZATION_CHANGED:
        return "not-authorization-change"
    if stage.process_started is False and stage.exit_code is None and not log:
        return "before-start"
    if stage.process_started is True:
        return "partial-or-interrupted"
    return "execution-unverified"


def result_digest(stages: tuple[Stage, ...]) -> str:
    """Bind the completed validation result to its exact stage/log receipts."""
    raw = json.dumps([asdict(s) for s in stages], sort_keys=True, separators=(",", ":"))
    return digest(raw.encode("utf8"))


def qualification(
    manifest: Manifest,
    receiver: ReceiverEvidence,
    validation: ValidationObservation,
    stages: tuple[Stage, ...],
    logs: Mapping[str, bytes],
    *,
    same_current_execution_scope: bool,
    expected_attempt_digest: str,
) -> bool:
    """Require existing checkpoint identity plus every exact native stage.

    A caller establishes current authorization/scope and captures process exit,
    start/end and log EOF; this Boolean is an observation, not an authorization
    grant. A new complete validation may supersede an interruption for this gate.
    """
    if same_current_execution_scope is not True or not validation_qualified(
        manifest, receiver, validation
    ):
        return False
    return (
        tuple(s.name for s in stages) == NATIVE_STAGES
        and set(logs) == set(NATIVE_STAGES)
        and isinstance(expected_attempt_digest, str)
        and bool(_SHA256.fullmatch(expected_attempt_digest))
        and all(
            stage_completed(s, logs[s.name])
            and s.attempt_digest == expected_attempt_digest
            and s.command_plan_sha256 == manifest.plan_sha256
            for s in stages
        )
        and all(a.ended_at <= b.started_at for a, b in zip(stages, stages[1:]))
        and validation.result_sha256 == result_digest(stages)
    )


def authorization_alert(
    stage: Stage,
    environment_digest: str,
    interruption_id: str,
    observed_keys: frozenset[str],
) -> str | None:
    """Propose one alert key for a trusted interruption, irrespective of task.

    Persisting/sending the alert remains the responsibility of a trusted caller;
    the returned key must be atomically claimed by that caller before emitting.
    """
    if stage.stop is not StopReason.AUTHORIZATION_CHANGED:
        return None
    key = incident_key(environment_digest, interruption_id)
    return key if key not in observed_keys else None
