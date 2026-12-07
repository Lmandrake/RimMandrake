#!/usr/bin/env python3
"""decider_contracts.py — versioned identities and contracts for the one decider.

Implements slice 1 of design/specs/2026-12-07-one-decider/design.md (§3, §4.1–§4.3, §5, §6.1, §6.2, §6.4).
Boundary page: design/specs/2026-12-07-one-decider/boundary.md.
Selftest: src/RimMandrake/rimflow/selftest_decider_contracts.py.

Pure deterministic data contracts and cross-contract validation guards:
- Every top-level contract record carries `schema_version` (currently 1).
- Missing or blank required fields, unknown stray dict keys, mismatched generations, stale check/contract/source
  revisions, unverified artifacts, unanswered filing refusals on pass verdicts, and tampered grants raise
  `ContractRejection` with a machine-readable `code`, offending `field`, repair `message`, and `prevented_effect`.
- Optional or unavailable readings are represented explicitly with `OptionalReading` (`measured`, `unknown`,
  `unmeasured`, `could_not_look`). Unknown readings round-trip with `value=None` and refuse coercion to 0/False/"".
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import json
from typing import Any, Optional, Tuple

SCHEMA_VERSION = 1
SUPPORTED_SCHEMA_VERSIONS = (1,)

LIFECYCLE_NORMAL_STATES = (
    "offered",
    "prepared",
    "start_authorized",
    "running",
    "result_held",
    "landing_or_handoff",
    "done",
)
LIFECYCLE_EXTRA_STATES = ("waiting", "execution_unknown", "cancelled")
LIFECYCLE_STATES = LIFECYCLE_NORMAL_STATES + LIFECYCLE_EXTRA_STATES
TERMINAL_STATES = ("done", "cancelled")
NONTERMINAL_STATES = tuple(s for s in LIFECYCLE_STATES if s not in TERMINAL_STATES)

VERIFICATION_LEVELS = (1, 2, 3, 4, 5)
REACHES = ("clone", "main", "outside")
WORK_ROUTES = ("tweak", "fast_add", "ticket", "full_pipeline")
KNOWN_JOB_KINDS = (
    "code_fix_failing_test",
    "new_code_build",
    "mod_content_build",
    "art_making",
    "system_design",
    "game_design_text",
    "system_debugging",
    "data_analysis",
    "fresh_code_read",
    "gate_verdict",
    "visual_inspection",
    "audio_inspection",
    "live_game_driving",
    "first_read",
    "unknown",
)
READING_STATUSES = ("measured", "unknown", "unmeasured", "could_not_look")
RESULT_VERDICTS = (
    "pass",
    "fail",
    "could_not_look",
    "pending_reader",
    "pending_human",
    "no_start",
    "system_failure",
    "cancelled",
    "execution_unknown",
)
CAUSE_CLASSES = (
    "none",
    "work_failure",
    "check_contract_fault",
    "form_fault",
    "system_failure",
    "account_stop",
    "control_hold",
    "route_down",
    "execution_unknown",
    "cancelled",
)


class ContractRejection(ValueError):
    """Structured rejection of an invalid, stale, mismatched or tampered contract record."""

    def __init__(self, code: str, field: str, message: str, prevented_effect: str):
        self.code = code
        self.field = field
        self.message = message
        self.prevented_effect = prevented_effect
        super().__init__("%s [%s]: %s (prevented: %s)" % (code, field, message, prevented_effect))


class UnmeasuredReadingError(ValueError):
    """Raised when a caller attempts to use an unknown/unmeasured/could_not_look reading as a measured value."""

    def __init__(self, reading: "OptionalReading"):
        self.reading = reading
        super().__init__(
            "optional reading is %s (%s); cannot coerce to a measured value" % (reading.status, reading.reason)
        )


def _with_prefix(prefix: str, fn):
    try:
        return fn()
    except ContractRejection as exc:
        if exc.field and not exc.field.startswith(prefix + ".") and exc.field != prefix:
            field = "%s.%s" % (prefix, exc.field)
        else:
            field = exc.field or prefix
        raise ContractRejection(exc.code, field, exc.message, exc.prevented_effect) from None


def _require_dict(data: Any, field: str, code: str = "INVALID_RECORD") -> dict:
    if not isinstance(data, dict):
        raise ContractRejection(
            code,
            field,
            "expected a mapping/JSON object, got %s; supply a structured record" % type(data).__name__,
            "prevents malformed or null payloads from being silently accepted as structured contracts",
        )
    return data


def _check_keys(data: dict, required: Tuple[str, ...], optional: Tuple[str, ...], record_name: str) -> None:
    allowed = set(required) | set(optional)
    extra = sorted(k for k in data if k not in allowed)
    if extra:
        raise ContractRejection(
            "UNKNOWN_FIELD",
            extra[0],
            "%s carries unknown field(s) %s; remove or fix the field name" % (record_name, ", ".join(extra)),
            "prevents misspelled contract fields from being silently ignored",
        )
    for key in required:
        if key not in data:
            if key == "schema_version":
                raise ContractRejection(
                    "UNSUPPORTED_SCHEMA_VERSION",
                    "schema_version",
                    "%s is missing schema_version; set schema_version=%d" % (record_name, SCHEMA_VERSION),
                    "prevents an unversioned payload from being misread across schema changes",
                )
            raise ContractRejection(
                "MISSING_REQUIRED_FIELD",
                key,
                "%s is missing required field %r; supply a non-empty value" % (record_name, key),
                "prevents an underspecified %s from entering the decider" % record_name,
            )


def _require_nonempty_str(value: Any, field: str, prevented_effect: str = "") -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractRejection(
            "MISSING_REQUIRED_FIELD",
            field,
            "required field %r must be a non-empty string (got %r)" % (field, value),
            prevented_effect or ("prevents blank or missing %s from entering the decider" % field),
        )
    return value


def _require_optional_str(value: Any, field: str) -> Optional[str]:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ContractRejection(
            "INVALID_FIELD",
            field,
            "optional field %r must be None or a non-empty string (got %r)" % (field, value),
            "prevents blank optional identifiers from masking missing values",
        )
    return value


def _require_bool(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise ContractRejection(
            "INVALID_FIELD",
            field,
            "field %r must be a boolean (got %r)" % (field, value),
            "prevents truthy/falsy coercion of non-boolean contract flags",
        )
    return value


def _require_int(value: Any, field: str, *, minimum: Optional[int] = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ContractRejection(
            "INVALID_FIELD",
            field,
            "field %r must be an integer, not %s" % (field, type(value).__name__),
            "prevents booleans or strings from masquerading as integer contract values",
        )
    if minimum is not None and value < minimum:
        raise ContractRejection(
            "INVALID_FIELD",
            field,
            "field %r must be >= %d (got %d)" % (field, minimum, value),
            "prevents non-positive identity or epoch numbers",
        )
    return value


def _require_schema_version(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value not in SUPPORTED_SCHEMA_VERSIONS:
        raise ContractRejection(
            "UNSUPPORTED_SCHEMA_VERSION",
            "schema_version",
            "unsupported schema_version %r; supported versions: %s" % (value, SUPPORTED_SCHEMA_VERSIONS),
            "prevents an incompatible producer payload from being misread",
        )
    return value


def _require_enum(value: Any, allowed: Tuple[Any, ...], field: str, code: str = "INVALID_FIELD") -> Any:
    if isinstance(value, bool) and not any(isinstance(x, bool) for x in allowed):
        raise ContractRejection(
            code,
            field,
            "field %r must be one of %s (got bool %r)" % (field, allowed, value),
            "prevents boolean coercion into an enumerated contract value",
        )
    if value not in allowed:
        raise ContractRejection(
            code,
            field,
            "field %r=%r is not in allowed set %s" % (field, value, allowed),
            "prevents unrecognized %s values from bypassing decider policy" % field,
        )
    return value


def _require_str_tuple(value: Any, field: str, *, non_empty: bool = False, unique: bool = False) -> Tuple[str, ...]:
    if not isinstance(value, (tuple, list)):
        raise ContractRejection(
            "INVALID_FIELD",
            field,
            "field %r must be a list or tuple of strings (got %s)" % (field, type(value).__name__),
            "prevents scalar strings from being iterated character by character",
        )
    items = tuple(value)
    if non_empty and not items:
        raise ContractRejection(
            "MISSING_REQUIRED_FIELD",
            field,
            "field %r must contain at least one non-empty string" % field,
            "prevents an empty %s set from bypassing admission or contract rules" % field,
        )
    seen = set()
    for idx, item in enumerate(items):
        _require_nonempty_str(item, "%s[%d]" % (field, idx))
        if unique and item in seen:
            raise ContractRejection(
                "DUPLICATE_ENTRY",
                field,
                "field %r contains duplicate entry %r" % (field, item),
                "prevents double-counting or duplicate ownership in %s" % field,
            )
        seen.add(item)
    return items


def validate_utc_timestamp(value: Any, field: str) -> str:
    """Validate an ISO-8601 UTC instant (explicit Z or +00:00 offset) so instants compare unambiguously."""
    if not isinstance(value, str) or not value.strip():
        raise ContractRejection(
            "MISSING_REQUIRED_FIELD",
            field,
            "timestamp field %r must be a non-empty UTC ISO-8601 string" % field,
            "prevents missing timestamps from breaking event ordering",
        )
    raw = value.strip()
    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ContractRejection(
            "INVALID_TIMESTAMP",
            field,
            "timestamp %r is not valid ISO-8601 (%s); use UTC e.g. 2026-12-07T21:50:00Z" % (value, exc),
            "prevents unparseable timestamps from corrupting ordering or replay",
        ) from None
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ContractRejection(
            "INVALID_TIMESTAMP",
            field,
            "timestamp %r must be an explicit UTC instant (suffix Z or +00:00)" % value,
            "prevents naive or local-offset timestamps from misordering UTC instants",
        )
    return raw


@dataclass(frozen=True)
class OptionalReading:
    """Explicit representation of an optional or potentially unavailable reading.

    Never invents 0, False or "" when unknown/unmeasured/could_not_look.
    """

    status: str
    value: Any = None
    reason: Optional[str] = None
    source: Optional[str] = None
    observed_at: Optional[str] = None

    def __post_init__(self) -> None:
        _require_enum(self.status, READING_STATUSES, "status", code="INVALID_OPTIONAL_READING")
        if self.status == "measured":
            if self.value is None:
                raise ContractRejection(
                    "MISSING_REQUIRED_FIELD",
                    "value",
                    "measured OptionalReading must carry a non-None value (0, False and '' are valid)",
                    "prevents an empty measured reading from masquerading as real evidence",
                )
            if self.reason is not None:
                _require_optional_str(self.reason, "reason")
        else:
            if self.value is not None:
                raise ContractRejection(
                    "INVENTED_UNKNOWN_VALUE",
                    "value",
                    "non-measured OptionalReading (%s) must have value=None, got %r" % (self.status, self.value),
                    "prevents a fabricated fallback value from riding inside an unknown/unmeasured reading",
                )
            _require_nonempty_str(
                self.reason,
                "reason",
                "prevents silent unknown readings with no recorded cause",
            )
        _require_optional_str(self.source, "source")
        if self.observed_at is not None:
            validate_utc_timestamp(self.observed_at, "observed_at")

    @property
    def is_measured(self) -> bool:
        return self.status == "measured"

    def require_measured(self) -> Any:
        if not self.is_measured:
            raise UnmeasuredReadingError(self)
        return self.value

    def __bool__(self) -> bool:
        return bool(self.require_measured())

    def __int__(self) -> int:
        return int(self.require_measured())

    def __float__(self) -> float:
        return float(self.require_measured())

    @classmethod
    def measured(cls, value: Any, *, source: Optional[str] = None, observed_at: Optional[str] = None,
                 reason: Optional[str] = None) -> "OptionalReading":
        return cls(status="measured", value=value, reason=reason, source=source, observed_at=observed_at)

    @classmethod
    def unknown(cls, reason: str, *, source: Optional[str] = None,
                observed_at: Optional[str] = None) -> "OptionalReading":
        return cls(status="unknown", value=None, reason=reason, source=source, observed_at=observed_at)

    @classmethod
    def unmeasured(cls, reason: str, *, source: Optional[str] = None,
                   observed_at: Optional[str] = None) -> "OptionalReading":
        return cls(status="unmeasured", value=None, reason=reason, source=source, observed_at=observed_at)

    @classmethod
    def could_not_look(cls, reason: str, *, source: Optional[str] = None,
                       observed_at: Optional[str] = None) -> "OptionalReading":
        return cls(status="could_not_look", value=None, reason=reason, source=source, observed_at=observed_at)

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "value": self.value,
            "reason": self.reason,
            "source": self.source,
            "observed_at": self.observed_at,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "OptionalReading":
        d = _require_dict(data, "reading", code="INVALID_OPTIONAL_READING")
        _check_keys(d, ("status",), ("value", "reason", "source", "observed_at"), "OptionalReading")
        return cls(
            status=d["status"],
            value=d.get("value"),
            reason=d.get("reason"),
            source=d.get("source"),
            observed_at=d.get("observed_at"),
        )


def _require_optional_reading(value: Any, field: str) -> OptionalReading:
    if isinstance(value, OptionalReading):
        return value
    if isinstance(value, dict):
        return _with_prefix(field, lambda: OptionalReading.from_dict(value))
    raise ContractRejection(
        "INVALID_OPTIONAL_READING",
        field,
        "field %r must be an OptionalReading (measured/unknown/unmeasured/could_not_look), got %r" % (field, value),
        "prevents bare null or un-tagged values from silently inventing or dropping optional readings",
    )


@dataclass(frozen=True)
class JobIdentity:
    """One pipeline obligation, identified by project, item, step and a pipeline-issued generation (§3)."""

    project: str
    item: str
    step: str
    generation: int

    def __post_init__(self) -> None:
        _require_nonempty_str(self.project, "project")
        _require_nonempty_str(self.item, "item")
        _require_nonempty_str(self.step, "step")
        _require_int(self.generation, "generation", minimum=1)

    def logical_key(self) -> Tuple[str, str, str]:
        return (self.project, self.item, self.step)

    def versioned_key(self) -> Tuple[str, str, str, int]:
        return (self.project, self.item, self.step, self.generation)

    def to_dict(self) -> dict:
        return {
            "project": self.project,
            "item": self.item,
            "step": self.step,
            "generation": self.generation,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "JobIdentity":
        d = _require_dict(data, "job")
        _check_keys(d, ("project", "item", "step", "generation"), (), "JobIdentity")
        return cls(project=d["project"], item=d["item"], step=d["step"], generation=d["generation"])


@dataclass(frozen=True)
class AttemptIdentity:
    """One authorized start with its unique attempt key, fencing key and bound job generation (§3)."""

    attempt_key: str
    fencing_key: str
    job: JobIdentity

    def __post_init__(self) -> None:
        _require_nonempty_str(self.attempt_key, "attempt_key")
        _require_nonempty_str(self.fencing_key, "fencing_key")
        if not isinstance(self.job, JobIdentity):
            raise ContractRejection(
                "INVALID_FIELD",
                "job",
                "AttemptIdentity.job must be a JobIdentity",
                "prevents an attempt from existing without a versioned job obligation",
            )

    def to_dict(self) -> dict:
        return {
            "attempt_key": self.attempt_key,
            "fencing_key": self.fencing_key,
            "job": self.job.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Any) -> "AttemptIdentity":
        d = _require_dict(data, "attempt")
        _check_keys(d, ("attempt_key", "fencing_key", "job"), (), "AttemptIdentity")
        job = _with_prefix("job", lambda: JobIdentity.from_dict(d["job"]))
        return cls(attempt_key=d["attempt_key"], fencing_key=d["fencing_key"], job=job)


@dataclass(frozen=True)
class LifecycleRecord:
    """Durable lifecycle state snapshot; every nonterminal state names owner, last evidence and next action (§3)."""

    schema_version: int
    job: JobIdentity
    state: str
    owner: Optional[str]
    last_evidence: str
    next_action: Optional[str]
    recorded_at: str
    attempt_key: Optional[str] = None

    def __post_init__(self) -> None:
        _require_schema_version(self.schema_version)
        if not isinstance(self.job, JobIdentity):
            raise ContractRejection(
                "INVALID_FIELD",
                "job",
                "LifecycleRecord.job must be a JobIdentity",
                "prevents lifecycle states detached from a versioned job",
            )
        _require_enum(self.state, LIFECYCLE_STATES, "state", code="INVALID_LIFECYCLE_STATE")
        _require_nonempty_str(
            self.last_evidence,
            "last_evidence",
            "prevents state transitions without recorded evidence",
        )
        validate_utc_timestamp(self.recorded_at, "recorded_at")
        _require_optional_str(self.attempt_key, "attempt_key")
        if self.state in NONTERMINAL_STATES:
            _require_nonempty_str(
                self.owner,
                "owner",
                "prevents an ownerless nonterminal obligation from being abandoned",
            )
            _require_nonempty_str(
                self.next_action,
                "next_action",
                "prevents a nonterminal obligation with no recovery or observation action",
            )
        else:
            _require_optional_str(self.owner, "owner")
            _require_optional_str(self.next_action, "next_action")

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "job": self.job.to_dict(),
            "state": self.state,
            "owner": self.owner,
            "last_evidence": self.last_evidence,
            "next_action": self.next_action,
            "recorded_at": self.recorded_at,
            "attempt_key": self.attempt_key,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "LifecycleRecord":
        d = _require_dict(data, "lifecycle")
        _check_keys(
            d,
            ("schema_version", "job", "state", "last_evidence", "recorded_at"),
            ("owner", "next_action", "attempt_key"),
            "LifecycleRecord",
        )
        job = _with_prefix("job", lambda: JobIdentity.from_dict(d["job"]))
        return cls(
            schema_version=d["schema_version"],
            job=job,
            state=d["state"],
            owner=d.get("owner"),
            last_evidence=d["last_evidence"],
            next_action=d.get("next_action"),
            recorded_at=d["recorded_at"],
            attempt_key=d.get("attempt_key"),
        )


@dataclass(frozen=True)
class OutcomeSpec:
    """One required outcome named by an AcceptanceContract (§4.1)."""

    outcome_id: str
    description: str
    check_command: Optional[str] = None
    verdict_schema: Optional[str] = None
    human_acceptance: bool = False

    def __post_init__(self) -> None:
        _require_nonempty_str(self.outcome_id, "outcome_id")
        _require_nonempty_str(self.description, "description")
        _require_optional_str(self.check_command, "check_command")
        _require_optional_str(self.verdict_schema, "verdict_schema")
        _require_bool(self.human_acceptance, "human_acceptance")
        if self.check_command is None and self.verdict_schema is None and not self.human_acceptance:
            raise ContractRejection(
                "MISSING_REQUIRED_FIELD",
                "check_command",
                "OutcomeSpec %r must name a check_command, verdict_schema or human_acceptance=True" % self.outcome_id,
                "prevents an uncheckable outcome with no verification mechanism",
            )

    def to_dict(self) -> dict:
        return {
            "outcome_id": self.outcome_id,
            "description": self.description,
            "check_command": self.check_command,
            "verdict_schema": self.verdict_schema,
            "human_acceptance": self.human_acceptance,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "OutcomeSpec":
        d = _require_dict(data, "outcome")
        _check_keys(
            d,
            ("outcome_id", "description"),
            ("check_command", "verdict_schema", "human_acceptance"),
            "OutcomeSpec",
        )
        return cls(
            outcome_id=d["outcome_id"],
            description=d["description"],
            check_command=d.get("check_command"),
            verdict_schema=d.get("verdict_schema"),
            human_acceptance=d.get("human_acceptance", False),
        )


@dataclass(frozen=True)
class AcceptanceContract:
    """Versioned acceptance contract binding outcomes, source/check revisions and authorized effects (§4.1)."""

    contract_revision: str
    source_revision: str
    check_revision: str
    reference_revision: OptionalReading
    required_outcomes: Tuple[OutcomeSpec, ...]
    expected_pre_work_reading: OptionalReading
    check_environment: str
    coverage_evidence: OptionalReading
    independent_reader_required: bool
    authorized_effects: Tuple[str, ...]
    human_acceptance_owner: Optional[str] = None

    def __post_init__(self) -> None:
        _require_nonempty_str(self.contract_revision, "contract_revision")
        _require_nonempty_str(self.source_revision, "source_revision")
        _require_nonempty_str(self.check_revision, "check_revision")
        ref = _require_optional_reading(self.reference_revision, "reference_revision")
        if ref.is_measured:
            _require_nonempty_str(ref.value, "reference_revision.value")
        object.__setattr__(self, "reference_revision", ref)
        if not isinstance(self.required_outcomes, (tuple, list)) or not self.required_outcomes:
            raise ContractRejection(
                "MISSING_REQUIRED_FIELD",
                "required_outcomes",
                "AcceptanceContract.required_outcomes must contain at least one OutcomeSpec",
                "prevents a job from entering with no declared outcomes to verify",
            )
        outcomes = tuple(self.required_outcomes)
        seen_ids = set()
        for idx, out in enumerate(outcomes):
            if not isinstance(out, OutcomeSpec):
                raise ContractRejection(
                    "INVALID_FIELD",
                    "required_outcomes[%d]" % idx,
                    "each required outcome must be an OutcomeSpec",
                    "prevents unstructured outcome entries",
                )
            if out.outcome_id in seen_ids:
                raise ContractRejection(
                    "DUPLICATE_ENTRY",
                    "required_outcomes",
                    "duplicate outcome_id %r in AcceptanceContract" % out.outcome_id,
                    "prevents ambiguous outcome reporting",
                )
            seen_ids.add(out.outcome_id)
        object.__setattr__(self, "required_outcomes", outcomes)
        pre = _require_optional_reading(self.expected_pre_work_reading, "expected_pre_work_reading")
        object.__setattr__(self, "expected_pre_work_reading", pre)
        _require_nonempty_str(self.check_environment, "check_environment")
        cov = _require_optional_reading(self.coverage_evidence, "coverage_evidence")
        object.__setattr__(self, "coverage_evidence", cov)
        _require_bool(self.independent_reader_required, "independent_reader_required")
        effects = _require_str_tuple(self.authorized_effects, "authorized_effects", unique=True)
        object.__setattr__(self, "authorized_effects", effects)
        _require_optional_str(self.human_acceptance_owner, "human_acceptance_owner")

    def to_dict(self) -> dict:
        return {
            "contract_revision": self.contract_revision,
            "source_revision": self.source_revision,
            "check_revision": self.check_revision,
            "reference_revision": self.reference_revision.to_dict(),
            "required_outcomes": [o.to_dict() for o in self.required_outcomes],
            "expected_pre_work_reading": self.expected_pre_work_reading.to_dict(),
            "check_environment": self.check_environment,
            "coverage_evidence": self.coverage_evidence.to_dict(),
            "independent_reader_required": self.independent_reader_required,
            "authorized_effects": list(self.authorized_effects),
            "human_acceptance_owner": self.human_acceptance_owner,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "AcceptanceContract":
        d = _require_dict(data, "acceptance_contract")
        _check_keys(
            d,
            (
                "contract_revision",
                "source_revision",
                "check_revision",
                "reference_revision",
                "required_outcomes",
                "expected_pre_work_reading",
                "check_environment",
                "coverage_evidence",
                "independent_reader_required",
                "authorized_effects",
            ),
            ("human_acceptance_owner",),
            "AcceptanceContract",
        )
        raw_outcomes = d["required_outcomes"]
        if not isinstance(raw_outcomes, list):
            raise ContractRejection(
                "INVALID_FIELD",
                "required_outcomes",
                "required_outcomes must be a list of OutcomeSpec objects",
                "prevents malformed outcome declarations",
            )
        outcomes = tuple(
            _with_prefix("required_outcomes[%d]" % i, lambda item=o: OutcomeSpec.from_dict(item))
            for i, o in enumerate(raw_outcomes)
        )
        return cls(
            contract_revision=d["contract_revision"],
            source_revision=d["source_revision"],
            check_revision=d["check_revision"],
            reference_revision=_require_optional_reading(d["reference_revision"], "reference_revision"),
            required_outcomes=outcomes,
            expected_pre_work_reading=_require_optional_reading(
                d["expected_pre_work_reading"], "expected_pre_work_reading"
            ),
            check_environment=d["check_environment"],
            coverage_evidence=_require_optional_reading(d["coverage_evidence"], "coverage_evidence"),
            independent_reader_required=d["independent_reader_required"],
            authorized_effects=tuple(d["authorized_effects"]) if isinstance(d["authorized_effects"], list) else d["authorized_effects"],
            human_acceptance_owner=d.get("human_acceptance_owner"),
        )


@dataclass(frozen=True)
class PlacementPins:
    """Optional machine, game and session pins on an Offer (§6.1)."""

    machine: Optional[str] = None
    game: Optional[str] = None
    session: Optional[str] = None

    def __post_init__(self) -> None:
        _require_optional_str(self.machine, "machine")
        _require_optional_str(self.game, "game")
        _require_optional_str(self.session, "session")

    def to_dict(self) -> dict:
        return {"machine": self.machine, "game": self.game, "session": self.session}

    @classmethod
    def from_dict(cls, data: Any) -> "PlacementPins":
        d = _require_dict(data, "pins")
        _check_keys(d, (), ("machine", "game", "session"), "PlacementPins")
        return cls(machine=d.get("machine"), game=d.get("game"), session=d.get("session"))


@dataclass(frozen=True)
class ProviderOrder:
    """Explicit provider order and the authority that backs it (§6.1)."""

    provider: str
    authority: str
    reason: str

    def __post_init__(self) -> None:
        _require_nonempty_str(self.provider, "provider")
        _require_nonempty_str(
            self.authority,
            "authority",
            "prevents an unauthenticated provider pin from bypassing open routing",
        )
        _require_nonempty_str(self.reason, "reason")

    def to_dict(self) -> dict:
        return {"provider": self.provider, "authority": self.authority, "reason": self.reason}

    @classmethod
    def from_dict(cls, data: Any) -> "ProviderOrder":
        d = _require_dict(data, "provider_order")
        _check_keys(d, ("provider", "authority", "reason"), (), "ProviderOrder")
        return cls(provider=d["provider"], authority=d["authority"], reason=d["reason"])


@dataclass(frozen=True)
class Offer:
    """Versioned description of a ready obligation and its acceptance contract (§6.1)."""

    schema_version: int
    offer_id: str
    offer_revision: str
    job: JobIdentity
    item_revision: str
    source_revision: str
    dependency_revision: str
    priority: int
    ready_at: str
    kind: str
    work_route: str
    acceptance_contract: AcceptanceContract
    verification_level: int
    verification_evidence: str
    reach: str
    permitted_effects: Tuple[str, ...]
    files: Tuple[str, ...] = ()
    artifacts: Tuple[str, ...] = ()
    mod: Optional[str] = None
    required_tools: Tuple[str, ...] = ()
    exclusive_resources: Tuple[str, ...] = ()
    pins: PlacementPins = PlacementPins()
    independence_provenance: OptionalReading = OptionalReading.unknown("no independence provenance supplied")
    provider_order: Optional[ProviderOrder] = None
    bundle_members: Tuple["Offer", ...] = ()
    size_estimate: OptionalReading = OptionalReading.unmeasured("size estimate not measured")

    def __post_init__(self) -> None:
        _require_schema_version(self.schema_version)
        _require_nonempty_str(self.offer_id, "offer_id")
        _require_nonempty_str(self.offer_revision, "offer_revision")
        if not isinstance(self.job, JobIdentity):
            raise ContractRejection(
                "INVALID_FIELD",
                "job",
                "Offer.job must be a JobIdentity",
                "prevents an offer without a versioned job identity",
            )
        _require_nonempty_str(self.item_revision, "item_revision")
        _require_nonempty_str(self.source_revision, "source_revision")
        _require_nonempty_str(self.dependency_revision, "dependency_revision")
        _require_int(self.priority, "priority")
        validate_utc_timestamp(self.ready_at, "ready_at")
        _require_enum(self.kind, KNOWN_JOB_KINDS, "kind")
        _require_enum(self.work_route, WORK_ROUTES, "work_route")
        if not isinstance(self.acceptance_contract, AcceptanceContract):
            raise ContractRejection(
                "INVALID_FIELD",
                "acceptance_contract",
                "Offer.acceptance_contract must be an AcceptanceContract",
                "prevents an offer without a versioned acceptance contract",
            )
        if self.acceptance_contract.source_revision != self.source_revision:
            raise ContractRejection(
                "SOURCE_REVISION_MISMATCH",
                "acceptance_contract.source_revision",
                "acceptance_contract.source_revision %r disagrees with offer.source_revision %r"
                % (self.acceptance_contract.source_revision, self.source_revision),
                "prevents verifying an offer against a different source revision than the offer targets",
            )
        _require_enum(self.verification_level, VERIFICATION_LEVELS, "verification_level")
        _require_nonempty_str(self.verification_evidence, "verification_evidence")
        _require_enum(self.reach, REACHES, "reach")
        effects = _require_str_tuple(self.permitted_effects, "permitted_effects", unique=True)
        object.__setattr__(self, "permitted_effects", effects)
        excess = sorted(set(effects) - set(self.acceptance_contract.authorized_effects))
        if excess:
            raise ContractRejection(
                "EFFECT_ESCALATION",
                "permitted_effects",
                "offer permitted_effects %s exceed acceptance_contract.authorized_effects %s"
                % (excess, list(self.acceptance_contract.authorized_effects)),
                "prevents an offer from claiming mutation permissions not authorized by its contract",
            )
        object.__setattr__(self, "files", _require_str_tuple(self.files, "files"))
        object.__setattr__(self, "artifacts", _require_str_tuple(self.artifacts, "artifacts"))
        _require_optional_str(self.mod, "mod")
        object.__setattr__(self, "required_tools", _require_str_tuple(self.required_tools, "required_tools", unique=True))
        object.__setattr__(
            self,
            "exclusive_resources",
            _require_str_tuple(self.exclusive_resources, "exclusive_resources", unique=True),
        )
        if not isinstance(self.pins, PlacementPins):
            raise ContractRejection(
                "INVALID_FIELD",
                "pins",
                "Offer.pins must be a PlacementPins instance",
                "prevents malformed machine/game/session pin constraints",
            )
        indep = _require_optional_reading(self.independence_provenance, "independence_provenance")
        object.__setattr__(self, "independence_provenance", indep)
        if self.provider_order is not None and not isinstance(self.provider_order, ProviderOrder):
            raise ContractRejection(
                "INVALID_FIELD",
                "provider_order",
                "Offer.provider_order must be None or a ProviderOrder instance",
                "prevents an unstructured provider pin from bypassing authority checks",
            )
        size = _require_optional_reading(self.size_estimate, "size_estimate")
        object.__setattr__(self, "size_estimate", size)

        if not isinstance(self.bundle_members, (tuple, list)):
            raise ContractRejection(
                "INVALID_FIELD",
                "bundle_members",
                "Offer.bundle_members must be a tuple/list of Offer instances",
                "prevents malformed bundle member collections",
            )
        members = tuple(self.bundle_members)
        seen_logical = {self.job.logical_key()}
        for idx, member in enumerate(members):
            if not isinstance(member, Offer):
                raise ContractRejection(
                    "INVALID_FIELD",
                    "bundle_members[%d]" % idx,
                    "each bundle member must be a complete Offer",
                    "prevents partial unvalidated jobs from entering a bundle",
                )
            if member.bundle_members:
                raise ContractRejection(
                    "BUNDLE_CONFLICT",
                    "bundle_members",
                    "bundle member %r may not itself carry nested bundle_members" % (member.offer_id,),
                    "prevents recursive or ambiguous nested bundle claims",
                )
            lk = member.job.logical_key()
            if lk in seen_logical:
                raise ContractRejection(
                    "BUNDLE_CONFLICT",
                    "bundle_members",
                    "duplicate logical job %r inside bundle_members" % (lk,),
                    "prevents conflicting or duplicate claims within one bundle",
                )
            seen_logical.add(lk)
        object.__setattr__(self, "bundle_members", members)

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "offer_id": self.offer_id,
            "offer_revision": self.offer_revision,
            "job": self.job.to_dict(),
            "item_revision": self.item_revision,
            "source_revision": self.source_revision,
            "dependency_revision": self.dependency_revision,
            "priority": self.priority,
            "ready_at": self.ready_at,
            "kind": self.kind,
            "work_route": self.work_route,
            "acceptance_contract": self.acceptance_contract.to_dict(),
            "verification_level": self.verification_level,
            "verification_evidence": self.verification_evidence,
            "reach": self.reach,
            "permitted_effects": list(self.permitted_effects),
            "files": list(self.files),
            "artifacts": list(self.artifacts),
            "mod": self.mod,
            "required_tools": list(self.required_tools),
            "exclusive_resources": list(self.exclusive_resources),
            "pins": self.pins.to_dict(),
            "independence_provenance": self.independence_provenance.to_dict(),
            "provider_order": self.provider_order.to_dict() if self.provider_order is not None else None,
            "bundle_members": [m.to_dict() for m in self.bundle_members],
            "size_estimate": self.size_estimate.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Offer":
        d = _require_dict(data, "offer")
        _check_keys(
            d,
            (
                "schema_version",
                "offer_id",
                "offer_revision",
                "job",
                "item_revision",
                "source_revision",
                "dependency_revision",
                "priority",
                "ready_at",
                "kind",
                "work_route",
                "acceptance_contract",
                "verification_level",
                "verification_evidence",
                "reach",
                "permitted_effects",
            ),
            (
                "files",
                "artifacts",
                "mod",
                "required_tools",
                "exclusive_resources",
                "pins",
                "independence_provenance",
                "provider_order",
                "bundle_members",
                "size_estimate",
            ),
            "Offer",
        )
        _require_schema_version(d["schema_version"])
        job = _with_prefix("job", lambda: JobIdentity.from_dict(d["job"]))
        contract = _with_prefix(
            "acceptance_contract", lambda: AcceptanceContract.from_dict(d["acceptance_contract"])
        )
        pins = _with_prefix("pins", lambda: PlacementPins.from_dict(d["pins"])) if "pins" in d else PlacementPins()
        indep = (
            _require_optional_reading(d["independence_provenance"], "independence_provenance")
            if "independence_provenance" in d
            else OptionalReading.unknown("no independence provenance supplied")
        )
        p_order = (
            _with_prefix("provider_order", lambda: ProviderOrder.from_dict(d["provider_order"]))
            if d.get("provider_order") is not None
            else None
        )
        raw_members = d.get("bundle_members", [])
        if not isinstance(raw_members, list):
            raise ContractRejection(
                "INVALID_FIELD",
                "bundle_members",
                "bundle_members must be a list of Offer dicts",
                "prevents malformed bundle payloads",
            )
        members = tuple(
            _with_prefix("bundle_members[%d]" % i, lambda item=m: Offer.from_dict(item))
            for i, m in enumerate(raw_members)
        )
        size = (
            _require_optional_reading(d["size_estimate"], "size_estimate")
            if "size_estimate" in d
            else OptionalReading.unmeasured("size estimate not measured")
        )
        return cls(
            schema_version=d["schema_version"],
            offer_id=d["offer_id"],
            offer_revision=d["offer_revision"],
            job=job,
            item_revision=d["item_revision"],
            source_revision=d["source_revision"],
            dependency_revision=d["dependency_revision"],
            priority=d["priority"],
            ready_at=d["ready_at"],
            kind=d["kind"],
            work_route=d["work_route"],
            acceptance_contract=contract,
            verification_level=d["verification_level"],
            verification_evidence=d["verification_evidence"],
            reach=d["reach"],
            permitted_effects=tuple(d["permitted_effects"]) if isinstance(d["permitted_effects"], list) else d["permitted_effects"],
            files=tuple(d.get("files", ())) if isinstance(d.get("files", ()), list) else d.get("files", ()),
            artifacts=tuple(d.get("artifacts", ())) if isinstance(d.get("artifacts", ()), list) else d.get("artifacts", ()),
            mod=d.get("mod"),
            required_tools=tuple(d.get("required_tools", ())) if isinstance(d.get("required_tools", ()), list) else d.get("required_tools", ()),
            exclusive_resources=tuple(d.get("exclusive_resources", ())) if isinstance(d.get("exclusive_resources", ()), list) else d.get("exclusive_resources", ()),
            pins=pins,
            independence_provenance=indep,
            provider_order=p_order,
            bundle_members=members,
            size_estimate=size,
        )


@dataclass(frozen=True)
class ExclusionReason:
    """Why an enumerated candidate was excluded during placement (§6.2)."""

    candidate: str
    reason: str
    guard_or_gate: str

    def __post_init__(self) -> None:
        _require_nonempty_str(self.candidate, "candidate")
        _require_nonempty_str(self.reason, "reason")
        _require_nonempty_str(self.guard_or_gate, "guard_or_gate")

    def to_dict(self) -> dict:
        return {"candidate": self.candidate, "reason": self.reason, "guard_or_gate": self.guard_or_gate}

    @classmethod
    def from_dict(cls, data: Any) -> "ExclusionReason":
        d = _require_dict(data, "exclusion")
        _check_keys(d, ("candidate", "reason", "guard_or_gate"), (), "ExclusionReason")
        return cls(candidate=d["candidate"], reason=d["reason"], guard_or_gate=d["guard_or_gate"])


@dataclass(frozen=True)
class LaunchGrant:
    """Authenticated single-use grant tied to exact attempt, job generation, writer epoch and revisions (§6.2)."""

    schema_version: int
    grant_id: str
    attempt_key: str
    fencing_key: str
    job: JobIdentity
    writer_epoch: int
    issued_at: str
    offer_revision: str
    control_revision: str
    account_revision: str
    signature: str

    def __post_init__(self) -> None:
        _require_schema_version(self.schema_version)
        _require_nonempty_str(self.grant_id, "grant_id")
        _require_nonempty_str(self.attempt_key, "attempt_key")
        _require_nonempty_str(self.fencing_key, "fencing_key")
        if not isinstance(self.job, JobIdentity):
            raise ContractRejection(
                "INVALID_FIELD",
                "job",
                "LaunchGrant.job must be a JobIdentity",
                "prevents a grant detached from a versioned job",
            )
        _require_int(self.writer_epoch, "writer_epoch", minimum=1)
        validate_utc_timestamp(self.issued_at, "issued_at")
        _require_nonempty_str(self.offer_revision, "offer_revision")
        _require_nonempty_str(self.control_revision, "control_revision")
        _require_nonempty_str(self.account_revision, "account_revision")
        _require_nonempty_str(
            self.signature,
            "signature",
            "prevents an unsigned grant from authorizing execution",
        )

    def signing_payload(self) -> bytes:
        canonical = {
            "schema_version": self.schema_version,
            "grant_id": self.grant_id,
            "attempt_key": self.attempt_key,
            "fencing_key": self.fencing_key,
            "job": self.job.to_dict(),
            "writer_epoch": self.writer_epoch,
            "issued_at": self.issued_at,
            "offer_revision": self.offer_revision,
            "control_revision": self.control_revision,
            "account_revision": self.account_revision,
        }
        return json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "grant_id": self.grant_id,
            "attempt_key": self.attempt_key,
            "fencing_key": self.fencing_key,
            "job": self.job.to_dict(),
            "writer_epoch": self.writer_epoch,
            "issued_at": self.issued_at,
            "offer_revision": self.offer_revision,
            "control_revision": self.control_revision,
            "account_revision": self.account_revision,
            "signature": self.signature,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "LaunchGrant":
        d = _require_dict(data, "grant")
        _check_keys(
            d,
            (
                "schema_version",
                "grant_id",
                "attempt_key",
                "fencing_key",
                "job",
                "writer_epoch",
                "issued_at",
                "offer_revision",
                "control_revision",
                "account_revision",
                "signature",
            ),
            (),
            "LaunchGrant",
        )
        _require_schema_version(d["schema_version"])
        job = _with_prefix("job", lambda: JobIdentity.from_dict(d["job"]))
        return cls(
            schema_version=d["schema_version"],
            grant_id=d["grant_id"],
            attempt_key=d["attempt_key"],
            fencing_key=d["fencing_key"],
            job=job,
            writer_epoch=d["writer_epoch"],
            issued_at=d["issued_at"],
            offer_revision=d["offer_revision"],
            control_revision=d["control_revision"],
            account_revision=d["account_revision"],
            signature=d["signature"],
        )


def _grant_hmac(payload: bytes, secret: bytes) -> str:
    if not isinstance(secret, (bytes, bytearray)) or not secret:
        raise ContractRejection(
            "INVALID_GRANT",
            "grant.signature",
            "grant signing secret must be non-empty bytes",
            "prevents signing or verifying grants with an empty secret",
        )
    return hmac.new(bytes(secret), payload, hashlib.sha256).hexdigest()


def make_grant(*, grant_id: str, attempt_key: str, fencing_key: str, job: JobIdentity,
               writer_epoch: int, issued_at: str, offer_revision: str, control_revision: str,
               account_revision: str, secret: bytes, schema_version: int = SCHEMA_VERSION) -> LaunchGrant:
    """Create and HMAC-sign a single-use LaunchGrant."""
    draft = LaunchGrant(
        schema_version=schema_version,
        grant_id=grant_id,
        attempt_key=attempt_key,
        fencing_key=fencing_key,
        job=job,
        writer_epoch=writer_epoch,
        issued_at=issued_at,
        offer_revision=offer_revision,
        control_revision=control_revision,
        account_revision=account_revision,
        signature="pending",
    )
    sig = _grant_hmac(draft.signing_payload(), secret)
    return LaunchGrant(
        schema_version=draft.schema_version,
        grant_id=draft.grant_id,
        attempt_key=draft.attempt_key,
        fencing_key=draft.fencing_key,
        job=draft.job,
        writer_epoch=draft.writer_epoch,
        issued_at=draft.issued_at,
        offer_revision=draft.offer_revision,
        control_revision=draft.control_revision,
        account_revision=draft.account_revision,
        signature=sig,
    )


def verify_grant(grant: LaunchGrant, secret: bytes) -> None:
    """Verify a LaunchGrant's HMAC signature; raises ContractRejection('INVALID_GRANT') on mismatch."""
    if not isinstance(grant, LaunchGrant):
        raise ContractRejection(
            "INVALID_GRANT",
            "grant",
            "expected a LaunchGrant instance",
            "prevents unauthenticated objects from passing grant verification",
        )
    expected = _grant_hmac(grant.signing_payload(), secret)
    if not hmac.compare_digest(grant.signature, expected):
        raise ContractRejection(
            "INVALID_GRANT",
            "grant.signature",
            "LaunchGrant %r signature verification failed; re-issue a fresh grant from the current writer"
            % grant.grant_id,
            "prevents tampered, forged or stale-revision grants from authorizing pickup",
        )


