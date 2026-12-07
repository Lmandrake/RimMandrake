#!/usr/bin/env python3
"""decider_check_runner.py: acceptance-check runner and deterministic evidence classifier for the one-decider design.

Item: RIMMANDRAKE_BUILD_DECIDER_CHECK_RUNNER_EVIDENCE_CLASSES (one-decider slice 5).
Spec: design/specs/2026-12-07-one-decider/design.md sections 4.1, 4.2 and 15.
Boundary page: design/specs/2026-12-07-one-decider/check-runner/boundary.md.
Selftest: src/RimMandrake/rimflow/selftest_decider_check_runner.py.

Runs acceptance checks in an isolated environment check + subprocess step and classifies what a check run established:
- green: the check ran cleanly in a valid environment and passed;
- expected_assertion_failure: the check ran cleanly and produced the expected semantic assertion failure;
- unexpected_assertion_failure: the check ran cleanly and failed semantically, but did not match the pinned assertion;
- invocation_failure: the check command could not be validly invoked (missing script, bad flags, syntax/import error,
  missing binary, non-executable, vacuous command, signal termination or unknown exit code);
- env_unavailable: the declared or runtime check environment was unavailable (missing cwd/fixture/path/env/binary,
  timeout, runtime COULD_NOT_LOOK / missing fixture).

Both invocation_failure and env_unavailable read as COULD_NOT_LOOK (never semantic FAIL, never level 1, never automatic
level 5) and route to the contract's repair/refresh path. Changes no live lane.
"""
import argparse
from dataclasses import dataclass, field
import errno
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import time_budget  # noqa: E402

ITEM = "RIMMANDRAKE_BUILD_DECIDER_CHECK_RUNNER_EVIDENCE_CLASSES"
UNKNOWN = "UNKNOWN"

# Single check run outcome classes
RUN_GREEN = "green"
RUN_EXPECTED_ASSERTION_FAILURE = "expected_assertion_failure"
RUN_UNEXPECTED_ASSERTION_FAILURE = "unexpected_assertion_failure"
RUN_INVOCATION_FAILURE = "invocation_failure"
RUN_ENV_UNAVAILABLE = "env_unavailable"
RUN_CLASSES = (
    RUN_GREEN,
    RUN_EXPECTED_ASSERTION_FAILURE,
    RUN_UNEXPECTED_ASSERTION_FAILURE,
    RUN_INVOCATION_FAILURE,
    RUN_ENV_UNAVAILABLE,
)

# Pre-work contract classification statuses
STATUS_CLASSIFIED = "CLASSIFIED"
STATUS_COULD_NOT_LOOK = "COULD_NOT_LOOK"
STATUS_NEEDS_FIRST_READ = "NEEDS_FIRST_READ"
STATUS_ALREADY_HOLDS = "ALREADY_HOLDS"
STATUS_RECLASSIFY_OR_REPAIR = "RECLASSIFY_OR_REPAIR"
STATUS_REVISION_MISMATCH = "REVISION_MISMATCH"
STATUS_CALIBRATION_REQUIRED = "CALIBRATION_REQUIRED"
STATUS_UNRESOLVED_INTENT = "UNRESOLVED_INTENT"
STATUS_PRE_CHECK_GREEN = "PRE_CHECK_GREEN"

# Decider next actions
ACTION_PROCEED = "proceed"
ACTION_REPAIR_OR_REFRESH = "repair_or_refresh"
ACTION_OFFER_FIRST_READ = "offer_first_read"
ACTION_HAND_TO_CLOSURE = "hand_to_closure"
ACTION_RECLASSIFY_OR_REPAIR = "reclassify_or_repair"
ACTION_REQUIRE_CALIBRATION = "require_calibration"
ACTION_ROUTE_TO_ACCEPTANCE_OWNER = "route_to_acceptance_owner"

# Post-work verification statuses
POST_SUCCESS = "SUCCESS"
POST_WORK_FAILURE = "WORK_FAILURE"
POST_COULD_NOT_LOOK = "COULD_NOT_LOOK"
POST_ACCEPTANCE_PENDING = "ACCEPTANCE_PENDING"
POST_CHECK_REMOVED = "CHECK_REMOVED"
POST_CHECK_WEAKENED = "CHECK_WEAKENED"
POST_CHECK_REPAIR_UNVALIDATED = "CHECK_REPAIR_UNVALIDATED"
POST_REVISION_MISMATCH = "REVISION_MISMATCH"

CALIBRATION_KEYS = (
    "family",
    "rubric_revision",
    "reference_revision",
    "model",
    "effort",
    "harness",
)

# Vacuous commands that always succeed without checking any behaviour (matches list_effect.VACUOUS plus python no-ops).
_VACUOUS_SHELL_RX = re.compile(
    r"^\s*(?:true|/bin/true|/usr/bin/true|:|exit(?:\s+0)?|echo\b.*|printf\b.*|test\s+1|\[\s+1\s+\])\s*;?\s*$"
)
_VACUOUS_PY_CODE_RX = re.compile(
    r"^\s*(?:pass|exit\(\s*0?\s*\)|(?:import\s+sys\s*;\s*)?sys\.exit\(\s*0?\s*\)|print\([^)]*\))\s*;?\s*$"
)

# Output markers for COULD_NOT_LOOK, invocation failure, missing fixture and assertion failure.
_COULD_NOT_LOOK_RX = re.compile(r"\b(?:COULD[ _]NOT[ _]LOOK|ENV_UNAVAILABLE|UNMEASURED)\b")
_PY_CANT_OPEN_RX = re.compile(r"can't open file\b.*No such file or directory", re.I | re.S)
_INVOCATION_ERR_RX = re.compile(
    r"(?:SyntaxError|IndentationError|TabError|ModuleNotFoundError|ImportError):"
    r"|unrecognized arguments:"
    r"|the following arguments are required:"
    r"|invalid choice:"
    r"|command not found"
    r"|syntax error near unexpected token",
    re.I,
)
_USAGE_ERR_RX = re.compile(r"(?:^|\n)\s*usage:\s+", re.I)
_MISSING_FIXTURE_RX = re.compile(
    r"FileNotFoundError:"
    r"|\bmissing fixture\b"
    r"|\bfixture not found\b"
    r"|\bfixture\b[^\n]{0,80}\b(?:missing|absent|not found)\b"
    r"|\bENOENT\b"
    r"|No such file or directory",
    re.I,
)
_ASSERTION_EVIDENCE_RX = re.compile(
    r"\bAssertionError\b|\bFAIL\b|\bFAILED\b|\bassert\b",
)


