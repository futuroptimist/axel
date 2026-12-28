"""Offline checkpoint contract proof on disposable, synthetic Git workspaces."""

import json
import subprocess
import sys
from dataclasses import replace

import pytest

from axel.execution_checkpoint import (
    MAX_ARTIFACTS,
    MAX_BYTES,
    Artifact,
    ContinuityExpectation,
    Manifest,
    SourceIdentity,
    ValidationObservation,
    assess_continuity,
    digest,
    incident_key,
    validation_qualified,
    verify_lfs_pointer,
    verify_receiver,
)


def git(repo, *args, data=None, check=True):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        input=data,
        capture_output=True,
        check=check,
    )


def text(repo, *args):
    return git(repo, *args).stdout.decode().strip()


def source(repo, base):
    # Verify the actual known base exists and is an ancestor; a cold clone's
    # bundle remote stores it under origin/main rather than a local ref.
    observed = git(repo, "rev-parse", "--verify", "refs/heads/main", check=False)
    ref = observed.stdout.decode().strip()
    if observed.returncode:
        ref = text(repo, "rev-parse", "--verify", "refs/remotes/origin/main")
    assert ref == base
    git(repo, "merge-base", "--is-ancestor", base, "HEAD")
    head = text(repo, "rev-parse", "HEAD")
    return SourceIdentity(
        "fixture/checkpoint",
        "refs/heads/main",
        text(repo, "symbolic-ref", "HEAD"),
        base,
        head,
        text(repo, "rev-parse", "HEAD^{tree}"),
        text(repo, "write-tree"),
        digest(git(repo, "diff", "--binary", "--cached", "HEAD").stdout),
        digest(git(repo, "diff", "--binary").stdout),
    )


def manifests(identity, payload):
    return Manifest(
        identity, tuple(Artifact.from_bytes(k, v) for k, v in payload.items())
    )


def receive(manifest, payload):
    return verify_receiver(manifest, payload, authorized=True, independent=True)


BASE_BINARY = b"base\x00\xff\x80\r\n"
CANDIDATE_BINARY = b"candidate\x00\x80\xff\n"
STAGED_BINARY = b"staged\x00\xff\x01\r\n\x80"
WORKTREE_BINARY = b"unstaged\x00\x80\xfe\n\xff\r"


def plan(dirty):
    expected = "staged" if dirty else "candidate"
    work = "unstaged" if dirty else "base"
    binary = WORKTREE_BINARY if dirty else CANDIDATE_BINARY
    code = (
        "from pathlib import Path; "
        f"assert Path('tracked.txt').read_text()=={expected!r}; "
        f"assert Path('working.txt').read_text()=={work!r}; "
        f"assert Path('asset.bin').read_bytes()=={binary!r}; "
        "assert Path('fixture.txt').read_text()=='declared input'; "
        "print('synthetic candidate validation passed')"
    )
    return json.dumps([sys.executable, "-c", code]).encode()


def fixture(tmp_path, dirty=False):
    repo = tmp_path / "origin"
    repo.mkdir()
    git(repo, "init", "--initial-branch=main")
    git(repo, "config", "user.name", "Synthetic checkpoint fixture")
    git(repo, "config", "user.email", "fixture@example.invalid")
    (repo / "tracked.txt").write_text("base")
    (repo / "working.txt").write_text("base")
    (repo / "asset.bin").write_bytes(BASE_BINARY)
    git(repo, "add", "tracked.txt", "working.txt", "asset.bin")
    git(repo, "commit", "-m", "synthetic base")
    base = text(repo, "rev-parse", "HEAD")
    git(repo, "switch", "-c", "candidate")
    (repo / "tracked.txt").write_text("candidate")
    (repo / "asset.bin").write_bytes(CANDIDATE_BINARY)
    git(repo, "add", "tracked.txt", "asset.bin")
    git(repo, "commit", "-m", "synthetic candidate")
    if dirty:
        (repo / "tracked.txt").write_text("staged")
        (repo / "asset.bin").write_bytes(STAGED_BINARY)
        git(repo, "add", "tracked.txt", "asset.bin")
        (repo / "working.txt").write_text("unstaged")
        (repo / "asset.bin").write_bytes(WORKTREE_BINARY)
    (repo / "fixture.txt").write_text("declared input")
    bundle = tmp_path / "candidate.bundle"
    git(
        repo, "bundle", "create", str(bundle), "refs/heads/main", "refs/heads/candidate"
    )
    payload = {
        "source.bundle": bundle.read_bytes(),
        "index.patch": git(repo, "diff", "--binary", "--cached", "HEAD").stdout,
        "worktree.patch": git(repo, "diff", "--binary").stdout,
        "validation-plan.json": plan(dirty),
        "inputs/fixture.txt": (repo / "fixture.txt").read_bytes(),
    }
    return repo, base, manifests(source(repo, base), payload), payload