@dataclass(frozen=True)
class Placement:
    """Decider-to-launcher placement decision with exact member set, pools, revisions and grant (§6.2)."""

    schema_version: int
    attempt: AttemptIdentity
    member_jobs: Tuple[JobIdentity, ...]
    machine: str
    harness: str
    model_provider: str
    model: str
    effort: str
    account_pools: Tuple[str, ...]
    clone_rule: str
    brief_ref: str
    artifact_refs: Tuple[str, ...]
    acceptance_contract: AcceptanceContract
    offer_revision: str
    control_revision: str
    account_revision: str
    choice_reason: str
    exclusions: Tuple[ExclusionReason, ...]
    grant: LaunchGrant
    advisory_prediction: OptionalReading = OptionalReading.unknown("no advisory prediction supplied")

    def __post_init__(self) -> None:
        _require_schema_version(self.schema_version)
        if not isinstance(self.attempt, AttemptIdentity):
            raise ContractRejection(
                "INVALID_FIELD",
                "attempt",
                "Placement.attempt must be an AttemptIdentity",
                "prevents a placement without a unique attempt and fencing identity",
            )
        if not isinstance(self.member_jobs, (tuple, list)) or not self.member_jobs:
            raise ContractRejection(
                "MISSING_REQUIRED_FIELD",
                "member_jobs",
                "Placement.member_jobs must contain at least one JobIdentity",
                "prevents an empty placement with no claimed jobs",
            )
        members = tuple(self.member_jobs)
        seen_logical = set()
        for idx, mj in enumerate(members):
            if not isinstance(mj, JobIdentity):
                raise ContractRejection(
                    "INVALID_FIELD",
                    "member_jobs[%d]" % idx,
                    "each member_jobs entry must be a JobIdentity",
                    "prevents untyped member claims",
                )
            lk = mj.logical_key()
            if lk in seen_logical:
                raise ContractRejection(
                    "DUPLICATE_ENTRY",
                    "member_jobs",
                    "duplicate logical job %r in Placement.member_jobs" % (lk,),
                    "prevents duplicate claims inside one placement",
                )
            seen_logical.add(lk)
        if self.attempt.job not in members:
            raise ContractRejection(
                "MEMBER_SET_MISMATCH",
                "member_jobs",
                "Placement.attempt.job %r must be included in Placement.member_jobs" % (self.attempt.job,),
                "prevents placing an attempt whose own job is absent from the claimed member set",
            )
        object.__setattr__(self, "member_jobs", members)

        _require_nonempty_str(self.machine, "machine")
        _require_nonempty_str(self.harness, "harness")
        _require_nonempty_str(self.model_provider, "model_provider")
        _require_nonempty_str(self.model, "model")
        _require_nonempty_str(self.effort, "effort")
        pools = _require_str_tuple(self.account_pools, "account_pools", non_empty=True, unique=True)
        object.__setattr__(self, "account_pools", pools)
        _require_nonempty_str(self.clone_rule, "clone_rule")
        _require_nonempty_str(self.brief_ref, "brief_ref")
        object.__setattr__(self, "artifact_refs", _require_str_tuple(self.artifact_refs, "artifact_refs"))
        if not isinstance(self.acceptance_contract, AcceptanceContract):
            raise ContractRejection(
                "INVALID_FIELD",
                "acceptance_contract",
                "Placement.acceptance_contract must be an AcceptanceContract",
                "prevents launching work without a pinned acceptance contract",
            )
        _require_nonempty_str(self.offer_revision, "offer_revision")
        _require_nonempty_str(self.control_revision, "control_revision")
        _require_nonempty_str(self.account_revision, "account_revision")
        _require_nonempty_str(self.choice_reason, "choice_reason")
        if not isinstance(self.exclusions, (tuple, list)):
            raise ContractRejection(
                "INVALID_FIELD",
                "exclusions",
                "Placement.exclusions must be a tuple/list of ExclusionReason",
                "prevents malformed exclusion logs",
            )
        excls = tuple(self.exclusions)
        for idx, ex in enumerate(excls):
            if not isinstance(ex, ExclusionReason):
                raise ContractRejection(
                    "INVALID_FIELD",
                    "exclusions[%d]" % idx,
                    "each exclusion must be an ExclusionReason",
                    "prevents untyped exclusion reasons",
                )
        object.__setattr__(self, "exclusions", excls)
        if not isinstance(self.grant, LaunchGrant):
            raise ContractRejection(
                "INVALID_GRANT",
                "grant",
                "Placement.grant must be a LaunchGrant",
                "prevents launching without an authenticated grant",
            )
        for field_name, grant_val, plc_val in (
            ("grant.attempt_key", self.grant.attempt_key, self.attempt.attempt_key),
            ("grant.fencing_key", self.grant.fencing_key, self.attempt.fencing_key),
            ("grant.job", self.grant.job, self.attempt.job),
            ("grant.offer_revision", self.grant.offer_revision, self.offer_revision),
            ("grant.control_revision", self.grant.control_revision, self.control_revision),
            ("grant.account_revision", self.grant.account_revision, self.account_revision),
        ):
            if grant_val != plc_val:
                raise ContractRejection(
                    "INVALID_GRANT",
                    field_name,
                    "%s (%r) does not match placement (%r)" % (field_name, grant_val, plc_val),
                    "prevents reusing a grant issued for a different attempt, job or policy revision",
                )
        pred = _require_optional_reading(self.advisory_prediction, "advisory_prediction")
        object.__setattr__(self, "advisory_prediction", pred)

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "attempt": self.attempt.to_dict(),
            "member_jobs": [m.to_dict() for m in self.member_jobs],
            "machine": self.machine,
            "harness": self.harness,
            "model_provider": self.model_provider,
            "model": self.model,
            "effort": self.effort,
            "account_pools": list(self.account_pools),
            "clone_rule": self.clone_rule,
            "brief_ref": self.brief_ref,
            "artifact_refs": list(self.artifact_refs),
            "acceptance_contract": self.acceptance_contract.to_dict(),
            "offer_revision": self.offer_revision,
            "control_revision": self.control_revision,
            "account_revision": self.account_revision,
            "choice_reason": self.choice_reason,
            "exclusions": [e.to_dict() for e in self.exclusions],
            "grant": self.grant.to_dict(),
            "advisory_prediction": self.advisory_prediction.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Placement":
        d = _require_dict(data, "placement")
        _check_keys(
            d,
            (
                "schema_version",
                "attempt",
                "member_jobs",
                "machine",
                "harness",
                "model_provider",
                "model",
                "effort",
                "account_pools",
                "clone_rule",
                "brief_ref",
                "acceptance_contract",
                "offer_revision",
                "control_revision",
                "account_revision",
                "choice_reason",
                "grant",
            ),
            ("artifact_refs", "exclusions", "advisory_prediction"),
            "Placement",
        )
        _require_schema_version(d["schema_version"])
        attempt = _with_prefix("attempt", lambda: AttemptIdentity.from_dict(d["attempt"]))
        raw_members = d["member_jobs"]
        if not isinstance(raw_members, list):
            raise ContractRejection(
                "INVALID_FIELD",
                "member_jobs",
                "member_jobs must be a list of JobIdentity dicts",
                "prevents malformed member lists",
            )
        members = tuple(
            _with_prefix("member_jobs[%d]" % i, lambda item=m: JobIdentity.from_dict(item))
            for i, m in enumerate(raw_members)
        )
        contract = _with_prefix(
            "acceptance_contract", lambda: AcceptanceContract.from_dict(d["acceptance_contract"])
        )
        raw_exclusions = d.get("exclusions", [])
        if not isinstance(raw_exclusions, list):
            raise ContractRejection(
                "INVALID_FIELD",
                "exclusions",
                "exclusions must be a list of ExclusionReason dicts",
                "prevents malformed exclusion records",
            )
        exclusions = tuple(
            _with_prefix("exclusions[%d]" % i, lambda item=e: ExclusionReason.from_dict(item))
            for i, e in enumerate(raw_exclusions)
        )
        grant = _with_prefix("grant", lambda: LaunchGrant.from_dict(d["grant"]))
        pred = (
            _require_optional_reading(d["advisory_prediction"], "advisory_prediction")
            if "advisory_prediction" in d
            else OptionalReading.unknown("no advisory prediction supplied")
        )
        return cls(
            schema_version=d["schema_version"],
            attempt=attempt,
            member_jobs=members,
            machine=d["machine"],
            harness=d["harness"],
            model_provider=d["model_provider"],
            model=d["model"],
            effort=d["effort"],
            account_pools=tuple(d["account_pools"]) if isinstance(d["account_pools"], list) else d["account_pools"],
            clone_rule=d["clone_rule"],
            brief_ref=d["brief_ref"],
            artifact_refs=tuple(d.get("artifact_refs", ())) if isinstance(d.get("artifact_refs", ()), list) else d.get("artifact_refs", ()),
            acceptance_contract=contract,
            offer_revision=d["offer_revision"],
            control_revision=d["control_revision"],
            account_revision=d["account_revision"],
            choice_reason=d["choice_reason"],
            exclusions=exclusions,
            grant=grant,
            advisory_prediction=pred,
        )


