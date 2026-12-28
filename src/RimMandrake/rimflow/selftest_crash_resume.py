#!/usr/bin/env python3
"""selftest_crash_resume: a detached run that a crash of its machine killed is resumed by itself, in its own session and
clone, with its first model and budget cap, once for each boot (page design/specs/2026-12-28-crash-resume/boundary.md;
line RIMMANDRAKE_RIMMANDRAKE_START_CRASHED_RUNS_AGAIN_AFTER_A).

Instance: Archmagi went down at 11:58 PM PST on 2026-12-27. Two detached runs lay dead until the Conductor resumed each
by hand: their records held `session: None`, and `--resume` refused because no record held the session's cap.

Hermetic: a made-up boot, a temp run-record dir, projects dir, git clones and conductor log; a fake launch, finish,
systemctl, load, queue, gate and ledger reading. Each promise of the page has a check of its name.
"""
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_crash_resume_")
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(TMP, "voids.jsonl")
os.environ["RM_DETACHED_POOL"] = os.path.join(TMP, "pool")
os.environ["RM_HAND_QUEUE_DIR"] = os.path.join(TMP, "hand_queue")
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(TMP, "state", "maturation")     # the landing door sets its own
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402
import left_open_continue as LOC  # noqa: E402
import stop_resume as SR  # noqa: E402

STATE = os.environ["RM_DISPATCHER_STATE"]
BOOT = 1_900_000_000.0          # this boot
END = BOOT - 70                 # the last journal entry of the boot that crashed
NOW = BOOT + 300
PLAN_DIR = os.path.join(TMP, "plan")
PROJECTS = os.path.join(TMP, "projects")
DH.PROJECTS = PROJECTS
REPO = SR.REPO = os.path.join(TMP, "repo")
os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "control.db")       # the real launch asks control for its start
os.environ["RM_CONTROL_TICK_UNIT"], os.environ["RM_CONTROL_MODS"] = "", "Graffiti"
os.environ["RM_CONTROL_CONCEPTS"] = os.path.join(TMP, "concepts")
for _k in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "RM_PICKED_ACCOUNT", "RM_ATTEMPT_ID"):
    os.environ.pop(_k, None)
