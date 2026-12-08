#!/usr/bin/env python3
"""job_result.py — check and read a job's end result against design/specs/2026-12-07-one-decider/result_template.md.

Item: RIMMANDRAKE_BUILD_RESULT_TEMPLATE_CHECK_FOR_EVERY_JOB_END.
Boundary page: design/specs/2026-12-07-one-decider/job_result_boundary.md.

    python3 src/RimMandrake/rimflow/job_result.py check <file>   # exit 0 if complete and valid; else print repairs, exit 1
    python3 src/RimMandrake/rimflow/job_result.py read <file>    # print fields as JSON (absent -> COULD NOT LOOK); exit 0
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys

COULD_NOT_LOOK = "COULD NOT LOOK"
TEMPLATE_DOC = "design/specs/2026-12-07-one-decider/result_template.md"
VALID_STATUSES = ("DONE", "LEFT OPEN", "BLOCKED")
EVIDENCE_PREFIX = "result_fields: "

TEMPLATE_KEYS = (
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

NON_NONE_KEYS = ("RESULT", "STATUS", "SUMMARY")
SINGLE_KEYS = ("RESULT", "STATUS", "SUMMARY")

REPAIRS = {
    "RESULT": "RESULT: <ticket id>",
    "STATUS": "STATUS: DONE | LEFT OPEN | BLOCKED",
    "SUMMARY": "SUMMARY: <one sentence: what is different now for the user of the pipeline>",
    "LANDED": "LANDED: <sha on origin/main> | none",
    "ACCEPTANCE": 'ACCEPTANCE: <the exact command> | RED at <sha or "before the change"> | GREEN at <sha>',
    "UNIT": "UNIT: <test file>::<test name> | <the promise that the test decides> | RED FIRST: yes | no, <why>",
    "STAYS GREEN": "STAYS GREEN: <test file>::<test name> | <the correct case that must not go red>",
    "PROMISE PAGE": "PROMISE PAGE: <path of the boundary page> | <count of promises added>",
    "CHANGED": "CHANGED: <path> | <one line: what changed and why>",
    "SWITCH": "SWITCH: <setting or config key> | SHIPPED: <value> | ON: <command> | OFF: <command>",
    "LIVE": "LIVE: <command> | <the line that the command printed> | <local time>",
    "NOT SEEN LIVE": "NOT SEEN LIVE: <what was not seen in real use> | READ IT WITH: <command>",
    "UNTESTED": "UNTESTED: <one thing that no test covers> (or UNTESTED: none)",
    "DIFFERENT FROM THE TICKET": "DIFFERENT FROM THE TICKET: <where the code or the facts differed from the ticket, and what the job did> (or none)",
    "FRESH READ": "FRESH READ: SEALED <path or sha> | NOT RUN: <why>",
    "IF IT BREAKS": "IF IT BREAKS: <the symptom a person would see> | LOOK AT: <file, function, log or command>",
    "NEXT": "NEXT: <one act that another run or the Conductor must do> | none",
}


def empty_fields():
    """-> dict with every template key set to COULD NOT LOOK."""
    return {k: COULD_NOT_LOOK for k in TEMPLATE_KEYS}


def _parse_lines(text):
    """-> {key: [(1-based line number, stripped value), ...]} for every key in TEMPLATE_KEYS."""
    found = {k: [] for k in TEMPLATE_KEYS}
    if not isinstance(text, str):
        return found
    for lineno, raw in enumerate(text.splitlines(), 1):
        for key in TEMPLATE_KEYS:
            prefix = key + ":"
            if raw.startswith(prefix):
                found[key].append((lineno, raw[len(prefix):].strip()))
                break
    return found


def _extract_text_for_read(raw_text):
    """Unwrap JSON result wrappers (such as Claude .out.json or Codex result.json) when present."""
    if not isinstance(raw_text, str):
        return ""
    stripped = raw_text.strip()
    if stripped.startswith("{"):
        try:
            obj = json.loads(stripped)
        except ValueError:
            obj = None
        if isinstance(obj, dict):
            for field in ("result", "text", "message", "last_agent_message", "output"):
                val = obj.get(field)
                if isinstance(val, str) and val.strip():
                    return val
    return raw_text


def read_text(text):
    """Parse template fields from text. Never raises. Absent keys read COULD NOT LOOK; repeated keys read as a list."""
    try:
        parsed = _parse_lines(text)
    except Exception:  # noqa: BLE001
        return empty_fields()
    out = {}
    for key in TEMPLATE_KEYS:
        vals = [v for _, v in parsed[key] if v]
        if not vals:
            out[key] = COULD_NOT_LOOK
        elif len(vals) == 1:
            out[key] = vals[0]
        else:
            out[key] = vals
    return out


def read_file(path):
    """Parse template fields from a file path. Never raises; absent or unreadable inputs yield COULD NOT LOOK."""
    if path is None or not isinstance(path, (str, os.PathLike)):
        return empty_fields()
    try:
        p = Path(path)
        if not p.is_file():
            return empty_fields()
        raw_text = p.read_bytes().decode("utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return empty_fields()
    return read_text(_extract_text_for_read(raw_text))


def locate_result_file(path, base=None):
    """Resolve a job folder or done.json to the job's result file (RESULT.md, DONE.md, or result.json)."""
    if path is None or not isinstance(path, (str, os.PathLike)):
        return None
    s = str(path).strip()
    if not s or s == "-":
        return None
    try:
        p = Path(s)
        if not p.is_absolute() and base is not None and not p.exists():
            cand_base = Path(base) / p
            if cand_base.exists():
                p = cand_base
        if p.is_dir():
            for name in ("RESULT.md", "DONE.md", "result.json"):
                cand = p / name
                if cand.is_file():
                    return cand
            return None
        if p.is_file() and p.name == "done.json":
            for name in ("RESULT.md", "DONE.md", "result.json"):
                cand = p.parent / name
                if cand.is_file():
                    return cand
            return None
        return p
    except Exception:  # noqa: BLE001
        return None