def restore(tmp_path, manifest, payload):
    # Cold receiver has no prior checkout, object alternates, or warm cache.
    # Only explicit known fixture paths are copied (no generic extraction).
    independent = tmp_path / "receiver"
    independent.mkdir()
    bundle = independent / "candidate.bundle"
    bundle.write_bytes(payload["source.bundle"])
    receiver = receive(manifest, payload)
    assert receiver.verified
    repo = independent / "checkout"
    git(independent, "clone", "--branch", "candidate", str(bundle), str(repo))
    assert not (repo / ".git/objects/info/alternates").exists()
    for key, flags in (("index.patch", ["--index"]), ("worktree.patch", [])):
        if payload[key]:
            git(repo, "apply", *flags, "-", data=payload[key])
    (repo / "fixture.txt").write_bytes(payload["inputs/fixture.txt"])
    assert source(repo, manifest.source.base_commit) == manifest.source
    return repo, receiver


def observed_payload(repo, payload):
    return {
        **payload,
        "index.patch": git(repo, "diff", "--binary", "--cached", "HEAD").stdout,
        "worktree.patch": git(repo, "diff", "--binary").stdout,
        "inputs/fixture.txt": (repo / "fixture.txt").read_bytes(),
    }


@pytest.mark.parametrize("dirty", [False, True])
def test_candidate_survives_workspace_loss(tmp_path, dirty):
    _, base, manifest, payload = fixture(tmp_path, dirty)
    recovered, receiver = restore(tmp_path, manifest, payload)
    # The same tracked binary file has separate staged and unstaged bytes.
    # A text-only replay or a final worktree-only assertion would miss the
    # intermediate index state that the manifest requires.
    assert git(recovered, "show", "HEAD:asset.bin").stdout == CANDIDATE_BINARY
    assert git(recovered, "show", f"{base}:asset.bin").stdout == BASE_BINARY
    assert git(recovered, "show", ":asset.bin").stdout == (
        STAGED_BINARY if dirty else CANDIDATE_BINARY
    )
    assert (recovered / "asset.bin").read_bytes() == (
        WORKTREE_BINARY if dirty else CANDIDATE_BINARY
    )
    if dirty:
        assert b"GIT binary patch" in payload["index.patch"]
        assert b"GIT binary patch" in payload["worktree.patch"]
    before = source(recovered, base)
    inputs_before = receive(manifest, observed_payload(recovered, payload))
    result = subprocess.run(
        json.loads(payload["validation-plan.json"]),
        cwd=recovered,
        capture_output=True,
        env={"LANG": "C.UTF-8", "PYTHONNOUSERSITE": "1"},
    )
    after = source(recovered, base)
    evidence = ValidationObservation(
        manifest.sha256,
        before,
        after,
        inputs_before,
        receive(manifest, observed_payload(recovered, payload)),
        manifest.plan_sha256,
        True,
        result.returncode,
        digest(result.stdout + result.stderr),
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    assert result.stdout == b"synthetic candidate validation passed\n"
    assert validation_qualified(manifest, receiver, evidence)
    assert not validation_qualified(
        manifest, receiver, replace(evidence, executed=False)
    )
    for change in (
        {"exit_code": 1},
        {"exit_code": False},
        {"command_plan_sha256": digest(b"another test")},
        {"result_sha256": "not a digest"},
        {"result_sha256": None},
        {"manifest_sha256": digest(b"different manifest")},
        {"before": replace(before, base_commit="a" * 40)},
    ):
        assert not validation_qualified(manifest, receiver, replace(evidence, **change))

    # Green tests on a clean Git tree are not proof when declared untracked
    # input or hook changes after test. The exact same old receipt must fail.
    (recovered / "fixture.txt").write_text("changed after validation")
    assert source(recovered, base) == after
    altered = receive(manifest, observed_payload(recovered, payload))
    assert not validation_qualified(
        manifest, receiver, replace(evidence, inputs_after=altered)
    )
    (recovered / "fixture.txt").write_bytes(payload["inputs/fixture.txt"])
    (recovered / "working.txt").write_text("hook mutation")
    assert not validation_qualified(
        manifest, receiver, replace(evidence, after=source(recovered, base))
    )
    assert not validation_qualified(
        manifest,
        replace(receiver, manifest_sha256=digest(b"other source")),
        evidence,
    )


def test_thin_bundle_may_work_warm_but_fails_independent_cold_clone(tmp_path):
    repo, base, manifest, payload = fixture(tmp_path)
    thin = tmp_path / "thin.bundle"
    git(repo, "bundle", "create", str(thin), "refs/heads/candidate", "^" + base)
    assert git(repo, "bundle", "verify", str(thin)).returncode == 0
    empty = tmp_path / "empty"
    empty.mkdir()
    git(empty, "init")
    assert git(empty, "bundle", "verify", str(thin), check=False).returncode != 0
    result = git(empty, "clone", str(thin), "cold", check=False)
    assert result.returncode != 0
    # Exact transport of a thin bundle cannot assert that replay succeeded.
    thin_payload = {**payload, "source.bundle": thin.read_bytes()}
    thin_manifest = manifests(manifest.source, thin_payload)
    assert receive(thin_manifest, thin_payload).verified
    assert not receive(manifest, thin_payload).verified


def test_receiver_scope_missing_patch_asset_or_texture_refuses_recovery(tmp_path):
    _, _, manifest, payload = fixture(tmp_path)
    for a, i in [(False, True), (True, False), ("yes", True), (True, 1)]:
        assert not verify_receiver(
            manifest, payload, authorized=a, independent=i
        ).verified
    assert not receive(manifest, {**payload, "extra": b"unrelated"}).verified
    assert not receive(manifest, {**payload, "index.patch": b"unexpected"}).verified
    bad = {**payload, "inputs/fixture.txt": b"x" * len(payload["inputs/fixture.txt"])}
    assert not receive(manifest, bad).verified
    assert not receive(
        manifest,
        {**payload, "inputs/fixture.txt": bytearray(payload["inputs/fixture.txt"])},
    ).verified
    # Simulated asset bytes, not a real Blender export. The exact tracked tree
    # and viewing asset alone never suffice; editable and texture are required.
    editable = b"synthetic editable asset"
    pointer = (
        "version https://git-lfs.github.com/spec/v1\n"
        f"oid sha256:{digest(editable)}\nsize {len(editable)}\n"
    ).encode()
    assets = {
        **payload,
        "assets/model.glb": b"glTF synthetic runtime",
        "assets/model.blend": editable,
        "assets/texture.png": b"synthetic external texture",
    }
    complete = manifests(manifest.source, assets)
    assert receive(complete, assets).verified
    assert verify_lfs_pointer(pointer, editable)
    assert not verify_lfs_pointer(pointer, pointer)
    assert not verify_lfs_pointer(pointer, b"corrupt")
    assert not verify_lfs_pointer(pointer.replace(b"size ", b"size 0"), editable)
    assert not verify_lfs_pointer(b"invalid", editable)
    for missing in ("assets/model.blend", "assets/texture.png", "worktree.patch"):
        evidence = receive(complete, {k: v for k, v in assets.items() if k != missing})
        assert not evidence.verified
        assert evidence.reason == "artifact inventory mismatch"


def test_reattach_empty_workspace_stops_publication(tmp_path):
    _, _, manifest, payload = fixture(tmp_path)
    receiver = receive(manifest, payload)
    env = digest(b"synthetic environment")
    marker = digest(b"random nonsensitive canary")
    expected = ContinuityExpectation(env, marker, manifest.source, manifest.sha256)
    with pytest.raises(ValueError):
        replace(expected, marker_digest=None)
    actual = dict(
        reattached=True,
        environment_digest=env,
        marker_digest=marker,
        source=manifest.source,
        receiver=receiver,
    )
    for changed, result in (
        ({"reattached": False}, "attachment-unverified"),
        ({"reattached": 1}, "attachment-unverified"),
        ({"environment_digest": digest(b"other environment")}, "different-environment"),
        ({"marker_digest": None}, "marker-missing-or-changed"),
        ({"marker_digest": digest(b"altered")}, "marker-missing-or-changed"),
        ({"source": None}, "source-missing-or-changed"),
        ({"receiver": replace(receiver, verified=False)}, "receiver-unverified"),
        (
            {"receiver": replace(receiver, manifest_sha256="0" * 64)},
            "receiver-unverified",
        ),
        ({}, "continuity-verified"),
    ):
        assert assess_continuity(expected, **{**actual, **changed}) == result
    # Two affected tasks report the same trusted interruption ID, not a second
    # incident merely because their candidate/marker observations differ.
    assert incident_key(env, "transport-event-1") == incident_key(
        env, "transport-event-1"
    )
    assert incident_key(env, "transport-event-1") != incident_key(
        env, "transport-event-2"
    )
    for e, i in [("invalid", "event"), (env, ""), (env, "x" * 129)]:
        with pytest.raises(ValueError):
            incident_key(e, i)


def test_manifest_bounds_and_exact_identity(tmp_path):
    _, _, manifest, payload = fixture(tmp_path)
    source_id = manifest.source
    for changed in (
        {"repository": "bad"},
        {"base_ref": "not-a-ref"},
        {"candidate_ref": "refs/heads/../bad"},
        {"head_commit": "bad"},
        {"index_patch": "bad"},
    ):
        with pytest.raises(ValueError):
            replace(source_id, **changed)
    assert replace(source_id, candidate_ref="detached").candidate_ref == "detached"
    for name in (
        "",
        "/",
        "/absolute",
        "../escape",
        "a/../b",
        "a//b",
        "a/./b",
        "inputs/.git/config",
        "inputs/.ssh/key",
        "inputs/.env",
        "inputs/.env.local",
        "a\\b",
        "C:drive",
        "x\n",
        "x\x7f",
        "x" * 241,
    ):
        with pytest.raises(ValueError):
            Artifact.from_bytes(name, b"")
    for size in (-1, True, MAX_BYTES + 1):
        with pytest.raises(ValueError):
            Artifact("a", size, digest(b""))
    with pytest.raises(ValueError):
        Artifact("a", 1, "bad")
    artifacts = manifest.artifacts
    with pytest.raises(ValueError):
        Manifest(source_id, list(artifacts))
    with pytest.raises(ValueError):
        Manifest(
            source_id,
            (*artifacts, Artifact.from_bytes("inputs/fixture.txt/child", b"")),
        )
    for bad in (
        (),
        (*artifacts, artifacts[0]),
        tuple(Artifact.from_bytes(str(i), b"") for i in range(MAX_ARTIFACTS + 1)),
        (*artifacts, Artifact("oversized-total", MAX_BYTES, digest(b""))),
        tuple(a for a in artifacts if a.name != "source.bundle"),
        tuple(
            Artifact.from_bytes(a.name, b"wrong") if a.name == "index.patch" else a
            for a in artifacts
        ),
    ):
        with pytest.raises(ValueError):
            Manifest(source_id, bad)
    assert Manifest(source_id, tuple(reversed(artifacts))).sha256 == manifest.sha256
    assert (
        manifests(source_id, {**payload, "inputs/fixture.txt": b"other"}).sha256
        != manifest.sha256
    )


@pytest.mark.parametrize(
    "branch",
    [
        "main",
        "feature/checkpoint",
        "release/v1.2.3",
        "a./b",
        "feature/a-b_c",
        "a.LOCK/b",
        "nested/HEAD",
        "",
        "HEAD",
        "-option",
        "main.lock",
        "a.lock/b",
        "a//b",
        "a/",
        "/a",
        ".hidden",
        "a/.hidden",
        "a.",
        "a..b",
        "a/../b",
        "a@{x}",
        "a b",
        "a~b",
        "a^b",
        "a:b",
        "a?b",
        "a*b",
        "a[b",
        "a\\b",
        "a\x7f",
        "a\n",
    ],
)
def test_branch_identity_matches_git_checks(tmp_path, branch):
    # Git is the oracle in tests only. Production evidence validation uses
    # pure conservative branch-ref checks, never a process or repository.
    ref = f"refs/heads/{branch}"
    full = git(tmp_path, "check-ref-format", ref, check=False).returncode == 0
    checked = git(tmp_path, "check-ref-format", "--branch", branch, check=False)
    valid = full and checked.returncode == 0
    empty = digest(b"")
    fields = dict(
        repository="fixture/checkpoint",
        base_ref="refs/heads/main",
        candidate_ref="refs/heads/candidate",
        base_commit="a" * 40,
        head_commit="a" * 40,
        head_tree="b" * 40,
        index_tree="b" * 40,
        index_patch=empty,
        worktree_patch=empty,
    )
    # Both full branch refs must be independently valid. Detached is an
    # explicit candidate sentinel, never permitted for the base branch.
    for field in ("base_ref", "candidate_ref"):
        if valid:
            assert getattr(SourceIdentity(**{**fields, field: ref}), field) == ref
        else:
            with pytest.raises(ValueError, match="ref identity"):
                SourceIdentity(**{**fields, field: ref})
    with pytest.raises(ValueError, match="ref identity"):
        SourceIdentity(**{**fields, "base_ref": "detached"})
    assert (
        SourceIdentity(**{**fields, "candidate_ref": "detached"}).candidate_ref
        == "detached"
    )