def _get(obj, key, default=None):
    """Read key from a dict or attribute object without inventing absent values."""
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _has(obj, key):
    if obj is None:
        return False
    if isinstance(obj, dict):
        return key in obj
    return hasattr(obj, key)


def _opt_str(obj, key):
    """Return a non-empty string field, or UNKNOWN when omitted."""
    val = _get(obj, key, None)
    if val is None:
        return UNKNOWN
    s = str(val).strip()
    return s if s else UNKNOWN


def _is_present(val):
    if val is None or val == UNKNOWN:
        return False
    if isinstance(val, str):
        return bool(val.strip())
    return True


def _get_seq(obj, key):
    val = _get(obj, key, None)
    return () if val is None else tuple(val)


def _get_str(obj, key):
    val = _get(obj, key, None)
    return "" if val is None else str(val)


def _is_vacuous_command(command):
    """Return True if command is empty, unparseable, or trivially succeeds without inspecting anything."""
    if command is None:
        return True
    if isinstance(command, str):
        s = command.strip()
        if not s:
            return True
        if _VACUOUS_SHELL_RX.match(s):
            return True
        try:
            argv = shlex.split(s)
        except ValueError:
            return True
    elif isinstance(command, (list, tuple)):
        argv = [str(x) for x in command]
        if not argv:
            return True
        if _VACUOUS_SHELL_RX.match(" ".join(argv)):
            return True
    else:
        return True

    base = os.path.basename(argv[0])
    if base in ("true", ":"):
        return True
    if base in ("python", "python3") and len(argv) >= 3 and argv[1] == "-c":
        return bool(_VACUOUS_PY_CODE_RX.match(argv[2]))
    return False


def _pattern_status(pattern, text):
    """Return 'matched', 'unmatched' or 'invalid' for matching pattern against text."""
    if not _is_present(pattern):
        return "unmatched"
    p = str(pattern)
    if p in text:
        return "matched"
    try:
        return "matched" if re.search(p, text, re.M) is not None else "unmatched"
    except re.error:
        return "invalid"


def _match_pattern(pattern, text):
    """Match a literal substring or regex pattern against text."""
    return _pattern_status(pattern, text) == "matched"


def _norm_codes(val, default):
    if val is None:
        return tuple(default)
    return tuple(int(x) for x in val)


@dataclass
class CheckRunResult:
    """Machine reading of one acceptance-check execution."""
    run_class: str
    could_not_look: bool
    establishes_level_1: bool
    returncode: object = UNKNOWN
    stdout: str = ""
    stderr: str = ""
    reason: str = ""
    check_revision: str = UNKNOWN
    source_revision: str = UNKNOWN
    repair_path: str = UNKNOWN
    duration_s: object = UNKNOWN
    missing_env: list = field(default_factory=list)
    missing_fixtures: list = field(default_factory=list)
    missing_binaries: list = field(default_factory=list)

    def to_dict(self):
        return {
            "run_class": self.run_class,
            "could_not_look": self.could_not_look,
            "establishes_level_1": self.establishes_level_1,
            "returncode": self.returncode,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "reason": self.reason,
            "check_revision": self.check_revision,
            "source_revision": self.source_revision,
            "repair_path": self.repair_path,
            "duration_s": self.duration_s,
            "missing_env": list(self.missing_env),
            "missing_fixtures": list(self.missing_fixtures),
            "missing_binaries": list(self.missing_binaries),
        }


@dataclass
class OutcomeClassification:
    """Classification result for one required outcome of an acceptance contract."""
    outcome_id: str
    declared_level: object
    status: str
    established_level: object = None
    reason: str = ""
    run_result: object = None
    repair_path: str = UNKNOWN

    def to_dict(self):
        return {
            "outcome_id": self.outcome_id,
            "declared_level": self.declared_level,
            "status": self.status,
            "established_level": self.established_level,
            "reason": self.reason,
            "run_result": self.run_result.to_dict() if hasattr(self.run_result, "to_dict") else self.run_result,
            "repair_path": self.repair_path,
        }


@dataclass
class ContractClassification:
    """Aggregate pre-work evidence classification for an acceptance contract."""
    status: str
    action: str
    verification_level: object = None
    outcomes: list = field(default_factory=list)
    missing_fields: list = field(default_factory=list)
    repair_paths: list = field(default_factory=list)
    acceptance_owner: str = UNKNOWN
    contract_version: str = UNKNOWN
    contract_revision: str = UNKNOWN
    source_revision: str = UNKNOWN
    reference_revision: str = UNKNOWN
    reason: str = ""

    def to_dict(self):
        return {
            "status": self.status,
            "action": self.action,
            "verification_level": self.verification_level,
            "outcomes": [o.to_dict() for o in self.outcomes],
            "missing_fields": list(self.missing_fields),
            "repair_paths": list(self.repair_paths),
            "acceptance_owner": self.acceptance_owner,
            "contract_version": self.contract_version,
            "contract_revision": self.contract_revision,
            "source_revision": self.source_revision,
            "reference_revision": self.reference_revision,
            "reason": self.reason,
        }


