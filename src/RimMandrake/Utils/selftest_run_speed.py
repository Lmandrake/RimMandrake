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
from datetime import datetime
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
        self.saved = [(WD, "FAST_ROOT", WD.FAST_ROOT), (WD, "_dev", WD._dev), (WD, "HOST_DISKS", WD.HOST_DISKS)]
        # the machine "steve" has two volumes: fast (ssd always) and big (hdd before t=1000, ssd from then on)
        WD.HOST_DISKS = {"steve": {"change_at": 1000.0, "media": {"fast": ("ssd", "ssd"), "big": ("hdd", "ssd")}}}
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
             "clone_how": how, "clone_s": 10.0, "model_seconds": 100.0, "tool_seconds": 900.0, "ended": 1.0,
             "at": 500.0, "ran_on": "Steve"}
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


def t_stevedesktop_rmbig_changes_at_the_recorded_cutoff():
    cutoff = datetime.fromisoformat("2026-12-13T07:25:00+00:00").timestamp()
    host = "SteveDesktop"
    for started, medium, layout in ((cutoff - 1, "hdd", "before"), (cutoff, "ssd", "after")):
        check(WD.medium_of(host, "rmbig", started) == (medium, None)
              and WD.layout_of(host, started) == (layout, None),
              "a-row-names-its-machine-and-the-disk-under-its-clone: "
              "SteveDesktop rmbig at %s reads %s, %s" % (started, medium, layout))


def t_a_row_names_its_machine_and_the_disk_under_its_clone(fx):
    w = "a-row-names-its-machine-and-the-disk-under-its-clone: "
    old = RS.make_row(fx.rec("u1", fx.B, at=500.0), {}, None)
    check(old["host"] == "steve" and old["host_how"].startswith("the run record"), w + "ran_on gives the host: %s" % {k: old.get(k) for k in ("host", "host_how")})
    check(old["volume"] == "big" and old["medium"] == "hdd" and old["layout"] == "before" and old["started"] == 500.0,
          w + "a run on the big volume before the change reads hdd, before: %s" % {k: old.get(k) for k in ("volume", "medium", "layout")})
    new = RS.make_row(fx.rec("u2", fx.B, at=2000.0), {}, None)
    check(new["disk"] == "large" and new["medium"] == "ssd" and new["layout"] == "after",
          w + "the same volume after the change reads ssd (disk stays large, the role): %s" % {k: new.get(k) for k in ("disk", "medium", "layout")})
    fast = [RS.make_row(fx.rec("u%d" % i, fx.F, at=t), {}, None) for i, t in ((3, 500.0), (4, 2000.0))]
    check([r["medium"] for r in fast] == ["ssd", "ssd"] and [r["layout"] for r in fast] == ["before", "after"],
          w + "the fast volume reads ssd on both sides of the change")
    rec = fx.rec("u5", fx.F)
    del rec["ran_on"]
    r5 = RS.make_row(rec, {}, None, here="Steve")
    check(r5["host"] == "steve" and "dispatcher folder" in r5["host_how"], w + "no ran_on: the machine that holds the record, said in host_how: %s" % r5["host_how"])
    other = RS.make_row(fx.rec("u6", fx.F, ran_on="Elsewhere"), {}, None)
    check(other["host"] == "elsewhere" and other["medium"].startswith("UNMEASURED: ") and other["layout"].startswith("UNMEASURED: "),
          w + "a host the table does not hold reads medium and layout UNMEASURED with a cause: %s" % {k: other[k] for k in ("medium", "layout")})
    nostart = fx.rec("u7", fx.B)
    del nostart["at"]
    r7 = RS.make_row(nostart, {}, None)
    check(r7["started"].startswith("UNMEASURED: ") and r7["medium"].startswith("UNMEASURED: ") and r7["layout"].startswith("UNMEASURED: "),
          w + "a record with no start time reads medium and layout UNMEASURED, never a guess")
    elsewhere = fx.rec("u8", fx.F)
    elsewhere["clone"] = "/somewhere/else/u8.det"
    r8 = RS.make_row(elsewhere, {}, None)
    check(r8["volume"].startswith("UNMEASURED: ") and r8["medium"].startswith("UNMEASURED: "), w + "a clone under neither root has no volume and no medium")
    check("ran_on" in inspect.getsource(DH._launch_locked), w + "the launch writes ran_on on the run record")


