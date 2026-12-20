#!/usr/bin/env python3
"""selftest_direct_line.py - the direct line in the rimflow ledger (design/specs/2026-12-05-direct-line/boundary.md).

Owner 2026-12-05: "Known work is done directly; the pipeline is for what must be found out", and at 1:45 PM: "Ceremony-free
closure of items. But only if it works just like your own detached workers and is just a record keeping system." So a
known job is opened in one line and closed in one line, and no lane launches on it while the Conductor holds it.

Each t_ function is one promise of the page, by name. Offline: folds built in memory, and the cli driven as a real
subprocess against a throwaway ledger (RIMFLOW_LEDGER / RIMFLOW_ITEMS). Written before the code; seen failing on the base
(no `direct` verb, no `direct` / `window_claim` fold, filer_owns blind to both).
"""
import json
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLI = os.path.join(HERE, "cli.py")
if HERE not in sys.path:
    sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"

import model as LM  # noqa: E402
import list_shape as LS  # noqa: E402

FAILS, CASES = [], [0]
NOW = 1796500000.0          # 2026-12-05, after every ts below


def chk(cond_fn, what):
    CASES[0] += 1
    try:
        cond = cond_fn()
    except Exception as e:  # noqa: BLE001
        cond, what = False, "%s (raised %s: %s)" % (what, type(e).__name__, str(e)[:300])
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


_TSN = [0]


def ev(seat, event, iid, ts, **kw):
    _TSN[0] += 1
    e = {"seat": seat, "event": event, "id": iid, "ts": ts, "tsn": _TSN[0]}
    e.update(kw)
    return e


def filed(iid, kind="bug", ts="2026-12-05T10:00:00Z"):
    return ev("BENCH", "file", iid, ts, title="a title for %s" % iid, kind=kind, **{"for": "BENCH"})


def fold(evs):
    return LM.replay(list(evs)).items


# ---- the fold -------------------------------------------------------------------------------------------------------
def t_the_fold_carries_the_mark():
    w = fold([filed("D", kind="direct")])
    chk(lambda: bool(w["D"].direct), "a filing of kind direct carries the mark (%r)" % (w["D"].direct,))
    w = fold([filed("B"), ev("BENCH", "note", "B", "2026-12-05T10:01:00Z", text="DIRECT LINE: I work this now")])
    chk(lambda: w["B"].direct and "I work this now" in w["B"].direct[1], "a DIRECT LINE note marks a bug (%r)" % (w["B"].direct,))
    w = fold([filed("B"), ev("BENCH", "note", "B", "2026-12-05T10:01:00Z", text="DIRECT LINE: x"),
              ev("BENCH", "note", "B", "2026-12-05T10:02:00Z", text="DIRECT LINE RELEASED: the lane may take it")])
    chk(lambda: w["B"].direct is None, "a DIRECT LINE RELEASED note lifts the mark (%r)" % (w["B"].direct,))
    w = fold([filed("D", kind="direct"),
              ev("BENCH", "note", "D", "2026-12-05T10:02:00Z", text="DIRECT LINE RELEASED: handed to the lane")])
    chk(lambda: w["D"].direct is None, "a released direct line carries no mark (%r)" % (w["D"].direct,))
    w = fold([filed("B"), ev("BENCH", "note", "B", "2026-12-05T10:01:00Z", text="a note that says DIRECT LINE: later")])
    chk(lambda: w["B"].direct is None, "plant: a note that only contains the words does not mark")