def _check_result_pass_refusals(result: "Result") -> None:
    if result.verdict == "pass" and result.unanswered_filing_refusals:
        raise ContractRejection(
            "UNANSWERED_FILING_REFUSAL",
            "unanswered_filing_refusals",
            "Result %r cannot carry verdict='pass' while %d filing refusal(s) remain unanswered"
            % (result.receipt_id, len(result.unanswered_filing_refusals)),
            "prevents a run with unanswered filing refusals from completing handoff or landing",
        )


@dataclass(frozen=True)
class Result:
    """Run-to-decider result receipt carrying identity, fencing, revisions, verdict and readings (§6.4)."""

    schema_version: int
    receipt_id: str
    job: JobIdentity
    attempt: AttemptIdentity
    sender: str
    base_revision: str
    result_revision: OptionalReading
    artifact_ref: OptionalReading
    artifact_digest: OptionalReading
    check_contract_revision: str
    check_revision: str
    verdict: str
    evidence: str
    unanswered_filing_refusals: Tuple[str, ...]
    progress: OptionalReading
    usage: OptionalReading
    cause_class: str
    recorded_at: str

    def __post_init__(self) -> None:
        _require_schema_version(self.schema_version)
        _require_nonempty_str(self.receipt_id, "receipt_id")
        if not isinstance(self.job, JobIdentity):
            raise ContractRejection(
                "INVALID_FIELD",
                "job",
                "Result.job must be a JobIdentity",
                "prevents an unattributed result from entering the decider",
            )
        if not isinstance(self.attempt, AttemptIdentity):
            raise ContractRejection(
                "INVALID_FIELD",
                "attempt",
                "Result.attempt must be an AttemptIdentity",
                "prevents a result without attempt and fencing keys",
            )
        if self.attempt.job != self.job:
            code = "GENERATION_MISMATCH" if self.attempt.job.logical_key() == self.job.logical_key() else "JOB_IDENTITY_MISMATCH"
            raise ContractRejection(
                code,
                "attempt.job",
                "Result.attempt.job %r disagrees with Result.job %r" % (self.attempt.job, self.job),
                "prevents an attempt for one job/generation from reporting under another",
            )
        _require_nonempty_str(self.sender, "sender")
        _require_nonempty_str(self.base_revision, "base_revision")
        res_rev = _require_optional_reading(self.result_revision, "result_revision")
        if res_rev.is_measured:
            _require_nonempty_str(res_rev.value, "result_revision.value")
        object.__setattr__(self, "result_revision", res_rev)
        art_ref = _require_optional_reading(self.artifact_ref, "artifact_ref")
        if art_ref.is_measured:
            _require_nonempty_str(art_ref.value, "artifact_ref.value")
        object.__setattr__(self, "artifact_ref", art_ref)
        art_dig = _require_optional_reading(self.artifact_digest, "artifact_digest")
        if art_dig.is_measured:
            _require_nonempty_str(art_dig.value, "artifact_digest.value")
        object.__setattr__(self, "artifact_digest", art_dig)
        _require_nonempty_str(self.check_contract_revision, "check_contract_revision")
        _require_nonempty_str(self.check_revision, "check_revision")
        _require_enum(self.verdict, RESULT_VERDICTS, "verdict")
        _require_nonempty_str(self.evidence, "evidence")
        refusals = _require_str_tuple(self.unanswered_filing_refusals, "unanswered_filing_refusals")
        object.__setattr__(self, "unanswered_filing_refusals", refusals)
        prog = _require_optional_reading(self.progress, "progress")
        object.__setattr__(self, "progress", prog)
        usg = _require_optional_reading(self.usage, "usage")
        object.__setattr__(self, "usage", usg)
        _require_enum(self.cause_class, CAUSE_CLASSES, "cause_class")
        validate_utc_timestamp(self.recorded_at, "recorded_at")

        if art_ref.is_measured and not art_dig.is_measured:
            raise ContractRejection(
                "UNVERIFIED_ARTIFACT",
                "artifact_digest",
                "Result %r supplies artifact_ref=%r without a measured artifact_digest"
                % (self.receipt_id, art_ref.value),
                "prevents an unhashed or tampered artifact from passing handoff",
            )
        if self.verdict == "pass":
            _check_result_pass_refusals(self)
            if not art_ref.is_measured or not art_dig.is_measured:
                missing_field = "artifact_ref" if not art_ref.is_measured else "artifact_digest"
                raise ContractRejection(
                    "UNVERIFIED_ARTIFACT",
                    missing_field,
                    "Result %r with verdict='pass' must carry measured artifact_ref and artifact_digest"
                    % self.receipt_id,
                    "prevents landing a passing verdict without a verifiable artifact digest",
                )
            if self.cause_class != "none":
                raise ContractRejection(
                    "VERDICT_CAUSE_CONFLICT",
                    "cause_class",
                    "Result %r with verdict='pass' must use cause_class='none' (got %r)"
                    % (self.receipt_id, self.cause_class),
                    "prevents contradictory pass verdicts carrying a failure cause",
                )

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "receipt_id": self.receipt_id,
            "job": self.job.to_dict(),
            "attempt": self.attempt.to_dict(),
            "sender": self.sender,
            "base_revision": self.base_revision,
            "result_revision": self.result_revision.to_dict(),
            "artifact_ref": self.artifact_ref.to_dict(),
            "artifact_digest": self.artifact_digest.to_dict(),
            "check_contract_revision": self.check_contract_revision,
            "check_revision": self.check_revision,
            "verdict": self.verdict,
            "evidence": self.evidence,
            "unanswered_filing_refusals": list(self.unanswered_filing_refusals),
            "progress": self.progress.to_dict(),
            "usage": self.usage.to_dict(),
            "cause_class": self.cause_class,
            "recorded_at": self.recorded_at,
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Result":
        d = _require_dict(data, "result")
        _check_keys(
            d,
            (
                "schema_version",
                "receipt_id",
                "job",
                "attempt",
                "sender",
                "base_revision",
                "result_revision",
                "artifact_ref",
                "artifact_digest",
                "check_contract_revision",
                "check_revision",
                "verdict",
                "evidence",
                "progress",
                "usage",
                "cause_class",
                "recorded_at",
            ),
            ("unanswered_filing_refusals",),
            "Result",
        )
        _require_schema_version(d["schema_version"])
        job = _with_prefix("job", lambda: JobIdentity.from_dict(d["job"]))
        attempt = _with_prefix("attempt", lambda: AttemptIdentity.from_dict(d["attempt"]))
        return cls(
            schema_version=d["schema_version"],
            receipt_id=d["receipt_id"],
            job=job,
            attempt=attempt,
            sender=d["sender"],
            base_revision=d["base_revision"],
            result_revision=_require_optional_reading(d["result_revision"], "result_revision"),
            artifact_ref=_require_optional_reading(d["artifact_ref"], "artifact_ref"),
            artifact_digest=_require_optional_reading(d["artifact_digest"], "artifact_digest"),
            check_contract_revision=d["check_contract_revision"],
            check_revision=d["check_revision"],
            verdict=d["verdict"],
            evidence=d["evidence"],
            unanswered_filing_refusals=tuple(d.get("unanswered_filing_refusals", ()))
            if isinstance(d.get("unanswered_filing_refusals", ()), list)
            else d.get("unanswered_filing_refusals", ()),
            progress=_require_optional_reading(d["progress"], "progress"),
            usage=_require_optional_reading(d["usage"], "usage"),
            cause_class=d["cause_class"],
            recorded_at=d["recorded_at"],
        )


