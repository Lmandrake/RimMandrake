#!/usr/bin/env python3
"""selftest_pipe_off_end.py: the promises of design/specs/2026-11-26-pipe-off-end/boundary.md (each t_ function is one
promise, by name). Offline: a temp control store, a temp concepts root, fake ledger items. Written before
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


def concepts(mod, verdict):
    root = tempfile.mkdtemp(prefix="poe_concepts_", dir=TMP)
    d = os.path.join(root, mod, "version", "in_game")
    os.makedirs(d)
    with open(os.path.join(d, "readiness_visit_3_20261120.md"), "w") as f:
        f.write("# readiness\n\nNOT READY. A BLOCKS ticket.\n")
    with open(os.path.join(d, "readiness_visit_12_20261124.md"), "w") as f:
        f.write("# readiness\n\n%s\n" % verdict)
    return root


def items(**states):
    return {k: NS(state=v) for k, v in states.items()}


def t_an_end_is_parsed_or_refused():
    e = E()
    assert e.parse("closed:RIMMANDRAKE_X_Y_Z") == {"kind": "closed", "item": "RIMMANDRAKE_X_Y_Z"}
    assert e.parse("ready:GimmeSomeSlack") == {"kind": "ready", "mod": "GimmeSomeSlack"}
    assert e.parse("cmd:true") == {"kind": "cmd", "cmd": "true"}
    for bad in ("", "soon", "closed:", "ready:", "cmd:"):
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
    C.switch("mod:GSS", True, "its readiness list is not READY", extra={"end": {"kind": "ready", "mod": "GSS"}},
             now=NOW - 60)
    C.switch("item:B_ITEM", True, "until A closes", extra={"end": {"kind": "closed", "item": "A_ITEM"}}, now=NOW - 60)
    C.switch("stage:6", True, "no end given", now=NOW - 60)
    root = concepts("GSS", "READY. No BLOCKS ticket is open on this path.")
    dry = E().sweep(apply=False, now=NOW, root=root, items=items(A_ITEM="done"))
    assert not any(x.get("lifted") for x in dry) and len(C.switches(now=NOW)) == 3, dry
    assert not C._q("SELECT * FROM acts WHERE kind='on'"), "apply=False wrote an on act"
    out = E().sweep(apply=True, now=NOW, root=root, items=items(A_ITEM="done"))
    lifted = sorted(r["scope"] for r in out if r.get("lifted"))
    assert lifted == ["item:B_ITEM", "mod:GSS"], out
    assert sorted(s["scope"] for s in C.switches(now=NOW)) == ["stage:6"], [dict(s) for s in C.switches(now=NOW)]
    r = [x for x in out if x["scope"] == "mod:GSS"][0]
    assert "undo: pipe off" in r["undo"] and "--end" in r["undo"], r
    acts = {a["scope"]: a for a in C._q("SELECT * FROM acts WHERE kind='on'")}
    assert sorted(acts) == ["item:B_ITEM", "mod:GSS"], acts
    assert all("program lift" in a["why"] and a["per_ruling"] == E().RULING for a in acts.values()), acts
    assert "true: readiness_visit_12_20261124.md reads READY" in acts["mod:GSS"]["why"], acts["mod:GSS"]
    assert "true: A_ITEM is done" in acts["item:B_ITEM"]["why"], acts["item:B_ITEM"]


def t_an_unread_end_lifts_nothing():
    C, _ = fresh()
    C.switch("mod:GSS", True, "x", extra={"end": {"kind": "ready", "mod": "GSS"}}, now=NOW - 60)
    C.switch("item:B", True, "x", extra={"end": {"kind": "closed", "item": "NOT_FILED"}}, now=NOW - 60)
    C.switch("item:C", True, "x", extra={"end": {"kind": "cmd", "cmd": "exit 2"}}, now=NOW - 60)
    C.switch("item:D", True, "x", extra={"end": {"kind": "closed", "item": "A"}}, now=NOW - 60)
    out = E().sweep(apply=True, now=NOW, root=tempfile.mkdtemp(dir=TMP), items=items(A="doing"))
    by = {r["scope"]: r for r in out}
    assert len(C.switches(now=NOW)) == 4, "an unread condition lifted an off"
    for s in ("mod:GSS", "item:B", "item:C"):
        assert by[s]["reading"].startswith("could not look"), by[s]
    assert by["item:D"]["reading"].startswith("false"), by["item:D"]
    C.switch("item:F", True, "x", extra=None, now=NOW - 60)
    assert len(C._q("SELECT scope FROM switches")) == 5, "the store stays readable with extra=None"
    bad = E().check(E()._end_of({"extra": "{not json"}))
    assert bad[0] is None and bad[1].startswith("could not look"), bad
    out = E().sweep(apply=True, now=NOW, root=tempfile.mkdtemp(dir=TMP), items=None)
    by2 = {r["scope"]: r for r in out}
    assert by2["item:F"]["end"] is None and not by2["item:F"].get("lifted") and len(C.switches(now=NOW)) == 5, by2["item:F"]
    assert all(r["reading"].startswith("could not look") for r in out if r["end"] and r["end"]["kind"] == "closed")


def t_undecodable_readiness_does_not_stop_the_sweep():
    C, _ = fresh()
    e = E()
    root = tempfile.mkdtemp(dir=TMP)
    path = _list(root, "GSS", "readiness.md", "READY\n")
    with open(path, "ab") as f:
        f.write(b"\x93")
    C.switch("mod:GSS", True, "wait for readiness", extra={"end": e.parse("ready:GSS")})
    C.switch("stage:6", True, "wait for A", extra={"end": e.parse("closed:A")})

    by = {r["scope"]: r for r in e.sweep(apply=True, root=root, items=items(A="done"))}
    assert by["mod:GSS"]["reading"].startswith("could not look:"), by
    assert by["stage:6"].get("lifted"), by
    assert [r["scope"] for r in C.switches()] == ["mod:GSS"], by


def t_git_failures_keep_their_diagnostics():
    e = E()
    root = tempfile.mkdtemp(dir=TMP)
    _list(root, "GSS", "readiness.md", "READY\n")
    _list(root, "GSS", "in_game/readiness_visit_1.md", "READY\n")
    diagnostic = "fatal: " + "long path/" * 25 + "\nCheck the repository permissions."
    failure = NS(returncode=128, stderr=diagnostic + "\n")
    clean = NS(returncode=0, stdout="")
    end = e.parse("ready:GSS")

    for command, results in (("status", [failure]), ("log", [clean, failure])):
        with patch.object(e.subprocess, "run", side_effect=results):
            ok, reading = e.check(end, root=root)
        assert ok is None and reading.startswith("could not look:"), reading
        assert f"git {command} exited 128: {diagnostic}" in reading, reading


def t_undo_preserves_literal_shell_arguments():
    C, _ = fresh()
    e = E()
    why = "Waiting for $BUILD_ID"
    end = 'cmd:test "$BUILD_ID" = nightly'
    C.switch("stage:6", True, why, extra={"end": e.parse(end)})

    row = e.sweep(apply=True, runner=lambda _cmd: 0)[0]
    undo = row["undo"].removeprefix("undo: ")
    # Capture the arguments without calling the live pipe.
    shell = "pipe() { printf '%s\\n' \"$@\"; }\nBUILD_ID=nightly\n" + undo
    args = subprocess.check_output(["sh", "-c", shell], text=True).splitlines()
    assert args == ["off", "stage:6", "--why", why, "--end", end], args


def t_his_holds_are_never_touched():
    C, _ = fresh()
    C.switch("mod:GSS", True, "his hold: x", layer="owner", said="hold it", extra={"end": {"kind": "cmd", "cmd": "true"}},
             now=NOW - 60)
    C.switch("mod:FW", True, "he ordered it", owner_said="switch FlowWorks off",
             extra={"end": {"kind": "cmd", "cmd": "true"}}, now=NOW - 60)
    out = E().sweep(apply=True, now=NOW, root=tempfile.mkdtemp(dir=TMP), items={})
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
    C.switch("mod:GSS", True, "readiness is not READY", now=NOW - 50 * 3600, extra={"end": {"kind": "ready", "mod": "GSS"}},
             until=NOW + 86400)
    C.switch("stage:6", True, "a broken stage", now=NOW - 3 * 3600, until=NOW + 86400)
    rows = E().rows(now=NOW, root=tempfile.mkdtemp(dir=TMP), items={})
    by = {r["scope"]: r for r in rows}
    assert by["mod:GSS"]["age"] == "2d" and by["mod:GSS"]["why"] == "readiness is not READY", by
    assert by["stage:6"]["end_text"] == "none set" and by["stage:6"]["age"] == "3h", by
    text = "\n".join(E().page_lines(rows))
    assert "mod:GSS" in text and "ready:GSS" in text and "none set" in text and "could not look" in text, text


def t_the_tick_and_the_page_read_it():
    """Wiring: the Maturation tick sweeps before it reads the holds; MATURATION_NOW prints the block."""
    src = open(os.path.join(HERE, "maturation_dispatch.py")).read()
    i, j = src.find("POE.safe_sweep(True, now)"), src.find("holds = OH.load()")
    assert 0 < i < j, "the tick does not sweep the end conditions before it reads the holds"
    import maturation_dispatch as MD
    C, root = fresh()
    C.switch("mod:GSS", True, "until A closes", now=NOW - 60, extra={"end": E().parse("closed:A")})
    assert [row["scope"] for row in C.switches(now=NOW)] == ["mod:GSS"]

    class HoldsRead(Exception):
        """End the applied tick at its first hold read, before dispatch."""

    def read_holds():
        assert not C.switches(now=NOW), "tick read holds before lifting the closed:A stop"
        raise HoldsRead

    # Exercise the timer's actual safe_sweep branch. Supplying fx skips that branch.
    import fleet_mods
    import judge_calibration_watch
    cfg = dict(MD.load_cfg(), advancing=[])
    with (
        patch.dict(os.environ, RM_MATURATION_DISPATCH_DIR=root),
        patch.multiple(MD, running_code=lambda root: None, repair_landing=lambda *args: None,
                       sync_clone=lambda *args: None, gather=lambda *args: {},
                       game_reserve_sync=lambda *args: ({}, []), game_deploy_sync=lambda *args: None,
                       account_gate=lambda: (True, "fixture"), read_releases=lambda: {}),
        patch("machine_line.read_local", return_value={}),
        patch.object(MD.AUT, "widen", return_value=cfg),
        patch.object(judge_calibration_watch, "tick", return_value={"launched": [], "rang": []}),
        patch.object(fleet_mods, "ledger", return_value=(None, NS(items=items(A="done")))),
        patch.object(MD.OH, "load", read_holds),
    ):
        try:
            MD.tick(root, cfg, apply=True, now=NOW)
        except HoldsRead:
            pass
        else:
            raise AssertionError("applied tick skipped its hold read")

    import maturation_now as MN
    md = "\n".join(MN.offs_md({"offs": [{"scope": "mod:GSS", "why": "w", "age": "2d", "end_text": "ready:GSS",
                                         "reading": "false: x"}]}))
    assert "## Switched off (1)" in md and "ready:GSS" in md, md
    assert "could not look" in "\n".join(MN.offs_md({"offs": None}))
    assert "boom" in "\n".join(MN.offs_md({"offs": {"could_not_look": "boom"}}))


def t_the_tick_reads_the_ledger_only_for_a_closed_end():
    """Waste read 107: safe_sweep replayed the whole ledger (13,485 items, 1.25 s measured 2026-12-16) on each 60 s
    tick although only a closed: end reads it. No unheld off with a closed: end: 0 ledger reads; one: 1, and it lifts."""
    import fleet_mods
    C, root = fresh()
    C.switch("mod:GSS", True, "until ready", now=NOW - 60, extra={"end": E().parse("ready:GSS")})
    C.switch("mod:HIS", True, "his", now=NOW - 60, owner_said="hold it", extra={"end": E().parse("closed:A")})
    calls = []

    def led():
        calls.append(1)
        return None, NS(items=items(A="done"))
    with patch.object(fleet_mods, "ledger", led):
        rs, cause = E().safe_sweep(False, now=NOW)
        assert cause is None and len(rs) == 2, (rs, cause)
        assert len(calls) == 0, "safe_sweep read the ledger %d times with no unheld closed: end" % len(calls)
        C.switch("stage:6", True, "until A closes", now=NOW - 60, extra={"end": E().parse("closed:A")})
        rs, cause = E().safe_sweep(True, now=NOW)
        assert len(calls) == 1, "safe_sweep read the ledger %d times for one closed: end" % len(calls)
    assert [r["scope"] for r in rs if r.get("lifted")] == ["stage:6"], rs


def t_each_limit_names_its_danger():
    src = open(os.path.join(HERE, "pipe_off_end.py")).read()
    m = re.search(r"^# budget: .*\n(?:# budget: .*\n)*CMD_DEADLINE_S = ", src, re.M)
    assert m and "danger=" in m.group(0), "CMD_DEADLINE_S has no danger line above it"


def _list(root, mod, rel, text, mtime=None):
    p = os.path.join(root, mod, "version", *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    if mtime is not None:
        os.utime(p, (mtime, mtime))
    return p


def _git(cwd, *args, when=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    if when is not None:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = "@%d +0000" % when
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, timeout=time_budget.CALL_S)


def t_the_newest_readiness_list_decides():
    """Item RIMMANDRAKE_FIX_READINESS_READER_MISSES_IGNITION_LIST_PAGE_SAYS_NONE: Ignition's READY list is
    version/readiness.md, and the readers globbed only version/in_game/readiness_*.md."""
    e = E()
    ready, notready = "# readiness\n\n## Verdict\n\n**READY** (2026-12-02).\n", "# readiness\n\nNOT READY. X BLOCKS.\n"
    # only version/readiness.md, reading READY: the one function finds it, and the end condition reads it true
    root = tempfile.mkdtemp(prefix="poe_rl_", dir=TMP)
    p = _list(root, "Ignition", "readiness.md", ready)
    assert e.newest_readiness("Ignition", root) == p, e.newest_readiness("Ignition", root)
    ok, reading = e.check({"kind": "ready", "mod": "Ignition"}, root=root)
    assert ok is True and "readiness.md reads READY" in reading, (ok, reading)
    assert e.newest_readiness("Absent", root) is None
    # the third form on main (GimmeSomeSlack 0.3.0): version/readiness_<version>_<step>_<date>.md
    g = _list(root, "GSS", "readiness_0_3_0_preflight_to_build_20261130.md", ready)
    assert e.newest_readiness("GSS", root) == g
    # both forms: the newest decides, either way round (a temp root outside git: the file time decides)
    for older, newer, want in ((notready, ready, True), (ready, notready, False)):
        root = tempfile.mkdtemp(prefix="poe_rl_", dir=TMP)
        _list(root, "M", "in_game/readiness_visit_12_20261124.md", older, mtime=NOW - 3600)
        n = _list(root, "M", "readiness.md", newer, mtime=NOW)
        assert e.newest_readiness("M", root) == n, (e.newest_readiness("M", root), n)
        assert e.check({"kind": "ready", "mod": "M"}, root=root)[0] is want
        root = tempfile.mkdtemp(prefix="poe_rl_", dir=TMP)
        n = _list(root, "M", "in_game/readiness_visit_12_20261124.md", newer, mtime=NOW)
        _list(root, "M", "readiness.md", older, mtime=NOW - 3600)
        assert e.newest_readiness("M", root) == n
        assert e.check({"kind": "ready", "mod": "M"}, root=root)[0] is want
    # Pyrelands on main: the 2026-11-28 list is newer than visit 9's, though it carries no visit number
    root = tempfile.mkdtemp(prefix="poe_rl_", dir=TMP)
    _list(root, "P", "in_game/readiness_visit_9_20261124.md", ready, mtime=NOW - 86400)
    n = _list(root, "P", "in_game/readiness_0_2_0_blind_to_in_game_20261128.md", notready, mtime=NOW)
    assert e.newest_readiness("P", root) == n
    # in a git checkout every file has the checkout's time: the last commit of a clean file decides, and an
    # uncommitted edit (dirty or untracked) is newer than its commit, so its file time decides
    repo = tempfile.mkdtemp(prefix="poe_git_", dir=TMP)
    _git(repo, "init", "-q")
    root = os.path.join(repo, "concepts")
    a = _list(root, "M", "in_game/readiness_visit_12_20261124.md", notready)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "a", when=int(NOW - 7200))
    b = _list(root, "M", "readiness.md", ready)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "b", when=int(NOW - 3600))
    os.utime(a, (NOW + 999, NOW + 999))      # a fresh checkout's times say nothing
    os.utime(b, (NOW - 99999, NOW - 99999))
    assert e.newest_readiness("M", root) == b, e.newest_readiness("M", root)
    with open(a, "a", encoding="utf-8") as f:   # a dirty edit to the older list: it is the newest word now
        f.write("edited\n")
    os.utime(a, (NOW + 999, NOW + 999))
    assert e.newest_readiness("M", root) == a, e.newest_readiness("M", root)
    # a second read of unchanged lists asks git nothing (a git log walks history: the tick simulations read the lists
    # many times, and a publish's checks ran for minutes without this)
    real, calls = subprocess.run, []
    subprocess.run = lambda *a, **k: (calls.append(a), real(*a, **k))[1]
    try:
        e.newest_readiness("M", root)
        e.newest_readiness("M", root)
    finally:
        subprocess.run = real
    assert not calls, "an unchanged list asked git again: %r" % calls
    # list_dispatch.readiness_texts reads through the same function
    import list_dispatch as LD
    hold = os.path.join(TMP, "hold_empty.json")
    with open(hold, "w") as f:
        json.dump({"holds": []}, f)
    saved = {k: os.environ.get(k) for k in ("RM_CONTROL_MODS", "RM_OWNER_HOLD_FILE")}
    os.environ.update(RM_CONTROL_MODS="Ignition", RM_OWNER_HOLD_FILE=hold)
    try:
        fresh()
        root = tempfile.mkdtemp(prefix="poe_rl_", dir=TMP)
        _list(root, "Ignition", "readiness.md", ready)
        texts = LD.readiness_texts(root)
        assert texts.get("Ignition") == ready, texts
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def t_one_git_read_primes_every_readiness_time():
    """18 `git` processes for 9 readiness lists (one status and one log each, 1.0 s, 2026-12-11): the lane asks for the
    commit times of all the lists at once, with one status and one log, and each time equals the one asked alone."""
    e = E()
    root = tempfile.mkdtemp(dir=TMP)
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")

    def git(*args, when=None):
        subprocess.run(["git", "-C", root] + list(args), check=True, capture_output=True, env=dict(
            env, **({"GIT_COMMITTER_DATE": "%d +0000" % when, "GIT_AUTHOR_DATE": "%d +0000" % when} if when else {})))
    git("init", "-q")
    paths = {}
    for k, (mod, name, when) in enumerate((("A", "readiness.md", 1_700_000_100), ("A", "readiness_2.md", 1_700_000_300),
                                           ("B", "readiness.md", 1_700_000_200), ("B", "readiness_1.md", 1_700_000_400),
                                           ("C", "readiness.md", 1_700_000_500), ("C", "readiness_1.md", 1_700_000_600))):
        paths[(mod, name)] = _list(root, mod, name, "READY %d\n" % k)
        git("add", "--", os.path.join(mod, "version", name))
        git("commit", "-q", "-m", "x", when=when)
    # list_dispatch.readiness_texts primes every advancing mod's lists in one status + one log (2 git calls, not 12)
    import control as C
    import list_dispatch as LD
    e._GIT_TIMES.clear()
    rt_calls = []
    real_run = subprocess.run
    with patch.object(C, "known_mods", lambda advancing_only=False: ["A", "B", "C"]), \
            patch.object(LD, "_held", lambda _m: None), \
            patch.object(e.subprocess, "run", lambda *a, **k: rt_calls.append(a[0][:4]) or real_run(*a, **k)):
        texts = LD.readiness_texts(root)
    assert texts == {"A": "READY 1\n", "B": "READY 3\n", "C": "READY 5\n"}, texts
    assert len(rt_calls) == 2, rt_calls
    _list(root, "B", "readiness_1.md", "READY, then edited\n")       # a clean file's time is its commit; a dirty one has none
    untracked = _list(root, "A", "readiness_3.md", "never committed\n")
    paths[("A", "readiness_3.md")] = untracked
    files = list(paths.values())
    alone = {}
    for p in files:
        alone[p] = e._git_time(p)
    e._GIT_TIMES.clear()
    calls = []
    real = subprocess.run
    with patch.object(e.subprocess, "run", lambda *a, **k: calls.append(a[0][:4]) or real(*a, **k)):
        e.prime_git_times(files)
    primed = {p: e._GIT_TIMES.get((p, os.stat(p).st_mtime_ns, os.stat(p).st_size), "unfilled") for p in files}
    assert len(calls) == 2, calls
    for p in files:      # a clean file is filled with the time asked alone; a dirty or untracked one is left to `_git_time`
        assert primed[p] == (alone[p] if alone[p] is not None else "unfilled"), (p, primed[p], alone[p])
    assert alone[paths[("A", "readiness_2.md")]] == 1_700_000_300
    assert alone[paths[("B", "readiness_1.md")]] is None and alone[untracked] is None, alone


def main():
    failed = 0
    tests = [t_an_end_is_parsed_or_refused, t_a_true_end_lifts_the_off, t_an_unread_end_lifts_nothing,
             t_undecodable_readiness_does_not_stop_the_sweep, t_git_failures_keep_their_diagnostics,
             t_undo_preserves_literal_shell_arguments,
             t_his_holds_are_never_touched, t_every_off_shows_its_reason_age_and_end, t_the_tick_and_the_page_read_it,
             t_each_limit_names_its_danger, t_the_newest_readiness_list_decides,
             t_one_git_read_primes_every_readiness_time, t_the_tick_reads_the_ledger_only_for_a_closed_end]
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
