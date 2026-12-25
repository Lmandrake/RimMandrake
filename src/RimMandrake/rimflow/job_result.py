#!/usr/bin/env python3
"""job_result.py - check a job's result or component record against fixed lists and binding language; read without ever refusing.

    python3 src/RimMandrake/rimflow/job_result.py check <file> [--repo <clone>]
    python3 src/RimMandrake/rimflow/job_result.py read <file> [--classify]
    python3 src/RimMandrake/rimflow/job_result.py check-record --kind <handoff|end|status_line|wait_reason> --json <obj>

Design: design/specs/2026-12-07-one-decider/result_template.md,
design/specs/2026-12-07-one-decider/tickets.md (RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END), and
design/RimMandrake/standing_rulings.md §A record that a pipeline component writes stands alone
(RIMMANDRAKE_PUT_COMPONENT_RECORDS_THROUGH_BINDING_LANGUAGE_CHECK).
Boundary pages: design/specs/2026-12-07-one-decider/job_result_boundary.md and
design/specs/2026-12-07-one-decider/records_stand_alone_boundary.md.

- `check <file>` is strict for the writer: it checks every template key, fixed-list value, `NOT READ: <plain cause>`
  reading, and free text via `src/RimMandrake/Utils/guiding_prose.py`; prints every fault with its repair and exits 1;
  a complete, valid file exits 0. It also fetches origin and reads each `LANDED` sha against origin/main: a sha not on
  origin/main, or taken back by a later revert (a tip-check eject) that no later commit takes back, fails; a failed
  fetch prints `NOT READ LANDED` and exits 3, never 0. `ACCEPTANCE: none, <reason>` is valid for a DONE job that
  changed no code: `check` reads the landed commits and the CHANGED lines (`no_code_reading`) and prints what it read.
- `check-record` applies the same fixed-list, `NOT READ: <plain cause>`, and binding-language checks to a hand-off
  record, end record, lane status line, or wait reason.
- `read <file>` never refuses and never raises: it prints all 17 template keys as JSON on stdout and exits 0.
  Missing or empty fields read "COULD NOT LOOK"; repeated keys read as a list of strings. With `--classify`, each
  field carries its reading class (`not-read` for both `NOT READ: <cause>` and legacy `COULD NOT LOOK`, keeping the
  cause).
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")

COULD_NOT_LOOK = "COULD NOT LOOK"
NOT_READ = "NOT READ"
NOT_READ_PREFIX = "NOT READ:"
EVIDENCE_PREFIX = "result_fields: "
VALID_STATUSES = ("DONE", "LEFT OPEN", "BLOCKED")

KEYS = (
    "RESULT",
    "STATUS",
    "SUMMARY",
    "LANDED",
    "ACCEPTANCE",
    "UNIT",
    "STAYS GREEN",
    "PROMISE PAGE",
    "CHANGED",
    "SWITCH",
    "LIVE",
    "NOT SEEN LIVE",
    "UNTESTED",
    "DIFFERENT FROM THE TICKET",
    "FRESH READ",
    "IF IT BREAKS",
    "NEXT",
)

SINGLE_ONLY_KEYS = ("RESULT", "STATUS", "SUMMARY")
NEVER_NONE_KEYS = frozenset(("RESULT", "STATUS", "SUMMARY", "FRESH READ"))
NOT_READ_ALLOWED_KEYS = frozenset(KEYS) - NEVER_NONE_KEYS

TEMPLATES = {
    "RESULT": "<ticket id>",
    "STATUS": "DONE | LEFT OPEN | BLOCKED",
    "SUMMARY": "<one sentence: what is different now for the user of the pipeline>",
    "LANDED": "<sha on origin/main> | none",
    "ACCEPTANCE": '<the exact command> | RED at <sha or "before the change"> | GREEN at <sha>',
    "UNIT": "<test file>::<test name> | <the promise that the test decides> | RED FIRST: yes | no, <why>",
    "STAYS GREEN": "<test file>::<test name> | <the correct case that must not go red>",
    "PROMISE PAGE": "<path of the boundary page> | <count of promises added>",
    "CHANGED": "<path> | <one line: what changed and why>",
    "SWITCH": "<setting or config key> | SHIPPED: <value> | ON: <command> | OFF: <command>",
    "LIVE": "<command> | <the line that the command printed> | <local time>",
    "NOT SEEN LIVE": "<what was not seen in real use> | READ IT WITH: <command>",
    "UNTESTED": "<one thing that no test covers>",
    "DIFFERENT FROM THE TICKET": "<where the code or the facts differed from the ticket, and what the job did>",
    "FRESH READ": "SEALED <path or sha> | NOT RUN: <why>",
    "IF IT BREAKS": "<the symptom a person would see> | LOOK AT: <file, function, log or command>",
    "NEXT": "<one act that another run or the Conductor must do> | none",
}

ENDED_BY_VALUES = (
    "the system",
    "the system (a machine restart)",
    "the spend stop",
    "a person (a pipe stop)",
    "a person",
    "the run itself",
    "the run itself (it failed)",
    "done",
    "void",
    "stalled",
    "error",
    "failed",
    "killed",
    "hang guard",
)

YES_NO_VALUES = ("yes", "no")

LIST_DISPATCH_DECISIONS = (
    "account_hold", "adopt", "adopt_refused", "adopt_too_heavy", "adopted",
    "alarm_clear_wait", "blind", "blocked", "bundle_hold", "bundle_live",
    "bundled", "chain_stop", "claimed", "climb_tried", "climb_waits",
    "close", "close_refused", "closed", "closed_by_check", "codex_built",
    "codex_claim", "codex_land", "codex_lander_failed", "codex_landing",
    "codex_launch_failed", "codex_live", "codex_order_waits", "codex_parked",
    "codex_rebuild", "codex_return_retry", "codex_return_to_claude",
    "codex_returned", "codex_returned_to_claude", "codex_send", "codex_sent",
    "codex_stopped", "codex_void", "codex_waits", "disabled",
    "gemini_handoff_note_failed", "gemini_live", "gemini_send", "gemini_sent",
    "gemini_waits", "handoff_park", "handoff_wait", "held", "host_left_out",
    "host_refused", "in_bundle", "judge", "judge_waits_game", "kind_ready",
    "launch", "launch_failed", "launched", "line_freeze", "line_freeze_blind",
    "line_freeze_failed", "line_hold_blind", "line_thaw", "line_thaw_failed",
    "line_thaw_gone", "live", "machine_load", "mod_work", "no_bundle",
    "no_cap", "no_effect", "not_found", "off", "onboard", "ordered", "owed",
    "pipeline_paused", "pool_full", "pool_wait", "provider_waits", "queued",
    "refused", "rehomed", "reshape", "routed", "router_queued", "router_send",
    "router_sent", "router_waits", "slots_full", "stopped", "system_wait",
    "unknown", "unseen", "waiting", "waits_game", "waits_on", "walk_wait",
    "withdrawn", "would_adopt", "would_close", "would_codex", "would_gemini",
    "would_judge", "would_land", "would_launch", "would_return_to_claude",
    "would_route", "would_withdraw",
)

CODEX_LANE_STATES = (
    "built", "queued", "sent", "done", "returned", "whole_returned", "void",
    "void_seen", "refused", "failed", "judging", "landing", "gone",
    "handed_back", "stopped", "unknown", "withdrawn",
)

WORK_ROUTER_STATUSES = (
    "WOULD", "WAIT", "launching", "running", "recorded live", "reported",
    "finished", "ended", "queued", "sent", "done", "built", "whole_returned",
    "refused", "judging", "void", "stalled", "error", "failed", "killed",
    "hang guard",
)

LANE_STATUSES = {
    "list_dispatch": LIST_DISPATCH_DECISIONS,
    "codex_lane": CODEX_LANE_STATES,
    "gemini_lane": CODEX_LANE_STATES,
    "work_router": WORK_ROUTER_STATUSES,
}

WAIT_KINDS = (
    "date", "block", "hold", "account", "machine", "game", "route",
    "bundle", "dependency", "owner", "pause", "capacity", "provider",
)

RECORD_KINDS = ("result", "done", "handoff", "end", "status_line", "wait_reason")

KEY_RX = re.compile(
    r"^(" + "|".join(re.escape(k) for k in sorted(KEYS, key=len, reverse=True)) + r"):(.*)$"
)
SHA_RX = re.compile(r"^[0-9a-fA-F]{7,40}(?:\s|$)")
SPEND_RX = re.compile(r"(?<![A-Za-z0-9_])\$\d+(?:\.\d+)?\b|\b\d+(?:\.\d+)?\s*USD\b", re.IGNORECASE)
PLACEHOLDER_RX = re.compile(r"^<[^<>]+>$")
NOT_READ_RX = re.compile(r"^NOT READ(?:\s*:\s*(.*))?$")
CNL_RX = re.compile(r"^COULD NOT LOOK(?:\s*:\s*(.*)|\s*\((.*)\))?$")
CNL_LEAD_RX = re.compile(r"^COULD NOT LOOK\b")
GIT_MISSING_PATH_RX = re.compile(
    r"(?:fatal:\s*)?path\s+'([^']+)'\s+(?:does not exist in|exists on disk,\s*but not in)\s+'([^']+)'",
    re.IGNORECASE,
)
GIT_NOT_REPO_RX = re.compile(r"(?:fatal:\s*)?not a git repository\b.*", re.IGNORECASE)
GIT_REMOTE_RX = re.compile(r"(?:fatal:\s*)?could not read from remote repository\.?", re.IGNORECASE)
RAW_FATAL_RX = re.compile(r"\bfatal:\s", re.IGNORECASE)


# `none` alone, or `none` and its reason after a comma, a colon, a semicolon, a dash or a bracket.
NONE_RX = re.compile(r"^none(?:\s*[,;:(–—]\s*(.*?)|\s+-\s+(.*?)|\.?)[\s)]*$", re.IGNORECASE)
ACCEPTANCE_NONE = "none, <why a job that changed no code has no test>"
NO_REASON = "`none` has no reason"


def none_reason(value):
    """-> None when `value` is no `none`, "" for a `none` with no reason, else the reason that follows it."""
    m = NONE_RX.match(str(value or "").strip())
    if not m:
        return None
    reason = (m.group(1) or m.group(2) or "").strip()
    return "" if PLACEHOLDER_RX.match(reason) or not re.search(r"[A-Za-z]{2}", reason) else reason


# ---- failed readings: NOT READ: <plain cause> and legacy COULD NOT LOOK --------------------------------------------

def plain_cause(raw_cause):
    """Turn a raw error or git stderr line into a plain one-line cause without `COULD NOT LOOK:` or `fatal:`."""
    text = " ".join(str(raw_cause or "").split()).strip()
    if not text:
        return ""
    for prefix in ("NOT READ:", "COULD NOT LOOK:", "fatal:"):
        if text.lower().startswith(prefix.lower()):
            text = text[len(prefix):].strip()
    m = GIT_MISSING_PATH_RX.search(text)
    if m:
        path, ref = m.group(1), m.group(2)
        text = f"git repository {ref} does not have {path}"
    elif GIT_NOT_REPO_RX.search(text):
        text = "the directory is not a git repository"
    elif GIT_REMOTE_RX.search(text):
        text = "git could not reach the remote repository"
    else:
        text = RAW_FATAL_RX.sub("", text).strip()
    return text.rstrip(".")


def not_read(cause):
    """Format a failed reading as `NOT READ: <plain cause>`."""
    cleaned = plain_cause(cause)
    if not cleaned:
        raise ValueError("NOT READ needs a plain cause")
    return f"{NOT_READ_PREFIX} {cleaned}"


def classify_reading(value):
    """Classify a field value; treats `NOT READ: <cause>` and legacy `COULD NOT LOOK` as class `not-read`."""
    if value is None:
        return {"class": "not-read", "cause": "", "raw": value}
    if isinstance(value, list):
        items = [classify_reading(v) for v in value]
        if items and all(item["class"] == "not-read" for item in items):
            causes = [item["cause"] for item in items if item["cause"]]
            return {"class": "not-read", "cause": "; ".join(causes), "raw": value}
        return {"class": "value", "value": value, "raw": value}
    if not isinstance(value, str):
        return {"class": "value", "value": value, "raw": value}
    s = value.strip()
    if not s:
        return {"class": "not-read", "cause": "", "raw": value}
    m = NOT_READ_RX.match(s)
    if m:
        cause = m.group(1).strip() if m.group(1) is not None else ""
        return {"class": "not-read", "cause": cause, "raw": value}
    m = CNL_RX.match(s)
    if m:
        raw_cause = m.group(1) if m.group(1) is not None else m.group(2)
        cause = raw_cause.strip() if raw_cause is not None else ""
        return {"class": "not-read", "cause": cause, "raw": value}
    return {"class": "value", "value": value, "raw": value}


def is_not_read(value):
    return classify_reading(value)["class"] == "not-read"


def not_read_cause(value):
    return classify_reading(value).get("cause", "")


def classify_fields(fields):
    """Classify every template field in `fields` without ever raising."""
    src = fields if isinstance(fields, dict) else {}
    return {key: classify_reading(src.get(key, COULD_NOT_LOOK)) for key in KEYS}


# ---- binding-language check (guiding_prose.py) and fixed-list helpers ----------------------------------------------

def _guiding_prose():
    if UTILS not in sys.path:
        sys.path.insert(0, UTILS)
    import guiding_prose as GP
    return GP


def _sentence_case_fragment(text):
    """Capitalize a leading plain ASCII word so guiding_prose checks fragment pronouns like `it fails there`."""
    s = str(text or "").strip()
    if re.match(r"^[a-z]+\s", s):
        return s[0].upper() + s[1:]
    return s


def check_free_text(text, *, label="record", line_no=None, top=None):
    """Run the binding-language check (`guiding_prose.py`, program half) on free text. -> list of error strings."""
    s = str(text or "").strip()
    if not s or s.lower() == "none":
        return []
    loc = f" (line {line_no})" if line_no is not None else ""
    try:
        GP = _guiding_prose()
        res = GP.check_text(label, _sentence_case_fragment(s), [], top=top or REPO, door="check")
    except Exception as exc:  # noqa: BLE001  writer check never hides an unrun prose lint
        return [
            f"NOT READ ({label}{loc}): binding-language check could not run ({type(exc).__name__}: {exc}); "
            "repair: restore src/RimMandrake/Utils/guiding_prose.py and clarify.py"
        ]
    errors = []
    for f in res.get("faults") or ():
        errors.append(
            f"LANGUAGE {label}{loc} [{f['kind']}] {f['term']!r}: repair: {f['repair']}"
        )
    return errors


def check_enum(field, value, allowed, *, line_no=None):
    """Check that `value` is in the fixed `allowed` sequence. -> list of error strings with allowed list."""
    loc = f" (line {line_no})" if line_no is not None else ""
    if value not in allowed:
        choices = ", ".join(str(v) for v in allowed)
        return [
            f"MALFORMED {field}{loc}: {value!r} is not in the fixed list; "
            f"repair: set `{field}` to one of {choices}"
        ]
    return []


OLD_WORDING = "uses retired failed-reading wording `COULD NOT LOOK`"
RAW_GIT = "raw git error `fatal:`"
SPEND = "contains spend figure"
EMPTY = "empty value"
ONE_FIELD = "missing `|` separator or field"


def needs_the_writer(fault):
    """-> False for a fault whose repair only rewords a fact that the result already holds (the language check, a spend
    figure, the old words of a failed reading that has its cause, a raw git error), for a key left empty that takes
    `none` (the job had nothing to say; an empty LANDED still hides a sha), for a STAYS GREEN, PROMISE PAGE or CHANGED line
    that names its test or path and lacks the words after `|` (the test and the commit hold them), and for a language
    check that could not run: a reader reads these as they stand, so no run is started for them
    (result_form_repair.decide). True for every other fault: only the run that did the work knows the missing fact."""
    if fault.startswith(("LANGUAGE ", "NOT READ (")):
        return False
    head = fault.split(": ", 1)[-1]
    if head.startswith(EMPTY):
        return ": none`)" not in fault or fault.startswith("MALFORMED LANDED ")
    return not head.startswith((SPEND, OLD_WORDING, RAW_GIT, ONE_FIELD))


def check_not_read_text(field, value, *, line_no=None, check_prose=True):
    """Validate failed-reading phrasing at a writer: require `NOT READ: <plain cause>`, reject `COULD NOT LOOK` and `fatal:`."""
    s = str(value or "").strip()
    loc = f" (line {line_no})" if line_no is not None else ""
    errors = []
    if COULD_NOT_LOOK in s:
        what = "no plain cause, and " if CNL_RX.match(s) and not not_read_cause(s) else ""
        errors.append(
            f"MALFORMED {field}{loc}: {what}{OLD_WORDING}; "
            "repair: write `NOT READ: <plain cause>`, for example `NOT READ: the clone is behind origin`"
        )
        return errors
    m = NOT_READ_RX.match(s)
    if m:
        cause = m.group(1).strip() if m.group(1) is not None else ""
        if not cause:
            errors.append(
                f"MALFORMED {field}{loc}: `NOT READ` has no plain cause; "
                "repair: write `NOT READ: <plain cause>`, for example `NOT READ: the clone is behind origin`"
            )
            return errors
        if RAW_FATAL_RX.search(cause):
            errors.append(
                f"MALFORMED {field}{loc}: {RAW_GIT} in NOT READ cause; "
                "repair: state the plain cause in words about the git repository or file"
            )
        if check_prose:
            errors.extend(check_free_text(cause, label=field, line_no=line_no))
    elif RAW_FATAL_RX.search(s):
        errors.append(
            f"MALFORMED {field}{loc}: {RAW_GIT} in record text; "
            "repair: write `NOT READ: <plain cause>` in plain words about the git repository or file"
        )
    return errors


# ---- non-refusing result reader ------------------------------------------------------------------------------------

def _coerce_text(raw):
    """Turn arbitrary input into a text string without ever raising."""
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        text = raw.decode("utf-8", errors="replace")
    elif isinstance(raw, dict):
        res = raw.get("result")
        text = res if isinstance(res, str) else ""
    elif isinstance(raw, str):
        text = raw
    else:
        return ""
    stripped = text.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            obj = json.loads(stripped)
            if isinstance(obj, dict) and isinstance(obj.get("result"), str):
                return obj["result"]
        except ValueError:
            pass
    return text


def _extract_raw(text):
    """-> {key: [(line_no, stripped_value), ...]} for every template key found at line start."""
    out = {}
    for line_no, raw_line in enumerate(_coerce_text(text).splitlines(), start=1):
        match = KEY_RX.match(raw_line.rstrip("\r\n"))
        if match:
            key = match.group(1)
            val = match.group(2).strip()
            out.setdefault(key, []).append((line_no, val))
    return out


def _empty_result():
    return {key: COULD_NOT_LOOK for key in KEYS}


def read_text(text):
    """Parse template fields from `text`. Never raises. Missing/empty -> COULD NOT LOOK; repeated -> list."""
    try:
        entries = _extract_raw(text)
    except Exception:  # noqa: BLE001  read never fails on bad input
        return _empty_result()
    result = {}
    for key in KEYS:
        vals = [val for _, val in entries.get(key, ()) if val]
        if not vals:
            result[key] = COULD_NOT_LOOK
        elif len(vals) == 1:
            result[key] = vals[0]
        else:
            result[key] = vals
    return result


def read_file(path):
    """Read template fields from a file path. Never raises on missing, binary, unreadable or non-path input."""
    if not isinstance(path, (str, os.PathLike)):
        return _empty_result()
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except Exception:  # noqa: BLE001  read never fails on missing/dir/unreadable path
        return _empty_result()
    return read_text(data)


def _has_any_field(fields):
    return isinstance(fields, dict) and any(fields.get(k) != COULD_NOT_LOOK for k in KEYS)


def _dir_candidates(folder):
    return [os.path.join(folder, name) for name in ("RESULT.md", "DONE.md", "result.json")]


def _end_source(result_path=None, job_dir=None, result_text=None):
    """-> (where, raw) of the first result that holds a template field: a file (its path, its bytes) from result_path or
    job_dir, else the run's last message ("the run's last message", the text); (None, None) when none holds one. Never
    raises. The one finder of a job's result for the end step: read_for_end and end_reading both read through it."""
    candidates = []
    try:
        if isinstance(result_path, (str, os.PathLike)):
            rp = os.fspath(result_path)
            if rp and os.path.isfile(rp):
                if os.path.basename(rp) == "done.json":
                    candidates.extend(_dir_candidates(os.path.dirname(rp)))
                candidates.append(rp)
            elif rp and os.path.isdir(rp):
                candidates.extend(_dir_candidates(rp))
        if isinstance(job_dir, (str, os.PathLike)):
            jd = os.fspath(job_dir)
            if jd and os.path.isdir(jd):
                candidates.extend(_dir_candidates(jd))
    except Exception:  # noqa: BLE001
        pass

    seen = set()
    for cand in candidates:
        if cand in seen:
            continue
        seen.add(cand)
        try:
            if not os.path.isfile(cand):
                continue
            with open(cand, "rb") as fh:
                data = fh.read()
        except Exception:  # noqa: BLE001  read never fails on missing/dir/unreadable path
            continue
        if _has_any_field(read_text(data)):
            return cand, data

    if result_text is not None and _has_any_field(read_text(result_text)):
        return "the run's last message", result_text
    return None, None


