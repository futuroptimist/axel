"""Pure, fail-closed evidence contract for proposed execution checkpoints.

No storage, credential, Git, network, deployment or retry operation is performed
here. A trusted caller must independently collect actual observations.
"""

import json
import re
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import PurePosixPath
from typing import Mapping

MAX_ARTIFACTS = 64
MAX_BYTES = 64 * 1024 * 1024
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_OID = re.compile(r"[0-9a-f]{40}\Z")
_REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
_REF = re.compile(r"refs/heads/[A-Za-z0-9_./-]+\Z")


def _branch_ref_ok(ref: str) -> bool:
    """Accept a conservative ASCII subset of valid full Git branch refs."""
    if not isinstance(ref, str) or not _REF.fullmatch(ref):
        return False
    branch = ref.removeprefix("refs/heads/")
    # Git check-ref-format --branch imposes two additional restrictions:
    # the branch name cannot start with a dash or be the special name HEAD.
    return (
        branch != "HEAD"
        and not branch.startswith("-")
        and not branch.endswith(".")
        and ".." not in branch
        and all(
            part and not part.startswith(".") and not part.endswith(".lock")
            for part in branch.split("/")
        )
    )


def digest(data: bytes) -> str:
    """Digest exact bytes, never normalized text."""
    return sha256(data).hexdigest()


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf8")


def _require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def _name_ok(name: str) -> bool:
    p = PurePosixPath(name)
    return (
        bool(name)
        and len(name) <= 240
        and not p.is_absolute()
        and "\\" not in name
        and ":" not in name
        and all(
            part not in ("", ".", "..", ".git", ".ssh", ".env")
            and not part.startswith(".env.")
            for part in name.split("/")
        )
        and all(ord(c) >= 32 and ord(c) != 127 for c in name)
    )


@dataclass(frozen=True)
class SourceIdentity:
    """Bounded Git state, including unapplied/staged and working-tree edits."""

    repository: str
    base_ref: str
    candidate_ref: str
    base_commit: str
    head_commit: str
    head_tree: str
    index_tree: str
    index_patch: str
    worktree_patch: str

    def __post_init__(self) -> None:
        _require(bool(_REPO.fullmatch(self.repository)), "repository identity")
        _require(
            _branch_ref_ok(self.base_ref)
            and (
                self.candidate_ref == "detached" or _branch_ref_ok(self.candidate_ref)
            ),
            "ref identity",
        )
        _require(
            all(
                _OID.fullmatch(v)
                for v in (
                    self.base_commit,
                    self.head_commit,
                    self.head_tree,
                    self.index_tree,
                )
            ),
            "Git identity",
        )
        _require(
            all(_SHA256.fullmatch(v) for v in (self.index_patch, self.worktree_patch)),
            "patch digest",
        )


@dataclass(frozen=True)
class Artifact:
    """An explicitly authorized exact artifact, not a filesystem glob."""

    name: str
    size: int
    sha256: str

    def __post_init__(self) -> None:
        _require(_name_ok(self.name), "unsafe artifact name")
        _require(
            type(self.size) is int and 0 <= self.size <= MAX_BYTES,
            "artifact size",
        )
        _require(bool(_SHA256.fullmatch(self.sha256)), "artifact digest")

    @classmethod
    def from_bytes(cls, name: str, data: bytes) -> "Artifact":
        return cls(name, len(data), digest(data))


@dataclass(frozen=True)
class Manifest:
    source: SourceIdentity
    artifacts: tuple[Artifact, ...]

    def __post_init__(self) -> None:
        _require(
            type(self.artifacts) is tuple
            and all(isinstance(a, Artifact) for a in self.artifacts),
            "immutable artifact inventory",
        )
        names = [a.name for a in self.artifacts]
        _require(
            0 < len(names) <= MAX_ARTIFACTS and len(set(names)) == len(names),
            "artifact inventory",
        )
        _require(
            not any(a != b and b.startswith(a + "/") for a in names for b in names),
            "colliding artifact paths",
        )
        _require(sum(a.size for a in self.artifacts) <= MAX_BYTES, "checkpoint size")
        _require(
            {"source.bundle", "index.patch", "worktree.patch", "validation-plan.json"}
            <= set(names),
            "source prerequisites",
        )
        by_name = {a.name: a for a in self.artifacts}
        _require(
            by_name["index.patch"].sha256 == self.source.index_patch
            and by_name["worktree.patch"].sha256 == self.source.worktree_patch,
            "source patch binding",
        )

    @property
    def plan_sha256(self) -> str:
        return next(
            a.sha256 for a in self.artifacts if a.name == "validation-plan.json"
        )

    @property
    def sha256(self) -> str:
        # Sort the set of artifact descriptors to remove transport ordering.
        return digest(
            _canonical(
                {
                    "schema": "axel.execution-checkpoint.v1",
                    "source": asdict(self.source),
                    "artifacts": [
                        asdict(a) for a in sorted(self.artifacts, key=lambda a: a.name)
                    ],
                }
            )
        )


