#!/usr/bin/env python3
"""Test time budgets: the record of each check, the fit of checks into a budget, and the one setting.

Page: design/specs/2026-12-04-test-time-budgets/boundary.md. Item RIMMANDRAKE_BUILD_TEST_TIME_BUDGETS_DOOR_120_SECONDS_NIGHTLY_ONE_HOUR.
A check holds a place inside a budget by its record: real catches per second of cost.

    test_budget.py show            the setting, whether the budget is on now and why, and the record's size
    test_budget.py on | off        write the one setting (off: the door, the tip check's guard and the nightly as before)
    test_budget.py rank [N]        the record, best score first (N rows, default 30)
"""
import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# The page: design/specs/2026-12-04-test-time-budgets/boundary.md, Limits. A check past a budget is deferred, never lost.
# budget: danger=a publish that waits (309 of 385 checks never red, 54 h); longest=2008s (worst wide publish, door record 2026-12-04); stays=the owner's limit of 2026-12-04
DOOR_BUDGET_S = 120
# The pointer moves only when every selected check of the pinned tip has run, so a run that ends at its budget moves
# nothing: the cut checks run again alone, and the next run starts 120 s later. On 2026-12-11 each landing that touched
# pipeline files selected 261 to 438 checks and took two or three runs of 600 s (second runs: 13 checks in 425 s, 12 in
# 570 s, 41 in 579 s, 44 in 597 s), 25 to 60 minutes a landing. One run now takes the whole selection.
# budget: danger=a tip check that never ends holds the verifier lock and the pointer; longest=786s (254 checks in one run, rm-tip-check.service journal 2026-12-11 03:06 PST; a whole pass of 326 checks took 719 s on 2026-12-06); the unit's TimeoutStartSec (10800 s) is above this number, the lock wait and the sync together
TIP_BUDGET_S = 7860
# budget: danger=a nightly that never ends and holds the machine into the day; longest=3903s (mod sweep 2026-11-30); stays=the owner's limit of 2026-12-04
NIGHTLY_BUDGET_S = 3600
# budget: danger=a dead tip check or runner sync lets landed work go unchecked; ends no work: past it the door gives back its full checks
POINTER_FRESH_S = 3600
WORKERS = 6           # the door's own pool (_run_tree_checks): an estimate of the fit, not a limit
# The landing after the door's checks (fetch, replay, push) is kept out of the door's 120 s of checks, so the publish ends
# inside its time from start to PUBLISHED (door_counts_from_the_publish_start). The reserve is the measured landing tail
# of the last TAIL_SAMPLE publishes (90th percentile of `total_s - checks_end_s` in the door's timing record); with no
# record yet, DOOR_TAIL_S.
# budget: danger=a publish whose checks end at 120 s and whose landing then runs past the door's time; ends no work: a
# reserve inside the budget; evidence=612 publishes of 2026-12-06 UTC that ran no check (commit, fetch, land, push):
# median 23 s, 90th percentile 47 s; budget-on publishes ran a median 146 s total with 120 s of checks
DOOR_TAIL_S = 30
TAIL_SAMPLE = 50
# budget: danger=the nightly passes its hour by the start and the landing outside its planned checks (3,637 s on
# 2026-12-05 and 3,660 s on 2026-12-06, rm-selftests-nightly.service against 3,600 s); ends no work: a reserve inside
# the hour, twice the worst measured overrun
NIGHTLY_TAIL_S = 120

# EVER RED OR CHEAP (design/specs/2026-12-11-tests-earn-their-place/boundary.md, part 5): a test runs at a landing (the
# door and the tip check) when it has a recorded red, or its median is CHEAP_S or less (or it has no record), or the
# change edits it or its row, or its row carries door_first; every other test runs in the nightly. The replay of the
# week (replay.md beside the page): 74 of 83 real reds kept at their landing, 171.7 of 278.3 check-hours.
# budget: danger=none: a selection line, not a limit on any work; ends no work; stays=the Conductor's rule of 2026-12-11 (EVER RED OR CHEAP, median 5 s or less)
CHEAP_S = 5.0
LANDING_LEFT_REL = os.path.join("test-budgets", "landing_left.json")
SETTING_REL = os.path.join("test-budgets", "setting.json")
NIGHTLY_RECORD_REL = os.path.join("test-budgets", "nightly_record.jsonl")
NIGHTLY_LEFT_OUT_REL = os.path.join("test-budgets", "nightly_left_out.json")
TIP_RECORD_REL = os.path.join("tip-check", "record.jsonl")


