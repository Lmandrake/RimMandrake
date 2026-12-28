#!/usr/bin/env python3
"""Selftest of run_alive.py (RIMMANDRAKE_TIE_LIFE_SIGN_TO_PROCESS_484_HAND_NOTES). Each promise of
design/specs/2026-11-23-run-alive/boundary.md has a test of its name (t_, and underscores for dashes). Offline: a temp state, a
temp clone, a fake systemd and /proc.

    python3 src/RimMandrake/Utils/run_selftests.py --only src/RimMandrake/rimflow/selftest_run_alive.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
TMP = tempfile.mkdtemp(prefix="selftest_run_alive_")
STATE = os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(TMP, "handoffs.jsonl")
os.environ.pop("RM_HANDOFF_WRITERS", None)
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402
import run_alive as RA  # noqa: E402

RESULTS = []
NOW = time.time()
PROJ = os.path.join(TMP, "projects")


def check(what, ok, detail=""):
    RESULTS.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", what, "" if ok else "  -- %s" % str(detail)[:400]))


def git(clone, *a):
    r = subprocess.run(["git", "-C", clone, "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(a),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


def new_clone(name):
    """A git tree whose src is this repo's; origin/main stands at its commit."""
    c = os.path.join(TMP, name)
    os.makedirs(os.path.join(c, "design"))
    os.symlink(os.path.join(REPO, "src"), os.path.join(c, "src"))
    git(TMP, "init", "-q", "-b", "main", c)
    git(c, "commit", "-q", "--allow-empty", "-m", "base")
    git(c, "update-ref", "refs/remotes/origin/main", "HEAD")
    return c


N = [0]


def new_rec(clone, at=None):
    N[0] += 1
    rec = {"unit": "rm-detached-t-%d" % N[0], "seat": "BENCH", "item": "ITEM_%d" % N[0], "clone": clone, "model": "opus",
           "at": at or NOW - 20000, "state": STATE, "status": "running", "env": {},
           "out": os.path.join(TMP, "o%d" % N[0]), "err": os.path.join(TMP, "e%d" % N[0])}
    DH.write_record(rec)
    return rec