def t_the_fold_carries_the_window_claim():
    w = fold([filed("C"), ev("BENCH", "claim", "C", "2026-12-05T10:01:00Z"), ev("BENCH", "start", "C", "2026-12-05T10:01:05Z")])
    chk(lambda: w["C"].window_claim is True and w["C"].state == "doing",
        "a claim and start by the Conductor window (no role_unit) is a window claim (%r)" % w["C"].window_claim)
    w = fold([filed("C"), ev("CONDUCTOR", "claim", "C", "2026-12-05T10:01:00Z", role_unit="rm-detached-x-1"),
              ev("CONDUCTOR", "start", "C", "2026-12-05T10:01:05Z", role_unit="rm-detached-x-1")])
    chk(lambda: not w["C"].window_claim, "a launched run's claim is no window claim")
    w = fold([filed("C"), ev("BENCH", "claim", "C", "2026-12-05T10:01:00Z", role_unit="rm-detached-bench-y-2")])
    chk(lambda: not w["C"].window_claim, "a BENCH-seat run's claim (role_unit set) is no window claim")
    w = fold([filed("C"), ev("BENCH", "claim", "C", "2026-12-05T10:01:00Z"), ev("BENCH", "start", "C", "2026-12-05T10:01:05Z"),
              ev("BENCH", "reclaim", "C", "2026-12-05T10:05:00Z")])
    chk(lambda: not w["C"].window_claim, "a reclaim ends the window claim")


def t_each_line_carries_mine_or_open():
    """The owner's card 2026-12-05 "I mark each line": mine (no dispatcher starts it) or open (one free worker may);
    mine is the default; one run's start of an open line makes it that run's (taken), once."""
    w = fold([filed("D", kind="direct")])
    chk(lambda: w["D"].direct[2] == "mine", "a direct line with no word is mine (%r)" % (w["D"].direct,))
    w = fold([dict(filed("D", kind="direct"), mark="open")])
    chk(lambda: w["D"].direct[2] == "open" and LS.filer_owns(w["D"]) is None,
        "an open line is the lane's to start (%r)" % (w["D"].direct,))
    for text, want in (("DIRECT LINE: open - any free worker", "open"), ("DIRECT LINE: mine", "mine"),
                       ("DIRECT LINE: Open.", "open"), ("DIRECT LINE: I do this now", "mine"), ("DIRECT LINE:", "mine")):
        w = fold([filed("B"), ev("BENCH", "note", "B", "2026-12-05T10:01:00Z", text=text)])
        chk(lambda w=w, want=want: w["B"].direct[2] == want, "note %r marks %s (%r)" % (text, want, w["B"].direct))
    w = fold([dict(filed("D", kind="direct"), mark="open"),
              ev("BENCH", "claim", "D", "2026-12-05T10:05:00Z", role_unit="rm-detached-bench-d-1")])
    chk(lambda: w["D"].direct[2] == "taken" and w["D"].direct[3] == "rm-detached-bench-d-1" and LS.filer_owns(w["D"]),
        "a run's claim takes an open line: it is that run's to its end (%r)" % (w["D"].direct,))
    w = fold([dict(filed("D", kind="direct"), mark="open"),
              ev("BENCH", "claim", "D", "2026-12-05T10:05:00Z", role_unit="rm-detached-bench-d-1"),
              ev("BENCH", "claim", "D", "2026-12-05T10:09:00Z", role_unit="rm-detached-bench-d-2")])
    chk(lambda: w["D"].direct[3] == "rm-detached-bench-d-1", "a second run's claim does not take it over")
    w = fold([dict(filed("D", kind="direct"), mark="open"), ev("BENCH", "claim", "D", "2026-12-05T10:05:00Z")])
    chk(lambda: w["D"].direct[2] == "open" and LS.filer_owns(w["D"]),
        "the Conductor's own claim of an open line holds it as his (window claim)")
    w = fold([filed("D", kind="direct"), ev("BENCH", "note", "D", "2026-12-05T10:05:00Z", text="DIRECT LINE: open")])
    chk(lambda: w["D"].direct[2] == "open", "one note changes the mark: mine -> open")


