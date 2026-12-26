#!/usr/bin/env python3
"""run_speed.py - a standing record of how fast detached runs are on each machine, and on the kind of disk under their clones.

Page: design/specs/2026-12-11-run-speed-record/boundary.md. Readings that it is judged against:
design/specs/2026-12-11-stevedesktop-two-disks/measurements.md. The owner, about 4:40 PM PST 2026-12-11: "Let's watch
the speed of items on the big disk carefully on Steve desktop."

    run_speed.py row <unit>        write the run's row once (return_clone does this for every run that ends)
    run_speed.py backfill          write the row of every finished run that has none
    run_speed.py migrate           rebuild every row of the file from its run record (host, volume, medium, layout)
    run_speed.py report [--tell]   per host and job kind: hdd rows against ssd rows, and the rows after the host's disk
                                   change against the rows before it, each with the two_readings verdict of its ratio;
                                   --tell writes the Conductor line for a FAIL or a slow step

A row is built from two records that already exist (the run's record in the dispatcher folder and the publish door's own
line per publish, door_timing.py) and from `clone_s` that detached_helper adds to the run record. Each value is a number
or "UNMEASURED: <cause>", never 0 and never absent. No model is in the loop.

Exit: 0 done; 3 could not look (the run records or the rows file could not be read).
"""
import contextlib
import fcntl
import json
import os
import re
import socket
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "rimflow")]
import door_timing as DT      # noqa: E402
import game_names as GN       # noqa: E402
import two_readings as TR     # noqa: E402
import work_disk as WD        # noqa: E402

ROWS_ENV = "RM_RUN_SPEED_LOG"
ROWS_NAME = "run_speed.jsonl"
TOLD_NAME = "run_speed_told.json"
HEAD = "RUN SPEED"
KINDS = ("helper", "mod")
MEASURES = ("clone_s", "tree_wait_s", "publish_s", "publish_each_s", "tree_check_s", "tool_seconds", "model_seconds")
# publish_each_s = publish_s over publishes: a run that publishes 21 times sums 21 publishes, so its publish_s reads the run's
# length of work as much as the disk; one publish's seconds is the fairer reading of "is publishing slower".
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
# The readings of each comparison: (the ratio when the disk works, when it fails, the look that decides a reading between).
# hdd vs ssd: the trial page's (hard-disk rows over NVMe rows).
# after vs before: danger, a disk change that left runs slower than before, passed as fine. Evidence: one job differs by up to
# 1.54 times between two repeats on one disk (the trial page), so 2.0 as the failing reading puts the FAIL edge (1.67) above it.
COMPARISONS = (
    ("hdd vs ssd", 1.0, 5.0, "a fresh look at the same job on both disks (disk_trial.py) decides it"),
    ("after vs before", 1.0, 2.0, "a fresh look at the same job before and after the change (disk_trial.py) decides it"),
    ("after vs before, big volume", 1.0, 2.0, "a fresh look at the same job on the big volume before and after the change decides it"),
)
CMP_NAMES = tuple(c[0] for c in COMPARISONS)

ARCHMAGI = "mandrake@archmagi-wsl"      # the route to the Conductor's machine (CLAUDE.md of the repo; no Conductor log here)
APPEND = "~/rm/dispatch/src/RimMandrake/Utils/shared_append.py"     # a plain `cat >>` can cover another program's line there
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


def host_of(rec, here=None):
    """-> (host, how): the machine that ran the record's run, lower case. The record's own `ran_on` when the launch wrote it;
    else the machine that holds the record, because a launcher writes a run's record only into the dispatcher folder of the
    machine it runs on (checked 2026-12-13 against Archmagi's records of runs it started on SteveDesktop, which name the host
    themselves: they match the same units in SteveDesktop's folder)."""
    if str(rec.get("ran_on") or "").strip():
        return str(rec["ran_on"]).strip().lower(), "the run record names it (ran_on)"
    return ((here or socket.gethostname()).strip().lower(),
            "the run record names no host; found in this machine's own dispatcher folder, where a launcher writes only its own runs")