FAILS = []
N = [0]


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (": " + str(detail)[:700] if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class R:
    def __init__(self, rc=0, out=""):
        self.returncode, self.stdout, self.stderr = rc, out, ""


def systemctl(argv, **kw):
    if argv[:1] != ["systemctl"]:
        return R(1, "")
    return R(0, "active\n" if any("alive" in a for a in argv) else "inactive\n")


def boots(boot=BOOT, older=((END - 90000, END),), why=""):
    return lambda: {"boot": boot, "prev_end": older[-1][1] if older else None, "boots": list(older), "why": why}


def plan(do="normal", at=NOW):
    write(os.path.join(PLAN_DIR, "log.jsonl"), json.dumps({"acted": False, "at": DH.iso(at), "do": do, "live": "a",
                                                          "why": "test"}) + "\n")
    write(os.path.join(PLAN_DIR, "notice.json"), json.dumps({"state": "none", "at": DH.iso(at)}))


def transcript(sid, clone, began, last, prompt=None, ep="sdk-cli"):
    p = os.path.join(DH.project_dir(clone, PROJECTS), sid + ".jsonl")
    write(p, json.dumps({"type": "user", "timestamp": DH.iso(began), "sessionId": sid, "entrypoint": ep,
                         "message": {"role": "user", "content": prompt or DH.SHARED_PROMPT}}) + "\n")
    os.utime(p, (last, last))
    return p


def crashed(name, at=BOOT - 20000, last=END - 800, git=True, session=True, **kw):
    """A run as the crash of 2026-12-27 left it: a shared start, its finish run after the boot, session None."""
    N[0] += 1
    item = kw.pop("item", "ITEM_" + name.upper())
    unit = "rm-detached-bench-%s-%d" % (name, int(at))
    clone = kw.pop("clone", os.path.join(os.environ["RM_DETACHED_POOL"], "clones", item + ".det"))
    os.makedirs(clone, exist_ok=True)
    if git:
        subprocess.run(["git", "init", "-q", clone], check=True)
        write(os.path.join(clone, "src", "RimMandrake", "Utils", "claude_bounded.sh"), "#!/bin/sh\n")
    out = os.path.join(DH.runs_dir(STATE), unit + ".out.json")
    write(out, "")
    src = os.path.join(DH.runs_dir(STATE), unit + ".brief.src.md")
    write(src, "Do the work of %s.\n" % item)
    r = {"unit": unit, "seat": "BENCH", "item": item, "clone": clone, "clone_how": "made " + clone, "model": "opus",
         "max_s": None, "budget_usd": 37.0, "effort": "high", "at": at, "state": STATE, "status": "finished",
         "ended": BOOT + 240, "result": "killed: unknown (- -)", "out": out, "err": out + ".err", "brief_src": src,
         "shared_start": True, "session": None, "env": {"RM_KEPT": "yes", "RM_PICKED_ACCOUNT": "old"}}
    r.update(kw)
    DH.write_record(r, STATE)
    sid = "%08d-aaaa-bbbb-cccc-000000000001" % N[0]
    if session:
        transcript(sid, clone, at + 5, last)
    return unit, sid


class Launcher:
    def __init__(self, refuse=False):
        self.calls, self.refuse = [], refuse

    def __call__(self, seat, item, brief, model, max_s, budget, **kw):
        self.calls.append(dict(kw, seat=seat, item=item, brief=brief, model=model, max_s=max_s, budget=budget,
                               old=[r for r in DH.all_records(STATE) if r["item"] == item]))
        if self.refuse:
            return 2, "REFUSED: a test says no"
        now = kw["now"]
        unit = "rm-detached-bench-again%d-%d" % (len(self.calls), int(now) + len(self.calls))
        DH.write_record({"unit": unit, "seat": seat, "item": item, "clone": kw.get("clone") or "/fresh/clone",
                         "clone_how": "given " + str(kw.get("clone")), "at": now, "status": "running", "state": STATE,
                         "resume_session": kw.get("resume_session"), "budget_usd": budget, "model": model,
                         "out": "/none", "err": "/none", **(kw.get("extra") or {})}, STATE)
        return 0, "DETACHED %s\nclone x" % unit


def fakes(**kw):
    d = {"boot": boots(), "load": lambda: {"load1": 1.0, "load5": 1.0, "load15": 1.0, "cores": 32},
         "line": lambda cores: (32.0, 1.0, None), "queue": lambda: [], "gate": lambda rec, item: (None, None),
         "closed": lambda item: False, "busy": lambda clone: False, "cutoff": 0,
         "finish": lambda unit: (1, "no finish expected")}
    d.update(kw)
    return d


def sweep(L, now=NOW, **kw):
    return SR.sweep(now=now, root=STATE, plan_dir=PLAN_DIR, acct_log=os.path.join(TMP, "none.jsonl"), repo=REPO,
                    projects=PROJECTS, launch_fn=L, runner=systemctl, cutoff=0, crash=fakes(**kw))


def scan(now=NOW, **kw):
    return {x["unit"]: x for x in SR.scan(now=now, root=STATE, plan_dir=PLAN_DIR, acct_log=os.path.join(TMP, "none.jsonl"),
                                          repo=REPO, projects=PROJECTS, runner=systemctl, cutoff=0, crash=fakes(**kw))}


def clean():
    shutil.rmtree(STATE, True)
    shutil.rmtree(PROJECTS, True)
    shutil.rmtree(os.path.join(TMP, "pool"), True)
    os.makedirs(DH.runs_dir(STATE), exist_ok=True)
    plan()


def t_a_crashed_run_is_resumed_in_its_own_session_and_clone():
    name = "a-crashed-run-is-resumed-in-its-own-session-and-clone"
    clean()
    unit, sid = crashed("one", direct="the one line", why_chosen="a hand's choice", game_mods=["Kept"], despite_off="once")
    clone = DH.read_record(unit, STATE)["clone"]
    write(os.path.join(clone, "half_done.txt"), "unpublished work")
    L = Launcher()
    out = sweep(L)
    c = L.calls[0] if L.calls else {}
    check(name + ": one launch", len(L.calls) == 1 and out and out[0]["act"] == "resumed", out)
    if not L.calls:
        return
    check(name + ": the session of the clone's transcript, though the record holds None", c["resume_session"] == sid, c)
    check(name + ": its own clone, with its unpublished work", c["clone"] == clone and os.path.isfile(
        os.path.join(clone, "half_done.txt")), c["clone"])
    check(name + ": the first model, budget, time limit and seat", (c["model"], c["budget"], c["max_s"], c["seat"]) ==
          ("opus", 37.0, "none", "BENCH"), c)
    e = c.get("extra") or {}
    check(name + ": it stays a direct line with its effort and mods", e.get("direct") == "the one line"
          and e.get("effort") == "high" and e.get("game_mods") == ["Kept"] and "despite_off" not in e, e)
    check(name + ": its environment, less the account that was picked", c["env"] == {"RM_KEPT": "yes"}, c["env"])
    check(name + ": the launch finds the clone held by no run", all(r.get("returned") for r in c["old"]), c["old"])
    b = c["brief"].lower()
    check(name + ": the note says a crash, the same session, and the clone", "crash" in b and "same session" in b
          and clone.lower() in b, c["brief"])
    check(name + ": the note states no spend", not any(w in b for w in ("$", "usd", "budget", "spend", "remain")), c["brief"])
    new = DH.read_record(DH.read_record(unit, STATE)["resumed_by"], STATE)
    check(name + ": the new run owns the pool clone, so its return gives it back", DH.owns_clone(new)
          and new["resumed_from"] == unit, new)


def t_a_crashed_run_is_resumed_once_for_each_boot():
    name = "a-crashed-run-is-resumed-once-for-each-boot"
    clean()
    unit, sid = crashed("two")
    L = Launcher()
    sweep(L)
    sweep(L, now=NOW + 300)
    sweep(L, now=NOW + 4000)
    check(name + ": later passes of the boot start nothing", len(L.calls) == 1, len(L.calls))
    new = DH.read_record(unit, STATE)["resumed_by"]
    # the next crash kills the resumed run: it is resumed from its own record
    b2 = BOOT + 50000
    rec = DH.read_record(new, STATE)
    p = DH.find_transcript(sid, PROJECTS)
    os.utime(p, (b2 - 200, b2 - 200))
    L2 = Launcher()
    plan(at=b2 + 300)
    out = SR.sweep(now=b2 + 300, root=STATE, plan_dir=PLAN_DIR, acct_log="/none", repo=REPO, projects=PROJECTS, launch_fn=L2,
                   runner=systemctl, cutoff=0, crash=fakes(
                       boot=boots(b2, ((END - 90000, END), (BOOT, b2 - 100))),
                       finish=lambda u: (DH.write_record(dict(DH.read_record(u, STATE), status="finished", ended=b2 + 290,
                                                              result="killed: unknown (- -)"), STATE), (0, "ok"))[1]))
    check(name + ": the next crash resumes the resumed run, once", len(L2.calls) == 1 and out[0]["unit"] == new
          and L2.calls[0]["resume_session"] == sid and L2.calls[0]["clone"] == rec["clone"], (out, len(L2.calls)))


def t_a_run_whose_finish_never_ran_is_finished_as_killed_first():
    name = "a-run-whose-finish-never-ran-is-finished-as-killed-first"
    clean()
    unit, sid = crashed("three", status="running", session=True)
    rec = DH.read_record(unit, STATE)
    for k in ("ended", "result"):
        rec.pop(k)
    DH.write_record(rec, STATE)
    lock = os.path.join(rec["clone"], ".git", "index.lock")
    write(lock, "")
    os.utime(lock, (BOOT - 5, BOOT - 5))        # after the last journal entry, before the boot
    seen = []

    def fin(u):
        seen.append((u, os.path.exists(lock)))
        DH.write_record(dict(DH.read_record(u, STATE), status="finished", ended=NOW, result="killed: unknown (- -)"), STATE)
        return 0, "finish exit 0"
    L = Launcher()
    sweep(L, finish=fin)
    check(name + ": finished once, then resumed", [u for u, _ in seen] == [unit] and len(L.calls) == 1, (seen, len(L.calls)))
    check(name + ": the git lock that the dead run left is gone before its finish publishes", seen and not seen[0][1], seen)
    clean()
    unit, sid = crashed("threeb", status="running")
    L = Launcher()
    out = sweep(L, finish=lambda u: (1, "NOT FINISHED"))
    check(name + ": a finish that fails starts nothing and is said", not L.calls and out and "NOT FINISHED" in out[0]["why"], out)
    attempts = DH.read_record(unit, STATE).get("resume_attempts")
    check(name + ": a failed finish counts as one refused try", attempts == 1, attempts)


def t_a_run_that_was_stopped_or_ended_is_never_resumed():
    name = "a-run-that-was-stopped-or-ended-is-never-resumed"
    clean()
    crashed("ok", result="success (exited 0)", ended=END - 500)
    crashed("stop", result="killed: killed by pipe stop --kill (ct_1): drain")
    crashed("hand", result="killed: signal (killed TERM)", ended=END - 4000)      # a hand's kill in the boot before
    unit, _ = crashed("wrote")
    write(DH.read_record(unit, STATE)["out"], json.dumps({"type": "result", "subtype": "success", "result": "done",
                                                          "is_error": False}))
    crashed("young", at=BOOT + 50, ended=BOOT + 200)       # launched and killed in this boot
    L = Launcher()
    out = sweep(L)
    check(name, not L.calls and not out, out)
    clean()
    unit, _ = crashed("void")
    out = sweep(L, gate=lambda rec, item: ("voided", "the run is voided"))
    check(name + ": a voided run", not L.calls and out[0]["act"] == "skip", out)
    clean()
    unit, _ = crashed("shut")
    out = sweep(L, closed=lambda item: True)
    check(name + ": a run whose line or item is closed", not L.calls and out[0]["act"] == "closed", out)
    asked = []
    out = sweep(L, now=NOW + 300, closed=lambda item: asked.append(item) or True)
    check(name + ": the closed line is read once, not at each pass (6 s of ledger replay)", not asked and not out, (asked, out))


def t_a_run_a_hand_resumed_is_never_started_again():
    name = "a-run-a-hand-resumed-is-never-started-again"
    clean()
    unit, sid = crashed("hand", item="ITEM_FIRST_NAME")
    other, _ = crashed("handnew", item="ITEM_OTHER_NAME", at=BOOT + 600, status="running", session=False, resume_session=sid)
    L = Launcher()
    out = sweep(L, now=BOOT + 900)
    check(name + ": the same session under another name", not L.calls and DH.read_record(unit, STATE).get("resumed_by") == other, out)
    clean()
    unit, sid = crashed("hq")
    out = sweep(L, queue=lambda: [{"id": "e1", "item": None, "key": "direct: x", "argv": ["launch", "--resume", sid]}])
    check(name + ": the hand queue holds its session", not L.calls and out[0]["act"] == "wait" and "hand queue" in out[0]["why"], out)
    out = sweep(L, queue=lambda: [{"id": "e2", "item": "ITEM_HQ", "key": "ITEM_HQ", "argv": ["launch", "--host", "elsewhere"]}])
    check(name + ": the hand queue holds its item", not L.calls and out[0]["act"] == "wait", out)


def t_a_crash_resume_obeys_the_load_line_and_the_hand_queue():
    name = "a-crash-resume-obeys-the-load-line-and-the-hand-queue"
    clean()
    unit, sid = crashed("load")
    L = Launcher()
    out = sweep(L, load=lambda: {"load1": 40.0, "load5": 1.0, "load15": 1.0, "cores": 32})
    check(name + ": over the line it waits", not L.calls and out[0]["act"] == "wait" and "load" in out[0]["why"], out)
    out = sweep(L, queue=lambda: [{"id": "e9", "item": "ITEM_ELSE", "key": "ITEM_ELSE", "argv": ["launch"]}])
    check(name + ": a hand launch that waits for room goes first", not L.calls and "e9" in out[0]["why"], out)
    here = SR.machine_here()
    away = "Archmagi" if here == "stevedesktop" else "Guardian"
    out = sweep(L, queue=lambda: [{"id": "e8", "item": "ITEM_ELSE", "key": "ITEM_ELSE", "argv": ["launch", "--host", here]}])
    check(name + ": a hand launch pinned to this machine goes first", not L.calls and "e8" in out[0]["why"], out)
    out = sweep(L, queue=lambda: [{"id": "e7", "item": "ITEM_ELSE", "key": "ITEM_ELSE", "argv": ["launch", "--host=" + away]}])
    check(name + ": with room it starts, past a launch pinned to the other machine", len(L.calls) == 1, out)
    clean()
    crashed("blindfig")
    L, real = Launcher(), SR.load_figures

    def unreadable():
        raise RuntimeError("the store is locked")
    SR.load_figures = unreadable
    try:
        out = sweep(L)
    finally:
        SR.load_figures = real
    check(name + ": settings that cannot be read hold this run only, and are said", not L.calls and out[0]["act"] == "wait"
          and "the store is locked" in out[0]["why"], out)
    clean()
    for i in range(4):
        crashed("many%d" % i)
    L = Launcher()
    per = SR.load_figures()[0]
    out = sweep(L, load=lambda: {"load1": 32.0 - 2 * per - 0.5, "load5": 0.0, "load15": 0.0, "cores": 32})
    check(name + ": each start counts before the load average shows it", len(L.calls) == 3, (len(L.calls), out))


def t_a_run_long_silent_before_the_crash_is_not_resumed():
    name = "a-run-long-silent-before-the-crash-is-not-resumed"
    clean()
    unit, _ = crashed("silent", at=END - 80000, last=END - SR.CRASH_QUIET_S - 100)
    L = Launcher()
    out = sweep(L)
    check(name, not L.calls and out[0]["act"] == "skip" and "sign of life" in out[0]["why"], out)
    clean()     # the transcript is newer than the journal's last entry (1 crash of 5), and the machine was down for 4 h
    down = ((END - 100000 - 14400, END - 14400),)
    unit, _ = crashed("newer", at=END - 50000, last=END - 14400 + 30)
    out = sweep(L, boot=boots(older=down))
    check(name + ": a sign after the last journal entry belongs to the boot that crashed", len(L.calls) == 1, out)
    L = Launcher()
    clean()
    crashed("early", ended=BOOT - 40000)
    out = sweep(L, cutoff=BOOT - 30000, boot=boots(older=(), why="no previous boot"))
    check(name + ": an old end is no crash to look for, journal or not", not out, out)
    clean()
    crashed("old")
    out = sweep(L, cutoff=BOOT + 10)
    check(name + ": a crash from before this program was handled by hand", not L.calls and not out, out)
    clean()
    crashed("nojournal", last=BOOT - 900)
    out = sweep(L, boot=boots(older=(), why="the journal could not be read (test)"))
    check(name + ": with no journal the boot itself is the end", len(L.calls) == 1, out)
    clean()
    crashed("noboot")
    L = Launcher()
    out = sweep(L, boot=boots(boot=None, older=(), why="no btime line"))
    check(name + ": an unreadable boot starts nothing and says so", not L.calls and "no btime line" in str(out), out)


def t_no_headroom_parks_and_a_second_boot_does_not_lose_the_run():
    name = "no-headroom-parks-and-a-second-boot-does-not-lose-the-run"
    clean()
    unit, sid = crashed("park", restart_kill="launched before this machine's boot")
    plan(do="stop")
    L = Launcher()
    out = sweep(L)
    check(name + ": parked", not L.calls and out[0]["act"] == "park", out)
    b2 = BOOT + 40000
    plan(at=b2 + 100)
    out = sweep(L, now=b2 + 200, boot=boots(b2, ((END - 90000, END), (BOOT, b2 - 60))))
    check(name + ": resumed after the next boot", len(L.calls) == 1 and L.calls[0]["resume_session"] == sid, out)


def t_a_clone_that_is_gone_or_broken_gets_a_fresh_one():
    name = "a-clone-that-is-gone-or-broken-gets-a-fresh-one"
    clean()
    unit, sid = crashed("gone")
    clone = DH.read_record(unit, STATE)["clone"]
    shutil.rmtree(clone)
    L = Launcher()
    sweep(L)
    check(name + ": gone", len(L.calls) == 1 and L.calls[0]["clone"] is None and L.calls[0]["resume_session"] == sid,
          L.calls and L.calls[0]["clone"])
    clean()
    unit, sid = crashed("broken")
    clone = DH.read_record(unit, STATE)["clone"]
    write(os.path.join(clone, ".git", "HEAD"), "\0\0\0")
    L = Launcher()
    sweep(L)
    check(name + ": broken by the crash: the note names where the old one stands", len(L.calls) == 1
          and L.calls[0]["clone"] is None and clone in L.calls[0]["brief"]
          and not DH.read_record(unit, STATE).get("returned"), L.calls)
    clean()
    unit, sid = crashed("busy")
    L = Launcher()
    out = sweep(L, busy=lambda c: True)
    check(name + ": a process works in it: wait", not L.calls and out[0]["act"] == "wait", out)
    clean()
    unit, sid = crashed("lent", clone=os.path.join(TMP, "lent_clone"), clone_how="given x", returned=BOOT + 260)
    L = Launcher()
    sweep(L)
    new = DH.read_record(DH.read_record(unit, STATE).get("resumed_by") or "none", STATE) or {}
    check(name + ": a clone that a hand gave is the hand's: used again and never owned", len(L.calls) == 1
          and L.calls[0]["clone"] == os.path.join(TMP, "lent_clone") and not DH.owns_clone(new), new)
    clean()
    unit, sid = crashed("back", returned=BOOT + 260, bundle="/bundles/x")
    L = Launcher()
    sweep(L)
    check(name + ": given back already: a fresh clone and the bundle named", len(L.calls) == 1
          and L.calls[0]["clone"] is None and "/bundles/x" in L.calls[0]["brief"], L.calls)


def t_the_real_launch_takes_the_clone_that_the_resume_hands_it():
    name = "the-real-launch-takes-the-clone-that-the-resume-hands-it"
    taken = []

    def take(item, runner=None, name=None, **kw):
        d = os.path.join(DH.pool_root(), "clones", name or item + ".det")
        write(os.path.join(d, "src", "RimMandrake", "Utils", "claude_bounded.sh"), "#!/bin/sh\n")
        taken.append(d)
        return d, "made " + d
    real, DH.take_clone = DH.take_clone, take
    try:
        for what, how, prior in (("its own pool clone", "made ", False), ("a clone that a hand gave", "given ", False),
                                 ("a given clone that an earlier run's return kept", "given ", True)):
            clean()
            unit, sid = crashed("real")
            rec = DH.read_record(unit, STATE)
            clone, item = rec["clone"], rec["item"]
            DH.write_record(dict(rec, clone_how=how + clone), STATE)
            write(os.path.join(clone, "half_done.txt"), "unpublished")
            if prior:
                DH.write_record({"unit": "rm-detached-bench-prior-1", "seat": "BENCH", "item": item, "clone": clone,
                                 "clone_how": "made " + clone, "status": "finished", "result": "success (exited 0)",
                                 "at": rec["at"] - 9000, "ended": rec["at"] - 5000, "budget_usd": 5.0, "out": "/none",
                                 "err": "/none", "return_steps": ["KEPT: a process is working in it"]}, STATE)
            calls = []

            def runner(argv, **kw):
                calls.append(list(argv))
                return subprocess.CompletedProcess(argv, 0, json.dumps({"event": "file", "id": item})
                                                   if argv[:2] == ["git", "grep"] else
                                                   "inactive" if argv[:1] == ["systemctl"] else "", "")
            out = sweep(lambda seat, it, brief, *a, **kw: DH.launch(seat, it, brief, *a, runner=runner, known={item}, **kw))
            new = DH.read_record(out[0].get("new") or "none", STATE) or {}
            starts = [c for c in calls if c[0].endswith("systemd-run")]
            check(name + ": " + what, out[0]["act"] == "resumed" and new.get("clone") == clone and not taken
                  and os.path.isfile(os.path.join(clone, "half_done.txt")), (out, new.get("clone"), taken))
            check(name + ": %s: one unit, the session, the cap and the owner" % what, len(starts) == 1
                  and new.get("resume_session") == sid and new.get("budget_usd") == 37.0
                  and DH.owns_clone(new) == (how == "made "), (len(starts), new))
    finally:
        DH.take_clone = real


def t_a_refused_resume_leaves_the_record_as_it_was():
    name = "a-refused-resume-leaves-the-record-as-it-was"
    clean()
    unit, sid = crashed("ref")
    out = sweep(Launcher(refuse=True))
    rec = DH.read_record(unit, STATE)
    check(name, out[0]["act"] == "refused_launch" and not rec.get("returned") and rec["resume_attempts"] == 1
          and "a test says no" in rec["resume_last_refusal"], (out, rec))
    L = Launcher()
    sweep(L, now=NOW + 300)
    check(name + ": the next pass tries again in the same clone", len(L.calls) == 1 and L.calls[0]["clone"] == rec["clone"], L.calls)


def t_finish_keeps_the_session_and_says_who_resumes():
    name = "finish-keeps-the-session-and-says-who-resumes"
    clean()
    unit, sid = crashed("fin", status="running", direct="a line", session=False)
    rec = DH.read_record(unit, STATE)
    rec["session"] = sid
    for k in ("ended", "result"):
        rec.pop(k)
    DH.write_record(rec, STATE)
    transcript(sid, rec["clone"], rec["at"] + 5, END - 30)
    calls = []

    def runner(argv, **kw):
        calls.append(list(argv))
        return R(0, "PUBLISHED abcdef1234567")
    DH.finish(unit, now=NOW, env={}, runner=runner, item_reader=lambda c, i: {"state": "proposed", "notes": []},
              waker=lambda *a: None, plan_gates={"boot": boots()})
    rec = DH.read_record(unit, STATE)
    note = next((a[a.index("--text") + 1] for a in calls if "note" in a and "--text" in a), "")
    check(name + ": the session named at launch stays on the record", rec.get("session") == sid, rec.get("session"))
    check(name + ": a resume by hand finds the first cap", DH.earlier_cap(sid, STATE) == (37.0, unit), DH.earlier_cap(sid, STATE))
    for what, text in (("the item note", note), ("the Conductor's line", str(rec.get("conductor_text")))):
        check(name + ": %s names stop_resume.py and no hand relaunch" % what, "stop_resume.py resumes it" in text
              and "Do not relaunch it by hand" in text and "nothing relaunches it" not in text, text)
    check(name + ": no second starter", not rec.get("continue_plan") and not any(
        "continue" in s and "kicked" in s for s in rec.get("steps") or []), rec.get("steps"))


    ln = {k: SR.crash_line(dict(rec, status="running", result=None, **v), boots()()) for k, v in (
        ("bundle", {"env": {"RM_WORK_BUNDLE": "WB-x"}}), ("silent", {"at": 0, "clone": "/none"}))}
    check(name + ": a bundle's run and a long silent run are not promised", not ln["bundle"][0] and not ln["silent"][0]
          and "not resumed by itself" in ln["silent"][1], ln)
    write(os.path.join(STATE, "maturation", "state.json"), json.dumps({"mods": {"M": {"ingame_auto": [{"unit": unit}]}}}))
    got = SR.crash_line(rec, boots()())
    check(name + ": a run in the tick's books is the tick's", not got[0] and "tick retries it" in got[1], got)
    os.remove(os.path.join(STATE, "maturation", "state.json"))
    for what, w in (("closed", {"closed": lambda item: True}), ("voided", {"gate": lambda r, i: ("voided", "the run is voided")})):
        got = SR.crash_line(rec, boots()(), world=fakes(**w))
        check(name + ": a %s run is not promised" % what, not got[0] and what in got[1], got)


def t_left_open_continue_starts_no_run_that_a_restart_killed():
    name = "left-open-continue-starts-no-run-that-a-restart-killed"
    clean()
    unit, sid = crashed("loc")
    p = LOC.plan(DH.read_record(unit, STATE), {"state": "claimed", "notes": []}, {}, now=NOW,
                 gates={"boot": boots()})
    check(name, p.get("act") == "none" and "stop_resume.py" in p.get("why", ""), p)


def t_boot_facts_lists_the_earlier_boots():
    name = "boot-facts-lists-the-earlier-boots"
    j = [{"index": -2, "first_entry": 1e12, "last_entry": 2e12}, {"index": -1, "first_entry": 3e12, "last_entry": 4e12},
         {"index": 0, "first_entry": 5e12, "last_entry": 6e12}]
    b = DH.boot_facts(runner=lambda *a, **k: R(0, json.dumps(j)))
    check(name, b.get("boots") == [(1e6, 2e6), (3e6, 4e6)] and b["prev_end"] == 4e6, b)


def main():
    import control as C
    os.makedirs(os.environ["RM_CONTROL_CONCEPTS"], exist_ok=True)
    C.init()
    for f in (t_a_crashed_run_is_resumed_in_its_own_session_and_clone, t_a_crashed_run_is_resumed_once_for_each_boot,
              t_a_run_whose_finish_never_ran_is_finished_as_killed_first, t_a_run_that_was_stopped_or_ended_is_never_resumed,
              t_a_run_a_hand_resumed_is_never_started_again, t_a_crash_resume_obeys_the_load_line_and_the_hand_queue,
              t_a_run_long_silent_before_the_crash_is_not_resumed,
              t_no_headroom_parks_and_a_second_boot_does_not_lose_the_run,
              t_a_clone_that_is_gone_or_broken_gets_a_fresh_one, t_a_refused_resume_leaves_the_record_as_it_was,
              t_the_real_launch_takes_the_clone_that_the_resume_hands_it,
              t_finish_keeps_the_session_and_says_who_resumes, t_left_open_continue_starts_no_run_that_a_restart_killed,
              t_boot_facts_lists_the_earlier_boots):
        try:
            f()
        except Exception as e:  # noqa: BLE001  a promise whose code is absent is a failure, not a stop of the rest
            check(f.__name__[2:].replace("_", "-"), False, "%s: %s" % (type(e).__name__, e))
    print("%s: %d failure(s)" % ("FAILED" if FAILS else "ALL PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
