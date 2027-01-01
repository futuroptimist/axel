"""Invented, deterministic gate fixtures; no live project or owner data."""

from dataclasses import replace

import pytest

from axel import lifecycle_records as model
from axel import recovery_registry as recovery

SCOPE = model.Scope("fixture-workspace", "fixture-profile")
NOW = 100


def gate(key="a", *, result="unmet", categories=("external",), prereqs=()):
    binding = recovery.Binding(
        SCOPE,
        key,
        "episode-" + key,
        "task-" + key,
        1,
        "a" * 64,
        "b" * 64,
        "fixture-env",
        "predicate-" + key,
        "d" * 64,
        "e" * 64,
    )
    observation = recovery.Observation(
        binding,
        "fixture-source",
        1,
        "c" * 64,
        99,
        98,
        101,
        result,
        "fixture-event-" + key,
        owner_qualified="owner" in categories,
    )
    return recovery.Gate(
        binding, 1, observation, categories, "fixture-actor", "check-fixture", prereqs
    )


def project(*gates, now=NOW, complete=True, bindings=None, revision=None):
    if bindings is None:
        bindings = tuple(g.binding for g in gates)
    current = max((g.revision for g in gates), default=1)
    return recovery.project(
        recovery.Registry(SCOPE, current, gates, complete),
        now=now,
        current_bindings=bindings,
        expected_revision=current if revision is None else revision,
    )


def test_expiry_boundary_and_future_observation():
    g = gate()
    view = project(g)[0]
    assert view.state == "unmet"
    assert view.current_coverage and view.freshness_verified
    assert view.source == g.observation.source and view.source_revision == 1
    assert view.observation_age == 1
    stale = project(g, now=101)[0]
    assert stale.state == "unknown" and not stale.freshness_verified
    assert stale.current_coverage and stale.observation_age == 2
    future = replace(g, observation=replace(g.observation, observed_at=101))
    with pytest.raises(model.RecordError, match="future_observation"):
        project(future)


def test_required_dependency_is_transitive():
    a = gate()
    b = gate("b", result="met", prereqs=("a",))
    c = gate("c", categories=("owner",), prereqs=("b",))
    c = replace(c, owner_handoff=True)
    views = project(c, b, a)
    assert [v.gate for v in views] == ["a", "b", "c"]
    assert views[1].state == "waiting" and views[1].observed_result == "met"
    assert views[2].blocked_by == ("b",) and not views[2].owner_handoff
    assert views[2].next_condition == "await-prerequisites"
    a = replace(a, observation=replace(a.observation, result="met"))
    views = project(a, b, c)
    assert views[2].owner_handoff and not views[2].grants_authority


def test_uncertain_source_cannot_handoff():
    g = gate(categories=("owner",))
    g = replace(g, owner_handoff=True)
    assert project(g)[0].owner_handoff
    for view in (
        project(g, complete=False)[0],
        project(g, revision=2)[0],
        project(g, bindings=())[0],
        project(g, bindings=(replace(g.binding, task_revision=2),))[0],
    ):
        assert view.state == "unknown"
        assert not view.owner_handoff
        assert not view.current_coverage and not view.freshness_verified
        assert "unknown" in view.categories


@pytest.mark.parametrize("category", ["external", "policy", "unknown"])
def test_multiple_constraints_do_not_create_ready_owner_action(category):
    g = replace(gate(categories=("owner", category)), owner_handoff=True)
    assert not project(g)[0].owner_handoff


def test_obsolete_owner_action_retired_at_positive_observation():
    g = gate(categories=("owner",))
    g = replace(g, owner_handoff=True)
    g = replace(g, observation=replace(g.observation, result="met"))
    assert not project(g)[0].owner_handoff


def test_stale_observation_and_unknown_expiry():
    g = gate()
    for expiry in (None, 100, 99):
        value = replace(g, observation=replace(g.observation, expiry=expiry))
        assert project(value)[0].state == "unknown"


