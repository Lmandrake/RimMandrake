#!/usr/bin/env python3
"""selftest_run_speed.py -- the standing record of run speed on SteveDesktop's two disks.

Page: design/specs/2026-12-11-run-speed-record/boundary.md. Line RIMMANDRAKE_A_STANDING_RECORD_OF_RUN_SPEED_ON_STEVEDESKTOP_S.
The instance: on 2026-12-11 the first run on the large disk took 2216 s of tool time and `./publish` 2 m 55 s, and no
record held the clone's making, the publish or the tree check beside the disk; the owner: "Let's watch the speed of items
on the big disk carefully on Steve desktop."

Offline simulation: yes. Run records, the door log, the rows file and the Conductor log are temporary files; the disk of a
path is decided by the same patch of work_disk._dev that selftest_work_disk.py uses; the ssh route is a stub runner."""
import inspect
import json
import os
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow")]
import work_disk as WD          # noqa: E402
import run_speed as RS          # noqa: E402
import detached_helper as DH    # noqa: E402
import two_readings as TR       # noqa: E402

FAILS = []
ENV_KEYS = ("RM_BIG_ROOT", "RM_BIG_KINDS", "PUBLISH_TIMING_LOG", RS.ROWS_ENV)


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


class Fixture:
    def __init__(self, td):
        td = Path(td)
        self.F, self.B = td / "fast", td / "big"
        for p in (self.F / "runs" / "clones", self.B / "runs" / "clones"):
            p.mkdir(parents=True)
        self.door, self.rows, self.log = td / "door.jsonl", td / "rows.jsonl", td / "conductor" / "log.md"
        self.saved = [(WD, "FAST_ROOT", WD.FAST_ROOT), (WD, "_dev", WD._dev)]
        self.env = {k: os.environ.get(k) for k in ENV_KEYS}
        WD.FAST_ROOT = self.F
        WD._dev = lambda p: 2 if str(Path(p)).startswith(str(self.B)) else 1
        os.environ["RM_BIG_ROOT"], os.environ["RM_BIG_KINDS"] = str(self.B), "helper"
        os.environ["PUBLISH_TIMING_LOG"], os.environ[RS.ROWS_ENV] = str(self.door), str(self.rows)

    def door_line(self, unit, total, lane="none", tree=0.0, checks=()):
        with open(self.door, "a") as f:
            f.write(json.dumps({"run": unit, "total_s": total, "lane": lane, "tree_wait_s": tree,
                                "checks": [{"kind": "tree check", "s": c, "rc": 0, "test": "t", "wait_s": 0} for c in checks],
                                "result": "PUBLISHED x"}, sort_keys=True) + "\n")

    def rec(self, unit, root, how="made X (slim: no media)", **kw):
        r = {"unit": unit, "item": unit.upper(), "status": "finished", "clone": str(root / "runs" / "clones" / (unit + ".det")),
             "clone_how": how, "clone_s": 10.0, "model_seconds": 100.0, "tool_seconds": 900.0, "ended": 1.0}
        r.update(kw)
        return r

    def close(self):
        for mod, attr, v in self.saved:
            setattr(mod, attr, v)
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def t_a_row_reads_its_disk_from_the_clone_path(fx):
    w = "a-row-reads-its-disk-from-the-clone-path: "
    check(WD.disk_of(fx.B / "runs" / "clones" / "A.det")[0] == "large", w + "a path under the big root is large")
    check(WD.disk_of(fx.F / "runs" / "clones" / "A.det")[0] == "fast", w + "a path under the fast root is fast")
    d, why = WD.disk_of("/somewhere/else/A.det")
    check(d is None and "neither" in why, w + "any other path is None with its cause (%s)" % why)
    check(RS.make_row(fx.rec("u1", fx.B), {}, None)["disk"] == "large" and RS.make_row(fx.rec("u2", fx.F), {}, None)["disk"] == "fast",
          w + "the row carries the disk that disk_of reads")
    other = fx.rec("u3", fx.F)
    other["clone"] = "/somewhere/else/u3.det"
    check(RS.make_row(other, {}, None)["disk"].startswith("UNMEASURED: "), w + "a path under neither root reads UNMEASURED")