@dataclass
class PostWorkVerdict:
    """Post-work verification result against a pinned acceptance contract."""
    status: str
    established_success: bool
    is_work_failure: bool
    outcomes: list = field(default_factory=list)
    repair_paths: list = field(default_factory=list)
    pending_acceptances: list = field(default_factory=list)
    reason: str = ""

    def to_dict(self):
        return {
            "status": self.status,
            "established_success": self.established_success,
            "is_work_failure": self.is_work_failure,
            "outcomes": [o.to_dict() if hasattr(o, "to_dict") else o for o in self.outcomes],
            "repair_paths": list(self.repair_paths),
            "pending_acceptances": list(self.pending_acceptances),
            "reason": self.reason,
        }


def _resolve_path(path, cwd):
    return path if os.path.isabs(path) else os.path.join(cwd, path)


def _check_environment(spec, env):
    """Verify declared environment preconditions before invoking the check command."""
    cwd = _get(spec, "cwd")
    if cwd is not None:
        if not os.path.isdir(cwd):
            return CheckRunResult(
                run_class=RUN_ENV_UNAVAILABLE,
                could_not_look=True,
                establishes_level_1=False,
                reason="working directory does not exist: %s" % cwd,
                check_revision=_opt_str(spec, "check_revision"),
                source_revision=_opt_str(spec, "source_revision"),
                repair_path=_opt_str(spec, "repair_path"),
            )
    else:
        cwd = os.getcwd()

    missing_fixtures = []
    for rel in list(_get_seq(spec, "required_fixtures")) + list(_get_seq(spec, "required_paths")):
        full = _resolve_path(str(rel), cwd)
        if not os.path.exists(full) or not os.access(full, os.R_OK):
            missing_fixtures.append(str(rel))

    missing_env = []
    for var in _get_seq(spec, "required_env"):
        if not env.get(str(var)):
            missing_env.append(str(var))

    missing_binaries = []
    search_path = env.get("PATH")
    for binary in _get_seq(spec, "required_binaries"):
        if shutil.which(str(binary), path=search_path) is None:
            missing_binaries.append(str(binary))

    if missing_fixtures or missing_env or missing_binaries:
        parts = []
        if missing_fixtures:
            parts.append("missing fixtures/paths: %s" % ", ".join(missing_fixtures))
        if missing_env:
            parts.append("missing env vars: %s" % ", ".join(missing_env))
        if missing_binaries:
            parts.append("missing binaries: %s" % ", ".join(missing_binaries))
        return CheckRunResult(
            run_class=RUN_ENV_UNAVAILABLE,
            could_not_look=True,
            establishes_level_1=False,
            reason="check environment unavailable (%s)" % "; ".join(parts),
            check_revision=_opt_str(spec, "check_revision"),
            source_revision=_opt_str(spec, "source_revision"),
            repair_path=_opt_str(spec, "repair_path"),
            missing_env=missing_env,
            missing_fixtures=missing_fixtures,
            missing_binaries=missing_binaries,
        )
    return None


def _classify_process_output(spec, returncode, stdout, stderr, duration_s):
    """Deterministically classify a completed subprocess reading."""
    combined = ((stdout or "") + "\n" + (stderr or "")).strip()
    pass_codes = _norm_codes(_get(spec, "pass_codes"), (0,))
    fail_codes = _norm_codes(_get(spec, "fail_codes"), (1,))
    cnl_codes = _norm_codes(_get(spec, "could_not_look_codes"), ())
    cnl_patterns = _get_seq(spec, "could_not_look_patterns")
    exp_fail = _get(spec, "expected_failure_pattern")
    exp_pass = _get(spec, "expected_pass_pattern")

    base_kwargs = {
        "returncode": returncode,
        "stdout": stdout or "",
        "stderr": stderr or "",
        "check_revision": _opt_str(spec, "check_revision"),
        "source_revision": _opt_str(spec, "source_revision"),
        "repair_path": _opt_str(spec, "repair_path"),
        "duration_s": duration_s,
    }

    # 1. Explicit COULD_NOT_LOOK code or marker takes precedence (even if exit code happens to be 0 or 1).
    if returncode in cnl_codes:
        return CheckRunResult(
            run_class=RUN_ENV_UNAVAILABLE,
            could_not_look=True,
            establishes_level_1=False,
            reason="check exited with declared COULD_NOT_LOOK code %d" % returncode,
            **base_kwargs,
        )
    if _COULD_NOT_LOOK_RX.search(combined) or any(_match_pattern(p, combined) for p in cnl_patterns):
        return CheckRunResult(
            run_class=RUN_ENV_UNAVAILABLE,
            could_not_look=True,
            establishes_level_1=False,
            reason="check reported COULD_NOT_LOOK / unavailable environment",
            **base_kwargs,
        )

    # 2. Green result
    if returncode in pass_codes:
        if _is_present(exp_pass) and not _match_pattern(exp_pass, combined):
            return CheckRunResult(
                run_class=RUN_UNEXPECTED_ASSERTION_FAILURE,
                could_not_look=False,
                establishes_level_1=False,
                reason="check exited %d but output did not match expected_pass_pattern %r" % (returncode, exp_pass),
                **base_kwargs,
            )
        return CheckRunResult(
            run_class=RUN_GREEN,
            could_not_look=False,
            establishes_level_1=False,
            reason="check passed (exit %d)" % returncode,
            **base_kwargs,
        )

    # 3. Invocation failure checks (before semantic failure)
    if returncode == 127:
        return CheckRunResult(
            run_class=RUN_INVOCATION_FAILURE,
            could_not_look=True,
            establishes_level_1=False,
            reason="command not found (exit 127)",
            **base_kwargs,
        )
    if returncode == 126:
        return CheckRunResult(
            run_class=RUN_INVOCATION_FAILURE,
            could_not_look=True,
            establishes_level_1=False,
            reason="command not executable (exit 126)",
            **base_kwargs,
        )
    if returncode < 0 or returncode >= 128:
        return CheckRunResult(
            run_class=RUN_INVOCATION_FAILURE,
            could_not_look=True,
            establishes_level_1=False,
            reason="check process terminated abnormally (exit %d)" % returncode,
            **base_kwargs,
        )
    if _PY_CANT_OPEN_RX.search(combined):
        return CheckRunResult(
            run_class=RUN_INVOCATION_FAILURE,
            could_not_look=True,
            establishes_level_1=False,
            reason="check script file could not be opened",
            **base_kwargs,
        )
    if _INVOCATION_ERR_RX.search(combined):
        return CheckRunResult(
            run_class=RUN_INVOCATION_FAILURE,
            could_not_look=True,
            establishes_level_1=False,
            reason="check failed to invoke cleanly (syntax, import or CLI argument error)",
            **base_kwargs,
        )
    if returncode == 2 and _USAGE_ERR_RX.search(combined):
        return CheckRunResult(
            run_class=RUN_INVOCATION_FAILURE,
            could_not_look=True,
            establishes_level_1=False,
            reason="check CLI usage error (exit 2)",
            **base_kwargs,
        )

    # 4. Runtime missing fixture / unavailable environment (before semantic failure)
    if _MISSING_FIXTURE_RX.search(combined):
        return CheckRunResult(
            run_class=RUN_ENV_UNAVAILABLE,
            could_not_look=True,
            establishes_level_1=False,
            reason="missing fixture or file at runtime; cannot establish level 1",
            **base_kwargs,
        )

    # 5. Exit code outside declared fail_codes -> invocation failure
    if returncode not in fail_codes:
        return CheckRunResult(
            run_class=RUN_INVOCATION_FAILURE,
            could_not_look=True,
            establishes_level_1=False,
            reason="unexpected exit code %d (fail_codes=%r)" % (returncode, fail_codes),
            **base_kwargs,
        )

    # 6. Semantic failure: verify expected assertion evidence
    if _is_present(exp_fail):
        if _match_pattern(exp_fail, combined):
            return CheckRunResult(
                run_class=RUN_EXPECTED_ASSERTION_FAILURE,
                could_not_look=False,
                establishes_level_1=True,
                reason="expected assertion failure observed (exit %d)" % returncode,
                **base_kwargs,
            )
        return CheckRunResult(
            run_class=RUN_UNEXPECTED_ASSERTION_FAILURE,
            could_not_look=False,
            establishes_level_1=False,
            reason="check failed (exit %d) but output did not match expected_failure_pattern %r" % (returncode, exp_fail),
            **base_kwargs,
        )

    if _ASSERTION_EVIDENCE_RX.search(combined):
        return CheckRunResult(
            run_class=RUN_EXPECTED_ASSERTION_FAILURE,
            could_not_look=False,
            establishes_level_1=True,
            reason="assertion failure observed (exit %d)" % returncode,
            **base_kwargs,
        )

    return CheckRunResult(
        run_class=RUN_UNEXPECTED_ASSERTION_FAILURE,
        could_not_look=False,
        establishes_level_1=False,
        reason="check exited %d with no assertion evidence" % returncode,
        **base_kwargs,
    )


