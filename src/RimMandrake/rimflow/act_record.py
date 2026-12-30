#!/usr/bin/env python3
"""act_record.py - the record of what a headless role run did, and the program that reads it at the run's end.

Page: design/specs/2026-12-15-act-record/boundary.md. Gaps 3 and 4 of
design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md: nothing read what the Conductor's scheduled check wrote
to its log, and nothing read what an Operations alarm run did with each alarm it was given. A run that reported
nothing, or that left an alarm with no answer, read as done.

The run ends its final message with an ACT RECORD block (the launch message gives the form: `prompt_lines`).
`role_launch._supervise_one` calls `check_run` when a run of a checked role and mode ends `done`. The reading goes on
the run record (`act_record`) and in the run's `role_done` line; a FAULT raises the alarm `role:<name>:act_record`
with a RAISE FIRST line in the Conductor log. The check refuses nothing and starts nothing.

Readings (one of three, never a bare pass):
  OK                    the record is present, complete and agrees with what the program can see
  FAULT: <each fault>   the record is missing, empty or contradicts the alarms given or the run's own log lines
  UNREAD: <cause>       the program could not look (the Conductor log or its launch offset is not readable)

    act_record.py check-text <file> --kind conductor_check|alarm_run [--keys k1,k2]   a record on its own (exit 0 OK,
                                                                                       1 FAULT, 3 UNREAD)
"""
import argparse
import os
import re
import sys

HEAD = "ACT RECORD"
CONDUCTOR_CHECK = "conductor_check"
ALARM_RUN = "alarm_run"
# Which launches are checked: (role name, run mode) -> kind. The Conductor's scheduled check runs in its slot's mode
# ("quick"); a run-now of the Conductor (an incident, a hand order) has the key "<day> run-now <at>" and is not checked.
# kind_for decides at the launch; the kind rides on the run record (`act_kind`) and through a resume (role_launch).
CHECKED = {("Conductor", "quick"): CONDUCTOR_CHECK, ("Conductor", "run"): CONDUCTOR_CHECK,
           ("Operations", "alarm"): ALARM_RUN}
RUN_NOW_MARK = " run-now "     # role_launch.run_now_job's key
# The five parts of the scheduled check (scheduled_check.md (a) to (e)), each read or said missing.
PARTS = ("rulings", "canon", "items", "digest", "accounts")
PART_STATES = ("READ", "MISSING", "UNMEASURED")
DECISIONS = ("FIXED", "FILED", "NOTED", "NOT REAL", "NOT WORTH THE TOUCH")
NONE_WORD = "NONE"
ITEM_RX = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+$")
SHA_RX = re.compile(r"^[0-9a-f]{7,40}$")
WORSE_SEP = "@worse"        # role_launch.ALARM_WORSE_SEP: an alarm raised again for getting worse is the same alarm here


def kind_for(role_name, mode, key):
    """-> the kind of record a launch owes (CONDUCTOR_CHECK, ALARM_RUN) or None. Decided once, at the launch."""
    kind = CHECKED.get((role_name, mode))
    if kind == CONDUCTOR_CHECK and RUN_NOW_MARK in " %s " % (key or ""):
        return None
    return kind


def prompt_lines(kind, unit, keys=()):
    """The lines the launch message carries: the exact form of the record, and that a program reads it."""
    if kind == CONDUCTOR_CHECK:
        return [
            "At your run's end a program (act_record.py) reads two things, and a fault is raised to the Conductor "
            "window: (1) your lines in the Conductor log: name your unit %s on every line you append there; "
            "(2) the ACT RECORD block that your final message ends with, in exactly this form:" % unit,
            HEAD,
            "read: " + "; ".join("%s <READ|MISSING|UNMEASURED>" % p for p in PARTS),
            "decided: <one line: what you found and what the window should raise first>",
            "started: <each item id you filed or fixed, comma-separated, or NONE>",
            "needs_conductor: <the number of NEEDS CONDUCTOR lines you appended>",
            "It is a fault when no log line names your unit, when the count of your NEEDS CONDUCTOR lines differs, "
            "or when an id in `started` is in none of your log lines."]
    if kind == ALARM_RUN:
        return [
            "At your run's end a program (act_record.py) reads the ACT RECORD block that your final message ends "
            "with, and a fault is raised to the Conductor window. Write exactly one line per alarm, for each of: %s"
            % ", ".join(keys or ["(none given)"]),
            HEAD,
            "alarm: <key> | read: <what you read> | decided: <%s> <why> | started: <the fix sha (or, for a fix "
            "that made no commit, the item id it acted on), the item id you filed or noted, or NONE>"
            % "|".join(DECISIONS),
            "It is a fault when an alarm has no line, a line names an alarm you were not given, FIXED names neither "
            "a sha nor an item id, "
            "FILED names no item id, or NOT WORTH THE TOUCH names something started."]
    return []