def t_a_value_not_measured_is_written_unmeasured(fx):
    w = "a-value-not-measured-is-written-unmeasured: "
    rec = fx.rec("u1", fx.B)
    del rec["model_seconds"]
    del rec["clone_s"]
    row = RS.make_row(rec, {}, None)
    check(row["model_seconds"].startswith("UNMEASURED: ") and row["clone_s"].startswith("UNMEASURED: "),
          w + "no model_seconds and no clone_s read UNMEASURED with a cause")
    check(row["publish_s"].startswith("UNMEASURED: ") and row["publishes"] == 0, w + "a run with no door line reads UNMEASURED, 0 publishes")
    reused = RS.make_row(fx.rec("u2", fx.B, how="reused X (sync exit 0: SYNCED; slim)"), {}, None)
    check(reused["clone_s"].startswith("UNMEASURED: ") and reused["kind"] == "helper", w + "a reused clone has no clone_s but its kind")
    lost = RS.make_row(fx.rec("u3", fx.B), None, "the door log could not be read: x")
    check(all(str(lost[k]).startswith("UNMEASURED: ") for k in ("publish_s", "tree_wait_s", "tree_check_s", "publishes")),
          w + "an unreadable door log reads UNMEASURED in every publish field, never 0")
    fx.door_line("u4", 30.0)      # lane none: a publish without a tree
    check(RS.make_row(fx.rec("u4", fx.B))["tree_wait_s"].startswith("UNMEASURED: "), w + "a publish with no tree reads tree_wait_s UNMEASURED")
    check(not any(v == 0 for v in row.values() if not isinstance(v, bool) and isinstance(v, (int, float)) and v is not row["publishes"]),
          w + "no measure is 0")


def t_a_row_sums_the_publishes_of_its_run(fx):
    w = "a-row-sums-the-publishes-of-its-run: "
    fx.door_line("u1", 100.0, "independent", 20.0, checks=(5.0, 7.0))
    fx.door_line("u1", 50.0, "independent", 30.0, checks=(3.0,))
    fx.door_line("other", 9999.0, "independent", 999.0, checks=(999.0,))
    row = RS.make_row(fx.rec("u1", fx.B))
    check(row["publishes"] == 2 and row["publish_s"] == 150.0 and row["publish_max_s"] == 100.0,
          w + "two lines give publishes 2, publish_s 150, publish_max_s 100: %s" % {k: row[k] for k in ("publishes", "publish_s", "publish_max_s")})
    check(row["tree_wait_s"] == 50.0 and row["tree_wait_max_s"] == 30.0 and row["tree_check_s"] == 15.0,
          w + "tree wait 50 (max 30) and tree check 15 are the sums of its own lines, not the other unit's")


def t_a_run_has_one_row(fx):
    w = "a-run-has-one-row: "
    row = RS.make_row(fx.rec("u1", fx.B))
    check(RS.write_row(row) is True and RS.write_row(row) is False, w + "the second write of one unit says it was already written")
    check(len(RS.read_rows()) == 1, w + "the file holds one line")


def _rows(fx, kind, disk, values, measure="clone_s"):
    out = []
    for i, v in enumerate(values):
        out.append({"unit": "%s-%s-%d" % (kind, disk, i), "kind": kind, "disk": disk, measure: v})
    return out


def t_the_report_compares_the_disks_by_kind(fx):
    w = "the-report-compares-the-disks-by-kind: "
    rows = (_rows(fx, "helper", "large", [10.0, 12.0, 14.0]) + _rows(fx, "helper", "fast", [10.0, 10.0, 11.0])
            + _rows(fx, "mod", "large", [60.0, 70.0, 80.0]) + _rows(fx, "mod", "fast", [10.0, 10.0, 10.0]))
    rep = RS.report(rows)
    h, m = rep["helper"]["clone_s"], rep["mod"]["clone_s"]
    check(h["large"] == {"n": 3, "median": 12.0, "worst": 14.0} and h["fast"]["median"] == 10.0, w + "counts, median and worst per side: %s" % h)
    check(h["verdict"] == TR.PASS and m["verdict"] == TR.FAIL, w + "ratio 1.2 reads PASS and ratio 7 reads FAIL (%s, %s)" % (h["ratio"], m["ratio"]))
    check(m["large"]["median"] == 70.0, w + "the mod rows are not mixed into the helper's")
    mid = RS.report(_rows(fx, "helper", "large", [30.0] * 3) + _rows(fx, "helper", "fast", [10.0] * 3))["helper"]["clone_s"]
    check(mid["verdict"] == TR.UNDECIDED and mid["ratio"] == 3.0, w + "ratio 3.0 stands between the readings: UNDECIDED")
    check("helper" in RS.format_report(rep) and "FAIL" in RS.format_report(rep), w + "the printed report names kind and verdict")


