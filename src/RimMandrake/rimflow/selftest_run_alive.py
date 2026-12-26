#!/usr/bin/env python3
"""Selftest of run_alive.py (RIMMANDRAKE_TIE_LIFE_SIGN_TO_PROCESS_484_HAND_NOTES). Each promise of
design/specs/2026-11-23-run-alive/boundary.md has a test of its name (t_, and underscores for dashes). Offline: a temp state, a
temp clone, a fake systemd and /proc; the lease is renewed by the real modledger.py in the temp clone.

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
for _k in ("RM_MODLEDGER_WRITER", "RM_MODLEDGER_TOKEN", "RM_MODLEDGER_ROOT", "RM_HANDOFF_WRITERS"):
    os.environ.pop(_k, None)
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402
import modledger as ML  # noqa: E402
import run_alive as RA  # noqa: E402

RESULTS = []
NOW = time.time()
PROJ = os.path.join(TMP, "projects")
MOD = "ExplosiveKnockback"


def check(what, ok, detail=""):
    RESULTS.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", what, "" if ok else "  -- %s" % str(detail)[:400]))


def git(clone, *a):
    r = subprocess.run(["git", "-C", clone, "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(a),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


def new_clone(name, lease="run-A"):
    """A git tree whose src is this repo's, holding MOD's ledger with `lease` granted; origin/main stands at its commit."""
    c = os.path.join(TMP, name)
    os.makedirs(os.path.join(c, "design", "concepts", MOD))
    os.symlink(os.path.join(REPO, "src"), os.path.join(c, "src"))
    git(TMP, "init", "-q", "-b", "main", c)
    ML.append(c, MOD, "DISPATCH", "version.open", "version", body={"version": "0.1.0"}, version="0.1.0")
    tok = ML.grant(c, MOD, lease)
    to_origin(c, "the grant")
    return c, tok


def to_origin(c, subject):
    git(c, "add", "design")
    git(c, "commit", "-q", "-m", subject)
    git(c, "update-ref", "refs/remotes/origin/main", "HEAD")


def renewals(c, lease="run-A"):
    return [e for e in ML.read(c, MOD) if e.get("kind") == "lease.renew" and e["writer"] == "HOLDER." + lease]


N = [0]


def new_rec(clone, tok=None, mod=MOD, lease="run-A", at=None):
    N[0] += 1
    env = {"RM_MODLEDGER_WRITER": "HOLDER." + lease, "RM_MODLEDGER_TOKEN": str(tok)} if tok else {}
    if mod and tok:
        env["RM_CONTROL_MOD"] = mod
    rec = {"unit": "rm-detached-t-%d" % N[0], "seat": "BENCH", "item": "ITEM_%d" % N[0], "clone": clone, "model": "opus",
           "at": at or NOW - 20000, "state": STATE, "status": "running", "env": env,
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
    """A fake systemctl; git and the ledger run for real. procs: the pids a run's scope holds."""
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


def look(rec, sd=None, now=NOW, appender=None, **k):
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
        return RA.look(rec, now, None, sd, PROJ, appender or (lambda r: RA.clone_append(r, sd, r["clone"])), **k)
    finally:
        RA.cgroup_pids, RA.read_proc = keep


def t_a_live_run_keeps_its_lease():
    c, tok = new_clone("live")
    say(c)
    rec = new_rec(c, tok)
    got = look(rec)
    check("a live run is renewed, with its own writer and token", got["renewal"] == "renewed" and len(renewals(c)) == 1 and
          renewals(c)[0]["token"] == tok, got)
    got = look(rec, now=NOW + 300)
    check("5 min later it is not due: wait, nothing appended", got["act"] == "wait" and len(renewals(c)) == 1, got)
    say(c, age=-1300)
    time.sleep(1.1)     # modledger keys a renewal by its second
    got = look(rec, now=NOW + 1300)
    check("the next beat renews again", got["renewal"] == "renewed" and len(renewals(c)) == 2, got)
    c2, tok2 = new_clone("nomod")
    say(c2)
    got = look(new_rec(c2, tok2, mod=None))
    check("a lease run whose env names no mod: the mod is the one that granted the lease", got["renewal"] == "renewed" and
          len(renewals(c2)) == 1, got)


def t_a_long_wait_is_not_hung():
    c, tok = new_clone("wait")
    say(c, age=9000)
    got = look(new_rec(c, tok), Systemd(procs=("claude", "shell")))
    check("silent 9000 s, its command runs: renewed", got["act"] == "renew" and got["renewal"] == "renewed" and
          "long wait" in got["why"], got)
    c, tok = new_clone("sub")
    p = say(c, age=9000)
    os.makedirs(p[:-6] + "/subagents")
    with open(p[:-6] + "/subagents/agent-1.jsonl", "w") as fh:
        fh.write("{}\n")
    os.utime(p[:-6] + "/subagents/agent-1.jsonl", (NOW - 20, NOW - 20))
    got = look(new_rec(c, tok))
    check("a subagent's transcript that grows is a sign of life", got["act"] == "renew", got)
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


def t_a_dead_run_loses_its_lease():
    c, tok = new_clone("dead")
    say(c)
    for name, sd in (("the unit is gone", Systemd(state="inactive")), ("the unit is not found", Systemd(state="not-found")),
                     ("the unit is up and claude is gone", Systemd(procs=())),
                     ("claude is a zombie", Systemd(procs=("zombie",)))):
        got = look(new_rec(c, tok), sd)
        check("%s: not renewed, reads gone" % name, got["act"] == "lapse" and "gone" in got["why"] and "hung" not in got["why"]
              and not renewals(c) and got["renewal"].startswith("not renewed"), got)
    got = look(new_rec(c, tok, at=NOW - 40), Systemd(procs=()))
    check("a run 40 s old with no claude yet is blind, not gone", got["act"] == "blind", got)
    old = ML.append
    got = {}
    try:        # the lapse itself: 46 minutes with no event, the ledger refuses the append
        ML.append(c, MOD, "HOLDER.run-A", "lease.renew", "lease", token=tok,
                  now=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 46 * 60)))
    except ML.ModLedgerError as e:
        got = str(e)
    check("a lease nobody renews lapses", "lapsed" in str(got) and old is ML.append, got)


def t_a_hung_run_loses_its_lease():
    c, tok = new_clone("hung")
    say(c, age=9000)
    for name, procs in (("nothing running", ("claude",)), ("only an MCP server", ("claude", "mcp")),
                        ("only a detached orphan", ("claude", "orphan"))):
        got = look(new_rec(c, tok), Systemd(procs=procs))
        check("silent 9000 s, %s: not renewed, reads hung" % name, got["act"] == "lapse" and "hung" in got["why"] and
              not renewals(c), got)


def t_a_blind_beat_changes_nothing():
    c, tok = new_clone("blind")
    p = say(c)
    rec = new_rec(c, tok)
    first = look(rec)
    later = NOW + 5000
    for fact in ("unit", "process"):
        got = look(rec, Systemd(blind=fact), now=later)
        check("%s unreadable: blind, named, nothing appended, the line and the beat kept" % fact, got["act"] == "blind" and
              fact in got["blind"] and "could not look" in got["why"] and len(renewals(c)) == 1 and
              got["line"] == first["line"] and got["beat_at"] == first["beat_at"], got)
    os.remove(p)
    got = look(rec, now=later)
    check("no transcript: blind", got["act"] == "blind" and "transcript" in got["blind"] and len(renewals(c)) == 1, got)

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
    c, tok = new_clone("remote")
    say(c)
    rec = new_rec(c, tok)
    first = look(rec)
    rec = dict(rec, host="SteveDesktop")
    for name, sd in (("its unit reads inactive here", Systemd(state="inactive")),
                     ("its unit is not found here", Systemd(state="not-found")),
                     ("no claude here", Systemd(procs=()))):
        got = look(rec, sd, now=NOW + 5000)
        check("a SteveDesktop run, %s: blind, names its host and where to read it, nothing lapsed or appended" % name,
              got["act"] == "blind" and "gone" not in got["why"] and "Guardian" in got["why"] and
              "detached_helper.py status" in got["why"] and len(renewals(c)) == 1 and
              got["renewal"] == first["renewal"] and got["line"] == first["line"], got)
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


def t_a_refused_renewal_reads_refused():
    c, tok = new_clone("fence")
    say(c)
    rec = new_rec(c, tok)
    ML.grant(c, MOD, "run-B")
    to_origin(c, "a rival")
    got = look(rec)
    check("fenced in the clone: refused, nothing appended", got["renewal"].startswith("refused: stale token") and
          "run-B" in got["renewal"] and not renewals(c), got)
    check("a refused renewal is due again at the next look", look(rec, now=NOW + 300)["act"] == "renew")
    c, tok = new_clone("fence_origin")
    say(c)
    git(c, "checkout", "-q", "-b", "peer")
    ML.grant(c, MOD, "run-B")
    to_origin(c, "a rival landed by a peer")
    git(c, "checkout", "-q", "main")
    check("the fixture: the clone does not hold the rival's grant", "run-B" not in ML.leases(ML.read(c, MOD))[0])
    got = look(new_rec(c, tok))
    check("fenced on origin/main only: refused", got["renewal"].startswith("refused") and "run-B" in got["renewal"] and
          not renewals(c), got)
    c, tok = new_clone("wrong")
    say(c)
    got = look(new_rec(c, 99))
    check("a wrong token: refused", got["renewal"].startswith("refused") and not renewals(c), got)
    got = look(new_rec(c, tok), Systemd(git_blind=True))
    check("origin's leases unreadable: refused with that cause", got["renewal"].startswith("refused: could not read origin's"),
          got)
    calls = []
    got = look(new_rec(c), appender=lambda r: lambda *a: calls.append(a))
    check("a run with no lease calls no append", got["renewal"] == "no lease" and not calls, got)
    rec = new_rec(c)
    rec["env"] = {"RM_MODLEDGER_WRITER": "JUDGE.judge-1", "RM_MODLEDGER_TOKEN": "1", "RM_CONTROL_MOD": MOD}
    check("a judge holds no lease", RA.renew(rec, lambda *a: calls.append(a)) == "no lease" and not calls)

    class NoTool(Systemd):
        def __call__(self, argv, **kw):
            if len(argv) > 1 and argv[1].endswith("modledger.py"):
                return subprocess.CompletedProcess(argv, 1, "", "lapsed: idle since 1")
            return Systemd.__call__(self, argv, **kw)
    got = look(new_rec(c, tok), NoTool())
    check("a failed append reads refused with its words", got["renewal"] == "refused: lapsed: idle since 1", got)


