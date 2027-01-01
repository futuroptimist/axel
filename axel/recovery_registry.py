"""Pure phase-one recovery registry prototype for invented local observations.

Input records are not authenticated by this module. A projection is advisory
only. There is no storage, network, execution, approval or dispatch interface.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, replace

from . import lifecycle_records as model

MAX_GATES = 256
MAX_EVENTS = 10_000
CATEGORIES = (
    "agent",
    "external",
    "policy",
    "owner",
    "unknown",
)
RESULTS = ("unmet", "met", "unknown")


@dataclass(frozen=True)
class Binding:
    scope: model.Scope
    gate: str
    episode: str
    task: str
    task_revision: int
    contract_digest: str
    artifact_digest: str
    environment: str
    predicate: str
    policy_digest: str
    dependency_digest: str


@dataclass(frozen=True)
class Observation:
    binding: Binding
    source: str
    source_revision: int
    evidence_digest: str
    observed_at: int
    source_at: int | None
    expiry: int | None
    result: str
    source_event: str
    owner_qualified: bool = False


@dataclass(frozen=True)
class CauseWitness:
    """A corroborating observation attached to one exact gate observation.

    Its source identity and digest are caller-provided, not authenticated here.
    """

    binding: Binding
    cause: str
    boundary: str
    gate_observation_digest: str
    source: str
    source_revision: int
    source_event: str
    evidence_digest: str
    observed_at: int
    expiry: int | None


@dataclass(frozen=True)
class Gate:
    binding: Binding
    revision: int
    observation: Observation
    categories: tuple[str, ...]
    actor: str
    next_condition: str
    prerequisites: tuple[str, ...] = ()
    owner_handoff: bool = False
    cause: str | None = None
    cause_witness: CauseWitness | None = None


@dataclass(frozen=True)
class Registry:
    scope: model.Scope
    revision: int
    gates: tuple[Gate, ...]
    coverage_complete: bool = False


@dataclass(frozen=True)
class GateView:
    gate: str
    episode: str
    revision: int
    state: str
    observed_result: str
    categories: tuple[str, ...]
    actor: str
    next_condition: str
    blocked_by: tuple[str, ...]
    owner_handoff: bool
    source: str
    source_revision: int
    observation_age: int
    current_coverage: bool
    freshness_verified: bool
    grants_authority: bool = False


def _id(value):
    model.require(type(value) is str, "identifier_type")
    model.identifier(value)


def _integer(value, *, minimum=0):
    model.require(type(value) is int and minimum <= value < 2**63, "integer")


def _binding(value, scope):
    model.require(type(value) is Binding, "binding_type")
    model.require(value.scope == scope, "scope")
    for part in (
        value.gate,
        value.episode,
        value.task,
        value.environment,
        value.predicate,
    ):
        _id(part)
    _integer(value.task_revision, minimum=1)
    for part in (
        value.contract_digest,
        value.artifact_digest,
        value.policy_digest,
        value.dependency_digest,
    ):
        model.require(type(part) is str, "digest_type")
        model.digest(part)


def _observation(value, binding, now):
    model.require(type(value) is Observation, "observation_type")
    model.require(value.binding == binding, "observation_binding")
    _id(value.source)
    _id(value.source_event)
    _integer(value.source_revision, minimum=1)
    model.require(type(value.evidence_digest) is str, "digest_type")
    model.digest(value.evidence_digest)
    _integer(value.observed_at)
    model.require(value.observed_at <= now, "future_observation")
    if value.source_at is not None:
        _integer(value.source_at)
        model.require(value.source_at <= value.observed_at, "source_time")
    if value.expiry is not None:
        _integer(value.expiry)
        model.require(
            value.source_at is None or value.expiry >= value.source_at,
            "expiry_before_event",
        )
    model.require(type(value.result) is str and value.result in RESULTS, "result")
    model.require(type(value.owner_qualified) is bool, "owner_qualified")


def _ids(values):
    model.require(type(values) is tuple and len(values) <= MAX_GATES, "ids")
    for value in values:
        _id(value)
    model.require(len(set(values)) == len(values), "duplicate_id")


def _gate(gate, scope, now):
    model.require(type(gate) is Gate, "gate_type")
    _binding(gate.binding, scope)
    _integer(gate.revision, minimum=1)
    _observation(gate.observation, gate.binding, now)
    _ids(gate.categories)
    model.require(
        bool(gate.categories) and all(c in CATEGORIES for c in gate.categories),
        "categories",
    )
    _id(gate.actor)
    _id(gate.next_condition)
    _ids(gate.prerequisites)
    model.require(type(gate.owner_handoff) is bool, "owner_handoff_type")
    model.require(
        not gate.owner_handoff or "owner" in gate.categories,
        "owner_handoff_category",
    )
    if gate.cause is not None:
        _id(gate.cause)
    witness = gate.cause_witness
    if witness is not None:
        model.require(type(witness) is CauseWitness, "cause_witness_type")
        _binding(witness.binding, scope)
        model.require(witness.binding == gate.binding, "cause_binding")
        model.require(witness.cause == gate.cause, "cause_identity")
        for part in (
            witness.cause,
            witness.boundary,
            witness.source,
            witness.source_event,
        ):
            _id(part)
        for part in (witness.gate_observation_digest, witness.evidence_digest):
            model.require(type(part) is str, "digest_type")
            model.digest(part)
        _integer(witness.source_revision, minimum=1)
        _integer(witness.observed_at)
        model.require(witness.observed_at <= now, "future_cause_observation")
        if witness.expiry is not None:
            _integer(witness.expiry)


def validate(registry, now):
    """Reject malformed, out-of-scope or cyclic input; do not repair it."""
    model.require(type(registry) is Registry, "registry_type")
    model.require(type(registry.scope) is model.Scope, "scope_type")
    _integer(registry.revision)
    _integer(now)
    model.require(type(registry.coverage_complete) is bool, "coverage")
    model.require(
        type(registry.gates) is tuple and len(registry.gates) <= MAX_GATES,
        "gate_limit",
    )
    by_id = {}
    for gate in registry.gates:
        _gate(gate, registry.scope, now)
        model.require(gate.revision <= registry.revision, "impossible_gate_revision")
        key = gate.binding.gate
        model.require(key not in by_id, "duplicate_gate")
        by_id[key] = gate
    for gate in registry.gates:
        model.require(
            all(p in by_id for p in gate.prerequisites), "missing_prerequisite"
        )
    # Iterative topological deletion; never erase relationships to hide a cycle.
    remaining = set(by_id)
    completed = set()
    while remaining:
        ready = {key for key in remaining if set(by_id[key].prerequisites) <= completed}
        model.require(bool(ready), "dependency_cycle")
        completed.update(ready)
        remaining.difference_update(ready)
    return by_id


def _effective_result(observation, now):
    if observation.expiry is None or now >= observation.expiry:
        return "unknown"
    return observation.result


def project(registry, *, now, current_bindings, expected_revision):
    """Return an advisory scoped view; no authorization implicit in readiness.

    Current bindings are independently observed caller inputs. Missing or
    mismatched bindings, incomplete registry coverage, and stale evidence
    suppress any owner-ready handoff.
    """
    by_id = validate(registry, now)
    _integer(expected_revision)
    model.require(type(current_bindings) is tuple, "bindings_type")
    model.require(len(current_bindings) <= MAX_GATES, "binding_limit")
    bindings = {}
    for binding in current_bindings:
        _binding(binding, registry.scope)
        model.require(binding.gate not in bindings, "duplicate_binding")
        bindings[binding.gate] = binding
    coherent = (
        registry.coverage_complete
        and registry.revision == expected_revision
        and set(bindings) == set(by_id)
    )
    results = {
        key: (
            _effective_result(gate.observation, now)
            if coherent and bindings.get(key) == gate.binding
            else "unknown"
        )
        for key, gate in by_id.items()
    }
    # A prerequisite can be met locally yet still depend on an unmet gate.
    accepted = set()
    remaining = set(by_id)
    while remaining:
        ready = {
            key for key in remaining if not (set(by_id[key].prerequisites) & remaining)
        }
        for key in ready:
            if results[key] == "met" and set(by_id[key].prerequisites) <= accepted:
                accepted.add(key)
        remaining.difference_update(ready)
    views = []
    for key, gate in sorted(by_id.items()):
        blocked = tuple(p for p in gate.prerequisites if p not in accepted)
        state = results[key]
        if blocked and state != "unknown":
            state = "waiting"
        categories = (
            tuple(sorted(set(gate.categories) | {"unknown"}))
            if state == "unknown"
            else gate.categories
        )
        owner_handoff = (
            state == "unmet"
            and gate.owner_handoff
            and gate.observation.owner_qualified
            and not blocked
            and not set(categories) & {"policy", "external", "unknown"}
        )
        views.append(
            GateView(
                key,
                gate.binding.episode,
                gate.revision,
                state,
                results[key],
                categories,
                (
                    "revalidator"
                    if state == "unknown"
                    else ("dependency" if blocked else gate.actor)
                ),
                (
                    "revalidate"
                    if state == "unknown"
                    else ("await-prerequisites" if blocked else gate.next_condition)
                ),
                blocked,
                owner_handoff,
                gate.observation.source,
                gate.observation.source_revision,
                now - gate.observation.observed_at,
                coherent and bindings.get(key) == gate.binding,
                coherent
                and bindings.get(key) == gate.binding
                and gate.observation.expiry is not None
                and now < gate.observation.expiry,
            )
        )
    return tuple(views)


@dataclass(frozen=True)
class Append:
    scope: model.Scope
    operation: str
    actor: str
    expected_revision: int
    expected_gates: tuple[tuple[str, int], ...]
    changes: tuple[Gate, ...]
    observed_at: int
    coverage_complete: bool
    reason: str
    schema_version: int = 1


@dataclass(frozen=True)
class Receipt:
    scope: model.Scope
    operation: str
    payload_digest: str
    registry_revision: int
    chain_digest: str


@dataclass(frozen=True)
class Entry:
    command: Append
    receipt: Receipt


@dataclass(frozen=True)
class Journal:
    """A synthetic immutable value, not an authenticated or durable store."""

    scope: model.Scope
    entries: tuple[Entry, ...] = ()


def _hash(value):
    return hashlib.sha256(model.canonical(value)).hexdigest()


def _command(command, scope):
    model.require(type(command) is Append, "append_type")
    model.require(command.scope == scope, "scope")
    model.require(
        type(command.schema_version) is int and command.schema_version == 1,
        "schema_version",
    )
    for part in (command.operation, command.actor, command.reason):
        _id(part)
    _integer(command.expected_revision)
    _integer(command.observed_at)
    model.require(type(command.coverage_complete) is bool, "coverage")
    model.require(
        type(command.changes) is tuple and 0 < len(command.changes) <= 32,
        "change_limit",
    )
    model.require(
        type(command.expected_gates) is tuple
        and len(command.expected_gates) == len(command.changes),
        "expected_gates",
    )
    expected = {}
    for pair in command.expected_gates:
        model.require(type(pair) is tuple and len(pair) == 2, "expected_pair")
        key, rev = pair
        _id(key)
        _integer(rev)
        model.require(key not in expected, "duplicate_expected")
        expected[key] = rev
    touched = set()
    for gate in command.changes:
        _gate(gate, scope, command.observed_at)
        key = gate.binding.gate
        model.require(key not in touched, "duplicate_change")
        touched.add(key)
    model.require(touched == set(expected), "expected_keys")
    return expected, _hash(asdict(command))


def _record_source(source_key, witness, observations, source_events):
    """Keep separate gate and cause provenance high-water marks."""
    last = observations.get(source_key)
    if last is not None:
        model.require(
            witness.source_revision > last.source_revision or witness == last,
            "source_revision_conflict",
        )
        model.require(witness.observed_at >= last.observed_at, "observation_order")
    event_key = (*source_key, witness.source_event)
    remembered = source_events.get(event_key)
    model.require(remembered is None or remembered == witness, "source_event_conflict")
    source_events[event_key] = witness
    observations[source_key] = witness


def _apply(registry, command, episodes, observations, source_events, positive_episodes):
    expected, payload = _command(command, registry.scope)
    model.require(command.expected_revision == registry.revision, "registry_conflict")
    by_id = validate(registry, command.observed_at)
    for gate in command.changes:
        key, episode = gate.binding.gate, gate.binding.episode
        prior = by_id.get(key)
        old_revision = prior.revision if prior is not None else 0
        model.require(
            expected[key] == old_revision and gate.revision == old_revision + 1,
            "gate_conflict",
        )
        if prior is None or prior.binding.episode != episode:
            model.require((key, episode) not in episodes, "episode_reuse")
            model.require(
                _effective_result(gate.observation, command.observed_at) == "unmet",
                "episode_requires_fresh_unmet",
            )
            if prior is not None:
                prior_key = (key, prior.binding.episode)
                model.require(
                    prior_key in positive_episodes
                    or replace(gate.binding, episode=prior.binding.episode)
                    != prior.binding,
                    "episode_requires_recovery_or_supersession",
                )
            if prior is not None and set(prior.prerequisites) != set(
                gate.prerequisites
            ):
                model.require(
                    prior.binding.dependency_digest != gate.binding.dependency_digest,
                    "dependency_snapshot_changed",
                )
            episodes.add((key, episode))
        else:
            model.require(prior.binding == gate.binding, "episode_binding_changed")
            model.require(
                set(prior.prerequisites) == set(gate.prerequisites),
                "episode_dependencies_changed",
            )
            model.require(
                not (
                    (key, episode) in positive_episodes
                    and gate.observation.result == "unmet"
                ),
                "reopen_requires_episode",
            )
        observation = gate.observation
        if prior is not None:
            previous = prior.observation
            model.require(
                observation.observed_at >= previous.observed_at, "observation_order"
            )
            model.require(
                observation.observed_at != previous.observed_at
                or observation.source == previous.source
                or observation.result == previous.result,
                "simultaneous_source_conflict",
            )
        # A historically fresh positive witness latches recovery at its own
        # verified observation time; stale/missing evidence never retires it.
        # Current projection still independently rechecks freshness and binding.
        if _effective_result(observation, observation.observed_at) == "met":
            positive_episodes.add((key, episode))
        _record_source(
            (key, "gate", observation.source), observation, observations, source_events
        )
        if gate.cause_witness is not None:
            witness = gate.cause_witness
            _record_source(
                (key, "cause", witness.source), witness, observations, source_events
            )
        by_id[key] = gate
    updated = Registry(
        registry.scope,
        registry.revision + 1,
        tuple(by_id[key] for key in sorted(by_id)),
        command.coverage_complete,
    )
    validate(updated, command.observed_at)
    return updated, payload


def _receipt(command, payload, revision, previous):
    chain = _hash((previous, payload, revision))
    return Receipt(command.scope, command.operation, payload, revision, chain)


def _replay(journal):
    model.require(type(journal) is Journal, "journal_type")
    model.require(type(journal.scope) is model.Scope, "scope_type")
    model.require(
        type(journal.entries) is tuple and len(journal.entries) <= MAX_EVENTS,
        "journal_limit",
    )
    registry = Registry(journal.scope, 0, ())
    receipts = {}
    episodes = set()
    observations = {}
    source_events = {}
    positive_episodes = set()
    previous = "0" * 64
    last_time = 0
    for entry in journal.entries:
        model.require(type(entry) is Entry, "entry_type")
        model.require(type(entry.command) is Append, "append_type")
        command = entry.command
        _integer(command.observed_at)
        model.require(command.observed_at >= last_time, "event_order")
        registry, payload = _apply(
            registry, command, episodes, observations, source_events, positive_episodes
        )
        model.require(command.operation not in receipts, "duplicate_operation")
        receipt = _receipt(command, payload, registry.revision, previous)
        model.require(type(entry.receipt) is Receipt, "receipt_integrity")
        _integer(entry.receipt.registry_revision, minimum=1)
        model.require(entry.receipt == receipt, "receipt_integrity")
        receipts[command.operation] = receipt
        previous = receipt.chain_digest
        last_time = command.observed_at
    return (
        registry,
        receipts,
        episodes,
        observations,
        source_events,
        positive_episodes,
        previous,
        last_time,
    )


def replay(journal):
    """Verify the complete synthetic journal before exposing its projection."""
    return _replay(journal)[0]


def lookup(journal, *, scope, operation):
    """Reconcile a lost caller response using the original operation key."""
    model.require(type(journal) is Journal and journal.scope == scope, "scope")
    _id(operation)
    return _replay(journal)[1].get(operation)


def append(journal, command):
    """Pure CAS: return a new value and exact receipt, or leave input unchanged.

    This is not a concurrent persistence interface. A real adapter must enforce
    atomic compare-and-swap and authenticate scope/actor at its write boundary.
    """
    (
        registry,
        receipts,
        episodes,
        observations,
        source_events,
        positive_episodes,
        previous,
        last_time,
    ) = _replay(journal)
    _, payload = _command(command, registry.scope)
    prior = receipts.get(command.operation)
    if prior is not None:
        model.require(prior.payload_digest == payload, "operation_conflict")
        return journal, prior
    model.require(len(journal.entries) < MAX_EVENTS, "journal_limit")
    model.require(command.observed_at >= last_time, "event_order")
    updated, _ = _apply(
        registry, command, episodes, observations, source_events, positive_episodes
    )
    receipt = _receipt(command, payload, updated.revision, previous)
    return Journal(journal.scope, journal.entries + (Entry(command, receipt),)), receipt


@dataclass(frozen=True)
class CauseGroup:
    cause: str
    actor: str
    gates: tuple[str, ...]
    evidence_digest: str


def observation_digest(observation):
    """Canonical fingerprint for an already validated synthetic observation."""
    return _hash(asdict(observation))


def _cause_current(gate, now):
    witness = gate.cause_witness
    return (
        witness is not None
        and witness.gate_observation_digest == observation_digest(gate.observation)
        and witness.observed_at >= gate.observation.observed_at
        and witness.expiry is not None
        and now < witness.expiry
    )


def confirmed_groups(registry, *, now, current_bindings, expected_revision):
    """Advisory grouping only; independently qualified exit gates remain intact.

    A matching causal label is insufficient. All fresh unmet witnesses must
    also carry a fresh cause witness bound to their exact gate observation,
    agreeing on causal source/event/revision, boundary, environment, policy,
    evidence, freshness window and recovery actor.
    Authentication and actual corroboration remain adapter responsibilities.
    A hypothesis or a conflicting witness disables grouping that cause.
    """
    views = project(
        registry,
        now=now,
        current_bindings=current_bindings,
        expected_revision=expected_revision,
    )
    states = {v.gate: v.observed_result for v in views}
    groups = {}
    for gate in registry.gates:
        if gate.cause is not None:
            groups.setdefault(gate.cause, []).append(gate)
    result = []
    for cause, gates in sorted(groups.items()):
        if len(gates) < 2 or not all(
            _cause_current(gate, now) and states[gate.binding.gate] == "unmet"
            for gate in gates
        ):
            continue
        keys = {
            (
                g.cause_witness.boundary,
                g.cause_witness.evidence_digest,
                g.cause_witness.source,
                g.cause_witness.source_event,
                g.cause_witness.source_revision,
                g.cause_witness.observed_at,
                g.cause_witness.expiry,
                g.binding.environment,
                g.binding.policy_digest,
                g.actor,
            )
            for g in gates
        }
        if len(keys) != 1:
            continue
        first = gates[0]
        result.append(
            CauseGroup(
                cause,
                first.actor,
                tuple(sorted(g.binding.gate for g in gates)),
                first.cause_witness.evidence_digest,
            )
        )
    return tuple(result)