def read_for_end(result_path=None, job_dir=None, result_text=None):
    """Read template fields for an end step from result_path, job_dir and/or result_text. Never raises."""
    _, raw = _end_source(result_path, job_dir, result_text)
    return read_text(raw) if raw is not None else _empty_result()


END_FORM = "RESULT FORM"
END_FORM_FAULTS_SHOWN = 3      # a representation bound of the one line: the rest are counted, and the command lists all


def _repo_of(path):
    """-> the clone that holds the result file `path` (its landed commits are there), else this file's clone."""
    folder = os.path.dirname(os.path.abspath(path))
    while folder != os.path.dirname(folder):
        if os.path.exists(os.path.join(folder, ".git")):
            return folder
        folder = os.path.dirname(folder)
    return REPO


def _end_check(where, raw):
    """-> (faults, note) of the end step. A bare `ACCEPTANCE: none` beside landed commits that change no code is settled
    here: the commits are its reason, and no run is resumed to write that sentence."""
    errors, reading = _check(raw, _repo_of(where) if os.path.isfile(where) else REPO)
    if not reading:
        return errors, ""
    note = reading["note"]
    if reading["clean"]:
        kept = [e for e in errors if NO_REASON not in e]
        if len(kept) < len(errors):
            errors, note = kept, note + "; the line gives no reason, and the landed commits settle it"
    return errors, note