def _block(text):
    """-> the lines after the LAST line that reads ACT RECORD (markdown marks allowed), or None when there is none."""
    lines = str(text or "").splitlines()
    at = None
    for i, ln in enumerate(lines):
        if ln.strip().strip("*#`_ ").upper() == HEAD:
            at = i
    if at is None:
        return None
    out = []
    for ln in lines[at + 1:]:
        s = ln.strip().strip("`").strip()
        if s.startswith("```"):
            continue
        if s.startswith(("- ", "* ")):
            s = s[2:].strip()
        if s:
            out.append(s)
    return out


def _fields(lines):
    """`key: value` lines -> {key: value}; a repeated key keeps its first value and is named in `dups`."""
    out, dups = {}, []
    for ln in lines:
        k, sep, v = ln.partition(":")
        if not sep:
            continue
        k = k.strip().strip("*").strip().lower()
        if k in out:
            dups.append(k)
            continue
        out[k] = v.strip()
    return out, dups


def _ids(value):
    v = (value or "").strip()
    if v.upper() == NONE_WORD:
        return []
    return [x.strip().strip("`") for x in re.split(r"[,\s]+", v) if x.strip().strip("`")]


def run_lines(log_text, names):
    """-> the lines of `log_text` (the log appended since the run launched) that name one of `names` (its units)."""
    units = [re.compile(r"(?<![\w-])" + re.escape(n) + r"(?![\w-])") for n in names if n]
    return [ln for ln in str(log_text or "").splitlines() if any(unit.search(ln) for unit in units)]


NEEDS_MARK = "NEEDS CONDUCTOR"
# A log line's head: an optional list bullet, then its stamp (UTC `...Z` or local `YYYY-MM-DD HH:MM PST`). The launch
# form (prompt_lines) does not demand a stamp, so a line may also begin with the unit itself.
STAMP_RX = re.compile(r"^\s*(?:[-*]\s+)?(?:\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?Z?(?:\s+[A-Z]{2,4}\b)?)?")
SEP_RX = re.compile(r"^(?:—|--|-|:)")


def is_marker_line(line, names):
    """True when NEEDS CONDUCTOR stands in the marker position of `line`: after the stamp (if any), with only
    separators and the run's own unit names (bare or in brackets) between. A mention in the line's prose is not a marker line.
    run_end_wake.CONDUCTOR_LOG_RE knows only the `<UTC stamp> — <tag>` form; the Conductor's runs also write
    `- <local stamp> <unit>: NEEDS CONDUCTOR:` and `<local stamp> <unit> — NEEDS CONDUCTOR:` (conductor log, 2026-12-15)."""
    line = str(line or "")
    rest, units = line[STAMP_RX.match(line).end():], [n for n in names if n]
    while True:
        rest = rest.lstrip()
        if rest.startswith(NEEDS_MARK):
            return True
        s = SEP_RX.match(rest)
        if s:
            rest = rest[s.end():]
            continue
        for n in units:
            for form in ("[%s]" % n, n):
                if rest.startswith(form) and not re.match(r"[\w-]", rest[len(form):len(form) + 1]):
                    rest = rest[len(form):]
                    break
            else:
                continue
            break
        else:
            return False


