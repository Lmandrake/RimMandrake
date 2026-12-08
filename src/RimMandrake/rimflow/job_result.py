#!/usr/bin/env python3
"""job_result.py - check a job's result against result_template.md, and read its fields without ever refusing.

    python3 src/RimMandrake/rimflow/job_result.py check <file>
    python3 src/RimMandrake/rimflow/job_result.py read <file>

Design: design/specs/2026-12-07-one-decider/result_template.md and
design/specs/2026-12-07-one-decider/tickets.md (RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END).
Boundary page: design/specs/2026-12-07-one-decider/job_result_boundary.md.

- `check <file>` is strict for the writer: it prints every missing or malformed line with its repair and exits 1;
  a complete, valid file exits 0.
- `read <file>` never refuses and never raises: it prints all 17 template keys as JSON on stdout and exits 0.
  Missing or empty fields read "COULD NOT LOOK"; repeated keys read as a list of strings.
"""
import argparse
import json
import os
import re
import sys

COULD_NOT_LOOK = "COULD NOT LOOK"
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

KEY_RX = re.compile(
    r"^(" + "|".join(re.escape(k) for k in sorted(KEYS, key=len, reverse=True)) + r"):(.*)$"
)
SHA_RX = re.compile(r"^[0-9a-fA-F]{7,40}(?:\s|$)")
SPEND_RX = re.compile(r"(?<![A-Za-z0-9_])\$\d+(?:\.\d+)?\b|\b\d+(?:\.\d+)?\s*USD\b", re.IGNORECASE)
PLACEHOLDER_RX = re.compile(r"^<[^<>]+>$")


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


def read_for_end(result_path=None, job_dir=None, result_text=None):
    """Read template fields for an end step from result_path, job_dir and/or result_text. Never raises."""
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
        except OSError:
            continue
        fields = read_file(cand)
        if _has_any_field(fields):
            return fields

    if result_text is not None:
        fields = read_text(result_text)
        if _has_any_field(fields):
            return fields

    return _empty_result()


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


def _has_reading(parts, label):
    rx = re.compile(rf"^{label}(?:\s+at\s+\S|\s*:\s*\S|\s+(?!at\s*$)\S)")
    return any(rx.match(p) for p in parts)