def rm_root():
    """The machine's RimMandrake root, as the door reads it (PUBLISH_RM_ROOT, else /home/mandrake/rm)."""
    return os.environ.get("PUBLISH_RM_ROOT", "/home/mandrake/rm")


def _write_json(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


# ---- the one setting ----------------------------------------------------------------------------------------------

def setting(root=None):
    """-> (on, why). Absent: on (the page's behaviour). Unreadable: off (today's behaviour), with the cause."""
    path = os.path.join(root or rm_root(), SETTING_REL)
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except FileNotFoundError:
        return True, "no setting written: on"
    except (OSError, ValueError) as e:
        return False, "the setting %s could not be read (%s): off, as before the budgets" % (path, e)
    if not isinstance(doc, dict) or not isinstance(doc.get("on"), bool):
        return False, "the setting %s holds no true/false `on`: off, as before the budgets" % path
    return doc["on"], "the setting says %s (%s)" % ("on" if doc["on"] else "off", doc.get("why") or "no reason given")


def write_setting(on, why, root=None):
    _write_json(os.path.join(root or rm_root(), SETTING_REL),
                {"on": bool(on), "why": why, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})


def budget_on(root=None, now=None):
    """-> (on, why): on whenever the one setting is on (door_keeps_its_budget_when_the_pointer_is_stale). `why` names
    the setting and whether the pointer guards: a stale pointer is said, and the door still fits its time. A deferred
    check waits for the tip check, which reads every range from the pointer, and the deadman promise on
    rm-tip-check.timer (reading.json, max_age 2h) rings if the tip check dies."""
    on, why = setting(root)
    if not on:
        return False, why
    import verified_pointer as VP
    guards, gwhy = VP.guarding(root or rm_root(), now=now)
    return True, gwhy if guards else "the pointer does not guard (%s); the budget stays on" % gwhy


def workers_now(cap_fn=None, n_fn=None):
    """-> (n, why): the checks that may run at once on this machine now, for the fit: the door's pool (WORKERS), less
    when the machine's check line allows fewer (treecheck_slots.checks_n). When rm-door-checks.slice bounds the door's
    checks (door_cgroup.bounded_info), the OS slice replaces the load-average cap; only when uncontained (or when an
    explicit cap_fn is given) does treecheck_slots.load_cap narrow the fit. Never raises."""
    import treecheck_slots as TS
    try:
        n = min(WORKERS, (n_fn or TS.checks_n)())
    except (OSError, ValueError) as e:
        return 1, "the check line could not be read (%s): 1 at a time" % e
    if cap_fn is None:
        import door_cgroup as DC
        info, _why = DC.bounded_info()
        if info is not None:
            return max(1, n), "bounded by %s" % info["slice"]
    try:
        cap, why = (cap_fn or TS.load_cap)()
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        return 1, "the load cap could not be read (%s): 1 at a time" % e
    if isinstance(cap, int) and not isinstance(cap, bool):
        return max(1, min(n, cap)), why
    return max(1, n), why or "under the load line"


# ---- the record ---------------------------------------------------------------------------------------------------

class Record:
    """Per check: runs, catches, seconds. `skipped` counts lines that could not be parsed; `sources` names each log and
    whether it was read ('read', 'none yet' or the error)."""

    def __init__(self):
        self.runs, self.catches, self.seconds = {}, {}, {}
        self.reds = set()       # every check with a recorded red: tip check rc red, door red of a REFUSED publish, nightly FAIL
        self.skipped, self.sources = 0, {}
        self.tails = []         # the door's landing tails, oldest first (door_counts_from_the_publish_start)

    def tail_s(self):
        """The landing reserve of the door: the 90th percentile (nearest rank) of the last TAIL_SAMPLE tails, else
        DOOR_TAIL_S."""
        last = sorted(self.tails[-TAIL_SAMPLE:])
        return _percentile(last, 90) if last else float(DOOR_TAIL_S)

    def add_run(self, test, seconds, catch=0.0):
        self.runs[test] = self.runs.get(test, 0) + 1
        self.catches[test] = self.catches.get(test, 0.0) + catch
        if seconds is not None and seconds >= 0:
            self.seconds.setdefault(test, []).append(float(seconds))

    def median_s(self, test, default=None):
        s = self.seconds.get(test)
        return statistics.median(s) if s else default

    def typical_s(self):
        """The median over all checks' medians: the estimate of a check with no record."""
        meds = [statistics.median(v) for v in self.seconds.values() if v]
        return statistics.median(meds) if meds else 30.0

    def score(self, test, typical=None):
        cost = self.median_s(test, typical if typical is not None else self.typical_s())
        return (self.catches.get(test, 0.0) + 1.0) / (self.runs.get(test, 0) + 1.0) / max(cost, 0.1)


def _lines(path, rec):
    try:
        with open(path, encoding="utf-8") as f:
            rec.sources[path] = "read"
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    doc = json.loads(ln)
                except ValueError:
                    rec.skipped += 1
                    continue
                if isinstance(doc, dict):
                    yield doc
                else:
                    rec.skipped += 1
    except FileNotFoundError:
        rec.sources[path] = "none yet"
    except OSError as e:
        rec.sources[path] = "could not read: %s" % e


def _red(rc):
    """A red exit. The could-not-look status (unmeasured_exit.py) took no reading: no red, no catch."""
    from unmeasured_exit import UNMEASURED_RC
    return rc not in (0, None, UNMEASURED_RC)


def read_door(path, rec):
    """The door's timing record: a red check of a REFUSED publish is a catch (split among its reds); a red in a publish
    that landed is a run and no catch."""
    for doc in _lines(path, rec):
        checks = doc.get("checks")
        if not isinstance(checks, list):
            rec.skipped += 1
            continue
        refused = str(doc.get("result") or "").startswith("REFUSED")
        end, total = doc.get("checks_end_s"), doc.get("total_s")
        if (str(doc.get("result") or "").startswith("PUBLISHED") and isinstance(end, (int, float))
                and isinstance(total, (int, float)) and total >= end):
            rec.tails.append(float(total) - float(end))
        first = {}
        for c in checks:                    # a test's first run in the publish is the candidate's (later: compare, rerun)
            if isinstance(c, dict) and isinstance(c.get("test"), str) and c["test"] not in first:
                first[c["test"]] = c
        reds = [t for t, c in first.items() if _red(c.get("rc"))]
        share = (1.0 / len(reds)) if (refused and reds) else 0.0
        if refused:
            rec.reds.update(reds)
        for t, c in first.items():
            s = c.get("s")
            rec.add_run(t, s if isinstance(s, (int, float)) else None, share if t in reds else 0.0)


def read_tip(path, rec):
    """The tip check's record: each check run; a confirmed new red is a catch."""
    for doc in _lines(path, rec):
        checks, new_reds = doc.get("checks"), doc.get("new_reds", [])
        if (not isinstance(checks, list) or not isinstance(new_reds, list)
                or any(not isinstance(t, str) for t in new_reds)
                or any(not isinstance(c, dict) or not isinstance(c.get("test"), str) for c in checks)):
            rec.skipped += 1
            continue
        new = set(new_reds)
        rec.reds.update(new)
        for c in checks:
            if _red(c.get("rc")):
                rec.reds.add(c["test"])
            s = c.get("s")
            rec.add_run(c["test"], s if isinstance(s, (int, float)) else None, 1.0 if c["test"] in new else 0.0)


def read_nightly(path, rec):
    """The nightly's record, one line a night ({"at", "tests": {test: [state, seconds]}}): a FAIL after a PASS the night
    before is a catch."""
    last = {}
    for doc in _lines(path, rec):
        tests = doc.get("tests")
        if not isinstance(tests, dict):
            rec.skipped += 1
            continue
        this_night = {}
        for t, row in tests.items():
            if not (isinstance(row, list) and len(row) == 2):
                rec.skipped += 1
                continue
            state, s = row
            if state == "FAIL":
                rec.reds.add(t)
            catch = 1.0 if (state == "FAIL" and last.get(t) == "PASS") else 0.0
            rec.add_run(t, s if isinstance(s, (int, float)) else None, catch)
            this_night[t] = state
        last = this_night


def door_log_path(top):
    """The door's timing record for `top` (door_timing.log_path), or None."""
    import door_timing
    try:
        return door_timing.log_path(top)
    except OSError:
        return None


def record(top=None, root=None, door_log=None):
    """-> Record from the door's, the tip check's and the nightly's logs."""
    root = root or rm_root()
    rec = Record()
    dl = door_log if door_log is not None else (door_log_path(top) if top else None)
    if dl:
        read_door(dl, rec)
    read_tip(os.path.join(root, TIP_RECORD_REL), rec)
    read_nightly(os.path.join(root, NIGHTLY_RECORD_REL), rec)
    return rec


# ---- the line on the Maturation page ------------------------------------------------------------------------------

TIP_READING_REL = os.path.join("tip-check", "reading.json")


def _percentile(sorted_vals, pct):
    """Nearest rank: the smallest value with at least `pct` percent of the values at or below it."""
    n = len(sorted_vals)
    return sorted_vals[max(1, -(-n * pct // 100)) - 1]


def _door_part(door_log):
    """-> the door half of the line (maturation_page_shows_door_time)."""
    if not door_log:
        return "Publish door: COULD NOT LOOK (no door timing log is named for this clone)."
    secs, skipped = [], 0
    try:
        with open(door_log, encoding="utf-8") as f:
            for ln in f:
                if not ln.strip():
                    continue
                try:
                    doc = json.loads(ln)
                except ValueError:
                    skipped += 1
                    continue
                if not isinstance(doc, dict):
                    skipped += 1
                elif str(doc.get("budget") or "").startswith("on"):
                    t = doc.get("total_s")
                    if isinstance(t, (int, float)) and not isinstance(t, bool):
                        secs.append(float(t))
    except FileNotFoundError:
        return "Publish door: COULD NOT LOOK (the door timing log %s does not exist)." % door_log
    except OSError as e:
        return "Publish door: COULD NOT LOOK (the door timing log %s could not be read: %s)." % (door_log, e)
    tail = " (%d unreadable log line(s) skipped)" % skipped if skipped else ""
    if not secs:
        return "Publish door: no publish has run with the %d s budget on yet%s." % (DOOR_BUDGET_S, tail)
    secs.sort()
    return ("Publish door: %d %s ran with the budget on: median %.0f s, 90th percentile %.0f s, worst %.0f s "
            "(budget %d s)%s." % (len(secs), "publish" if len(secs) == 1 else "publishes", statistics.median(secs), _percentile(secs, 90), secs[-1], DOOR_BUDGET_S, tail))


def _tip_part(root):
    path = os.path.join(root, TIP_READING_REL)
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except FileNotFoundError:
        return "Tip check: COULD NOT LOOK (no reading at %s)." % path
    except (OSError, ValueError) as e:
        return "Tip check: COULD NOT LOOK (the reading %s could not be read: %s)." % (path, e)
    s = doc.get("seconds") if isinstance(doc, dict) else None
    if not isinstance(s, (int, float)) or isinstance(s, bool):
        return "Tip check: COULD NOT LOOK (the reading %s holds no seconds)." % path
    return "Tip check: its last pass took %.0f s (budget %d s)." % (s, TIP_BUDGET_S)


def door_time_line(top=None, root=None, door_log=None):
    """-> one line for the Maturation page: the door's time with the budget on, and the tip check's last pass, each
    against its budget. A source that cannot be read says COULD NOT LOOK for its half, never 0. Never raises."""
    root = root or rm_root()
    if door_log is None:
        try:
            door_log = door_log_path(top) if top else None
        except (OSError, subprocess.SubprocessError) as e:
            return "Publish door: COULD NOT LOOK (%s). %s" % (e, _tip_part(root))
    return _door_part(door_log) + " " + _tip_part(root)


# ---- the fit ------------------------------------------------------------------------------------------------------

SCORE = "score"            # the tip check's and the nightly's order: catches per second, highest first
SHORTEST = "shortest"      # the door's order (door_fits_the_shortest_first): shortest median first


def order(tests, rec, first=(), by=SCORE, near=()):
    """-> `tests` in record order: the ones in `first` (the change edits them, or a door_first guard) first, then the
    ones in `near` (door_runs_the_checks_near_the_change_first; only the door passes it), then the rest by score,
    highest first (SCORE), or by median seconds, shortest first (SHORTEST); ties by name, so the order is the same on
    every run."""
    typical = rec.typical_s()
    first, near = set(first), set(near)
    if by == SHORTEST:
        return sorted(tests, key=lambda t: (t not in first, t not in near, rec.median_s(t, typical), t))
    return sorted(tests, key=lambda t: (t not in first, t not in near, -rec.score(t, typical), t))


def fit(tests, rec, budget_s, first=(), workers=WORKERS, by=SCORE, near=()):
    """-> (kept, left_out): `tests` (names) in record order, kept while the estimated wall time of the kept set fits
    `budget_s` on `workers` workers (each check on the least-loaded worker, by its median seconds). A check that does not
    fit is left out and the fit goes on with the next."""
    typical = rec.typical_s()
    load = [0.0] * max(1, workers)
    kept, left = [], []
    for t in order(tests, rec, first, by=by, near=near):
        s = rec.median_s(t, typical)
        i = min(range(len(load)), key=load.__getitem__)
        if load[i] + s <= budget_s:
            load[i] += s
            kept.append(t)
        else:
            left.append(t)
    return kept, left


def tip_reds(root=None):
    """-> {test: output} the tip check recorded as red on main (tip_check state `reds_on_main` and `reds`)."""
    path = os.path.join(root or rm_root(), "tip-check", "state.json")
    try:
        with open(path, encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError):
        return {}
    out = {}
    for key in ("reds_on_main", "reds"):
        v = st.get(key)
        if isinstance(v, dict):
            out.update({k: str(x) for k, x in v.items()})
    return out


# ---- EVER RED OR CHEAP: the tests that earn their place at a landing ------------------------------------------------

def row_file(test, kind):
    """-> the repo path of a pipeline test's own row (pipeline_tests.d/tests/<row>.json), or None for a tree check (its
    row is one line of publish_tree_checks.json, a file every tree check shares)."""
    if kind != "pipeline check":
        return None
    import shared_lists
    return "%s/tests/%s" % (shared_lists.PIPELINE_DIR, shared_lists.row_name(test))


def earns_a_place(test, rec, changed, row=None, kind="pipeline check", near=False):
    """-> why `test` runs at this landing (edited, door_first, near the change, red before, cheap, no record), or None:
    the nightly runs it. `changed` is the landing's changed paths (a set); `near`: near_the_change names the test."""
    if test in changed or (row_file(test, kind) or "\0") in changed:
        return "edited"
    if str((row or {}).get("door_first") or "").strip():
        return "door_first"
    if near:
        return "near the change"
    if test in rec.reds:
        return "red before"
    m = rec.median_s(test)
    if m is None:
        return "no record"
    return "cheap" if m <= CHEAP_S else None


def landing_selection(rows, rec, changed, keep=(), near=()):
    """EVER RED OR CHEAP on a landing's selection (a filter of today's read rule, never a widening). rows: {test: (kind,
    row)}; keep: tests that run whatever the rule says (an alarmed check, a held red, a deadline-cut check); near: the
    tests near_the_change names (the door's alone). With the changed paths unknown (None) every test runs. -> (kept
    tests in order, {test: why} kept, [tests left to the nightly])."""
    if changed is None:
        return list(rows), {t: "the change is unknown" for t in rows}, []
    ch, why, left, near = set(changed), {}, [], set(near)
    for t, (kind, row) in rows.items():
        w = "kept" if t in keep else earns_a_place(t, rec, ch, row, kind, near=t in near)
        if w:
            why[t] = w
        else:
            left.append(t)
    return [t for t in rows if t in why], why, left


# an import line: `import a.b as c, d` or `from a.b import (c, d as e)` (near_the_change reads these, never the AST)
_IMPORT_LINE = re.compile(r"^[ \t]*(?:import[ \t]+([^\n#;]+)|from[ \t]+([\w.]+)[ \t]+import[ \t]+(\([^)]*\)|[^\n#;]+))",
                          re.M)


def _imported_names(text):
    """-> the last dotted part of each module an import line of `text` names, and each name a `from` line imports."""
    names = set()
    for m in _IMPORT_LINE.finditer(text):
        if m.group(1):
            names |= {x.split()[0].split(".")[-1] for x in m.group(1).split(",") if x.split()}
        else:
            names.add(m.group(2).split(".")[-1])
            names |= {x.split()[0] for x in m.group(3).strip("() \t\n").replace("\n", " ").split(",") if x.split()}
    return names


def near_the_change(tree, rows, changed):
    """door_runs_the_checks_near_the_change_first: -> {test: why} for each selected check that the change touches at
    first hand: its row's `inputs` names a changed path literally (no glob), or its own file imports a changed .py
    module one step away (an import line naming the module, where the module sits in the test's folder, its parent or
    run_selftests._IMPORT_DIRS, the folders the import graph resolves), or names the changed path as a string. Never the
    import graph's longer paths, a recorded read or a glob. rows: {test: (kind, row)}. A test the change edits is not
    listed here (it is `edited`). Instances: the door of 74df0a76d2 (405 selected) deferred
    selftest_any_provider_launch_kinds.py, whose row names maturation_dispatch.py, and selftest_one_live_run_per_mod.py,
    which imports it; both went red on main. A file that cannot be read makes no check near (the import graph's
    selection stands). Import lines are read as text: the parse of every selected test (run_selftests._direct_deps)
    took 7 to 11 s of the door's 120 s on 585 rows, these lines 0.3 s (2026-12-13)."""
    import run_selftests as RS
    ch = set(changed or ())
    if not ch:
        return {}
    by_stem = {}
    for p in ch:
        if p.endswith(".py"):
            by_stem.setdefault(os.path.basename(p)[:-3], []).append(p)
    out = {}
    for t, (_kind, row) in rows.items():
        if t in ch:
            continue
        named = sorted(g for g in ((row or {}).get("inputs") or ()) if isinstance(g, str) and g in ch and g != t
                       and not any(c in g for c in "*?["))
        if named:
            out[t] = "its row names %s" % named[0]
            continue
        if not by_stem or not t.endswith(".py"):
            continue
        # a file can import a changed module only where the module's stem is in its text: the rest are not read further
        stems = [s for s in by_stem]
        try:
            with open(os.path.join(tree, t), encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        stems = [s for s in stems if s in text]
        if not stems:
            continue
        here = os.path.dirname(t)
        dirs = {here, os.path.dirname(here)} | set(RS._IMPORT_DIRS)
        imported = _imported_names(text)
        hit = sorted(p for s in stems for p in by_stem[s] if p != t
                     and ((s in imported and os.path.dirname(p) in dirs) or p in text))
        if hit:
            out[t] = "it imports %s" % hit[0]
    return out


def note_landing_left(tests, base, tip, root=None):
    """Add the tests a landing left to the nightly to the day's list (`landing_left.json`): per test the earliest base
    and the newest tip, so a nightly red names the day's range. -> None, or why it was not written."""
    doc, _why = read_landing_left(root)
    left = doc.get("tests") if isinstance(doc.get("tests"), dict) else {}
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for t in tests:
        e = left.get(t) if isinstance(left.get(t), dict) else {}
        left[t] = {"base": e.get("base") or base, "tip": tip, "since": e.get("since") or at, "last": at}
    try:
        _write_json(os.path.join(root or rm_root(), LANDING_LEFT_REL), {"at": at, "tests": left})
        return None
    except OSError as e:
        return str(e)


def read_landing_left(root=None):
    """-> (doc, None) or ({}, why): the day's list of tests the landings left to the nightly."""
    path = os.path.join(root or rm_root(), LANDING_LEFT_REL)
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        return (doc, None) if isinstance(doc, dict) else ({}, "unreadable: not an object")
    except FileNotFoundError:
        return {}, "none yet"
    except (OSError, ValueError) as e:
        return {}, "unreadable: %s" % e


def settle_landing_left(ran, reds, root=None):
    """After the nightly: drop every test it ran from the day's list. -> {test: {base, tip}} of the reds that the list
    held (each is alarmed as a tip check red, with the day's range)."""
    doc, _why = read_landing_left(root)
    left = doc.get("tests") if isinstance(doc.get("tests"), dict) else {}
    fired = {t: left[t] for t in reds if isinstance(left.get(t), dict)}
    rest = {t: e for t, e in left.items() if t not in set(ran)}
    if rest != left:
        try:
            _write_json(os.path.join(root or rm_root(), LANDING_LEFT_REL), dict(doc, tests=rest))
        except OSError as e:
            print("WARNING: the landing-left list was not settled (%s)" % e, flush=True)
    return fired


# ---- the nightly ----------------------------------------------------------------------------------------------------

def write_nightly_record(results, root=None):
    """Append one night: results is {test: (state, seconds)}. Never raises for a record that cannot be written."""
    path = os.path.join(root or rm_root(), NIGHTLY_RECORD_REL)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                "tests": {t: [st, round(float(s), 2)] for t, (st, s) in results.items()}},
                               sort_keys=True) + "\n")
        return None
    except (OSError, ValueError, TypeError) as e:
        print("WARNING: the nightly record was not written (%s)" % e, flush=True)
        return str(e)


def write_left_out(door, mods, why, root=None):
    _write_json(os.path.join(root or rm_root(), NIGHTLY_LEFT_OUT_REL),
                {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "door": sorted(door), "mods": sorted(mods),
                 "why": why})


def read_left_out(root=None):
    """-> (doc, None) or ({}, why)."""
    path = os.path.join(root or rm_root(), NIGHTLY_LEFT_OUT_REL)
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        if not isinstance(doc, dict):
            return {}, "unreadable: not an object"
        return doc, None
    except FileNotFoundError:
        return {}, "none yet"
    except (OSError, ValueError) as e:
        return {}, "unreadable: %s" % e


def nightly_plan(door_tests, mod_tests, rec, budget_s=NIGHTLY_BUDGET_S, door_workers=WORKERS, mod_workers=WORKERS,
                 first=()):
    """-> (door_kept, mod_kept, door_left, mod_left): one order over both kinds, fit into the nightly's hour. The door
    checks run first, on the machine's check line (door_workers, workers_now at the start), then the mod tests on the
    runner's own pool (mod_workers): a test is kept while the door part's wall plus the mod part's wall, each placed on
    its least-loaded worker by its median seconds, still fits `budget_s`. first: the tests the day's landings left to the
    nightly (EVER RED OR CHEAP), placed before the record order."""
    typical = rec.typical_s()
    d, m = set(door_tests), set(mod_tests) - set(door_tests)
    door_load, mod_load = [0.0] * max(1, door_workers), [0.0] * max(1, mod_workers)
    kept, left = [], []
    for t in order(list(dict.fromkeys(list(door_tests) + list(mod_tests))), rec, first=first):
        s = rec.median_s(t, typical)
        load = door_load if t in d else mod_load
        i = min(range(len(load)), key=load.__getitem__)
        load[i] += s
        if max(door_load) + max(mod_load) <= budget_s:
            kept.append(t)
        else:
            load[i] -= s
            left.append(t)
    return ([t for t in kept if t in d], [t for t in kept if t in m],
            [t for t in left if t in d], [t for t in left if t in m])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("on", "off"):
        p = sub.add_parser(name)
        p.add_argument("--why", default="", help="why (recorded beside the setting)")
    sub.add_parser("show")
    r = sub.add_parser("rank")
    r.add_argument("n", nargs="?", type=int, default=30)
    a = ap.parse_args(argv)
    if a.cmd in ("on", "off"):
        write_setting(a.cmd == "on", a.why)
        print("test budgets %s (%s)" % (a.cmd, os.path.join(rm_root(), SETTING_REL)))
        return 0
    top = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    if a.cmd == "show":
        on, why = setting()
        live, lwhy = budget_on()
        rec = record(top)
        print("setting: %s (%s)" % ("on" if on else "off", why))
        print("budget now: %s (%s)" % ("ON" if live else "OFF: today's full checks", lwhy))
        print("budgets: door %d s, tip check %d s, nightly %d s" % (DOOR_BUDGET_S, TIP_BUDGET_S, NIGHTLY_BUDGET_S))
        print("record: %d checks, %d lines skipped; sources: %s" % (len(rec.runs), rec.skipped, rec.sources))
        return 0
    rec = record(top)
    typical = rec.typical_s()
    print("%-70s %6s %7s %8s %10s" % ("check", "runs", "catches", "median_s", "score"))
    for t in order(list(rec.runs), rec)[:a.n]:
        print("%-70s %6d %7.2f %8.1f %10.5f" % (t[-70:], rec.runs[t], rec.catches.get(t, 0.0),
                                               rec.median_s(t, typical), rec.score(t, typical)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