def end_reading(result_path=None, job_dir=None, result_text=None):
    """The end step's check of a job's result against the template: the same `check_text` that the job is told to run,
    run by the launcher at the joint (design/specs/2026-12-07-one-decider/job_result_boundary.md,
    end_step_checks_the_result_form). -> one line that refuses nothing:
      `RESULT FORM: OK (<where>)`, and `; <what no_code_reading read>` for an `ACCEPTANCE: none`
      `RESULT FORM: <n> faults (<where>): <the heads of the first faults>; repair: python3 src/RimMandrake/rimflow/job_result.py check <file>`
      `RESULT FORM: NOT READ: <plain cause>`  (no result file and no last message holds a template line, or the check broke)
    The LANDED fetch is not run here: it is the writer's check, and a hung fetch must not hold a run's end. A bare
    `ACCEPTANCE: none` that the landed commits settle is no fault here: the program knows the reason."""
    try:
        where, raw = _end_source(result_path, job_dir, result_text)
        if raw is None:
            return "%s: NOT READ: no result file and no last message holds a template line" % END_FORM
        errors, note = _end_check(where, raw)
    except Exception as exc:  # noqa: BLE001  the end is never stopped by its own check
        return "%s: NOT READ: the check broke (%s: %s)" % (END_FORM, type(exc).__name__, plain_cause(str(exc)))
    if not errors:
        return "%s: OK (%s)%s" % (END_FORM, where, "; " + note if note else "")
    shown = ", ".join(" ".join(e.split(":", 1)[0].split()) for e in errors[:END_FORM_FAULTS_SHOWN])
    rest = errors[END_FORM_FAULTS_SHOWN:]      # the faults the one line does not show by name
    more = " and %d more" % len(rest) if rest else ""
    target = where if where != "the run's last message" else "Transient/RESULT.md"
    return "%s: %d fault%s (%s): %s%s; repair: python3 src/RimMandrake/rimflow/job_result.py check %s" % (
        END_FORM, len(errors), "" if len(errors) == 1 else "s", where, shown, more, target)