def t_too_few_rows_read_undecided(fx):
    w = "too-few-rows-read-undecided: "
    c = RS.report(_rows(fx, "helper", "large", [100.0, 100.0]) + _rows(fx, "helper", "fast", [1.0] * 5))["helper"]["clone_s"]
    check(c["verdict"] == TR.UNDECIDED and c["ratio"] is None and c["large"]["n"] == 2 and c["fast"]["n"] == 5,
          w + "two rows on one side read UNDECIDED with the counts (%s)" % c["why"])
    u = RS.report([{"unit": "x", "kind": "helper", "disk": "large", "clone_s": "UNMEASURED: x"}])["helper"]["clone_s"]
    check(u["large"]["n"] == 0, w + "an UNMEASURED value is not counted as a row")


def _tell_fixture(fx):
    sent = []

    def runner(argv, **kw):
        sent.append((argv, kw.get("input")))
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
    return sent, runner


def t_a_failing_kind_tells_the_conductor_once(fx):
    w = "a-failing-kind-tells-the-conductor-once: "
    fx.log.parent.mkdir()
    rows = _rows(fx, "mod", "large", [300.0] * 3) + _rows(fx, "mod", "fast", [30.0] * 3)
    row = {"unit": "u", "kind": "mod", "disk": "large"}
    first = RS.tell_owed(row, RS.report(rows), now=1.0, log_path=str(fx.log))
    second = RS.tell_owed(row, RS.report(rows), now=2.0, log_path=str(fx.log))
    text = fx.log.read_text() if fx.log.exists() else ""
    check(text.count("RUN SPEED") == 1 and "clone_s" in text and "FAIL" in text, w + "one line names the measure and FAIL: %r" % text[-200:])
    check(first and not second, w + "the same FAIL read again writes none")
    ok = RS.report(_rows(fx, "mod", "large", [30.0] * 3) + _rows(fx, "mod", "fast", [30.0] * 3))
    RS.tell_owed(row, ok, now=3.0, log_path=str(fx.log))
    RS.tell_owed(row, RS.report(rows), now=4.0, log_path=str(fx.log))
    check(fx.log.read_text().count("RUN SPEED") == 2, w + "after a PASS reading, a new FAIL is told again")


def t_a_slow_disk_step_tells_the_conductor(fx):
    w = "a-slow-disk-step-tells-the-conductor: "
    fx.log.parent.mkdir()
    ok = {"unit": "u1", "kind": "helper", "disk": "large", "clone_s": 2.0 * RS.TRIAL_WORST_S[("helper", "clone_s")]}
    slow = {"unit": "u2", "kind": "helper", "disk": "large", "clone_s": 2.0 * RS.TRIAL_WORST_S[("helper", "clone_s")] + 1}
    empty = RS.report([])
    check(not RS.slow_steps(ok), w + "a step at exactly the factor is not slow")
    RS.tell_owed(ok, empty, now=1.0, log_path=str(fx.log))
    check(not fx.log.exists() or "u1" not in fx.log.read_text(), w + "a step within the factor writes no line")
    RS.tell_owed(slow, empty, now=2.0, log_path=str(fx.log))
    text = fx.log.read_text()
    check("u2" in text and "clone_s" in text, w + "a step beyond it writes one line naming the run and the step")
    mod = {"unit": "u3", "kind": "mod", "disk": "large", "tree_wait_max_s": 3 * RS.TRIAL_WORST_S[("mod", "tree_wait_s")]}
    check([s[0] for s in RS.slow_steps(mod)] == ["tree_wait_s"], w + "a publish's wait for its tree is judged by the tree's trial value")
    unm = {"unit": "u4", "kind": "mod", "disk": "large", "clone_s": "UNMEASURED: x"}
    check(not RS.slow_steps(unm), w + "an UNMEASURED step is never slow")


def t_the_line_reaches_the_conductor_log_from_this_host(fx):
    w = "the-line-reaches-the-conductor-log-from-this-host: "
    sent, runner = _tell_fixture(fx)
    missing = str(fx.log)       # its folder does not exist: a host with no Conductor log
    ok, where = RS.tell("a line", now=1.0, log_path=missing, runner=runner)
    check(ok and sent and sent[0][0][:1] == ["ssh"] and RS.ARCHMAGI in sent[0][0] and "RUN SPEED: a line" in sent[0][1],
          w + "with no log folder the line goes to Archmagi over ssh (%s)" % (sent and sent[0][0][-1:]))
    def bad(argv, **kw):
        return types.SimpleNamespace(returncode=255, stdout="", stderr="no route")
    ok2, why = RS.tell("a line", now=1.0, log_path=missing, runner=bad)
    check(not ok2 and why.startswith("NOT TOLD: ") and "no route" in why, w + "a failing ssh says NOT TOLD with its cause")
    rows = _rows(fx, "mod", "large", [300.0] * 3) + _rows(fx, "mod", "fast", [30.0] * 3)
    said = RS.tell_owed({"unit": "u", "kind": "mod", "disk": "large"}, RS.report(rows), log_path=missing, runner=bad)
    check(any("NOT TOLD" in s for s in said), w + "the program says NOT TOLD")
    n = len(sent)
    RS.tell_owed({"unit": "u", "kind": "mod", "disk": "large"}, RS.report(rows), log_path=missing, runner=runner)
    check(len(sent) == n + 1, w + "the line that was not told stays owed: the next write tells it")
    fx.log.parent.mkdir()
    ok3, where3 = RS.tell("here", now=1.0, log_path=str(fx.log), runner=runner)
    check(ok3 and "RUN SPEED: here" in fx.log.read_text() and len(sent) == n + 1, w + "a host with the log folder appends there and sends nothing")


