"""Inert baseline onboarding prototype for synthetic, offline observations.

A baseline is not an episode or a journal event. Caller-provided receipt
identifiers and digests are not authenticated by this module. No I/O, clock,
storage, dispatch, owner handoff or recovery credit is implemented.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

from . import lifecycle_records as model
from .recovery_registry import CATEGORIES, MAX_EVENTS, MAX_GATES, RESULTS


@dataclass(frozen=True)
class BaselineBinding:
    scope: model.Scope
    gate: str
    task: str
    task_revision: int
    contract_digest: str
    artifact_digest: str
    environment: str
    predicate: str
    policy_digest: str
    dependency_digest: str


@dataclass(frozen=True)
class SelectedGate:
    gate: str
    source: str
    prerequisites: tuple[str, ...] = ()


@dataclass(frozen=True)
class ReadStamp:
    scope: model.Scope
    source: str
    revision: int
    cursor: str
    audience_digest: str
    observed_at: int
    receipt: str | None
    audience_verified: bool
    read_supported: bool


@dataclass(frozen=True)
class BaselineObservation:
    binding: BaselineBinding
    source: str
    source_revision: int
    source_cursor: str
    source_event: str
    evidence_ref: str
    evidence_digest: str
    receipt: str | None
    observed_at: int
    source_at: int | None
    expiry: int | None
    result: str
    categories: tuple[str, ...]
    actor: str
    next_condition: str
    owner_action_ref: str | None = None


@dataclass(frozen=True)
class SourceRead:
    before: ReadStamp
    after: ReadStamp
    observations: tuple[BaselineObservation, ...]


@dataclass(frozen=True)
class Unavailable:
    gate: str
    reason: str


@dataclass(frozen=True)
class BaselineRef:
    record: str
    revision: int
    digest: str


@dataclass(frozen=True)
class Baseline:
    scope: model.Scope
    series: str
    record: str
    revision: int
    previous: BaselineRef | None
    captured_at: int
    selected: tuple[SelectedGate, ...]
    sources: tuple[SourceRead, ...]
    unavailable: tuple[Unavailable, ...] = ()
    schema_version: int = 1


@dataclass(frozen=True)
class CurrentGate:
    binding: BaselineBinding
    owner_action_ref: str | None
    observed_at: int
    receipt: str | None


@dataclass(frozen=True)
class BaselineView:
    gate: str
    baseline: BaselineRef
    historical_result: str | None
    historical_baseline: BaselineRef | None
    historical_capture_consistent: bool
    observed_result: str | None
    current_result: str
    observation_age: int | None
    source: str
    source_revision: int | None
    categories: tuple[str, ...]
    actor: str
    next_condition: str
    blocked_by: tuple[str, ...]
    coverage_complete: bool
    issues: tuple[str, ...]

    @property
    def owner_handoff(self):
        return False

    @property
    def grants_authority(self):
        return False

    @property
    def recovery_credit(self):
        return False


def _id(value):
    model.require(type(value) is str, "identifier_type")
    model.identifier(value)


def _optional_id(value):
    if value is not None:
        _id(value)


def _number(value, minimum=0):
    model.require(type(value) is int and minimum <= value < 2**63, "integer")


def _digest(value):
    model.require(type(value) is str, "digest_type")
    model.digest(value)


def _tuple(values):
    model.require(type(values) is tuple and len(values) <= MAX_GATES, "limit")


def _binding(binding, scope):
    model.require(type(binding) is BaselineBinding, "baseline_binding_type")
    model.require(binding.scope == scope, "binding_scope")
    for field in (binding.gate, binding.task, binding.environment, binding.predicate):
        _id(field)
    _number(binding.task_revision, 1)
    for digest in (
        binding.contract_digest,
        binding.artifact_digest,
        binding.policy_digest,
        binding.dependency_digest,
    ):
        _digest(digest)


def _stamp(stamp, scope, now):
    model.require(type(stamp) is ReadStamp, "read_stamp_type")
    model.require(stamp.scope == scope, "source_scope")
    _id(stamp.source)
    _id(stamp.cursor)
    _number(stamp.revision, 1)
    _number(stamp.observed_at)
    model.require(stamp.observed_at <= now, "future_read")
    _digest(stamp.audience_digest)
    _optional_id(stamp.receipt)
    model.require(
        type(stamp.audience_verified) is bool and type(stamp.read_supported) is bool,
        "read_boundary",
    )


def _stamp_key(stamp):
    return (stamp.source, stamp.revision, stamp.cursor, stamp.audience_digest)


def _stamp_qualified(stamp):
    return (
        stamp.audience_verified and stamp.read_supported and stamp.receipt is not None
    )


def _observation(row, scope, now):
    model.require(type(row) is BaselineObservation, "observation_type")
    _binding(row.binding, scope)
    for value in (
        row.source,
        row.source_cursor,
        row.source_event,
        row.evidence_ref,
        row.actor,
        row.next_condition,
    ):
        _id(value)
    _number(row.source_revision, 1)
    _digest(row.evidence_digest)
    _optional_id(row.receipt)
    _optional_id(row.owner_action_ref)
    _number(row.observed_at)
    model.require(row.observed_at <= now, "future_observation")
    if row.source_at is not None:
        _number(row.source_at)
        model.require(row.source_at <= row.observed_at, "source_time")
    if row.expiry is not None:
        _number(row.expiry)
        model.require(
            row.source_at is None or row.expiry >= row.source_at, "expiry_before_event"
        )
    model.require(type(row.result) is str and row.result in RESULTS, "result")
    _tuple(row.categories)
    model.require(
        bool(row.categories)
        and all(type(c) is str and c in CATEGORIES for c in row.categories)
        and len(set(row.categories)) == len(row.categories),
        "categories",
    )


def _manifest(selected):
    _tuple(selected)
    model.require(bool(selected), "empty_selection")
    entries = {}
    for item in selected:
        model.require(type(item) is SelectedGate, "selection_type")
        _id(item.gate)
        _id(item.source)
        _tuple(item.prerequisites)
        for prerequisite in item.prerequisites:
            _id(prerequisite)
        model.require(
            len(set(item.prerequisites)) == len(item.prerequisites),
            "duplicate_dependency",
        )
        model.require(item.gate not in entries, "duplicate_gate")
        entries[item.gate] = item
    remaining = set(entries)
    done = set()
    while remaining:
        model.require(
            all(set(entries[key].prerequisites) <= set(entries) for key in remaining),
            "missing_prerequisite",
        )
        ready = {key for key in remaining if set(entries[key].prerequisites) <= done}
        model.require(bool(ready), "dependency_cycle")
        remaining -= ready
        done |= ready
    return entries


def _snapshot(baseline):
    model.require(type(baseline) is Baseline, "baseline_type")
    model.require(type(baseline.scope) is model.Scope, "scope_type")
    _id(baseline.series)
    _id(baseline.record)
    _number(baseline.revision, 1)
    _number(baseline.captured_at)
    model.require(
        type(baseline.schema_version) is int and baseline.schema_version == 1,
        "schema_version",
    )
    if baseline.revision == 1:
        model.require(baseline.previous is None, "initial_previous")
    else:
        model.require(type(baseline.previous) is BaselineRef, "previous_type")
        _id(baseline.previous.record)
        _number(baseline.previous.revision, 1)
        _digest(baseline.previous.digest)
        model.require(
            baseline.previous.record != baseline.record
            and baseline.previous.revision == baseline.revision - 1,
            "previous_identity",
        )
    selected = _manifest(baseline.selected)
    _tuple(baseline.sources)
    _tuple(baseline.unavailable)
    rows, reads, unavailable = {}, {}, {}
    for read in baseline.sources:
        model.require(type(read) is SourceRead, "source_read_type")
        _stamp(read.before, baseline.scope, baseline.captured_at)
        _stamp(read.after, baseline.scope, baseline.captured_at)
        key = read.before.source
        model.require(key not in reads and key == read.after.source, "source_identity")
        model.require(
            read.before.observed_at <= read.after.observed_at
            and read.before.revision <= read.after.revision,
            "read_order",
        )
        reads[key] = read
        _tuple(read.observations)
        model.require(bool(read.observations), "empty_source_read")
        for row in read.observations:
            _observation(row, baseline.scope, baseline.captured_at)
            gate = row.binding.gate
            model.require(
                gate in selected and gate not in rows,
                "unexpected_or_duplicate_observation",
            )
            model.require(selected[gate].source == row.source == key, "selected_source")
            model.require(
                read.before.observed_at <= row.observed_at <= read.after.observed_at,
                "observation_outside_read",
            )
            rows[gate] = row
    for missing in baseline.unavailable:
        model.require(type(missing) is Unavailable, "unavailable_type")
        _id(missing.gate)
        _id(missing.reason)
        model.require(
            missing.gate in selected
            and missing.gate not in rows
            and missing.gate not in unavailable,
            "unavailable_overlap",
        )
        unavailable[missing.gate] = missing
    model.require(set(rows) | set(unavailable) == set(selected), "coverage_manifest")
    return selected, rows, reads, unavailable


def _observed_after(row, old):
    model.require(row.observed_at >= old.observed_at, "observation_regressed")
    model.require(
        row.source_revision >= old.source_revision, "source_revision_regressed"
    )
    model.require(
        row.source_at is None
        or old.source_at is None
        or row.source_at >= old.source_at,
        "source_time_regressed",
    )
    if row.source_revision == old.source_revision:
        model.require(
            row.source_event == old.source_event
            and _event_fact(row) == _event_fact(old),
            "source_revision_conflict",
        )


def _event_fact(row):
    return (
        row.binding,
        row.result,
        row.source_cursor,
        row.evidence_ref,
        row.evidence_digest,
        row.source_at,
        row.expiry,
        row.categories,
        row.actor,
        row.next_condition,
        row.owner_action_ref,
    )


def reference(baseline):
    """Digest of validated local bytes, never a provider receipt or authority."""
    _snapshot(baseline)
    raw = json.dumps(
        asdict(baseline), sort_keys=True, ensure_ascii=True, separators=(",", ":")
    ).encode("ascii")
    return BaselineRef(
        baseline.record, baseline.revision, hashlib.sha256(raw).hexdigest()
    )


def _bind_receipts(rows, reads, facts):
    # A provider read may cover several selected gates. Bind the complete
    # observed group, not an arbitrary single row, to its scoped receipt ID.
    groups = {}
    for row in rows.values():
        if row.receipt is not None:
            key = (row.source, "observation", row.receipt)
            groups.setdefault(key, []).append(row)
    visible = {
        key: tuple(sorted(group, key=lambda row: row.binding.gate))
        for key, group in groups.items()
    }
    for read in reads.values():
        for stamp in (read.before, read.after):
            if stamp.receipt is None:
                continue
            key = (stamp.source, "stamp", stamp.receipt)
            model.require(
                key not in visible or visible[key] == stamp, "receipt_rebound"
            )
            visible[key] = stamp
    for key, fact in visible.items():
        model.require(key not in facts or facts[key] == fact, "receipt_rebound")
        facts[key] = fact


def validate_successor(baseline, previous):
    """Validate one immutable baseline link; do not write a journal."""
    _, rows, reads, _ = _snapshot(baseline)
    if previous is None:
        model.require(baseline.revision == 1, "initial_revision")
        _bind_receipts(rows, reads, {})
        return
    _, prior_rows, prior_reads, _ = _snapshot(previous)
    model.require(
        baseline.scope == previous.scope
        and baseline.series == previous.series
        and baseline.selected == previous.selected
        and baseline.previous == reference(previous)
        and baseline.captured_at >= previous.captured_at,
        "successor_binding",
    )
    for source in reads.keys() & prior_reads.keys():
        model.require(
            reads[source].before.revision >= prior_reads[source].after.revision,
            "source_revision_regressed",
        )
    for gate in rows.keys() & prior_rows.keys():
        row, old = rows[gate], prior_rows[gate]
        _observed_after(row, old)
        if row.source_event == old.source_event:
            model.require(
                row.source_revision == old.source_revision
                and _event_fact(row) == _event_fact(old),
                "source_event_rebound",
            )
    facts = {}
    _bind_receipts(prior_rows, prior_reads, facts)
    _bind_receipts(rows, reads, facts)


def validate_history(history):
    """Check a complete selected series without mutating or persisting it."""
    model.require(
        type(history) is tuple and 0 < len(history) <= MAX_EVENTS, "history_limit"
    )
    seen, latest_sources, latest_rows, event_facts = set(), {}, {}, {}
    latest_times, receipt_facts = {}, {}
    previous = None
    for baseline in history:
        validate_successor(baseline, previous)
        model.require(baseline.record not in seen, "record_reused")
        seen.add(baseline.record)
        _, rows, reads, _ = _snapshot(baseline)
        for source, read in reads.items():
            model.require(
                read.before.revision >= latest_sources.get(source, 0),
                "source_revision_regressed",
            )
            latest_sources[source] = read.after.revision
        for gate, row in rows.items():
            if gate in latest_rows:
                _observed_after(row, latest_rows[gate])
            latest_rows[gate] = row
            if row.source_at is not None:
                model.require(
                    row.source_at >= latest_times.get(gate, 0), "source_time_regressed"
                )
                latest_times[gate] = row.source_at
            key = (gate, row.source, row.source_event)
            fact = (row.source_revision, _event_fact(row))
            model.require(
                key not in event_facts or event_facts[key] == fact,
                "source_event_rebound",
            )
            event_facts[key] = fact
        _bind_receipts(rows, reads, receipt_facts)
        previous = baseline


def _capture_consistent(row, read, captured_at):
    # Local acquisition consistency, not authentication or past current readiness.
    return (
        _stamp_qualified(read.before)
        and _stamp_qualified(read.after)
        and _stamp_key(read.before) == _stamp_key(read.after)
        and read.before.receipt != read.after.receipt
        and row.source_revision == read.before.revision
        and row.source_cursor == read.before.cursor
        and row.receipt is not None
        and row.source_at is not None
        and row.expiry is not None
        and captured_at < row.expiry
    )


def _historical_rows(history):
    latest, consistent = {}, {}
    for item in history:
        ref = reference(item)
        for read in item.sources:
            for row in read.observations:
                key = row.binding.gate
                fact = (row, ref, _capture_consistent(row, read, item.captured_at))
                latest[key] = fact
                if fact[2]:
                    consistent[key] = fact
    # Keep the latest capture-consistent observation rather than displacing
    # it with unavailable or acquisition-drifted inputs. An initial raw row
    # without a consistent capture remains explicitly unqualified history.
    return {**latest, **consistent}


def project(baseline, *, now, current_gates, current_sources, history=None):
    """Offline read-only projection of supplied receipts; no provider is called.

    Historical observations survive drift; partial coverage suppresses all
    current results. The later authoritative adapter must authenticate receipts.
    """
    if history is None:
        history = (baseline,)
    validate_history(history)
    model.require(history[-1] == baseline, "history_tip")
    historical = _historical_rows(history)
    historical_stamps = {
        (stamp.source, stamp.receipt)
        for item in history
        for read in item.sources
        for stamp in (read.before, read.after)
    }
    historical_observations = {
        row.receipt
        for item in history
        for read in item.sources
        for row in read.observations
    }
    selected, rows, reads, unavailable = _snapshot(baseline)
    _number(now)
    model.require(now >= baseline.captured_at, "evaluation_before_capture")
    _tuple(current_gates)
    _tuple(current_sources)
    gates, stamps = {}, {}
    for item in current_gates:
        model.require(type(item) is CurrentGate, "current_gate_type")
        _binding(item.binding, baseline.scope)
        _optional_id(item.owner_action_ref)
        _optional_id(item.receipt)
        _number(item.observed_at)
        model.require(item.observed_at <= now, "future_binding_read")
        key = item.binding.gate
        model.require(
            key in selected and key not in gates, "unexpected_or_duplicate_current_gate"
        )
        gates[key] = item
    for stamp in current_sources:
        _stamp(stamp, baseline.scope, now)
        model.require(
            stamp.source in reads and stamp.source not in stamps,
            "unexpected_or_duplicate_current_source",
        )
        stamps[stamp.source] = stamp
    # The current per-gate binding receipt is intentionally not a batch
    # receipt: there is no typed provider batch binding in this prototype.
    binding_receipt_counts = {}
    for current in gates.values():
        binding_receipt_counts[current.receipt] = (
            binding_receipt_counts.get(current.receipt, 0) + 1
        )
    other_receipts = (
        historical_observations
        | {receipt for _, receipt in historical_stamps}
        | {stamp.receipt for stamp in stamps.values()}
    )
    issues = {}
    for key, item in selected.items():
        local = []
        row, current = rows.get(key), gates.get(key)
        if key in unavailable:
            local.append("unavailable")
        else:
            read, stamp = reads[item.source], stamps.get(item.source)
            if not (
                _stamp_qualified(read.before)
                and _stamp_qualified(read.after)
                and _stamp_key(read.before) == _stamp_key(read.after)
                and row.source_revision == read.before.revision
                and row.source_cursor == read.before.cursor
                and row.receipt is not None
                and stamp is not None
                and _stamp_qualified(stamp)
                and _stamp_key(stamp) == _stamp_key(read.after)
                and read.before.receipt != read.after.receipt
                and (stamp.source, stamp.receipt) not in historical_stamps
                and stamp.observed_at >= baseline.captured_at
            ):
                local.append("source_or_audience_unverified")
            if not (
                current is not None
                and current.binding == row.binding
                and current.receipt is not None
                and current.receipt not in other_receipts
                and binding_receipt_counts[current.receipt] == 1
                and current.observed_at >= baseline.captured_at
            ):
                local.append("binding_unverified")
            if current is not None and current.owner_action_ref != row.owner_action_ref:
                local.append("owner_action_conflict")
        issues[key] = tuple(local)
    coherent = not any(issues.values())
    results = {}
    for key in selected:
        row = rows.get(key)
        fresh = (
            row is not None
            and row.source_at is not None
            and row.expiry is not None
            and now < row.expiry
        )
        results[key] = row.result if coherent and fresh else "unknown"
    accepted = set()
    remaining = set(selected)
    while remaining:
        ready = {
            key
            for key in remaining
            if not (set(selected[key].prerequisites) & remaining)
        }
        for key in ready:
            if results[key] == "met" and set(selected[key].prerequisites) <= accepted:
                accepted.add(key)
        remaining -= ready
    views = []
    baseline_ref = reference(baseline)
    for key, item in sorted(selected.items()):
        row = rows.get(key)
        historical_row, historical_ref, historical_consistent = historical.get(
            key, (None, None, False)
        )
        blocked = tuple(p for p in item.prerequisites if p not in accepted)
        current = results[key]
        categories = row.categories if row is not None else ()
        reasons = issues[key]
        if not coherent:
            reasons += ("partial_selection",)
        if current == "unknown":
            categories = tuple(sorted(set(categories) | {"unknown"}))
            if coherent:
                reasons += ("unknown_or_expired",)
        views.append(
            BaselineView(
                key,
                baseline_ref,
                historical_row.result if historical_row is not None else None,
                historical_ref,
                historical_consistent,
                row.result if row is not None else None,
                current,
                (
                    now - historical_row.observed_at
                    if historical_row is not None
                    else None
                ),
                item.source,
                historical_row.source_revision if historical_row is not None else None,
                categories,
                (
                    "revalidator"
                    if current == "unknown"
                    else "dependency" if blocked else row.actor
                ),
                (
                    "revalidate"
                    if current == "unknown"
                    else "await-prerequisites" if blocked else row.next_condition
                ),
                blocked,
                coherent,
                reasons,
            )
        )
    return tuple(views)
