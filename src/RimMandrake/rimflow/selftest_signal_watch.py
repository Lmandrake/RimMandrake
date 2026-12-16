#!/usr/bin/env python3
"""selftest_signal_watch.py -- the failed-unit, unfiled-alarm and standing-flag answers of signal_watch.py."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import signal_watch as SW  # noqa: E402

SCH = {"signal_watch": {"enabled": True, "ops_dir": "/nonexistent"}}
H, DAY = 3600, 86400
T0 = 100 * DAY + 5 * H


def ts(s):
    return float(s) if s is not None else None


def run(failed=(), timers=(), alarms=None, flags=None, st=None, now=T0, reading=True, paused=None, sch=SCH, sanity=None):
    st = {} if st is None else st
    acts = []
    alarms = {} if alarms is None else alarms
    flags = {"flags": []} if flags is None else flags
    if isinstance(flags, dict) and "at" not in flags:
        flags = dict(flags, at=str(now))
    obs = {"paused": paused, "signals": {"units": lambda: (list(failed), list(timers)) if reading else None,
                                         "alarms": lambda: alarms, "flags": lambda: flags}}
    if sanity is not None:
        obs["signals"]["sanity"] = lambda: sanity if sanity != "unreadable" else None
    SW.step(sch, st, obs, now, lambda **a: acts.append(a), str, ts)
    return acts, st


def test_sanity():
    dirty = {"start": {"at": 5.0, "problems": ["selftest_stale 900 over 500"]}}
    acts, st = run(sanity=dirty)
    assert [a["kind"] for a in acts] == ["scratch:sanity:start"]
    assert acts[0]["conductor_log"] and acts[0]["raise_first"] and "900 over 500" in acts[0]["why"]
    assert "OPS_SCRATCH_DIRT_MEASURE_AT_START" in acts[0]["why"], "the alarm names its one fixed item"
    assert run(sanity=dirty, st=st, now=T0 + 400)[0] == [], "one record is one alarm"
    dirty = dict(dirty, end={"at": 6.0, "problems": ["1 refused"]})
    assert [a["kind"] for a in run(sanity=dirty, st=st, now=T0 + 800)[0]] == ["scratch:sanity:end"]
    assert run(sanity={"start": {"at": 7.0, "problems": []}, "end": {"at": 8.0, "problems": []}})[0] == [], "clean is silent"
    assert run(sanity={})[0] == [], "no run yet"
    # RIMMANDRAKE_SLIM_SCRATCH_REAP_MEMORY_EIGHT_GIG_EVERY_HOUR: the alarm named the rule's base
    # OPS_SCRATCH_DIRT_MEASURE_AT_END, an item never filed; the item ops_watch holds for the rule is the one to name
    other = {"DISK_FULL:disk.free": {"name": "OPS_UNRELATED_ITEM", "item": "OPS_UNRELATED_ITEM", "state": "OPEN"},
             "SCRATCH_DIRTY_START:disk.scratch_dirty_start": {"name": "OPS_SCRATCH_DIRT_MEASURE_AT_START_ABCD",
                                                              "item": "OPS_SCRATCH_DIRT_MEASURE_AT_START_ABCD", "state": "OPEN"}}
    held = dict(other, **{"SCRATCH_DIRTY_END:disk.scratch_dirty_end": {
        "name": "OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ", "item": "OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ", "state": "OPEN"}})
    acts = run(sanity={"end": {"at": 9.0, "problems": ["1 failure(s)"]}}, alarms=held)[0]
    assert [a["kind"] for a in acts] == ["scratch:sanity:end"]
    assert "item OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ" in acts[0]["why"], acts[0]["why"]
    assert "OPS_UNRELATED_ITEM" not in acts[0]["why"] and "OPS_SCRATCH_DIRT_MEASURE_AT_START_ABCD" not in acts[0]["why"], acts[0]["why"]
    acts = run(sanity={"end": {"at": 9.0, "problems": ["1 failure(s)"]}}, alarms=other)[0]
    assert "item OPS_SCRATCH_DIRT_MEASURE_AT_END;" not in acts[0]["why"] + ";" and \
        "none held yet" in acts[0]["why"] and "SCRATCH_DIRTY_END" in acts[0]["why"], \
        "no item held yet: the alarm names the rule, never a bare base as an item"
    assert "OPS_UNRELATED_ITEM" not in acts[0]["why"] and "OPS_SCRATCH_DIRT_MEASURE_AT_START_ABCD" not in acts[0]["why"], acts[0]["why"]
    assert [a["kind"] for a in run(sanity="unreadable")[0]] == ["signal:sanity"], "a torn record is blindness, said aloud"


def test_gates():
    assert run(failed=["a.scope"], paused="x")[0] == []
    assert run(failed=["a.scope"], sch={})[0] == []
    _, st = run(failed=["a.scope"])
    assert run(failed=["a.scope"], st=st, now=T0 + 299)[0] == [], "throttled"
    acts, _ = run(reading=False)
    assert [a["kind"] for a in acts] == ["signal:units"], "no reading is said, never read as all clear"


def test_plan():
    c = SW.config(SCH)
    assert SW.plan(c, "rm-harness-1.scope", []) == "reset"
    assert SW.plan(c, "rm-scratch-reap.service", ["rm-scratch-reap.timer"]) == "start"
    assert SW.plan(c, "rm-scratch-reap.service", []) is None, "no timer: nothing says starting it is safe"
    assert SW.plan(c, "rm-selftests-nightly.service", ["rm-selftests-nightly.timer"]) is None, "not on the allow list"
    assert SW.plan(c, "Login-1.scope", []) is None, "the deny list ignores case"
    for u in ("rm-login-watch.service", "rm-account-switch.service", "rm-role-operations-1.service", "rm-role-1.scope"):
        assert SW.plan(c, u, [u.rsplit(".")[0] + ".timer"]) is None, u


def test_repair_bounded_then_alarm():
    u = "rm-pulse-update.service"
    st, kinds, now = {}, [], T0
    for i in range(4):
        acts, st = run([u], ["rm-pulse-update.timer"], st=st, now=now + i * 2000)
        kinds.append([(a["do"]) for a in acts])
    assert kinds == [["unit_repair"], ["unit_repair"], ["alarm"], ["alarm"]], kinds   # execute rate-limits the repeat
    acts, _ = run([u], ["rm-pulse-update.timer"], st=st, now=T0 + DAY)
    assert [a["do"] for a in acts] == ["unit_repair"], "a new day: a new repair"
    a = run([u], ["rm-pulse-update.timer"], now=T0)[0][0]
    assert a["how"] == "start"


def test_untouchable_alarms_after_standing():
    u = "rm-role-9.service"
    acts, st = run([u])
    assert acts == []
    acts, st = run([u], st=st, now=T0 + H)
    assert acts[0]["kind"] == "timer:" + u and acts[0]["conductor_log"] and "no safe" in acts[0]["why"]
    _, st = run([], st=st, now=T0 + DAY)
    assert st["signals"]["units"] == {}, "a unit that left is forgotten when its day ends"


def test_recovery_keeps_the_limit():
    u = "rm-pulse-update.service"
    st, kinds = {}, []
    for i in range(12):                     # fail, repair, recover, fail again: the unit flaps inside one day
        acts, st = run([u] if i % 2 == 0 else [], ["rm-pulse-update.timer"], st=st, now=T0 + i * 900)
        kinds += [a["do"] for a in acts]
    assert kinds.count("unit_repair") == 2 and "alarm" in kinds, kinds


def test_a_raising_reader_costs_only_itself():
    def boom():
        raise OSError("x")
    acts = []
    so = {"units": boom, "alarms": lambda: {}, "flags": boom}
    SW.step(SCH, {}, {"paused": None, "signals": so}, T0, lambda **a: acts.append(a), str, ts)
    assert [a["kind"] for a in acts] == ["signal:units", "signal:flags"], acts


def test_a_flags_stamp_that_raises_reads_blind():
    def bad(s):
        raise ValueError(s)
    acts = []
    so = {"units": lambda: ([], {}), "alarms": lambda: {}, "flags": lambda: {"at": "junk", "flags": []}}
    SW.step(SCH, {}, {"paused": None, "signals": so}, T0, lambda **a: acts.append(a), str, bad)
    assert [a["kind"] for a in acts] == ["signal:flags"], acts


def test_give_back_and_repair():
    _, st = run(["a.scope"])
    SW.give_back(st, {"unit": "a.scope"})
    assert st["signals"]["units"]["a.scope"]["n"] == 0
    SW.give_back(st, {"unit": "gone"})

    class R:
        def __init__(self, rc, err=""):
            self.returncode, self.stderr = rc, err
    calls = []
    assert SW.repair({"unit": "u", "how": "start"}, lambda a: calls.append(a) or R(0)).startswith("repaired")
    assert calls == [("reset-failed", "u"), ("start", "--no-block", "u")]
    calls.clear()
    assert SW.repair({"unit": "u", "how": "reset"}, lambda a: calls.append(a) or R(0)).startswith("repaired")
    assert calls == [("reset-failed", "u")]
    assert SW.repair({"unit": "u", "how": "start"}, lambda a: R(1, "nope")) == "FAILED: reset-failed: nope"

    def boom(a):
        raise OSError
    assert SW.repair({"unit": "u", "how": "reset"}, boom).startswith("FAILED")


def test_files():
    alarms = {"T:a": {"state": "PENDING", "error": "ModuleNotFoundError", "tries": 3},
              "T:b": {"state": "PENDING", "error": "x", "tries": 2},
              "T:c": {"state": "OPEN", "error": "x", "tries": 9}, "bad": 3}
    acts, _ = run(alarms=alarms)
    assert [a["kind"] for a in acts] == ["ops:file_failed:T:a"] and acts[0]["conductor_log"]


def test_flags():
    now = T0 + 10 * DAY
    fl = {"flags": [{"key": "k", "rule": "run", "since": str(T0), "detail": "d"},
                    {"key": "k", "rule": "target", "since": str(T0), "alarm": False},
                    {"key": "young", "rule": "run", "since": str(now + 7 * DAY)},
                    {"key": "filed", "rule": "run", "since": str(T0)},
                    {"key": "filed", "rule": "target", "since": str(T0), "alarm": True},
                    {"key": "nosince", "rule": "band"}, "junk"]}
    acts, st = run(flags=fl, now=now)
    assert [a["kind"] for a in acts] == ["ops:flag:k"], acts
    assert not acts[0].get("conductor_log"), "first answer: Operations"
    assert run(flags=fl, st=st, now=now + 6 * DAY)[0] == []
    acts, _ = run(flags=fl, st=st, now=now + 7 * DAY + 1)
    assert acts[0]["conductor_log"], "the note did not move it: now the Conductor"
    assert run()[0] == []
    _, st = run(flags={"flags": []}, st=st, now=now + 8 * DAY)
    assert st["signals"]["flags"] == {}, "a cleared flag starts over"


def test_blind_and_isolated():
    assert [a["kind"] for a in run(alarms="{")[0]] == ["signal:alarms"]
    assert [a["kind"] for a in run(flags="x")[0]] == ["signal:flags"]
    fl = {"flags": [{"key": "k", "since": str(T0 - 9 * DAY)}]}
    assert [a["kind"] for a in run(flags=dict(fl, at=str(T0 - DAY)))[0]] == ["signal:flags"], "a frozen snapshot is no standing flag"
    acts, _ = run(alarms={"a": {"state": "PENDING", "error": "e", "tries": "3"}}, flags=fl, st={"signals": {"units": ["bad"]}})
    assert [a["kind"] for a in acts] == ["ops:flag:k"], acts
    acts, _ = run(failed=["a.scope"], flags=fl, alarms={"b": {"state": "PENDING", "error": "e", "tries": 3}},
                  st={"signals": {"flags": 7}})
    kinds = [a.get("kind") for a in acts]
    assert "ops:file_failed:b" in kinds and "signal:flags" in kinds and None in kinds, kinds


def test_one_read_lost_to_a_replace_is_read_again():
    """timers-20261216213414: on drive D an open() that lands inside ops_watch's os.replace gets FileNotFoundError for
    some ms (probe 2026-12-16: 191 of 3750 reads, longest 16 ms). One such read is not a blind watch."""
    import builtins
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "flags.json"), "w") as f:
            f.write('{"flags": []}')
        lost = []

        def once(*a, **k):
            if not lost:
                lost.append(1)
                raise FileNotFoundError("replace in progress")
            return builtins.open(*a, **k)
        SW.open = once
        try:
            assert SW.read_json({"ops_dir": d}, "flags.json") == {"flags": []}
        finally:
            del SW.open
        assert lost == [1]
        assert SW.read_json({"ops_dir": d}, "absent.json") is None, "a file that stays away is still no reading"
    assert SW.read_json({"ops_dir": None}, "flags.json") is None


def test_one_shots():
    class R:
        def __init__(self, rc, out=""):
            self.returncode, self.stdout = rc, out
    asked = []

    def show(*a):
        asked.append(a)
        return R(0, "Id=rm-arena-replay-v3.service\nTransient=yes\n\nId=rm-harness-1.scope\nTransient=yes\n\nId=rm-pulse.service\nTransient=no\n")
    failed = ["rm-arena-replay-v3.service", "rm-harness-1.scope", "rm-pulse.service", "rm-donor.service"]
    assert SW.one_shots(failed, ["rm-donor.timer"], show) == {"rm-arena-replay-v3.service", "rm-harness-1.scope"}
    assert "rm-donor.service" not in asked[0], "a same-named timer makes it a failed timer, Transient or not"
    assert SW.one_shots(failed, [], lambda *a: R(1)) == set(), "no reading excuses nothing"

    def boom(*a):
        raise OSError("x")
    assert SW.one_shots(failed, [], boom) == set()
    assert SW.one_shots([], [], boom) == set()


def test_read_units_drops_one_shot_services_keeps_scopes():
    class R:
        returncode = 0

        def __init__(self, out):
            self.stdout = out

    def fake(*a, **k):
        if a[0] == "list-units":
            return R('[{"unit":"rm-arena-replay-v3.service"},{"unit":"rm-harness-1.scope"},{"unit":"rm-pulse.service"}]')
        if a[0] == "list-timers":
            return R('[{"unit":"rm-pulse.timer"}]')
        return R("Id=rm-arena-replay-v3.service\nTransient=yes\n\nId=rm-harness-1.scope\nTransient=yes\n")
    real = SW._systemctl
    SW._systemctl = fake
    try:
        assert SW.read_units() == (["rm-harness-1.scope", "rm-pulse.service"], ["rm-pulse.timer"])
    finally:
        SW._systemctl = real


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            n += 1
    print("selftest_signal_watch: %d/%d" % (n, n))
