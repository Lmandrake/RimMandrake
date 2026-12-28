#!/usr/bin/env python3
"""temporary_stop.py — the Temporary Stop and the standing hold.

The user's ruling of 8:27 AM PST 2026-12-15: a ban or a limitation that he states is a Temporary Stop with four parts:
WHAT it bans, WHY (the intention), the EXPECTED END (an event or a date), and when it AGES OUT no matter what (default:
1 day from its start). A temporary pause is never mixed with a long-standing rule: a hold under a long-standing rule is
a standing hold, which never ages out.

Page: design/specs/2026-12-15-temporary-stop/boundary.md. The record lives in the switch row's `extra` JSON of the one
control store (control.py): `{"temporary_stop": {...}}` or `{"standing": {"rule": ...}}`; a Temporary Stop's row has
`until` = its age-out, so every admission reader stops binding at the age-out by itself, and `sweep` (each upkeep
pass) lifts the row as a control act and writes one Conductor log line.

    python3 src/RimMandrake/rimflow/temporary_stop.py show              the two lists (and UNCLASSED)
    python3 src/RimMandrake/rimflow/temporary_stop.py sweep [--apply]   lift the stops past their age-out
    python3 src/RimMandrake/rimflow/temporary_stop.py scan              exit 1 when code writes an unclassed row
"""
import datetime as dt
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# budget: danger=a pause outlives its reason and nobody lifts it (seven launcher families off from 2026-12-14 to his
# budget: card of 8:21 AM PST 2026-12-15 under a stop with no end; a GimmeSomeSlack off stayed 43.5 h past its reason);
# budget: evidence=his ruling of 8:27 AM PST 2026-12-15: "the default age-out is 1 day from the stop's start";
# budget: ends no work: the stop lifts and the work it held starts again; `pipe off --ages-out` states another
DEFAULT_AGE_OUT_S = 86400
NOT_STATED = "not stated"
MISSING_MARK = "MISSING: ask him once"
RULING = "RIMMANDRAKE_BUILD_THE_TEMPORARY_STOP_AS_AN_OFFICIAL_OBJECT"
LOG_HEAD = "TEMPORARY STOP AGED OUT"
PACIFIC = "America/Los_Angeles"
# The writers of a switch row that classify it (control._switch through temporary_stop.repair; control.stop's `book`;
# the restore of an undo and of a settings import, which put back a row with its own extra; the import of his
# owner-layer holds, standing by their layer; act replay). Any other site that writes
# a switch row is refused by `publish_scan` (promise an-unclassed-switch-off-is-refused-at-publish).
UNCLASSED_WRITERS_ALLOWED = {
    "src/RimMandrake/rimflow/control.py": ("_switch", "book", "_undo"),
    "src/RimMandrake/rimflow/control_settings.py": ("_put_switch", "_import_owner_in_txn", "_replay_switch"),
}
_WRITE_RX = re.compile(r"\b(?:(?:INSERT|REPLACE)\s+(?:OR\s+\w+\s+)?INTO|UPDATE(?:\s+OR\s+\w+)?)\s+switches\b", re.I)
def _tz():
    from zoneinfo import ZoneInfo
    return ZoneInfo(PACIFIC)


def pac(t):
    return dt.datetime.fromtimestamp(float(t), _tz()).strftime("%a %b %-d %Y, %-I:%M %p %Z")


def parse_when(text, now):
    """-> epoch seconds of `text` (a number of epoch seconds; a duration Ns|Nm|Nh|Nd from `now`; a Pacific date
    `YYYY-MM-DD [HH:MM]`, `Wed Dec 16 3:00 PM PST` or an ISO time), or None when it is no time (an event)."""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    s = str(text).strip().rstrip(".").strip()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([smhd])", s.lower())
    if m:
        return now + float(m.group(1)) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[m.group(2)]
    try:
        d = dt.datetime.fromisoformat(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=_tz())
        return d.timestamp()
    except ValueError:
        pass
    core = re.sub(r"\s+(PST|PDT|PT)$", "", s)
    if not re.search(r"\d", core):     # an event in words ("after the sitting"): no time, and no clock read
        return None
    year = dt.datetime.fromtimestamp(now, _tz()).year
    for fmt, has_year in (("%Y-%m-%d %H:%M", True), ("%a %b %d %I:%M %p", False), ("%b %d %I:%M %p", False),
                          ("%a %b %d %Y %I:%M %p", True), ("%a %b %d %Y, %I:%M %p", True)):
        try:
            d = dt.datetime.strptime(core, fmt)
        except ValueError:
            continue
        if not has_year:
            d = d.replace(year=year)
            if d.replace(tzinfo=_tz()).timestamp() < now - 180 * 86400:
                d = d.replace(year=year + 1)
        return d.replace(tzinfo=_tz()).timestamp()
    return None