def test_bad_dependencies_fail_closed():
    a = gate(prereqs=("b",))
    with pytest.raises(model.RecordError, match="missing_prerequisite"):
        project(a)
    b = gate("b", prereqs=("a",))
    with pytest.raises(model.RecordError, match="dependency_cycle"):
        project(a, b)
    with pytest.raises(model.RecordError, match="duplicate_gate"):
        project(a, a)
    with pytest.raises(model.RecordError, match="duplicate_id"):
        project(replace(a, prerequisites=("b", "b")), b)


def test_bindings_and_scope_are_strict():
    g = gate()
    with pytest.raises(model.RecordError, match="scope"):
        project(g, bindings=(replace(g.binding, scope=model.Scope("other", "p")),))
    with pytest.raises(model.RecordError, match="duplicate_binding"):
        project(g, bindings=(g.binding, g.binding))
    wrong = replace(g.observation, binding=replace(g.binding, task_revision=2))
    with pytest.raises(model.RecordError, match="observation_binding"):
        project(replace(g, observation=wrong))


def test_evidence_categories_are_independent_of_result():
    g = gate(categories=("policy", "external"))
    assert project(g)[0].categories == ("policy", "external")
    assert project(g)[0].state == "unmet"
    assert not project(g)[0].grants_authority
    g = replace(g, observation=replace(g.observation, result="met"))
    assert project(g)[0].state == "met"
    assert project(g)[0].categories == ("policy", "external")


def test_inconsistent_observation_time():
    g = gate()
    with pytest.raises(model.RecordError, match="source_time"):
        project(replace(g, observation=replace(g.observation, source_at=100)))
    with pytest.raises(model.RecordError, match="expiry_before_event"):
        project(replace(g, observation=replace(g.observation, expiry=97)))


def command(*gates, revision=0, op="operation-1", now=NOW, expected=None):
    if expected is None:
        expected = tuple((g.binding.gate, g.revision - 1) for g in gates)
    return recovery.Append(
        SCOPE,
        op,
        "fixture-actor",
        revision,
        expected,
        gates,
        now,
        True,
        "fixture-reason",
    )


def fresh(g, **kwargs):
    return replace(
        g,
        revision=g.revision + 1,
        observation=replace(
            g.observation,
            source_revision=g.observation.source_revision + 1,
            source_event="event-" + str(g.observation.source_revision + 1),
            **kwargs,
        ),
    )


def test_atomic_receipt_and_replay_after_lost_result():
    initial = recovery.Journal(SCOPE)
    g = gate()
    c1 = command(g)
    j1, receipt = recovery.append(initial, c1)
    assert not initial.entries
    assert recovery.lookup(j1, scope=SCOPE, operation=c1.operation) == receipt
    assert recovery.lookup(j1, scope=SCOPE, operation="missing") is None
    g2 = fresh(g, result="met")
    j2, receipt2 = recovery.append(j1, command(g2, revision=1, op="operation-2"))
    assert receipt2.registry_revision == 2
    assert recovery.replay(j2).gates == (g2,)
    assert recovery.replay(j1).gates == (g,)
    assert recovery.append(j2, c1) == (j2, receipt)
    assert receipt.chain_digest != receipt2.chain_digest
    with pytest.raises(model.RecordError, match="operation_conflict"):
        recovery.append(j2, replace(c1, actor="other"))
    with pytest.raises(model.RecordError, match="scope"):
        recovery.lookup(j2, scope=model.Scope("other", "p"), operation=c1.operation)


def test_conflicts_and_invalid_graph_leave_prior_unchanged():
    g = gate()
    initial = recovery.Journal(SCOPE)
    j1, _ = recovery.append(initial, command(g))
    candidate = fresh(g, result="met")
    c = command(candidate, revision=1, op="operation-2")
    j2, _ = recovery.append(j1, c)
    with pytest.raises(model.RecordError, match="registry_conflict"):
        recovery.append(j2, replace(c, operation="another-writer"))
    with pytest.raises(model.RecordError, match="gate_conflict"):
        recovery.append(j1, replace(c, expected_gates=(("a", 0),)))
    with pytest.raises(model.RecordError, match="episode_dependencies_changed"):
        recovery.append(
            j1, replace(c, changes=(replace(candidate, prerequisites=("b",)),))
        )
    assert recovery.replay(j1).gates == (g,)
    assert recovery.replay(j2).gates == (candidate,)