def t_the_alive_line_is_the_runs_own():
    c, tok = new_clone("line")
    rec = new_rec(c, tok)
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
    c_empty, _ = new_clone("empty_msg")
    say(c_empty, "", name="66666666-ffff")
    el = RA.run_line(new_rec(c_empty), NOW, projects=PROJ)
    c_notx, _ = new_clone("no_tx")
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
    c2, _ = new_clone("two")
    own = say(c2, "mine", age=50, name="44444444-dddd", first="2026-11-23T01:00:00Z")
    nested = say(c2, "a nested helper's", age=5, name="55555555-eeee", first="2026-11-23T02:00:00Z")
    rec2 = new_rec(c2)
    check("the first transcript begun is the run's; a nested claude's is not", RA.transcript(rec2, PROJ) == own)
    check("a resumed run's transcript is the session it resumes", RA.transcript(dict(
        rec2, resume_session="55555555-eeee"), PROJ) == nested)


def t_one_file_beside_the_record():
    c, tok = new_clone("file")
    say(c)
    rec = new_rec(c, tok)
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
    look(new_rec(c, tok), dry=True)
    check("--dry writes nothing but the record the test made", len(os.listdir(DH.runs_dir())) == n + 1)


def t_the_status_shows_it():
    c, tok = new_clone("status")
    say(c, "counting doors")
    rec = new_rec(c, tok)
    check("no look on file: said", RA.status_text(rec["unit"]) == "sign of life: no look on file")
    look(rec)
    text = DH.status(runner=Systemd())
    check("status shows the cause, the lease and the line", "alive: its transcript grew" in text and "lease: renewed" in text and
          "counting doors" in text, text)
    with open(RA.alive_path(rec["unit"]), "w") as fh:
        fh.write("{half")
    check("a file that cannot be read: could not look", "could not look" in RA.status_text(rec["unit"]))
    check("an unreadable earlier look does not stop the next one", "could not look" in look(rec).get("earlier_look", ""))


def t_the_ledger_gets_it_once():
    c, _ = new_clone("finish")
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
    c, tok = new_clone("many")
    a, b, done = new_rec(c), new_rec(c), dict(new_rec(c), status="finished")
    seen = []

    def one(rec, *k, **kw):
        seen.append(rec["unit"])
        if rec is a:
            raise RuntimeError("surprise")
        return {"of": rec["unit"], "act": "wait", "why": "alive", "renewal": None}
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


def t_the_brief_asks_only_while_no_timer_lives():
    import maturation_dispatch as MD
    p = RA.reading_path()
    for name, body, live in (("absent", None, False), ("unreadable", "{", False), ("two hours old", {"at": NOW - 7200}, False),
                             ("from the future", {"at": NOW + 7200}, False), ("with no time", {"looked": 1}, False),
                             ("five minutes old", {"at": NOW - 300}, True)):
        if os.path.exists(p):
            os.remove(p)
        if body is not None:
            with open(p, "w") as fh:
                fh.write(body if isinstance(body, str) else json.dumps(body))
        check("a reading %s: the timer %s" % (name, "lives" if live else "does not live"), RA.timer_live(NOW) is live)
        c, _ = new_clone("brief_" + name.replace(" ", "_"))
        led = MD.ledger_open(c, MOD, "builder", "stage brief", stage="offline_build", now=NOW + 50,
                             fx={"land_ledger": lambda paths: "landed"})
        asks = "--kind lease.renew" in led["brief"]
        check("a reading %s: the brief %s" % (name, "asks for no renewal" if live else "asks for renewals"), asks is not live and
              "stage brief" in led["brief"] and "session.checkpoint" in led["brief"] and
              ("A program renews your lease" in led["brief"]) is live, led["brief"][-900:])
    c, _ = new_clone("hand")
    check("a holder started by hand keeps the renewal lines, timer or not", "--kind lease.renew" in ML.launch(
        c, MOD, "run-hand", "builder", stage="offline_build")["brief"])
    check("the footer keeps PROGRESS: and the closing note, and asks for nothing by the clock", "After each experiment or step" in DH.FOOTER and
          "The note starts\n  `PROGRESS:`" in DH.FOOTER and
          "Before you stop: write your state" in DH.FOOTER and "LEFT OPEN:" in DH.FOOTER and "20 minutes" not in DH.FOOTER)


def t_it_raises_no_alarm():
    c, tok = new_clone("quiet")
    say(c, age=9000)
    sd = Systemd()
    look(new_rec(c, tok), sd)
    look(new_rec(c, tok), Systemd(state="failed"))
    bad = [a for a in sd.calls if not (a[0] == "git" and a[3] in ("log", "fetch", "show") or a[0] == "systemctl" and a[2] == "show")]
    check("a hung look stops nothing and posts nothing", not bad and not os.path.exists(os.environ["RM_CONDUCTOR_LOG"]), bad)


def t_the_beat_relays_host_ends():
    """The beat relays each other host's run ends (run_host.relay_ends, tested in selftest_run_host); --dry skips
    relay_ends, a host never relays to itself, and a host that raises is said, never stops the beat."""
    import run_host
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


# ---- the lane look (RIMMANDRAKE_A_LANE_JOB_THAT_HANGS_ON_A_DEAD_CHILD) -----------------------------------------------
# The record of 2026-12-13/14 on Archmagi: FlowWorks' fix run rm-gemini-job-91aa... (`codex_lane.py work`, agy) started
# 11:19 PM PST, wrote its last file at 11:37 PM, and at 11:37:55 PM started `dotnet.exe ...SelfTest.dll --only ...`
# through interop (Linux pid 1300377, Windows pid 8064), which read CPU 0 s and 3 MB after 4 h 19 min. The Conductor
# found it at 3:57 AM by hand. The tick read the job "live" from its record alone.

LANE = "rm-gemini-job-91aa6f9ca9db44238e5f50c2ea12864f"
L0 = 1797232744.0                   # 2026-12-13 11:19:04 PM PST, the unit's start
LAST_FILE = L0 + 1084               # 11:37:08 PM, the job's last file
CHILD_AT = L0 + 1131                # 11:37:55 PM, the dotnet.exe child
HAND_FIND = CHILD_AT + 15548        # 4 h 19 min later (3:57 AM): the Conductor's taskkill
DLL = r"D:\ClaudeWork\rimmandrake\build\FlowWorks\src\RimMandrake\FlowWorks\Source\SelfTest\bin\Release\net8.0\RimMandrakeFlowWorks.SelfTest.dll"


class Lane:
    """The fakes of one lane job: systemd's unit, its control group, /proc, the clone's newest file, the Windows side."""
    def __init__(self, child_cpu=0.0, win_cpu=0.0, win_ws=3 << 20, unit_cpu=211.0, newest=LAST_FILE, win_blind=False,
                 children=True, child_at=CHILD_AT, freezer="running", freezer_why=None, freeze_owners=None, unit=LANE):
        self.unit_cpu, self.newest, self.win_blind, self.unit = unit_cpu, newest, win_blind, unit
        self.freezer, self.freezer_why, self.freeze_owners = freezer, freezer_why, freeze_owners
        self.procs = {1037640: {"argv": ["/usr/bin/python3", "codex_lane.py", "work", "--job", "/j"], "ppid": 292,
                                "cpu_s": 23.0, "start": L0},
                      1043982: {"argv": ["/home/m/.local/bin/agy", "--print", "Own the whole ticket"], "ppid": 1037640,
                                "cpu_s": 147.0, "start": L0 + 40}}
        if children:
            self.procs[1300377] = {"argv": ["/init", "/mnt/c/Users/M/.dotnet/dotnet.exe", "/mnt/c/Users/M/.dotnet/dotnet.exe",
                                            DLL, "--only", "DeckEnds,RailingLayer,TankGauge"], "ppid": 1043982,
                                   "cpu_s": child_cpu, "start": child_at}
        self.wins = [{"pid": 8064, "name": "dotnet.exe", "created": child_at + 0.4, "cpu_s": win_cpu, "ws": win_ws,
                      "cmd": '"C:\\Users\\M\\.dotnet\\dotnet.exe" %s --only DeckEnds,RailingLayer,TankGauge' % DLL},
                     {"pid": 9999, "name": "dotnet.exe", "created": child_at - 3600, "cpu_s": 0.0, "ws": 3 << 20,
                      "cmd": '"C:\\Users\\M\\.dotnet\\dotnet.exe" %s --only DeckEnds,RailingLayer,TankGauge' % DLL}]
        self.wins.append(dict(self.wins[0], pid=8067, created=child_at + 0.1, cpu_s=0.0, ws=3 << 20,
                              cmd=self.wins[0]["cmd"].replace(DLL, "Other.SelfTest.dll")))
        self.killed = []

    def fx(self, log):
        def win(images):
            if self.win_blind:
                raise RA.CouldNotLook("powershell.exe: exit 1: the interop launch timed out")
            return [w for w in self.wins if w["name"] in images]
        info = {"main_pid": 1037640, "cpu_s": self.unit_cpu, "started": L0, "job": "/j",
                "clone": "/clone", "freezer": self.freezer}
        if self.freezer_why is not None:
            info["freezer_why"] = self.freezer_why
        out = {"units": lambda: {self.unit: dict(info)},
               "pids": lambda unit: list(self.procs),
               "proc": lambda pid: dict(self.procs[pid]),
               "newest": lambda unit, info: (self.newest, "/clone/src/RimMandrake/FlowWorks/Assemblies/x.dll"),
               "win": win,
               "kill": lambda wpid: self.killed.append(wpid) or (True, "SUCCESS: The process with PID %d has been terminated." % wpid),
               "log": log}
        if self.freeze_owners is not None:
            out["freeze_owners"] = self.freeze_owners
        return out


