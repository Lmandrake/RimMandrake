#!/usr/bin/env python3
"""selftest_pipe_off_end.py: the promises of design/specs/2026-11-26-pipe-off-end/boundary.md (each t_ function is one
promise, by name). Offline: a temp control store, fake ledger items. Written before
pipe_off_end.py; seen failing on the base (the module absent, `pipe off` without --end).

    python3 src/RimMandrake/rimflow/selftest_pipe_off_end.py
"""
import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils"), os.path.join(REPO, "src", "RimMandrake")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
import time_budget

os.environ["RM_UNDER_SELFTEST"] = "1"
TMP = tempfile.mkdtemp(prefix="selftest_pipe_off_end_")
atexit.register(shutil.rmtree, TMP, True)
NOW = 1_800_000_000.0


def fresh():
    d = tempfile.mkdtemp(prefix="poe_", dir=TMP)
    os.environ["RM_CONTROL_DB"] = os.path.join(d, "control.db")
    import control as C
    C.init(os.environ["RM_CONTROL_DB"])
    return C, d


def E():
    import pipe_off_end
    return pipe_off_end


def items(**states):
    return {k: NS(state=v) for k, v in states.items()}


def t_an_end_is_parsed_or_refused():
    e = E()
    assert e.parse("closed:RIMMANDRAKE_X_Y_Z") == {"kind": "closed", "item": "RIMMANDRAKE_X_Y_Z"}
    assert e.parse("cmd:true") == {"kind": "cmd", "cmd": "true"}
    for bad in ("", "soon", "closed:", "ready:X", "cmd:"):
        try:
            e.parse(bad)
        except e.Refused as x:
            assert "closed:<ITEM>" in str(x), str(x)
        else:
            raise AssertionError("%r was accepted" % bad)
    C, _ = fresh()
    import argparse
    o = argparse.Namespace(target="item:B_ITEM", why="w", owner_said=None, per_ruling=None, idem=None, end="soon")
    try:
        C.cmd_switch(o, True)
    except Exception as x:      # noqa: BLE001
        assert "closed:<ITEM>" in str(x), str(x)
    else:
        raise AssertionError("a bad --end was written")
    assert not C.switches(), "a refused --end wrote a switch"
    o.end = "closed:A_ITEM"
    C.cmd_switch(o, True)
    row = C.switches()[0]
    assert json.loads(row["extra"])["end"] == {"kind": "closed", "item": "A_ITEM"}, dict(row)


def t_a_true_end_lifts_the_off():
    C, _ = fresh()
    # written just before NOW: a switch-off is a Temporary Stop that ages out in 1 day (temporary_stop.py)
    C.switch("mod:GSS", True, "its check does not hold", extra={"end": {"kind": "cmd", "cmd": "true"}},
             now=NOW - 60)
    C.switch("item:B_ITEM", True, "until A closes", extra={"end": {"kind": "closed", "item": "A_ITEM"}}, now=NOW - 60)
    C.switch("family:art", True, "no end given", now=NOW - 60)
    for state in ("dropped", "superseded"):
        C.switch("item:WAIT_" + state.upper(), True, "until the predecessor closes",
                 extra={"end": {"kind": "closed", "item": state.upper()}}, now=NOW - 60)
    predecessors = items(A_ITEM="done", DROPPED="dropped", SUPERSEDED="superseded")
    expected_lifts = ["item:B_ITEM", "item:WAIT_DROPPED", "item:WAIT_SUPERSEDED", "mod:GSS"]
    dry = E().sweep(apply=False, now=NOW, items=predecessors)
    assert not any(x.get("lifted") for x in dry) and len(C.switches(now=NOW)) == 5, dry
    assert not C._q("SELECT * FROM acts WHERE kind='on'"), "apply=False wrote an on act"
    out = E().sweep(apply=True, now=NOW, items=predecessors)
    lifted = sorted(r["scope"] for r in out if r.get("lifted"))
    assert lifted == expected_lifts, out
    assert sorted(s["scope"] for s in C.switches(now=NOW)) == ["family:art"], [dict(s) for s in C.switches(now=NOW)]
    r = [x for x in out if x["scope"] == "mod:GSS"][0]
    assert "undo: pipe off" in r["undo"] and "--end" in r["undo"], r
    acts = {a["scope"]: a for a in C._q("SELECT * FROM acts WHERE kind='on'")}
    assert sorted(acts) == expected_lifts, acts
    assert all("program lift" in a["why"] and a["per_ruling"] == E().RULING for a in acts.values()), acts
    assert "true: exit 0" in acts["mod:GSS"]["why"], acts["mod:GSS"]
    assert "true: A_ITEM is done" in acts["item:B_ITEM"]["why"], acts["item:B_ITEM"]