def test_history_preserves_superseded_binding_and_requires_new_episode():
    g = gate()
    j1, _ = recovery.append(recovery.Journal(SCOPE), command(g))
    old = fresh(g, result="met")
    j2, _ = recovery.append(j1, command(old, revision=1, op="operation-2"))
    invalid = fresh(old, result="unmet")
    with pytest.raises(model.RecordError, match="reopen_requires_episode"):
        recovery.append(j2, command(invalid, revision=2, op="operation-3"))
    changed = replace(invalid.binding, task_revision=2)
    invalid = replace(
        invalid,
        binding=changed,
        observation=replace(invalid.observation, binding=changed),
    )
    with pytest.raises(model.RecordError, match="episode_binding_changed"):
        recovery.append(j2, command(invalid, revision=2, op="operation-3"))
    changed = replace(changed, episode="episode-new")
    reopened = replace(
        invalid,
        binding=changed,
        observation=replace(invalid.observation, binding=changed),
    )
    j3, _ = recovery.append(j2, command(reopened, revision=2, op="operation-3"))
    assert recovery.replay(j3).gates == (reopened,)
    assert recovery.replay(j2).gates == (old,)
    reused = fresh(reopened)
    reused = replace(
        reused,
        binding=old.binding,
        observation=replace(reused.observation, binding=old.binding),
    )
    with pytest.raises(model.RecordError, match="episode_reuse"):
        recovery.append(j3, command(reused, revision=3, op="operation-4"))


def test_source_conflict_and_tampered_receipt():
    g = gate()
    j1, _ = recovery.append(recovery.Journal(SCOPE), command(g))
    bad = replace(g, revision=2, observation=replace(g.observation, result="met"))
    with pytest.raises(model.RecordError, match="source_revision_conflict"):
        recovery.append(j1, command(bad, revision=1, op="operation-2"))
    entry = j1.entries[0]
    tampered = replace(
        j1,
        entries=(
            replace(entry, receipt=replace(entry.receipt, chain_digest="f" * 64)),
        ),
    )
    with pytest.raises(model.RecordError, match="receipt_integrity"):
        recovery.replay(tampered)


def test_owner_qualification_and_unknown_next_action():
    g = replace(gate(categories=("owner",)), owner_handoff=True)
    assert project(g)[0].owner_handoff
    unqualified = replace(g, observation=replace(g.observation, owner_qualified=False))
    assert not project(unqualified)[0].owner_handoff
    for name in ("policy_digest", "dependency_digest"):
        view = project(g, bindings=(replace(g.binding, **{name: "f" * 64}),))[0]
        assert view.state == "unknown" and view.next_condition == "revalidate"
        assert not view.owner_handoff


def with_cause(g, cause="cause-1", **kwargs):
    fields = dict(
        binding=g.binding,
        cause=cause,
        boundary="fixture-boundary",
        gate_observation_digest=recovery.observation_digest(g.observation),
        source="fixture-cause-source",
        source_revision=1,
        source_event="fixture-cause-event",
        evidence_digest="f" * 64,
        observed_at=100,
        expiry=101,
    )
    fields.update(kwargs)
    return replace(g, cause=cause, cause_witness=recovery.CauseWitness(**fields))


def groups(*gates, now=NOW):
    revision = max(g.revision for g in gates)
    return recovery.confirmed_groups(
        recovery.Registry(SCOPE, revision, gates, True),
        now=now,
        current_bindings=tuple(g.binding for g in gates),
        expected_revision=revision,
    )