def t_a_slow_step_stays_owed_after_failed_ssh(fx):
    w = "a-slow-step-stays-owed-after-failed-ssh: "
    sent, runner = _tell_fixture(fx)
    slow = {"unit": "slow-run", "kind": "helper", "disk": "large", "clone_s": 60.0}
    next_row = {"unit": "next-run", "kind": "helper", "disk": "large", "clone_s": 10.0}
    rep = RS.report([slow, next_row])

    def offline(*args, **kwargs):
        return types.SimpleNamespace(returncode=255, stderr="no route")

    said = RS.tell_owed(slow, rep, log_path=str(fx.log), runner=offline)
    check(any("NOT TOLD" in line and "no route" in line for line in said), w + "the SSH failure is reported")
    RS.tell_owed(next_row, rep, log_path=str(fx.log), runner=runner)
    check(len(sent) == 1 and "slow-run" in sent[0][1] and "clone_s" in sent[0][1],
          w + "the next run delivers the original slow-clone alert")
    RS.tell_owed(next_row, rep, log_path=str(fx.log), runner=runner)
    check(len(sent) == 1, w + "successful delivery clears the pending alert")


def t_a_run_end_writes_its_row(fx):
    w = "a-run-end-writes-its-row: "
    fx.log.parent.mkdir()
    root = fx.rows.parent / "dispatcher"
    rec = fx.rec("u1", fx.B, item="u1", seat="BENCH")
    Path(rec["clone"]).mkdir()
    DH.write_record(rec, root)
    with patch.object(DH, "pool_roots", return_value=[fx.B / "runs"]), patch.object(
            DH, "clone_return_handoff", return_value=None), patch.object(
            DH, "conductor_log_path", return_value=str(fx.log)):
        rc, line = DH.return_clone(
            "u1", now=2.0, root=root, publish_ledger=False, log_path=str(fx.log),
            runner=lambda *a, **k: types.SimpleNamespace(returncode=0),
            evictor=lambda *a: (None, None), busy=lambda clone: False, scan=lambda *a, **k: ([], None))
    check(rc == 0 and DH.read_record("u1", root).get("returned") == 2.0, w + "the clone return completes")
    check([row["unit"] for row in RS.read_rows()] == ["u1"], w + "the return writes exactly one row for its unit: %s" % line)
    saved = RS.make_row
    RS.make_row = lambda *a, **k: 1 / 0
    try:
        line = DH._run_speed_step(fx.rec("u2", fx.B), 1.0)
    finally:
        RS.make_row = saved
    check(line.startswith("run speed row NOT WRITTEN") and "ZeroDivisionError" in line, w + "a fault in the row is a line, never a raise: %s" % line)
    src = inspect.getsource(DH._launch_locked)
    check('"clone_s"' in src and '"clone_kind"' in src, w + "the launch keeps clone_s and clone_kind on the run record")


def main():
    tests = (t_a_row_reads_its_disk_from_the_clone_path, t_a_value_not_measured_is_written_unmeasured,
             t_a_row_sums_the_publishes_of_its_run, t_a_run_has_one_row, t_the_report_compares_the_disks_by_kind,
             t_too_few_rows_read_undecided, t_a_failing_kind_tells_the_conductor_once, t_a_slow_disk_step_tells_the_conductor,
             t_the_line_reaches_the_conductor_log_from_this_host, t_a_slow_step_stays_owed_after_failed_ssh,
             t_a_run_end_writes_its_row)
    for t in tests:
        with tempfile.TemporaryDirectory(prefix="selftest_run_speed_") as td:
            fx = Fixture(td)
            try:
                t(fx)
            except Exception as e:  # noqa: BLE001 - a crash is a FAIL line, never a silent stop
                check(False, "%s crashed: %s: %s" % (t.__name__, type(e).__name__, e))
            finally:
                fx.close()
    print("FAILED: %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