def lane_root(name):
    r = os.path.join(TMP, "lanes_" + name)
    os.makedirs(r, exist_ok=True)
    return r


def lane_lines(log):
    if not os.path.exists(log):
        return []
    with open(log, encoding="utf-8") as fh:
        return [ln for ln in fh.read().splitlines() if ln.strip()]


def _check_lane_torn_journal():
    """A torn journal makes real shadow_write return (None, 'error'); _tell_lane must still write the Conductor line."""
    import contextlib
    import io
    torn_root = lane_root("handoff_torn")
    torn_log = os.path.join(torn_root, "conductor.md")
    torn_j = os.path.join(torn_root, "torn_handoffs.jsonl")
    with open(torn_j, "w", encoding="utf-8") as fh:
        fh.write("{not json\n")
    prev_j = os.environ.get("RM_HANDOFF_JOURNAL")
    os.environ["RM_HANDOFF_JOURNAL"] = torn_j
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            RA.lane_beat(now=CHILD_AT + 125, root=torn_root, fx=Lane(freezer="frozen").fx(torn_log))
    finally:
        if prev_j is None:
            os.environ.pop("RM_HANDOFF_JOURNAL", None)
        else:
            os.environ["RM_HANDOFF_JOURNAL"] = prev_j
    torn_told = [ln for ln in lane_lines(torn_log) if "NEEDS CONDUCTOR" in ln]
    check("a torn journal (shadow_write returning None) never stops the NEEDS CONDUCTOR line",
          len(torn_told) == 1 and LANE in torn_told[0] and "FROZEN:" in torn_told[0], torn_told)


def lane_hang(name, **kw):
    """Looks every 5 min from the first look after the dead child's start until the hand find; -> (root, fake, rows)."""
    root, lane = lane_root(name), Lane(**kw)
    log = os.path.join(root, "conductor.md")
    rows = []
    t = CHILD_AT + 125
    while t <= HAND_FIND:
        rows.append(RA.lane_beat(now=t, root=root, fx=lane.fx(log))[1])
        lane.unit_cpu += 0.4                    # the agent's own idle polls: the unit's CPU is never quite flat
        lane.procs[1043982]["cpu_s"] += 0.4
        t += 300
    return root, lane, log, rows


def t_a_lane_job_with_a_dead_child_reads_no_sign_of_work():
    root, lane, log, rows = lane_hang("dead")
    got = RA.read_lane(LANE, root)
    first = next((i for i, r in enumerate(rows) if r[LANE]["reading"] == RA.NO_SIGN), None)
    check("the FlowWorks record reads NO SIGN OF WORK before the hand find (it read live for 4 h 19 min)",
          got and got["reading"] == RA.NO_SIGN and first is not None, got and got.get("why"))
    if first is None:
        return
    at = CHILD_AT + 125 + 300 * first
    check("the first NO SIGN OF WORK comes on the hanging side of the two readings, about 3 h in, never early",
          10000 <= at - (CHILD_AT + 125) <= 11000, at - CHILD_AT)
    early = [r[LANE]["reading"] for r in rows[:first]]
    check("before it, the job reads WORKS, then UNDECIDED, and nothing else",
          set(early) <= {RA.WORKS, RA.UNDECIDED} and RA.UNDECIDED in early and early[0] == RA.WORKS, early)
    ev = got["why"]
    for part in ("unit CPU", "211.0 s", "newest file in its clone", "pid 1300377", "dotnet.exe", "CPU 0.00 s",
                 "Windows pid 8064", "3 MB", "agent agy"):
        check("its evidence names %s" % part, part in ev, ev)


def t_a_lane_job_that_works_reads_works():
    for what, kw, step in (
            ("a command that gains Linux CPU", {}, lambda L: L.procs[1300377].__setitem__("cpu_s", L.procs[1300377]["cpu_s"] + 2.0)),
            ("an interop command whose Windows side gains CPU", {"win_cpu": 1.0},
             lambda L: L.wins[0].__setitem__("cpu_s", L.wins[0]["cpu_s"] + 3.0)),
            ("a file written in its clone", {}, lambda L: setattr(L, "newest", L.newest + 300)),
            ("a new command", {}, lambda L: L.procs.__setitem__(len(L.procs) + 2000000, {
                "argv": ["python3", "winbuild.py"], "ppid": 1043982, "cpu_s": 0.0, "start": L.t}))):
        root, lane = lane_root("works_" + what.replace(" ", "_")), Lane(**kw)
        log = os.path.join(root, "conductor.md")
        t, readings = CHILD_AT + 125, []
        while t <= HAND_FIND:
            lane.t = t
            step(lane)
            readings.append(RA.lane_beat(now=t, root=root, fx=lane.fx(log))[1][LANE]["reading"])
            t += 300
        check("%s reads WORKS at every look for 4 h 19 min" % what, set(readings) == {RA.WORKS}, sorted(set(readings)))
        check("%s ends nothing and tells no one" % what, not lane.killed and not lane_lines(log), (lane.killed, lane_lines(log)))
    root, lane = lane_root("nocmd"), Lane(children=False)
    got = RA.lane_beat(now=HAND_FIND, root=root, fx=lane.fx(os.path.join(root, "c.md")))[1][LANE]
    check("an agent with no command reads WORKS (between commands)", got["reading"] == RA.WORKS and "no command" in got["why"],
          got)


def t_a_lane_reading_never_guesses_the_windows_side():
    root, lane, log, rows = lane_hang("winblind", win_blind=True)
    got = RA.read_lane(LANE, root)
    readings = {r[LANE]["reading"] for r in rows}
    check("an unreadable Windows side holds the reading at UNDECIDED at most", RA.NO_SIGN not in readings and
          got["reading"] == RA.UNDECIDED, readings)
    check("it names the cause", "could not be read" in got["why"] and "interop launch timed out" in got["why"], got["why"])
    check("it ends nothing and tells no one", not lane.killed and not lane_lines(log), (lane.killed, lane_lines(log)))


def t_a_lane_hang_tells_the_conductor_once():
    root, lane, log, rows = lane_hang("tell")
    lines = lane_lines(log)
    told = [ln for ln in lines if "NEEDS CONDUCTOR" in ln]
    check("one NEEDS CONDUCTOR line for the run, however many looks read it", len(told) == 1, lines)
    check("the line names the run, NO SIGN OF WORK and its evidence",
          told and LANE in told[0] and "NO SIGN OF WORK" in told[0] and "Windows pid 8064" in told[0], told)
    root, lane = lane_root("undecided"), Lane()
    RA.lane_beat(now=CHILD_AT + 125, root=root, fx=lane.fx(os.path.join(root, "c.md")))
    got = RA.lane_beat(now=CHILD_AT + 7000, root=root, fx=lane.fx(os.path.join(root, "c.md")))[1][LANE]
    ulines = lane_lines(os.path.join(root, "c.md"))
    check("UNDECIDED rings no NEEDS CONDUCTOR line; its never-ran Windows child is ended and said once",
          got["reading"] == RA.UNDECIDED and lane.killed == [8064] and not [ln for ln in ulines if "NEEDS CONDUCTOR" in ln]
          and len([ln for ln in ulines if "RUN ALIVE" in ln and "8064" in ln]) == 1, str((got["reading"], lane.killed, ulines)))