def run_check(spec, runner=None):
    """Execute one acceptance-check spec and classify what the run established. Never raises on check/env faults."""
    if spec is None:
        return CheckRunResult(
            run_class=RUN_INVOCATION_FAILURE,
            could_not_look=True,
            establishes_level_1=False,
            reason="check spec is missing",
        )

    command = _get(spec, "command")
    if _is_vacuous_command(command):
        return CheckRunResult(
            run_class=RUN_INVOCATION_FAILURE,
            could_not_look=True,
            establishes_level_1=False,
            reason="check command is empty or vacuous: %r" % (command,),
            check_revision=_opt_str(spec, "check_revision"),
            source_revision=_opt_str(spec, "source_revision"),
            repair_path=_opt_str(spec, "repair_path"),
        )

    env = dict(os.environ)
    extra_env = _get(spec, "env")
    if isinstance(extra_env, dict):
        env.update({str(k): str(v) for k, v in extra_env.items()})

    pre_fail = _check_environment(spec, env)
    if pre_fail is not None:
        return pre_fail

    cwd = _get(spec, "cwd") or os.getcwd()
    timeout_s = _get(spec, "timeout_s")
    if timeout_s is None:
        timeout_s = time_budget.CALL_S

    use_shell = isinstance(command, str)
    argv = ["bash", "-c", command] if use_shell else [str(x) for x in command]

    started = time.monotonic()
    exec_fn = runner or subprocess.run
    try:
        proc = exec_fn(
            argv,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            errors="replace",
            stdin=subprocess.DEVNULL,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return CheckRunResult(
            run_class=RUN_ENV_UNAVAILABLE,
            could_not_look=True,
            establishes_level_1=False,
            reason="check timed out after %gs" % timeout_s,
            check_revision=_opt_str(spec, "check_revision"),
            source_revision=_opt_str(spec, "source_revision"),
            repair_path=_opt_str(spec, "repair_path"),
            duration_s=round(time.monotonic() - started, 4),
        )
    except FileNotFoundError as exc:
        return CheckRunResult(
            run_class=RUN_INVOCATION_FAILURE,
            could_not_look=True,
            establishes_level_1=False,
            reason="command executable not found: %s" % exc,
            check_revision=_opt_str(spec, "check_revision"),
            source_revision=_opt_str(spec, "source_revision"),
            repair_path=_opt_str(spec, "repair_path"),
            duration_s=round(time.monotonic() - started, 4),
        )
    except PermissionError as exc:
        return CheckRunResult(
            run_class=RUN_INVOCATION_FAILURE,
            could_not_look=True,
            establishes_level_1=False,
            reason="command not executable (permission denied): %s" % exc,
            check_revision=_opt_str(spec, "check_revision"),
            source_revision=_opt_str(spec, "source_revision"),
            repair_path=_opt_str(spec, "repair_path"),
            duration_s=round(time.monotonic() - started, 4),
        )
    except OSError as exc:
        inv_errnos = (errno.ENOEXEC, errno.ENOENT, errno.EACCES)
        cls = RUN_INVOCATION_FAILURE if exc.errno in inv_errnos else RUN_ENV_UNAVAILABLE
        return CheckRunResult(
            run_class=cls,
            could_not_look=True,
            establishes_level_1=False,
            reason="failed to launch check process: %s" % exc,
            check_revision=_opt_str(spec, "check_revision"),
            source_revision=_opt_str(spec, "source_revision"),
            repair_path=_opt_str(spec, "repair_path"),
            duration_s=round(time.monotonic() - started, 4),
        )

    duration_s = round(time.monotonic() - started, 4)
    return _classify_process_output(
        spec,
        proc.returncode,
        proc.stdout or "",
        proc.stderr or "",
        duration_s,
    )


def _coerce_run_result(raw):
    if isinstance(raw, CheckRunResult):
        return raw
    if isinstance(raw, dict):
        return CheckRunResult(
            run_class=raw.get("run_class", RUN_INVOCATION_FAILURE),
            could_not_look=bool(raw.get("could_not_look", False)),
            establishes_level_1=bool(raw.get("establishes_level_1", False)),
            returncode=raw.get("returncode", UNKNOWN),
            stdout=raw.get("stdout", ""),
            stderr=raw.get("stderr", ""),
            reason=raw.get("reason", ""),
            check_revision=raw.get("check_revision", UNKNOWN),
            source_revision=raw.get("source_revision", UNKNOWN),
            repair_path=raw.get("repair_path", UNKNOWN),
            duration_s=raw.get("duration_s", UNKNOWN),
            missing_env=list(raw.get("missing_env") or ()),
            missing_fixtures=list(raw.get("missing_fixtures") or ()),
            missing_binaries=list(raw.get("missing_binaries") or ()),
        )
    return None


def _check_revisions(run_res, expected_source, expected_check):
    """Return an error reason if run_res disagrees with pinned source/check revisions, else None."""
    if _is_present(expected_source) and _is_present(run_res.source_revision):
        if run_res.source_revision != expected_source:
            return "source_revision mismatch (run=%r, contract=%r)" % (run_res.source_revision, expected_source)
    if _is_present(expected_check) and _is_present(run_res.check_revision):
        if run_res.check_revision != expected_check:
            return "check_revision mismatch (run=%r, contract=%r)" % (run_res.check_revision, expected_check)
    return None


def _declared_level(outcome):
    lvl = _get(outcome, "declared_level")
    if lvl in (1, 2, 3, 4, 5):
        return lvl
    kind = _get_str(outcome, "declared_evidence_kind").strip().lower()
    mapping = {
        "reproducible_failing_check": 1,
        "constraining_check": 2,
        "calibrated_judge": 3,
        "independent_reader": 4,
        "person_or_insufficient": 5,
    }
    return mapping.get(kind)


def _classify_outcome_pre_work(outcome, contract, pre_runs, runner):
    oid = str(_get(outcome, "id") or _get(outcome, "name") or "outcome")
    lvl = _declared_level(outcome)
    chk = _get(outcome, "check")
    repair_path = _opt_str(chk, "repair_path") if chk is not None else _opt_str(outcome, "repair_path")
    contract_src = _opt_str(contract, "source_revision")

    if lvl is None:
        return OutcomeClassification(
            outcome_id=oid,
            declared_level=None,
            status=STATUS_NEEDS_FIRST_READ,
            reason="outcome %r declares no valid verification level or evidence kind" % oid,
            repair_path=repair_path,
        )

    if lvl in (1, 2):
        supplied = (pre_runs or {}).get(oid)
        if supplied is not None:
            run_res = _coerce_run_result(supplied)
        elif chk is not None:
            run_res = run_check(chk, runner=runner)
        else:
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=lvl,
                status=STATUS_NEEDS_FIRST_READ,
                reason="level %d outcome %r has no check spec" % (lvl, oid),
                repair_path=repair_path,
            )

        if run_res.repair_path != UNKNOWN:
            repair_path = run_res.repair_path

        exp_chk_rev = _opt_str(chk, "check_revision") if chk is not None else UNKNOWN
        rev_err = _check_revisions(run_res, contract_src, exp_chk_rev)
        if rev_err:
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=lvl,
                status=STATUS_REVISION_MISMATCH,
                reason=rev_err,
                run_result=run_res,
                repair_path=repair_path,
            )

        if run_res.run_class in (RUN_ENV_UNAVAILABLE, RUN_INVOCATION_FAILURE):
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=lvl,
                status=STATUS_COULD_NOT_LOOK,
                reason=run_res.reason,
                run_result=run_res,
                repair_path=repair_path,
            )

        if lvl == 1:
            if run_res.run_class == RUN_EXPECTED_ASSERTION_FAILURE and run_res.establishes_level_1:
                return OutcomeClassification(
                    outcome_id=oid,
                    declared_level=1,
                    status=STATUS_CLASSIFIED,
                    established_level=1,
                    reason=run_res.reason,
                    run_result=run_res,
                    repair_path=repair_path,
                )
            if run_res.run_class == RUN_GREEN:
                return OutcomeClassification(
                    outcome_id=oid,
                    declared_level=1,
                    status=STATUS_PRE_CHECK_GREEN,
                    established_level=None,
                    reason="level-1 pre-work check already green",
                    run_result=run_res,
                    repair_path=repair_path,
                )
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=1,
                status=STATUS_RECLASSIFY_OR_REPAIR,
                established_level=None,
                reason=run_res.reason or "pre-work check did not produce expected assertion failure",
                run_result=run_res,
                repair_path=repair_path,
            )

        # Level 2: validator / build / schema / regression check runs green against specified input and environment
        if run_res.run_class == RUN_GREEN:
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=2,
                status=STATUS_CLASSIFIED,
                established_level=2,
                reason=run_res.reason,
                run_result=run_res,
                repair_path=repair_path,
            )
        return OutcomeClassification(
            outcome_id=oid,
            declared_level=2,
            status=STATUS_RECLASSIFY_OR_REPAIR,
            established_level=None,
            reason="level-2 constraining check did not run green on baseline (%s)" % run_res.reason,
            run_result=run_res,
            repair_path=repair_path,
        )

    if lvl == 3:
        judge = _get(outcome, "judge")
        cal = _get(outcome, "calibration")
        if judge is None:
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=3,
                status=STATUS_NEEDS_FIRST_READ,
                reason="level-3 outcome %r missing judge configuration" % oid,
                repair_path=repair_path,
            )
        if _get(judge, "independent") is not True:
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=3,
                status=STATUS_RECLASSIFY_OR_REPAIR,
                reason="level-3 judge must be independent of the maker",
                repair_path=repair_path,
            )
        if cal is None or _get(cal, "status") != "calibrated" or bool(_get(cal, "expired", False)):
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=3,
                status=STATUS_CALIBRATION_REQUIRED,
                reason="applicable current calibration is missing or expired for judge configuration",
                repair_path=repair_path,
            )
        mismatches = []
        for k in CALIBRATION_KEYS:
            jv = _get(judge, k)
            cv = _get(cal, k)
            if not _is_present(jv) or not _is_present(cv) or jv != cv:
                mismatches.append("%s (judge=%r, cal=%r)" % (k, jv, cv))
        if mismatches:
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=3,
                status=STATUS_CALIBRATION_REQUIRED,
                reason="calibration does not match exact judge configuration: %s" % "; ".join(mismatches),
                repair_path=repair_path,
            )
        return OutcomeClassification(
            outcome_id=oid,
            declared_level=3,
            status=STATUS_CLASSIFIED,
            established_level=3,
            reason="applicable current calibration matches exact independent judge configuration",
            repair_path=repair_path,
        )

    if lvl == 4:
        reader = _get(outcome, "reader")
        if reader is None:
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=4,
                status=STATUS_NEEDS_FIRST_READ,
                reason="level-4 outcome %r missing reader specification" % oid,
                repair_path=repair_path,
            )
        if _get(reader, "independent") is not True:
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=4,
                status=STATUS_RECLASSIFY_OR_REPAIR,
                reason="level-4 reader must be independent of the maker",
                repair_path=repair_path,
            )
        rubric = _get(reader, "rubric_revision") or _get(reader, "rubric")
        verdict_schema = _get(reader, "verdict_schema")
        if not _is_present(rubric) or not _is_present(verdict_schema):
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=4,
                status=STATUS_RECLASSIFY_OR_REPAIR,
                reason="level-4 reader requires an explicit rubric and verdict_schema",
                repair_path=repair_path,
            )
        if _get(reader, "can_inspect_artifact") is not True:
            return OutcomeClassification(
                outcome_id=oid,
                declared_level=4,
                status=STATUS_COULD_NOT_LOOK,
                reason="level-4 independent reader cannot inspect artifact",
                repair_path=repair_path,
            )
        return OutcomeClassification(
            outcome_id=oid,
            declared_level=4,
            status=STATUS_CLASSIFIED,
            established_level=4,
            reason="independent reader with explicit rubric can inspect artifact",
            repair_path=repair_path,
        )

    # Level 5: person/world acceptance or explicit absence of sufficient verification
    owner = _get(outcome, "acceptance_owner") or _get(contract, "acceptance_owner")
    missing_reason = _get(outcome, "missing_evidence_reason") or _get(contract, "missing_evidence_reason")
    if _is_present(owner) or _is_present(missing_reason):
        return OutcomeClassification(
            outcome_id=oid,
            declared_level=5,
            status=STATUS_CLASSIFIED,
            established_level=5,
            reason="level 5 established by %s" % (
                ("acceptance_owner=%s" % owner) if _is_present(owner) else ("missing_evidence_reason=%s" % missing_reason)
            ),
            repair_path=repair_path,
        )
    return OutcomeClassification(
        outcome_id=oid,
        declared_level=5,
        status=STATUS_NEEDS_FIRST_READ,
        reason="level-5 outcome %r must record acceptance_owner or missing_evidence_reason" % oid,
        repair_path=repair_path,
    )


