"""Synthetic offline baseline onboarding, with no actual owner data."""

from dataclasses import replace

import pytest

from axel import lifecycle_records as model
from axel import recovery_baseline as base
from axel import recovery_registry as registry

SCOPE = model.Scope("fixture-ws", "fixture-profile")
NOW = 100


def binding(key="a", revision=1):
    return base.BaselineBinding(
        SCOPE,
        key,
        "task-" + key,
        revision,
        "a" * 64,
        "b" * 64,
        "fixture-env",
        "predicate-" + key,
        "c" * 64,
        "d" * 64,
    )


def stamp(source="fixture-source", revision=1, observed=98, **kwargs):
    value = base.ReadStamp(
        SCOPE,
        source,
        revision,
        "cursor-" + str(revision),
        "e" * 64,
        observed,
        "receipt-" + source + "-" + str(revision) + "-" + str(observed),
        True,
        True,
    )
    return replace(value, **kwargs)


def observation(key="a", result="met", source="fixture-source", revision=1, **kwargs):
    value = base.BaselineObservation(
        binding(key),
        source,
        revision,
        "cursor-" + str(revision),
        "event-" + key,
        "fixture-evidence-" + key,
        "f" * 64,
        "receipt-observation-" + key + "-" + str(revision),
        99,
        97,
        105,
        result,
        ("agent",),
        "fixture-actor",
        "next-check",
    )
    return replace(value, **kwargs)


def snapshot(
    *rows,
    selected=None,
    unavailable=(),
    revision=1,
    previous=None,
    record=None,
    captured=100,
):
    if selected is None:
        selected = tuple(
            base.SelectedGate(row.binding.gate, row.source) for row in rows
        )
    grouped = {}
    for row in rows:
        grouped.setdefault(row.source, []).append(row)
    reads = []
    for source, values in grouped.items():
        first = values[0]
        reads.append(
            base.SourceRead(
                stamp(source, first.source_revision, first.observed_at - 1),
                stamp(source, first.source_revision, first.observed_at),
                tuple(values),
            )
        )
    return base.Baseline(
        SCOPE,
        "series",
        record or "baseline-" + str(revision),
        revision,
        previous,
        captured,
        selected,
        tuple(reads),
        unavailable,
    )


def view(s, *, now=NOW, gates=None, sources=None, history=None):
    if gates is None:
        gates = tuple(
            base.CurrentGate(
                row.binding,
                row.owner_action_ref,
                now,
                "binding-read-" + row.binding.gate,
            )
            for read in s.sources
            for row in read.observations
        )
    if sources is None:
        sources = tuple(
            replace(read.after, observed_at=now, receipt="current-read")
            for read in s.sources
        )
    return base.project(
        s, now=now, current_gates=gates, current_sources=sources, history=history
    )


def change_read(s, **kwargs):
    return replace(s, sources=(replace(s.sources[0], **kwargs),))


def test_three_initial_results_and_no_episode_authority():
    a, b, c = (
        observation("a", "met"),
        observation("b", "unknown"),
        observation("c", "unmet", categories=("owner",), owner_action_ref="owner-ref"),
    )
    s = snapshot(a, b, c)
    result = view(s)
    assert [v.current_result for v in result] == ["met", "unknown", "unmet"]
    assert [v.historical_result for v in result] == ["met", "unknown", "unmet"]
    assert all(v.coverage_complete and v.observation_age == 1 for v in result)
    assert all(
        not v.owner_handoff and not v.grants_authority and not v.recovery_credit
        for v in result
    )
    assert all(v.baseline == base.reference(s) for v in result)
    assert not hasattr(s, "episode") and not hasattr(a.binding, "episode")
    assert result[1].actor == "revalidator" and result[2].actor == "fixture-actor"
    with pytest.raises(model.RecordError, match="append_type"):
        registry.append(registry.Journal(SCOPE), s)
    assert registry.replay(registry.Journal(SCOPE)).revision == 0