def t_a_lane_hang_ends_only_a_windows_child_that_never_ran():
    root, lane, log, rows = lane_hang("end")
    check("the dead dotnet.exe is ended on the Windows side, once, by its Windows pid", lane.killed == [8064], lane.killed)
    got = RA.read_lane(LANE, root)
    check("the look file records the end", any(e.get("win_pid") == 8064 for e in got.get("ended") or []), got.get("ended"))
    check("the Conductor is told of the end", any("ended" in ln and "8064" in ln for ln in lane_lines(log)), lane_lines(log))
    eroot, elane = lane_root("early_end"), Lane()
    elog = os.path.join(eroot, "c.md")
    RA.lane_beat(now=CHILD_AT + 125, root=eroot, fx=elane.fx(elog))
    check("a never-ran Windows child younger than the longest working command is left alone", not elane.killed,
          elane.killed)
    RA.lane_beat(now=CHILD_AT + 995, root=eroot, fx=elane.fx(elog))
    check("a Windows child with zero CPU is left alone one second before the 996 s cutoff",
          not elane.killed, elane.killed)
    early = RA.lane_beat(now=CHILD_AT + RA.NEVER_RAN_AGE_S + 130, root=eroot, fx=elane.fx(elog))[1][LANE]
    check("a Windows child that never ran is ended at NEVER_RAN_AGE_S, while the job's silence still reads UNDECIDED "
          "(GimmeSomeSlack, 2026-12-14: 2 h 55 min until a hand ended it)",
          elane.killed == [8064] and early["reading"] != RA.NO_SIGN
          and any("ended" in ln and "8064" in ln for ln in lane_lines(elog)), str((elane.killed, early["reading"])))
    RA.lane_beat(now=CHILD_AT + RA.NEVER_RAN_AGE_S + 430, root=eroot, fx=elane.fx(elog))
    check("the end is made once", elane.killed == [8064], elane.killed)
    root, lane, log, rows = lane_hang("ran", win_cpu=0.53, win_ws=67 << 20)
    check("a Windows child that ran is never ended", not lane.killed, lane.killed)
    root, lane = lane_root("dry"), Lane()
    log = os.path.join(root, "c.md")
    RA.lane_beat(now=CHILD_AT + 125, root=root, fx=lane.fx(log))
    keep = RA.read_lane(LANE, root)
    got = RA.lane_beat(now=HAND_FIND, root=root, fx=lane.fx(log), dry=True)[1][LANE]
    check("--dry on a fresh NO SIGN OF WORK reads, ends nothing and writes nothing",
          got["reading"] == RA.NO_SIGN and not lane.killed and not lane_lines(log)
          and RA.read_lane(LANE, root) == keep, (got["reading"], lane.killed, lane_lines(log)))
    wp = RA.match_win(lane.procs[1300377], lane.wins)
    check("the Windows side is the process of its image and arguments that started nearest after it",
          wp and wp["pid"] == 8064, wp)
    proc = lane.procs[1300377]
    near = dict(lane.wins[0], pid=8065, created=proc["start"] + 0.2)
    earlier = dict(lane.wins[0], pid=8066, created=proc["start"] - 1.5)
    too_old = dict(lane.wins[0], pid=8068, created=proc["start"] - 3.0)
    wp_early = RA.match_win(proc, [earlier])
    check("clock slack admits a Windows child up to 2 s before the Linux start",
          wp_early and wp_early["pid"] == 8066, wp_early)
    wp = RA.match_win(proc, [earlier, near])
    check("of admitted processes, the nearest start identifies the Windows child",
          wp and wp["pid"] == 8065, wp)
    wp_old = RA.match_win(proc, [too_old, lane.wins[1]])
    check("a Windows process older than clock slack is never matched", wp_old is None, wp_old)


def t_the_tick_line_shows_the_lane_reading():
    root, lane, log, rows = lane_hang("tick")
    text = "waiting on %s" % LANE
    said = RA.with_lane_notes(text, now=HAND_FIND, root=root)
    check("the tick's waiting line carries NO SIGN OF WORK and its evidence", said.startswith(text) and
          "[NO SIGN OF WORK:" in said and "Windows pid 8064" in said, said)
    wroot, wlane = lane_root("tick_works"), Lane()
    RA.lane_beat(now=CHILD_AT + 125, root=wroot, fx=wlane.fx(os.path.join(wroot, "c.md")))
    ws = RA.with_lane_notes(text, now=CHILD_AT + 185, root=wroot)
    check("a fresh WORKS look carries [works: ...]", ws.startswith(text + " [works:"), ws)
    RA.lane_beat(now=CHILD_AT + 7000, root=wroot, fx=wlane.fx(os.path.join(wroot, "c.md")))
    us = RA.with_lane_notes(text, now=CHILD_AT + 7060, root=wroot)
    check("a fresh UNDECIDED look carries [UNDECIDED: ...]", us.startswith(text + " [UNDECIDED:"), us)
    old = RA.with_lane_notes(text, now=HAND_FIND + 7200, root=root)
    check("a look older than an hour says it could not look, never nothing (a missing note reads as a healthy job)",
          old.startswith(text + " [could not look:") and "no lane look" in old, old)
    with open(RA.lane_path(LANE, root), "w") as fh:
        fh.write("{not json")
    bad = RA.with_lane_notes(text, now=HAND_FIND, root=root)
    check("an unreadable look file says it could not look and raises nothing",
          bad.startswith(text + " [could not look:") and "not json" not in bad.split("[", 1)[0], bad)
    eroot = lane_root("tick_host_ok")
    RA.relay_host_lanes("stevedesktop", now=HAND_FIND, root=eroot, log=os.path.join(eroot, "c.md"),
                        runner=lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "{}\n", ""))
    enote = RA.with_lane_notes(text, now=HAND_FIND, root=eroot)
    check("a missing job with a healthy host relay names that host",
          enote.startswith(text + " [could not look:") and "Guardian: none among its relayed jobs" in enote, enote)
    check("a line with no lane unit is unchanged", RA.with_lane_notes("waiting on rm-detached-x", now=HAND_FIND, root=root)
          == "waiting on rm-detached-x")
    import maturation_autonomy as MA
    keep = RA.with_lane_notes
    try:
        RA.with_lane_notes = lambda txt, now=None, root=None: txt + " [NO SIGN OF WORK: planted]"
        row = {"mod": "FlowWorks", "decision": "live", "waits_on": LANE, "why": "the fix run is live"}
        MA._klass({}, {}, row, NOW, {})
    finally:
        RA.with_lane_notes = keep
    check("maturation_autonomy's waiting line goes through it", "[NO SIGN OF WORK: planted]" in row.get("status", ""), row)


# ---- the lane relay (RIMMANDRAKE_A_LANE_JOB_THAT_HANGS_ON_STEVEDESKTOP_WRITES_ITS) ---------------------------------
# Guardian (SteveDesktop) holds its own local Conductor log, but no Conductor window reads it. Worker hosts suppress
# local lane-look Conductor log writes so Archmagi's relay writes the single NEEDS CONDUCTOR line without duplication.

class Ssh:
    """A fake ssh door to the host: `run_alive.py lanes` answered from the host's own lane looks (RA.lane_looks on the
    host's root), or a failure."""
    def __init__(self, host_root, now, rc=0, err=""):
        self.host_root, self.now, self.rc, self.err, self.calls = host_root, now, rc, err, []

    def __call__(self, argv, **kw):
        self.calls.append(argv)
        if self.rc:
            return subprocess.CompletedProcess(argv, self.rc, "", self.err)
        out = json.dumps(RA.lane_looks(now=self.now, root=self.host_root)) if "run_alive.py lanes" in argv[-1] else ""
        return subprocess.CompletedProcess(argv, 0, "some login banner\n" + out + "\n", "")


def host_hang(name, unit=LANE):
    """The FlowWorks hang, looked at on a host with no Conductor log. -> (host root, here root, here log)."""
    host = lane_root(name + "_host")
    lane = Lane(unit=unit)
    nolog = os.path.join(host, "no_such_dir", "conductor.md")
    t = CHILD_AT + 125
    while t <= HAND_FIND:
        RA.lane_beat(now=t, root=host, fx=lane.fx(nolog))
        lane.unit_cpu += 0.4
        lane.procs[1043982]["cpu_s"] += 0.4
        t += 300
    here = lane_root(name + "_here")
    return host, here, os.path.join(here, "conductor.md")