def test_confirmed_grouping_does_not_change_gate_exit_predicates():
    a, b = with_cause(gate()), with_cause(gate("b"))
    assert groups(a, b)[0].gates == ("a", "b")
    assert groups(a) == ()
    assert groups(a, replace(b, cause_witness=None)) == ()
    assert groups(a, with_cause(b, boundary="other-boundary")) == ()
    assert groups(a, replace(b, actor="other-actor")) == ()
    recovered = replace(b, observation=replace(b.observation, result="met"))
    assert groups(a, recovered) == ()
    assert [v.state for v in project(a, recovered)] == ["unmet", "met"]
    with pytest.raises(model.RecordError, match="cause_identity"):
        groups(a, replace(b, cause="other"))


def test_reused_source_event_and_observation_order_fail_closed():
    g = gate()
    j1, _ = recovery.append(recovery.Journal(SCOPE), command(g))
    reused = replace(
        g, revision=2, observation=replace(g.observation, source_revision=2)
    )
    with pytest.raises(model.RecordError, match="source_event_conflict"):
        recovery.append(j1, command(reused, revision=1, op="operation-2"))
    early = fresh(g, observed_at=98)
    with pytest.raises(model.RecordError, match="observation_order"):
        recovery.append(j1, command(early, revision=1, op="operation-2"))
    with pytest.raises(model.RecordError, match="event_order"):
        recovery.append(j1, command(fresh(g), revision=1, op="operation-2", now=99))


def test_batched_append_rejects_cycle_and_retains_all_prior_records():
    a, b = gate(), gate("b")
    journal, _ = recovery.append(recovery.Journal(SCOPE), command(b, a))
    assert recovery.replay(journal).gates == (a, b)

    def changed(g, prerequisite):
        v = fresh(g)
        binding = replace(
            v.binding, episode="new-" + v.binding.gate, dependency_digest="f" * 64
        )
        return replace(
            v,
            binding=binding,
            observation=replace(v.observation, binding=binding),
            prerequisites=(prerequisite,),
        )

    a2 = changed(a, "b")
    b2 = changed(b, "a")
    with pytest.raises(model.RecordError, match="dependency_cycle"):
        recovery.append(journal, command(a2, b2, revision=1, op="operation-2"))
    assert recovery.replay(journal).gates == (a, b)


@pytest.mark.parametrize(
    "field,value,reason",
    [
        ("expected_revision", True, "integer"),
        ("expected_gates", (("a", 0), ("a", 0)), "expected_gates"),
        ("expected_gates", (("b", 0),), "expected_keys"),
        ("coverage_complete", "true", "coverage"),
        ("schema_version", 2, "schema_version"),
        ("schema_version", True, "schema_version"),
        ("actor", "bad identity", "id"),
    ],
)
def test_malformed_commands_fail_closed(field, value, reason):
    journal = recovery.Journal(SCOPE)
    with pytest.raises(model.RecordError, match=reason):
        recovery.append(journal, replace(command(gate()), **{field: value}))
    assert recovery.replay(journal).revision == 0


def test_unknown_revalidation_cannot_erase_prior_positive_episode():
    initial = recovery.Journal(SCOPE)
    original = gate()
    first, _ = recovery.append(initial, command(original))
    positive = fresh(original, result="met")
    recovered, _ = recovery.append(
        first, command(positive, revision=1, op="operation-2")
    )
    unknown = fresh(positive, result="unknown")
    second, receipt = recovery.append(
        recovered, command(unknown, revision=2, op="operation-3")
    )
    assert recovery.replay(second).gates == (unknown,)
    assert project(unknown)[0].state == "unknown"
    recurrence = fresh(unknown, result="unmet")
    invalid = command(recurrence, revision=3, op="operation-4")
    with pytest.raises(model.RecordError, match="reopen_requires_episode"):
        recovery.append(second, invalid)
    # Even an internally consistent receipt cannot legitimize an invalid
    # historical transition during a cold replay.
    _, digest = recovery._command(invalid, SCOPE)
    invalid_receipt = recovery._receipt(invalid, digest, 4, receipt.chain_digest)
    corrupted = replace(
        second, entries=second.entries + (recovery.Entry(invalid, invalid_receipt),)
    )
    with pytest.raises(model.RecordError, match="reopen_requires_episode"):
        recovery.replay(corrupted)
    binding = replace(recurrence.binding, episode="recurrence")
    recurrence = replace(
        recurrence,
        binding=binding,
        observation=replace(recurrence.observation, binding=binding),
    )
    reopened, _ = recovery.append(
        second, command(recurrence, revision=3, op="operation-4")
    )
    assert recovery.replay(reopened).gates == (recurrence,)
    assert recovery.replay(first).gates == (original,)
    assert recovery.replay(second).gates == (unknown,)