def check_text(text):
    """Validate text against result_template.md. -> list of problem descriptions (empty when complete and valid)."""
    parsed = _parse_lines(text)
    problems = []

    for key in TEMPLATE_KEYS:
        if not parsed[key]:
            problems.append(f"missing {key}: add `{REPAIRS[key]}`")

    status_vals = [v for _, v in parsed["STATUS"] if v]
    status_val = status_vals[0] if status_vals else ""

    for key in TEMPLATE_KEYS:
        entries = parsed[key]
        if not entries:
            continue
        if key in SINGLE_KEYS and len(entries) > 1:
            problems.append(f"{key} appears {len(entries)} times: keep one line `{REPAIRS[key]}`")
        for lineno, val in entries:
            if not val:
                problems.append(f"line {lineno}: {key} has no value. Repair: `{REPAIRS[key]}`")
                continue
            if val.lower() == "none":
                if key in NON_NONE_KEYS:
                    problems.append(f"line {lineno}: {key} cannot be `none`. Repair: `{REPAIRS[key]}`")
                continue
            if key == "STATUS":
                if val not in VALID_STATUSES:
                    problems.append(
                        f"line {lineno}: STATUS is `{val}`, must be one of DONE | LEFT OPEN | BLOCKED. "
                        f"Repair: `{REPAIRS['STATUS']}`"
                    )
            elif key == "ACCEPTANCE":
                parts = [p.strip() for p in val.split("|")]
                has_cmd = bool(parts[0])
                has_red = any(re.match(r"^RED\b", p, re.I) for p in parts[1:])
                has_green = any(re.match(r"^GREEN\b", p, re.I) for p in parts[1:])
                if not has_cmd:
                    problems.append(f"line {lineno}: ACCEPTANCE is missing the command. Repair: `{REPAIRS['ACCEPTANCE']}`")
                elif not has_red:
                    problems.append(
                        f"line {lineno}: ACCEPTANCE is missing a RED reading. Repair: `{REPAIRS['ACCEPTANCE']}`"
                    )
                elif status_val == "DONE" and not has_green:
                    problems.append(
                        f"line {lineno}: ACCEPTANCE is missing a GREEN reading for STATUS: DONE. "
                        f"Repair: `{REPAIRS['ACCEPTANCE']}`"
                    )
            elif key == "UNIT":
                parts = [p.strip() for p in val.split("|")]
                if (
                    len(parts) < 3
                    or "::" not in parts[0]
                    or not parts[1]
                    or not re.match(r"^RED FIRST:\s*(yes\b|no\b)", parts[2], re.I)
                ):
                    problems.append(f"line {lineno}: UNIT is malformed. Repair: `{REPAIRS['UNIT']}` (or `UNIT: none`)")
            elif key == "STAYS GREEN":
                parts = [p.strip() for p in val.split("|")]
                if len(parts) < 2 or "::" not in parts[0] or not parts[1]:
                    problems.append(
                        f"line {lineno}: STAYS GREEN is malformed. Repair: `{REPAIRS['STAYS GREEN']}` (or `STAYS GREEN: none`)"
                    )
            elif key == "PROMISE PAGE":
                parts = [p.strip() for p in val.split("|")]
                if len(parts) < 2 or not parts[0] or not parts[1]:
                    problems.append(
                        f"line {lineno}: PROMISE PAGE is malformed. Repair: `{REPAIRS['PROMISE PAGE']}` (or `PROMISE PAGE: none`)"
                    )
            elif key == "CHANGED":
                parts = [p.strip() for p in val.split("|")]
                if len(parts) < 2 or not parts[0] or not parts[1]:
                    problems.append(
                        f"line {lineno}: CHANGED is malformed. Repair: `{REPAIRS['CHANGED']}` (or `CHANGED: none`)"
                    )
            elif key == "SWITCH":
                parts = [p.strip() for p in val.split("|")]
                if (
                    len(parts) < 4
                    or not parts[0]
                    or not any(re.match(r"^SHIPPED:\s*\S", p, re.I) for p in parts[1:])
                    or not any(re.match(r"^ON:\s*\S", p, re.I) for p in parts[1:])
                    or not any(re.match(r"^OFF:\s*\S", p, re.I) for p in parts[1:])
                ):
                    problems.append(
                        f"line {lineno}: SWITCH is malformed. Repair: `{REPAIRS['SWITCH']}` (or `SWITCH: none`)"
                    )
            elif key == "LIVE":
                parts = [p.strip() for p in val.split("|")]
                if len(parts) < 3 or not all(parts[:3]):
                    problems.append(f"line {lineno}: LIVE is malformed. Repair: `{REPAIRS['LIVE']}` (or `LIVE: none`)")
            elif key == "NOT SEEN LIVE":
                parts = [p.strip() for p in val.split("|")]
                if len(parts) < 2 or not parts[0] or not re.match(r"^READ IT WITH:\s*\S", parts[1], re.I):
                    problems.append(
                        f"line {lineno}: NOT SEEN LIVE is malformed. Repair: `{REPAIRS['NOT SEEN LIVE']}` (or `NOT SEEN LIVE: none`)"
                    )
            elif key == "FRESH READ":
                if not (re.match(r"^SEALED\s+\S", val, re.I) or re.match(r"^NOT RUN:\s*\S", val, re.I)):
                    problems.append(
                        f"line {lineno}: FRESH READ is malformed. Repair: `{REPAIRS['FRESH READ']}` (or `FRESH READ: none`)"
                    )
            elif key == "IF IT BREAKS":
                parts = [p.strip() for p in val.split("|")]
                if len(parts) < 2 or not parts[0] or not re.match(r"^LOOK AT:\s*\S", parts[1], re.I):
                    problems.append(
                        f"line {lineno}: IF IT BREAKS is malformed. Repair: `{REPAIRS['IF IT BREAKS']}` (or `IF IT BREAKS: none`)"
                    )

    return problems