def say(clone, text="reading the log", age=30, name="11111111-aaaa", first="2026-11-23T01:00:00Z", raw=None):
    """The clone's transcript, its last growth `age` seconds ago."""
    d = DH.project_dir(clone, PROJ)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name + ".jsonl")
    rows = [{"type": "user", "timestamp": first, "message": {"content": "go"}}]
    if text:
        rows.append({"type": "assistant", "timestamp": first, "message": {"content": [{"type": "text", "text": text}]}})
    rows.append({"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}})
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(raw if raw is not None else "".join(json.dumps(r) + "\n" for r in rows))
    os.utime(p, (NOW - age, NOW - age))
    return p


class Systemd:
    """A fake systemctl; git runs for real. procs: the pids a run's scope holds."""
    def __init__(self, state="active", procs=("claude",), blind=None, git_blind=False):
        self.state, self.procs, self.blind, self.git_blind, self.calls = state, procs, blind, git_blind, []
        self.proc_calls = []

    def __call__(self, argv, **kw):
        self.calls.append(argv)
        if argv[0] != "systemctl":
            if self.git_blind and argv[0] == "git":
                return subprocess.CompletedProcess(argv, 128, "", "fatal: no git here")
            return subprocess.run(argv, **kw)
        if "ActiveState" in argv:
            if self.blind == "unit":
                return subprocess.CompletedProcess(argv, 1, "", "Failed to connect to bus")
            return subprocess.CompletedProcess(argv, 0, self.state + "\n", "")
        if "ControlGroup" in argv:
            if self.blind == "process":
                return subprocess.CompletedProcess(argv, 1, "", "Failed to connect to bus")
            return subprocess.CompletedProcess(argv, 0, "/scope\n" if argv[-1].endswith(".scope") else "", "")
        return subprocess.CompletedProcess(argv, 1, "", "")


TABLE = {"claude": {"argv": ["/home/x/.local/bin/claude", "-p"], "ppid": 1},
         "shell": {"argv": ["/bin/bash", "-c", "source /home/x/.claude/shell-snapshots/s.sh && ./game loading"], "ppid": 0},
         "mcp": {"argv": ["node", "server.js"], "ppid": 0},
         "zombie": {"argv": [], "ppid": 1},
         "orphan": {"argv": ["/bin/bash", "-c", "source /home/x/.claude/shell-snapshots/s.sh && nohup x"], "ppid": 1}}


def look(rec, sd=None, now=NOW, **k):
    """RA.look with the fake /proc of `sd`."""
    sd = sd or Systemd()
    ids = {n: i for i, n in enumerate(sd.procs, 100)}
    table = {i: dict(TABLE[n], ppid=ids.get("claude", 1) if n in ("shell", "mcp") else TABLE[n]["ppid"])
             for n, i in ids.items()}
    keep = RA.cgroup_pids, RA.read_proc
    if sd.blind != "process":
        def cgroup_pids(unit, *args, **kwargs):
            sd.proc_calls.append(("cgroup_pids", unit))
            return list(table) if unit.endswith(".scope") else []

        def read_proc(pid, **kwargs):
            sd.proc_calls.append(("read_proc", pid))
            return table[pid]

        RA.cgroup_pids, RA.read_proc = cgroup_pids, read_proc
    try:
        return RA.look(rec, now, None, sd, PROJ, **k)
    finally:
        RA.cgroup_pids, RA.read_proc = keep


def t_a_live_run_reads_alive():
    c = new_clone("live")
    say(c)
    rec = new_rec(c)
    got = look(rec)
    check("a live run reads alive, and the beat is on its record", got["act"] == "alive" and got["beat_at"] == NOW and
          "alive" in got["why"], got)
    got = look(rec, now=NOW + 300)
    check("5 min later no new line is due: wait, the last beat kept", got["act"] == "wait" and got["beat_at"] == NOW, got)
    say(c, age=-1300)
    got = look(rec, now=NOW + 1300)
    check("the next beat reads alive again", got["act"] == "alive" and got["beat_at"] == NOW + 1300, got)


def t_a_long_wait_is_not_hung():
    c = new_clone("wait")
    say(c, age=9000)
    got = look(new_rec(c), Systemd(procs=("claude", "shell")))
    check("silent 9000 s, its command runs: alive", got["act"] == "alive" and "long wait" in got["why"], got)
    c = new_clone("sub")
    p = say(c, age=9000)
    os.makedirs(p[:-6] + "/subagents")
    with open(p[:-6] + "/subagents/agent-1.jsonl", "w") as fh:
        fh.write("{}\n")
    os.utime(p[:-6] + "/subagents/agent-1.jsonl", (NOW - 20, NOW - 20))
    got = look(new_rec(c))
    check("a subagent's transcript that grows is a sign of life", got["act"] == "alive", got)
    fs, proc = os.path.join(TMP, "cg_fs"), os.path.join(TMP, "proc_fs")
    os.makedirs(os.path.join(fs, "scope", "leaf"), exist_ok=True)
    with open(os.path.join(fs, "scope", "cgroup.procs"), "w", encoding="ascii") as fh:
        fh.write("100\n")
    with open(os.path.join(fs, "scope", "leaf", "cgroup.procs"), "w", encoding="ascii") as fh:
        fh.write("101\n102\n")
    os.makedirs(os.path.join(proc, "100"), exist_ok=True)
    with open(os.path.join(proc, "100", "cmdline"), "wb") as fh:
        fh.write(b"/usr/local/bin/claude\0-p\0")
    with open(os.path.join(proc, "100", "stat"), "w", encoding="utf-8") as fh:
        fh.write("100 (claude (main)) S 1 100 100 0 -1 0 0 0 0 0 0 0 0 0 20 0 1 0 99\n")
    os.makedirs(os.path.join(proc, "101"), exist_ok=True)
    with open(os.path.join(proc, "101", "cmdline"), "wb") as fh:
        fh.write(b"/bin/bash\0-c\0source /tmp/.claude/shell-snapshots/s.sh && sleep 5\0")
    with open(os.path.join(proc, "101", "stat"), "w", encoding="utf-8") as fh:
        fh.write("101 (bash) S 100 100 100 0 -1 0 0 0 0 0 0 0 0 0 20 0 1 0 105\n")
    pids = RA.cgroup_pids("u.scope", Systemd(), fs=fs)
    pf = RA.process_facts({pid: RA.read_proc(pid, proc=proc) for pid in pids})
    check("real cgroup_pids + read_proc walk nested cgroups, parse parenthesised comm, and treat an ended pid as ENDED",
          pids == [100, 101, 102] and RA.read_proc(102, proc=proc) == RA.ENDED and pf == (True, True), (pids, pf))


def t_a_dead_run_reads_gone():
    c = new_clone("dead")
    say(c)
    for name, sd in (("the unit is gone", Systemd(state="inactive")), ("the unit is not found", Systemd(state="not-found")),
                     ("the unit is up and claude is gone", Systemd(procs=())),
                     ("claude is a zombie", Systemd(procs=("zombie",)))):
        got = look(new_rec(c), sd)
        check("%s: reads gone" % name, got["act"] == "lapse" and "gone" in got["why"] and "hung" not in got["why"], got)
    got = look(new_rec(c, at=NOW - 40), Systemd(procs=()))
    check("a run 40 s old with no claude yet is blind, not gone", got["act"] == "blind", got)


def t_a_hung_run_reads_hung():
    c = new_clone("hung")
    say(c, age=9000)
    for name, procs in (("nothing running", ("claude",)), ("only an MCP server", ("claude", "mcp")),
                        ("only a detached orphan", ("claude", "orphan"))):
        got = look(new_rec(c), Systemd(procs=procs))
        check("silent 9000 s, %s: reads hung" % name, got["act"] == "lapse" and "hung" in got["why"], got)


def t_a_blind_beat_changes_nothing():
    c = new_clone("blind")
    p = say(c)
    rec = new_rec(c)
    first = look(rec)
    later = NOW + 5000
    for fact in ("unit", "process"):
        got = look(rec, Systemd(blind=fact), now=later)
        check("%s unreadable: blind, named, the line and the beat kept" % fact, got["act"] == "blind" and
              fact in got["blind"] and "could not look" in got["why"] and
              got["line"] == first["line"] and got["beat_at"] == first["beat_at"], got)
    os.remove(p)
    got = look(rec, now=later)
    check("no transcript: blind", got["act"] == "blind" and "transcript" in got["blind"], got)

    def broken(pid, **kw):
        raise RA.CouldNotLook("process 7: permission denied")
    keep = RA.read_proc, RA.cgroup_pids
    RA.read_proc, RA.cgroup_pids = broken, lambda *a, **kw: [7]
    try:
        say(c)
        got = RA.look(rec, later, None, Systemd(), PROJ)
    finally:
        RA.read_proc, RA.cgroup_pids = keep
    check("a process that cannot be read: blind", got["act"] == "blind" and "permission denied" in got["why"], got)
    for label, fn in (("missing cgroup root", lambda: RA.cgroup_pids("u.scope", Systemd(), fs=os.path.join(TMP, "no_cg"))),
                      ("missing /proc root", lambda: RA.read_proc(100, proc=os.path.join(TMP, "no_proc")))):
        try:
            res = fn()
            blind_ok = False
        except RA.CouldNotLook:
            res, blind_ok = None, True
        check("%s raises CouldNotLook (never empty or ENDED)" % label, blind_ok, res)
    bad_cg = os.path.join(TMP, "bad_cg")
    os.makedirs(os.path.join(bad_cg, "scope"), exist_ok=True)
    with open(os.path.join(bad_cg, "scope", "cgroup.procs"), "w", encoding="ascii") as fh:
        fh.write("not-a-pid\n")
    try:
        RA.cgroup_pids("u.scope", Systemd(), fs=bad_cg)
        bad_cg_ok = False
    except RA.CouldNotLook:
        bad_cg_ok = True
    check("malformed cgroup.procs raises CouldNotLook", bad_cg_ok)


def t_a_run_on_another_host_is_not_gone():
    # The test reads as Archmagi wherever it runs: on SteveDesktop the real hostname made its own runs local (red there).
    import socket
    real = socket.gethostname
    socket.gethostname = lambda: "Archmagi"
    try:
        _a_run_on_another_host_is_not_gone()
    finally:
        socket.gethostname = real


def _a_run_on_another_host_is_not_gone():
    # measured 2026-11-24 9:30 PM PST: Archmagi's beat read 8 live SteveDesktop runs as "gone: its unit is not running",
    # because their units live in SteveDesktop's systemd and this machine's systemctl answers inactive for them.
    c = new_clone("remote")
    say(c)
    rec = new_rec(c)
    first = look(rec)
    rec = dict(rec, host="SteveDesktop")
    for name, sd in (("its unit reads inactive here", Systemd(state="inactive")),
                     ("its unit is not found here", Systemd(state="not-found")),
                     ("no claude here", Systemd(procs=()))):
        got = look(rec, sd, now=NOW + 5000)
        check("a SteveDesktop run, %s: blind, names its host and where to read it, nothing lapsed" % name,
              got["act"] == "blind" and "gone" not in got["why"] and "Guardian" in got["why"] and
              "detached_helper.py status" in got["why"] and
              got["line"] == first["line"], got)
        check("a SteveDesktop run, %s: no local systemd or process probe" % name,
              not sd.calls and not sd.proc_calls, (sd.calls, sd.proc_calls))
    got = look(dict(rec, host="Archmagi"), Systemd(state="inactive"), now=NOW + 5000)
    check("a run on this machine (host Archmagi) whose unit is gone still reads gone", got["act"] == "lapse" and
          "gone" in got["why"], got)
    import socket
    keep = socket.gethostname
    socket.gethostname = lambda: "SteveDesktop"
    try:        # the same record read by SteveDesktop's own beat is its own run
        got = look(rec, Systemd(state="inactive"), now=NOW + 5000)
    finally:
        socket.gethostname = keep
    check("on SteveDesktop itself its own run whose unit is gone reads gone", got["act"] == "lapse" and
          "gone" in got["why"], got)


def t_the_alive_line_is_the_runs_own():
    c = new_clone("line")
    rec = new_rec(c)
    say(c, "I used $21.6 of the $30 budget. Reading the log.\nNow the lock.")
    with open(os.path.join(c, "design", "x"), "w") as fh:
        fh.write("x")
    git(c, "add", "design/x")
    git(c, "commit", "-q", "-m", "%s: fix the lock" % rec["item"])
    git(c, "commit", "-q", "--allow-empty", "-m", "ledger: %s claim" % rec["item"])
    git(c, "commit", "-q", "--allow-empty", "-m", "another item's work")
    ln = look(rec)["line"]
    check("the last message, less its spend sentence, and the item's commit", ln.startswith("ALIVE:") and
          "Reading the log." in ln and "$" not in ln and "budget" not in ln and "fix the lock" in ln and
          "another item" not in ln and "claim" not in ln and "\n" not in ln, ln)
    check("only spend words: said", "held only words" in RA.line("u", "I spent $4.", [], NOW))
    check("a commit subject that states spend keeps its sha only", "abc1234" in RA.line("u", "x", ["abc1234 cap at $40"], NOW)
          and "$" not in RA.line("u", "x", ["abc1234 cap at $40"], NOW))
    check("no commits (looked) and commits unread differ", "none (looked)" in RA.line("u", "x", [], NOW) and
          "its commits: could not look" in RA.line("u", "x", None, NOW))
    check("empty message (looked) and message unread differ",
          "no message yet (looked)" in RA.line("u", "", [], NOW) and
          "could not look" not in RA.line("u", "", [], NOW) and
          "its last message: could not look" in RA.line("u", None, [], NOW) and
          "no message yet (looked)" not in RA.line("u", None, [], NOW))
    c_empty = new_clone("empty_msg")
    say(c_empty, "", name="66666666-ffff")
    el = RA.run_line(new_rec(c_empty), NOW, projects=PROJ)
    c_notx = new_clone("no_tx")
    nl = RA.run_line(new_rec(c_notx), NOW, projects=PROJ)
    check("run_line distinguishes an empty transcript from an unreadable one",
          "no message yet (looked)" in el and "could not look" not in el and
          "its last message: could not look" in nl and "no message yet (looked)" not in nl, (el, nl))
    big = say(c, name="22222222-bbbb", raw=json.dumps({"type": "assistant", "message": {"content": [
        {"type": "text", "text": "the early words"}]}}) + "\n" + json.dumps({"type": "user", "pad": "x" * (RA.TAIL + 10)}) + "\n")
    check("a message older than the last MB is found", RA.last_message(big) == "the early words")
    check("a transcript with no message reads empty, not unreadable", RA.last_message(say(c, "", name="33333333-cccc")) == "")
    try:
        RA.last_message(os.path.join(TMP, "gone.jsonl"))
        ok = False
    except RA.CouldNotLook:
        ok = True
    check("an unreadable transcript could not be looked at", ok)
    c2 = new_clone("two")
    own = say(c2, "mine", age=50, name="44444444-dddd", first="2026-11-23T01:00:00Z")
    nested = say(c2, "a nested helper's", age=5, name="55555555-eeee", first="2026-11-23T02:00:00Z")
    rec2 = new_rec(c2)
    check("the first transcript begun is the run's; a nested claude's is not", RA.transcript(rec2, PROJ) == own)
    check("a resumed run's transcript is the session it resumes", RA.transcript(dict(
        rec2, resume_session="55555555-eeee"), PROJ) == nested)


def t_one_file_beside_the_record():
    c = new_clone("file")
    say(c)
    rec = new_rec(c)
    before = sorted(r["unit"] for r in DH.all_records())
    got = look(rec)
    with open(RA.alive_path(rec["unit"]), encoding="utf-8") as fh:
        check("the look is on file beside the record", json.load(fh) == got)
    check("no reader of run records takes it for one", sorted(r["unit"] for r in DH.all_records()) == before and
          not {"unit", "status", "item"} & set(got), got.keys())
    unread = []
    list(DH.all_records(unreadable=unread.append))
    check("no reader of run records reports it unreadable (list_dispatch counted no spare room: 123 such files)",
          not unread, unread)
    import stop_resume as SR
    check("stop_resume reads the same runs", not [r for r in SR.recent_records(None, NOW) if not r.get("unit")])
    check("no half-written file is left", not [n for n in os.listdir(DH.runs_dir()) if n.endswith(".tmp")])
    n = len(os.listdir(DH.runs_dir()))
    look(new_rec(c), dry=True)
    check("--dry writes nothing but the record the test made", len(os.listdir(DH.runs_dir())) == n + 1)


def t_the_status_shows_it():
    c = new_clone("status")
    say(c, "counting doors")
    rec = new_rec(c)
    check("no look on file: said", RA.status_text(rec["unit"]) == "sign of life: no look on file")
    look(rec)
    text = DH.status(runner=Systemd())
    check("status shows the cause and the line", "alive: its transcript grew" in text and
          "counting doors" in text, text)
    with open(RA.alive_path(rec["unit"]), "w") as fh:
        fh.write("{half")
    check("a file that cannot be read: could not look", "could not look" in RA.status_text(rec["unit"]))
    check("an unreadable earlier look does not stop the next one", "could not look" in look(rec).get("earlier_look", ""))


def t_the_ledger_gets_it_once():
    c = new_clone("finish")
    say(c, "measuring the third door")
    keep = DH.PROJECTS
    DH.PROJECTS = PROJ
    notes = []

    def runner(argv, **kw):
        if "note" in argv:
            notes.append(argv[argv.index("--text") + 1])
        if argv[0] == "git":
            return subprocess.run(argv, **kw)
        return subprocess.CompletedProcess(argv, 0, "PUBLISHED abcdef1", "")

    def end(rec, env):
        return DH.finish(rec["unit"], now=NOW, env=env, runner=runner, log_path=os.path.join(TMP, "log.md"),
                         item_reader=lambda *a: None, waker=lambda *a: None)
    killed = {"SERVICE_RESULT": "timeout", "EXIT_CODE": "killed", "EXIT_STATUS": "KILL"}
    try:
        rec = new_rec(c)
        end(rec, killed)
        check("a stopped run's one note holds the ALIVE: line", len(notes) == 1 and "ALIVE: " in notes[0] and
              "measuring the third door" in notes[0], notes)
        end(rec, killed)
        check("a second finish writes no second note", len(notes) == 1, notes)
        rec = new_rec(c)
        with open(rec["out"], "w") as fh:
            json.dump({"type": "result", "subtype": "success", "result": "all done", "is_error": False, "session_id": "s"}, fh)
        end(rec, {"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"})
        check("a success note holds its result and no ALIVE: line", "all done" in notes[-1] and "ALIVE:" not in notes[-1], notes)
        was = RA.run_line
        RA.run_line = lambda *a, **k: 1 / 0
        try:
            rec = new_rec(c)
            end(rec, killed)
        finally:
            RA.run_line = was
        check("a line that cannot be made never stops finish", "ALIVE: could not look (ZeroDivisionError" in notes[-1] and
              DH.read_record(rec["unit"])["status"] == "finished", notes[-1:])
    finally:
        DH.PROJECTS = keep


def t_one_run_never_stops_the_others():
    c = new_clone("many")
    a, b, done = new_rec(c), new_rec(c), dict(new_rec(c), status="finished")
    seen = []

    def one(rec, *k, **kw):
        seen.append(rec["unit"])
        if rec is a:
            raise RuntimeError("surprise")
        return {"of": rec["unit"], "act": "wait", "why": "alive"}
    was, RA.look = RA.look, one
    try:
        rc, text = RA.beat(now=NOW, records=lambda root: [a, b, done])
    finally:
        RA.look = was
    with open(RA.reading_path()) as fh:
        got = json.load(fh)
    check("a raising look reads blind with its cause; the next run is looked at; a finished one is not", rc == 0 and
          seen == [a["unit"], b["unit"]] and "surprise" in got["blind"][a["unit"]] and got["acts"]["wait"] == 1 and
          got["looked"] == 2, (rc, text, got))


def t_a_beat_that_could_not_look_writes_no_reading():
    with open(RA.reading_path(), "w") as fh:
        fh.write('{"at": 1}')

    def bad(root):
        raise OSError("the disk is gone")
    rc, text = RA.beat(now=NOW, records=bad)
    with open(RA.reading_path()) as fh:
        check("exit 1, the cause, the old reading stands", rc == 1 and "COULD NOT LOOK" in text and "disk is gone" in text and
              fh.read() == '{"at": 1}', text)
    rc, text = RA.beat(now=NOW, records=lambda root: [])
    with open(RA.reading_path()) as fh:
        check("no live run is an answer: exit 0, looked at 0", rc == 0 and json.load(fh)["looked"] == 0, text)


def t_it_raises_no_alarm():
    c = new_clone("quiet")
    say(c, age=9000)
    sd = Systemd()
    look(new_rec(c), sd)
    look(new_rec(c), Systemd(state="failed"))
    bad = [a for a in sd.calls if not (a[0] == "git" and a[3] in ("log", "fetch", "show") or a[0] == "systemctl" and a[2] == "show")]
    check("a hung look stops nothing and posts nothing", not bad and not os.path.exists(os.environ["RM_CONDUCTOR_LOG"]), bad)


def t_the_beat_relays_host_ends():
    """The beat relays each other host's run ends (run_host.relay_ends, tested in selftest_run_host); --dry skips
    relay_ends, a host never relays to itself, and a host that raises is said, never stops the beat."""
    import contextlib
    import io
    from unittest.mock import patch
    import run_host

    with patch.object(DH, "all_records", return_value=[]) as records, \
            patch.object(run_host, "relay_ends", return_value=(1, "fixture ended")) as relay, \
            patch.dict(os.environ, RM_HOST="archmagi"):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = RA.main(["beat"])
        check("the beat command relays ends after looking at the records",
              rc == 0 and records.call_count == 1 and relay.call_count == 1 and "fixture ended" in out.getvalue())
        relay.reset_mock()
        with contextlib.redirect_stdout(io.StringIO()):
            rc = RA.main(["beat", "--dry"])
        check("the dry beat command looks without relaying ends",
              rc == 0 and records.call_count == 2 and not relay.called)

    calls = []
    check("the host itself relays nothing to itself",
          RA.relay_host_ends(runner=lambda *a, **k: calls.append(a), me="stevedesktop") == "" and not calls, calls)
    real = run_host.relay_ends
    fail_runner = lambda *a, **k: subprocess.CompletedProcess(a, 255, "", "down")  # noqa: E731
    try:
        seen = []
        run_host.relay_ends = lambda host, runner=None: (seen.append(host), "relay ends: %s: 1 new" % host)
        ok_text = RA.relay_host_ends(me="archmagi", runner=fail_runner)
        dry_seen = []
        run_host.relay_ends = lambda host, runner=None: (dry_seen.append(host), "relay ends: %s: 1 new" % host)
        dry_text = RA.relay_host_ends(me="archmagi", dry=True, runner=fail_runner)
        run_host.relay_ends = lambda host, runner=None: (_ for _ in ()).throw(OSError("boom"))
        text = RA.relay_host_ends(me="archmagi", runner=fail_runner)
    finally:
        run_host.relay_ends = real
    check("a non-dry beat calls run_host.relay_ends for another host and carries its line",
          seen == ["stevedesktop"] and "relay ends: stevedesktop: 1 new" in ok_text, (seen, ok_text))
    check("--dry skips run_host.relay_ends", not dry_seen and "relay ends:" not in dry_text, (dry_seen, dry_text))
    check("a host that raises is said", "Guardian FAILED: OSError: boom" in text, text)


def main():
    tests = (t_a_live_run_reads_alive, t_a_long_wait_is_not_hung, t_a_dead_run_reads_gone, t_a_hung_run_reads_hung,
             t_a_blind_beat_changes_nothing, t_a_run_on_another_host_is_not_gone, t_the_alive_line_is_the_runs_own,
             t_one_file_beside_the_record, t_the_status_shows_it, t_the_ledger_gets_it_once,
             t_one_run_never_stops_the_others, t_a_beat_that_could_not_look_writes_no_reading, t_it_raises_no_alarm,
             t_the_beat_relays_host_ends)
    import shutil
    try:
        for fn in tests:
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                import traceback
                check("%s raised %s: %s" % (fn.__name__, type(e).__name__, e), False, traceback.format_exc()[-600:])
        with open(os.path.join(REPO, "design/specs/2026-11-23-run-alive/boundary.md"), encoding="utf-8") as fh:
            text = fh.read().split("## PROMISES")[1].split("## LIMITS")[0]
        named = set(re.findall(r"^- \*\*([a-z-]+)\.\*\*", text, re.M))
        mine = {f.__name__[2:].replace("_", "-") for f in tests}
        check("each promise of the page has its test", named == mine, named ^ mine)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    bad = RESULTS.count(False)
    print("%s %d/%d" % ("FAIL" if bad else "PASS", len(RESULTS) - bad, len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