def make_row(rec, index=None, why=None, here=None):
    """-> the row of a finished run's record. index, why: door_index()'s answer; read here for this run when not handed in.
    here: the machine that holds the record (default this machine), the host of a record that names none."""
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
    host, host_how = host_of(rec, here)
    started = rec.get("at") if is_num(rec.get("at")) else None
    volume, vwhy = WD.volume_of(rec.get("clone"))
    medium, mwhy = WD.medium_of(host, volume, started) if volume else (None, vwhy)
    layout, lwhy = WD.layout_of(host, started)
    row = {"unit": unit, "item": rec.get("item"), "host": host, "host_how": host_how,
           "volume": volume or unmeasured(vwhy), "medium": medium or unmeasured(mwhy),
           "layout": layout or unmeasured(lwhy), "started": started if started is not None else unmeasured("the run record has no at"),
           "disk": disk or unmeasured(dwhy), "kind": kind or unmeasured(kwhy), "clone_s": clone_s}
    row.update(publish_fields(unit, index, why))
    for k in ("tool_seconds", "model_seconds"):
        row[k] = round(float(rec[k]), 2) if is_num(rec.get(k)) else unmeasured("the run record has no %s" % k)
    row["ended"] = rec.get("ended") if is_num(rec.get("ended")) else unmeasured("the run record has no ended")
    return row


@contextlib.contextmanager
def _locked(path):
    """One writer of the rows file at a time (write_row appends; migrate replaces the file whole)."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        yield


def write_row(row, path=None, known=None):
    """-> True when a line was written, False when the run already had its row. known: the units that have rows, when the
    caller read them once for many writes."""
    path = path or rows_path()
    with _locked(path):
        if row["unit"] in (known if known is not None else {r.get("unit") for r in read_rows(path)}):
            return False
        if known is not None:
            known.add(row["unit"])
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, sort_keys=True) + "\n")
    return True


GONE = "the run record is gone"


def migrate(path=None, here=None, root=None):
    """Rebuild every row of the file from its run record, and replace the file whole. -> (rows rebuilt, rows kept). A row whose
    record is gone keeps its numbers; when it has no host yet, its host, volume, medium, layout and start read UNMEASURED."""
    import detached_helper as D
    path = path or rows_path()
    with _locked(path):
        old = read_rows(path)
        recs = {r.get("unit"): D.read_record(r.get("unit"), root, create=False) for r in old}
        recs = {u: r for u, r in recs.items() if isinstance(r, dict)}
        index, why = door_index(units=set(recs)) if recs else ({}, None)
        out, rebuilt, kept = [], 0, 0
        for r in old:
            rec = recs.get(r.get("unit"))
            if rec is not None:
                out.append(make_row(rec, index, why, here=here))
                rebuilt += 1
                continue
            kept += 1
            if "host" not in r:
                r = dict(r, host=unmeasured(GONE), host_how=unmeasured(GONE), volume=unmeasured(GONE),
                         medium=unmeasured(GONE), layout=unmeasured(GONE), started=unmeasured(GONE))
            out.append(r)
        fd, tmp = tempfile.mkstemp(prefix=ROWS_NAME + ".", dir=os.path.dirname(path) or ".")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                for r in out:
                    f.write(json.dumps(r, sort_keys=True) + "\n")
            os.replace(tmp, path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
    return rebuilt, kept


# ---- the report ---------------------------------------------------------------------------------------------------------

def _group(r):
    h = r.get("host")
    return h if isinstance(h, str) and h.strip() else unmeasured("the row has no host")


def _value(r, measure):
    if measure == "publish_each_s":
        return r["publish_s"] / r["publishes"] if is_num(r.get("publish_s")) and is_num(r.get("publishes")) and r["publishes"] > 0 else None
    return r.get(measure)


def _side(a_rows, measure):
    v = [x for x in (_value(r, measure) for r in a_rows) if is_num(x)]
    return {"n": len(v), "median": round(statistics.median(v), 2) if v else None,
            "mean": round(statistics.fmean(v), 2) if v else None, "worst": round(max(v), 2) if v else None}


def _split(rows, name):
    """-> (the rows of side a, the rows of side b) of a comparison, from one host and one kind."""
    if name == "hdd vs ssd":
        return ([r for r in rows if r.get("medium") == "hdd"],
                [r for r in rows if r.get("medium") == "ssd" and r.get("layout") != "after"])
    if name == "after vs before":
        return [r for r in rows if r.get("layout") == "after"], [r for r in rows if r.get("layout") == "before"]
    big = [r for r in rows if r.get("disk") == "large"]
    return [r for r in big if r.get("layout") == "after"], [r for r in big if r.get("layout") == "before"]


def compare(rows, name, measure):
    """-> {a: {n, median, mean, worst}, b: {...}, ratio, verdict, why} for one measure of one comparison. `rows` are one
    host's rows of one kind. The ratio is a's median over b's."""
    _n, works, fails, look = next(c for c in COMPARISONS if c[0] == name)
    ra, rb = _split(rows, name)
    out = {"a": _side(ra, measure), "b": _side(rb, measure)}
    a, b = out["a"], out["b"]
    if a["n"] < MIN_ROWS or b["n"] < MIN_ROWS:
        out.update(ratio=None, verdict=TR.UNDECIDED,
                   why="too few rows: %d against %d (%d needed on each side)" % (a["n"], b["n"], MIN_ROWS))
    elif not b["median"]:
        out.update(ratio=None, verdict=TR.UNDECIDED, why="the baseline's median is 0")
    else:
        ratio = a["median"] / b["median"]
        v, why = TR.decide(ratio, works, fails, look, what="ratio")
        out.update(ratio=round(ratio, 2), verdict=v or TR.UNDECIDED, why=why)
    return out