def test_selection_dependencies_and_missing_manifest():
    a, b = observation("a", "unmet"), observation("b", "met")
    s = snapshot(
        a,
        b,
        selected=(
            base.SelectedGate("a", a.source),
            base.SelectedGate("b", b.source, ("a",)),
        ),
    )
    v = view(s)
    assert v[1].current_result == "met" and v[1].blocked_by == ("a",)
    assert v[1].next_condition == "await-prerequisites" and v[1].actor == "dependency"
    a = replace(a, result="met")
    v = view(snapshot(a, b, selected=s.selected))
    assert v[1].blocked_by == ()
    with pytest.raises(model.RecordError, match="coverage_manifest"):
        view(snapshot(a, selected=s.selected))
    p = snapshot(a, selected=s.selected, unavailable=(base.Unavailable("b", "denied"),))
    v = view(p)
    assert [e.current_result for e in v] == ["unknown", "unknown"]
    assert not v[0].coverage_complete and v[0].historical_result == "met"
    assert v[1].historical_result is None and v[1].source_revision is None
    assert "unavailable" in v[1].issues and "partial_selection" in v[0].issues


@pytest.mark.parametrize(
    "kwargs",
    [
        {"source_at": None},
        {"expiry": None},
        {"expiry": 100},
        {"expiry": 99},
    ],
)
def test_missing_time_or_expiry_never_current(kwargs):
    s = snapshot(observation(**kwargs))
    v = view(s)[0]
    assert v.current_result == "unknown" and v.historical_result == "met"
    assert "unknown_or_expired" in v.issues and not v.owner_handoff


@pytest.mark.parametrize(
    "variant",
    [
        "before-audience",
        "after-audience",
        "read-capability",
        "missing-receipt",
        "source-drift",
        "wrong-cursor",
        "missing-current",
        "current-audience",
        "current-read-capability",
        "current-version",
        "current-cursor",
        "current-old-read",
        "row-receipt",
        "row-revision",
        "row-cursor",
        "audience-drift",
    ],
)
def test_incoherent_source_preserves_history_and_suppresses_all(variant):
    a, b = observation("a"), observation("b", source="other-source")
    s = snapshot(a, b)
    read = s.sources[0]
    current = tuple(
        replace(r.after, observed_at=NOW, receipt="read-again") for r in s.sources
    )
    reads = list(s.sources)
    if variant == "before-audience":
        reads[0] = replace(read, before=replace(read.before, audience_verified=False))
    elif variant == "after-audience":
        reads[0] = replace(read, after=replace(read.after, audience_verified=False))
    elif variant == "read-capability":
        reads[0] = replace(read, before=replace(read.before, read_supported=False))
    elif variant == "missing-receipt":
        reads[0] = replace(read, after=replace(read.after, receipt=None))
    elif variant == "source-drift":
        reads[0] = replace(read, after=replace(read.after, revision=2))
    elif variant == "wrong-cursor":
        reads[0] = replace(read, after=replace(read.after, cursor="new-cursor"))
    elif variant == "audience-drift":
        reads[0] = replace(read, after=replace(read.after, audience_digest="0" * 64))
    elif variant.startswith("row-"):
        patch = {
            "row-receipt": {"receipt": None},
            "row-revision": {"source_revision": 2},
            "row-cursor": {"source_cursor": "different"},
        }[variant]
        reads[0] = replace(read, observations=(replace(a, **patch),))
    else:
        patch = {
            "current-audience": {"audience_verified": False},
            "current-read-capability": {"read_supported": False},
            "current-version": {"revision": 2},
            "current-cursor": {"cursor": "different"},
            "current-old-read": {"observed_at": 98},
        }
        current = (
            current[1:]
            if variant == "missing-current"
            else (replace(current[0], **patch[variant]), current[1])
        )
    s = replace(s, sources=tuple(reads))
    views = view(s, sources=current)
    assert all(
        v.current_result == "unknown" and v.historical_result == "met" for v in views
    )
    assert (
        not views[0].coverage_complete
        and "source_or_audience_unverified" in views[0].issues
    )
    assert "partial_selection" in views[1].issues