@dataclass(frozen=True)
class ReceiverEvidence:
    manifest_sha256: str
    verified: bool
    reason: str


def verify_receiver(
    manifest: Manifest,
    payloads: Mapping[str, bytes],
    *,
    authorized: bool,
    independent: bool,
) -> ReceiverEvidence:
    """Verify exact bytes from an already-authorized independent receiver.

    The caller establishes identity and scope before reading; these flags are
    not permission grants. Do not create a receiver or publish on failure.
    """
    if authorized is not True or independent is not True:
        return ReceiverEvidence(manifest.sha256, False, "receiver not verified")
    if set(payloads) != {a.name for a in manifest.artifacts}:
        return ReceiverEvidence(manifest.sha256, False, "artifact inventory mismatch")
    for a in manifest.artifacts:
        b = payloads[a.name]
        if type(b) is not bytes or len(b) != a.size or digest(b) != a.sha256:
            return ReceiverEvidence(manifest.sha256, False, "artifact bytes mismatch")
    return ReceiverEvidence(manifest.sha256, True, "exact independent bytes")


@dataclass(frozen=True)
class ValidationObservation:
    manifest_sha256: str
    before: SourceIdentity
    after: SourceIdentity
    inputs_before: ReceiverEvidence
    inputs_after: ReceiverEvidence
    command_plan_sha256: str
    executed: bool
    exit_code: int
    result_sha256: str


def validation_qualified(
    manifest: Manifest, receiver: ReceiverEvidence, result: ValidationObservation
) -> bool:
    """Source recovery is not a green result; require new exact observations."""
    return (
        all(
            e.verified and e.manifest_sha256 == manifest.sha256
            for e in (receiver, result.inputs_before, result.inputs_after)
        )
        and result.manifest_sha256 == manifest.sha256
        and result.before == manifest.source == result.after
        and result.command_plan_sha256 == manifest.plan_sha256
        and result.executed is True
        and type(result.exit_code) is int
        and result.exit_code == 0
        and isinstance(result.result_sha256, str)
        and bool(_SHA256.fullmatch(result.result_sha256))
    )


def verify_lfs_pointer(pointer: bytes, data: bytes) -> bool:
    """Check canonical pointer bytes against hydrated content, not a warm cache."""
    match = re.fullmatch(
        rb"version https://git-lfs.github.com/spec/v1\n"
        rb"oid sha256:([0-9a-f]{64})\nsize (0|[1-9][0-9]*)\n",
        pointer,
    )
    return bool(
        match
        and match.group(1).decode() == digest(data)
        and match.group(2) == str(len(data)).encode()
    )


@dataclass(frozen=True)
class ContinuityExpectation:
    environment_digest: str
    marker_digest: str
    source: SourceIdentity
    manifest_sha256: str

    def __post_init__(self) -> None:
        _require(
            all(
                isinstance(v, str) and _SHA256.fullmatch(v)
                for v in (
                    self.environment_digest,
                    self.marker_digest,
                    self.manifest_sha256,
                )
            ),
            "continuity identity",
        )


def assess_continuity(
    expected: ContinuityExpectation,
    *,
    reattached: bool,
    environment_digest: str | None,
    marker_digest: str | None,
    source: SourceIdentity | None,
    receiver: ReceiverEvidence,
) -> str:
    """Compare a normal attach observation, without causing a reconnect."""
    if reattached is not True:
        return "attachment-unverified"
    if environment_digest != expected.environment_digest:
        return "different-environment"
    if marker_digest != expected.marker_digest:
        return "marker-missing-or-changed"
    if source != expected.source:
        return "source-missing-or-changed"
    if not receiver.verified or receiver.manifest_sha256 != expected.manifest_sha256:
        return "receiver-unverified"
    return "continuity-verified"


def incident_key(environment_digest: str, interruption_id: str) -> str:
    """A trusted interruption identity deduplicates affected task reports."""
    _require(bool(_SHA256.fullmatch(environment_digest)), "environment digest")
    _require(bool(interruption_id) and len(interruption_id) <= 128, "interruption ID")
    return digest(_canonical([environment_digest, interruption_id]))