def _rows(fx, kind, values, measure="clone_s", host="steve", medium="ssd", layout="before", disk=None, tag=""):
    disk = disk or ("large" if medium == "hdd" else "fast")
    return [{"unit": "%s-%s-%s-%s-%s-%d" % (host, kind, medium, layout, tag, i), "host": host, "kind": kind, "disk": disk,
             "medium": medium, "layout": layout, measure: v} for i, v in enumerate(values)]


def t_the_report_compares_per_host_and_by_the_disk_not_by_its_name(fx):
    w = "the-report-compares-per-host-and-by-the-disk-not-by-its-name: "
    rows = (_rows(fx, "helper", [10.0, 12.0, 14.0], medium="hdd") + _rows(fx, "helper", [10.0, 10.0, 11.0])
            + _rows(fx, "mod", [60.0, 70.0, 80.0], medium="hdd") + _rows(fx, "mod", [10.0, 10.0, 10.0])
            + _rows(fx, "helper", [10.0, 10.0, 10.0], medium="ssd", layout="after", disk="large"))
    rep = RS.report(rows)["steve"]
    h, m = rep["helper"]["clone_s"]["hdd vs ssd"], rep["mod"]["clone_s"]["hdd vs ssd"]
    check(h["a"] == {"n": 3, "median": 12.0, "mean": 12.0, "worst": 14.0} and h["b"]["median"] == 10.0,
          w + "counts, median, mean and worst per side; the large row after the change is no hdd row and no before row: %s" % h)
    check(h["verdict"] == TR.PASS and m["verdict"] == TR.FAIL, w + "ratio 1.2 reads PASS and ratio 7 reads FAIL (%s, %s)" % (h["ratio"], m["ratio"]))
    check(m["a"]["median"] == 70.0 and m["b"]["n"] == 3, w + "the mod rows are not mixed into the helper's")
    av = rep["helper"]["clone_s"]["after vs before"]
    check(av["a"]["n"] == 3 and av["b"]["n"] == 6 and av["ratio"] == 0.95 and av["verdict"] == TR.PASS,
          w + "after (3 rows) against before (6 rows, both media): ratio 0.95 PASS: %s" % av)
    big = rep["helper"]["clone_s"]["after vs before, big volume"]
    check(big["a"]["n"] == 3 and big["b"]["n"] == 3 and big["b"]["median"] == 12.0, w + "the big-volume comparison reads only the large rows: %s" % big)
    bad = RS.report(_rows(fx, "mod", [50.0] * 3, layout="after") + _rows(fx, "mod", [10.0] * 3))["steve"]["mod"]["clone_s"]["after vs before"]
    mid = RS.report(_rows(fx, "mod", [15.0] * 3, layout="after") + _rows(fx, "mod", [10.0] * 3))["steve"]["mod"]["clone_s"]["after vs before"]
    check(bad["verdict"] == TR.FAIL and mid["verdict"] == TR.UNDECIDED and mid["ratio"] == 1.5,
          w + "after vs before: ratio 5 reads FAIL and 1.5 stands between the readings (%s, %s)" % (bad["ratio"], mid["ratio"]))
    two = RS.report(rows + _rows(fx, "helper", [900.0] * 3, host="archmagi", medium="ssd"))
    check(set(two) == {"steve", "archmagi"} and two["steve"]["helper"]["clone_s"]["hdd vs ssd"]["b"]["median"] == 10.0,
          w + "a second host's rows never mix into the first's")
    unk = RS.report(_rows(fx, "helper", [1.0] * 3, host="UNMEASURED: no host", medium="ssd"))
    check(list(unk) == ["UNMEASURED: no host"], w + "rows with no measured host are their own group")
    each = [dict(r, publishes=n, publish_s=n * 10.0) for r, n in zip(_rows(fx, "helper", [0.0] * 3, layout="after"), (1, 2, 4))]
    pe = RS.report(each + [dict(r, publishes=1, publish_s=10.0) for r in _rows(fx, "helper", [0.0] * 3)])["steve"]["helper"]["publish_each_s"]["after vs before"]
    check(pe["a"]["median"] == 10.0 and pe["verdict"] == TR.PASS and pe["ratio"] == 1.0, w + "publish_each_s is one publish's seconds, whatever the run's publish count: %s" % pe)
    txt = RS.format_report(RS.report(rows))
    check("host steve" in txt and "kind helper" in txt and "after vs before" in txt and "FAIL" in txt, w + "the printed report names host, kind, comparison and verdict")