def validate_offer_for_obligation(
    offer: Offer,
    expected_job: JobIdentity,
    *,
    expected_check_revision: Optional[str] = None,
    expected_source_revision: Optional[str] = None,
) -> None:
    """Validate that an Offer matches the pipeline's current obligation identity, generation and revisions (§6.1)."""
    if not isinstance(offer, Offer):
        raise ContractRejection(
            "INVALID_RECORD",
            "offer",
            "expected an Offer instance",
            "prevents unvalidated objects from taking a job claim",
        )
    if not isinstance(expected_job, JobIdentity):
        raise ContractRejection(
            "INVALID_RECORD",
            "expected_job",
            "expected_job must be a JobIdentity",
            "prevents comparing offers against an untyped obligation",
        )
    if offer.job.logical_key() != expected_job.logical_key():
        raise ContractRejection(
            "JOB_IDENTITY_MISMATCH",
            "job",
            "offer logical job %r does not match expected obligation %r"
            % (offer.job.logical_key(), expected_job.logical_key()),
            "prevents an offer for one pipeline obligation from claiming another",
        )
    if offer.job.generation != expected_job.generation:
        raise ContractRejection(
            "GENERATION_MISMATCH",
            "job.generation",
            "offer generation %d does not match expected generation %d for %s/%s/%s; re-offer the current generation"
            % (offer.job.generation, expected_job.generation, expected_job.project, expected_job.item, expected_job.step),
            "prevents a stale generation offer from claiming the active obligation",
        )
    if expected_source_revision is not None and offer.source_revision != expected_source_revision:
        raise ContractRejection(
            "SOURCE_REVISION_MISMATCH",
            "source_revision",
            "offer source_revision %r does not match required %r; refresh the offer against current source"
            % (offer.source_revision, expected_source_revision),
            "prevents admitting work against a stale source revision",
        )
    if expected_check_revision is not None and offer.acceptance_contract.check_revision != expected_check_revision:
        raise ContractRejection(
            "CHECK_REVISION_MISMATCH",
            "acceptance_contract.check_revision",
            "offer check_revision %r does not match required %r; refresh the acceptance contract"
            % (offer.acceptance_contract.check_revision, expected_check_revision),
            "prevents admitting or verifying work against a stale or swapped check revision",
        )