def report(rows):
    """-> {host: {kind: {measure: {comparison: compare(...)}}}}. A host's rows never mix with another host's."""
    out = {}
    for host in sorted({_group(r) for r in rows}):
        mine = [r for r in rows if _group(r) == host]
        out[host] = {k: {m: {n: compare([r for r in mine if r.get("kind") == k], n, m) for n in CMP_NAMES} for m in MEASURES}
                     for k in KINDS}
    return out


def format_report(rep):
    lines = []
    for host, kinds in rep.items():
        lines.append("host %s" % GN.show_machine(host))
        for kind in KINDS:
            lines.append("  kind %s" % kind)
            for m in MEASURES:
                for n in CMP_NAMES:
                    c = rep[host][kind][m][n]
                    if not (c["a"]["n"] or c["b"]["n"]):
                        continue
                    side = lambda d: "n=%d median=%s mean=%s worst=%s" % (d["n"], d["median"], d["mean"], d["worst"])    # noqa: E731
                    lines.append("    %-13s %-28s %s | %s | ratio %s -> %s%s" % (
                        m, n, side(c["a"]), side(c["b"]), c["ratio"], c["verdict"],
                        "" if m in DISK_STEPS else " (context: the item's own work differs)"))
                    if c["ratio"] is None:
                        lines.append("      %s" % c["why"])
    return "\n".join(lines)


FAIL_TELLS = ("hdd vs ssd", "after vs before")      # the comparisons whose FAIL of a disk step tells the Conductor


def failing(rep):
    """-> [(host, kind, measure, comparison, ratio)] of the disk steps that read FAIL."""
    return [(h, k, m, n, rep[h][k][m][n]["ratio"]) for h in rep for k in KINDS for m in DISK_STEPS for n in FAIL_TELLS
            if rep[h][k][m][n]["verdict"] == TR.FAIL]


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
                    "python3 %s add %s" % (APPEND, D.REAL_LOG)], input=line, capture_output=True, text=True, timeout=SSH_TIMEOUT_S)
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
                "%s on %s (%s volume): its %s took %.1f s, more than %.1f s (%.1f times the trial page's worst for a %s)."
                % (row["unit"], GN.show_machine(row.get("host", "a machine with no host")), row.get("disk"), step, v, limit, SLOW_FACTOR, row["kind"]))
    todo = list(pending.items())
    for host, kind, m, name, ratio in failing(rep):
        key = "fail|%s|%s|%s|%s" % (host, kind, m, name)
        if key not in told:
            c = rep[host][kind][m][name]
            sa, sb = name.split(" vs ")[0], name.split(" vs ")[1].split(",")[0]
            todo.append((key, "%s reads FAIL on %s, %s, for %s runs: ratio %s (%s median %s s of %d runs, %s median %s s of %d runs)."
                         % (m, GN.show_machine(host), name, kind, ratio, sa, c["a"]["median"], c["a"]["n"], sb, c["b"]["median"], c["b"]["n"])))
    for key in [k for k in told if k.startswith("fail|")]:     # a disk step that no longer reads FAIL may be told again
        _f, host, kind, m, name = key.split("|", 4)
        if rep.get(host, {}).get(kind, {}).get(m, {}).get(name, {}).get("verdict") != TR.FAIL:
            told.pop(key, None)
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
        return "run speed row %s: %s on %s/%s (%s), clone_s %s%s" % (
            "written" if wrote else "already written", row["kind"], GN.show_machine(row["host"]), row["volume"], row["medium"], row["clone_s"],
            ("; " + "; ".join(said)) if said else "")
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
        if cmd == "migrate" and len(argv) == 1:
            rebuilt, kept = migrate()
            print("migrate: %d row(s) rebuilt from their records, %d kept (record gone or no record), %d in the file"
                  % (rebuilt, kept, len(read_rows())))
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
