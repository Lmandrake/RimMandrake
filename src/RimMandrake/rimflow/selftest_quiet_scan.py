#!/usr/bin/env python3
"""selftest_quiet_scan.py: quiet_scan.py over fake facts and a temp git repo. Nothing is launched; no model.
Page design/specs/2026-11-24-quiet-scan/boundary.md: one test per promise, of its name. Exit 0 all pass, 1 any fail."""
import atexit
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
TMP = tempfile.mkdtemp(prefix="selftest_quiet_scan_")
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_QUIET_SCAN_DIR"] = os.path.join(TMP, "state")
sys.path.insert(0, HERE)
try:
    import quiet_scan as QS
except ImportError as e:
    print("FAIL quiet_scan.py cannot be imported: %s" % e)
    sys.exit(1)

FAILS = []
GIT = QS.git
NOW = 1_800_000_000.0
DAY = 86400


def eq(got, want, what=""):
    if got != want:
        raise AssertionError("%s: got %r, want %r" % (what, got, want))


CFG = {"enabled": True, "seat": "BENCH", "quiet_days": 7, "files_per_run": 2, "reading_max_age_s": 600,
       "system_wait_s": 3600, "sonnet_cap_usd": 5}


def files_facts(**kw):
    f = {"tracked": ["src/RimMandrake/Utils/a.py", "src/RimMandrake/ModA/Defs/d.xml", "src/RimMandrake/ModA/Src/c.cs",
                     "src/RimUtinni/ModB/Src/b.cs"],
         "mods": {"src/RimMandrake/ModA": "ModA", "src/RimUtinni/ModB": "ModB"}, "changed": set(), "clean": set(),
         "recorded": set(), "flagged": set(), "ended": set(), "held": {}}
    f.update(kw)
    return f


def facts(**kw):
    f = {"files": files_facts(), "busy": None, "off": None, "paused": None, "pool": None, "runs": {}, "blind": None}
    f.update(kw)
    return f


def git(root, *a, **env):
    e = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", **env)
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t"] + list(a), cwd=root, env=e, check=True,
                          capture_output=True, text=True).stdout


def repo():
    """A repo with an old commit (30 days) of src/T/Old/*.cs and a fresh one that touches new.cs."""
    root = tempfile.mkdtemp(dir=TMP)
    git(root, "init", "-q", "-b", "main")
    d = os.path.join(root, "src/RimMandrake/M")
    os.makedirs(os.path.join(d, "About"))
    for n in ("About/About.xml", "old.cs", "new.cs", "edge6.cs", "edge8.cs"):
        open(os.path.join(d, n), "w").write("x\n")
    import time
    t = time.time()

    def commit(days, msg):
        when = "%d +0000" % (t - days * DAY)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", msg, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    commit(30, "old")
    for days, n in ((8, "edge8.cs"), (6, "edge6.cs"), (1, "new.cs")):
        open(os.path.join(d, n), "w").write("y%s\n" % n)
        commit(days, n)
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    return root, t