def validate_placement_for_offer(
    placement: Placement,
    offer: Offer,
    *,
    grant_secret: Optional[bytes] = None,
) -> None:
    """Validate that a Placement matches its Offer, member set, contract revisions and signed Grant (§6.2)."""
    if not isinstance(placement, Placement) or not isinstance(offer, Offer):
        raise ContractRejection(
            "INVALID_RECORD",
            "placement",
            "expected Placement and Offer instances",
            "prevents unvalidated placement or offer records from authorizing a start",
        )
    if placement.attempt.job.logical_key() != offer.job.logical_key():
        raise ContractRejection(
            "JOB_IDENTITY_MISMATCH",
            "attempt.job",
            "placement logical job %r disagrees with offer %r"
            % (placement.attempt.job.logical_key(), offer.job.logical_key()),
            "prevents starting a placement for the wrong obligation",
        )
    if placement.attempt.job.generation != offer.job.generation:
        raise ContractRejection(
            "GENERATION_MISMATCH",
            "attempt.job.generation",
            "placement generation %d disagrees with offer generation %d"
            % (placement.attempt.job.generation, offer.job.generation),
            "prevents launching a stale generation against the current offer",
        )
    if placement.offer_revision != offer.offer_revision:
        raise ContractRejection(
            "OFFER_REVISION_MISMATCH",
            "offer_revision",
            "placement offer_revision %r disagrees with current offer_revision %r"
            % (placement.offer_revision, offer.offer_revision),
            "prevents launching against a superseded offer revision",
        )
    if placement.acceptance_contract.contract_revision != offer.acceptance_contract.contract_revision:
        raise ContractRejection(
            "CONTRACT_REVISION_MISMATCH",
            "acceptance_contract.contract_revision",
            "placement contract_revision %r disagrees with offer contract_revision %r"
            % (placement.acceptance_contract.contract_revision, offer.acceptance_contract.contract_revision),
            "prevents launching with a different acceptance contract than the offer declared",
        )
    if placement.acceptance_contract.check_revision != offer.acceptance_contract.check_revision:
        raise ContractRejection(
            "CHECK_REVISION_MISMATCH",
            "acceptance_contract.check_revision",
            "placement check_revision %r disagrees with offer check_revision %r"
            % (placement.acceptance_contract.check_revision, offer.acceptance_contract.check_revision),
            "prevents launching with a stale or weakened check revision",
        )
    if placement.acceptance_contract.source_revision != offer.source_revision:
        raise ContractRejection(
            "SOURCE_REVISION_MISMATCH",
            "acceptance_contract.source_revision",
            "placement source_revision %r disagrees with offer source_revision %r"
            % (placement.acceptance_contract.source_revision, offer.source_revision),
            "prevents launching against a mismatched source revision",
        )
    allowed_members = {offer.job} | {m.job for m in offer.bundle_members}
    unauthorized = [m for m in placement.member_jobs if m not in allowed_members]
    if unauthorized:
        raise ContractRejection(
            "MEMBER_SET_MISMATCH",
            "member_jobs",
            "placement member_jobs includes unoffered job(s): %r" % (unauthorized,),
            "prevents unoffered or wrong-generation jobs from hitching a ride on an authorized grant",
        )
    if grant_secret is not None:
        verify_grant(placement.grant, grant_secret)