def check_conductor(text, log_text, names):
    """Pure. -> list of faults (empty = OK) of a scheduled check's record against the log lines it appended."""
    block = _block(text)
    if block is None:
        return ["no ACT RECORD block in the final message"]
    f, dups = _fields(block)
    faults = ["the field %s is given twice" % k for k in sorted(set(dups))]
    read = f.get("read", "")
    if not read:
        faults.append("`read` is missing or empty")
    else:
        seen = {}
        for part in read.split(";"):
            words = part.split()
            if len(words) >= 2:
                seen[words[0].lower()] = words[1].upper()
        for p in PARTS:
            if p not in seen:
                faults.append("`read` names no state for %s" % p)
            elif seen[p] not in PART_STATES:
                faults.append("`read` gives %s the state %s (one of %s)" % (p, seen[p], "/".join(PART_STATES)))
    if not f.get("decided"):
        faults.append("`decided` is missing or empty")
    if "started" not in f or not f["started"]:
        faults.append("`started` is missing or empty (write NONE)")
    started = _ids(f.get("started"))
    bad = [i for i in started if not ITEM_RX.match(i) and not SHA_RX.match(i)]
    if bad:
        faults.append("`started` holds %s, which is neither an item id nor a sha" % ", ".join(bad))
    nc = f.get("needs_conductor", "")
    try:
        n_claimed = int(nc)
    except ValueError:
        n_claimed = None
        faults.append("`needs_conductor` is %r, not a number" % nc)
    mine = run_lines(log_text, names)
    if not mine:
        faults.append("no line of the Conductor log appended since the launch names this run (%s)" % ", ".join(
            n for n in names if n))
        return faults
    n_log = sum(1 for ln in mine if is_marker_line(ln, names))
    if n_claimed is not None and n_claimed != n_log:
        faults.append("the record says %d NEEDS CONDUCTOR line(s), the log holds %d naming this run" % (
            n_claimed, n_log))
    joined = "\n".join(mine)
    absent = [i for i in started if ITEM_RX.match(i) and not re.search(r"\b" + re.escape(i) + r"\b", joined)]
    if absent:
        faults.append("`started` names %s, which no log line of this run names" % ", ".join(absent))
    return faults


def _strip_worse(key):
    """The key that both sides compare: with no `@worseN`, and with no `alarm:` prefix, which a run often drops because
    its line already begins with `alarm:`."""
    return re.sub(re.escape(WORSE_SEP) + r"[0-9]+$", "", str(key).strip().strip("`")).removeprefix("alarm:").strip()


def check_alarms(text, keys):
    """Pure. -> list of faults (empty = OK) of an alarm run's record against the alarm keys it was given."""
    block = _block(text)
    if block is None:
        return ["no ACT RECORD block in the final message"]
    given = [_strip_worse(k) for k in keys or []]
    faults, got = [], {}
    for ln in block:
        if not ln.lower().startswith("alarm:"):
            continue
        parts = [p.strip() for p in ln.split("|")]
        row = {}
        for p in parts:
            k, sep, v = p.partition(":")
            if sep:
                row.setdefault(k.strip().lower(), v.strip())
        key = _strip_worse(row.get("alarm", ""))
        if not key:
            faults.append("an alarm line names no key: %s" % ln)
            continue
        if key in got:
            faults.append("alarm %s has two lines" % key)
            continue
        got[key] = row
        for need in ("read", "decided", "started"):
            if not row.get(need):
                faults.append("alarm %s: `%s` is missing or empty" % (key, need))
        dec = (row.get("decided") or "").upper()
        verb = next((d for d in sorted(DECISIONS, key=len, reverse=True) if dec.startswith(d)), None)
        if row.get("decided") and verb is None:
            faults.append("alarm %s: `decided` starts with none of %s" % (key, ", ".join(DECISIONS)))
        started = _ids(row.get("started"))
        # A fix by a ledger or control act (a fold, an ack, a clear, a timer restart) makes no commit: it names the
        # item it acted on. FIXED that names neither leaves nothing anyone can check.
        if verb == "FIXED" and not any(SHA_RX.match(s) or ITEM_RX.match(s) for s in started):
            faults.append("alarm %s: decided FIXED but `started` names neither the fix sha nor, for a fix that made "
                          "no commit (a fold, an ack, a clear), the item id it acted on" % key)
        if verb == "FILED" and not any(ITEM_RX.match(s) for s in started):
            faults.append("alarm %s: decided FILED but `started` names no item id" % key)
        if verb == "NOT WORTH THE TOUCH" and started:
            faults.append("alarm %s: decided NOT WORTH THE TOUCH but `started` names %s" % (key, ", ".join(started)))
    for k in given:
        if k not in got:
            faults.append("alarm %s, given to this run, has no line" % k)
    for k in got:
        if k not in given:
            faults.append("the record names alarm %s, which this run was not given" % k)
    return faults


