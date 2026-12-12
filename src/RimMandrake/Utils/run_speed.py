#!/usr/bin/env python3
"""run_speed.py - a standing record of how fast detached runs are on SteveDesktop's large disk against its fast disk.

Page: design/specs/2026-12-11-run-speed-record/boundary.md. Readings that it is judged against:
design/specs/2026-12-11-stevedesktop-two-disks/measurements.md. The owner, about 4:40 PM PST 2026-12-11: "Let's watch
the speed of items on the big disk carefully on Steve desktop."

    run_speed.py row <unit>        write the run's row once (return_clone does this for every run that ends)
    run_speed.py backfill          write the row of every finished run that has none
    run_speed.py report [--tell]   per job kind, the large-disk rows against the fast-disk rows, and the two_readings
                                   verdict of each ratio; --tell writes the Conductor line for a FAIL or a slow step

A row is built from two records that already exist (the run's record in the dispatcher folder and the publish door's own
line per publish, door_timing.py) and from `clone_s` that detached_helper adds to the run record. Each value is a number
or "UNMEASURED: <cause>", never 0 and never absent. No model is in the loop.

Exit: 0 done; 3 could not look (the run records or the rows file could not be read).
"""
import json
import os
import re
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "rimflow")]
import door_timing as DT      # noqa: E402
import two_readings as TR     # noqa: E402
import work_disk as WD        # noqa: E402

ROWS_ENV = "RM_RUN_SPEED_LOG"
ROWS_NAME = "run_speed.jsonl"
TOLD_NAME = "run_speed_told.json"
HEAD = "RUN SPEED"
KINDS = ("helper", "mod")
MEASURES = ("clone_s", "tree_wait_s", "publish_s", "tree_check_s", "tool_seconds", "model_seconds")
# The steps that only the disk decides (the writing of a tree). The others carry the item's own work, which differs from
# run to run, so their verdicts print for context and never tell the Conductor.
DISK_STEPS = ("clone_s", "tree_wait_s")

# Danger: a verdict from one or two runs reads the items' work as much as the disk. Evidence: the trial page repeats one
# job and gets 198.0 s and 128.6 s (a spread of 1.54 times); a median of three cannot be moved by one outlier run.
MIN_ROWS = 3
# Danger: a disk step far beyond anything the trial saw means the machine is in a state the trial did not measure (ten runs
# at once on the large volume is "not measured" there). Evidence: the largest spread of one job between two trial repeats
# is 1.54 times, so 2.0 times the worst trial value lies above the spread the trial itself shows.
SLOW_FACTOR = 2.0
# The worst large-disk values of the trial page (measurements.md): a slim clone 25.4 s, a full clone 86.1 s, a fresh tree
# 91.4 s.
TRIAL_WORST_S = {("helper", "clone_s"): 25.4, ("mod", "clone_s"): 86.1, ("helper", "tree_wait_s"): 91.4,
                 ("mod", "tree_wait_s"): 91.4}
WORKS, FAILS = 1.0, 5.0     # the two readings of the trial page: the ratio large/fast when the disk works, when it fails
LOOK = "a fresh look at the same job on both disks (disk_trial.py) decides it"

ARCHMAGI = "mandrake@archmagi-wsl"      # the route to the Conductor's machine (CLAUDE.md of the repo; no Conductor log here)
SSH_TIMEOUT_S = 30                      # danger: a hung ssh holds a run's return; longest measured 0.3 s (2026-12-11), 100x


def unmeasured(cause):
    return "UNMEASURED: " + cause


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# ---- where the files are ------------------------------------------------------------------------------------------------

def door_log_path():
    return DT.log_path(REPO)


def rows_path():
    if os.environ.get(ROWS_ENV, "").strip():
        return os.environ[ROWS_ENV].strip()
    door = door_log_path()
    if door is None:
        raise OSError("no folder for the rows: no %s and no door log path on this clone" % ROWS_ENV)
    return os.path.join(os.path.dirname(door), ROWS_NAME)