# ---- the guard ------------------------------------------------------------------------------------------------------
def t_filer_owns_reads_the_mark_and_the_window_claim():
    w = fold([filed("D", kind="direct"), filed("B"), filed("P"),
              ev("BENCH", "note", "B", "2026-12-05T10:01:00Z", text="DIRECT LINE: mine"),
              filed("C"), ev("BENCH", "claim", "C", "2026-12-05T10:01:00Z"), ev("BENCH", "start", "C", "2026-12-05T10:01:05Z")])
    for iid in ("D", "B", "C"):
        chk(lambda i=iid: bool(LS.filer_owns(w[i])), "filer_owns: item %s is its filer's own" % iid)
    chk(lambda: LS.filer_owns(w["P"]) is None, "control: a plain bug is the lane's")
    chk(lambda: bool(LS.filer_owns({"kind": "direct"})), "filer_owns: a dict of kind direct with no mark key")
    chk(lambda: LS.filer_owns({"kind": "direct", "direct": None}) is None, "filer_owns: a row whose mark was released")
    chk(lambda: bool(LS.filer_owns({"kind": "bug", "direct": "DIRECT LINE: x"})), "filer_owns: a marked row")
    chk(lambda: bool(LS.filer_owns({"kind": "bug", "state": "doing", "window_claim": True})), "filer_owns: a window-claimed row")
    chk(lambda: LS.filer_owns({"kind": "bug", "state": "proposed", "window_claim": True}) is None,
        "filer_owns: a window claim that no longer holds (the item went back to proposed) holds nothing")
    chk(lambda: bool(LS.filer_owns({"kind": "owed"})), "control: an owed act stays its filer's own")
    cfg = {"shape_from": NOW - 86400}
    for iid in ("D", "B", "C"):
        chk(lambda i=iid: not LS.due(LS.facts(w[i]), cfg, NOW)[0],
            "Shape status facts keep held item %s off intake" % iid)
    released = fold([filed("D", kind="direct"),
                     ev("BENCH", "note", "D", "2026-12-05T10:02:00Z", text="DIRECT LINE RELEASED: to the lane")])
    chk(lambda: LS.due(LS.facts(released["D"]), cfg, NOW)[0],
        "Shape status facts keep a released direct line eligible for intake")


def t_the_maturation_tick_starts_nothing_on_a_direct_line():
    import visit_first as VF
    w = fold([filed("D", kind="direct"), filed("P"),
              filed("C"), ev("BENCH", "claim", "C", "2026-12-05T10:01:00Z"), ev("BENCH", "start", "C", "2026-12-05T10:01:05Z")])
    chk(lambda: bool(VF.cannot_start(w["D"], NOW)), "visit_first.cannot_start: a direct line (%r)" % VF.cannot_start(w["D"], NOW))
    chk(lambda: bool(VF.cannot_start(w["C"], NOW)), "visit_first.cannot_start: a window-claimed ticket")
    chk(lambda: VF.cannot_start(w["P"], NOW) is None, "control: a plain bug can start")
    w = fold([dict(filed("O", kind="direct"), mark="open")])
    chk(lambda: bool(VF.cannot_start(w["O"], NOW)), "visit_first.cannot_start: an open line is the list lane's alone")


def t_a_direct_line_joins_no_bundle():
    import work_bundle as WB
    w = fold([filed("D", kind="direct"), filed("P")])
    chk(lambda: WB.is_old(w["D"]) is False, "work_bundle.is_old: a direct line is no old ticket to onboard")
    chk(lambda: WB.is_old(w["P"]) is True, "control: a plain bug with no check is old")