def t_a_lane_hang_on_another_host_is_relayed_once():
    host, here, log = host_hang("relay")
    got = RA.read_lane(LANE, host)
    check("on the host the hang reads NO SIGN OF WORK and its line is not written (no Conductor log there)",
          got["reading"] == RA.NO_SIGN and got["told"]["how"].startswith("not written"), got.get("told"))
    ssh = Ssh(host, HAND_FIND)
    RA.relay_host_lanes("stevedesktop", now=HAND_FIND, runner=ssh, log=log, root=here, dry=True)
    check("--dry relays nothing and writes nothing", not lane_lines(log) and not os.path.exists(RA.relayed_path(LANE, here)),
          lane_lines(log))
    text = RA.relay_host_lanes("stevedesktop", now=HAND_FIND, runner=ssh, log=log, root=here)
    told = [ln for ln in lane_lines(log) if "NEEDS CONDUCTOR" in ln]
    check("the hang makes exactly one NEEDS CONDUCTOR line on the machine with the Conductor log", len(told) == 1,
          lane_lines(log))
    check("the line is marked relayed from SteveDesktop and names the job, NO SIGN OF WORK and its evidence",
          told and "relayed from Guardian" in told[0] and LANE in told[0] and "NO SIGN OF WORK" in told[0]
          and "Windows pid 8064" in told[0], told)
    check("the beat's output says the line was written", "1 new NEEDS CONDUCTOR line" in text, text)
    check("the door is the host's ssh door, in its seat clone",
          ssh.calls and ssh.calls[0][0] == "ssh" and "mandrake@stevedesktop-wsl" in ssh.calls[0], ssh.calls[:1])
    for t in (HAND_FIND + 300, HAND_FIND + 600):
        RA.relay_host_lanes("stevedesktop", now=t, runner=Ssh(host, t), log=log, root=here)
    told = [ln for ln in lane_lines(log) if "NEEDS CONDUCTOR" in ln]
    check("later beats write no second line for the same job", len(told) == 1, lane_lines(log))
    note = RA.with_lane_notes("waiting on %s" % LANE, now=HAND_FIND + 600, root=here)
    check("the tick here carries the relayed reading, with its host and relay age",
          "[on Guardian, relayed " in note and " ago: " in note and "NO SIGN OF WORK" in note
          and "Windows pid 8064" in note, note)
    keep = RA.read_lane(LANE, host)
    RA.relay_host_lanes("stevedesktop", now=HAND_FIND + 900, runner=Ssh(host, HAND_FIND + 900), log=log, root=here)
    check("the relay changes nothing on the host", RA.read_lane(LANE, host) == keep)
    works = lane_root("relay_works_host")
    RA.lane_beat(now=CHILD_AT + 125, root=works, fx=Lane().fx(os.path.join(works, "nope", "c.md")))
    wlog = os.path.join(lane_root("relay_works_here"), "c.md")
    RA.relay_host_lanes("stevedesktop", now=CHILD_AT + 125, runner=Ssh(works, CHILD_AT + 125), log=wlog,
                        root=lane_root("relay_works_here"))
    check("a job that works is relayed with no line", not lane_lines(wlog), lane_lines(wlog))
    t = HAND_FIND + 900 + RA.RELAY_KEEP_S + 1
    RA.relay_host_lanes("stevedesktop", now=t, runner=lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "{}\n", ""),
                        log=log, root=here)
    check("a relayed file of a job the host no longer reports goes after a day",
          not os.path.exists(RA.relayed_path(LANE, here)) and os.path.exists(RA.relayed_path("host.SteveDesktop", here)))
    fresh = lane_root("relay_empty_fresh")
    etext = RA.relay_host_lanes("stevedesktop", now=HAND_FIND, log=os.path.join(fresh, "c.md"), root=fresh,
                                runner=lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "{}\n", ""))
    hrec = RA.read_relayed("host.SteveDesktop", fresh)
    check("an empty host reading on a fresh state folder writes the host record without failing",
          "0 lane job(s)" in etext and hrec and hrec.get("ok") is True and hrec.get("units") == [], (etext, hrec))

    # Worker host with an existing local Conductor log directory: lane_fx suppresses local writes so no duplicate line is made
    dhost, dhere = lane_root("dup_host"), lane_root("dup_here")
    dhost_log = os.path.join(dhost, "conductor.md")
    dhere_log = os.path.join(dhere, "conductor.md")
    prev_host, prev_clog = os.environ.get("RM_HOST"), os.environ.get("RM_CONDUCTOR_LOG")
    try:
        os.environ["RM_CONDUCTOR_LOG"] = dhost_log
        os.environ["RM_HOST"] = "stevedesktop"
        worker_log = RA.lane_fx()["log"]
        os.environ["RM_HOST"] = "archmagi"
        arch_log = RA.lane_fx()["log"]
    finally:
        if prev_host is None:
            os.environ.pop("RM_HOST", None)
        else:
            os.environ["RM_HOST"] = prev_host
        if prev_clog is None:
            os.environ.pop("RM_CONDUCTOR_LOG", None)
        else:
            os.environ["RM_CONDUCTOR_LOG"] = prev_clog
    check("on Archmagi, lane_fx keeps the Conductor log path", arch_log == dhost_log, arch_log)
    check("on Guardian (SteveDesktop), lane_fx suppresses local Conductor log writes even when the folder exists",
          worker_log is None, worker_log)
    dlane = Lane()
    t = CHILD_AT + 125
    while t <= HAND_FIND:
        RA.lane_beat(now=t, root=dhost, fx=dlane.fx(worker_log))
        dlane.unit_cpu += 0.4
        dlane.procs[1043982]["cpu_s"] += 0.4
        t += 300
    RA.relay_host_lanes("stevedesktop", now=HAND_FIND, runner=Ssh(dhost, HAND_FIND), log=dhere_log, root=dhere)
    check("a hang on Guardian with an existing local log folder writes zero local lines and one relayed line on Archmagi",
          not lane_lines(dhost_log) and len([ln for ln in lane_lines(dhere_log) if "NEEDS CONDUCTOR" in ln]) == 1,
          (lane_lines(dhost_log), lane_lines(dhere_log)))


def t_a_relay_failure_reads_could_not_relay():
    empty = lane_root("relay_empty_here")
    text = RA.relay_host_lanes("stevedesktop", now=HAND_FIND, root=empty, log=os.path.join(empty, "c.md"),
                               runner=lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "{}\n", ""))
    check("a first relay of a host with no lane job keeps its record (Archmagi, 2026-12-14 5:31 AM: FileNotFoundError)",
          "could not relay" not in text and (RA.read_relayed("host.SteveDesktop", empty) or {}).get("ok") is True, text)
    host, here, log = host_hang("fail")
    text = RA.relay_host_lanes("stevedesktop", now=HAND_FIND, runner=Ssh(host, HAND_FIND, rc=255,
                                                                          err="ssh: connect timed out"), log=log, root=here)
    check("an ssh that fails reads 'could not relay' with its cause", "could not relay" in text and "timed out" in text,
          text)
    check("and writes no line", not lane_lines(log), lane_lines(log))
    note = RA.with_lane_notes("waiting on %s" % LANE, now=HAND_FIND, root=here)
    check("the tick then says it could not look, and names SteveDesktop", "[could not look:" in note and
          "Guardian" in note and "could not relay" in note, note)
    badlog = os.path.join(here, "no_such_dir", "c.md")
    text = RA.relay_host_lanes("stevedesktop", now=HAND_FIND + 300, runner=Ssh(host, HAND_FIND + 300), log=badlog,
                               root=here)
    check("a Conductor log that cannot be written reads 'could not relay', never silence",
          "could not relay" in text and LANE in text, text)
    RA.relay_host_lanes("stevedesktop", now=HAND_FIND + 600, runner=Ssh(host, HAND_FIND + 600), log=log, root=here)
    told = [ln for ln in lane_lines(log) if "NEEDS CONDUCTOR" in ln]
    check("a line that could not be written is written at the next beat, once", len(told) == 1, lane_lines(log))
    text = RA.relay_host_lanes("stevedesktop", now=HAND_FIND, root=here, log=log,
                               runner=lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "not json\n", ""))
    check("an answer that is not a reading reads 'could not relay'", "could not relay" in text, text)
    text = RA.relay_host_ends(me="archmagi", dry=True, runner=Ssh(host, HAND_FIND, rc=255, err="down"))
    check("the beat's host relay carries the lane relay's failure", "could not relay" in text, text)