@pytest.mark.parametrize(
    "result,expiry", [("met", 101), ("unknown", 101), ("unmet", 100), ("unmet", None)]
)
def test_new_episode_requires_fresh_unmet(result, expiry):
    g = gate(result=result)
    g = replace(g, observation=replace(g.observation, expiry=expiry))
    with pytest.raises(model.RecordError, match="episode_requires_fresh_unmet"):
        recovery.append(recovery.Journal(SCOPE), command(g))


def test_impossible_gate_revision_suppresses_projection():
    g = replace(gate(categories=("owner",)), owner_handoff=True)
    impossible = recovery.Registry(SCOPE, 0, (g,), True)
    with pytest.raises(model.RecordError, match="impossible_gate_revision"):
        recovery.project(
            impossible, now=NOW, current_bindings=(g.binding,), expected_revision=0
        )


def test_dependency_change_requires_new_episode_and_snapshot():
    a, b = gate(), gate("b", categories=("owner",), prereqs=("a",))
    b = replace(b, owner_handoff=True)
    journal, _ = recovery.append(recovery.Journal(SCOPE), command(a, b))
    stripped = replace(fresh(b), prerequisites=())
    with pytest.raises(model.RecordError, match="episode_dependencies_changed"):
        recovery.append(journal, command(stripped, revision=1, op="operation-2"))
    new_binding = replace(stripped.binding, episode="new-b", task_revision=2)
    stripped = replace(
        stripped,
        binding=new_binding,
        observation=replace(stripped.observation, binding=new_binding),
    )
    with pytest.raises(model.RecordError, match="dependency_snapshot_changed"):
        recovery.append(journal, command(stripped, revision=1, op="operation-2"))
    assert project(*recovery.replay(journal).gates)[1].state == "waiting"


def test_unresolved_episode_rename_is_not_a_supersession():
    g = gate()
    original, _ = recovery.append(recovery.Journal(SCOPE), command(g))
    recurrence = fresh(g)
    binding = replace(g.binding, episode="new-episode")
    recurrence = replace(
        recurrence,
        binding=binding,
        observation=replace(recurrence.observation, binding=binding),
    )
    with pytest.raises(
        model.RecordError, match="episode_requires_recovery_or_supersession"
    ):
        recovery.append(original, command(recurrence, revision=1, op="operation-2"))
    changed = replace(binding, task_revision=2)
    superseded = replace(
        recurrence,
        binding=changed,
        observation=replace(recurrence.observation, binding=changed),
    )
    next_journal, _ = recovery.append(
        original, command(superseded, revision=1, op="operation-2")
    )
    assert recovery.replay(next_journal).gates == (superseded,)
    assert recovery.replay(original).gates == (g,)


@pytest.mark.parametrize("expiry", [None, 99])
def test_unqualified_positive_does_not_latch_recovery(expiry):
    g = gate()
    original, _ = recovery.append(recovery.Journal(SCOPE), command(g))
    stale = fresh(g, result="met", expiry=expiry)
    second, _ = recovery.append(original, command(stale, revision=1, op="operation-2"))
    assert project(stale)[0].observed_result == "unknown"
    unmet = fresh(stale, result="unmet", expiry=101)
    third, _ = recovery.append(second, command(unmet, revision=2, op="operation-3"))
    assert recovery.replay(third).gates == (unmet,)


def test_dependency_wait_preserves_observation_and_confirmed_cause():
    a = with_cause(gate(), cause="shared-cause")
    b = with_cause(gate("b", prereqs=("a",)), cause="shared-cause")
    view = project(a, b)[1]
    assert view.state == "waiting" and view.observed_result == "unmet"
    assert groups(a, b)[0].gates == ("a", "b")