def end_faults(result_path=None, job_dir=None, result_text=None):
    """-> the whole list of faults that end_reading counts, read from the same source; [] when the form is OK or was not
    read (no template line, or the check broke). Never raises. The form repair's brief carries this list
    (result_form_repair.py)."""
    try:
        where, raw = _end_source(result_path, job_dir, result_text)
        return _end_check(where, raw)[0] if raw is not None else []
    except Exception:  # noqa: BLE001  the end is never stopped by its own check
        return []


def format_evidence(fields):
    """Format parsed result fields as a single evidence segment without literal semicolons."""
    clean = {key: (fields.get(key, COULD_NOT_LOOK) if isinstance(fields, dict) else COULD_NOT_LOOK) for key in KEYS}
    encoded = json.dumps(clean, ensure_ascii=False).replace(";", "\\u003b")
    return EVIDENCE_PREFIX + encoded


def parse_evidence(evidence):
    """Extract the result_fields JSON dict from a hand-off record's evidence string; absent or unreadable fields read COULD NOT LOOK."""
    if not isinstance(evidence, str):
        return _empty_result()
    idx = evidence.find(EVIDENCE_PREFIX)
    if idx < 0:
        return _empty_result()
    start = idx + len(EVIDENCE_PREFIX)
    try:
        obj, _ = json.JSONDecoder().raw_decode(evidence, start)
    except ValueError:
        return _empty_result()
    if not isinstance(obj, dict):
        return _empty_result()
    return {key: obj.get(key, COULD_NOT_LOOK) for key in KEYS}


# ---- strict writer check for RESULT.md / DONE.md -------------------------------------------------------------------

def _has_reading(parts, label):
    rx = re.compile(rf"^{label}(?:\s+at\s+\S|\s*:\s*\S|\s+(?!at\s*$)\S)")
    return any(rx.match(p) for p in parts)


def _none_allowed(key, status_val):
    if key in NEVER_NONE_KEYS:
        return False
    if key == "ACCEPTANCE" and status_val not in ("LEFT OPEN", "BLOCKED"):
        return False        # `none` needs its reason there: _template_hint gives both forms
    if key == "NEXT" and status_val in ("LEFT OPEN", "BLOCKED"):
        return False
    return True


def _template_hint(key, status_val):
    tpl = TEMPLATES[key]
    if not _none_allowed(key, status_val) and tpl.endswith(" | none"):
        return tpl[:-len(" | none")]
    if key == "ACCEPTANCE" and not _none_allowed(key, status_val):
        return f"{tpl}` (when the job changed no code: `ACCEPTANCE: {ACCEPTANCE_NONE}"
    return tpl