def read_rows(path=None):
    path = path or rows_path()
    try:
        with open(path, encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    except FileNotFoundError:
        return []


# ---- the row ------------------------------------------------------------------------------------------------------------

_RUN_RX = re.compile(r'"run": "([^"]*)"')


def door_index(path=None, units=None):
    """-> ({unit: [door lines]}, None) or (None, why). One scan of the door log, however many runs ask: the log is 16 MB on
    a slow mount, and a scan per run reads it hundreds of times (671 runs). Only a line of a wanted unit is parsed."""
    path = path or door_log_path()
    if path is None:
        return None, "the door log has no path on this clone"
    out = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                m = _RUN_RX.search(line)
                if not m or (units is not None and m.group(1) not in units):
                    continue
                try:
                    out.setdefault(m.group(1), []).append(json.loads(line))
                except ValueError:
                    continue
    except OSError as e:
        return None, "the door log could not be read: %s" % e
    return out, None


def kind_of(rec):
    """-> (kind, None) or (None, why): helper for a slim clone, mod for a full one."""
    if rec.get("clone_kind") in KINDS:
        return rec["clone_kind"], None
    how = rec.get("clone_how") or ""
    if how.startswith("given"):
        return None, "the clone was given to the run, not made by its launch"
    if re.search(r"\bslim\b", how):
        return "helper", None
    if how.startswith("made") or re.search(r"\bfull\b", how):
        return "mod", None
    return None, "clone_how %r names no shape" % how[:60]


def publish_fields(unit, index, why):
    """-> the publish fields of a row for this run, each a number or UNMEASURED. index, why: door_index()'s answer."""
    rows = index.get(unit, []) if index is not None else None
    if rows is None:
        return {k: unmeasured(why) for k in ("publishes", "publish_s", "publish_max_s", "tree_wait_s", "tree_wait_max_s",
                                             "tree_check_s")}
    if not rows:
        none = unmeasured("the run made no publish (no door line names it)")
        return {k: none for k in ("publish_s", "publish_max_s", "tree_wait_s", "tree_wait_max_s", "tree_check_s")} | {
            "publishes": 0}
    totals = [r.get("total_s") for r in rows if is_num(r.get("total_s"))]
    f = {"publishes": len(rows)}
    f["publish_s"] = round(sum(totals), 2) if totals else unmeasured("no door line of the run has total_s")
    f["publish_max_s"] = round(max(totals), 2) if totals else f["publish_s"]
    treed = [r for r in rows if r.get("lane") not in (None, "none") and is_num(r.get("tree_wait_s"))]
    if treed:
        waits = [r["tree_wait_s"] for r in treed]
        f["tree_wait_s"], f["tree_wait_max_s"] = round(sum(waits), 2), round(max(waits), 2)
    else:
        none = unmeasured("no publish of this run made a tree (lane none)")
        f["tree_wait_s"], f["tree_wait_max_s"] = none, none
    checks = [c.get("s") for r in rows for c in (r.get("checks") or []) if c.get("kind") == "tree check"]
    f["tree_check_s"] = (round(sum(c for c in checks if is_num(c)), 2) if any(is_num(c) for c in checks)
                         else unmeasured("no tree check ran in this run's publishes"))
    return f


def make_row(rec, index=None, why=None):
    """-> the row of a finished run's record. index, why: door_index()'s answer; read here for this run when not handed in."""
    if index is None and why is None:
        index, why = door_index(units={rec.get("unit") or ""})
    unit = rec.get("unit") or ""
    disk, dwhy = WD.disk_of(rec.get("clone"))
    kind, kwhy = kind_of(rec)
    how = rec.get("clone_how") or ""
    if is_num(rec.get("clone_s")) and re.search(r"\bmade\b", how):
        clone_s = round(float(rec["clone_s"]), 2)
    elif how.startswith("reused"):
        clone_s = unmeasured("the clone was reused and synced, not made")
    elif how.startswith("given"):
        clone_s = unmeasured("the clone was given to the run, not made by its launch")
    else:
        clone_s = unmeasured("the run record has no clone_s (the run began before the field)")
    row = {"unit": unit, "item": rec.get("item"), "disk": disk or unmeasured(dwhy), "kind": kind or unmeasured(kwhy),
           "clone_s": clone_s}
    row.update(publish_fields(unit, index, why))
    for k in ("tool_seconds", "model_seconds"):
        row[k] = round(float(rec[k]), 2) if is_num(rec.get(k)) else unmeasured("the run record has no %s" % k)
    row["ended"] = rec.get("ended") if is_num(rec.get("ended")) else unmeasured("the run record has no ended")
    return row


def write_row(row, path=None, known=None):
    """-> True when a line was written, False when the run already had its row. known: the units that have rows, when the
    caller read them once for many writes."""
    path = path or rows_path()
    if row["unit"] in (known if known is not None else {r.get("unit") for r in read_rows(path)}):
        return False
    if known is not None:
        known.add(row["unit"])
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")
    return True


# ---- the report ---------------------------------------------------------------------------------------------------------

def _values(rows, kind, disk, measure):
    return [r[measure] for r in rows if r.get("kind") == kind and r.get("disk") == disk and is_num(r.get(measure))]


def compare(rows, kind, measure):
    """-> {large: {n, median, worst}, fast: {...}, ratio, verdict, why} for one measure of one kind."""
    out = {}
    for disk in ("large", "fast"):
        v = _values(rows, kind, disk, measure)
        out[disk] = {"n": len(v), "median": round(statistics.median(v), 2) if v else None,
                     "worst": round(max(v), 2) if v else None}
    lg, ft = out["large"], out["fast"]
    if lg["n"] < MIN_ROWS or ft["n"] < MIN_ROWS:
        out.update(ratio=None, verdict=TR.UNDECIDED,
                   why="too few rows: %d large, %d fast (%d needed on each side)" % (lg["n"], ft["n"], MIN_ROWS))
    elif not ft["median"]:
        out.update(ratio=None, verdict=TR.UNDECIDED, why="the fast disk's median is 0")
    else:
        ratio = lg["median"] / ft["median"]
        v, why = TR.decide(ratio, WORKS, FAILS, LOOK, what="ratio")
        out.update(ratio=round(ratio, 2), verdict=v or TR.UNDECIDED, why=why)
    return out


def report(rows):
    """-> {kind: {measure: compare(...)}}."""
    return {k: {m: compare(rows, k, m) for m in MEASURES} for k in KINDS}


def format_report(rep):
    lines = []
    for kind in KINDS:
        lines.append("kind %s" % kind)
        for m in MEASURES:
            c = rep[kind][m]
            side = lambda d: "n=%d median=%s worst=%s" % (d["n"], d["median"], d["worst"])    # noqa: E731
            lines.append("  %-13s large %s | fast %s | ratio %s -> %s%s" % (
                m, side(c["large"]), side(c["fast"]), c["ratio"], c["verdict"],
                "" if m in DISK_STEPS else " (context: the item's own work differs)"))
            if c["verdict"] == TR.UNDECIDED and c["ratio"] is None:
                lines.append("    %s" % c["why"])
    return "\n".join(lines)


def failing(rep):
    """-> [(kind, measure, ratio)] of the disk steps that read FAIL."""
    return [(k, m, rep[k][m]["ratio"]) for k in KINDS for m in DISK_STEPS if rep[k][m]["verdict"] == TR.FAIL]


def slow_steps(row):
    """-> [(step, seconds, limit)] of this run's disk steps beyond SLOW_FACTOR times the trial page's worst value."""
    out = []
    for step, field in (("clone_s", "clone_s"), ("tree_wait_s", "tree_wait_max_s")):
        worst = TRIAL_WORST_S.get((row.get("kind"), step))
        v = row.get(field)
        if worst and is_num(v) and v > SLOW_FACTOR * worst:
            out.append((step, v, round(SLOW_FACTOR * worst, 1)))
    return out


# ---- the Conductor line -------------------------------------------------------------------------------------------------

def _told_path():
    return os.path.join(os.path.dirname(rows_path()), TOLD_NAME)


def _load_told():
    try:
        with open(_told_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def tell(text, now=None, log_path=None, runner=subprocess.run):
    """Write one line to the Conductor log. -> (True, where) or (False, "NOT TOLD: <cause>"). On a host that has the log
    it is appended there; on a host with none (SteveDesktop) it is appended to Archmagi's log over ssh."""
    import detached_helper as D
    now = now or time.time()
    path = log_path or D.conductor_log_path()
    if os.path.isdir(os.path.dirname(os.path.abspath(path))):
        try:
            D.conductor_line(text, now, path, head=HEAD)
            return True, path
        except Exception as e:  # noqa: BLE001
            return False, "NOT TOLD: the Conductor log %s could not be written: %s" % (path, e)
    line = "\n%s — %s: %s\n" % (D.iso(now), HEAD, text)
    try:
        if runner is subprocess.run:        # a test process never reaches the real log, by ssh either
            import conductor_log_guard
            conductor_log_guard.refuse_if_test(D.REAL_LOG)
        r = runner(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", ARCHMAGI,
                    "cat >> %s" % D.REAL_LOG], input=line, capture_output=True, text=True, timeout=SSH_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "NOT TOLD: ssh to %s failed: %s" % (ARCHMAGI, e)
    if r.returncode:
        return False, "NOT TOLD: ssh to %s exit %d: %s" % (ARCHMAGI, r.returncode, (r.stderr or "").strip()[:200])  # cut-ok: a display cut of ssh's own message in one line
    return True, "%s:%s" % (ARCHMAGI, D.REAL_LOG)


def tell_owed(row, rep, now=None, log_path=None, runner=subprocess.run):
    """-> the lines of what was told or could not be: one line per slow step of this run, and one per disk step that
    reads FAIL and was not FAIL when last told. A line is marked told only when it reached a log."""
    told, said = _load_told(), []
    pending = told.pop("pending_slow", {})
    for step, v, limit in slow_steps(row):
        key = "slow:%s:%s" % (row["unit"], step)
        if key not in told:
            pending[key] = (
                "%s on %s: its %s took %.1f s, more than %.1f s (%.1f times the trial page's worst for a %s)."
                % (row["unit"], row["disk"], step, v, limit, SLOW_FACTOR, row["kind"]))
    todo = list(pending.items())
    for kind, m, ratio in failing(rep):
        key = "fail:%s:%s" % (kind, m)
        if key not in told:
            c = rep[kind][m]
            todo.append((key, "%s on the large disk reads FAIL for %s runs: ratio %s (large median %s s of %d runs, fast "
                              "median %s s of %d runs)." % (m, kind, ratio, c["large"]["median"], c["large"]["n"],
                                                            c["fast"]["median"], c["fast"]["n"])))
    for kind in KINDS:       # a disk step that no longer reads FAIL may be told again when it fails again
        for m in DISK_STEPS:
            if rep[kind][m]["verdict"] != TR.FAIL:
                told.pop("fail:%s:%s" % (kind, m), None)
    for key, text in todo:
        if key in told:
            continue
        ok, where = tell(text, now, log_path, runner)
        said.append(("TOLD " if ok else "") + (where if not ok else "%s -> %s" % (text, where)))
        if ok:
            told[key] = where
            pending.pop(key, None)
    if pending:
        told["pending_slow"] = pending
    try:
        os.makedirs(os.path.dirname(_told_path()) or ".", exist_ok=True)
        with open(_told_path(), "w", encoding="utf-8") as f:
            json.dump(told, f, indent=1, sort_keys=True)
    except OSError as e:
        said.append("NOT KEPT: the told-list could not be written: %s" % e)
    return said


# ---- the run end and the command line -----------------------------------------------------------------------------------

def run_end_step(rec, now=None, runner=subprocess.run):
    """-> one line for the run's return steps. Writes the run's row once and tells the Conductor what is owed. Never raises:
    a fault in the record never stops the return of a clone."""
    try:
        import test_process
        if test_process.under_test() and not os.environ.get(ROWS_ENV):    # a fixture run never writes the real rows
            return "run speed row skipped: a test process with no %s" % ROWS_ENV
        row = make_row(rec)
        wrote = write_row(row)
        said = tell_owed(row, report(read_rows()), now, runner=runner)
        return "run speed row %s: %s on %s, clone_s %s%s" % ("written" if wrote else "already written", row["kind"], row["disk"],
                                                             row["clone_s"], ("; " + "; ".join(said)) if said else "")
    except Exception as e:  # noqa: BLE001
        return "run speed row NOT WRITTEN: %s: %s" % (type(e).__name__, e)


def _records():
    import detached_helper as D
    out = []
    for u in D.record_units(None):
        rec = D.read_record(u, None)
        if isinstance(rec, dict) and rec.get("status") == "finished" and rec.get("clone"):
            out.append(rec)
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    cmd = argv[0] if argv else ""
    try:
        if cmd == "row" and len(argv) == 2:
            import detached_helper as D
            rec = D.read_record(argv[1], None)
            if not isinstance(rec, dict):
                print("NOT READ: no record for %s" % argv[1])
                return 3
            row = make_row(rec)
            print(("written " if write_row(row) else "already written ") + json.dumps(row, sort_keys=True))
            return 0
        if cmd in ("backfill", "report"):
            n, known = 0, {r.get("unit") for r in read_rows()}
            recs = [r for r in _records() if r.get("unit") not in known]
            index, why = door_index(units={r.get("unit") for r in recs}) if recs else ({}, None)
            for rec in recs:
                n += 1 if write_row(make_row(rec, index, why), known=known) else 0
            rows = read_rows()
            if cmd == "backfill":
                print("backfill: %d row(s) written, %d in the file" % (n, len(rows)))
                return 0
            rep = report(rows)
            print(format_report(rep))
            print("rows: %d (%s)" % (len(rows), rows_path()))
            if "--tell" in argv:
                for s in tell_owed({"unit": "-", "kind": None}, rep):
                    print(s)
            return 0
    except OSError as e:
        print("NOT READ: %s" % e)
        return 3
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