def test_cross_source_delayed_positive_rejected_in_append_and_replay():
    g = gate()
    original, receipt = recovery.append(recovery.Journal(SCOPE), command(g))
    delayed = fresh(g, result="met", source="other-source", observed_at=98)
    invalid = command(delayed, revision=1, op="operation-2")
    with pytest.raises(model.RecordError, match="observation_order"):
        recovery.append(original, invalid)
    _, payload = recovery._command(invalid, SCOPE)
    invalid_receipt = recovery._receipt(invalid, payload, 2, receipt.chain_digest)
    corrupted = replace(
        original, entries=original.entries + (recovery.Entry(invalid, invalid_receipt),)
    )
    with pytest.raises(model.RecordError, match="observation_order"):
        recovery.replay(corrupted)
    tied = fresh(g, result="met", source="other-source")
    with pytest.raises(model.RecordError, match="simultaneous_source_conflict"):
        recovery.append(original, command(tied, revision=1, op="operation-2"))
    qualified = fresh(g, result="met", source="other-source", observed_at=100)
    newer, _ = recovery.append(
        original, command(qualified, revision=1, op="operation-2")
    )
    assert recovery.replay(newer).gates == (qualified,)
    assert recovery.replay(original).gates == (g,)


@pytest.mark.parametrize(
    "changes",
    [
        {"expiry": None},
        {"expiry": 100},
        {"observed_at": 98},
        {"gate_observation_digest": "0" * 64},
        {"source": "other-source"},
        {"source_event": "other-event"},
        {"source_revision": 2},
        {"evidence_digest": "0" * 64},
    ],
)
def test_stale_or_conflicting_cause_witness_does_not_group(changes):
    a, b = with_cause(gate()), with_cause(gate("b"), **changes)
    assert groups(a, b) == ()
    assert [v.observed_result for v in project(a, b)] == ["unmet", "unmet"]


def test_cause_witness_must_bind_current_observation_and_scope():
    a, b = with_cause(gate()), with_cause(gate("b"))
    # Gate source evidence may be refreshed without silently refreshing the
    # independently corroborating cause observation.
    fresh_b = fresh(b, observed_at=100, expiry=105)
    assert groups(a, fresh_b) == ()
    assert groups(a, with_cause(fresh_b))[0].gates == ("a", "b")
    with pytest.raises(model.RecordError, match="cause_binding"):
        groups(a, with_cause(b, binding=a.binding))
    with pytest.raises(model.RecordError, match="future_cause_observation"):
        groups(a, with_cause(b, observed_at=101))
    with pytest.raises(model.RecordError, match="scope"):
        groups(
            a,
            with_cause(b, binding=replace(b.binding, scope=model.Scope("other", "p"))),
        )


def test_causal_source_event_cannot_be_rebound_to_new_gate_observation():
    a = with_cause(gate())
    original, _ = recovery.append(recovery.Journal(SCOPE), command(a))
    newer = fresh(a, observed_at=100, expiry=105)
    # Keeping the historical witness is fine, but it no longer groups.
    second, _ = recovery.append(original, command(newer, revision=1, op="operation-2"))
    assert recovery.replay(second).gates == (newer,)
    # Silently replacing its associated observation at the same source
    # revision or reusing the event at a later revision is contradictory.
    rebinding = with_cause(newer)
    with pytest.raises(model.RecordError, match="source_revision_conflict"):
        recovery.append(original, command(rebinding, revision=1, op="operation-2"))
    rebinding = with_cause(newer, source_revision=2)
    with pytest.raises(model.RecordError, match="source_event_conflict"):
        recovery.append(original, command(rebinding, revision=1, op="operation-2"))
    corrected = with_cause(newer, source_revision=2, source_event="new-cause-event")
    accepted, _ = recovery.append(
        original, command(corrected, revision=1, op="operation-2")
    )
    assert recovery.replay(accepted).gates == (corrected,)