@pytest.mark.parametrize("case", ["missing", "binding", "owner-action"])
def test_independent_binding_and_owner_action_discrepancy(case):
    a = observation(owner_action_ref="owner-ref", result="unmet")
    s = snapshot(a)
    items = {
        "missing": (),
        "binding": (
            base.CurrentGate(
                replace(a.binding, task_revision=2), "owner-ref", NOW, "binding-read"
            ),
        ),
        "owner-action": (base.CurrentGate(a.binding, None, NOW, "binding-read"),),
    }
    v = view(s, gates=items[case])[0]
    assert v.current_result == "unknown" and not v.owner_handoff
    assert (
        "owner_action_conflict" if case == "owner-action" else "binding_unverified"
    ) in v.issues


def test_successor_distinct_namespace_and_source_history():
    first = snapshot(observation())
    second_row = observation(
        result="unmet",
        revision=2,
        observed_at=101,
        source_at=101,
        expiry=110,
        source_event="new-event",
    )
    second = snapshot(
        second_row, revision=2, previous=base.reference(first), captured=102
    )
    base.validate_history((first, second))
    assert view(first)[0].historical_result == "met"
    assert (
        view(second, now=103, history=(first, second))[0].historical_result == "unmet"
    )
    with pytest.raises(model.RecordError, match="initial_revision"):
        view(second, now=103)
    with pytest.raises(model.RecordError, match="history_tip"):
        view(first, history=(first, second))
    with pytest.raises(model.RecordError, match="successor_binding"):
        base.validate_history((first, replace(second, series="other")))
    with pytest.raises(model.RecordError, match="initial_revision"):
        base.validate_history((second, first))  # first element is not initial


def test_history_rejects_reused_record_and_old_source_after_gap():
    a = observation(revision=2)
    first = snapshot(a)
    second = snapshot(
        selected=first.selected,
        unavailable=(base.Unavailable("a", "policy-denial"),),
        revision=2,
        previous=base.reference(first),
        captured=101,
    )
    third = snapshot(
        observation(revision=3, observed_at=102, source_at=101),
        revision=3,
        previous=base.reference(second),
        record=first.record,
        captured=103,
    )
    with pytest.raises(model.RecordError, match="record_reused"):
        base.validate_history((first, second, third))
    third = snapshot(
        observation(revision=1, observed_at=102),
        revision=3,
        previous=base.reference(second),
        captured=103,
    )
    with pytest.raises(model.RecordError, match="source_revision_regressed"):
        base.validate_history((first, second, third))


def test_source_event_rebinding_and_timestamp_regression():
    a = observation()
    first = snapshot(a)
    revised = replace(a, result="unmet", observed_at=101)
    second = snapshot(revised, revision=2, previous=base.reference(first), captured=102)
    with pytest.raises(model.RecordError, match="source_revision_conflict"):
        base.validate_successor(second, first)
    revised = replace(a, observed_at=98)
    second = snapshot(revised, revision=2, previous=base.reference(first), captured=102)
    with pytest.raises(model.RecordError, match="observation_regressed"):
        base.validate_successor(second, first)