def validate_result_for_placement(
    result: Result,
    placement: Placement,
    *,
    current_contract: Optional[AcceptanceContract] = None,
) -> None:
    """Validate that a Result matches the current Placement's generation, attempt, fencing and contract (§6.4)."""
    if not isinstance(result, Result) or not isinstance(placement, Placement):
        raise ContractRejection(
            "INVALID_RECORD",
            "result",
            "expected Result and Placement instances",
            "prevents unvalidated receipts from mutating lifecycle state",
        )
    if result.job.logical_key() != placement.attempt.job.logical_key():
        raise ContractRejection(
            "JOB_IDENTITY_MISMATCH",
            "job",
            "result logical job %r does not match placement %r"
            % (result.job.logical_key(), placement.attempt.job.logical_key()),
            "prevents a result for one obligation from being applied to another",
        )
    if result.job.generation != placement.attempt.job.generation:
        raise ContractRejection(
            "GENERATION_MISMATCH",
            "job.generation",
            "result generation %d does not match current generation %d; retain as history only"
            % (result.job.generation, placement.attempt.job.generation),
            "prevents a stale-generation result from landing or closing the current obligation",
        )
    if result.attempt.attempt_key != placement.attempt.attempt_key:
        raise ContractRejection(
            "ATTEMPT_MISMATCH",
            "attempt.attempt_key",
            "result attempt_key %r does not match current attempt %r; retain as history only"
            % (result.attempt.attempt_key, placement.attempt.attempt_key),
            "prevents an old or replaced attempt's late result from landing",
        )
    if result.attempt.fencing_key != placement.attempt.fencing_key:
        raise ContractRejection(
            "FENCING_MISMATCH",
            "attempt.fencing_key",
            "result fencing_key %r does not match current fencing_key %r; retain as history only"
            % (result.attempt.fencing_key, placement.attempt.fencing_key),
            "prevents a fenced writer or superseded attempt from mutating state",
        )
    expected = current_contract if current_contract is not None else placement.acceptance_contract
    if result.check_contract_revision != expected.contract_revision:
        raise ContractRejection(
            "CONTRACT_REVISION_MISMATCH",
            "check_contract_revision",
            "result check_contract_revision %r does not match current contract %r; revalidate against current contract"
            % (result.check_contract_revision, expected.contract_revision),
            "prevents a result verified under a superseded or weakened contract from closing the obligation",
        )
    if result.check_revision != expected.check_revision:
        raise ContractRejection(
            "CHECK_REVISION_MISMATCH",
            "check_revision",
            "result check_revision %r does not match current check_revision %r; rerun the current check"
            % (result.check_revision, expected.check_revision),
            "prevents a result checked against a stale or altered test revision from passing",
        )
    if result.verdict == "pass":
        _check_result_pass_refusals(result)
        if result.base_revision != expected.source_revision:
            raise ContractRejection(
                "SOURCE_REVISION_MISMATCH",
                "base_revision",
                "passing result base_revision %r does not match current source_revision %r; rebase and recheck"
                % (result.base_revision, expected.source_revision),
                "prevents landing a result built on an outdated base after main moved",
            )


def allows_landing(
    result: Result,
    placement: Placement,
    *,
    current_contract: Optional[AcceptanceContract] = None,
) -> bool:
    """Return True only when result is authorized for placement/contract and carries a clean pass verdict (§6.4)."""
    validate_result_for_placement(result, placement, current_contract=current_contract)
    return result.verdict == "pass" and not result.unanswered_filing_refusals


def is_semantic_failure(result: Result) -> bool:
    """Return True only for a genuine completed work failure, never COULD_NOT_LOOK, system or check-contract faults."""
    if not isinstance(result, Result):
        raise ContractRejection(
            "INVALID_RECORD",
            "result",
            "expected a Result instance",
            "prevents untyped objects from triggering escalation",
        )
    return result.verdict == "fail" and result.cause_class == "work_failure"