def _write_line_frozen(root, units):
    p = os.path.join(root, "list_dispatch", "state.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump({"codex_lane": {"line_frozen": units}}, fh)


def _write_waiting_frozen(root, units):
    p = os.path.join(root, "waiting_starts.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump({"waiting": {}, "running": {}, "frozen": units, "events": []}, fh)


def _show_runner(blocks):
    text = "\n\n".join("\n".join("%s=%s" % kv for kv in b.items()) for b in blocks) + "\n"
    return lambda argv, **kw: subprocess.CompletedProcess(argv, 0, text, "")


def t_a_frozen_lane_job_reads_frozen():
    # 1. lane_units parses FreezerState (running, frozen, freezing, frozen-by-parent, thawing) and cgroup.events fallback
    cg_fs = os.path.join(TMP, "cg_freezer_test")
    os.makedirs(os.path.join(cg_fs, "u_cg_frozen"), exist_ok=True)
    with open(os.path.join(cg_fs, "u_cg_frozen", "cgroup.events"), "w", encoding="ascii") as fh:
        fh.write("populated 1\nfrozen 1\n")
    os.makedirs(os.path.join(cg_fs, "u_cg_run"), exist_ok=True)
    with open(os.path.join(cg_fs, "u_cg_run", "cgroup.events"), "w", encoding="ascii") as fh:
        fh.write("populated 1\nfrozen 0\n")
    u1 = "rm-codex-job-aaaa1111"
    u2 = "rm-codex-job-bbbb2222"
    u3 = "rm-codex-job-cccc3333"
    u4 = "rm-codex-job-dddd4444"
    u5 = "rm-codex-job-eeee5555"
    u6 = "rm-codex-job-ffff6666"
    u7 = "rm-codex-job-7777aaaa"
    units = RA.lane_units(runner=_show_runner([
        {"Id": u1 + ".service", "ActiveState": "active", "FreezerState": "frozen", "ControlGroup": "/x",
         "MainPID": "10", "CPUUsageNSec": "1000000000", "ExecMainStartTimestamp": "@100", "ExecStart": "--job /j1"},
        {"Id": u2 + ".service", "ActiveState": "active", "FreezerState": "freezing", "ControlGroup": "/x",
         "MainPID": "11", "CPUUsageNSec": "1000000000", "ExecMainStartTimestamp": "@100", "ExecStart": "--job /j2"},
        {"Id": u3 + ".service", "ActiveState": "active", "FreezerState": "running", "ControlGroup": "/x",
         "MainPID": "12", "CPUUsageNSec": "1000000000", "ExecMainStartTimestamp": "@100", "ExecStart": "--job /j3"},
        {"Id": u4 + ".service", "ActiveState": "active", "FreezerState": "", "ControlGroup": "/u_cg_frozen",
         "MainPID": "13", "CPUUsageNSec": "1000000000", "ExecMainStartTimestamp": "@100", "ExecStart": "--job /j4"},
        {"Id": u5 + ".service", "ActiveState": "active", "ControlGroup": "/u_cg_run",
         "MainPID": "14", "CPUUsageNSec": "1000000000", "ExecMainStartTimestamp": "@100", "ExecStart": "--job /j5"},
        {"Id": u6 + ".service", "ActiveState": "active", "FreezerState": "frozen-by-parent", "ControlGroup": "/x",
         "MainPID": "15", "CPUUsageNSec": "1000000000", "ExecMainStartTimestamp": "@100", "ExecStart": "--job /j6"},
        {"Id": u7 + ".service", "ActiveState": "active", "FreezerState": "thawing", "ControlGroup": "/x",
         "MainPID": "16", "CPUUsageNSec": "1000000000", "ExecMainStartTimestamp": "@100", "ExecStart": "--job /j7"},
    ]), fs=cg_fs)
    check("lane_units reads FreezerState and falls back to cgroup.events when FreezerState is absent",
          units[u1].get("freezer") == "frozen" and units[u2].get("freezer") == "frozen"
          and units[u3].get("freezer") == "running" and units[u4].get("freezer") == "frozen"
          and units[u5].get("freezer") == "running" and units[u6].get("freezer") == "frozen"
          and units[u7].get("freezer") == "frozen", units)

    # 2. Owned by codex_lane.line_frozen: FROZEN for 4+ hours, names owner, no NEEDS CONDUCTOR, no Windows kill
    root, lane = lane_root("frozen_codex_line"), Lane(freezer="frozen")
    _write_line_frozen(root, {LANE: {"at": CHILD_AT + 60, "machine": "Archmagi", "ok": True}})
    log = os.path.join(root, "conductor.md")
    t, readings = CHILD_AT + 125, []
    while t <= HAND_FIND:
        readings.append(RA.lane_beat(now=t, root=root, fx=lane.fx(log))[1][LANE]["reading"])
        t += 300
    got = RA.read_lane(LANE, root)
    check("a frozen unit owned by codex_lane.line_frozen reads FROZEN for 4+ hours, never NO SIGN OF WORK",
          set(readings) == {RA.FROZEN} and got["reading"] == RA.FROZEN and "codex_lane.line_frozen" in got["why"],
          (sorted(set(readings)), got and got.get("why")))
    check("an owned freeze writes no NEEDS CONDUCTOR line and kills no Windows child",
          not lane_lines(log) and not lane.killed, (lane_lines(log), lane.killed))
    tick = RA.with_lane_notes("waiting on %s" % LANE, now=HAND_FIND, root=root)
    check("the tick line shows [FROZEN: ...] with the owner",
          tick.startswith("waiting on %s [FROZEN:" % LANE) and "codex_lane.line_frozen" in tick, tick)

    # 3. Owned by waiting_starts.frozen: FROZEN, names waiting_starts.frozen, no NEEDS CONDUCTOR
    wroot, wlane = lane_root("frozen_ws"), Lane(freezer="frozen")
    _write_waiting_frozen(wroot, {LANE: {"at": CHILD_AT + 60, "verb": "freeze", "unit": LANE, "machine": "Archmagi",
                                         "ok": True, "why": "load"}})
    wlog = os.path.join(wroot, "conductor.md")
    wgot = RA.lane_beat(now=HAND_FIND, root=wroot, fx=wlane.fx(wlog))[1][LANE]
    check("a frozen unit owned by waiting_starts.frozen reads FROZEN, names it, and writes no alarm",
          wgot["reading"] == RA.FROZEN and "waiting_starts.frozen" in wgot["why"] and not lane_lines(wlog)
          and not wlane.killed, (wgot.get("why"), lane_lines(wlog)))

    # 4. Frozen unit with no child command still reads FROZEN, never WORKS
    ncroot, nclane = lane_root("frozen_nocmd"), Lane(freezer="frozen", children=False)
    _write_line_frozen(ncroot, {LANE: {"at": CHILD_AT + 60, "machine": "Archmagi", "ok": True}})
    ncgot = RA.lane_beat(now=HAND_FIND, root=ncroot, fx=nclane.fx(os.path.join(ncroot, "c.md")))[1][LANE]
    check("a frozen unit with no child command reads FROZEN, not WORKS",
          ncgot["reading"] == RA.FROZEN, ncgot.get("why"))

    # 5. Unowned freeze locally: real fault -> says "frozen, no freeze record names it", one NEEDS CONDUCTOR line, once
    uroot, ulane = lane_root("frozen_unowned"), Lane(freezer="frozen")
    ulog = os.path.join(uroot, "conductor.md")
    ug1 = RA.lane_beat(now=CHILD_AT + 125, root=uroot, fx=ulane.fx(ulog))[1][LANE]
    RA.lane_beat(now=CHILD_AT + 425, root=uroot, fx=ulane.fx(ulog))
    RA.lane_beat(now=HAND_FIND, root=uroot, fx=ulane.fx(ulog))
    ulines = [ln for ln in lane_lines(ulog) if "NEEDS CONDUCTOR" in ln]
    check("an unowned frozen unit reads FROZEN with 'frozen, no freeze record names it' and writes one NEEDS CONDUCTOR line once",
          ug1["reading"] == RA.FROZEN and "frozen, no freeze record names it" in ug1["why"]
          and len(ulines) == 1 and "frozen, no freeze record names it" in ulines[0] and "NO SIGN OF WORK" not in ulines[0]
          and not ulane.killed, (ug1.get("why"), ulines, ulane.killed))
    ulane.freezer = "running"
    RA.lane_beat(now=HAND_FIND + 300, root=uroot, fx=ulane.fx(ulog))
    ulane.freezer = "frozen"
    RA.lane_beat(now=HAND_FIND + 600, root=uroot, fx=ulane.fx(ulog))
    RA.lane_beat(now=HAND_FIND + 900, root=uroot, fx=ulane.fx(ulog))
    ulines2 = [ln for ln in lane_lines(ulog) if "NEEDS CONDUCTOR" in ln]
    check("a second unowned freeze stretch after thaw writes a second NEEDS CONDUCTOR line once",
          len(ulines2) == 2 and "frozen, no freeze record names it" in ulines2[1]
          and "NO SIGN OF WORK" not in ulines2[1] and not ulane.killed, (ulines2, ulane.killed))
    ulane.freezer = "running"
    uthaw = HAND_FIND + 1200
    RA.lane_beat(now=uthaw, root=uroot, fx=ulane.fx(ulog))
    uhang = RA.lane_beat(now=uthaw + 11000, root=uroot, fx=ulane.fx(ulog))[1][LANE]
    ulines3 = [ln for ln in lane_lines(ulog) if "NEEDS CONDUCTOR" in ln]
    check("after thawing from an unowned freeze, a NO SIGN OF WORK hang still writes its own NEEDS CONDUCTOR line",
          uhang["reading"] == RA.NO_SIGN and len(ulines3) == 3 and "NO SIGN OF WORK" in ulines3[2],
          (uhang.get("reading"), ulines3))

    # 6. Unreadable freeze record file: reads FROZEN, says records could not be read, no false NEEDS CONDUCTOR
    croot, clane = lane_root("frozen_corrupt_rec"), Lane(freezer="frozen")
    os.makedirs(os.path.join(croot, "list_dispatch"), exist_ok=True)
    with open(os.path.join(croot, "list_dispatch", "state.json"), "w", encoding="utf-8") as fh:
        fh.write("{corrupt")
    clog = os.path.join(croot, "conductor.md")
    cgot = RA.lane_beat(now=HAND_FIND, root=croot, fx=clane.fx(clog))[1][LANE]
    check("a corrupt freeze record file never falsely alarms as unowned",
          cgot["reading"] == RA.FROZEN and "could not be read" in cgot["why"] and not lane_lines(clog),
          (cgot.get("why"), lane_lines(clog)))

    # 7. Relayed frozen unit from SteveDesktop:
    #    (a) SteveDesktop has no authoritative freeze records; Archmagi's codex_lane.line_frozen owns it -> no alarm on either host
    sd_owners, sd_errs = RA.read_freeze_owners(root=None, me="stevedesktop")
    check("on SteveDesktop, read_freeze_owners reports that freeze records live on Archmagi",
          sd_owners == {} and any("Archmagi" in e and "Guardian" in e for e in sd_errs), (sd_owners, sd_errs))
    rhost, rhere = lane_root("frozen_relay_host"), lane_root("frozen_relay_here")
    rhost_log = os.path.join(rhost, "conductor.md")
    rlane = Lane(freezer="frozen", freeze_owners=lambda: ({}, ["freeze records are held on Archmagi (not SteveDesktop)"]))
    t = CHILD_AT + 125
    while t <= HAND_FIND:
        RA.lane_beat(now=t, root=rhost, fx=rlane.fx(rhost_log))
        t += 300
    check("SteveDesktop writes no false alarm for a frozen unit whose freeze records live on Archmagi",
          not lane_lines(rhost_log) and not rlane.killed, (lane_lines(rhost_log), rlane.killed))
    _write_line_frozen(rhere, {LANE: {"at": CHILD_AT + 60, "machine": "SteveDesktop", "ok": True}})
    rhere_log = os.path.join(rhere, "conductor.md")
    rtext = RA.relay_host_lanes("stevedesktop", now=HAND_FIND, runner=Ssh(rhost, HAND_FIND), log=rhere_log, root=rhere)
    rrel = RA.read_relayed(LANE, rhere)
    rtick = RA.with_lane_notes("waiting on %s" % LANE, now=HAND_FIND, root=rhere)
    check("relayed frozen unit owned by Archmagi's codex_lane.line_frozen reads FROZEN with owner and writes no NEEDS CONDUCTOR",
          rrel and rrel["reading"] == RA.FROZEN and "codex_lane.line_frozen" in rrel["why"]
          and not lane_lines(rhere_log) and "0 new NEEDS CONDUCTOR" in rtext
          and "[on Guardian, relayed " in rtick and "FROZEN:" in rtick and "codex_lane.line_frozen" in rtick,
          (rrel and rrel.get("why"), lane_lines(rhere_log), rtick))

    #    (b) Relayed frozen unit with NO freeze record on Archmagi -> Archmagi writes ONE NEEDS CONDUCTOR line, once
    ruhere = lane_root("frozen_relay_unowned_here")
    ruhere_log = os.path.join(ruhere, "conductor.md")
    RA.relay_host_lanes("stevedesktop", now=HAND_FIND, runner=Ssh(rhost, HAND_FIND), log=ruhere_log, root=ruhere)
    RA.relay_host_lanes("stevedesktop", now=HAND_FIND + 300, runner=Ssh(rhost, HAND_FIND + 300), log=ruhere_log, root=ruhere)
    rulines = [ln for ln in lane_lines(ruhere_log) if "NEEDS CONDUCTOR" in ln]
    check("relayed unowned frozen unit writes one NEEDS CONDUCTOR line on Archmagi once",
          len(rulines) == 1 and "relayed from Guardian" in rulines[0]
          and "frozen, no freeze record names it" in rulines[0] and "NO SIGN OF WORK" not in rulines[0], rulines)
    rlane.freezer = "running"
    RA.lane_beat(now=HAND_FIND + 600, root=rhost, fx=rlane.fx(rhost_log))
    RA.relay_host_lanes("stevedesktop", now=HAND_FIND + 600, runner=Ssh(rhost, HAND_FIND + 600), log=ruhere_log, root=ruhere)
    rlane.freezer = "frozen"
    RA.lane_beat(now=HAND_FIND + 900, root=rhost, fx=rlane.fx(rhost_log))
    RA.relay_host_lanes("stevedesktop", now=HAND_FIND + 900, runner=Ssh(rhost, HAND_FIND + 900), log=ruhere_log, root=ruhere)
    RA.lane_beat(now=HAND_FIND + 1200, root=rhost, fx=rlane.fx(rhost_log))
    RA.relay_host_lanes("stevedesktop", now=HAND_FIND + 1200, runner=Ssh(rhost, HAND_FIND + 1200), log=ruhere_log, root=ruhere)
    rulines2 = [ln for ln in lane_lines(ruhere_log) if "NEEDS CONDUCTOR" in ln]
    check("a second relayed unowned freeze stretch after thaw writes a second NEEDS CONDUCTOR line once",
          len(rulines2) == 2 and "relayed from Guardian" in rulines2[1]
          and "frozen, no freeze record names it" in rulines2[1] and "NO SIGN OF WORK" not in rulines2[1], rulines2)
    rlane.freezer = "running"
    rthaw = HAND_FIND + 1500
    RA.lane_beat(now=rthaw, root=rhost, fx=rlane.fx(rhost_log))
    RA.relay_host_lanes("stevedesktop", now=rthaw, runner=Ssh(rhost, rthaw), log=ruhere_log, root=ruhere)
    rhang = rthaw + 11000
    rhang_got = RA.lane_beat(now=rhang, root=rhost, fx=rlane.fx(rhost_log))[1][LANE]
    RA.relay_host_lanes("stevedesktop", now=rhang, runner=Ssh(rhost, rhang), log=ruhere_log, root=ruhere)
    rulines3 = [ln for ln in lane_lines(ruhere_log) if "NEEDS CONDUCTOR" in ln]
    check("after thawing from a relayed unowned freeze, a relayed NO SIGN OF WORK hang still writes its own NEEDS CONDUCTOR line",
          rhang_got["reading"] == RA.NO_SIGN and len(rulines3) == 3
          and "relayed from Guardian" in rulines3[2] and "NO SIGN OF WORK" in rulines3[2],
          (rhang_got.get("reading"), rulines3))


def t_frozen_time_is_not_silence():
    root, lane = lane_root("thaw"), Lane(freezer="running")
    _write_line_frozen(root, {LANE: {"at": CHILD_AT + 200, "machine": "Archmagi", "ok": True}})
    log = os.path.join(root, "conductor.md")
    # Running first look at CHILD_AT + 125
    RA.lane_beat(now=CHILD_AT + 125, root=root, fx=lane.fx(log))
    # Frozen for ~4.5 hours (well past LANE_HANG_SILENT_S = 15548 s)
    lane.freezer = "frozen"
    t = CHILD_AT + 425
    while t <= HAND_FIND + 1000:
        r = RA.lane_beat(now=t, root=root, fx=lane.fx(log))[1][LANE]
        assert r["reading"] == RA.FROZEN, r
        t += 300
    check("while frozen for 4.5 hours, nothing was killed and no NEEDS CONDUCTOR was written",
          not lane.killed and not lane_lines(log), (lane.killed, lane_lines(log)))
    # Thaw! Job has not yet gained CPU or written a file since before the freeze.
    thaw_at = HAND_FIND + 1300
    lane.freezer = "running"
    after = RA.lane_beat(now=thaw_at, root=root, fx=lane.fx(log))[1][LANE]
    check("right after thaw, silence counts from the thaw (0 s -> WORKS), nothing killed, no alarm",
          after["reading"] == RA.WORKS and after["silence_s"] == 0.0 and "thawed" in after["last_work_why"]
          and not lane.killed and not lane_lines(log), (after.get("reading"), after.get("silence_s"), after.get("why"), lane.killed))
    # 5 min after thaw: still WORKS (silence 300 s), still nothing killed
    after5 = RA.lane_beat(now=thaw_at + 300, root=root, fx=lane.fx(log))[1][LANE]
    check("5 min after thaw with no new activity, silence is 300 s (WORKS), not 4.5 h",
          after5["reading"] == RA.WORKS and 290 <= after5["silence_s"] <= 310 and not lane.killed,
          (after5.get("reading"), after5.get("silence_s"), lane.killed))
    # 7000 s after thaw: UNDECIDED (counts from thaw)
    mid = RA.lane_beat(now=thaw_at + 7000, root=root, fx=lane.fx(log))[1][LANE]
    check("7000 s silent after thaw reads UNDECIDED (counting from thaw)",
          mid["reading"] == RA.UNDECIDED and 6990 <= mid["silence_s"] <= 7010, (mid.get("reading"), mid.get("silence_s")))
    # 11000 s after thaw: NO SIGN OF WORK, writes one NEEDS CONDUCTOR line
    late = RA.lane_beat(now=thaw_at + 11000, root=root, fx=lane.fx(log))[1][LANE]
    told = [ln for ln in lane_lines(log) if "NEEDS CONDUCTOR" in ln]
    check("only after ~3 h of post-thaw silence does it read NO SIGN OF WORK and write one NEEDS CONDUCTOR line",
          late["reading"] == RA.NO_SIGN and len(told) == 1, (late.get("reading"), told))

    # Intervening blind look between FROZEN and running still counts silence from thaw
    broot, blane = lane_root("thaw_blind"), Lane(freezer="frozen")
    _write_line_frozen(broot, {LANE: {"at": CHILD_AT + 60, "machine": "Archmagi", "ok": True}})
    blog = os.path.join(broot, "conductor.md")
    RA.lane_beat(now=CHILD_AT + 125, root=broot, fx=blane.fx(blog))
    blane.freezer = None
    blane.freezer_why = "systemctl timed out"
    bmid = RA.lane_beat(now=HAND_FIND, root=broot, fx=blane.fx(blog))[1][LANE]
    blane.freezer = "running"
    blane.freezer_why = None
    bafter = RA.lane_beat(now=HAND_FIND + 300, root=broot, fx=blane.fx(blog))[1][LANE]
    check("a blind look between frozen and thawed still resets silence from thaw",
          bmid["reading"] == "blind" and bafter["reading"] == RA.WORKS and bafter["silence_s"] == 0.0
          and not blane.killed and not lane_lines(blog),
          (bmid.get("reading"), bafter.get("reading"), bafter.get("silence_s"), blane.killed))


def t_an_unreadable_freezer_state_is_not_running():
    # 1. lane_units with absent FreezerState + missing cgroup, or unknown FreezerState -> freezer is None (not "running")
    u1, u2 = "rm-codex-job-ffff1111", "rm-codex-job-ffff2222"
    units = RA.lane_units(runner=_show_runner([
        {"Id": u1 + ".service", "ActiveState": "active", "ControlGroup": "/no_such_cg",
         "MainPID": "10", "CPUUsageNSec": "1000000000", "ExecMainStartTimestamp": "@100", "ExecStart": "--job /j1"},
        {"Id": u2 + ".service", "ActiveState": "active", "FreezerState": "mystery-state", "ControlGroup": "/x",
         "MainPID": "11", "CPUUsageNSec": "1000000000", "ExecMainStartTimestamp": "@100", "ExecStart": "--job /j2"},
    ]), fs=os.path.join(TMP, "missing_cg_root"))
    check("absent FreezerState with unreadable cgroup is None with cause, never 'running'",
          units[u1].get("freezer") is None and bool(units[u1].get("freezer_why")), units[u1])
    check("unexpected FreezerState value is None with cause, never 'running'",
          units[u2].get("freezer") is None and "mystery-state" in str(units[u2].get("freezer_why")), units[u2])

    # 2. lane_beat with freezer=None answers blind naming freezer state, never NO SIGN OF WORK, kills nothing, no alarm
    root, lane = lane_root("freezer_unreadable"), Lane(freezer="running")
    log = os.path.join(root, "conductor.md")
    first = RA.lane_beat(now=CHILD_AT + 125, root=root, fx=lane.fx(log))[1][LANE]
    lane.freezer = None
    lane.freezer_why = "FreezerState was absent and cgroup.events could not be read"
    got = RA.lane_beat(now=HAND_FIND, root=root, fx=lane.fx(log))[1][LANE]
    check("an unreadable freezer state reads blind with its cause, never NO SIGN OF WORK or WORKS",
          got["reading"] == "blind" and "could not read the freezer state" in got["why"]
          and "cgroup.events" in got["why"] and got.get("last_work_at") == first.get("last_work_at"),
          got)
    check("an unreadable freezer state kills no Windows child and writes no NEEDS CONDUCTOR line",
          not lane.killed and not lane_lines(log), (lane.killed, lane_lines(log)))
    note = RA.with_lane_notes("waiting on %s" % LANE, now=HAND_FIND, root=root)
    check("the tick note names the unreadable freezer state",
          "could not read the freezer state" in note, note)

    # 3. Missing freezer key in info dict also reads blind, never defaults to running
    mroot, mlane = lane_root("freezer_missing_key"), Lane(freezer="running")
    mfx = mlane.fx(os.path.join(mroot, "c.md"))
    mfx["units"] = lambda: {LANE: {"main_pid": 1037640, "cpu_s": 211.0, "started": L0, "job": "/j", "clone": "/clone"}}
    mgot = RA.lane_beat(now=HAND_FIND, root=mroot, fx=mfx)[1][LANE]
    check("a unit info dict missing the freezer key reads blind, never running",
          mgot["reading"] == "blind" and "could not read the freezer state" in mgot["why"], mgot)


def t_a_lane_line_has_its_own_handoff_record():
    """2026-12-16T13:04:30Z: a relayed lane-job NO SIGN OF WORK line had no hand-off record, so measure.py read it as a
    hand-written ask and the daily assessment (14:20:00Z) sent the writer `hand` back to shadow. Each lane-look line
    (local NO SIGN OF WORK, local unowned freeze, relayed hang, relayed unowned freeze; one unit each) now has a record of
    writer run_alive with its own subject and kind, and the census counts the line for run_alive, never for hand."""
    import datetime as dt
    import handoff_record as HR
    root = lane_root("handoff")
    log = os.path.join(root, "conductor.md")
    old_j = os.environ.get("RM_HANDOFF_JOURNAL")
    j = os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(root, "handoffs.jsonl")
    u_hang, u_frozen, u_rhang, u_rfrozen = ("rm-gemini-job-1111aaaa", "rm-codex-job-2222bbbb", "rm-gemini-job-3333cccc",
                                            "rm-codex-job-4444dddd")
    try:
        lane = Lane(unit=u_hang)                        # a local hang: NO SIGN OF WORK
        nroot = lane_root("handoff_nosign")
        t = CHILD_AT + 125
        while t <= HAND_FIND:
            RA.lane_beat(now=t, root=nroot, fx=lane.fx(log))
            lane.unit_cpu += 0.4
            lane.procs[1043982]["cpu_s"] += 0.4
            t += 300
        froot, flane = lane_root("handoff_frozen"), Lane(freezer="frozen", unit=u_frozen)  # a local unowned freeze
        RA.lane_beat(now=CHILD_AT + 125, root=froot, fx=flane.fx(log))
        host, here, _ = host_hang("handoff_relay", unit=u_rhang)              # a hang relayed from another host
        RA.relay_host_lanes("stevedesktop", now=HAND_FIND, runner=Ssh(host, HAND_FIND), log=log, root=here)
        rfhost, rfhere = lane_root("handoff_relay_frozen_host"), lane_root("handoff_relay_frozen_here")
        rflane = Lane(freezer="frozen", unit=u_rfrozen,
                      freeze_owners=lambda: ({}, ["freeze records are held on Archmagi (not SteveDesktop)"]))
        RA.lane_beat(now=HAND_FIND, root=rfhost, fx=rflane.fx(os.path.join(rfhost, "no_such_dir", "conductor.md")))
        RA.relay_host_lanes("stevedesktop", now=HAND_FIND, runner=Ssh(rfhost, HAND_FIND), log=log, root=rfhere)
    finally:
        if old_j is None:
            os.environ.pop("RM_HANDOFF_JOURNAL", None)
        else:
            os.environ["RM_HANDOFF_JOURNAL"] = old_j
    told = [ln for ln in lane_lines(log) if "NEEDS CONDUCTOR" in ln]
    check("the four lane looks write four NEEDS CONDUCTOR lines", len(told) == 4, told)
    M = HR._measure()
    keep = M.SRC["conductor_log"]
    M.SRC["conductor_log"] = log
    t0 = dt.datetime.fromtimestamp(L0 - 3600, dt.timezone.utc)
    t1 = dt.datetime.fromtimestamp(HAND_FIND + 3600, dt.timezone.utc)
    try:
        lines = HR.conductor_lines(t0, t1, M=M, tagged=True)
    finally:
        M.SRC["conductor_log"] = keep
    _check_lane_torn_journal()
    hand = [ln["first"][:120] for ln in lines if ln["writer"] == "hand"]
    check("measure.py counts no lane-look line against the writer hand", not hand, hand)
    mine = [ln for ln in lines if ln["writer"] == "run_alive"]
    check("measure.py counts each lane-look line for the writer run_alive", len(mine) == 4,
          [(ln["writer"], ln["first"][:80]) for ln in lines])
    states = {"writers": {w: {"state": "shadow", "since": HR.iso(t0)} for w in ("run_alive", "hand")}, "last": {}}
    try:
        c = HR.census(path=j, now=t1, lines=lines, states=states)
    except Exception as e:  # noqa: BLE001  red before the writer is in the table
        check("the census reads the writer run_alive", False, "%s: %s" % (type(e).__name__, e))
        return
    got = c.get("run_alive") or {}
    check("each lane-look line has its run_alive record (census both, every line matched)",
          got.get("old") == 4 and got.get("matched") == 4 and got.get("verdict") in ("both", "cutover"), got)
    recs = [r for r in HR.state(HR.read_events(j)).values() if r.get("writer") == "run_alive"]
    hang, frozen = "lane job: no sign of work", "lane job: frozen, no freeze record names it"   # the table's kind names
    want = {("run:" + u_hang, hang), ("run:" + u_frozen, frozen), ("run:" + u_rhang, hang), ("run:" + u_rfrozen, frozen)}
    got_recs = {(r.get("about"), r.get("kind"), r.get("to"), r.get("route_row")) for r in recs}
    check("each line's record carries its unit as subject and its own kind, routed to the Conductor by lane-look-alarms",
          len(recs) == 4 and got_recs == {w + ("Conductor", "lane-look-alarms") for w in want}, sorted(got_recs))
    check("the writer hand has no line and no fault from them", not (c.get("hand") or {}).get("unmatched"), c.get("hand"))
    flog = os.path.join(root, "fallback_conductor.md")
    keep_sw = HR.shadow_write
    try:
        HR.shadow_write = lambda *a, **k: (_ for _ in ()).throw(OSError("journal unavailable"))
        how = RA._tell_lane("%s (lane job /j): NO SIGN OF WORK: test fallback" % LANE, HAND_FIND, flog, RA.NO_SIGN, LANE, "fallback")
    finally:
        HR.shadow_write = keep_sw
    check("a record that cannot be written never stops the NEEDS CONDUCTOR line",
          how.startswith("written") and any("test fallback" in ln for ln in lane_lines(flog)), (how, lane_lines(flog)))


def main():
    tests = (t_a_live_run_keeps_its_lease, t_a_long_wait_is_not_hung, t_a_dead_run_loses_its_lease,
             t_a_hung_run_loses_its_lease, t_a_blind_beat_changes_nothing, t_a_run_on_another_host_is_not_gone,
             t_a_refused_renewal_reads_refused,
             t_the_alive_line_is_the_runs_own, t_one_file_beside_the_record, t_the_status_shows_it,
             t_the_ledger_gets_it_once, t_one_run_never_stops_the_others,
             t_a_beat_that_could_not_look_writes_no_reading, t_the_brief_asks_only_while_no_timer_lives,
             t_it_raises_no_alarm, t_the_beat_relays_host_ends,
             t_a_lane_job_that_works_reads_works, t_a_lane_job_with_a_dead_child_reads_no_sign_of_work,
             t_a_lane_reading_never_guesses_the_windows_side, t_a_lane_hang_tells_the_conductor_once,
             t_a_lane_hang_ends_only_a_windows_child_that_never_ran, t_the_tick_line_shows_the_lane_reading,
             t_a_lane_hang_on_another_host_is_relayed_once, t_a_relay_failure_reads_could_not_relay,
             t_a_frozen_lane_job_reads_frozen, t_frozen_time_is_not_silence,
             t_an_unreadable_freezer_state_is_not_running, t_a_lane_line_has_its_own_handoff_record)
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