@pytest.mark.parametrize(
    "make,code",
    [
        (lambda s: replace(s, selected=()), "empty_selection"),
        (lambda s: replace(s, selected=s.selected + s.selected), "duplicate_gate"),
        (
            lambda s: replace(
                s, selected=(base.SelectedGate("a", "fixture-source", ("missing",)),)
            ),
            "missing_prerequisite",
        ),
        (
            lambda s: replace(
                s, selected=(base.SelectedGate("a", "fixture-source", ("a",)),)
            ),
            "dependency_cycle",
        ),
        (
            lambda s: replace(
                s, selected=(base.SelectedGate("a", "fixture-source", ("a", "a")),)
            ),
            "duplicate_dependency",
        ),
        (lambda s: replace(s, schema_version=2), "schema_version"),
        (
            lambda s: replace(s, previous=base.BaselineRef("old", 1, "0" * 64)),
            "initial_previous",
        ),
        (lambda s: replace(s, revision=2), "previous_type"),
        (
            lambda s: replace(
                s, revision=2, previous=base.BaselineRef(s.record, 1, "0" * 64)
            ),
            "previous_identity",
        ),
        (lambda s: replace(s, sources=s.sources + s.sources), "source_identity"),
        (lambda s: change_read(s, observations=()), "empty_source_read"),
        (
            lambda s: change_read(s, observations=s.sources[0].observations * 2),
            "unexpected_or_duplicate_observation",
        ),
        (
            lambda s: change_read(s, after=replace(s.sources[0].after, observed_at=97)),
            "read_order",
        ),
        (
            lambda s: change_read(s, after=replace(s.sources[0].after, source="other")),
            "source_identity",
        ),
        (
            lambda s: replace(s, unavailable=(base.Unavailable("a", "denied"),)),
            "unavailable_overlap",
        ),
        (
            lambda s: replace(s, unavailable=(base.Unavailable("bad", "denied"),)),
            "unavailable_overlap",
        ),
    ],
)
def test_invalid_baseline_shape(make, code):
    with pytest.raises(model.RecordError, match=code):
        view(make(snapshot(observation())))


@pytest.mark.parametrize(
    "patch,code",
    [
        ({"observed_at": 101}, "future_observation"),
        ({"observed_at": 97}, "observation_outside_read"),
        ({"source_at": 100}, "source_time"),
        ({"expiry": 96}, "expiry_before_event"),
        ({"result": "invalid"}, "result"),
        ({"categories": ()}, "categories"),
        ({"categories": ("agent", "agent")}, "categories"),
        (
            {"binding": replace(binding(), scope=model.Scope("foreign", "profile"))},
            "binding_scope",
        ),
        ({"evidence_digest": "invalid"}, "digest"),
    ],
)
def test_invalid_observation(patch, code):
    s = snapshot(observation())
    with pytest.raises(model.RecordError, match=code):
        view(change_read(s, observations=(replace(observation(), **patch),)))


def test_invalid_current_and_history():
    s = snapshot(observation())
    with pytest.raises(model.RecordError, match="evaluation_before_capture"):
        view(s, now=99)
    g = base.CurrentGate(binding(), None, NOW, "binding-read")
    with pytest.raises(model.RecordError, match="unexpected_or_duplicate_current_gate"):
        view(s, gates=(g, g))
    st = stamp(observed=100)
    with pytest.raises(
        model.RecordError, match="unexpected_or_duplicate_current_source"
    ):
        view(s, sources=(st, st))
    with pytest.raises(model.RecordError, match="future_read"):
        view(s, sources=(replace(st, observed_at=101),))
    with pytest.raises(model.RecordError, match="history_limit"):
        base.validate_history(())


@pytest.mark.parametrize(
    "patch",
    [
        {"receipt": None},
        {"receipt": "receipt-observation-a-1"},
        {"observed_at": 99},
    ],
)
def test_current_binding_requires_independent_read_receipt(patch):
    row = observation()
    item = base.CurrentGate(row.binding, None, NOW, "binding-read")
    v = view(snapshot(row), gates=(replace(item, **patch),))[0]
    assert v.current_result == "unknown" and "binding_unverified" in v.issues


def test_current_source_read_receipt_must_be_independent():
    s = snapshot(observation())
    v = view(s, sources=(s.sources[0].after,))[0]
    assert v.current_result == "unknown" and "source_or_audience_unverified" in v.issues