def t_an_unread_end_lifts_nothing():
    C, _ = fresh()
    C.switch("mod:GSS", True, "x", extra={"end": {"kind": "cmd", "cmd": "no-such-program-xyz"}}, now=NOW - 60)
    C.switch("item:B", True, "x", extra={"end": {"kind": "closed", "item": "NOT_FILED"}}, now=NOW - 60)
    C.switch("item:C", True, "x", extra={"end": {"kind": "cmd", "cmd": "exit 2"}}, now=NOW - 60)
    C.switch("item:D", True, "x", extra={"end": {"kind": "closed", "item": "A"}}, now=NOW - 60)
    out = E().sweep(apply=True, now=NOW, items=items(A="doing"))
    by = {r["scope"]: r for r in out}
    assert len(C.switches(now=NOW)) == 4, "an unread condition lifted an off"
    for s in ("mod:GSS", "item:B", "item:C"):
        assert by[s]["reading"].startswith("could not look"), by[s]
    assert by["item:D"]["reading"].startswith("false"), by["item:D"]
    C.switch("item:F", True, "x", extra=None, now=NOW - 60)
    assert len(C._q("SELECT scope FROM switches")) == 5, "the store stays readable with extra=None"
    bad = E().check(E()._end_of({"extra": "{not json"}))
    assert bad[0] is None and bad[1].startswith("could not look"), bad
    out = E().sweep(apply=True, now=NOW, items=None)
    by2 = {r["scope"]: r for r in out}
    assert by2["item:F"]["end"] is None and not by2["item:F"].get("lifted") and len(C.switches(now=NOW)) == 5, by2["item:F"]
    assert all(r["reading"].startswith("could not look") for r in out if r["end"] and r["end"]["kind"] == "closed")


def t_undo_preserves_literal_shell_arguments():
    C, _ = fresh()
    e = E()
    why = "Waiting for $BUILD_ID"
    end = 'cmd:test "$BUILD_ID" = nightly'
    C.switch("family:art", True, why, extra={"end": e.parse(end)})

    row = e.sweep(apply=True, runner=lambda _cmd: 0)[0]
    undo = row["undo"].removeprefix("undo: ")
    # Capture the arguments without calling the live pipe.
    shell = "pipe() { printf '%s\\n' \"$@\"; }\nBUILD_ID=nightly\n" + undo
    args = subprocess.check_output(["sh", "-c", shell], text=True).splitlines()
    assert args == ["off", "family:art", "--why", why, "--end", end], args


def t_his_holds_are_never_touched():
    C, _ = fresh()
    C.switch("mod:GSS", True, "his hold: x", layer="owner", said="hold it", extra={"end": {"kind": "cmd", "cmd": "true"}},
             now=NOW - 60)
    C.switch("mod:FW", True, "he ordered it", owner_said="switch FlowWorks off",
             extra={"end": {"kind": "cmd", "cmd": "true"}}, now=NOW - 60)
    out = E().sweep(apply=True, now=NOW, items={})
    assert sorted(r["scope"] for r in out) == ["mod:FW", "mod:GSS"], out
    assert len(C.switches(now=NOW)) == 2 and not any(r.get("lifted") for r in out), out
    assert all("his" in r["reading"] for r in out), out

    C, _ = fresh()
    scope = "mod:GSS"
    C.switch(scope, True, "wait for the check", extra={"end": E().parse("cmd:true")})

    def replace_during_check(_cmd):
        C.switch(scope, True, "owner needs a look", owner_said="keep GSS off")
        return 0

    out = E().sweep(apply=True, runner=replace_during_check)
    assert [r["said"] for r in C.switches()] == ["keep GSS off"], out
    assert not out[0].get("lifted") and not C._q("SELECT id FROM acts WHERE kind='on'"), out


def t_every_off_shows_its_reason_age_and_end():
    C, _ = fresh()
    # each states an age-out past NOW (a Temporary Stop with none ages out 1 day after its start)
    C.switch("mod:GSS", True, "its check fails", now=NOW - 50 * 3600, extra={"end": {"kind": "cmd", "cmd": "exit 2"}},
             until=NOW + 86400)
    C.switch("family:art", True, "a broken stage", now=NOW - 3 * 3600, until=NOW + 86400)
    rows = E().rows(now=NOW, items={})
    by = {r["scope"]: r for r in rows}
    assert by["mod:GSS"]["age"] == "2d" and by["mod:GSS"]["why"] == "its check fails", by
    assert by["family:art"]["end_text"] == "none set" and by["family:art"]["age"] == "3h", by
    text = "\n".join(E().page_lines(rows))
    assert "mod:GSS" in text and "cmd:exit 2" in text and "none set" in text and "could not look" in text, text


def t_each_limit_names_its_danger():
    src = open(os.path.join(HERE, "pipe_off_end.py")).read()
    m = re.search(r"^# budget: .*\n(?:# budget: .*\n)*CMD_DEADLINE_S = ", src, re.M)
    assert m and "danger=" in m.group(0), "CMD_DEADLINE_S has no danger line above it"


def main():
    failed = 0
    tests = [t_an_end_is_parsed_or_refused, t_a_true_end_lifts_the_off, t_an_unread_end_lifts_nothing,
             t_undo_preserves_literal_shell_arguments,
             t_his_holds_are_never_touched, t_every_off_shows_its_reason_age_and_end, t_each_limit_names_its_danger]
    for t in tests:
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001 - a promise whose test cannot run is a FAIL, never a crash
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:400]))
    print("FAILED %d of %d" % (failed, len(tests)) if failed else "ALL PASS (%d)" % len(tests))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