def _check_value(key, line_no, val, status_val):
    """Validate one (key, val) line. -> list of error strings with repairs."""
    errors = []
    if not val:
        repair = (f"{key}: {TEMPLATES[key]}" if key in NEVER_NONE_KEYS
                  else f"{key}: {TEMPLATES[key]} (or `{key}: none`)")
        errors.append(f"MALFORMED {key} (line {line_no}): empty value; repair: write `{repair}`")
        return errors

    spend = SPEND_RX.search(val)
    if spend:
        errors.append(
            f"MALFORMED {key} (line {line_no}): contains spend figure {spend.group(0)!r}; "
            f"repair: remove spend, cap or remainder figures from the result block"
        )

    is_none = val.lower() == "none"

    if key == "RESULT":
        if is_none or PLACEHOLDER_RX.match(val):
            errors.append(f"MALFORMED RESULT (line {line_no}): invalid ticket id {val!r}; repair: write `RESULT: <ticket id>`")
        return errors

    if key == "STATUS":
        if val not in VALID_STATUSES:
            errors.append(
                f"MALFORMED STATUS (line {line_no}): {val!r} is not a valid status; "
                f"repair: set `STATUS:` to one of DONE, LEFT OPEN, or BLOCKED"
            )
        return errors

    if key == "SUMMARY":
        if is_none or PLACEHOLDER_RX.match(val):
            errors.append(
                f"MALFORMED SUMMARY (line {line_no}): summary cannot be {val!r}; "
                f"repair: write `SUMMARY: <one sentence: what is different now for the user of the pipeline>`"
            )
        return errors

    if key == "LANDED":
        if not is_none and not SHA_RX.match(val):
            errors.append(
                f"MALFORMED LANDED (line {line_no}): {val!r} is neither a git SHA nor `none`; "
                f"repair: write `LANDED: <sha on origin/main>` or `LANDED: none`"
            )
        return errors

    if key == "ACCEPTANCE":
        if is_none:
            if status_val not in ("LEFT OPEN", "BLOCKED"):
                errors.append(
                    f"MALFORMED ACCEPTANCE (line {line_no}): `none` is not valid when STATUS is {status_val or 'DONE'}; "
                    f"repair: write `ACCEPTANCE: {TEMPLATES['ACCEPTANCE']}`"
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
        has_green_sha = any(re.fullmatch(r"GREEN\s+at\s+[0-9a-fA-F]{7,40}", part) for part in parts[1:])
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
        red_ok = any(re.match(r"^RED FIRST:\s*(yes\b|no\s*,?\s*\S)", p, re.IGNORECASE) for p in parts[2:])
        if not (head_ok and promise_ok and red_ok):
            errors.append(
                f"MALFORMED UNIT (line {line_no}): expected `<file>::<test> | <promise> | RED FIRST: yes|no, <why>`; "
                f"repair: write `UNIT: {TEMPLATES['UNIT']}` (or `UNIT: none`)"
            )
        return errors

    if key in ("STAYS GREEN", "PROMISE PAGE", "CHANGED"):
        if is_none:
            return errors
        parts = [p.strip() for p in val.split("|")]
        if len(parts) < 2 or not parts[0] or not parts[1]:
            errors.append(
                f"MALFORMED {key} (line {line_no}): missing `|` separator or field; "
                f"repair: write `{key}: {TEMPLATES[key]}` (or `{key}: none`)"
            )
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

    if key == "FRESH READ":
        if not (re.match(r"^SEALED\s+\S", val) or re.match(r"^NOT RUN:\s*\S", val)):
            errors.append(
                f"MALFORMED FRESH READ (line {line_no}): expected `SEALED <path or sha>` or `NOT RUN: <why>`; "
                f"repair: write `FRESH READ: {TEMPLATES['FRESH READ']}`"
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

    if key == "NEXT":
        if is_none and status_val in ("LEFT OPEN", "BLOCKED"):
            errors.append(
                f"MALFORMED NEXT (line {line_no}): `NEXT: none` is not valid when STATUS is {status_val}; "
                f"repair: name the next step or what/who blocks the work"
            )
        return errors

    return errors


def check_text(text):
    """Validate `text` against result_template.md. -> list of error lines (empty when valid)."""
    entries = _extract_raw(text)
    status_entries = [v for _, v in entries.get("STATUS", ()) if v]
    status_val = status_entries[0] if status_entries else ""
    errors = []

    for key in KEYS:
        rows = entries.get(key)
        if not rows:
            if key in NEVER_NONE_KEYS:
                repair = f"add a line `{key}: {TEMPLATES[key]}`"
            else:
                repair = f"add a line `{key}: {TEMPLATES[key]}` (or `{key}: none` if nothing to say)"
            errors.append(f"MISSING {key}: {repair}")
            continue
        if key in SINGLE_ONLY_KEYS and len(rows) > 1:
            errors.append(
                f"MALFORMED {key}: appears {len(rows)} times; repair: keep exactly one `{key}:` line"
            )
        for line_no, val in rows:
            errors.extend(_check_value(key, line_no, val, status_val))
    return errors


def check_file(path):
    """Validate result file at `path`. -> list of error lines (empty when valid)."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        return [f"UNREADABLE {path}: {exc}; repair: write the result file and re-run check"]
    return check_text(text)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="check a result file against result_template.md").add_argument("file")
    sub.add_parser("read", help="read a result file's fields as JSON without ever refusing").add_argument("file")
    args = parser.parse_args(argv)

    if args.command == "read":
        print(json.dumps(read_file(args.file), indent=2, ensure_ascii=False))
        return 0

    errors = check_file(args.file)
    if errors:
        for err in errors:
            print(err)
        return 1
    print(f"OK: {args.file}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