def record(targets, *, what=None, why=None, expected_end=None, ages_out=None, stated_by="conductor",
           owner_words=None, now=None, expected_end_at=None):
    """-> (the Temporary Stop record, the parts that were filled by default). Nothing is refused: a missing part gets
    its default and is listed, so the Conductor asks him once (CLAUDE.md §A fault of form is repaired)."""
    now = time.time() if now is None else float(now)
    targets = list(targets)
    missing = []
    if not (what or "").strip():
        what, _ = "new starts on %s" % ", ".join(targets), missing.append("what")
    if not (why or "").strip():
        why, _ = NOT_STATED, missing.append("why")
    if not (str(expected_end or "")).strip():
        expected_end, _ = NOT_STATED, missing.append("expected_end")
    at = parse_when(ages_out, now) if ages_out not in (None, "") else None
    if at is None:
        at = now + DEFAULT_AGE_OUT_S
        missing.append("ages_out")
    if expected_end_at is None and expected_end != NOT_STATED:
        expected_end_at = parse_when(expected_end, now)
    rec = {"what": what.strip(), "why": why.strip(), "expected_end": str(expected_end).strip(),
           "expected_end_at": expected_end_at, "ages_out_at": at, "started_at": now,
           "stated_by": "user" if stated_by == "user" else "conductor", "owner_words": owner_words or None,
           "targets": targets, "missing": missing}
    return rec, missing


def _extra(row):
    try:
        x = row["extra"]
    except (KeyError, IndexError):
        return {}
    if isinstance(x, dict):
        return x
    try:
        return json.loads(x) if x else {}
    except (ValueError, TypeError):
        return {}


def repair(scope, why, owner_said=None, until=None, extra=None, now=None):
    """The one classifier of a control switch-off at its write (control._switch, control.stop). -> (until, extra,
    missing). A standing hold keeps no `until`; anything else is a Temporary Stop, its missing parts filled."""
    now = time.time() if now is None else float(now)
    x = dict(extra or {})
    if x.get("standing"):
        return None, x, []
    rec = x.get("temporary_stop")
    if rec:
        rec = dict(rec)
        missing = list(rec.get("missing") or [])
        if scope not in (rec.get("targets") or []):
            rec["targets"] = list(rec.get("targets") or []) + [scope]
    else:
        end = x.get("end")
        # no clock read on this path (`pipe hold` imports it): a given until is the expected end, by its time
        expected = ("its end condition reads true (%s)" % end_text(end)) if end else (
            "the time given with it (its until)" if until else None)
        rec, missing = record([scope], why=why, expected_end=expected, ages_out=until, now=now,
                              stated_by="user" if owner_said else "conductor", owner_words=owner_said,
                              expected_end_at=float(until) if until and not end else None)
    x["temporary_stop"] = rec
    return rec["ages_out_at"], x, missing


def end_text(end):
    if not isinstance(end, dict):
        return str(end)
    return "%s:%s" % (end.get("kind"), end.get("item") or end.get("mod") or end.get("cmd") or "")


def kind(row):
    """-> 'standing' | 'temporary' | 'unclassed' of one switch row (an owner-layer row is his hold: standing)."""
    if row["layer"] == "owner":
        return "standing"
    x = _extra(row)
    if x.get("standing"):
        return "standing"
    if x.get("temporary_stop"):
        return "temporary"
    return "unclassed"


def rule_of(row):
    if row["layer"] == "owner":
        return "his hold (standing_rulings.md §Owner hold): %s" % (row["said"] or row["why"])
    return str((_extra(row).get("standing") or {}).get("rule") or NOT_STATED)


