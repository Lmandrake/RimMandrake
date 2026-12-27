#!/usr/bin/env python3
"""selftest_list_effect.py - outcome checks on list items, and the tick that closes what already passes.

Item RIMMANDRAKE_BUILD_LIST_OUTCOME_CHECKS_SEVEN_DONE_NEVER_CLOSED; page design/specs/2026-11-22-list-outcome-checks/
boundary.md (each t_ function is one promise of it). Why: 7 of the 48 Conductor debts in the census of 2026-11-22 were
done and never closed.

Offline: a throwaway ledger (RIMFLOW_LEDGER / RIMFLOW_ITEMS), a throwaway check root and git repo, a throwaway control
store and pause file, a throwaway state dir. The real `cli.py` runs as a subprocess against the throwaway ledger.
Written before the code; seen failing on the base (list_effect.py absent, `file --effect` unknown).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLI = os.path.join(HERE, "cli.py")
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"

FAILS = []
X = {}


def chk(fn, what):
    try:
        cond = fn()
    except Exception as e:  # noqa: BLE001
        cond, what = False, "%s (raised %s: %s)" % (what, type(e).__name__, str(e)[:300])
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def LE():
    import list_effect
    return list_effect


def page(name, text):
    p = os.path.join(X["root"], name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


def cli(*args, seat="BENCH"):
    env = dict(os.environ)
    for k in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID", "RM_ROLE_UNIT"):
        env.pop(k, None)
    env["RIMFLOW_SEAT"] = seat
    r = subprocess.run([sys.executable, CLI] + list(args), cwd=REPO, env=env, capture_output=True, text=True,
                       timeout=180, stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout + r.stderr


def events():
    import model as LM
    LM.EVENTS = os.environ["RIMFLOW_LEDGER"]
    return LM.read()


def world():
    import model as LM
    LM.EVENTS = os.environ["RIMFLOW_LEDGER"]
    LM.ITEMS = os.environ["RIMFLOW_ITEMS"]
    LM.CLOSED = os.path.join(LM.ITEMS, "closed")
    return LM.replay()


def file_item(iid, effect=None, extra=()):
    args = ["file", iid, "--for", "BENCH", "--title", "t " + iid, "--why", "selftest"]
    if effect:
        args += ["--effect", effect]
    return cli(*(args + list(extra)))


def no_hand(*_a, **_k):
    raise AssertionError("this beat must not close")


def calls():
    out = []

    def close(iid, text, why, publish):
        out.append((iid, text))
        return 0, "closed"
    return out, close


# ---- the promises -------------------------------------------------------------------------------------------------

def t_parse_reads_three_forms_and_never_raises():
    L = LE()
    chk(lambda: L.parse("path-has:a/b.md::x y") == {"kind": "path-has", "path": "a/b.md", "text": "x y"},
        "parse path-has gives its path and text")
    chk(lambda: L.parse("path-lacks:a.md::(open)")["kind"] == "path-lacks", "parse path-lacks")
    chk(lambda: L.parse("cmd:grep -q x a.md") == {"kind": "cmd", "cmd": "grep -q x a.md"}, "parse cmd gives the command")
    for bad in ("", None, "looks-done", "path-has:a.md", "path-has:a.md::", "path-has:/etc/passwd::x",
                "path-has:../x.md::y", "cmd:", "cmd:   ", 42):
        chk(lambda b=bad: L.parse(b)["kind"] == "unreadable" and bool(L.parse(b)["why"]),
            "parse %r is unreadable with a reason, no exception" % (bad,))


def t_holds_keeps_could_not_look_apart_from_fails():
    L = LE()
    r = X["root"]
    page("p.md", "alpha\nbeta (open question)\n")
    chk(lambda: L.holds("path-has:p.md::alpha", r) == "holds", "path-has holds when the text is there")
    chk(lambda: L.holds("path-has:p.md::gamma", r) == "fails", "path-has fails when it is not")
    chk(lambda: L.holds("path-has:none.md::x", r) == "fails", "path-has on a missing page fails")
    chk(lambda: L.holds("path-lacks:p.md::(open question)", r) == "fails", "path-lacks fails while the text is there")
    chk(lambda: L.holds("path-lacks:p.md::gamma", r) == "holds", "path-lacks holds when it is gone")
    chk(lambda: L.holds("path-lacks:none.md::x", r) == "unmeasured", "path-lacks on a missing page is unmeasured")
    os.makedirs(os.path.join(r, "adir"), exist_ok=True)
    chk(lambda: L.holds("path-has:adir::x", r) == "unmeasured", "a path that is a folder is unmeasured")
    chk(lambda: L.holds("cmd:true", r) == "holds" and L.holds("cmd:false", r) == "fails", "cmd: exit 0 holds, 1 fails")
    chk(lambda: L.holds("cmd:exit 2", r) == "unmeasured", "cmd: exit 2 is unmeasured, not fails")
    chk(lambda: L.holds("cmd:/no/such/program-xyz", r) == "unmeasured", "cmd: a program that cannot start is unmeasured")
    chk(lambda: L.run("cmd:sleep 5", r, timeout=0.5)[0] == "unmeasured", "cmd: past its deadline is unmeasured")
    chk(lambda: L.holds("cmd:test -f p.md", r) == "holds", "cmd: runs from the root it is given")
    # OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ, third episode (2026-11-26): the list_dispatch tick has a bare
    # PATH, so a `cmd:python.exe ...` check exited 127 (unmeasured) and held the item. The runner adds the Windows dirs.
    import glob as _glob
    if os.path.exists("/proc/sys/fs/binfmt_misc/WSLInterop") and _glob.glob(
            "/mnt/c/Users/*/AppData/Local/Microsoft/WindowsApps/python.exe"):
        with patch.dict(os.environ, {"PATH": "/usr/bin:/bin"}):
            chk(lambda: L.holds("cmd:command -v python.exe", r) == "holds",
                "cmd: python.exe is found on a bare tick PATH (the Windows dirs are added)")
    chk(lambda: "/mnt/c/Windows/System32" in L.cmd_path("/usr/bin:/bin", wsl=True, isdir=lambda d: True,
                                                        globber=lambda g: ["/mnt/c/Users/x/WindowsApps"])
        .split(":") and L.cmd_path("/usr/bin:/bin", wsl=False) == "/usr/bin:/bin",
        "cmd_path adds the Windows dirs on WSL only, each once")
    chk(lambda: L.holds("nonsense", r) == "unmeasured", "an unreadable check is unmeasured")
    v, out = L.run("cmd:echo hello-out; exit 1", r)
    chk(lambda: v == "fails" and "hello-out" in out, "run returns the command's output beside its verdict")


def t_a_cmd_check_leaves_no_temp_files():
    # RIMMANDRAKE_BOUND_SCRATCH_REAP_RUN_THAT_GREW_FOUR_MIN_TO_TWO_HOURS: two acceptance scripts run as checks every
    # beat left 13 git repos each in /tmp; 3,800 piled up and the hourly reaper ran 2 h archiving them one by one.
    L = LE()
    r = X["root"]
    runs = os.environ["RM_RUN_TMP_ROOT"]
    make = ("cmd:python3 -c \"import tempfile, subprocess; d = tempfile.mkdtemp(); "
            "subprocess.run(['git', 'init', '-q', d], check=True); open(d + '/a.py', 'w').write('x'); "
            "print('MADE=' + d)\"")
    for tail, want in (("", "holds"), ("; exit 1", "fails"), ("; exit 3", "unmeasured")):
        v, out = L.run(make + tail, r)
        made = [ln[5:] for ln in out.splitlines() if ln.startswith("MADE=")]
        chk(lambda: v == want and len(made) == 1, "the check that makes a temp repo reads %s (%s)" % (want, v))
        chk(lambda: made and made[0].startswith(runs + os.sep), "a %s check's tempfile is under the per-run tmp root, "
            "not /tmp (%r)" % (want, made))
        chk(lambda: made and not os.path.exists(made[0]), "a %s check's temp repo is gone when it ends" % want)
    v, out = L.run("cmd:python3 -c \"import tempfile, time; print('MADE=' + tempfile.mkdtemp(), flush=True); "
                   "time.sleep(5)\"", r, timeout=1)  # budget: fixture
    chk(lambda: v == "unmeasured", "a check past its deadline is unmeasured")
    left = lambda: [n for n in (os.listdir(runs) if os.path.isdir(runs) else []) if not n.startswith(".")]  # noqa: E731
    chk(lambda: not left(), "no check's tmp dir is left under the per-run root after a timeout (%r)" % left())


def t_a_cmd_check_finds_a_windows_program_off_a_bare_path():
    # OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ: a timer's shell has no Windows dir on PATH, so `python.exe
    # live_x.py` exited 127 ("command not found") and held two ready tickets for 6 passes. Here a fake Windows dir.
    L = LE()
    r = X["root"]
    win = os.path.join(X["root"], "winapps")
    os.makedirs(win, exist_ok=True)
    exe = os.path.join(win, "fakewin.exe")
    with open(exe, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\necho fakewin-ran\nexit ${FAKEWIN_RC:-0}\n")
    os.chmod(exe, 0o755)
    with patch.dict(os.environ, {"PATH": "/usr/bin:/bin"}), patch.object(L, "WSL_FLAG", exe), \
            patch.object(L, "WIN_DIRS", (win,)), patch.object(L, "WIN_APPS_GLOB", os.path.join(win, "none-*")):
        v, out = L.run("cmd:fakewin.exe", r)
        chk(lambda: v == "holds" and "fakewin-ran" in out,
            "a cmd: check finds a program that lives in a Windows dir off a bare PATH (%s: %s)" % (v, out[:80]))
        chk(lambda: L.run("cmd:FAKEWIN_RC=1 fakewin.exe", r)[0] == "fails",
            "a Windows program's own exit 1 still reads fails")
        chk(lambda: L.run("cmd:FAKEWIN_RC=2 fakewin.exe", r)[0] == "unmeasured",
            "a Windows program's own exit 2 still reads unmeasured")
        v, out = L.run("cmd:no-such-program-xyz", r)
        chk(lambda: v == "unmeasured" and "exit 127" in out, "a program found nowhere still reads unmeasured (exit 127)")
        chk(lambda: os.environ["PATH"] == "/usr/bin:/bin", "the beat's own PATH is not changed by the check")
    with patch.dict(os.environ, {"PATH": "/usr/bin:/bin:" + win}), patch.object(L, "WSL_FLAG", exe), \
            patch.object(L, "WIN_DIRS", (win,)), patch.object(L, "WIN_APPS_GLOB", os.path.join(win, "none-*")):
        seen = L.run("cmd:echo $PATH", r)[1]
        chk(lambda: seen.split(":").count(win) == 1, "a Windows dir already on PATH is not added twice")


def t_a_cmd_check_that_names_this_machine_over_ssh_runs_here():
    # OPS_DISK_DRAIN_XPPR_XYMP: its check is `ssh mandrake@archmagi-wsl '...'`; the lane runs on Archmagi, whose
    # Tailscale SSH refuses a connection to itself, so the check read unmeasured (exit 255) on every tick.
    L = LE()
    r = X["root"]
    d = os.path.join(X["root"], "sshbin")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "ssh"), "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\necho REAL-SSH \"$@\"\nexit 255\n")
    os.chmod(os.path.join(d, "ssh"), 0o755)
    me = "ssh -o BatchMode=yes -o ConnectTimeout=5 mandrake@archmagi-wsl "
    with patch.dict(os.environ, {"PATH": d + ":" + os.environ["PATH"], "RM_LIVE_HOSTNAME": "Archmagi"}):
        chk(lambda: L.run("cmd:ssh mandrake@archmagi-wsl 'test $(echo a7 | tr -dc 0-9) -ge 7'", r)[0] == "holds",
            "on Archmagi, a check that asks Archmagi over ssh runs here and holds")
        chk(lambda: L.run("cmd:" + me + "'test 1 -ge 7'", r)[0] == "fails", "its exit 1 reads fails, ssh options or not")
        chk(lambda: L.run("cmd:ssh archmagi-wsl exit 3", r)[0] == "unmeasured", "its exit 3 reads unmeasured")
        v, out = L.run("cmd:ssh mandrake@archmagi-wsl pwd", r)
        chk(lambda: v == "holds" and out == os.path.expanduser("~"), "it runs from the home folder, as ssh does (%s)" % out)
        chk(lambda: "REAL-SSH mandrake@stevedesktop-wsl" in L.run("cmd:ssh mandrake@stevedesktop-wsl hostname", r)[1],
            "a check that asks the other machine still goes over ssh")
        chk(lambda: L.run("cmd:ssh mandrake@archmagi-wsl", r)[0] == "unmeasured", "an ssh with no command never holds")
    with patch.dict(os.environ, {"PATH": d + ":" + os.environ["PATH"], "RM_LIVE_HOSTNAME": "SteveDesktop"}):
        chk(lambda: "REAL-SSH mandrake@archmagi-wsl" in L.run("cmd:ssh mandrake@archmagi-wsl hostname", r)[1],
            "off Archmagi, the same check goes over ssh")


def t_a_check_read_from_an_unpublished_file_is_refused_at_attach():
    # RIMMANDRAKE_BOUND_SCRATCH_REAP_RUN_THAT_GREW_FOUR_MIN_TO_TWO_HOURS: the check named an existing selftest that the
    # shaper had edited in its clone. It failed there, held on origin's copy, and list_dispatch closed the item 19 min
    # before the fix existed.
    L = LE()
    d = os.path.join(os.path.dirname(X["root"]), "pubrepo")
    os.makedirs(d)
    e = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    import time_budget

    def g(*a):
        subprocess.run(["git", "-C", d] + list(a), check=True, capture_output=True, env=e, timeout=time_budget.CALL_S)
    w = lambda n, rc: open(os.path.join(d, n), "w").write("import sys\nsys.exit(%d)\n" % rc)  # noqa: E731
    g("init", "-q", "-b", "main")
    w("chk.py", 0)
    g("add", "chk.py")
    g("commit", "-qm", "c")
    g("update-ref", "refs/remotes/origin/main", "HEAD")
    w("chk.py", 1)
    seen, why = L.attach_gate("cmd:python3 chk.py", d)
    chk(lambda: seen is None and "chk.py" in (why or "") and "origin/main" in why,
        "a check that fails only on its edited, unpublished file is refused, naming it (%r)" % (why,))
    chk(lambda: "Path to pass" in (why or ""), "the refusal carries its path to pass")
    g("commit", "-qam", "local")
    chk(lambda: L.attach_gate("cmd:python3 chk.py", d)[0] is None, "committed but not on origin/main is refused too")
    w("new_chk.py", 1)
    seen, why = L.attach_gate("cmd:python3 new_chk.py > /dev/null 2>&1", d)
    chk(lambda: seen and seen["verdict"] == "fails", "a check in a new file (absent on origin: unmeasured there) is "
        "accepted (%r)" % (why,))
    seen, why = L.attach_gate("cmd:python3 chk.py;", d)
    chk(lambda: seen is None and "chk.py" in (why or ""), "a name next to shell punctuation (chk.py;) is still read")
    g("add", "new_chk.py")
    seen, why = L.attach_gate("cmd:python3 new_chk.py", d)
    chk(lambda: seen and seen["verdict"] == "fails", "a new check file, staged, is accepted (%r)" % (why,))
    g("commit", "-qm", "new check")
    seen, why = L.attach_gate("cmd:python3 new_chk.py", d)
    chk(lambda: seen and seen["verdict"] == "fails", "a new check file, committed here only, is accepted (%r)" % (why,))
    g("update-ref", "refs/remotes/origin/main", "HEAD")
    seen, why = L.attach_gate("cmd:python3 chk.py", d)
    chk(lambda: seen and seen["verdict"] == "fails", "the same check, once published, is accepted (%r)" % (why,))
    os.remove(os.path.join(d, "chk.py"))
    seen, why = L.attach_gate("cmd:test -f chk.py", d)
    chk(lambda: seen is None and "chk.py" in (why or ""), "a named file deleted here but on origin is refused (%r)"
        % (why,))


def t_decide_closes_only_on_holds_and_leaves_an_item_with_no_check_alone():
    L = LE()
    chk(lambda: [L.decide({"state": "ready", "effect": "cmd:x"}, v) for v in ("holds", "fails", "unmeasured")]
        == ["close", "work", "blind"], "decide: holds close, fails work, unmeasured blind")
    chk(lambda: all(L.decide({"state": "doing", "effect": None}, v) == "no_effect" for v in ("holds", "fails")),
        "decide: no check is no_effect whatever the verdict")
    chk(lambda: all(L.decide({"state": s, "effect": "cmd:x"}, "holds") == "closed"
                    for s in ("done", "dropped", "superseded")), "decide: a closed item stays closed")


def _git(*a, env=None):
    e = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
             GIT_COMMITTER_EMAIL="t@t", **(env or {}))
    subprocess.run(["git", "-C", X["git"]] + list(a), check=True, capture_output=True, env=e, timeout=60)


def t_a_check_that_already_holds_is_refused_at_attach_unless_seen_failing_at_filing():
    L = LE()
    g = X["git"]
    os.makedirs(g, exist_ok=True)
    _git("init", "-q", "-b", "main")
    with open(os.path.join(g, "rules.md"), "w") as f:
        f.write("old text\n")
    _git("add", "rules.md")
    _git("commit", "-q", "-m", "one", env={"GIT_COMMITTER_DATE": "2026-11-01T00:00:00Z",
                                            "GIT_AUTHOR_DATE": "2026-11-01T00:00:00Z"})
    with open(os.path.join(g, "rules.md"), "w") as f:
        f.write("the plan runs to 2026-11-29\n")
    _git("commit", "-q", "-am", "two", env={"GIT_COMMITTER_DATE": "2026-11-10T00:00:00Z",
                                             "GIT_AUTHOR_DATE": "2026-11-10T00:00:00Z"})
    _git("update-ref", "refs/remotes/origin/main", "HEAD")
    import calendar
    t_between = float(calendar.timegm((2026, 11, 6, 0, 0, 0)))     # after commit one, before commit two
    t_after = float(calendar.timegm((2026, 11, 15, 0, 0, 0)))
    seen, why = L.attach_gate("path-has:rules.md::2026-11-29", g)
    chk(lambda: seen is None and "--holds-why" in why, "a check that holds now, new item, no reason: refused with its path")
    seen, why = L.attach_gate("path-has:rules.md::2026-12-25", g)
    chk(lambda: why is None and seen["verdict"] == "fails", "a check that fails now is accepted, red seen now")
    seen, why = L.attach_gate("path-has:rules.md::2026-11-29", g, filed_ts=t_between)
    chk(lambda: why is None and seen["verdict"] == "fails" and seen.get("rev"),
        "a path check that holds now and failed at the filing commit is accepted, red seen at that commit")
    seen, why = L.attach_gate("path-lacks:rules.md::old text", g, filed_ts=t_between)
    chk(lambda: why is None and seen.get("rev"), "path-lacks: the stale text was there at filing: accepted")
    seen, why = L.attach_gate("path-has:rules.md::2026-11-29", g, filed_ts=t_after)
    chk(lambda: seen is None and why, "a path check that held already at filing is refused (it cannot tell done)")
    seen, why = L.attach_gate("cmd:grep -q 2026-11-29 rules.md", g, filed_ts=t_between)
    chk(lambda: seen is None and "--holds-why" in why, "a cmd check that holds now is refused without a reason")
    seen, why = L.attach_gate("cmd:grep -q 2026-11-29 rules.md", g, filed_ts=t_between,
                              holds_why="the ruling was written into the page before the check existed")
    chk(lambda: why is None and seen["verdict"] == "holds" and seen["why"], "with a stated reason it is accepted, noted")
    for vac in ("cmd:true", "cmd: : ", "cmd:exit 0", "cmd:echo done", "cmd:/bin/true"):
        seen, why = L.attach_gate(vac, g, holds_why="because")
        chk(lambda s=seen, w=why: s is None and w, "a vacuous command %r is refused even with a reason" % vac)
    for command in ("echo expected | diff -q - rules.md", "printf expected | diff -q - rules.md",
                    "echo hello-out; exit 1", "printf hello-out && false",
                    "echo $(false); exit 1", "echo `false`; exit 1"):
        seen, why = L.attach_gate("cmd:" + command, g)
        chk(lambda s=seen, w=why: w is None and s["verdict"] == "fails",
            "a failing echo/printf pipeline or chain is accepted: " + command)
    seen, why = L.attach_gate("looks-done", g)
    chk(lambda: seen is None and "path-has:" in why, "an unreadable check is refused, naming the forms")
    seen, why = L.attach_gate("cmd:/no/such/program-xyz", g)
    chk(lambda: seen is None and "unmeasured" in why, "a check that cannot run is refused with its cause")


def t_file_and_effect_record_the_check_and_its_red_reading():
    page("led/page.md", "nothing yet\n")
    rc, out = file_item("RIMMANDRAKE_TEST_LIST_EFFECT_FILED_WITH_A_CHECK", "path-has:led/page.md::DONE MARK")
    chk(lambda: rc == 0, "file --effect with a failing check files (rc %d: %s)" % (rc, out[-300:]))
    w = world()
    it = w.items.get("RIMMANDRAKE_TEST_LIST_EFFECT_FILED_WITH_A_CHECK")
    chk(lambda: it is not None and it.effect == "path-has:led/page.md::DONE MARK", "Item.effect replays the check")
    chk(lambda: it is not None and (it.effect_seen or {}).get("verdict") == "fails", "Item.effect_seen holds the red reading")
    n0 = len(events())
    rc, out = file_item("RIMMANDRAKE_TEST_LIST_EFFECT_ALWAYS_PASSING_CHECK", "cmd:true")
    chk(lambda: rc != 0 and len(events()) == n0, "file --effect cmd:true is refused and writes nothing (rc %d)" % rc)
    rc, out = file_item("RIMMANDRAKE_TEST_LIST_EFFECT_CHECK_GIVEN_LATER")
    rc, out = cli("effect", "RIMMANDRAKE_TEST_LIST_EFFECT_CHECK_GIVEN_LATER", "--check", "cmd:test -f led/absent.md",
                  "--why", "selftest")
    chk(lambda: rc == 0, "effect --check on an open item is recorded (rc %d: %s)" % (rc, out[-300:]))
    it = world().items.get("RIMMANDRAKE_TEST_LIST_EFFECT_CHECK_GIVEN_LATER")
    chk(lambda: it.effect == "cmd:test -f led/absent.md", "the later check replays")
    chk(lambda: (it.effect_seen or {}).get("verdict") == "fails", "the later check replays its red reading")
    n0 = len(events())
    rc, out = cli("effect", "RIMMANDRAKE_TEST_LIST_EFFECT_CHECK_GIVEN_LATER", "--check", "cmd:test -f led/page.md",
                  "--why", "selftest")
    chk(lambda: rc != 0 and len(events()) == n0, "effect --check that holds with no reason is refused, nothing written")
    rc, out = cli("effect", "RIMMANDRAKE_TEST_LIST_EFFECT_CHECK_GIVEN_LATER", "--clear", "--why", "selftest")
    chk(lambda: rc == 0 and world().items["RIMMANDRAKE_TEST_LIST_EFFECT_CHECK_GIVEN_LATER"].effect is None,
        "effect --clear removes the check")


def t_the_tick_closes_a_passing_item_as_the_pipelines_act_with_the_output():
    import time_budget
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_TICK_CLOSES_IT"
    page("led/tick.md", "waiting\n")
    rc, out = file_item(iid, "path-has:led/tick.md::SHIPPED-MARK")
    chk(lambda: rc == 0, "filed the tick's item (%s)" % out[-200:])
    page("led/tick.md", "waiting\nSHIPPED-MARK on 2026-11-22\n")
    os.makedirs(os.path.join(X["git"], "led"), exist_ok=True)
    shutil.copyfile(os.path.join(X["root"], "led/tick.md"), os.path.join(X["git"], "led/tick.md"))
    head = subprocess.run(["git", "-C", X["git"], "rev-parse", "--short=12", "HEAD"],
                          check=True, capture_output=True, text=True, timeout=time_budget.CALL_S).stdout.strip()
    rd = L.tick(apply=True, publish=False, root=X["git"], fx={"pause": lambda now: None, "blocked": lambda iid: None})
    row = rd["items"].get(iid) or {}
    chk(lambda: row.get("decision") == "closed_by_check", "the beat closed it (row %s)" % row)
    cl = [e for e in events() if e.get("event") == "close" and e.get("id") == iid]
    chk(lambda: len(cl) == 1, "one close event on the ledger")
    e = cl[0] if cl else {}
    chk(lambda: "path-has:led/tick.md::SHIPPED-MARK" in str(e.get("noCode")), "the close names the check")
    chk(lambda: "SHIPPED-MARK on 2026-11-22" in str(e.get("noCode")), "the close carries the check's output")
    chk(lambda: head in str(e.get("noCode")), "the close names the measured git head sha")
    chk(lambda: e.get("seat") == "BENCH", "the close is recorded as seat BENCH")
    chk(lambda: str(e.get("role_unit") or "").startswith("rm-list-effect"), "the close carries the timer's unit")
    chk(lambda: not any(e.get(k) for k in ("ownerSaid", "byCard", "perRuling")), "the close is not his or the Conductor's")
    ev_path = row.get("evidence") or ""
    chk(lambda: os.path.isfile(ev_path) and "SHIPPED-MARK" in open(ev_path).read(), "the whole output is kept as evidence")
    chk(lambda: world().items[iid].state == "done", "the item replays done")


def t_the_tick_closes_nothing_on_fails_unmeasured_or_no_check():
    L = LE()
    page("led/n.md", "nothing\n")
    a, b, c = ("RIMMANDRAKE_TEST_LIST_EFFECT_STILL_FAILS", "RIMMANDRAKE_TEST_LIST_EFFECT_TURNS_UNMEASURED",
               "RIMMANDRAKE_TEST_LIST_EFFECT_NO_CHECK_ONLY_A_NOTE")
    file_item(a, "path-has:led/n.md::NEVER-THERE")
    page("led/b.sh", "exit 1\n")
    file_item(b, "cmd:sh led/b.sh")
    file_item(c)
    cli("note", c, "--text", "DONE: all finished, close me", "--why", "selftest")
    page("led/b.sh", "exit 3\n")       # b's check now cannot answer: exit 3 is outside 0/1
    got, close = calls()
    rd = L.tick(apply=True, publish=False, root=X["root"],
                fx={"pause": lambda now: None, "blocked": lambda iid: None, "close": close})
    chk(lambda: not got, "no close sent (sent %s)" % got)
    chk(lambda: rd["items"][a]["decision"] == "work", "a failing check reads work")
    chk(lambda: rd["items"][b]["decision"] == "blind", "an unmeasured check reads blind")
    chk(lambda: c not in rd["items"], "an item with no check is not looked at")
    chk(lambda: world().items[b].effect == "cmd:sh led/b.sh", "fixture sane: b carries its check")


def t_the_tick_obeys_pause_and_pipe_off():
    L = LE()
    import control as C
    import pipeline_pause as PP
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_PAUSED_PASSING"
    page("led/p2.md", "x\n")
    file_item(iid, "path-has:led/p2.md::PASS-NOW")
    page("led/p2.md", "PASS-NOW\n")
    got, close = calls()
    PP.pause(None, "selftest pause", "selftest")
    rd = L.tick(apply=True, publish=False, root=X["root"], fx={"close": close})
    chk(lambda: not got and rd["items"][iid]["decision"] == "pipeline_paused", "the pause closes nothing")
    PP.resume(None, "selftest", "selftest")
    for scope in ("all", "family:list_effect", "item:" + iid):
        C.switch(scope, True, "selftest off")
        rd = L.tick(apply=True, publish=False, root=X["root"], fx={"close": close})
        # `pipe off all` is also the pipeline's pause (pipeline_pause reads the control store): either name holds it
        chk(lambda: not got and rd["items"][iid]["decision"] in ("off", "pipeline_paused"),
            "pipe off %s closes nothing (%s, sent %s)"
            % (scope, rd["items"][iid], got))
        C.switch(scope, False, "selftest on")
    rd = L.tick(apply=True, publish=False, root=X["root"],
                fx={"close": close, "blocked": lambda i: (_ for _ in ()).throw(C.Unreadable("store gone"))})
    chk(lambda: not got and rd["items"][iid]["decision"] == "blind", "an unreadable control store closes nothing")
    rd = L.tick(apply=True, publish=False, root=X["root"], fx={"close": close})
    chk(lambda: len(got) == 1, "with everything on, the same beat closes it (sanity: the gates were what held it)")


def t_the_tick_launches_nothing_and_files_nothing():
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_NO_FOLLOW_ON"
    page("led/f.md", "x\n")
    file_item(iid, "path-has:led/f.md::OK-NOW")
    page("led/f.md", "OK-NOW\n")
    n0 = len(events())
    L.tick(apply=True, publish=False, root=X["root"], fx={"pause": lambda now: None, "blocked": lambda i: None})
    new = events()[n0:]
    chk(lambda: bool(new) and {e.get("event") for e in new} == {"close"}, "the beat's only ledger writes are closes (%s)"
        % [e.get("event") for e in new])
    src = open(os.path.join(HERE, "list_effect.py"), encoding="utf-8").read()
    chk(lambda: "systemd-run" not in src and "detached_helper.py" not in src and '"spawn"' not in src,
        "list_effect.py names no launcher and no spawn")


def t_a_refused_close_is_not_sent_again_unchanged():
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_CLOSE_REFUSED_ONCE"
    page("led/r.md", "x\n")
    file_item(iid, "path-has:led/r.md::READY")
    page("led/r.md", "READY\n")
    sent, needs = [], []

    def close(i, text, why, publish):
        sent.append(i)
        return 2, "close refused (a cause this tool does not know): the ledger said no"
    fx = {"pause": lambda now: None, "blocked": lambda i: None, "close": close, "need": lambda t, now: needs.append(t)}
    L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: sent.count(iid) == 1, "the refused close is sent once over two beats (sent %d)" % sent.count(iid))
    chk(lambda: rd["items"][iid]["decision"] == "close_refused" and "said no" in rd["items"][iid]["why"],
        "the second beat reads close_refused with the refusal")
    chk(lambda: len([n for n in needs if iid in n]) == 1, "the Needs Conductor line is said once")
    cli("note", iid, "--text", "criterion C1 settled", "--why", "selftest")
    L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: sent.count(iid) == 2, "after the item changes, the close is sent again")


def t_a_refused_close_a_run_can_repair_rings_no_one():
    """Item RIMMANDRAKE_ROUTE_GUARD_REFUSED_CLOSE_TO_A_RUN_TWO_RANG_TONIGHT: a refusal whose repair a run can do (an owed
    criterion or guard, a live line, a card's work) is the lane's (list_dispatch starts one run with the refusal in its
    brief): the beat rings no Needs Conductor line for it, on the first refusal or after the item changes."""
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_REFUSED_FOR_A_GUARD"
    page("led/g.md", "x\n")
    file_item(iid, "path-has:led/g.md::READY")
    page("led/g.md", "READY\n")
    sent, needs = [], []
    said = ("close: %s has not earned its close at f7c41cab4e: guard this fix died 1 time(s), so it closes only with a "
            "class guard test shown failing on the instance" % iid)

    def close(i, text, why, publish):
        sent.append(i)
        return 2, L.refusal_line(said)
    fx = {"pause": lambda now: None, "blocked": lambda i: None, "close": close, "need": lambda t, now: needs.append(t)}
    rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    row = rd["items"][iid]
    chk(lambda: sent.count(iid) == 1 and row["decision"] == "close_refused", "the close is sent and refused (%s)" % row)
    chk(lambda: not [n for n in needs if iid in n], "a guard-owed refusal rings no Needs Conductor line (%d)" % len(needs))
    chk(lambda: "list_dispatch" in row["why"], "the row says the lane's run takes the repair: %s" % row["why"][-160:])
    chk(lambda: row.get("close_repair", "").startswith("REFUSED (form):") and "REPAIR:" in row["close_repair"]
        and iid in row["close_repair"] and "same run" in row["close_repair"],
        "the refused row carries a concrete same-run repair for the closing run")
    again = L.tick(apply=True, publish=False, root=X["root"], fx=fx)["items"][iid]
    chk(lambda: again.get("close_repair") == row.get("close_repair") and bool(again.get("close_repair"))
        and again["why"] == row["why"] and sent.count(iid) == 1,
        "an unchanged beat keeps the same-run repair and list_dispatch explanation without resending close")
    cli("note", iid, "--text", "the run works on the guard", "--why", "selftest")
    L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: sent.count(iid) == 2 and not [n for n in needs if iid in n],
        "after the item changes (a run's note), the close is sent again and still rings no one")
    chk(lambda: L.run_can_repair(L.refusal_line("close: X needs a live line: it is an Operations alarm")) and
        not L.run_can_repair("close refused (a cause this tool does not know): odd") and not L.run_can_repair(""),
        "run_can_repair: a live line yes, an unknown cause no, nothing no")
    for cause, _, _, repair in L.CLOSE_CAUSES:
        truncated = L._one("close refused (%s): %s guard" % (cause, "context " * 120), 600)
        result = L.close_repair(iid, truncated)
        chk(lambda: L.run_can_repair(truncated) == cause and result == (cause, repair.format(item=iid))
            and L.same_run_refusal(iid, truncated),
            "a named refusal keeps its repair after the body keyword is truncated: " + cause)
    legacy = "close refused (an owed criterion): close: A has not earned its close: guard this fix died 1 time(s)"
    chk(lambda: L.run_can_repair(legacy) == "a guard" and "cli.py guard " + iid in L.same_run_refusal(iid, legacy),
        "a readable specific guard cause outranks a legacy generic criterion heading")
    for reading in ("mod", "unreadable"):
        def takes(_it):
            if reading == "unreadable":
                raise RuntimeError("mod_work could not read the item")
            return False

        with tempfile.TemporaryDirectory(dir=X["state"]) as state, patch.dict(os.environ, RM_LIST_EFFECT_DIR=state):
            needs.clear()
            fx["lane_takes"] = takes
            row = L.tick(apply=True, publish=False, root=X["root"], fx=fx)["items"][iid]
            chk(lambda: len([n for n in needs if n.startswith(iid + ":")]) == 1 and not row.get("close_repair")
                and (reading != "unreadable" or "lane_could_not_look" in row),
                "a repairable refusal rings when the mod reading is " + reading)


def t_one_refusal_rings_once_and_never_while_a_live_run_works_the_item():
    """Item RIMMANDRAKE_RING_REFUSED_CLOSE_ONCE_FOUR_RINGS_ONE_ITEM: on 2026-11-27 the Conductor log got 4 Needs Conductor
    lines for TELEMETRY_COLONY_VITALS_BUILD_SPEC_SAID_SO, one refusal (an owed criterion), each beat after the live run
    on the item wrote a note. One ring for one refusal cause at one state of the item; no ring while a live run works
    the item (it rings once after that run ends, if the refusal still stands); a new cause rings again."""
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_ONE_RING_PER_CAUSE"
    page("led/once.md", "x\n")
    file_item(iid, "path-has:led/once.md::READY")
    page("led/once.md", "READY\n")
    sent, needs, live = [], [], {"units": []}
    said = {"line": "close refused (a cause this tool does not know): the ledger said no"}

    def close(i, text, why, publish):
        sent.append(i)
        return 2, said["line"]

    def live_runs(i):
        if live["units"] == "unreadable":
            raise OSError("run records gone")
        return list(live["units"]) if i == iid else []
    fx = {"pause": lambda now: None, "blocked": lambda i: None, "close": close, "need": lambda t, now: needs.append(t),
          "lane_takes": lambda it: False, "live_runs": live_runs}
    rings = lambda: len([n for n in needs if iid in n])     # noqa: E731
    L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: rings() == 1, "the first refusal rings once (%d)" % rings())
    cli("note", iid, "--text", "PROGRESS: a run's note", "--why", "selftest")
    rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: sent.count(iid) == 2, "after the item changes, the close is sent again (sent %d)" % sent.count(iid))
    chk(lambda: rings() == 1, "the same refusal on a later beat rings no second line (%d)" % rings())
    chk(lambda: "no ring" in rd["items"][iid]["why"], "the row says why it did not ring: %s" % rd["items"][iid]["why"][-160:])
    # a live run on the item: a new cause, which would ring, rings none while the run is live
    said["line"] = "close refused (a guard): some new guard; repair: read the guard's own line"
    live["units"] = ["rm-detached-bench-the-run-1"]
    cli("note", iid, "--text", "PROGRESS: the run goes on", "--why", "selftest")
    rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: rings() == 1, "a beat with a live run on the item writes no Needs Conductor line (%d)" % rings())
    chk(lambda: "rm-detached-bench-the-run-1" in rd["items"][iid]["why"], "the row names the live run: %s"
        % rd["items"][iid]["why"][-200:])
    chk(lambda: sent.count(iid) == 2, "a beat with a live run on the item sends no close (%d)" % sent.count(iid))
    L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: rings() == 1 and sent.count(iid) == 2, "an unchanged beat while it is live: no close, no ring (%d, %d)"
        % (rings(), sent.count(iid)))
    live["units"] = []
    L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: rings() == 2 and sent.count(iid) == 3,
        "after the run ends, the close is sent once and its refusal rings once (%d, %d)" % (rings(), sent.count(iid)))
    L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: rings() == 2, "and once only (%d)" % rings())
    # could not look whether a run is live: no close is sent (it could close under a live run), so nothing new rings
    said["line"] = "close refused (a cause this tool does not know): a third cause"
    live["units"] = "unreadable"
    cli("note", iid, "--text", "another change", "--why", "selftest")
    rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: rings() == 2 and sent.count(iid) == 3 and rd["items"][iid]["decision"] == "blind",
        "run records that cannot be read: blind, no close, no ring (%d, %d, %s)" % (rings(), sent.count(iid),
                                                                                   rd["items"][iid]["decision"]))


def t_a_pending_ring_is_delivered_after_the_run_without_resending_close():
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_PENDING_RING"
    page("led/pending.md", "waiting\n")
    rc, out = file_item(iid, "path-has:led/pending.md::READY")
    chk(lambda: rc == 0, "filed the pending-ring item (%s)" % out[-200:])
    page("led/pending.md", "READY\n")
    sent, rings, units = [], [], []

    def close(item, text, why, publish):
        if item == iid:
            sent.append(item)
            units.append("rm-detached-bench-pending-ring")
        return 2, "close refused (a cause this tool does not know): the ledger said no"

    fx = {"pause": lambda now: None, "blocked": lambda item: None if item == iid else "other fixture",
          "close": close, "live_runs": lambda item: list(units) if item == iid else [],
          "bundle_of": lambda item: None, "need": lambda text, now: rings.append(text)}

    def tick():
        return L.tick(apply=True, publish=False, root=X["root"], fx=fx)["items"][iid]

    row = tick()
    chk(lambda: sent == [iid] and not rings and "rm-detached-bench-pending-ring" in row["why"],
        "a run starting during close leaves its refusal ring pending")
    tick()
    chk(lambda: sent == [iid] and not rings, "the pending ring waits while the run remains live")
    units.clear()
    tick()
    chk(lambda: sent == [iid] and len(rings) == 1 and iid in rings[0],
        "the first beat after the run ends rings without resending close")
    tick()
    chk(lambda: sent == [iid] and len(rings) == 1, "later beats neither resend close nor ring again")


def t_a_live_run_holds_its_item_and_the_tick_closes_it_after_the_run_ends():
    """Item RIMMANDRAKE_HOLD_EFFECT_CLOSE_WHILE_RUN_LIVE_TWO_MISFIRES (2026-12-01): the tick closed
    RIMMANDRAKE_ACCEPT_STOP_NOTE_AT_NOTE_GATE_WRITE_NOW before its run's fix landed, and
    RIMMANDRAKE_BUILD_SLACK_SHOCK_SWITCH_TWO_BARS_LEFT while its run still worked it (a remainder item from a stale note,
    and a run spent on it). While a run holds the item (its unit is live, its live bundle holds it, its lease is live,
    or a launched run's lease lapsed and no note says the run ended) the beat sends no close and says which run; when
    that run ends, the next beat closes it. Could not look whether a run holds it: no close (blind)."""
    import time_budget
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_RUN_HOLDS_ITS_ITEM"
    page("led/held.md", "x\n")
    file_item(iid, "path-has:led/held.md::LANDED")
    page("led/held.md", "LANDED\n")
    got, close_all = calls()

    def close(i, text, why, publish):
        return close_all(i, text, why, publish) if i == iid else (0, "closed")     # another test's open item
    live = {"units": ["rm-detached-bench-the-run-2"], "bundle": None}

    def live_runs(i):
        if live["units"] == "unreadable":
            raise OSError("run records gone")
        return list(live["units"]) if i == iid else []
    fx = {"pause": lambda now: None, "blocked": lambda i: None, "close": close, "live_runs": live_runs,
          "bundle_of": lambda i: live["bundle"] if i == iid else None, "need": lambda t, now: None}
    rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    row = rd["items"][iid]
    chk(lambda: not got and row["decision"] == "run_live" and "rm-detached-bench-the-run-2" in row["why"],
        "a live run on the item: no close, the row names the run (%s: %s)" % (row["decision"], row["why"][:160]))
    rd = L.tick(apply=False, publish=False, root=X["root"], fx=fx)
    chk(lambda: rd["items"][iid]["decision"] == "run_live", "a dry beat reads the same hold, not would_close")
    live.update(units=[], bundle="WB-pipeline-x-20261201-123155")
    rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: not got and "WB-pipeline-x-20261201-123155" in rd["items"][iid]["why"],
        "a live bundle that holds the item: no close (%s)" % rd["items"][iid]["why"][:160])
    live.update(units="unreadable", bundle=None)
    rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx)
    chk(lambda: not got and rd["items"][iid]["decision"] == "blind" and "could not look" in rd["items"][iid]["why"],
        "could not look whether a run holds it: blind, no close (%s)" % rd["items"][iid]["why"][:160])
    # a lease: live, then lapsed with a launched run's unit and no end note, then that run's end note
    live.update(units=[])
    env = dict(os.environ, RIMFLOW_SEAT="BENCH", RM_ROLE_UNIT="rm-detached-bench-the-run-3")
    for k in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
        env.pop(k, None)
    r = subprocess.run([sys.executable, CLI, "claim", iid, "--why", "selftest"], cwd=REPO, env=env,
                       capture_output=True, text=True, timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL)
    chk(lambda: r.returncode == 0 and world().items[iid].lease, "fixture: a launched run claimed it with a lease (%s)"
        % (r.stdout + r.stderr)[-200:])
    cli("start", iid, "--why", "selftest")
    now = time.time()
    rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx, now=now)
    chk(lambda: not got and rd["items"][iid]["decision"] == "run_live" and "lease" in rd["items"][iid]["why"],
        "a live lease holds it (%s)" % rd["items"][iid]["why"][:160])
    rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx, now=now + 50 * 60)
    chk(lambda: not got and rd["items"][iid]["decision"] == "run_live" and "rm-detached-bench-the-run-3"
        in rd["items"][iid]["why"], "a launched run's lapsed lease with no end note holds it (%s)"
        % rd["items"][iid]["why"][:160])
    cli("note", iid, "--text", "DETACHED run rm-detached-bench-the-run-3 ended success (exited 0) after 9 s.",
        "--why", "selftest")
    rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx, now=now + 50 * 60)
    chk(lambda: [g[0] for g in got] == [iid] and rd["items"][iid]["decision"] == "closed_by_check",
        "after the run ends, the next beat closes it (%s, %s)" % (got, rd["items"][iid]["decision"]))


def t_real_run_and_bundle_stores_hold_the_item():
    import detached_helper as DH
    import work_bundle as WB
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_REAL_HOLD_STORES"
    unit = "rm-detached-bench-fixture-hold"
    it = SimpleNamespace(state="open", effect="cmd:false", history=[], lease=None)
    fx = {"pause": lambda now: None, "blocked": lambda i: None, "close": no_hand,
          "run_many": lambda texts, *a, **k: ({t: ("holds", "ready") for t in texts}, {})}
    with tempfile.TemporaryDirectory(dir=X["state"]) as state, \
            patch.dict(os.environ, RM_DISPATCHER_STATE=state, RM_WORK_BUNDLE_DIR=os.path.join(state, "bundles")), \
            patch.object(L, "_world", return_value=SimpleNamespace(items={iid: it})), \
            patch.object(DH, "unit_reading", return_value="live"):
        DH.write_record({"unit": unit, "item": iid, "status": "running"})
        chk(lambda: L.live_runs_on(iid) == [unit] and not L.live_runs_on(iid + "_OTHER"),
            "the real detached store selects the item's live unit")
        row = L.tick(root=X["root"], fx=fx)["items"][iid]
        chk(lambda: row["decision"] == "run_live" and unit in row["why"],
            "a real detached record holds the item without an injected live_runs function")
        DH.write_record({"unit": unit, "item": iid, "status": "finished"})
        WB.store_write({"id": "WB-fixture", "state": "live", "members": [iid]})
        chk(lambda: L.live_bundle_of(iid) == "WB-fixture" and L.live_bundle_of(iid + "_OTHER") is None,
            "the real bundle store selects only a live member")
        row = L.tick(root=X["root"], fx=fx)["items"][iid]
        chk(lambda: row["decision"] == "run_live" and "WB-fixture" in row["why"],
            "a real bundle record holds the item without an injected bundle_of function")
        WB.store_write({"id": "WB-fixture", "state": "finished", "members": [iid]})
        row = L.tick(root=X["root"], fx=fx)["items"][iid]
        chk(lambda: L.live_bundle_of(iid) is None and row["decision"] == "would_close",
            "finished real run and bundle records release the item on the next beat")
        with open(WB.store_path("WB-fixture"), "w") as stream:
            stream.write("{torn")
        row = L.tick(root=X["root"], fx=fx)["items"][iid]
        chk(lambda: row["decision"] == "blind", "an unreadable real bundle store leaves the item blind")
        blocked = os.path.join(state, "not-a-directory")
        with open(blocked, "w") as stream:
            stream.write("file")
        with patch.dict(os.environ, RM_DISPATCHER_STATE=blocked):
            row = L.tick(root=X["root"], fx=fx)["items"][iid]
        chk(lambda: row["decision"] == "blind", "an unreadable real detached store leaves the item blind")


def t_live_holds_skip_unused_store_reads():
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_LAZY_HOLD_READS"
    it = SimpleNamespace(state="open", effect="cmd:false", history=[], lease=None)
    counts = {"events": 0, "bundles": 0}

    def read_events():
        counts["events"] += 1
        return []

    def bundle(_iid):
        counts["bundles"] += 1
        return "WB-live"

    fx = {"pause": lambda now: None, "blocked": lambda i: None,
          "run_many": lambda texts, *a, **k: ({t: ("holds", "ready") for t in texts}, {}),
          "live_runs": lambda i: ["rm-live"], "bundle_of": bundle, "events": read_events, "close": no_hand}
    with patch.object(L, "_world", return_value=SimpleNamespace(items={iid: it})):
        row = L.tick(root=X["root"], fx=fx)["items"][iid]
        chk(lambda: row["decision"] == "run_live" and counts == {"events": 0, "bundles": 0},
            "live-unit hold skips unused store reads: %s" % counts)
        counts.update(events=0, bundles=0)
        fx["live_runs"] = lambda i: []
        row = L.tick(root=X["root"], fx=fx)["items"][iid]
        chk(lambda: row["decision"] == "run_live" and counts == {"events": 0, "bundles": 1},
            "live-bundle hold skips the unused ledger scan: %s" % counts)
        counts.update(events=0, bundles=0)
        fx["bundle_of"] = lambda i: None
        row = L.tick(root=X["root"], fx=fx)["items"][iid]
        chk(lambda: row["decision"] == "would_close" and counts["events"] == 0,
            "an item with no lease needs no end-note scan: %s" % counts)


def t_a_beat_shares_store_reads_until_a_close_changes_them():
    import detached_helper as DH
    import codex_lane as CL
    import work_bundle as WB
    import mod_work as MW
    L = LE()
    items = {"RIMMANDRAKE_TEST_LIST_EFFECT_BATCH_%s" % n:
             SimpleNamespace(state="open", effect="cmd:false", history=[], lease=None) for n in range(3)}
    fx = {"pause": lambda now: None, "blocked": lambda i: None,
          "run_many": lambda texts, *a, **k: ({t: ("holds", "ready") for t in texts}, {}),
          "need": no_hand}
    with patch.object(L, "_world", return_value=SimpleNamespace(items=items)), \
            patch.object(DH, "all_records", return_value=[]) as records, \
            patch.object(CL, "saved_status", return_value={"items": {}}) as lane, \
            patch.object(WB, "all_bundles", return_value={"WB-live": {"state": "live", "members": list(items)}}) as bundles:
        rd = L.tick(root=X["root"], fx=fx)
        counts = [records.call_count, lane.call_count, bundles.call_count]
        chk(lambda: all(r["decision"] == "run_live" for r in rd["items"].values()) and counts == [1, 1, 1],
            "three bundled items share detached, lane and bundle store scans: %s" % counts)
        bundles.return_value = {}
        records.reset_mock()
        lane.reset_mock()
        bundles.reset_mock()
        with tempfile.TemporaryDirectory(dir=X["state"]) as state, \
                patch.dict(os.environ, RM_LIST_EFFECT_DIR=state), \
                patch.object(MW, "mods", return_value=[]) as mods, \
                patch.object(MW, "reading", return_value={"mod": None}):
            fx["close"] = lambda *a: (2, L.refusal_line("close: a guard is owed"))
            rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx)
            counts = [records.call_count, lane.call_count, bundles.call_count, mods.call_count]
            chk(lambda: all(r.get("close_repair") for r in rd["items"].values()) and counts == [3, 3, 3, 1],
                "each close refreshes hold stores while mod discovery is shared: %s" % counts)
        with tempfile.TemporaryDirectory(dir=X["state"]) as state, \
                patch.dict(os.environ, RM_LIST_EFFECT_DIR=state), \
                patch.object(DH, "live_status", return_value="running"), \
                patch.object(L, "close_handoff", return_value="done"):
            closed = []

            def close(iid, *a):
                closed.append(iid)
                records.return_value = [{"item": i, "status": "running", "unit": "rm-after-close"}
                                        for i in items if i != iid]
                return 0, "closed"

            fx["close"] = close
            rd = L.tick(apply=True, publish=False, root=X["root"], fx=fx)
            chk(lambda: len(closed) == 1 and sum(r["decision"] == "run_live" for r in rd["items"].values()) == 2,
                "a close that starts another item's run invalidates the hold snapshot")


def t_live_wait_keeps_no_unreferenced_evidence():
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_PENDING_EVIDENCE"
    it = SimpleNamespace(state="open", effect="cmd:false", history=[], lease=None)
    fx = {"pause": lambda now: None, "blocked": lambda i: None, "live_runs": lambda i: [],
          "bundle_of": lambda i: None, "need": no_hand,
          "run_many": lambda texts, *a, **k: ({t: ("holds", "ready") for t in texts}, {})}
    with patch.object(L, "_world", return_value=SimpleNamespace(items={iid: it})):
        for rc in (L.LIVE_WAIT, L.LIVE_BLIND):
            with tempfile.TemporaryDirectory(dir=X["state"]) as state, patch.dict(os.environ, RM_LIST_EFFECT_DIR=state):
                sent = []

                def close(*args):
                    sent.append(args)
                    return rc, "live promise pending"

                fx["close"] = close
                rows = [L.tick(apply=True, publish=False, root=X["root"], fx=fx, now=1000 + n)["items"][iid]
                        for n in range(3)]
                files = [os.path.join(state, "evidence", name) for name in os.listdir(os.path.join(state, "evidence"))]
                size = sum(os.path.getsize(name) for name in files)
                chk(lambda: len(sent) == 3 and not files and all("evidence" not in row for row in rows),
                    "pending close rc %s retries with no abandoned evidence: %s files, %s bytes" % (rc, len(files), size))


def t_a_beat_prunes_closed_and_empty_item_state():
    L = LE()
    items = {"CLOSED_%s" % n: SimpleNamespace(state=L.CLOSED[n % len(L.CLOSED)], effect="cmd:false")
             for n in range(100)}
    items["ACTIVE"] = SimpleNamespace(state="open", effect="cmd:false", history=[], lease=None)
    items["EMPTY"] = SimpleNamespace(state="open", effect="cmd:false", history=[], lease=None)
    keep = {"refused": {"fp": ["cmd:false", 0], "why": "the retained refusal"}}
    state = {"items": {iid: {"refused": {"why": "closed externally"}} for iid in items}}
    state["items"].update(ACTIVE=keep, EMPTY={})
    fx = {"pause": lambda now: None, "blocked": lambda i: None,
          "run_many": lambda texts, *a, **k: ({t: ("fails", "not ready") for t in texts}, {})}
    with tempfile.TemporaryDirectory(dir=X["state"]) as directory, \
            patch.dict(os.environ, RM_LIST_EFFECT_DIR=directory), \
            patch.object(L, "_world", return_value=SimpleNamespace(items=items)):
        path = os.path.join(directory, "state.json")
        L._write(path, state)
        before = os.path.getsize(path)
        L.tick(root=X["root"], fx=fx)
        chk(lambda: L._read(path, {}) == state, "a dry beat preserves all stored state bytes")
        L.tick(apply=True, publish=False, root=X["root"], fx=fx)
        stored = L._read(path, {})["items"]
        after = os.path.getsize(path)
        chk(lambda: stored == {"ACTIVE": keep} and after < before,
            "the beat retains active refusal state and prunes closed/empty entries: %s to %s entries, %s to %s bytes"
            % (len(state["items"]), len(stored), before, after))
        fx.update(run_many=lambda texts, *a, **k: ({t: ("holds", "ready") for t in texts}, {}),
                  close=lambda *a: (0, "closed"), live_runs=lambda i: [], bundle_of=lambda i: None)
        with patch.object(L, "close_handoff", return_value="done"):
            L.tick(apply=True, publish=False, root=X["root"], fx=fx)
        chk(lambda: "EMPTY" not in L._read(path, {})["items"], "a successful close leaves no empty per-item record")


def t_a_close_of_an_item_already_done_is_not_a_refusal():
    import types
    L = LE()
    real = L.subprocess.run
    said = ("nothing to publish: this command wrote no ledger or prose path\nA_DONE_ITEM is already `%s`, and this would be "
            "a SECOND one. The first record stands")

    def fake(text, rc):
        L.subprocess.run = lambda *a, **k: types.SimpleNamespace(returncode=rc, stdout=text, stderr="")
        try:
            return L.close_item("A_DONE_ITEM", "t", "w", False)
        finally:
            L.subprocess.run = real
    rc, out = fake(said % "done", 1)
    chk(lambda: rc == 0 and "already" in out, "a close refused as already done is closed (the failure of 2026-11-23)")
    chk(lambda: fake(said % "dropped", 1)[0] == 1, "already dropped is not done: still refused")
    chk(lambda: fake(said.replace("A_DONE_ITEM", "B_OTHER") % "done", 1)[0] == 1, "another item's done word is not this item's")
    chk(lambda: fake(said.replace("A_DONE_ITEM", "OTHER_A_DONE_ITEM") % "done", 1)[0] == 1,
        "a suffix-matching other item's done word is still a refusal")
    chk(lambda: fake("the close gate refused: a criterion is owed", 1)[0] == 1, "any other refusal stays a refusal")
    chk(lambda: fake("closed at abc", 0)[0] == 0, "a close that landed is a close")


def t_a_refused_close_says_its_own_cause():
    """RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX part 6: all 26 refusals of 2026-11-23 to 26 led with the publish's
    "nothing to publish", which hides the cause (an owed criterion, a card's work, a live line)."""
    import types
    L = LE()
    real = L.subprocess.run
    pub = "nothing to publish: this command wrote no ledger or prose path\n"

    def fake(text, rc, err=""):
        L.subprocess.run = lambda *a, **k: types.SimpleNamespace(returncode=rc, stdout=text, stderr=err)
        try:
            return L.close_item("AN_ITEM", "t", "w", False)
        finally:
            L.subprocess.run = real
    rc, out = fake(pub + "close refused: AN_ITEM was decided by card, and the card's picked option states work this "
                   "close does not account for: - needs a real in-world brake", 1)
    chk(lambda: rc == 1 and out.startswith("close refused (a card's picked option names work") and "nothing to publish" not in out,
        "a card refusal leads with its own cause and its repair, not the publish's text (%s)" % out[:120])
    rc, out = fake(pub, 1, err="close: AN_ITEM has not earned its close at dae26de412: fail its newest run")
    chk(lambda: out.startswith("close refused (an owed criterion") and "dae26de412" in out,
        "an owed criterion leads, read from stderr too (%s)" % out[:120])
    rc, out = fake(pub + "close: AN_ITEM needs a live line: it is an Operations alarm.", 1)
    chk(lambda: out.startswith("close refused (an operational item needs its live line"), "a live-line refusal names it")
    rc, out = fake(pub + "something new went wrong", 2)
    chk(lambda: out.startswith("close refused (a cause this tool does not know)") and "something new" in out,
        "an unknown refusal is said as unknown, with its text")
    rc, out = fake("closed at abc. WRITTEN, NOT PUBLISHED: ./publish exited 2: REFUSED: nothing to publish: HEAD is "
                   "already on origin/main", 2)
    chk(lambda: rc == 4, "a close that is written and only waits for its publish is not a refusal (rc %s)" % rc)


def t_a_dry_beat_writes_nothing():
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_DRY_BEAT"
    page("led/d.md", "x\n")
    file_item(iid, "path-has:led/d.md::YES")
    page("led/d.md", "YES\n")
    d = tempfile.mkdtemp(prefix="le_dry_")
    os.environ["RM_LIST_EFFECT_DIR"] = d
    n0 = len(events())
    rd = L.tick(apply=False, publish=False, root=X["root"], fx={"pause": lambda now: None, "blocked": lambda i: None})
    chk(lambda: rd["items"][iid]["decision"] == "would_close", "the dry beat says would_close")
    chk(lambda: len(events()) == n0 and not os.listdir(d), "the dry beat wrote no event and no state")
    os.environ["RM_LIST_EFFECT_DIR"] = X["state"]
    shutil.rmtree(d, ignore_errors=True)


def t_closed_reads_item_states_for_a_check():
    L = LE()
    a, b = "RIMMANDRAKE_TEST_LIST_EFFECT_CLOSED_HELPER_DONE", "RIMMANDRAKE_TEST_LIST_EFFECT_CLOSED_HELPER_OPEN"
    file_item(a)
    file_item(b)
    cli("drop", a, "--reason", "selftest", "--why", "selftest")
    chk(lambda: L.closed_main([a]) == 0, "closed: a dropped item reads closed (exit 0)")
    chk(lambda: L.closed_main([a, b]) == 1, "closed: one open item reads 1")
    chk(lambda: L.closed_main([a, "RIMMANDRAKE_TEST_LIST_EFFECT_NEVER_FILED_AT_ALL"]) == 1, "closed: a never-filed item reads 1")
    chk(lambda: L.closed_main([]) == 2, "closed: no ids is 2 (no answer), never 0")
    cli("claim", b, "--why", "selftest")
    chk(lambda: L.closed_main([b]) == 1 and L.closed_main([a, b], started=True) == 0,
        "closed --started: a claimed item passes only with --started")
    chk(lambda: L.closed_main(["RIMMANDRAKE_TEST_LIST_EFFECT_NEVER_FILED_AT_ALL"], started=True) == 1,
        "closed --started: a never-filed item still reads 1")
    saved = os.environ["RIMFLOW_LEDGER"]
    bad = os.path.join(X["root"], "torn.jsonl")
    with open(bad, "w") as f:
        f.write("{not json\n")
    os.environ["RIMFLOW_LEDGER"] = bad
    try:
        rc = L.closed_main([a])
    finally:
        os.environ["RIMFLOW_LEDGER"] = saved
    chk(lambda: rc == 2, "closed: an unreadable ledger is unmeasured (exit 2, got %s)" % rc)


def t_both_ticks_keep_an_operational_item_open_until_its_live_promise_holds():
    import list_dispatch as LD

    missing, plain, declared, blind = ["RIMMANDRAKE_TEST_CHECK_CLOSE_" + s for s in
                                       ("LIVE_MISSING", "PLAIN_WORK", "UNIT_DECLARES", "GIT_UNREADABLE")]
    check = "path-has:check-close.txt::READY"
    directory = "src/RimMandrake/Utils/systemd"
    line = "unit=y.timer max_age=1h"
    for iid in (missing, plain, declared, blind):
        chk(lambda iid=iid: file_item(iid, check)[0] == 0, "filed fixture item " + iid)
    with patch.dict(X, root=X["git"]):
        for name, body, subject in ((directory + "/x.timer", "[Timer]\n", missing),
                                     ("plain.py", "# ordinary work\n", plain),
                                     (directory + "/y.timer", "# Live: " + line + "\n[Timer]\n", declared),
                                     (directory + "/other.timer", "[Timer]\n", plain + "_OTHER\n\n" + plain)):
            page(name, body)
            _git("add", name)
            _git("commit", "-qm", subject)
        _git("update-ref", "refs/remotes/origin/main", "HEAD")
        page(directory + "/local.timer", "[Timer]\n")
        _git("add", directory + "/local.timer")
        _git("commit", "-qm", plain)
    fake_bin = os.path.join(X["state"], "bin")
    os.mkdir(fake_bin)
    systemctl = os.path.join(fake_bin, "systemctl")
    with open(systemctl, "w", encoding="utf-8") as f:
        f.write('#!/bin/sh\ncase "$2" in\nis-enabled) echo enabled;;\nis-active) echo active;;\n'
                'show) date +%s;;\n*) exit 2;;\nesac\n')
    os.chmod(systemctl, 0o755)
    fx = {"pause": lambda now: None, "blocked": lambda iid: None, "need": no_hand}

    def dispatch():
        facts = {"items": {missing: {"state": "open", "effect": check, "verdict": "holds", "events": 1}}, "runs": {}}
        return LD.tick(LD.load_cfg(), apply=True, fx={"facts": lambda st: facts, "account": lambda: (True, ""),
            "close": lambda iid, text, why: LD.close(iid, text, why, publish=False)})["items"][missing]

    with patch.dict(os.environ, PATH=fake_bin + os.pathsep + os.environ["PATH"],
                    RM_LIST_DISPATCH_DIR=os.path.join(X["state"], "dispatch")):
        with patch.dict(os.environ):
            row = dispatch()
        chk(lambda: world().items[missing].open, "list_dispatch leaves the timer item open without a live line (got %s)"
            % row["decision"])
        page("check-close.txt", "READY\n")
        _git("update-ref", "-d", "refs/remotes/origin/main")
        rows = LE().tick(apply=True, publish=False, root=X["root"], fx=fx)["items"]
        chk(lambda: world().items[blind].open and rows[blind]["decision"] == "blind"
            and "could not look" in rows[blind]["why"].lower(),
            "a failed origin/main read is could_not_look and closes nothing (got %s)" % rows[blind]["decision"])
        _git("update-ref", "refs/remotes/origin/main", "HEAD^")
        LE().tick(apply=True, publish=False, root=X["root"], fx=fx)
        chk(lambda: world().items[missing].open, "list_effect also leaves the timer item open without a live line")
        chk(lambda: world().items[plain].state == "done" and not world().items[plain].live,
            "a plain item closes without a promise even if a body, another id or a local commit touches a timer")
        chk(lambda: world().items[declared].live == line, "a holding live line from the item's committed timer is recorded")
        notes = [e["text"] for e in events() if e.get("id") == missing and e.get("event") == "note"]
        chk(lambda: len(notes) == 1 and directory + "/x.timer" in notes[0] and "rimflow close " + missing in notes[0]
            and "--live" in notes[0], "the two ticks write one note naming the timer and the command to pass")
        item_line = "unit=x.timer reading=%s max_age=1h" % os.path.join(X["root"], "timer-reading")
        with open(os.path.join(os.environ["RIMFLOW_ITEMS"], missing + ".md"), "w", encoding="utf-8") as f:
            f.write("## live\n" + item_line + "\n")
        rows = LE().tick(apply=True, publish=False, root=X["root"], fx=fx)["items"]
        chk(lambda: world().items[missing].open and "reading" in rows[missing]["why"],
            "a declared promise whose reading fails leaves the item open")
        page("timer-reading", "fresh\n")
        LE().tick(apply=True, publish=False, root=X["root"], fx=fx)
        chk(lambda: world().items[missing].state == "done" and world().items[missing].live == item_line,
            "the later tick records the item's own live line once it holds")


def main():
    top = tempfile.mkdtemp(prefix="selftest_list_effect_")
    X.update(root=os.path.join(top, "root"), git=os.path.join(top, "git"), state=os.path.join(top, "state"))
    os.makedirs(X["root"])
    os.makedirs(X["state"])
    keys = ("RIMFLOW_LEDGER", "RIMFLOW_ITEMS", "RIMFLOW_GITINDEX", "RIMFLOW_GIT_CWD", "RIMFLOW_PROBE", "RM_LIST_EFFECT_DIR",
            "RM_LIST_EFFECT_ROOT", "RM_CONTROL_DB", "RM_PIPELINE_PAUSE_FILE", "RM_DISPATCHER_STATE", "RM_ROLE_UNIT",
            "RM_RUN_TMP_ROOT", "RM_WORK_BUNDLE_DIR", "RM_HANDOFF_JOURNAL")
    saved = {k: os.environ.get(k) for k in keys}
    os.environ.update(RIMFLOW_LEDGER=os.path.join(top, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(top, "items"),
                      RIMFLOW_GITINDEX="off", RIMFLOW_GIT_CWD=X["git"], RIMFLOW_PROBE="no-reading", RM_LIST_EFFECT_DIR=X["state"],
                      RM_LIST_EFFECT_ROOT=X["root"], RM_CONTROL_DB=os.path.join(top, "control.db"),
                      RM_PIPELINE_PAUSE_FILE=os.path.join(top, "pause.json"),
                      RM_DISPATCHER_STATE=os.path.join(top, "dstate"), RM_RUN_TMP_ROOT=os.path.join(top, "runs"),
                      RM_WORK_BUNDLE_DIR=os.path.join(top, "bundles"), RM_HANDOFF_JOURNAL=os.path.join(top, "handoffs.jsonl"))
    os.environ.pop("RM_ROLE_UNIT", None)
    os.makedirs(os.environ["RIMFLOW_ITEMS"])
    try:
        try:
            import control as C
            import control_settings as CS
            C.init(os.environ["RM_CONTROL_DB"])
            CS.seed_fixture_store(os.environ["RM_CONTROL_DB"])
        except Exception as e:  # noqa: BLE001
            print("     (control store init raised %s: %s)" % (type(e).__name__, e))
        for t in (t_parse_reads_three_forms_and_never_raises,
                  t_holds_keeps_could_not_look_apart_from_fails,
                  t_a_cmd_check_leaves_no_temp_files,
                  t_a_cmd_check_that_names_this_machine_over_ssh_runs_here,
                  t_a_check_read_from_an_unpublished_file_is_refused_at_attach,
                  t_a_cmd_check_finds_a_windows_program_off_a_bare_path,
                  t_decide_closes_only_on_holds_and_leaves_an_item_with_no_check_alone,
                  t_a_check_that_already_holds_is_refused_at_attach_unless_seen_failing_at_filing,
                  t_file_and_effect_record_the_check_and_its_red_reading,
                  t_the_tick_closes_a_passing_item_as_the_pipelines_act_with_the_output,
                  t_the_tick_closes_nothing_on_fails_unmeasured_or_no_check,
                  t_the_tick_obeys_pause_and_pipe_off,
                  t_the_tick_launches_nothing_and_files_nothing,
                  t_a_refused_close_is_not_sent_again_unchanged, t_a_refused_close_a_run_can_repair_rings_no_one,
                  t_one_refusal_rings_once_and_never_while_a_live_run_works_the_item,
                  t_a_pending_ring_is_delivered_after_the_run_without_resending_close,
                  t_a_live_run_holds_its_item_and_the_tick_closes_it_after_the_run_ends,
                  t_live_holds_skip_unused_store_reads,
                  t_real_run_and_bundle_stores_hold_the_item,
                  t_a_beat_shares_store_reads_until_a_close_changes_them,
                  t_live_wait_keeps_no_unreferenced_evidence,
                  t_a_beat_prunes_closed_and_empty_item_state,
                  t_a_close_of_an_item_already_done_is_not_a_refusal, t_a_refused_close_says_its_own_cause, t_a_dry_beat_writes_nothing,
                  t_closed_reads_item_states_for_a_check, t_both_ticks_keep_an_operational_item_open_until_its_live_promise_holds):
            try:
                t()
            except Exception as e:  # noqa: BLE001
                chk(lambda: False, "%s (raised %s: %s)" % (t.__name__, type(e).__name__, str(e)[:300]))
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(top, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