def test_baseline_predecessor_digest_and_source_time_after_unknown_gap():
    row = observation(source_at=98)
    first = snapshot(row)
    second = snapshot(
        observation(
            revision=2,
            observed_at=101,
            source_at=None,
            result="unknown",
            source_event="event-unknown",
        ),
        revision=2,
        previous=base.reference(first),
        captured=102,
    )
    modified = change_read(
        first, observations=(replace(row, evidence_digest="0" * 64),)
    )
    assert base.reference(first) != base.reference(modified)
    with pytest.raises(model.RecordError, match="successor_binding"):
        base.validate_history((modified, second))
    third = snapshot(
        observation(revision=3, observed_at=103, source_at=97),
        revision=3,
        previous=base.reference(second),
        captured=104,
    )
    with pytest.raises(model.RecordError, match="source_time_regressed"):
        base.validate_history((first, second, third))


def test_reused_event_identity_and_same_revision_conflict():
    first = snapshot(observation())
    newer = snapshot(
        observation(revision=2, observed_at=101, source_at=100),
        revision=2,
        previous=base.reference(first),
        captured=102,
    )
    with pytest.raises(model.RecordError, match="source_event_rebound"):
        base.validate_history((first, newer))
    changed = snapshot(
        observation(result="unmet", source_event="another-event", observed_at=101),
        revision=2,
        previous=base.reference(first),
        captured=102,
    )
    with pytest.raises(model.RecordError, match="source_revision_conflict"):
        base.validate_history((first, changed))
    altered = snapshot(
        observation(evidence_digest="0" * 64, observed_at=101),
        revision=2,
        previous=base.reference(first),
        captured=102,
    )
    with pytest.raises(model.RecordError, match="source_revision_conflict"):
        base.validate_history((first, altered))


def test_unchanged_source_revision_cannot_replace_event_or_extend_expiry():
    row = observation()
    first = snapshot(row)
    later = replace(
        row, observed_at=106, receipt="fresh-read", source_event="new-event", expiry=110
    )
    successor = snapshot(
        later, revision=2, previous=base.reference(first), captured=107
    )
    with pytest.raises(model.RecordError, match="source_revision_conflict"):
        base.validate_history((first, successor))
    # A newly read identical fact does not refresh its original expiry.
    old_fact = replace(row, observed_at=106, receipt="fresh-read")
    same_fact = snapshot(
        old_fact, revision=2, previous=base.reference(first), captured=107
    )
    assert (
        view(same_fact, now=108, history=(first, same_fact))[0].current_result
        == "unknown"
    )


def test_current_source_read_cannot_predate_baseline_capture():
    s = snapshot(observation(), captured=103)
    stale = replace(s.sources[0].after, observed_at=101, receipt="distinct-but-old")
    v = view(s, now=104, sources=(stale,))[0]
    assert v.current_result == "unknown" and "source_or_audience_unverified" in v.issues
    assert view(s, now=104)[0].current_result == "met"


def test_receipt_rebinding_observation_and_read_stamp():
    row = observation()
    first = snapshot(row)
    newer = observation(
        result="unmet",
        revision=2,
        source_event="new-event",
        observed_at=101,
        source_at=100,
        receipt=row.receipt,
    )
    second = snapshot(newer, revision=2, previous=base.reference(first), captured=102)
    with pytest.raises(model.RecordError, match="receipt_rebound"):
        base.validate_history((first, second))
    valid = replace(newer, receipt="new-observation-receipt")
    second = snapshot(valid, revision=2, previous=base.reference(first), captured=102)
    assert view(second, now=103, history=(first, second))[0].current_result == "unmet"
    read = second.sources[0]
    rebound = change_read(
        second, before=replace(read.before, receipt=first.sources[0].before.receipt)
    )
    with pytest.raises(model.RecordError, match="receipt_rebound"):
        base.validate_history((first, rebound))
    stale = replace(read.after, receipt=first.sources[0].after.receipt, observed_at=103)
    assert (
        view(second, now=103, history=(first, second), sources=(stale,))[
            0
        ].current_result
        == "unknown"
    )