def _check_value(key, line_no, val, status_val):
    """Validate one (key, val) line. -> list of error strings with repairs."""
    errors = []
    if not val:
        tpl = _template_hint(key, status_val)
        repair = f"{key}: {tpl}" if not _none_allowed(key, status_val) else f"{key}: {tpl} (or `{key}: none`)"
        errors.append(f"MALFORMED {key} (line {line_no}): {EMPTY}; repair: write `{repair}`")
        return errors

    spend = SPEND_RX.search(val)
    if spend:
        errors.append(
            f"MALFORMED {key} (line {line_no}): {SPEND} {spend.group(0)!r}; "
            "repair: remove spend, cap or remainder figures from the result block"
        )

    reason = none_reason(val)
    # NEXT, SUMMARY and the other keys that never take a none keep the bare word: their free text may start with it
    is_none = val.lower() == "none" if key == "NEXT" or key in NEVER_NONE_KEYS else reason is not None
    if is_none and reason and key not in NEVER_NONE_KEYS and key != "NEXT":
        errors.extend(check_free_text(reason, label=key, line_no=line_no))

    # A failed reading on a reading-bearing key uses `NOT READ: <plain cause>` (never `COULD NOT LOOK`).
    # Only a value that STARTS with the old words is a failed reading written the old way. A tool output, a test name or a
    # field name quoted inside a sentence (real records 7c57c9dc, 1928df96, f72e86c7) is no failed reading.
    if key in NOT_READ_ALLOWED_KEYS and (NOT_READ_RX.match(val) or CNL_LEAD_RX.match(val)):
        errors.extend(check_not_read_text(key, val, line_no=line_no))
        return errors

    if key == "RESULT":
        if is_none or PLACEHOLDER_RX.match(val) or is_not_read(val):
            errors.append(f"MALFORMED RESULT (line {line_no}): invalid ticket id {val!r}; repair: write `RESULT: <ticket id>`")
        return errors

    if key == "STATUS":
        if val not in VALID_STATUSES:
            errors.append(
                f"MALFORMED STATUS (line {line_no}): {val!r} is not a valid status; "
                "repair: set `STATUS:` to one of DONE, LEFT OPEN, or BLOCKED"
            )
        return errors

    if key == "SUMMARY":
        if is_none or PLACEHOLDER_RX.match(val):
            errors.append(
                f"MALFORMED SUMMARY (line {line_no}): summary cannot be {val!r}; "
                "repair: write `SUMMARY: <one sentence: what is different now for the user of the pipeline>`"
            )
            return errors
        errors.extend(check_not_read_text(key, val, line_no=line_no, check_prose=False))
        errors.extend(check_free_text(val, label=key, line_no=line_no))
        return errors

    if key == "LANDED":
        if not is_none and not SHA_RX.match(val):
            errors.append(
                f"MALFORMED LANDED (line {line_no}): {val!r} is neither a git SHA nor `none`; "
                "repair: write `LANDED: <sha on origin/main>`, `LANDED: none`, or `LANDED: NOT READ: <plain cause>`"
            )
        return errors

    if key == "ACCEPTANCE":
        if is_none:
            if not reason and status_val not in ("LEFT OPEN", "BLOCKED"):
                errors.append(
                    f"MALFORMED ACCEPTANCE (line {line_no}): {NO_REASON}, and STATUS is {status_val or 'DONE'}; "
                    f"repair: when the job changed no code, write `ACCEPTANCE: {ACCEPTANCE_NONE}`; when the job changed "
                    f"code, write `ACCEPTANCE: {TEMPLATES['ACCEPTANCE']}`"
                )
            return errors
        parts = [p.strip() for p in val.split("|")]
        if not parts[0] or parts[0].startswith(("RED ", "RED:", "GREEN ", "GREEN:")):
            errors.append(
                f"MALFORMED ACCEPTANCE (line {line_no}): missing command before readings; "
                f"repair: write `ACCEPTANCE: {TEMPLATES['ACCEPTANCE']}`"
            )
        if not _has_reading(parts[1:], "RED"):
            errors.append(
                f"MALFORMED ACCEPTANCE (line {line_no}): missing RED reading before the change; "
                f"repair: include `| RED at <sha or before the change>` in `ACCEPTANCE: {TEMPLATES['ACCEPTANCE']}`"
            )
        # A sha may carry one parenthetical note, such as `(1.1 s)`; a bare word after the sha (`unknown`) is no reading.
        has_green_sha = any(re.fullmatch(r"GREEN\s+at\s+[0-9a-fA-F]{7,40}(?:\s*\(.*\))?", part) for part in parts[1:])
        if status_val not in ("LEFT OPEN", "BLOCKED") and not has_green_sha:
            errors.append(
                f"MALFORMED ACCEPTANCE (line {line_no}): missing GREEN reading with a git SHA after the change; "
                f"repair: include `| GREEN at <sha>` in `ACCEPTANCE: {TEMPLATES['ACCEPTANCE']}`"
            )
        return errors

    if key == "UNIT":
        if is_none:
            return errors
        parts = [p.strip() for p in val.split("|")]
        head_ok = len(parts) >= 3 and "::" in parts[0] and all(s.strip() for s in parts[0].split("::", 1))
        promise_ok = len(parts) >= 3 and bool(parts[1])
        red_match = None
        for p in parts[2:]:
            m = re.match(r"^RED FIRST:\s*(yes|no\s*,\s*\S.*|no\s+\S.*)$", p, re.IGNORECASE)
            if m:
                red_match = m
                break
        if not (head_ok and promise_ok and red_match):
            errors.append(
                f"MALFORMED UNIT (line {line_no}): expected `<file>::<test> | <promise> | RED FIRST: yes | no, <why>`; "
                f"repair: write `UNIT: {TEMPLATES['UNIT']}` (or `UNIT: none`)"
            )
            return errors
        errors.extend(check_free_text(parts[1], label=key, line_no=line_no))
        rf_val = red_match.group(1).strip()
        if rf_val.lower().startswith("no"):
            why = re.sub(r"^no\s*,?\s*", "", rf_val, flags=re.IGNORECASE).strip()
            errors.extend(check_free_text(why, label="UNIT RED FIRST", line_no=line_no))
        return errors

    if key in ("STAYS GREEN", "PROMISE PAGE", "CHANGED"):
        if is_none:
            return errors
        parts = [p.strip() for p in val.split("|")]
        if len(parts) < 2 or not parts[0] or not parts[1]:
            errors.append(
                f"MALFORMED {key} (line {line_no}): {'' if parts[0] else 'no first field, and '}{ONE_FIELD}; "
                f"repair: write `{key}: {TEMPLATES[key]}` (or `{key}: none`)"
            )
            return errors
        if key in ("STAYS GREEN", "CHANGED"):
            errors.extend(check_free_text(parts[1], label=key, line_no=line_no))
        return errors

    if key == "SWITCH":
        if is_none:
            return errors
        parts = [p.strip() for p in val.split("|")]
        has_shipped = any(re.match(r"^SHIPPED:\s*\S", p) for p in parts[1:])
        has_on = any(re.match(r"^ON:\s*\S", p) for p in parts[1:])
        has_off = any(re.match(r"^OFF:\s*\S", p) for p in parts[1:])
        if not (parts[0] and has_shipped and has_on and has_off):
            errors.append(
                f"MALFORMED SWITCH (line {line_no}): expected setting with SHIPPED, ON and OFF commands; "
                f"repair: write `SWITCH: {TEMPLATES['SWITCH']}` or `SWITCH: none`"
            )
        return errors

    if key == "LIVE":
        if is_none:
            return errors
        parts = [p.strip() for p in val.split("|")]
        if len(parts) < 3 or not all(parts[:3]):
            errors.append(
                f"MALFORMED LIVE (line {line_no}): expected `<command> | <output line> | <local time>`; "
                f"repair: write `LIVE: {TEMPLATES['LIVE']}` or `LIVE: none`"
            )
        return errors

    if key == "NOT SEEN LIVE":
        if is_none:
            return errors
        parts = [p.strip() for p in val.split("|")]
        has_read = any(re.match(r"^READ IT WITH:\s*\S", p) for p in parts[1:])
        if len(parts) < 2 or not parts[0] or not has_read:
            errors.append(
                f"MALFORMED NOT SEEN LIVE (line {line_no}): missing `READ IT WITH: <command>`; "
                f"repair: write `NOT SEEN LIVE: {TEMPLATES['NOT SEEN LIVE']}` or `NOT SEEN LIVE: none`"
            )
            return errors
        errors.extend(check_free_text(parts[0], label=key, line_no=line_no))
        return errors

    if key == "FRESH READ":
        if re.match(r"^SEALED\s+\S", val):
            return errors
        m_nr = re.match(r"^NOT RUN:\s*(\S.*)$", val)
        if m_nr:
            errors.extend(check_free_text(m_nr.group(1).strip(), label=key, line_no=line_no))
            return errors
        errors.append(
            f"MALFORMED FRESH READ (line {line_no}): {val!r} is not an allowed value; "
            f"repair: start `FRESH READ:` with `SEALED <path or sha>` or `NOT RUN: <why>`"
        )
        return errors

    if key == "IF IT BREAKS":
        if is_none:
            return errors
        parts = [p.strip() for p in val.split("|")]
        has_look = any(re.match(r"^LOOK AT:\s*\S", p) for p in parts[1:])
        if len(parts) < 2 or not parts[0] or not has_look:
            errors.append(
                f"MALFORMED IF IT BREAKS (line {line_no}): missing `LOOK AT: <target>`; "
                f"repair: write `IF IT BREAKS: {TEMPLATES['IF IT BREAKS']}` (or `IF IT BREAKS: none`)"
            )
            return errors
        errors.extend(check_free_text(parts[0], label=key, line_no=line_no))
        return errors

    if key in ("UNTESTED", "DIFFERENT FROM THE TICKET"):
        if not is_none:
            errors.extend(check_free_text(val, label=key, line_no=line_no))
        return errors

    if key == "NEXT":
        if is_none:
            if status_val in ("LEFT OPEN", "BLOCKED"):
                errors.append(
                    f"MALFORMED NEXT (line {line_no}): `NEXT: none` is not valid when STATUS is {status_val}; "
                    "repair: name the next step or what/who blocks the work"
                )
            return errors
        errors.extend(check_free_text(val, label=key, line_no=line_no))
        return errors

    return errors


# ---- `ACCEPTANCE: none` of a DONE job: what the program reads of "changed no code" ---------------------------------

SHA_IN_LINE_RX = re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b")
FILE_RX = re.compile(r"[^\s`'\"|,;()]*[^\s`'\"|,;().]\.[A-Za-z][A-Za-z0-9]{0,9}\b")     # a token with a file extension
DOOR_RX = re.compile(r"^(?:infrastructure/githooks/)?[a-z][a-z_-]*$")     # ./publish, ./pipe, a git hook: no extension


def _code_of(paths):
    """The code paths of `paths`: direct_line.code_paths (which decides the one fresh read of a direct close), and the
    door scripts of the repository's root, which have no extension."""
    import direct_line as DL
    return DL.code_paths(paths) + [p for p in paths if DOOR_RX.match(p)]