def printed(argv):
    """-> (exit code, what main printed)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = QS.main(argv)
    return rc, out.getvalue().strip()


def own_state(st=None):
    """A fresh state directory for one block; the shared one comes back after it."""
    d = tempfile.mkdtemp(dir=TMP)
    if st is not None:
        json.dump(st, open(os.path.join(d, "state.json"), "w"))
    return mock.patch.dict(os.environ, {"RM_QUIET_SCAN_DIR": d})


def t_a_file_changed_in_the_last_seven_days_is_never_picked():
    root, t = repo()
    ch = QS.changed_since(root, 7, t)
    p = "src/RimMandrake/M/"
    eq((p + "new.cs" in ch, p + "edge6.cs" in ch, p + "edge8.cs" in ch, p + "old.cs" in ch), (True, True, False, False), "git")
    f = files_facts(changed={"src/RimMandrake/ModA/Src/c.cs"})
    assert "src/RimMandrake/ModA/Src/c.cs" not in QS.candidates(f)
    # could not look is never "nothing changed"
    for broken in (tempfile.mkdtemp(dir=TMP), os.path.join(TMP, "absent")):
        try:
            QS.changed_since(broken, 7, t)
        except QS.Blind:
            pass
        else:
            raise AssertionError("no repo read as no changes: %s" % broken)
    shallow = os.path.join(TMP, "shallow")
    subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + root, shallow], check=True, capture_output=True)
    try:
        QS.changed_since(shallow, 7, t)
    except QS.Blind:
        pass
    else:
        raise AssertionError("a shallow clone read as a full history")
    d = QS.decide(CFG, {}, facts(files=None, blind="git log failed"), NOW)
    eq(d["decision"], "blind", "tick when git cannot answer")
    # gather asks git for origin/main now, and says so when git cannot answer
    for dead in ("fetch", "log"):
        def g(r, *a):
            if a[0] == dead:
                raise QS.Blind("git %s failed" % dead)
            return "" if a[0] == "fetch" else GIT(r, *a)
        with mock.patch.object(QS, "git", g), mock.patch.object(QS, "_flags", dict), \
                mock.patch.object(QS, "_records", dict), mock.patch.object(QS, "_holds", dict):
            f = QS.gather(CFG, {}, t, root)
        assert "git %s failed" % dead in (f["blind"] or ""), "git %s could not answer and gather is not blind: %s" % (dead, f["blind"])
    # a commit landed on origin/main that this clone's HEAD does not hold; an old-dated commit on top hides nothing under it
    git(root, "checkout", "-q", "-b", "landed")
    for days, n in ((2, "edge8.cs"), (40, "About/About.xml")):
        open(os.path.join(root, p, n), "a").write("z\n")
        when = "%d +0000" % (t - days * DAY)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", n, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(root, "checkout", "-q", "main")
    ch = QS.changed_since(root, 7, t)
    eq((p + "edge8.cs" in ch, p + "About/About.xml" in ch), (True, False), "origin/main, not HEAD; past an old-dated commit")


def t_mod_content_first():
    eq(QS.candidates(files_facts()), ["src/RimMandrake/ModA/Src/c.cs", "src/RimUtinni/ModB/Src/b.cs",
                                      "src/RimMandrake/ModA/Defs/d.xml", "src/RimMandrake/Utils/a.py"], "order")
    t_ = ["src/RimMandrake/ModA/Source/SelfTest/Program.cs", "src/RimMandrake/ModA/Source/AFuzz/AFuzz.cs",
          "src/RimMandrake/ModA/selftest_x.py", "src/RimMandrake/ModA/Source/Contest.cs"]
    eq(QS.candidates(files_facts(tracked=t_))[0], t_[3], "a test program inside a mod is not mod content")
    eq(QS.candidates(files_facts(tracked=t_ + ["src/RimMandrake/ModA/Defs/d.xml"]))[:2], [t_[3], "src/RimMandrake/ModA/Defs/d.xml"],
       "the mod's XML before its test programs")
    eq(QS.candidates(files_facts(recorded={"src/RimMandrake/ModA/Src/c.cs"}))[:2],
       ["src/RimUtinni/ModB/Src/b.cs", "src/RimMandrake/ModA/Src/c.cs"], "never read before out of date")
    root, t = repo()
    eq(QS.mod_dirs(root, ["src/RimMandrake/M/About/About.xml", "src/RimMandrake/Utils/x.py"]), {"src/RimMandrake/M": "M"}, "mods")


def t_a_file_that_needs_no_read_is_not_picked():
    c = "src/RimMandrake/ModA/Src/c.cs"
    for k in ("clean", "flagged", "ended"):
        assert c not in QS.candidates(files_facts(**{k: {c}})), k
    got = QS.candidates(files_facts(held={"ModA": "HELD BY OWNER"}))
    eq(got, ["src/RimUtinni/ModB/Src/b.cs", "src/RimMandrake/Utils/a.py"], "a held mod")

    def boom():
        raise RuntimeError("store unreadable")
    root, t = repo()
    for k in ("flags", "holds", "records"):
        try:
            QS.gather_files(root, 7, t, readers={k: boom})
        except QS.Blind:
            continue
        raise AssertionError("unreadable %s read as none" % k)
    f = QS.gather_files(root, 7, t, readers={"flags": lambda: {}, "records": lambda: {}, "holds": lambda: {}})
    eq(QS.candidates(f), ["src/RimMandrake/M/edge8.cs", "src/RimMandrake/M/old.cs", "src/RimMandrake/M/About/About.xml"],
       "the live gather over a real repo")
    old, e8 = "src/RimMandrake/M/old.cs", "src/RimMandrake/M/edge8.cs"
    h = QS.sha256(os.path.join(root, old))
    f = QS.gather_files(root, 7, t, readers={"flags": dict, "records": lambda: {e8: {"hash": "0" * 64}}, "holds": dict})
    eq(QS.candidates(f)[:2], [old, e8], "an out-of-date record, gathered, comes after a file never read")
    for ent, want in (({"hash": h, "status": "clean"}, set([old])), ({"hash": h}, set([old])),
                      ({"hash": h, "status": "dirty"}, set()), ({"hash": "0" * 64}, set())):
        f = QS.gather_files(root, 7, t, readers={"flags": lambda: {}, "records": lambda: {old: ent}, "holds": lambda: {}})
        eq(f["clean"], want, "a record %s" % ent)
        assert (old in QS.candidates(f)) == (not want), ent
    f = QS.gather_files(root, 7, t, readers={"flags": lambda: {e8: {}}, "records": lambda: {}, "holds": lambda: {"M": "held"}})
    eq((f["flagged"], f["held"]), (set([e8]), {"M": "held"}), "flags and holds reach the facts")
    # the three default readers are the tools' own
    import code_review_status as CRS
    import mod_owner_hold as MOH
    with mock.patch.object(CRS, "flags", lambda: {"f": 1}), mock.patch.object(CRS, "load", lambda: {"r": {}}), \
            mock.patch.object(MOH, "load", lambda: {"X": {"mod": "X", "date": "d", "said": "s"}}):
        eq((QS._flags(), QS._records(), list(QS._holds())), ({"f": 1}, {"r": {}}, ["X"]), "default readers")


def t_a_picked_file_ends_clean_flagged_or_with_a_noted_reason():
    root, t = repo()
    p = "src/RimMandrake/M/old.cs"
    QS.record_pick("u1", p, root, NOW)
    st = {"record": "DIRTY", "flag": False, "landed": True}

    def look(root_, path):
        return dict(st)
    rc, said = QS.end(p, "u1", "clean", None, root, NOW, look=look)
    assert rc == 2 and "mark-clean" in said, (rc, said)
    st["record"] = "CLEAN"
    st["landed"] = False
    rc, said = QS.end(p, "u1", "clean", None, root, NOW, look=look)
    assert rc == 2 and "./publish" in said, (rc, said)
    rc, said = QS.end(p, "u1", "flagged", None, root, NOW, look=look)
    assert rc == 2 and "is not FLAGGED" in said, (rc, said)
    st["flag"] = True
    rc, said = QS.end(p, "u1", "flagged", None, root, NOW, look=look)
    assert rc == 2 and "./publish" in said, (rc, said)
    eq(QS.ends(), [], "an unlanded flag records no outcome")
    st["flag"] = False
    rc, said = QS.end(p, "u1", "noted", "  ", root, NOW, look=look)
    assert rc == 2 and "--reason" in said, (rc, said)
    rc, said = QS.end(p, "u1", "gone", None, root, NOW, look=look)
    assert rc == 2, said
    rc, said = QS.end("src/RimMandrake/M/new.cs", "u1", "noted", "x", root, NOW, look=look)
    assert rc == 2 and "picked" in said, "a file nobody picked cannot end: %s" % said
    eq(QS.ends(), [], "a refusal records nothing")
    st["landed"] = True
    eq(QS.end(p, "u1", "clean", None, root, NOW, look=look)[0], 0, "clean")
    e = QS.ends()[-1]
    eq((e["path"], e["outcome"], e["run"]), (p, "clean", "u1"), "row")
    assert e["sha256"] == QS.sha256(os.path.join(root, p))
    # what a run left with no outcome is noted with that run's end
    q = "src/RimMandrake/M/edge8.cs"
    QS.record_pick("u2", q, root, NOW)
    QS.record_pick("u2", p, root, NOW)
    QS.end(p, "u2", "noted", "unreachable", root, NOW, look=look)
    s = {"run": {"unit": "u2"}}
    QS.harvest(s, {"u2": {"live": False, "counts": True, "result": "success (0)"}}, NOW)
    e = QS.ends()[-1]
    eq((e["path"], e["outcome"]), (q, "noted"), "harvest")
    assert "u2" in e["reason"] and "success" in e["reason"], e
    f = QS.gather_files(root, 7, t, readers={"flags": lambda: {}, "records": lambda: {}, "holds": lambda: {}})
    assert p not in QS.candidates(f) and q not in QS.candidates(f), "an ended file is not picked again on the same bytes"
    open(os.path.join(root, p), "a").write("z\n")
    f = QS.gather_files(root, 7, t, readers={"flags": lambda: {}, "records": lambda: {}, "holds": lambda: {}})
    assert p in QS.candidates(f), "new bytes are a new file to read"
    eq(f["picked"], {}, "a file whose picks all ended is not behind the others when it is owed a new read")
    # the run's own two words, through main: the pick is recorded, the same file until it ends, the end's refusal is its exit
    c = p
    with own_state({"run": {"unit": "m1"}}), mock.patch.object(QS, "REPO", root), \
            mock.patch.object(QS, "landed_cfg", lambda r: CFG), \
            mock.patch.object(QS, "gather", lambda cfg, st_, now, root=None: facts(files=files_facts(tracked=[c, q]))):
        eq(printed(["next", "--run", "m1"]), (0, "READ " + q), "next")
        eq([(x["run"], x["path"]) for x in QS.picks()], [("m1", q)], "the pick is recorded")
        eq(printed(["next", "--run", "m1"]), (0, "READ " + q), "a file with no outcome is given again, never a second one")
        eq(len(QS.picks()), 1, "and picked once")
        rc, text = printed(["end", q, "--run", "m1", "--outcome", "noted"])
        assert rc == 2 and "--reason" in text, "a refused end exits 2: %s %s" % (rc, text)
        eq(printed(["end", q, "--run", "m1", "--outcome", "noted", "--reason", "x"])[0], 0, "end")
        eq([e["path"] for e in QS.ends()], [q], "the end is recorded")
        eq(printed(["next", "--run", "m1"]), (0, "READ " + c), "then the next file")

        def dark(*a, **k):
            raise QS.Blind("fetch failed")
        with mock.patch.object(QS, "end", dark):
            eq(printed(["end", c, "--run", "m1", "--outcome", "clean"])[0], 3, "could not look is not ended")
    # look_at, for real: a record line and the file's bytes are landed only when origin/main holds them
    rec = os.path.join(root, QS.REC)
    os.makedirs(rec + "/flags")
    import code_review_status as CRS
    with mock.patch.object(CRS, "ROOT", root), mock.patch.object(CRS, "REC_DIR", rec), \
            mock.patch.object(QS, "git", lambda r, *a: "" if a[0] == "fetch" else GIT(r, *a)):
        git(root, "checkout", "-q", "--", p)
        eq(QS.look_at(root, p), {"record": "DIRTY", "flag": False, "landed": True}, "no record")
        line = json.dumps({"path": p, "sha256": QS.sha256(os.path.join(root, p)), "verdict": "clean", "seat": "T",
                           "ts": "2026-11-24T00:00:00Z", "sha": "x", "date": "2026-11-24", "cleanCount": 1})
        open(os.path.join(rec, "T.jsonl"), "w").write(line + "\n")
        eq(QS.look_at(root, p), {"record": "CLEAN", "flag": False, "landed": False}, "an unlanded record")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "rec")
        eq(QS.look_at(root, p)["landed"], False, "a commit that is not on origin/main")
        git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
        eq(QS.look_at(root, p), {"record": "CLEAN", "flag": False, "landed": True}, "landed")
        open(os.path.join(rec, "flags", "T.jsonl"), "w").write(json.dumps(
            {"event": "flag", "path": p, "seat": "T", "sha256": "x", "ts": "2026-11-24T00:00:00Z", "why": "w"}) + "\n")
        eq(QS.look_at(root, p), {"record": "CLEAN", "flag": True, "landed": False}, "an unlanded flag")
        open(os.path.join(root, p), "a").write("fix\n")
        git(root, "add", QS.REC)
        git(root, "commit", "-q", "-m", "flag")
        git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
        eq(QS.look_at(root, p)["landed"], False, "a fix that is not on origin/main")


def t_a_system_death_releases_the_file():
    root, t = repo()
    import detached_helper as DH
    fin = {"unit": "r", "status": "finished", "result": "success (exited 0)", "clone": "/c", "seat": "BENCH", "at": NOW}
    for rec, live, want in ((None, "dead", {}), (fin, "running", {"r": {"live": True}}),
                            (fin, "launching", {"r": {"live": True}})):
        with mock.patch.object(DH, "read_record", lambda u: rec), mock.patch.object(DH, "live_status", lambda r: live):
            eq(QS._run("r"), want, "%s %s" % (rec, live))
    for res, counts in (("success (exited 0)", True), ("killed (signal TERM)", False), ("timeout (killed KILL)", False)):
        with mock.patch.object(DH, "read_record", lambda u: dict(fin, result=res)), \
                mock.patch.object(DH, "live_status", lambda r: "finished"):
            r = QS._run("r")["r"]
            eq((r["live"], r["counts"]), (False, counts), res)
    eq(QS._run(None), {}, "no run")
    p = "src/RimMandrake/M/old.cs"
    n = len(QS.ends())
    QS.record_pick("u3", p, root, NOW)
    s = {"run": {"unit": "u3"}}
    QS.harvest(s, {"u3": {"live": False, "counts": False, "result": "killed"}}, NOW)
    eq(len(QS.ends()), n, "nothing noted")
    f = QS.gather_files(root, 7, t, readers={"flags": lambda: {}, "records": lambda: {}, "holds": lambda: {}})
    eq(f["picked"], {p: 1}, "a released pick is counted")
    assert not s.get("stopped"), s
    eq(QS.decide(CFG, s, facts(), NOW + 60)["decision"], "system_wait", "waits")
    eq(QS.decide(CFG, s, facts(), NOW + 3601)["decision"], "launch", "then goes")
    with own_state({"run": {"unit": "u3"}}):        # tick waits its setting after a run that did not count
        fx = {"facts": lambda cfg, st, now: facts(runs={"u3": {"live": False, "counts": False, "result": "killed"}}),
              "account": lambda: (True, ""), "launch": lambda cfg: (0, "", "u3c")}
        eq(QS.tick(CFG, True, fx, NOW)["decision"], "system_wait", "tick after a killed run")
        eq(QS._state()["wait_until"], NOW + CFG["system_wait_s"], "system_wait_s")
    eq(QS.candidates(files_facts(picked={"src/RimMandrake/ModA/Src/c.cs": 1}))[-1], "src/RimMandrake/ModA/Src/c.cs",
       "a released file goes behind the files picked fewer times")
    s = {"run": {"unit": "u3b"}}
    QS.harvest(s, {}, NOW)          # no record of the run: could not look, nothing harvested
    eq((s.get("run"), len(QS.ends())), ({"unit": "u3b"}, n), "a run that cannot be seen stays")
    eq(QS.decide(CFG, s, facts(), NOW)["decision"], "blind", "and launches nothing")


def t_the_job_yields_to_a_live_mod_step():
    def rd(decision, live=(), age=10):
        return {"at": NOW - age, "mods": {"Pyrelands": {"decision": decision, "live": list(live)},
                                          "Held": {"decision": "owner_hold", "live": []}}}
    for d in ("live", "launch", "launched", "launch_wait", "launch_retry", "slots_full", "ready", "repairing", "settling"):
        assert QS.mod_step(rd(d), [], NOW, 600)[0], d
    for d in ("owner", "stopped", "ceiling", "owner_hold", "upstream_wait"):
        eq(QS.mod_step(rd(d), [], NOW, 600), (None, None), d)
    assert QS.mod_step(rd("owner", live=["rm-x"]), [], NOW, 600)[0], "a live unit under another decision"
    recs = [{"unit": "rm-detached-a", "env": {"RM_CONTROL_MOD": "Pyrelands"}}]
    assert QS.mod_step(rd("owner"), recs, NOW, 600)[0], "a live run the tick has not seen"
    eq(QS.mod_step(rd("owner"), [{"unit": "x", "env": {"RM_CONTROL_MOD": "none"}}, {"unit": "y", "env": None}], NOW, 600),
       (None, None), "a run on no mod")
    for bad in (None, {}, {"at": NOW - 601, "mods": {}}, {"at": NOW, "mods": None}, rd("owner", age=700)):
        busy, blind = QS.mod_step(bad, [], NOW, 600)
        assert blind and not busy, bad
    eq(QS.decide(CFG, {}, facts(busy="Pyrelands is live"), NOW)["decision"], "yields", "tick")
    import detached_helper as DH
    recs = [{"unit": "a", "status": "running"}, {"unit": "b", "status": "running"}, {"unit": "c", "status": "finished"}]
    with mock.patch.object(DH, "all_records", lambda: recs), \
            mock.patch.object(DH, "live_status", lambda r: "dead" if r["unit"] == "b" else "running"):
        eq([r["unit"] for r in QS._live_records()], ["a"], "the live runs")
    eq(QS.decide(CFG, {}, facts(blind="the reading is stale"), NOW)["decision"], "blind", "tick, stale reading")
    w = QS.next_word(CFG, {"run": {"unit": "u"}}, facts(busy="Pyrelands is live"), "u", [], NOW)
    eq(w[0], "YIELD", "next")
    eq(QS.next_word(CFG, {"run": {"unit": "u"}}, facts(blind="x"), "u", [], NOW)[0], "YIELD", "next, blind")
    eq(QS.next_word(CFG, {"run": {"unit": "u"}}, facts(), "u", [], NOW), ("READ", "src/RimMandrake/ModA/Src/c.cs"), "idle")


def t_the_gates_launch_nothing():
    D = lambda cfg=CFG, st=None, account=(True, ""), **kw: QS.decide(cfg, st or {}, facts(**kw), NOW, account)
    eq(D()["decision"], "launch", "the green case")
    # gather, for real: each gate's own answer reaches the facts, and one that cannot be read is blind
    import control as C
    import detached_helper as DH
    import maturation_dispatch as MD
    import pipeline_pause as PP
    import scratch_clone as SC
    root, t = repo()
    rdir = tempfile.mkdtemp(dir=TMP)

    def boom(*a, **k):
        raise RuntimeError("unreadable")

    def got(reading_at=t, recs=(), **over):
        json.dump({"at": reading_at, "mods": {}}, open(os.path.join(rdir, "reading.json"), "w"))
        p = {"blocked": lambda spec: None, "blocks": lambda mod, now: None, "pool": lambda dest: None, "run": lambda u: {}}
        p.update(over)
        files = {}

        def gf(r, days, now):
            files["days"] = days
            return files_facts()
        with mock.patch.object(C, "blocked", p["blocked"]), mock.patch.object(PP, "blocks", p["blocks"]), \
                mock.patch.object(SC, "pool_admit", p["pool"]), mock.patch.object(DH, "all_records", lambda: list(recs)), \
                mock.patch.object(DH, "pool_root", lambda: TMP), mock.patch.object(QS, "_run", p["run"]), \
                mock.patch.object(DH, "find_clone", lambda name: None), \
                mock.patch.object(DH, "live_status", lambda r: "running"), mock.patch.object(QS, "gather_files", gf), \
                mock.patch.object(QS, "git", lambda r, *a: ""), \
                mock.patch.dict(os.environ, {"RM_MATURATION_DISPATCH_DIR": rdir}):
            f = QS.gather(CFG, {"run": {"unit": "u"}}, t, root)
        eq(files["days"], 7, "quiet_days")
        return f
    f = got()
    eq((f["off"], f["paused"], f["pool"], f["busy"], f["blind"]), (None,) * 5, "all green")
    eq(got(blocked=lambda s: "off" if s["family"] == "quiet_scan" else None)["off"], "off", "pipe off family:quiet_scan")
    eq(got(blocked=lambda s: "off" if s["family"] == "detached" else None)["off"], "off", "pipe off family:detached")
    eq(got(blocks=lambda mod, now: "paused")["paused"], "paused", "the pause")
    eq(got(pool=lambda dest: "full")["pool"], "full", "the pool")
    eq(got(run=lambda u: {u: {"live": True}})["runs"], {"u": {"live": True}}, "the run")
    assert got(recs=[{"unit": "x", "status": "running", "env": {"RM_CONTROL_MOD": "M"}}])["busy"], "a live mod run"
    assert got(reading_at=t - 601)["blind"], "a stale reading"
    for k in ("blocked", "blocks", "pool", "run"):
        assert got(**{k: boom})["blind"], "%s unreadable" % k
    with mock.patch.object(DH, "drain_refusal", lambda now: "draining"):
        eq(QS.account_gate(), (False, "draining"), "the account drain")
    with mock.patch.object(DH, "drain_refusal", lambda now: None), mock.patch.object(MD, "account_gate", lambda: (False, "HOLD")):
        eq(QS.account_gate(), (False, "HOLD"), "the account pick")
    eq(D(cfg=dict(CFG, enabled=False))["decision"], "disabled", "")
    eq(D(off="OFF by pipe")["decision"], "off", "")
    eq(D(paused="pause all")["decision"], "pipeline_paused", "")
    eq(D(account=(False, "draining"))["decision"], "account_hold", "")
    eq(D(pool="pool full")["decision"], "pool_full", "")
    eq(D(st={"run": {"unit": "u"}}, runs={"u": {"live": True}})["decision"], "live", "")
    eq(D(files=files_facts(tracked=[]))["decision"], "none_left", "")
    # tick asks the account and hands --hand to the decision and to the run it launches
    def ticked(hand=None, account=(True, ""), **kw):
        sent = []
        with own_state():
            fx = {"facts": lambda cfg, st_, now: facts(**kw), "account": lambda: account,
                  "launch": lambda cfg: sent.append(1) or (0, "", "u")}
            return QS.tick(CFG, True, fx, NOW, hand)["decision"], len(sent), (QS._state().get("run") or {}).get("hand")
    eq(ticked(account=(False, "HOLD")), ("account_hold", 0, None), "tick under an account hold")
    eq(ticked(busy="b"), ("yields", 0, None), "tick beside a mod step")
    eq(ticked(hand="why", busy="b"), ("launched", 1, "why"), "tick --hand beside a mod step")
    eq(ticked(), ("launched", 1, None), "tick")
    # the settings that `next` obeys are origin/main's, not those of the run's own clone, which was taken before it started
    cfg = os.path.join(root, QS.CFG_REL)
    os.makedirs(os.path.dirname(cfg))
    json.dump(dict(CFG, enabled=False), open(cfg, "w"))
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "off")
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    json.dump(CFG, open(cfg, "w"))
    with own_state({"run": {"unit": "u"}}), mock.patch.object(QS, "REPO", root), mock.patch.object(QS, "load_cfg", lambda: CFG), \
            mock.patch.object(QS, "gather", lambda cfg_, st_, now, root=None: facts(
                files=files_facts(tracked=["src/RimMandrake/M/old.cs"]))):
        rc, text = printed(["next", "--run", "u"])
        assert text.startswith("YIELD") and "enabled" in text, "disabled on origin/main mid-run: %s" % text
        git(root, "update-ref", "refs/remotes/origin/main", "HEAD~1")
        rc, text = printed(["next", "--run", "u"])
        assert text.startswith("YIELD"), "settings that cannot be read: %s" % text
    # --hand skips the mod step and nothing else
    eq(QS.decide(CFG, {}, facts(busy="b"), NOW, hand="why")["decision"], "launch", "hand")
    for kw in ({"off": "x"}, {"paused": "x"}, {"pool": "x"}, {"blind": "x"}):
        assert QS.decide(CFG, {}, facts(**kw), NOW, hand="why")["decision"] != "launch", kw
    st = {"run": {"unit": "u"}}
    for kw in ({"off": "x"}, {"paused": "x"}):
        eq(QS.next_word(CFG, st, facts(**kw), "u", [], NOW)[0], "YIELD", str(kw))
    eq(QS.next_word(dict(CFG, enabled=False), st, facts(), "u", [], NOW)[0], "YIELD", "disabled")
    eq(QS.next_word(CFG, st, facts(), "u", ["a", "b"], NOW)[0], "DONE", "files_per_run")
    eq(QS.next_word(CFG, st, facts(), "other", [], NOW)[0], "YIELD", "a run that is not the scan's")
    h = {"run": {"unit": "u", "hand": "why"}}
    eq(QS.next_word(CFG, h, facts(busy="b"), "u", [], NOW)[0], "READ", "hand's one file")
    eq(QS.next_word(CFG, h, facts(busy="b"), "u", ["a"], NOW)[0], "DONE", "hand reads one file")


def t_a_run_that_ends_no_file_stops_the_scan():
    root, t = repo()
    QS.record_pick("u4", "src/RimMandrake/M/old.cs", root, NOW)
    s = {"run": {"unit": "u4"}}
    QS.harvest(s, {"u4": {"live": False, "counts": True, "result": "success (0)"}}, NOW)
    assert s.get("stopped") and "u4" in s["stopped"], s
    d = QS.decide(CFG, s, facts(), NOW)
    eq(d["decision"], "stopped", "")
    assert d.get("need"), d
    told = []
    QS.say_need(d, s, NOW, need=lambda text, now: told.append(text))
    d = QS.decide(CFG, s, facts(), NOW)
    QS.say_need(d, s, NOW, need=lambda text, now: told.append(text))
    eq(len(told), 1, "said once")
    QS.clear(s, "fixed the brief", NOW)
    eq(QS.decide(CFG, s, facts(), NOW)["decision"], "launch", "cleared")
    # a run that asked and was told to yield is no fault, and the next launch waits
    s = {"run": {"unit": "u5"}}
    QS.record_answer("u5", "YIELD", "a mod step", NOW)
    QS.harvest(s, {"u5": {"live": False, "counts": True, "result": "success (0)"}}, NOW)
    assert not s.get("stopped"), s
    eq(QS.decide(CFG, s, facts(), NOW + 60)["decision"], "system_wait", "a run that was told to yield is not sent again at once")
    # a run that never asked read nothing: it stops the scan
    s = {"run": {"unit": "u6"}}
    QS.harvest(s, {"u6": {"live": False, "counts": True, "result": "success (0)"}}, NOW)
    assert s.get("stopped") and "u6" in s["stopped"], s
    # tick itself harvests the ended run, before it decides
    d = tempfile.mkdtemp(dir=TMP)
    os.environ["RM_QUIET_SCAN_DIR"] = d
    try:
        json.dump({"run": {"unit": "u7"}}, open(os.path.join(d, "state.json"), "w"))
        fx = {"facts": lambda cfg, st, now: facts(runs={"u7": {"live": False, "counts": True, "result": "success (0)"}}),
              "account": lambda: (True, ""), "launch": lambda cfg: (0, "", "u8"), "need": lambda text, now: told.append(text)}
        del told[:]
        eq(QS.tick(CFG, True, fx, NOW)["decision"], "stopped", "tick")
        eq(QS.tick(CFG, True, fx, NOW + 600)["decision"], "stopped", "tick again")
        eq(len(told), 1, "tick says it to the Conductor, once")
        eq(printed(["clear", "--why", "fixed"])[0], 0, "clear")
        eq(QS.tick(CFG, False, fx, NOW + 1200)["decision"], "would_launch", "`clear` starts the scan again")
        # the run's own two words, through main: the answer is recorded, the file is picked once, then ended
        st = {"run": {"unit": "u9"}}
        json.dump(st, open(os.path.join(d, "state.json"), "w"))
        with mock.patch.object(QS, "gather", lambda cfg, st_, now, root=None: facts(busy="a mod step")):
            eq(QS.main(["next", "--run", "u9"]), 0, "next")
        eq([a["word"] for a in QS.answers() if a["run"] == "u9"], ["YIELD"], "next records its answer")
    finally:
        os.environ["RM_QUIET_SCAN_DIR"] = os.path.join(TMP, "state")


def t_the_run_names_no_model_and_knows_the_method():
    argv = QS.launch_argv(CFG, "/b.md")
    assert "--model" not in argv, "quiet_scan.py launch_argv must not name --model: %r" % (argv,)
    lower = [str(a).lower() for a in argv]
    for bad in ("sonnet", "opus", "fable", "haiku"):
        assert bad not in lower, "quiet_scan.py launch_argv must not name model %r: %r" % (bad, argv)
    assert "--max-budget-usd" not in argv
    calls = []

    def run(argv, **kw):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "DETACHED rm-x\n  item\n", "")
    with mock.patch.object(QS.subprocess, "run", run):
        eq(QS.launch(CFG)[::2], (0, "rm-x"), "the unit launch read")
    with mock.patch.object(QS.subprocess, "run", lambda argv, **kw: subprocess.CompletedProcess(argv, 3, "DETACHED rm-x\n", "")):
        eq(QS.launch(CFG)[2], None, "a refused launch has no unit")
    eq(calls, [QS.launch_argv(CFG, QS.ROLE)], "the launch sends the model-free argv with the role file as its brief")
    b = QS.brief_text()
    for s in ("roles/code_review.md", "fresh reader", "quiet_scan.py next", "quiet_scan.py end", "mark-clean", "flag",
              "polish.md", "Do not claim", "concrete case"):
        assert s in b, s
    assert "{" + "unit}" not in b
    import re
    assert not re.search(r"\$\d|budget|weighted", b), "no spend in a brief"


def t_work_desktop_door_gets_the_file_list_and_archmagi_yields_to_it():
    import control as C
    import control_settings as CS
    import gemini_lane as GL
    import list_dispatch as LD
    import pipeline_pause as PP

    root, t = repo()
    # door_files_doc returns quiet files in candidates() order (mod C# -> mod XML -> rest), honoring enabled & pauses
    no_pauses = {"review": None, "game_paused": {}, "blind": None}
    with own_state():
        with mock.patch.object(C, "blocked", lambda spec: None), mock.patch.object(PP, "blocks", lambda mod, now: None), \
                mock.patch.object(QS, "_flags", dict), mock.patch.object(QS, "_records", dict), \
                mock.patch.object(QS, "_holds", dict), mock.patch.object(QS, "pause_facts", lambda f: dict(no_pauses)):
            doc = QS.door_files_doc(root=root, cfg=CFG, now=t, limit=2)
        eq(doc["schema"], 1, "door schema")
        eq((doc["enabled"], doc["paused"], doc["quiet_days"], doc["total"]), (True, None, 7, 3), "door counts")
        eq(doc["files"], ["src/RimMandrake/M/edge8.cs", "src/RimMandrake/M/old.cs"], "door order and limit")

        # Disabled scan returns empty list with enabled=False
        doc_off = QS.door_files_doc(root=root, cfg=dict(CFG, enabled=False), now=t, limit=10)
        eq((doc_off["enabled"], doc_off["files"], doc_off["total"]), (False, [], 0), "door disabled")
        assert doc_off["paused"], doc_off

        # Code review pause returns empty list with paused reason
        with mock.patch.object(C, "blocked", lambda spec: None), mock.patch.object(PP, "blocks", lambda mod, now: None), \
                mock.patch.object(QS, "_flags", dict), mock.patch.object(QS, "_records", dict), \
                mock.patch.object(QS, "_holds", dict), \
                mock.patch.object(QS, "pause_facts", lambda f: {"review": "code review paused", "game_paused": {}, "blind": None}):
            doc_rv = QS.door_files_doc(root=root, cfg=CFG, now=t, limit=10)
        eq((doc_rv["enabled"], doc_rv["files"], doc_rv["total"]), (True, [], 0), "door review pause")
        assert "code review" in doc_rv["paused"], doc_rv

        # Game work pause keeps paused mods out of the door list
        with mock.patch.object(C, "blocked", lambda spec: None), mock.patch.object(PP, "blocks", lambda mod, now: None), \
                mock.patch.object(QS, "_flags", dict), mock.patch.object(QS, "_records", dict), \
                mock.patch.object(QS, "_holds", dict), \
                mock.patch.object(QS, "pause_facts", lambda f: {"review": None, "game_paused": {"M": "paused"}, "blind": None}):
            doc_gp = QS.door_files_doc(root=root, cfg=CFG, now=t, limit=10)
        eq(doc_gp["files"], [], "game-paused mod excluded from door list")

        # Control-store off (`pipe off`) and pipeline pause each return empty list with paused reason
        with mock.patch.object(C, "blocked", lambda spec: "OFF by pipe"), mock.patch.object(PP, "blocks", lambda mod, now: None), \
                mock.patch.object(QS, "_flags", dict), mock.patch.object(QS, "_records", dict), \
                mock.patch.object(QS, "_holds", dict), mock.patch.object(QS, "pause_facts", lambda f: dict(no_pauses)):
            doc_pipe = QS.door_files_doc(root=root, cfg=CFG, now=t, limit=10)
        eq((doc_pipe["enabled"], doc_pipe["files"], doc_pipe["total"]), (True, [], 0), "door pipe off")
        assert "OFF by pipe" in (doc_pipe["paused"] or ""), doc_pipe

        with mock.patch.object(C, "blocked", lambda spec: None), mock.patch.object(PP, "blocks", lambda mod, now: "pipeline paused"), \
                mock.patch.object(QS, "_flags", dict), mock.patch.object(QS, "_records", dict), \
                mock.patch.object(QS, "_holds", dict), mock.patch.object(QS, "pause_facts", lambda f: dict(no_pauses)):
            doc_pp = QS.door_files_doc(root=root, cfg=CFG, now=t, limit=10)
        eq((doc_pp["enabled"], doc_pp["files"], doc_pp["total"]), (True, [], 0), "door pipeline pause")
        assert "pipeline paused" in (doc_pp["paused"] or ""), doc_pp

        # Unreadable control store or pause store raises Blind (never returns candidates or empty)
        def _boom(*a, **k):
            raise RuntimeError("store unreadable")
        for label, c_fn, p_fn in (("control store", _boom, lambda mod, now: None),
                                  ("pause store", lambda spec: None, _boom)):
            with mock.patch.object(C, "blocked", c_fn), mock.patch.object(PP, "blocks", p_fn), \
                    mock.patch.object(QS, "_flags", dict), mock.patch.object(QS, "_records", dict), \
                    mock.patch.object(QS, "_holds", dict), mock.patch.object(QS, "pause_facts", lambda f: dict(no_pauses)):
                try:
                    QS.door_files_doc(root=root, cfg=CFG, now=t, limit=10)
                except QS.Blind:
                    pass
                else:
                    raise AssertionError("unreadable %s did not raise Blind" % label)

        # Unreadable pause or git raises Blind (never returns empty)
        with mock.patch.object(C, "blocked", lambda spec: None), mock.patch.object(PP, "blocks", lambda mod, now: None), \
                mock.patch.object(QS, "_flags", dict), mock.patch.object(QS, "_records", dict), \
                mock.patch.object(QS, "_holds", dict), \
                mock.patch.object(QS, "pause_facts", lambda f: {"review": None, "game_paused": {}, "blind": "unreadable pause"}):
            try:
                QS.door_files_doc(root=root, cfg=CFG, now=t, limit=10)
            except QS.Blind:
                pass
            else:
                raise AssertionError("unreadable pause did not raise Blind")
        with mock.patch.object(C, "blocked", lambda spec: None), mock.patch.object(PP, "blocks", lambda mod, now: None), \
                mock.patch.object(QS, "_flags", dict), mock.patch.object(QS, "_records", dict), \
                mock.patch.object(QS, "_holds", dict), mock.patch.object(QS, "pause_facts", lambda f: dict(no_pauses)):
            try:
                QS.door_files_doc(root=tempfile.mkdtemp(dir=TMP), cfg=CFG, now=t, limit=10)
            except QS.Blind:
                pass
            else:
                raise AssertionError("unreadable git did not raise Blind")

    # Archmagi's tick yields to the Work Desktop Gemini worker when ready, and launches nothing locally
    d_wd = QS.decide(CFG, {}, facts(work_desktop="Work Desktop Gemini worker has room"), NOW)
    eq(d_wd["decision"], "work_desktop", "Archmagi yields to Work Desktop")
    eq(d_wd["left"], 4, "left count carried on work_desktop decision")
    # --hand still launches a hand read even when Work Desktop is ready
    d_hand = QS.decide(CFG, {}, facts(work_desktop="Work Desktop Gemini worker has room"), NOW, hand="manual check")
    eq(d_hand["decision"], "launch", "--hand bypasses work_desktop yield")
    # tick with apply=True writes work_desktop and launches nothing; --hand launches once
    launched_wd = []
    with own_state():
        fx_wd = {"facts": lambda cfg, st_, now: facts(work_desktop="Work Desktop Gemini worker has room"),
                 "account": lambda: (True, ""),
                 "launch": lambda cfg: launched_wd.append(1) or (0, "DETACHED u-wd", "u-wd")}
        eq(QS.tick(CFG, True, fx_wd, NOW)["decision"], "work_desktop", "applied tick yields to Work Desktop")
        eq(launched_wd, [], "applied tick launches nothing when Work Desktop has room")
        eq(QS.tick(CFG, True, fx_wd, NOW + 10, hand="manual check")["decision"], "launched", "applied tick --hand launches")
        eq(launched_wd, [1], "applied tick --hand launches once")

    # work_desktop_room reads gemini_lane.desktop_room + gemini_lane.advice
    with mock.patch.object(GL, "desktop_room", lambda r, now=None: {"load": 1.0, "cores": 16, "why": None}), \
            mock.patch.object(GL, "advice", lambda now=None: {"state": "OK", "why": "agy has 80% left"}):
        assert QS.work_desktop_room(root, t), "ready Work Desktop should report room"
    with mock.patch.object(GL, "desktop_room", lambda r, now=None: {"why": "stale"}), \
            mock.patch.object(GL, "advice", lambda now=None: {"state": "OK", "why": "ok"}):
        eq(QS.work_desktop_room(root, t), None, "stale Work Desktop has no room")
    with mock.patch.object(GL, "desktop_room", lambda r, now=None: {"load": 1.0, "cores": 16, "why": None}), \
            mock.patch.object(GL, "advice", lambda now=None: {"state": "LINE", "why": "at leave line"}):
        eq(QS.work_desktop_room(root, t), None, "agy at leave line has no room")

    # gather wires work_desktop_room into facts["work_desktop"]
    import detached_helper as DH
    import scratch_clone as SC
    rdir = tempfile.mkdtemp(dir=TMP)
    json.dump({"at": t, "mods": {}}, open(os.path.join(rdir, "reading.json"), "w"))
    with mock.patch.object(C, "blocked", lambda spec: None), mock.patch.object(PP, "blocks", lambda mod, now: None), \
            mock.patch.object(SC, "pool_admit", lambda dest: None), mock.patch.object(DH, "all_records", list), \
            mock.patch.object(DH, "find_clone", lambda name: None), mock.patch.object(QS, "git", lambda r, *a: ""), \
            mock.patch.object(QS, "gather_files", lambda r, days, now: files_facts()), \
            mock.patch.object(QS, "pause_facts", lambda f: dict(no_pauses)), \
            mock.patch.object(GL, "desktop_room", lambda r, now=None: {"load": 1.0, "cores": 16, "why": None}), \
            mock.patch.object(GL, "advice", lambda now=None: {"state": "OK", "why": "agy has 80% left"}), \
            mock.patch.dict(os.environ, {"RM_MATURATION_DISPATCH_DIR": rdir}):
        fg = QS.gather(CFG, {}, t, root)
    assert fg["work_desktop"] and "Work Desktop" in fg["work_desktop"], fg
    eq(QS.decide(CFG, {}, fg, t)["decision"], "work_desktop", "gather -> decide yields to Work Desktop")

    # When ticket_lane.claude_for_mod_builds_only is True, account_gate refuses a Claude fallback run
    with mock.patch.object(LD, "account_gate", lambda: (True, "ok")), \
            mock.patch.object(CS, "setting", lambda k, **kw: True if k == "ticket_lane.claude_for_mod_builds_only" else False):
        go, why = QS.account_gate()
        assert not go and "claude_for_mod_builds_only" in why, (go, why)


def t_a_scan_run_does_not_wake_the_conductor():
    import detached_helper as DH
    eq([DH.run_wakes({"next_act_owner": "quiet_scan"}), DH.run_wakes({"next_act_owner": "quiet_scan"}, "owed"),
        DH.run_wakes({"next_act_owner": "list_dispatch"}), DH.run_wakes({})], [False, True, True, True], "wakes")
    src = open(os.path.join(HERE, "detached_helper.py"), encoding="utf-8").read()
    import re as _re   # the argument's name moved (owed -> said); the guard on the wake must not
    calls = _re.findall(r"^(?!def ).*\bwake_conductor\(.*$", src, _re.M)
    assert len(calls) == 1 and _re.search(r"wake_skip\(rec, \w+\) or wake_conductor\(", calls[0]), "finish asks wake_skip"
    eq([DH.wake_skip({"next_act_owner": "quiet_scan"}) is None, DH.wake_skip({"next_act_owner": "quiet_scan"}, "owed")],
       [False, None], "wake_skip asks run_wakes")
    argv = QS.launch_argv(CFG, "/b.md")
    eq(argv[argv.index("--next-act-owner") + 1], "quiet_scan", "the launch says whose run it is")


def t_the_run_starts_on_the_machine_that_holds_the_scan_state():
    # `next` and `end` read this machine's state directory; a run the router placed on SteveDesktop read an empty one and
    # yielded with no pick (rm-detached-bench-rimmandrake-restart-quiet-file-scan-3580-1797478699, 2026-12-16)
    argv = QS.launch_argv(CFG, "/b.md")
    assert "--host" in argv, "quiet_scan.py launch_argv must pin the run's machine: %r" % (argv,)
    eq(argv[argv.index("--host") + 1], "local", "the launch pins the run to the tick's own machine")


def t_a_dry_tick_writes_nothing():
    d = tempfile.mkdtemp(dir=TMP)
    os.environ["RM_QUIET_SCAN_DIR"] = os.path.join(d, "s")
    try:
        launched = []
        fx = {"facts": lambda cfg, st, now: facts(), "account": lambda: (True, ""),
              "launch": lambda cfg: launched.append(1) or (0, "DETACHED u", "u")}
        r = QS.tick(CFG, False, fx, NOW)
        eq((r["decision"], launched, os.path.exists(os.path.join(d, "s"))), ("would_launch", [], False), "dry")
        r = QS.tick(CFG, True, fx, NOW)
        eq((r["decision"], launched), ("launched", [1]), "apply")
        st = json.load(open(os.path.join(d, "s", "state.json")))
        eq(st["run"]["unit"], "u", "state")
        assert json.load(open(os.path.join(d, "s", "reading.json")))["at"] == NOW
        fx["facts"] = lambda cfg, st, now: facts()
        fx["launch"] = lambda cfg: (2, "refused: x", None)
        calls = []
        with mock.patch.object(QS, "tick", lambda cfg, apply, **kw: calls.append((apply, kw["hand"])) or r):
            for argv in (["tick"], ["tick", "--apply"], ["tick", "--apply", "--hand", "why"]):
                printed(argv)
        eq(calls, [(False, None), (True, None), (True, "why")], "the command line acts only with --apply")
        st["run"] = None
        json.dump(st, open(os.path.join(d, "s", "state.json"), "w"))
        r = QS.tick(CFG, True, fx, NOW + 5)
        eq(r["decision"], "launch_failed", "a refused launch")
        eq(QS.tick(CFG, False, fx, NOW + 60)["decision"], "system_wait", "is not sent again at once")
    finally:
        os.environ["RM_QUIET_SCAN_DIR"] = os.path.join(TMP, "state")


def t_each_limit_names_its_danger():
    c = QS.load_cfg()
    nums = [k for k, v in c.items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    assert len(nums) >= 4, nums
    for k in nums:
        assert len(c.get("_%s_doc" % k, "")) > 40, k
    eq(c["quiet_days"], 7, "his card: 7 days or more")


def t_the_code_review_and_game_work_pauses_hold_the_scan():
    """His code review pause (2026-11-27, 'Pause until the reset' 2026-11-29) holds the timed pass, and his game work pause
    keeps a file of a mod that does not advance out of the queue. Both read through list_dispatch's own readers; a pause
    that cannot be read is never "off". Case: the scan read and fixed GimmeSomeSlack C# on 2026-11-29 during both pauses,
    until the Conductor stopped rm-quiet-scan.timer by hand (RIMMANDRAKE_CENSUS_WORK_STARTERS_EACH_READS_WHAT_BINDS_IT)."""
    import list_dispatch as LD
    D = lambda st=None, hand=None, **kw: QS.decide(CFG, st or {}, facts(**kw), NOW, (True, ""), hand)
    d = D(review="code review is paused: until the reset")
    eq(d["decision"], "review_paused", "the timed pass under the code review pause")
    eq(D(review="code review is paused", hand="the Conductor's read")["decision"], "launch", "a hand read is a person's")
    w = QS.next_word(CFG, {"run": {"unit": "u"}}, facts(review="code review is paused"), "u", [], NOW)
    eq(w[0], "YIELD", "a live scan run yields at its next file")
    # the game work pause: a file of a mod outside the advancing list is not owed a read while the pause is on
    got = QS.candidates(files_facts(game_paused={"ModA": "game work is paused"}))
    assert not [p for p in got if "/ModA/" in p], "a file of a paused mod was picked: %r" % got
    assert "src/RimUtinni/ModB/Src/b.cs" in got and "src/RimMandrake/Utils/a.py" in got, got
    # gather reads both pauses through list_dispatch's readers
    on = {"on": True, "reason": "one mod at a time", "advancing_mods": ["ModB"]}
    rv = {"on": True, "reason": "until the reset"}

    def gathered(game=on, review=rv):
        def rd(v):
            def f(path=None):
                if isinstance(v, Exception):
                    raise v
                return v
            return f
        with mock.patch.object(LD, "_game_pause_setting", rd(game)), mock.patch.object(LD, "_pause_setting", rd(review)):
            return QS.pause_facts(files_facts())
    f = gathered()
    assert f["review"] and "until the reset" in f["review"], f
    eq(sorted(f["game_paused"]), ["ModA"], "only the mod outside the advancing list")
    f = gathered(game={"on": False, "advancing_mods": []}, review={"on": False})
    eq((f["review"], f["game_paused"]), (None, {}), "both pauses off")
    f = gathered(game=ValueError("bad json"))
    assert f["blind"] and "game work pause" in f["blind"], "an unreadable game pause is blind: %r" % f
    f = gathered(review=ValueError("bad json"))
    assert f["blind"] and "code review pause" in f["blind"], "an unreadable review pause is blind: %r" % f
    # gather wires pause_facts into facts["review"], facts["files"]["game_paused"], and facts["blind"]
    import control as C
    import detached_helper as DH
    import pipeline_pause as PP
    import scratch_clone as SC
    root, t = repo()
    rdir = tempfile.mkdtemp(dir=TMP)
    json.dump({"at": t, "mods": {}}, open(os.path.join(rdir, "reading.json"), "w"))

    def gather_with_pauses(pz):
        with mock.patch.object(C, "blocked", lambda spec: None), mock.patch.object(PP, "blocks", lambda mod, now: None), \
                mock.patch.object(SC, "pool_admit", lambda dest: None), mock.patch.object(DH, "all_records", list), \
                mock.patch.object(DH, "find_clone", lambda name: None), mock.patch.object(QS, "git", lambda r, *a: ""), \
                mock.patch.object(QS, "gather_files", lambda r, days, now: files_facts()), \
                mock.patch.object(QS, "work_desktop_room", lambda r, now: None), \
                mock.patch.object(QS, "pause_facts", lambda f: dict(pz)), \
                mock.patch.dict(os.environ, {"RM_MATURATION_DISPATCH_DIR": rdir}):
            return QS.gather(CFG, {}, t, root)
    fg = gather_with_pauses({"review": "code review is paused: hold", "game_paused": {"ModA": "paused"}, "blind": None})
    eq(fg["review"], "code review is paused: hold", "gather wires review pause")
    eq(fg["files"]["game_paused"], {"ModA": "paused"}, "gather wires game_paused into files")
    assert not [p for p in QS.candidates(fg["files"]) if "/ModA/" in p], fg["files"]
    fg_b = gather_with_pauses({"review": None, "game_paused": {}, "blind": "the code review pause: unreadable"})
    assert fg_b["blind"] and "code review pause" in fg_b["blind"], "gather wires pause blind: %r" % fg_b


def t_gather_hashes_only_files_it_may_pick():
    """A file that changed in the window or is flagged is never picked, so gather reads no bytes of it, and one gather
    reads ends.jsonl once. The candidates are the same as before."""
    root, t = repo()
    p = "src/RimMandrake/M/"
    recs = dict((p + n, {"hash": "0" * 64}) for n in ("old.cs", "new.cs", "edge6.cs", "edge8.cs"))
    hashed, books = [], []
    real_sha, real_rows = QS.sha256, QS._rows

    def sha(path):
        hashed.append(os.path.relpath(path, root))
        return real_sha(path)

    def rows(name):
        books.append(name)
        return real_rows(name)
    with own_state(), mock.patch.object(QS, "sha256", sha), mock.patch.object(QS, "_rows", rows):
        for n in ("new.cs", "edge8.cs"):
            QS._append("ends.jsonl", {"at": t, "run": "u0", "path": p + n, "outcome": "noted", "sha256": "0" * 64})
        f = QS.gather_files(root, 7, t, readers={"flags": lambda: {p + "edge8.cs": {}}, "records": lambda: recs,
                                                 "holds": dict})
    eq(sorted(hashed), [p + "old.cs"], "files hashed: new.cs and edge6.cs changed, edge8.cs is flagged")
    eq(books.count("ends.jsonl"), 1, "reads of ends.jsonl in one gather")
    eq(QS.candidates(f), [p + "old.cs", p + "About/About.xml"], "the candidates")


def main():
    tests = [t_a_file_changed_in_the_last_seven_days_is_never_picked,
             t_mod_content_first,
             t_a_file_that_needs_no_read_is_not_picked,
             t_a_picked_file_ends_clean_flagged_or_with_a_noted_reason,
             t_a_system_death_releases_the_file,
             t_the_job_yields_to_a_live_mod_step,
             t_the_gates_launch_nothing,
             t_a_run_that_ends_no_file_stops_the_scan,
             t_the_run_names_no_model_and_knows_the_method,
             t_work_desktop_door_gets_the_file_list_and_archmagi_yields_to_it,
             t_a_scan_run_does_not_wake_the_conductor,
             t_the_run_starts_on_the_machine_that_holds_the_scan_state,
             t_a_dry_tick_writes_nothing,
             t_each_limit_names_its_danger,
             t_the_code_review_and_game_work_pauses_hold_the_scan,
             t_gather_hashes_only_files_it_may_pick]
    for fn in tests:
        name = fn.__name__[2:]
        try:
            fn()
            print("PASS " + name)
        except Exception as e:  # noqa: BLE001
            FAILS.append(name)
            print("FAIL %s: %s" % (name, e))
            if not isinstance(e, AssertionError):
                traceback.print_exc()
    print("%d/%d" % (len(tests) - len(FAILS), len(tests)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