def t_too_few_rows_read_undecided(fx):
    w = "too-few-rows-read-undecided: "
    c = RS.report(_rows(fx, "helper", [100.0, 100.0], medium="hdd") + _rows(fx, "helper", [1.0] * 5))["steve"]["helper"]["clone_s"]["hdd vs ssd"]
    check(c["verdict"] == TR.UNDECIDED and c["ratio"] is None and c["a"]["n"] == 2 and c["b"]["n"] == 5,
          w + "two rows on one side read UNDECIDED with the counts (%s)" % c["why"])
    u = RS.report([{"unit": "x", "host": "steve", "kind": "helper", "disk": "large", "medium": "hdd", "layout": "before",
                    "clone_s": "UNMEASURED: x"}])["steve"]["helper"]["clone_s"]["hdd vs ssd"]
    check(u["a"]["n"] == 0, w + "an UNMEASURED value is not counted as a row")
    z = RS.report(_rows(fx, "helper", [5.0] * 3, layout="after") + _rows(fx, "helper", [0.0] * 3))["steve"]["helper"]["clone_s"]["after vs before"]
    check(z["verdict"] == TR.UNDECIDED and z["ratio"] is None and "median is 0" in z["why"], w + "a baseline median of 0 reads UNDECIDED with its cause")


def _tell_fixture(fx):
    sent = []

    def runner(argv, **kw):
        sent.append((argv, kw.get("input")))
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
    return sent, runner


def t_a_failing_kind_tells_the_conductor_once(fx):
    w = "a-failing-kind-tells-the-conductor-once: "
    fx.log.parent.mkdir()
    rows = _rows(fx, "mod", [300.0] * 3, medium="hdd") + _rows(fx, "mod", [30.0] * 3)
    row = {"unit": "u", "kind": "mod", "disk": "large", "host": "steve"}
    first = RS.tell_owed(row, RS.report(rows), now=1.0, log_path=str(fx.log))
    second = RS.tell_owed(row, RS.report(rows), now=2.0, log_path=str(fx.log))
    text = fx.log.read_text() if fx.log.exists() else ""
    check(text.count("RUN SPEED") == 1 and "clone_s" in text and "FAIL" in text and "steve" in text and "hdd vs ssd" in text,
          w + "one line names the host, the comparison, the measure and FAIL: %r" % text[-300:])
    check(first and not second, w + "the same FAIL read again writes none")
    ok = RS.report(_rows(fx, "mod", [30.0] * 3, medium="hdd") + _rows(fx, "mod", [30.0] * 3))
    RS.tell_owed(row, ok, now=3.0, log_path=str(fx.log))
    RS.tell_owed(row, RS.report(rows), now=4.0, log_path=str(fx.log))
    check(fx.log.read_text().count("RUN SPEED") == 2, w + "after a PASS reading, a new FAIL is told again")
    after = _rows(fx, "mod", [300.0] * 3, layout="after") + _rows(fx, "mod", [30.0] * 3)
    RS.tell_owed(row, RS.report(after), now=5.0, log_path=str(fx.log))
    check(fx.log.read_text().count("RUN SPEED") == 3 and "after vs before" in fx.log.read_text(),
          w + "a FAIL of the after-the-change comparison tells too, naming it")
    ctx = RS.report(_rows(fx, "mod", [300.0] * 3, measure="publish_s", layout="after") + _rows(fx, "mod", [30.0] * 3, measure="publish_s"))
    RS.tell_owed(row, ctx, now=6.0, log_path=str(fx.log))
    check(fx.log.read_text().count("RUN SPEED") == 3, w + "a context measure (publish_s) that reads FAIL tells nothing")