def due(row, now):
    rec = _extra(row).get("temporary_stop") or {}
    at = rec.get("expected_end_at")
    return bool(at) and now >= float(at)


def _left(row, now):
    rec = _extra(row).get("temporary_stop") or {}
    s = float(rec.get("ages_out_at") or row["until"] or now) - now
    return "%d h left" % int(s // 3600) if s >= 3600 else "%d min left" % max(0, int(s // 60))


def _apac(rec):
    return pac(rec["ages_out_at"]) if rec.get("ages_out_at") else NOT_STATED


def four_parts(rec):
    return "WHAT: %s | WHY: %s | EXPECTED END: %s | AGES OUT: %s" % (
        rec.get("what"), rec.get("why"), rec.get("expected_end"), _apac(rec))


def template(rec, missing=()):
    """-> the four-part template, each part filled by default marked so the Conductor asks him once."""
    mark = lambda k: ("   <- %s" % MISSING_MARK) if k in missing else ""      # noqa: E731
    return ["TEMPORARY STOP over %s, stated by %s%s" % (", ".join(rec.get("targets") or []), rec.get("stated_by"),
                                                       " (his words: %s)" % rec["owner_words"]
                                                       if rec.get("owner_words") else ""),
            "  WHAT: %s%s" % (rec.get("what"), mark("what")),
            "  WHY: %s%s" % (rec.get("why"), mark("why")),
            "  EXPECTED END: %s%s" % (rec.get("expected_end"), mark("expected_end")),
            "  AGES OUT: %s%s" % (_apac(rec), mark("ages_out"))]


def one_line(rec, missing=()):
    """-> the four-part template on one line (a `pipe` act prints at most 3 lines), each default part marked."""
    mark = lambda k: (" [%s]" % MISSING_MARK) if k in missing else ""      # noqa: E731
    return "WHAT: %s%s | WHY: %s%s | EXPECTED END: %s%s | AGES OUT: %s%s | by %s" % (
        rec.get("what"), mark("what"), rec.get("why"), mark("why"), rec.get("expected_end"), mark("expected_end"),
        _apac(rec), mark("ages_out"), rec.get("stated_by"))


def lists(rows, now):
    """-> the two lists that `pipe show` prints (and UNCLASSED, when any row is neither)."""
    temp = [r for r in rows if kind(r) == "temporary"]
    stand = [r for r in rows if kind(r) == "standing"]
    other = [r for r in rows if kind(r) == "unclassed"]
    out = ["TEMPORARY STOPS (%d):" % len(temp)]
    for r in temp:
        rec = _extra(r)["temporary_stop"]
        out.append("  %s%s: %s (%s; by %s)" % (r["scope"], " DUE" if due(r, now) else "", four_parts(rec),
                                               _left(r, now), rec.get("stated_by")))
    out.append("STANDING HOLDS (%d):" % len(stand))
    out += ["  %s: RULE: %s" % (r["scope"], rule_of(r)) for r in stand]
    if other:
        out.append("UNCLASSED (%d): neither a Temporary Stop nor a standing hold; lift each and put it again with its "
                   "class, and ./publish refuses code that writes a new one:" % len(other))
        out += ["  %s: %s" % (r["scope"], str(r["why"])[:200]) for r in other]  # cut-ok: terminal display
    return out


def mod_label(rows, now):
    """-> the short state of one mod's switch rows for the mod table of `pipe show`."""
    for r in rows:
        if r["layer"] == "owner":
            return "HELD BY OWNER (standing)"
    for r in rows:
        if kind(r) == "temporary":
            return "TEMPORARY STOP%s (%s)" % (" DUE" if due(r, now) else "", _left(r, now))
    for r in rows:
        if kind(r) == "standing":
            return "STANDING HOLD: %s" % rule_of(r)
    return "UNCLASSED: %s" % (rows[0]["why"] if rows else "")


def sweep(apply=True, now=None, p=None, log=None):
    """Lift every Temporary Stop at or past its age-out: one control act (`pipe on`) whose why carries the four parts,
    and one Conductor log line. A standing hold is never touched. -> [{scope, act, why}] lifted (or due, dry)."""
    import control as C
    now = time.time() if now is None else float(now)
    c = C.read(p)
    try:
        rows = [dict(r) for r in c.execute("SELECT * FROM switches WHERE layer='control' AND until IS NOT NULL "
                                           "AND until<=?", (now,)).fetchall()]
    finally:
        c.close()
    out = []
    for r in rows:
        if kind(r) != "temporary":
            continue
        rec = _extra(r)["temporary_stop"]
        why = "Temporary Stop aged out (%s): %s" % (r["scope"], four_parts(rec))
        if not apply:
            out.append({"scope": r["scope"], "act": None, "why": why})
            continue
        res = C.switch(r["scope"], False, why, per_ruling=RULING, p=p, now=now, expect_act=r["act"])
        if res.get("changed_since_read"):
            continue
        out.append({"scope": r["scope"], "act": (res.get("act") or {}).get("id"), "why": why})
        _log("%s; stated by %s%s; act %s" % (why, rec.get("stated_by"), "; his words: %s" % rec["owner_words"]
                                            if rec.get("owner_words") else "", (res.get("act") or {}).get("id")),
             now, log)
    if apply:
        C.heartbeat("temporary_stop_sweep", p)
    return out


def _log(text, now, path=None):
    import detached_helper as DH
    DH.conductor_line(text, now, path=path, head=LOG_HEAD)


def safe_sweep(apply, now=None):
    """The tick's call: -> (lifted, None) or (None, cause); never raises."""
    try:
        return sweep(apply, now), None
    except Exception as e:      # noqa: BLE001  one step's fault never costs the tick; the next tick reads again
        return None, "%s: %s" % (type(e).__name__, e)


# ------------------------------------------------------------------ the publish scan
def _enclosing(tree):
    import ast
    owner = {}
    for fn in ast.walk(tree):
        if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for n in ast.walk(fn):
                owner.setdefault(id(n), [])
                owner[id(n)].append(fn.name)
    return owner


def publish_scan(paths=None):
    """-> one line per site that writes a switch row outside UNCLASSED_WRITERS_ALLOWED (empty: nothing to refuse).
    Selftests and acceptance fixtures write raw rows on purpose and are not read."""
    import ast
    import glob
    if paths is None:
        paths = [f for d in ("src/RimMandrake/rimflow", "src/RimMandrake/Utils")
                 for f in glob.glob(os.path.join(REPO, d, "**", "*.py"), recursive=True)
                 if not os.path.basename(f).startswith("selftest_") and "/acceptance/" not in f]
    hits = []
    for f in paths:
        try:
            src = open(f, encoding="utf-8").read()
        except (OSError, UnicodeDecodeError) as e:
            hits.append("%s: NOT READ (%s)" % (f, e))
            continue
        if "switches" not in src.lower() or not _WRITE_RX.search(src):
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError as e:
            hits.append("%s: NOT READ (%s)" % (f, e))
            continue
        rel = os.path.relpath(os.path.abspath(f), REPO)
        allowed = UNCLASSED_WRITERS_ALLOWED.get(rel, ())
        owners = _enclosing(tree)
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and _WRITE_RX.search(n.value):
                fns = owners.get(id(n), [])
                if not any(fn in allowed for fn in fns):
                    hits.append("%s:%d: writes a switch row outside the classifying writers (%s); write it through "
                                "control.switch or add the writer to temporary_stop.UNCLASSED_WRITERS_ALLOWED with "
                                "its class" % (rel, n.lineno, "/".join(fns) or "module level"))
    return hits


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="temporary_stop.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="verb", required=True)
    sub.add_parser("show")
    sub.add_parser("sweep").add_argument("--apply", action="store_true")
    sub.add_parser("scan")
    o = ap.parse_args(argv)
    import control as C
    now = time.time()
    if o.verb == "show":
        print("\n".join(lists(C.switches(None, now), now)))
        return 0
    if o.verb == "sweep":
        for r in sweep(o.apply, now):
            print(("LIFTED %s act %s: " % (r["scope"], r["act"]) if o.apply else "DUE %s: " % r["scope"]) + r["why"])
        return 0
    hits = publish_scan()
    print("\n".join(hits) if hits else "every writer of a switch row classifies it")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