# ---- the cli --------------------------------------------------------------------------------------------------------
def _env(td, seat="BENCH"):
    e = {k: v for k, v in os.environ.items()
         if not k.startswith(("GIT_", "RIMFLOW_")) and k not in (
             "AGENT_SEAT", "RM_ROLE_UNIT", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "RM_FILING_PROGRAM")}
    e.update(RIMFLOW_LEDGER=os.path.join(td, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(td, "items"),
             RIMFLOW_SEAT=seat, RIMFLOW_PROBE="no-reading", RIMFLOW_DRIVER_LOCK="",
             RIMFLOW_SCHEDULE=os.path.join(td, "no_schedule.json"))
    return e


def cli(td, *args, git_cwd=None, remote_read=False):
    env = _env(td)
    env["AGENT_STORAGE_ROOT"] = td
    if git_cwd:
        env["RIMFLOW_GIT_CWD"] = git_cwd
    command = [sys.executable, CLI]
    if remote_read:
        command = [sys.executable, "-c", _CLI_WITH_REMOTE_READ, CLI]
    p = subprocess.run(command + list(args), env=env, cwd=REPO, capture_output=True, text=True,
                       timeout=120)
    return p.returncode, p.stdout, p.stderr


# Keep the test-process SSH guard in force. Supply only the transport and target in the child.
_CLI_WITH_REMOTE_READ = """
import functools, json, os, runpy, shlex, subprocess, sys
sys.argv.pop(0)
sys.path.insert(0, os.path.dirname(sys.argv[0]))
import direct_line

def ssh(argv, **kwargs):
    assert argv[0] == 'ssh'
    print('SSH_ARGS ' + json.dumps(shlex.split(argv[-1])[-2:]))
    return subprocess.CompletedProcess(argv, 0, '{"owed": []}', '')

direct_line.other_machine_owed = functools.partial(direct_line.other_machine_owed, runner=ssh, target='fixture')
runpy.run_path(sys.argv[0], run_name='__main__')
"""


def world(td):
    keep = (LM.EVENTS, LM.ITEMS, LM.CLOSED)
    try:
        LM.EVENTS, LM.ITEMS, LM.CLOSED = (os.path.join(td, "events.jsonl"), os.path.join(td, "items"),
                                          os.path.join(td, "items", "closed"))
        evs = LM.read()
        return evs, LM.replay(evs)
    finally:
        LM.EVENTS, LM.ITEMS, LM.CLOSED = keep


def _git(cwd, *a):
    return subprocess.run(["git"] + list(a), cwd=cwd, capture_output=True, text=True, check=True,
                          env=dict({k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
                                   GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                                   GIT_COMMITTER_EMAIL="t@t")).stdout.strip()


def toy_repo(td):
    """-> (repo, {"text": sha, "code": sha, "quoted": sha, "local": sha}): a docs-only commit and two code commits
    on origin/main, and a docs-only commit that origin/main does not hold."""
    repo = os.path.join(td, "repo")
    os.makedirs(repo)
    _git(repo, "init", "-q")
    _git(repo, "config", "core.quotePath", "true")
    shas = {}
    for name, path, body in (("text", "notes.md", "the plume\n"), ("code", "tool.py", "print(1)\n"),
                             ("quoted", "café.py", "print(2)\n")):
        with open(os.path.join(repo, path), "w") as f:
            f.write(body)
        _git(repo, "add", path)
        _git(repo, "commit", "-q", "-m", "%s commit" % name)
        shas[name] = _git(repo, "rev-parse", "--short=11", "HEAD")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    with open(os.path.join(repo, "notes.md"), "a") as f:
        f.write("more\n")
    _git(repo, "commit", "-q", "-am", "local commit")
    shas["local"] = _git(repo, "rev-parse", "--short=11", "HEAD")
    return repo, shas


def _mark(td, repo, iid, *words):
    before, _ = world(td)
    rc, out, err = cli(td, "direct", "mark", iid, *words, git_cwd=repo)
    after, w = world(td)
    notes = [e for e in after if e["event"] == "note" and e["id"] == iid and e not in before]
    chk(lambda: len(notes) == 1 and notes[0]["text"].startswith("DIRECT LINE:"),
        "direct mark %s appends exactly one DIRECT LINE: note (%r)" % (iid, notes))
    return rc, w


def t_the_cli_opens_and_closes_a_direct_line_in_one_line_each():
    with tempfile.TemporaryDirectory(prefix="direct_line_") as td:
        os.makedirs(os.path.join(td, "items"))
        with open(os.path.join(td, "events.jsonl"), "w") as f:
            f.write(json.dumps(filed("RIMMANDRAKE_FIX_PLAIN_BUG_THE_LANE_OWNS")) + "\n")
        repo, shas = toy_repo(td)
        line = "make the smoke drift with the wind"
        rc, out, err = cli(td, "direct", "open", line, git_cwd=repo)
        chk(lambda: rc == 0, "direct open: exit 0 (rc %s; %s)" % (rc, (err or out).strip()[-300:]))
        evs, w = world(td)
        opened = [e for e in evs if e.get("event") == "file" and e.get("kind") == "direct"]
        chk(lambda: len(opened) == 1 and opened[0]["title"] == line, "direct open: one file event, kind direct, its line the title")
        iid = opened[0]["id"] if opened else "?"
        chk(lambda: iid.startswith("RIMMANDRAKE_") and len(iid) <= LM.NAME_MAX_LEN and iid in out,
            "direct open: the id is minted from the line and printed (%s)" % iid)
        chk(lambda: not any(k.startswith("preflight") for k in (opened[0] if opened else {})),
            "direct open: no preflight ran")
        chk(lambda: not os.listdir(os.path.join(td, "items")), "direct open: no prose file asked or written")
        chk(lambda: w.items[iid].direct[2] == "mine" and bool(LS.filer_owns(w.items[iid])),
            "direct open: the mark is mine by default, and the lane leaves it alone")
        rc2, out2, _ = cli(td, "direct", "open", line, git_cwd=repo)
        evs, w = world(td)
        ids = [e["id"] for e in evs if e.get("event") == "file" and e.get("kind") == "direct"]
        chk(lambda: rc2 == 0 and len(set(ids)) == 2, "direct open of the same line twice: a second id, no refusal (%s)" % ids)

        rc, out, err = cli(td, "direct", "open", "open", "redraw the montral taller", git_cwd=repo)
        evs, w = world(td)
        op = [e["id"] for e in evs if e.get("event") == "file" and e.get("title") == "redraw the montral taller"]
        chk(lambda: rc == 0 and op and w.items[op[0]].direct[2] == "open" and LS.filer_owns(w.items[op[0]]) is None,
            "direct open open: one word marks it open, and the lane may start it (rc %s; %s)" % (rc, (err or out)[-200:]))
        if op:
            rc, w = _mark(td, repo, op[0], "mine", "I take it myself")
            chk(lambda: rc == 0 and w.items[op[0]].direct[2] == "mine" and LS.filer_owns(w.items[op[0]]),
                "direct mark ID mine: one command changes the mark (rc %s)" % rc)
            rc, w = _mark(td, repo, op[0], "open")
            chk(lambda: rc == 0 and w.items[op[0]].direct[2] == "open", "direct mark ID open: and back (rc %s)" % rc)

        rc, out, err = cli(td, "direct", "close", iid, "the plume drifts east in the screenshot at 14:02", git_cwd=repo)
        evs, w = world(td)
        chk(lambda: rc == 0 and w.items[iid].state == "done",
            "direct close with one line of evidence: done (rc %s, %s; %s)" % (rc, w.items[iid].state, (err or out).strip()[-300:]))
        cl = [e for e in evs if e.get("event") == "close" and e.get("id") == iid]
        chk(lambda: cl and "14:02" in cl[0].get("noCode", ""), "direct close: the evidence line is the close's noCode")

        rc, out, err = cli(td, "direct", "close", ids[1], shas["text"], git_cwd=repo)
        evs, w = world(td)
        chk(lambda: rc == 0 and w.items[ids[1]].state == "done",
            "direct close with a sha that changes no code: done, no read asked (rc %s; %s)" % (rc, (err or out).strip()[-300:]))
        cl = [e for e in evs if e.get("event") == "close" and e.get("id") == ids[1]]
        chk(lambda: cl and cl[0]["sha"] == shas["text"] and not cl[0].get("noCode"), "direct close: the sha is the close's sha")

        if op:
            rc, out, err = cli(td, "direct", "close", op[0], shas["code"], git_cwd=repo)
            evs, w = world(td)
            chk(lambda: rc == 3 and w.items[op[0]].state != "done" and "READ OWED" in out
                and "fresh_reader.py read --fix %s tool.py" % shas["code"] in out,
                "direct close with a sha that changes unread code: the line stays open and the one read command is "
                "printed (the owner's card 'Code yes, the rest no') (rc %s; %s)" % (rc, (err or out).strip()[-300:]))
            rc, out, err = cli(td, "direct", "close", op[0], shas["local"], git_cwd=repo)
            evs, w = world(td)
            chk(lambda: rc == 2 and w.items[op[0]].state != "done" and "not on origin/main" in out,
                "direct close with a local sha: the line stays open, publish first (rc %s; %s)" % (rc, (err or out)[-200:]))

        if op:
            from fresh_read_beside import write_record

            full = _git(repo, "rev-parse", shas["code"])
            store = Path(td, "scratch", "rimmandrake", "fresh_reads")
            record = store / full / "fixture.json"
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_text("{", encoding="utf-8")
            rc, out, err = cli(td, "direct", "close", op[0], shas["code"], git_cwd=repo)
            _, w = world(td)
            chk(lambda: rc == 2 and w.items[op[0]].state != "done"
                and "COULD NOT LOOK" in out and "invalid fresh-read record" in out,
                "direct close with an unreadable read record keeps the line open (rc %s; %s)" % (rc, err or out))
            write_record(record, {"commit": full, "decisions": {"tool.py": {"decision": "PASS"}}})
            rc, out, err = cli(td, "direct", "close", op[0], shas["code"], git_cwd=repo)
            _, w = world(td)
            chk(lambda: rc == 0 and w.items[op[0]].state == "done",
                "direct close with a sealed read of tool.py: done (rc %s; %s)" % (rc, err or out))

        rc, _, _ = cli(td, "direct", "open", "fix the café tool", git_cwd=repo)
        evs, _ = world(td)
        quoted = [e["id"] for e in evs if e.get("event") == "file" and e.get("title") == "fix the café tool"]
        chk(lambda: rc == 0 and len(quoted) == 1, "direct open: the café tool line is filed")
        if quoted:
            rc, out, err = cli(td, "direct", "close", quoted[0], shas["quoted"], git_cwd=repo)
            _, w = world(td)
            command = next((line.strip() for line in out.splitlines() if "fresh_reader.py read --fix" in line), "")
            chk(lambda: rc == 3 and w.items[quoted[0]].state != "done"
                and shlex.split(command)[-2:] == [shas["quoted"], "café.py"],
                "a commit changing only café.py owes a read of that exact path (rc %s; %s)" % (rc, err or out))

            rc, out, err = cli(td, "direct", "close", quoted[0], shas["quoted"], git_cwd=repo, remote_read=True)
            _, w = world(td)
            expected = [_git(repo, "rev-parse", shas["quoted"]), "café.py"]
            chk(lambda: "SSH_ARGS " + json.dumps(expected) in out.splitlines()
                and rc == 0 and w.items[quoted[0]].state == "done",
                "direct close asks for the commit and path and accepts a remote-only read (rc %s; %s)" % (rc, err or out))

        plain = "RIMMANDRAKE_FIX_PLAIN_BUG_THE_LANE_OWNS"
        rc, w = _mark(td, repo, plain, "I fix this in my window now")
        chk(lambda: rc == 0 and w.items[plain].direct and w.items[plain].direct[2] == "mine",
            "direct mark: one note marks a filed bug, mine when no word is given (rc %s)" % rc)
        rc, out, err = cli(td, "direct", "release", plain, "handed back to the lane", git_cwd=repo)
        evs, w = world(td)
        chk(lambda: rc == 0 and w.items[plain].direct is None, "direct release: the mark is lifted (rc %s)" % rc)
        rc, out, err = cli(td, "direct", "close", plain, "fixed in the window", git_cwd=repo)
        chk(lambda: "ordinary close" in (out + err), "direct close on an unmarked ticket hands it to the ordinary close")


def t_the_read_ask_reads_only_code_and_never_reads_could_not_look_as_clear():
    import direct_line as DL
    with tempfile.TemporaryDirectory(prefix="direct_read_") as td:
        repo, shas = toy_repo(td)
        full, owed = DL.read_owed(repo, shas["text"], to_read=lambda *a: 1 / 0)
        chk(lambda: owed == [], "a docs-only commit owes no read, and the read records are not even asked")
        full, owed = DL.read_owed(repo, shas["code"], to_read=lambda r, f, p: [])
        chk(lambda: owed == [], "a code commit whose files are read, FLAGGED or judged owes nothing")
        full, owed = DL.read_owed(repo, shas["code"], to_read=lambda r, f, p: list(p))
        chk(lambda: owed == ["tool.py"], "a code commit with an unread file owes that file (%s)" % owed)
        try:
            DL.read_owed(repo, shas["code"], to_read=lambda *a: 1 / 0)
            got = "no raise"
        except DL.CouldNotLook as e:
            got = str(e)
        chk(lambda: "ZeroDivisionError" in got, "read records that cannot be read: could not look, never clear (%s)" % got)
        chk(lambda: DL.code_paths(["a.py", "Defs/x.xml", "Textures/a.png", "b.cs", "c.md"]) == ["a.py", "b.cs"],
            "code is .py/.cs/...; a def, a texture and a page are data, art and text")
        # a deleted file has no bytes to read: fresh_reader.py reads --diff-filter=ACMRT, and a close that asked for a deleted
        # test file could never be satisfied (RIMMANDRAKE_REMOVE_IGNITION_RETIRED_CLASS_SAVE_MAPPING_REBUILD_SAVES, 2026-12-11)
        _git(repo, "update-ref", "refs/remotes/origin/main", shas["quoted"])
        _git(repo, "checkout", "-q", shas["quoted"])
        _git(repo, "rm", "-q", "tool.py")
        _git(repo, "commit", "-q", "-m", "delete tool.py")
        gone = _git(repo, "rev-parse", "--short=11", "HEAD")
        _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        full, owed = DL.read_owed(repo, gone, to_read=lambda r, f, p: list(p))
        chk(lambda: owed == [], "a commit that only deletes a code file owes no read of it (%s)" % owed)


def t_a_later_read_of_the_current_content_clears_an_earlier_commit_and_the_other_machines_read_counts():
    """Danger: `direct close <line> <sha>` demanded fresh reads for 27 files of c4e05c5be3 (2026-12-20) although every one
    of them had been read, by blob, on the other machine (the record store is per machine) and a later commit had
    rewritten most of them. A file whose CURRENT content has a sealed read, or that the other machine's store holds a read
    of, owes nothing; the other machine's answer is asked only when something is still owed, and an answer that cannot be
    read leaves the file owed with a note (could not look is never clear)."""
    import direct_line as DL
    from fresh_read_beside import write_record, index_read_blobs
    from pathlib import Path
    with tempfile.TemporaryDirectory(prefix="direct_later_") as td:
        repo, shas = toy_repo(td)
        os.environ["AGENT_STORAGE_ROOT"] = td
        _git(repo, "checkout", "-q", shas["quoted"])
        with open(os.path.join(repo, "tool.py"), "w") as f:
            f.write("print(3)\n")
        _git(repo, "commit", "-q", "-am", "edit tool again")
        later = _git(repo, "rev-parse", "HEAD")
        _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        full, owed = DL.read_owed(repo, shas["code"])
        chk(lambda: owed == ["tool.py"], "no read of any content of tool.py: the earlier commit owes it (%s)" % owed)
        store = Path(td, "scratch", "rimmandrake", "fresh_reads")
        write_record(store / later / "fixture.json", {"commit": later, "decisions": {"tool.py": {"decision": "PASS"}}})
        index_read_blobs(Path(repo), store, later)
        full, owed = DL.read_owed(repo, shas["code"])
        chk(lambda: owed == [], "a sealed read of tool.py's current content clears the earlier commit that changed it (%s)"
            % owed)
        full, owed = DL.read_owed(repo, shas["quoted"])
        chk(lambda: owed == ["café.py"], "a file nobody read stays owed (%s)" % owed)

        def asked(reply):
            seen = []

            def runner(argv, **kw):
                seen.append(argv)
                return subprocess.CompletedProcess(argv, reply[0], reply[1], reply[2])
            return runner, seen
        # the other machine holds the read of café.py: nothing is owed; its command carries the sha and the path
        runner, seen = asked((0, 'noise\n{"owed": []}\n', ""))
        notes = []
        full, owed = DL.read_owed(repo, shas["quoted"], other=lambda f, p: DL.other_machine_owed(f, p, runner=runner,
                                                                                               target="mandrake@other"),
                                  notes=notes)
        chk(lambda: owed == [] and seen and seen[0][:2] == ["ssh", "-o"] and "mandrake@other" in seen[0]
            and "café.py" in seen[0][-1] and shas["quoted"] in seen[0][-1], "the other machine's read clears it (%s; %s)"
            % (owed, seen))
        chk(lambda: notes and "other machine" in notes[0], "the note says the other machine's store decided (%s)" % notes)
        runner, seen = asked((0, '{"owed": ["café.py"]}\n', ""))
        full, owed = DL.read_owed(repo, shas["quoted"], other=lambda f, p: DL.other_machine_owed(f, p, runner=runner,
                                                                                               target="mandrake@other"))
        chk(lambda: owed == ["café.py"], "the other machine lacks the read too: still owed (%s)" % owed)
        for bad in ((255, "", "ssh: connect timed out"), (0, "not json", ""), (1, "", "no such file")):
            runner, seen = asked(bad)
            notes = []
            full, owed = DL.read_owed(repo, shas["quoted"], other=lambda f, p: DL.other_machine_owed(f, p, runner=runner,
                                                                                                   target="m@o"), notes=notes)
            chk(lambda: owed == ["café.py"] and notes and "could not look" in notes[0].lower(),
                "an answer that cannot be read (%s) leaves it owed and says could not look (%s; %s)" % (bad[0], owed, notes))
        full, owed = DL.read_owed(repo, shas["text"], other=lambda *a: 1 / 0)
        chk(lambda: owed == [], "nothing owed: the other machine is not asked")


def t_a_dry_run_writes_nothing():
    """--dry-run belongs to `direct triage` alone. Measured 2026-12-14: `direct open open "<line>" --dry-run` wrote a real
    file event and minted the id, so the real open that followed made a second line (`..._2`)."""
    with tempfile.TemporaryDirectory(prefix="direct_dry_") as td:
        os.makedirs(os.path.join(td, "items"))
        with open(os.path.join(td, "events.jsonl"), "w") as f:
            f.write(json.dumps(filed("RIMMANDRAKE_FIX_PLAIN_BUG_THE_LANE_OWNS", kind="direct")) + "\n")
        before = len(world(td)[0])
        for args in (("direct", "open", "open", "show him the round-two sheet", "--dry-run"),
                     ("direct", "mark", "RIMMANDRAKE_FIX_PLAIN_BUG_THE_LANE_OWNS", "open", "--dry-run"),
                     ("direct", "release", "RIMMANDRAKE_FIX_PLAIN_BUG_THE_LANE_OWNS", "--dry-run"),
                     ("direct", "close", "RIMMANDRAKE_FIX_PLAIN_BUG_THE_LANE_OWNS", "done by hand", "--dry-run")):
            rc, out, err = cli(td, *args)
            n = len(world(td)[0])
            chk(lambda: n == before, "%s --dry-run writes no event (%d -> %d)" % (" ".join(args[:2]), before, n))
            chk(lambda: rc != 0 and "dry-run" in (out + err),
                "%s --dry-run refuses by name (rc %s; %s)" % (" ".join(args[:2]), rc, (err or out).strip()[-200:]))


def main():
    tests = (
        t_the_fold_carries_the_mark,
        t_the_fold_carries_the_window_claim,
        t_each_line_carries_mine_or_open,
        t_filer_owns_reads_the_mark_and_the_window_claim,
        t_the_maturation_tick_starts_nothing_on_a_direct_line,
        t_a_direct_line_joins_no_bundle,
        t_the_cli_opens_and_closes_a_direct_line_in_one_line_each,
        t_the_read_ask_reads_only_code_and_never_reads_could_not_look_as_clear,
        t_a_later_read_of_the_current_content_clears_an_earlier_commit_and_the_other_machines_read_counts,
        t_a_dry_run_writes_nothing,
    )   # named in main(), so boundary_check.py ties each promise of the page to its test
    for t in tests:
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a promise whose test cannot run is a FAIL, never a crash
            chk(lambda: False, "%s could not run (%s: %s)" % (t.__name__, type(e).__name__, str(e)[:300]))
    print("selftest_direct_line: %s (%d fail of %d checks)" % ("PASS" if not FAILS else "FAIL", len(FAILS), CASES[0]))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