def t_a_slow_disk_step_tells_the_conductor(fx):
    w = "a-slow-disk-step-tells-the-conductor: "
    fx.log.parent.mkdir()
    ok = {"unit": "u1", "kind": "helper", "disk": "large", "clone_s": 2.0 * RS.TRIAL_WORST_S[("helper", "clone_s")]}
    slow = {"unit": "u2", "kind": "helper", "disk": "large", "host": "steve", "clone_s": 2.0 * RS.TRIAL_WORST_S[("helper", "clone_s")] + 1}
    empty = RS.report([])
    check(not RS.slow_steps(ok), w + "a step at exactly the factor is not slow")
    RS.tell_owed(ok, empty, now=1.0, log_path=str(fx.log))
    check(not fx.log.exists() or "u1" not in fx.log.read_text(), w + "a step within the factor writes no line")
    RS.tell_owed(slow, empty, now=2.0, log_path=str(fx.log))
    text = fx.log.read_text()
    check("u2" in text and "clone_s" in text and "steve" in text, w + "a step beyond it writes one line naming the run, the host and the step")
    mod = {"unit": "u3", "kind": "mod", "disk": "large", "host": "steve", "tree_wait_max_s": 3 * RS.TRIAL_WORST_S[("mod", "tree_wait_s")]}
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
    rows = _rows(fx, "mod", [300.0] * 3, medium="hdd") + _rows(fx, "mod", [30.0] * 3)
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


def t_migrate_rebuilds_old_rows(fx):
    w = "migrate-rebuilds-old-rows: "
    root = fx.rows.parent / "dispatcher"
    for u, at in (("m1", 500.0), ("m2", 2000.0)):
        rec = fx.rec(u, fx.B, at=at)
        del rec["ran_on"]
        DH.write_record(rec, root)
    old = lambda u, **kw: dict({"unit": u, "item": u.upper(), "disk": "large", "kind": "helper", "clone_s": 7.0, "publish_s": 5.0}, **kw)  # noqa: E731
    with open(fx.rows, "w") as f:
        for r in (old("m1"), old("m2"), old("gone")):
            f.write(json.dumps(r) + "\n")
    with patch.object(DH, "state_dir", return_value=str(root)):
        n_rebuilt, n_kept = RS.migrate(here="Steve", root=root)
    rows = {r["unit"]: r for r in RS.read_rows()}
    check(sorted(rows) == ["gone", "m1", "m2"] and (n_rebuilt, n_kept) == (2, 1), w + "no unit lost or doubled: %s, %s" % (sorted(rows), (n_rebuilt, n_kept)))
    check(rows["m1"]["medium"] == "hdd" and rows["m1"]["layout"] == "before" and rows["m2"]["medium"] == "ssd" and rows["m2"]["layout"] == "after"
          and rows["m1"]["host"] == "steve", w + "a row takes host, medium and layout from its record: %s" % {k: rows["m1"].get(k) for k in ("host", "medium", "layout")})
    g = rows["gone"]
    check(g["clone_s"] == 7.0 and g["publish_s"] == 5.0 and g["host"] == "UNMEASURED: the run record is gone"
          and g["medium"].startswith("UNMEASURED: ") and g["layout"].startswith("UNMEASURED: "),
          w + "a row whose record is gone keeps its numbers and reads UNMEASURED in the new fields: %s" % g)
    before = fx.rows.read_text()
    with patch.object(DH, "state_dir", return_value=str(root)):
        RS.migrate(here="Steve", root=root)
    check(fx.rows.read_text() == before, w + "a second migrate changes nothing")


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
    t_stevedesktop_rmbig_changes_at_the_recorded_cutoff()
    tests = (t_a_row_reads_its_disk_from_the_clone_path, t_a_row_names_its_machine_and_the_disk_under_its_clone, t_a_value_not_measured_is_written_unmeasured,
             t_a_row_sums_the_publishes_of_its_run, t_a_run_has_one_row, t_the_report_compares_per_host_and_by_the_disk_not_by_its_name,
             t_too_few_rows_read_undecided, t_a_failing_kind_tells_the_conductor_once, t_a_slow_disk_step_tells_the_conductor,
             t_the_line_reaches_the_conductor_log_from_this_host, t_a_slow_step_stays_owed_after_failed_ssh,
             t_migrate_rebuilds_old_rows, t_a_run_end_writes_its_row)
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