def no_code_reading(entries, status_val, repo=None):
    """-> None when no DONE result says `ACCEPTANCE: none`, else {"faults", "code", "clean", "note"}: did the job change code?
    Two readings decide it. Each commit of a LANDED line is read in `repo` (None: no commit is read). Each CHANGED line is
    read for the files that it names, because a job of another repository (HanSolo) lands nothing here: a code file
    refuses the none, and so does a line that names no file. `clean` is True only when at least one commit was read and
    none changes code. `note` says what was read and what rests on the job's word."""
    rows = [(n, v) for n, v in entries.get("ACCEPTANCE", ()) if none_reason(v) is not None]
    if not rows or status_val in ("LEFT OPEN", "BLOCKED"):
        return None
    import direct_line as DL
    code, read, paths, unread = [], [], [], []
    for _, val in entries.get("LANDED", ()):
        for i, sha in enumerate(SHA_IN_LINE_RX.findall(val.lower()) if repo else ()):
            try:
                changed = DL.changed_paths(repo, sha)
            except DL.CouldNotLook:
                if i == 0:          # a later hex word of the line may be no commit
                    unread.append(sha)
                continue
            read.append(sha[:12])
            paths += changed
            code += [f"commit {sha[:12]} changes {p}" for p in _code_of(changed)]
    vague = []
    for _, val in entries.get("CHANGED", ()):
        if not val or none_reason(val) is not None:
            continue
        named = val.split("|")[0].strip()
        files = [] if is_not_read(val) else FILE_RX.findall(named)
        code += [f"the CHANGED line names {f}" for f in _code_of(files)]
        folder = named.strip("`").rstrip("/")
        if not files and not any(p == folder or p.startswith(folder + "/") for p in paths):
            vague.append(named)
    line_no, faults = rows[0][0], []
    if code:
        more = f" and {len(code) - 1} more" if len(code) > 1 else ""
        faults.append(f"MALFORMED ACCEPTANCE (line {line_no}): `none` is not valid for a job that changed code: {code[0]}"
                      f"{more}; repair: write `ACCEPTANCE: {TEMPLATES['ACCEPTANCE']}`")
    elif vague:
        faults.append(f"MALFORMED ACCEPTANCE (line {line_no}): `none` cannot be read as valid: the CHANGED line {vague[0]!r} "
                      "names no file, so nothing shows that the job changed no code; repair: name each changed file with "
                      "its extension on a CHANGED line, or write `CHANGED: none`")
    if unread:
        note = f"NOT READ: commit {', '.join(unread)} is not in {repo}, so no code change is excluded there"
    elif read:
        note = (f"commit {', '.join(read)} changes no code; a file outside the commits rests on the job's word (its CHANGED "
                "lines)")
    else:
        note = "no commit was read; that the job changed no code rests on the job's word (its CHANGED lines)"
    return {"faults": faults, "code": code, "clean": bool(read) and not (unread or faults), "note": "ACCEPTANCE none: " + note}


def check_text(text, repo=None):
    """Validate `text` against result_template.md and guiding_prose.py. -> list of error lines (empty when valid).
    repo: the clone in which the landed commits of an `ACCEPTANCE: none` are read (None: only its CHANGED lines are)."""
    return _check(text, repo)[0]


def _check(text, repo=None):
    """-> (error lines, no_code_reading's reading or None)."""
    entries = _extract_raw(text)
    status_entries = [v for _, v in entries.get("STATUS", ()) if v]
    status_val = status_entries[0] if status_entries else ""
    errors = []

    for key in KEYS:
        rows = entries.get(key)
        if not rows:
            tpl = _template_hint(key, status_val)
            if not _none_allowed(key, status_val):
                repair = f"add a line `{key}: {tpl}`"
            else:
                repair = f"add a line `{key}: {tpl}` (or `{key}: none` if nothing to say)"
            errors.append(f"MISSING {key}: {repair}")
            continue
        if key in SINGLE_ONLY_KEYS and len(rows) > 1:
            errors.append(
                f"MALFORMED {key}: appears {len(rows)} times; repair: keep exactly one `{key}:` line"
            )
        for line_no, val in rows:
            errors.extend(_check_value(key, line_no, val, status_val))
    reading = no_code_reading(entries, status_val, repo)
    if reading and reading["code"]:     # one fault, not two: a reason would not make this none valid
        errors = [e for e in errors if NO_REASON not in e]
    return errors + (reading["faults"] if reading else []), reading