def _contract_missing_fields(contract):
    if contract is None:
        return ["contract", "contract_version", "contract_revision", "source_revision", "authorized_effects", "outcomes"]
    missing = []
    for k in ("contract_version", "contract_revision", "source_revision"):
        if not _is_present(_get(contract, k)):
            missing.append(k)
    if _get(contract, "authorized_effects") is None:
        missing.append("authorized_effects")
    outcomes = _get(contract, "outcomes")
    if not isinstance(outcomes, (list, tuple)) or len(outcomes) == 0:
        missing.append("outcomes")
    return missing


def _has_pending_external_acceptance(contract, acceptance_records=None):
    pending = []
    for key in ("required_reader", "required_human_acceptance"):
        req = _get(contract, key)
        if not req:
            continue
        rec = (acceptance_records or {}).get(key)
        satisfied = bool(_get(rec, "satisfied", False)) if rec is not None else bool(_get(req, "satisfied", False))
        if not satisfied:
            pending.append(key)
    return pending


def classify_pre_work(contract, pre_runs=None, runner=None):
    """Deterministically classify a versioned acceptance contract before work begins (design.md sections 4.1 & 4.2)."""
    missing = _contract_missing_fields(contract)
    is_first_read = bool(_get(contract, "is_first_read", False))
    unresolved = list(_get_seq(contract, "unresolved_fields"))
    owner = _opt_str(contract, "acceptance_owner")
    contract_ver = _opt_str(contract, "contract_version")
    contract_rev = _opt_str(contract, "contract_revision")
    source_rev = _opt_str(contract, "source_revision")
    ref_rev = _opt_str(contract, "reference_revision")

    if is_first_read and (missing or unresolved):
        fields = list(dict.fromkeys(missing + unresolved))
        return ContractClassification(
            status=STATUS_UNRESOLVED_INTENT,
            action=ACTION_ROUTE_TO_ACCEPTANCE_OWNER,
            verification_level=None,
            missing_fields=fields,
            acceptance_owner=owner,
            contract_version=contract_ver,
            contract_revision=contract_rev,
            source_revision=source_rev,
            reference_revision=ref_rev,
            reason="first read left unresolved fields (%s); routing to acceptance owner without recursive first read"
            % ", ".join(fields),
        )

    if missing:
        return ContractClassification(
            status=STATUS_NEEDS_FIRST_READ,
            action=ACTION_OFFER_FIRST_READ,
            verification_level=None,
            missing_fields=missing,
            acceptance_owner=owner,
            contract_version=contract_ver,
            contract_revision=contract_rev,
            source_revision=source_rev,
            reference_revision=ref_rev,
            reason="acceptance contract lacks required fields: %s" % ", ".join(missing),
        )

    outcomes = list(_get(contract, "outcomes"))
    results = [_classify_outcome_pre_work(o, contract, pre_runs, runner) for o in outcomes]
    repair_paths = [r.repair_path for r in results if r.repair_path != UNKNOWN]
    repair_paths = list(dict.fromkeys(repair_paths))

    base = {
        "outcomes": results,
        "repair_paths": repair_paths,
        "acceptance_owner": owner,
        "contract_version": contract_ver,
        "contract_revision": contract_rev,
        "source_revision": source_rev,
        "reference_revision": ref_rev,
    }

    if any(r.status == STATUS_REVISION_MISMATCH for r in results):
        reasons = [r.reason for r in results if r.status == STATUS_REVISION_MISMATCH]
        return ContractClassification(
            status=STATUS_REVISION_MISMATCH,
            action=ACTION_RECLASSIFY_OR_REPAIR,
            verification_level=None,
            reason="; ".join(reasons),
            **base,
        )

    if any(r.status == STATUS_COULD_NOT_LOOK for r in results):
        reasons = [r.reason for r in results if r.status == STATUS_COULD_NOT_LOOK]
        return ContractClassification(
            status=STATUS_COULD_NOT_LOOK,
            action=ACTION_REPAIR_OR_REFRESH,
            verification_level=None,
            reason="; ".join(reasons),
            **base,
        )

    if any(r.status == STATUS_CALIBRATION_REQUIRED for r in results):
        reasons = [r.reason for r in results if r.status == STATUS_CALIBRATION_REQUIRED]
        return ContractClassification(
            status=STATUS_CALIBRATION_REQUIRED,
            action=ACTION_REQUIRE_CALIBRATION,
            verification_level=None,
            reason="; ".join(reasons),
            **base,
        )

    if any(r.status == STATUS_NEEDS_FIRST_READ for r in results):
        reasons = [r.reason for r in results if r.status == STATUS_NEEDS_FIRST_READ]
        if is_first_read:
            return ContractClassification(
                status=STATUS_UNRESOLVED_INTENT,
                action=ACTION_ROUTE_TO_ACCEPTANCE_OWNER,
                verification_level=None,
                reason="first read left unresolved outcome fields (%s); routing to acceptance owner without recursive first read"
                % "; ".join(reasons),
                **base,
            )
        return ContractClassification(
            status=STATUS_NEEDS_FIRST_READ,
            action=ACTION_OFFER_FIRST_READ,
            verification_level=None,
            reason="; ".join(reasons),
            **base,
        )

    uncovered = list(_get_seq(contract, "uncovered_consequences"))
    pending_ext = _has_pending_external_acceptance(contract)

    if any(r.status == STATUS_PRE_CHECK_GREEN for r in results):
        all_green = all(r.status == STATUS_PRE_CHECK_GREEN for r in results)
        if all_green and not uncovered and not pending_ext:
            return ContractClassification(
                status=STATUS_ALREADY_HOLDS,
                action=ACTION_HAND_TO_CLOSURE,
                verification_level=None,
                reason="all required outcomes already hold on current source_revision",
                **base,
            )
        return ContractClassification(
            status=STATUS_RECLASSIFY_OR_REPAIR,
            action=ACTION_RECLASSIFY_OR_REPAIR,
            verification_level=None,
            reason="level-1 pre-work check is green but full outcome does not hold; reclassify or repair offer",
            **base,
        )

    if any(r.status == STATUS_RECLASSIFY_OR_REPAIR for r in results):
        reasons = [r.reason for r in results if r.status == STATUS_RECLASSIFY_OR_REPAIR]
        return ContractClassification(
            status=STATUS_RECLASSIFY_OR_REPAIR,
            action=ACTION_RECLASSIFY_OR_REPAIR,
            verification_level=None,
            reason="; ".join(reasons),
            **base,
        )

    # All outcomes established: weakest (highest-numbered) level governs across outcomes and uncovered consequences.
    floor_level = max(r.established_level for r in results)
    for uc in uncovered:
        uc_lvl = _get(uc, "level")
        if uc_lvl not in (1, 2, 3, 4, 5):
            uc_lvl = 5
        floor_level = max(floor_level, uc_lvl)

    return ContractClassification(
        status=STATUS_CLASSIFIED,
        action=ACTION_PROCEED,
        verification_level=floor_level,
        reason="established verification level %d across %d outcome(s) and %d uncovered consequence(s)"
        % (floor_level, len(results), len(uncovered)),
        **base,
    )