def test_batch_observation_receipt_can_cover_multiple_gates_but_not_change_payload():
    a, b = observation("a", receipt="batch"), observation("b", receipt="batch")
    first = snapshot(a, b)
    assert all(v.current_result == "met" for v in view(first))
    second = snapshot(
        a,
        selected=first.selected,
        unavailable=(base.Unavailable("b", "source-unavailable"),),
        revision=2,
        previous=base.reference(first),
        captured=101,
    )
    with pytest.raises(model.RecordError, match="receipt_rebound"):
        base.validate_history((first, second))


def test_reused_observation_receipt_after_missing_interval():
    row = observation()
    first = snapshot(row)
    second = snapshot(
        selected=first.selected,
        unavailable=(base.Unavailable("a", "source-unavailable"),),
        revision=2,
        previous=base.reference(first),
        captured=101,
    )
    third = snapshot(
        observation(
            revision=2,
            source_event="new-event",
            observed_at=102,
            source_at=100,
            receipt=row.receipt,
        ),
        revision=3,
        previous=base.reference(second),
        captured=103,
    )
    with pytest.raises(model.RecordError, match="receipt_rebound"):
        base.validate_history((first, second, third))


def test_unavailable_successor_keeps_original_historical_age_and_reference():
    row = observation()
    first = snapshot(row)
    second = snapshot(
        selected=first.selected,
        unavailable=(base.Unavailable("a", "policy-denial"),),
        revision=2,
        previous=base.reference(first),
        captured=106,
    )
    v = view(second, now=107, history=(first, second))[0]
    assert v.current_result == "unknown" and v.observed_result is None
    assert (
        v.historical_result == "met"
        and v.source_revision == 1
        and v.observation_age == 8
    )
    assert (
        v.historical_baseline == base.reference(first)
        and v.historical_capture_consistent
    )
    assert not v.coverage_complete and not v.owner_handoff and not v.recovery_credit


def test_capture_drift_does_not_replace_prior_consistent_history():
    first = snapshot(observation())
    row = observation(
        result="unmet",
        revision=2,
        source_event="new-event",
        observed_at=101,
        source_at=100,
        expiry=110,
    )
    second = snapshot(row, revision=2, previous=base.reference(first), captured=102)
    drifted = change_read(second, after=replace(second.sources[0].after, revision=3))
    v = view(drifted, now=103, history=(first, drifted))[0]
    assert v.historical_result == "met" and v.historical_baseline == base.reference(
        first
    )
    assert (
        v.observed_result == "unmet"
        and v.current_result == "unknown"
        and v.observation_age == 4
    )
    assert v.historical_capture_consistent and not v.coverage_complete
    first_drift = change_read(first, after=replace(first.sources[0].after, revision=2))
    v0 = view(first_drift)[0]
    assert v0.historical_result == "met" and not v0.historical_capture_consistent


def test_independent_current_gate_receipt_cannot_be_shared_or_reused_across_gates():
    a, b = observation("a"), observation("b")
    s = snapshot(a, b)
    shared = (
        base.CurrentGate(a.binding, None, NOW, "same-binding-read"),
        base.CurrentGate(b.binding, None, NOW, "same-binding-read"),
    )
    result = view(s, gates=shared)
    assert all(
        v.current_result == "unknown" and not v.coverage_complete for v in result
    )
    assert all("binding_unverified" in v.issues for v in result)
    for receipt in (b.receipt, s.sources[0].before.receipt, "current-read"):
        reused = (
            base.CurrentGate(a.binding, None, NOW, receipt),
            base.CurrentGate(b.binding, None, NOW, "binding-b"),
        )
        assert all(v.current_result == "unknown" for v in view(s, gates=reused))
    assert all(v.current_result == "met" for v in view(s))