def check_file(path):
    """Validate result file (`RESULT.md` or `DONE.md`) at `path`. -> list of error lines (empty when valid)."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        return [f"UNREADABLE {path}: {exc}; repair: write the result file and re-run check"]
    return check_text(text)


# ---- component record checks: hand-off record, end record, lane status line, wait reason ---------------------------

def _load_handoff_table(table=None):
    if table is not None:
        return table
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import handoff_record as HR
    return HR.load_routes()


def _check_evidence_segments(evidence, *, check_end_fields=False):
    """Check semicolon-separated evidence segments for failed readings, fixed end fields, and free-text language."""
    errors = []
    if not evidence:
        return errors
    text = str(evidence)
    # Strip the embedded JSON result_fields segment before checking prose/NOT READ on the rest.
    idx = text.find(EVIDENCE_PREFIX)
    if idx >= 0:
        head = text[:idx].rstrip("; ")
        text = head
    for raw_seg in text.split("; "):
        seg = raw_seg.strip()
        if not seg:
            continue
        if COULD_NOT_LOOK in seg:
            errors.extend(check_not_read_text("evidence", seg, check_prose=False))
            continue
        if ":" in seg:
            k, v = seg.split(":", 1)
            k_clean, v_clean = k.strip(), v.strip()
            k_low = k_clean.lower()
            if k_low.startswith("its "):
                errors.extend(check_free_text(k_clean + " " + v_clean, label="evidence"))
            if check_end_fields:
                if k_low == "ended by":
                    errors.extend(check_enum("ended by", v_clean, ENDED_BY_VALUES))
                    continue
                if k_low == "left open":
                    errors.extend(check_enum("LEFT OPEN", v_clean, YES_NO_VALUES))
                    continue
            if NOT_READ_RX.match(v_clean) or RAW_FATAL_RX.search(v_clean):
                errors.extend(check_not_read_text(f"evidence.{k_clean}", v_clean))
            elif k_low in ("check", "ticket", "landed", "unlanded work", "route", "exit", "run"):
                if "NOT READ:" in v_clean:
                    _, after = v_clean.split("NOT READ:", 1)
                    errors.extend(check_not_read_text(f"evidence.{k_clean}", "NOT READ:" + after))
            elif k_low.startswith("ticket "):
                if "NOT READ:" in v_clean:
                    _, after = v_clean.split("NOT READ:", 1)
                    errors.extend(check_not_read_text(f"evidence.{k_clean}", "NOT READ:" + after))
            elif k_low.endswith("last words (evidence only)"):
                if NOT_READ_RX.match(v_clean):
                    errors.extend(check_not_read_text(f"evidence.{k_clean}", v_clean))
            else:
                if not k_low.startswith("run"):
                    errors.extend(check_not_read_text(f"evidence.{k_clean}", v_clean, check_prose=False))
        else:
            errors.extend(check_not_read_text("evidence", seg, check_prose=False))
    return errors


def check_handoff_record(rec, table=None):
    """Strict writer check for a hand-off record: fixed lists, NOT READ: <plain cause>, and guiding_prose on free text."""
    if not isinstance(rec, dict):
        return ["MALFORMED handoff: record must be a JSON object; repair: pass a hand-off record dict"]
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import handoff_record as HR

    tbl = _load_handoff_table(table)
    errors = []
    errors.extend(check_enum("writer", rec.get("writer"), sorted(tbl["writers"])))
    errors.extend(check_enum("kind", rec.get("kind"), tbl["kinds"]))
    errors.extend(check_enum("outcome", rec.get("outcome"), HR.OUTCOMES))

    reason = str(rec.get("reason") or "").strip()
    outcome = rec.get("outcome")
    if not reason or reason == "-":
        if outcome in HR.NEEDS_REASON:
            errors.append(
                f"MALFORMED reason: missing for outcome {outcome!r}; "
                f"repair: set `reason` to one of {', '.join(sorted(tbl['reasons']))}"
            )
    else:
        errors.extend(check_enum("reason", reason, sorted(tbl["reasons"])))

    ticket = str(rec.get("ticket") or "").strip() or "none"
    about = str(rec.get("about") or "").strip()
    if ticket == "none" and not about:
        errors.append(
            f"MALFORMED subject: ticket and about are both missing; "
            f"repair: give `ticket` or `about` with prefix {'|'.join(HR.ABOUT_KINDS)}"
        )
    if about:
        prefix = about.split(":", 1)[0] if ":" in about else ""
        if prefix not in HR.ABOUT_KINDS or not about.split(":", 1)[1].strip():
            errors.append(
                f"MALFORMED about: {about!r} does not match `<prefix>:<value>`; "
                f"repair: use prefix in {', '.join(HR.ABOUT_KINDS)}"
            )
    tstate = rec.get("ticket_state")
    if tstate not in (None, ""):
        errors.extend(check_enum("ticket_state", tstate, ("open", "none") + HR.CLOSED))

    for field in ("next_act", "text"):
        val = str(rec.get(field) or "").strip()
        if val:
            errors.extend(check_not_read_text(field, val, check_prose=False))
            errors.extend(check_free_text(val, label=field))
    errors.extend(_check_evidence_segments(rec.get("evidence"), check_end_fields=False))
    return errors


def check_end_record(rec, table=None):
    """Strict writer check for a run/job end record (hand-off record + end-specific fixed fields and standalone evidence)."""
    if not isinstance(rec, dict):
        return ["MALFORMED end: record must be a JSON object; repair: pass an end record dict"]
    # End records carry structured text like "DETACHED RUN ENDED: ..."; check the handoff fields + end evidence directly.
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import handoff_record as HR

    tbl = _load_handoff_table(table)
    errors = []
    errors.extend(check_enum("writer", rec.get("writer"), sorted(tbl["writers"])))
    errors.extend(check_enum("kind", rec.get("kind"), tbl["kinds"]))
    errors.extend(check_enum("outcome", rec.get("outcome"), HR.OUTCOMES))
    reason = str(rec.get("reason") or "").strip()
    if not reason or reason == "-":
        if rec.get("outcome") in HR.NEEDS_REASON:
            errors.append(
                f"MALFORMED reason: missing for outcome {rec.get('outcome')!r}; "
                f"repair: set `reason` to one of {', '.join(sorted(tbl['reasons']))}"
            )
    else:
        errors.extend(check_enum("reason", reason, sorted(tbl["reasons"])))
    about = str(rec.get("about") or "").strip()
    if not about or ":" not in about or about.split(":", 1)[0] not in HR.ABOUT_KINDS:
        errors.append(
            f"MALFORMED about: {about!r} must name the run (`run:<unit>`); "
            f"repair: use prefix in {', '.join(HR.ABOUT_KINDS)}"
        )
    if rec.get("next_act"):
        errors.extend(check_not_read_text("next_act", rec["next_act"], check_prose=False))
        errors.extend(check_free_text(rec["next_act"], label="next_act"))
    errors.extend(_check_evidence_segments(rec.get("evidence"), check_end_fields=True))
    return errors


def check_status_line(rec):
    """Strict writer check for a lane status line: fixed status/decision list, NOT READ: <plain cause>, guiding_prose on why."""
    if not isinstance(rec, dict):
        return ["MALFORMED status_line: record must be a JSON object; repair: pass a status line dict"]
    errors = []
    lane = str(rec.get("lane") or "").strip()
    if lane not in LANE_STATUSES:
        errors.extend(check_enum("lane", lane, sorted(LANE_STATUSES)))
        allowed_statuses = sorted({s for vals in LANE_STATUSES.values() for s in vals})
    else:
        allowed_statuses = LANE_STATUSES[lane]
    status = rec.get("status") if "status" in rec else rec.get("decision")
    errors.extend(check_enum("status", status, allowed_statuses))
    item = str(rec.get("item") or "").strip()
    if not item:
        errors.append("MALFORMED item: subject item id is missing; repair: include `item` on the status line")
    why = str(rec.get("why") or "").strip()
    if why:
        if NOT_READ_RX.match(why) or COULD_NOT_LOOK in why or RAW_FATAL_RX.search(why):
            errors.extend(check_not_read_text("why", why))
        else:
            errors.extend(check_free_text(why, label="why"))
    return errors


def check_wait_reason(rec):
    """Strict writer check for a wait reason: fixed wait kind, NOT READ: <plain cause>, guiding_prose on reason."""
    if not isinstance(rec, dict):
        return ["MALFORMED wait_reason: record must be a JSON object; repair: pass a wait reason dict"]
    errors = []
    kind = rec.get("kind")
    errors.extend(check_enum("kind", kind, WAIT_KINDS))
    item = str(rec.get("item") or "").strip()
    if not item:
        errors.append("MALFORMED item: subject item id is missing; repair: include `item` on the wait reason")
    reason = str(rec.get("reason") or "").strip()
    if not reason:
        errors.append("MALFORMED reason: wait reason is empty; repair: state why the item waits and what ends the wait")
    else:
        nr_errs = check_not_read_text("reason", reason, check_prose=False)
        errors.extend(nr_errs)
        if NOT_READ_RX.match(reason):
            cause = not_read_cause(reason)
            if cause:
                errors.extend(check_free_text(cause, label="reason"))
        else:
            errors.extend(check_free_text(reason, label="reason"))
    return errors


def check_record(kind, rec, table=None):
    """Dispatch writer check for any pipeline component record kind."""
    if kind in ("result", "done"):
        if isinstance(rec, str):
            return check_text(rec)
        return ["MALFORMED result: pass template text for kind result/done"]
    if kind == "handoff":
        return check_handoff_record(rec, table=table)
    if kind == "end":
        return check_end_record(rec, table=table)
    if kind == "status_line":
        return check_status_line(rec)
    if kind == "wait_reason":
        return check_wait_reason(rec)
    return check_enum("kind", kind, RECORD_KINDS)


# ---- LANDED against origin/main (landed_sha_* promises of job_result_boundary.md) -----------------------------------

# A hung fetch or git read would hold a run's end forever; the call class of time_budget.py bounds each git call, and a
# stopped call reads NOT READ, never pass.
sys.path.insert(0, UTILS)
from time_budget import CALL_S as GIT_TIMEOUT_S  # noqa: E402
EJECT_TRAILER = "Tip-check-ejects"              # src/RimMandrake/Utils/tip_eject.py TRAILER
RESTORE_MARKER = "Publish-restores-ejection"    # src/RimMandrake/Utils/publish_ejected_repair.py MARKER
ORIGIN_MAIN = "refs/remotes/origin/main"


class _NotRead(Exception):
    pass


def _git(repo, *args):
    """-> CompletedProcess; raises _NotRead when git cannot run or stops at GIT_TIMEOUT_S."""
    import subprocess
    try:
        return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                              timeout=GIT_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as exc:
        raise _NotRead(f"git {args[0]} could not run: {exc}") from exc


def _git_cause(r):
    return plain_cause(((r.stderr or "") + (r.stdout or "")).strip() or f"git exited {r.returncode}")


def _fetch(repo):
    """Fetch origin under the per-clone lock that publish.py `_fetch` takes (a fetch beside a landing in the same clone
    loses the ref lock), retrying a lost ref lock twice. Raises _NotRead when the fetch fails."""
    import fcntl
    import time
    r = _git(repo, "rev-parse", "--absolute-git-dir")
    if r.returncode:
        raise _NotRead(f"{repo} is no git clone: {_git_cause(r)}")
    fd = os.open(os.path.join(r.stdout.strip(), "publish-fetch.lock"), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        for attempt in range(3):
            f = _git(repo, "fetch", "-q", "origin")
            if f.returncode == 0:
                return
            err = ((f.stderr or "") + (f.stdout or "")).lower()
            if attempt < 2 and ("cannot lock ref" in err or "incorrect old value" in err or ".lock" in err):
                time.sleep(0.05 * (attempt + 1))
                continue
            raise _NotRead(f"the fetch of origin failed: {_git_cause(f)}")
    finally:
        os.close(fd)


def _takers_back(repo, sha):
    """-> [(commit, subject, is_tip_check_eject)] of the commits on origin/main after `sha` whose message takes `sha`
    back: `This reverts commit <sha>`, `Tip-check-ejects: <sha>` or `Publish-restores-ejection: <sha>`."""
    r = _git(repo, "log", "--format=%H%x1f%s%x1f%B%x1e", "-F", f"--grep={sha}", f"{sha}..{ORIGIN_MAIN}")
    if r.returncode:
        raise _NotRead(f"the commits after {sha[:12]} could not be read: {_git_cause(r)}")
    found = []
    for rec in r.stdout.split("\x1e"):
        parts = rec.strip("\n").split("\x1f")
        if len(parts) != 3:
            continue
        commit, subject, body = parts
        lines = [ln.strip() for ln in body.splitlines()]
        eject = f"{EJECT_TRAILER}: {sha}" in lines
        if eject or f"{RESTORE_MARKER}: {sha}" in lines or any(
                ln.startswith(f"This reverts commit {sha}") for ln in lines):
            found.append((commit, subject, eject))
    return found


def _live_taker_back(repo, sha, seen=None):
    """-> the first (commit, subject, is_eject) that takes `sha` back and that no later commit takes back in turn, or
    None. A chain of reverts is read to its end."""
    seen = set() if seen is None else seen
    if sha in seen:                 # a commit cannot revert a later commit; a loop is a malformed history
        return None
    seen.add(sha)
    for taker in _takers_back(repo, sha):
        if _live_taker_back(repo, taker[0], seen) is None:
            return taker
    return None


def _landed_reading(repo, val):
    """-> (fault line or None) for one LANDED value; raises _NotRead."""
    want = val.split()[0]
    r = _git(repo, "rev-parse", "--verify", "--quiet", want + "^{commit}")
    if r.returncode:
        return (f"NOT LANDED {want}: no commit {want} is in {repo} after a fetch of origin; repair: land the change with "
                "`./publish` and write the sha that `./publish` printed, or write `LANDED: none`")
    full = r.stdout.strip()
    r = _git(repo, "merge-base", "--is-ancestor", full, ORIGIN_MAIN)
    if r.returncode == 1:
        return (f"NOT LANDED {want}: commit {full[:12]} is not on origin/main; repair: land the change with `./publish` "
                "and write the sha that `./publish` printed, or write `LANDED: none`")
    if r.returncode:
        raise _NotRead(f"origin/main could not be read: {_git_cause(r)}")
    taker = _live_taker_back(repo, full)
    if taker is None:
        return None
    commit, subject, eject = taker
    back = (f"`./publish --restore-ejected {commit}` with the repair, or revert the revert, repair, publish" if eject
            else "revert the revert, repair, publish")
    return (f"NOT LANDED {want}: commit {full[:12]} is on origin/main, but revert {commit[:12]} (\"{subject}\") takes "
            f"it back; the way back: {back}; or write the sha of the commit that landed the change again")


def check_landed(text, repo=None):
    """Read each sha of the LANDED lines of `text` against origin/main of `repo`, after one fetch.
    -> (faults, not_read): fault lines with their repair, and `NOT READ LANDED` lines (could not look)."""
    repo = repo or REPO
    shas = []
    for line_no, val in _extract_raw(text).get("LANDED", ()):
        if val and SHA_RX.match(val) and val.lower() != "none":
            shas.append((line_no, val))
    if not shas:
        return [], []
    try:
        _fetch(repo)
    except _NotRead as exc:
        return [], [f"NOT READ LANDED {v.split()[0]} (line {n}): {exc}; the check did not pass; repair: run the check "
                    "again when origin can be fetched" for n, v in shas]
    faults, not_read = [], []
    for line_no, val in shas:
        try:
            fault = _landed_reading(repo, val)
        except _NotRead as exc:
            not_read.append(f"NOT READ LANDED {val.split()[0]} (line {line_no}): {exc}; the check did not pass")
            continue
        if fault:
            faults.append(fault.replace(":", f" (line {line_no}):", 1))
    return faults, not_read


def truestore_errors(text, env=None):
    """-> one repair line for each Truestore page that the worker's brief (the file $RM_BRIEF names) gave it and its result does
    not answer (Utils/truestore.py). No brief, no page, or a brief that cannot be read: nothing is asked."""
    path = (os.environ if env is None else env).get("RM_BRIEF")
    if not path:
        return []
    try:
        if UTILS not in sys.path:
            sys.path.insert(0, UTILS)
        import truestore
        with open(path, encoding="utf-8") as fh:
            pages = truestore.pages_named(fh.read())
        return ["MISSING TRUESTORE PAGE: add a line `TRUESTORE PAGE: %s | NOT THERE: <a fact you needed and did not find on the page>` "
                "(or `| NOT THERE: nothing`)" % page for page in truestore.read_answer(pages, text)["unanswered"]]
    except (OSError, ImportError, ValueError):
        return []


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    ck = sub.add_parser("check", help="check a result or DONE.md file against result_template.md and guiding_prose.py, "
                                      "and each LANDED sha against origin/main")
    ck.add_argument("file")
    ck.add_argument("--repo", default=REPO, help="the clone whose origin/main decides LANDED (default: this clone)")
    rd = sub.add_parser("read", help="read a result file's fields as JSON without ever refusing")
    rd.add_argument("file")
    rd.add_argument("--classify", action="store_true", help="return reading class (not-read / value) and cause per field")
    cr = sub.add_parser("check-record", help="check a component record against fixed lists and guiding_prose.py")
    cr.add_argument("--kind", required=True, choices=("handoff", "end", "status_line", "wait_reason"))
    cr_src = cr.add_mutually_exclusive_group(required=True)
    cr_src.add_argument("--json", help="JSON object of the record")
    cr_src.add_argument("--file", help="path to JSON file of the record")
    args = parser.parse_args(argv)

    if args.command == "read":
        fields = read_file(args.file)
        out = classify_fields(fields) if args.classify else fields
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0

    if args.command == "check-record":
        try:
            raw = open(args.file, encoding="utf-8").read() if args.file else args.json
            obj = json.loads(raw)
        except (OSError, ValueError) as exc:
            print(f"UNREADABLE {args.kind}: {exc}; repair: pass a valid JSON object")
            return 1
        errors = check_record(args.kind, obj)
        if errors:
            for err in errors:
                print(err)
            return 1
        print(f"OK: {args.kind}")
        return 0

    reading, faults, not_read = None, [], []
    try:
        with open(args.file, "r", encoding="utf-8", errors="replace") as fh:
            written = fh.read()
    except OSError:
        errors = check_file(args.file)      # it names the unreadable file and its repair
    else:
        faults, not_read = check_landed(written, args.repo)     # first: its fetch brings the commits that _check reads
        errors, reading = _check(written, args.repo)
        errors += truestore_errors(written)
    for line in errors + faults + not_read:
        print(line)
    if errors or faults:
        return 1
    if not_read:
        return 3
    print(f"OK: {args.file}" + (f"; {reading['note']}" if reading else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