def check_file(path):
    """Check a result file against result_template.md. -> (exit_code, problems)."""
    try:
        p = Path(path)
        if not p.is_file():
            return 1, [f"{COULD_NOT_LOOK}: {path} is not a readable file. Write the result block from {TEMPLATE_DOC}."]
        text = p.read_bytes().decode("utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        return 1, [f"{COULD_NOT_LOOK}: cannot read {path} ({exc}). Write the result block from {TEMPLATE_DOC}."]
    problems = check_text(text)
    return (1 if problems else 0), problems


def evidence_segment(fields):
    """Encode parsed result fields as one hand-off evidence segment (semicolons escaped so `; ` splitting stays exact)."""
    normalized = empty_fields()
    if isinstance(fields, dict):
        for key in TEMPLATE_KEYS:
            val = fields.get(key)
            if isinstance(val, list):
                cleaned = [str(item) for item in val if str(item).strip()]
                normalized[key] = cleaned if cleaned else COULD_NOT_LOOK
            elif isinstance(val, str) and val.strip():
                normalized[key] = val.strip()
    payload = json.dumps(normalized, ensure_ascii=False, separators=(",", ":")).replace(";", "\\u003b")
    return EVIDENCE_PREFIX + payload


def append_evidence(evidence, fields):
    """Append result_fields segment to a hand-off evidence string idempotently."""
    base = str(evidence or "").strip()
    if any(seg.startswith(EVIDENCE_PREFIX) for seg in base.split("; ")):
        return base
    seg = evidence_segment(fields)
    return f"{base}; {seg}" if base else seg


def evidence_fields(evidence):
    """Extract result fields back out of a hand-off evidence string. Never raises."""
    try:
        for seg in str(evidence or "").split("; "):
            if seg.startswith(EVIDENCE_PREFIX):
                obj = json.loads(seg[len(EVIDENCE_PREFIX):])
                if isinstance(obj, dict):
                    out = empty_fields()
                    for key in TEMPLATE_KEYS:
                        if key in obj:
                            out[key] = obj[key]
                    return out
    except Exception:  # noqa: BLE001
        pass
    return empty_fields()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check or read a job end result against result_template.md.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check a result file against result_template.md (exit 0 pass, 1 problems)")
    c.add_argument("file")
    r = sub.add_parser("read", help="read result fields as JSON (absent -> COULD NOT LOOK; never fails)")
    r.add_argument("file")
    args = ap.parse_args(argv)
    if args.cmd == "check":
        rc, problems = check_file(args.file)
        if problems:
            for line in problems:
                print(line)
        else:
            print(f"OK: {args.file}")
        return rc
    print(json.dumps(read_file(args.file), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