def read_log_since(path, offset):
    """-> (text appended to `path` since byte `offset`, None) or (None, cause). Reads only the new bytes."""
    if not path:
        return None, "no Conductor log path"
    if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
        return None, "the run has no launch offset of the Conductor log (log_at %r)" % (offset,)
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            if size < offset:
                return None, "the Conductor log is shorter (%d bytes) than at the launch (%d): it was cut" % (
                    size, offset)
            f.seek(offset)
            return f.read().decode("utf-8", errors="replace"), None
    except OSError as e:
        return None, "the Conductor log %s does not read: %s" % (path, e)


def launch_marks(kind, log_path, carried=None):
    """At the run record's creation: the Conductor log's size, so the end check reads only what came after. A resumed
    run carries its first launch's offset (`carried`), so the lines written before the cut-off still count."""
    if kind != CONDUCTOR_CHECK:
        return {}
    if isinstance(carried, int) and not isinstance(carried, bool):
        return {"log_at": carried}
    try:
        return {"log_at": os.path.getsize(log_path)}
    except (OSError, TypeError) as e:
        return {"log_at": None, "log_at_why": "%s: %s" % (type(e).__name__, e)}


def reading(faults, unread=None):
    if unread:
        return "UNREAD: " + unread
    return "OK" if not faults else "FAULT: " + "; ".join(faults)


def check_run(run, text, log_path=None):
    """-> the reading of a finished run (OK / FAULT: ... / UNREAD: ...), or None when its launch owed no record
    (`act_kind` absent). Never raises: a broken check reads UNREAD."""
    kind = run.get("act_kind")
    if not kind:
        return None
    try:
        if kind == ALARM_RUN:
            if not run.get("seen"):
                return reading([], "the run record names no alarm key (seen)")
            return reading(check_alarms(text, run["seen"]))
        if kind != CONDUCTOR_CHECK:
            return reading([], "unknown act_kind %r" % (kind,))
        if run.get("log_at") is None and run.get("log_at_why"):
            return reading([], "the Conductor log did not read at the launch: " + run["log_at_why"])
        log_text, why = read_log_since(log_path, run.get("log_at"))
        if why:
            return reading([], why)
        return reading(check_conductor(text, log_text, [run.get("unit"), run.get("resume_of")]))
    except Exception as e:  # noqa: BLE001 - the end check never breaks the harvest
        return reading([], "the check raised %s: %s" % (type(e).__name__, e))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check-text", help="read one record on its own")
    c.add_argument("file")
    c.add_argument("--kind", choices=(CONDUCTOR_CHECK, ALARM_RUN), required=True)
    c.add_argument("--keys", default="", help="alarm_run: the alarm keys the run was given, comma-separated")
    c.add_argument("--log", help="conductor_check: a file of the log lines the run appended")
    c.add_argument("--unit", default="", help="conductor_check: the run's unit")
    a = ap.parse_args(argv)
    try:
        text = open(a.file, encoding="utf-8", errors="replace").read()
        log_text = open(a.log, encoding="utf-8", errors="replace").read() if a.log else ""
    except OSError as e:
        print(reading([], "%s" % e))
        return 3
    if a.kind == ALARM_RUN:
        faults = check_alarms(text, [k for k in a.keys.split(",") if k.strip()])
    else:
        faults = check_conductor(text, log_text, [a.unit])
    print(reading(faults))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