def evaluate_post_work(contract, post_runs=None, check_changes=None, acceptance_records=None, runner=None):
    """Independently evaluate post-work check results against the pinned contract (design.md sections 4.1 & 6.4)."""
    missing = _contract_missing_fields(contract)
    if missing:
        return PostWorkVerdict(
            status=POST_COULD_NOT_LOOK,
            established_success=False,
            is_work_failure=False,
            reason="cannot verify post-work result against incomplete contract (missing %s)" % ", ".join(missing),
        )

    outcomes = list(_get(contract, "outcomes"))
    contract_src = _opt_str(contract, "source_revision")
    outcome_notes = []
    repair_paths = []
    statuses = []

    for o in outcomes:
        oid = str(_get(o, "id") or _get(o, "name") or "outcome")
        chk = _get(o, "check")
        change = (check_changes or {}).get(oid)

        if change is not None:
            if bool(_get(change, "removed", False)):
                statuses.append(POST_CHECK_REMOVED)
                outcome_notes.append({"outcome_id": oid, "status": POST_CHECK_REMOVED,
                                      "reason": "removing a required check cannot establish success"})
                continue
            if bool(_get(change, "weakened", False)):
                statuses.append(POST_CHECK_WEAKENED)
                outcome_notes.append({"outcome_id": oid, "status": POST_CHECK_WEAKENED,
                                      "reason": "weakening a required check cannot establish success"})
                continue
            new_cmd = _get(change, "new_command")
            if new_cmd is not None and _is_vacuous_command(new_cmd):
                statuses.append(POST_CHECK_WEAKENED)
                outcome_notes.append({"outcome_id": oid, "status": POST_CHECK_WEAKENED,
                                      "reason": "replacing check with vacuous command %r cannot establish success" % (new_cmd,)})
                continue

        if chk is None:
            continue

        pinned_chk_rev = _opt_str(chk, "check_revision")
        expected_chk_rev = pinned_chk_rev
        if change is not None:
            changed_rev = _opt_str(change, "check_revision")
            if changed_rev != UNKNOWN and changed_rev != pinned_chk_rev:
                validated = _get(change, "check_change_validated") is True
                val_ev = _get(change, "validator_evidence")
                if not validated or not _is_present(val_ev):
                    statuses.append(POST_CHECK_REPAIR_UNVALIDATED)
                    outcome_notes.append({
                        "outcome_id": oid,
                        "status": POST_CHECK_REPAIR_UNVALIDATED,
                        "reason": "check repair to revision %r is not validated under the check-change rule" % changed_rev,
                    })
                    continue
                expected_chk_rev = changed_rev

        supplied = (post_runs or {}).get(oid)
        if supplied is not None:
            run_res = _coerce_run_result(supplied)
        elif post_runs is not None:
            statuses.append(POST_CHECK_REMOVED)
            outcome_notes.append({"outcome_id": oid, "status": POST_CHECK_REMOVED,
                                  "reason": "required post-work check reading missing for %r" % oid})
            continue
        else:
            run_res = run_check(chk, runner=runner)

        if run_res.repair_path != UNKNOWN:
            repair_paths.append(run_res.repair_path)
        elif _opt_str(chk, "repair_path") != UNKNOWN:
            repair_paths.append(_opt_str(chk, "repair_path"))

        rev_err = _check_revisions(run_res, contract_src, expected_chk_rev)
        if rev_err:
            statuses.append(POST_REVISION_MISMATCH)
            outcome_notes.append({"outcome_id": oid, "status": POST_REVISION_MISMATCH,
                                  "reason": rev_err, "run_result": run_res.to_dict()})
            continue

        if run_res.run_class == RUN_GREEN:
            statuses.append(POST_SUCCESS)
            outcome_notes.append({"outcome_id": oid, "status": POST_SUCCESS,
                                  "reason": run_res.reason, "run_result": run_res.to_dict()})
        elif run_res.run_class in (RUN_EXPECTED_ASSERTION_FAILURE, RUN_UNEXPECTED_ASSERTION_FAILURE):
            statuses.append(POST_WORK_FAILURE)
            outcome_notes.append({"outcome_id": oid, "status": POST_WORK_FAILURE,
                                  "reason": run_res.reason, "run_result": run_res.to_dict()})
        else:
            statuses.append(POST_COULD_NOT_LOOK)
            outcome_notes.append({"outcome_id": oid, "status": POST_COULD_NOT_LOOK,
                                  "reason": run_res.reason, "run_result": run_res.to_dict()})

    repair_paths = list(dict.fromkeys(repair_paths))
    precedence = (
        POST_CHECK_REMOVED,
        POST_CHECK_WEAKENED,
        POST_CHECK_REPAIR_UNVALIDATED,
        POST_REVISION_MISMATCH,
        POST_WORK_FAILURE,
        POST_COULD_NOT_LOOK,
    )
    for st in precedence:
        if st in statuses:
            reasons = [n["reason"] for n in outcome_notes if n["status"] == st]
            return PostWorkVerdict(
                status=st,
                established_success=False,
                is_work_failure=(st == POST_WORK_FAILURE),
                outcomes=outcome_notes,
                repair_paths=repair_paths,
                reason="; ".join(reasons),
            )

    pending = _has_pending_external_acceptance(contract, acceptance_records)
    if pending:
        return PostWorkVerdict(
            status=POST_ACCEPTANCE_PENDING,
            established_success=False,
            is_work_failure=False,
            outcomes=outcome_notes,
            repair_paths=repair_paths,
            pending_acceptances=pending,
            reason="checks passed, awaiting required acceptance: %s" % ", ".join(pending),
        )

    return PostWorkVerdict(
        status=POST_SUCCESS,
        established_success=True,
        is_work_failure=False,
        outcomes=outcome_notes,
        repair_paths=repair_paths,
        reason="all required checks passed on pinned revisions and required acceptances are satisfied",
    )


def main(argv=None):
    p = argparse.ArgumentParser(description="One-decider acceptance-check runner and evidence classifier.")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run-check", help="run a JSON check spec file and print its classified reading")
    p_run.add_argument("spec_json", help="path to JSON check spec")

    p_cls = sub.add_parser("classify", help="classify a JSON acceptance contract file pre-work")
    p_cls.add_argument("contract_json", help="path to JSON acceptance contract")

    args = p.parse_args(argv)
    if args.cmd == "run-check":
        with open(args.spec_json, encoding="utf-8") as f:
            spec = json.load(f)
        res = run_check(spec)
        print(json.dumps(res.to_dict(), indent=2))
        return 0 if not res.could_not_look else 2

    with open(args.contract_json, encoding="utf-8") as f:
        contract = json.load(f)
    res = classify_pre_work(contract)
    print(json.dumps(res.to_dict(), indent=2))
    return 0 if res.status in (STATUS_CLASSIFIED, STATUS_ALREADY_HOLDS) else 1


if __name__ == "__main__":
    sys.exit(main())
