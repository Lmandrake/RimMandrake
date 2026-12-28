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
    chk(lambda: L.run("path-has:p.md::alpha", r)[0] == "holds", "path-has holds when the text is there")
    chk(lambda: L.run("path-has:p.md::gamma", r)[0] == "fails", "path-has fails when it is not")
    chk(lambda: L.run("path-has:none.md::x", r)[0] == "fails", "path-has on a missing page fails")
    chk(lambda: L.run("path-lacks:p.md::(open question)", r)[0] == "fails", "path-lacks fails while the text is there")
    chk(lambda: L.run("path-lacks:p.md::gamma", r)[0] == "holds", "path-lacks holds when it is gone")
    chk(lambda: L.run("path-lacks:none.md::x", r)[0] == "unmeasured", "path-lacks on a missing page is unmeasured")
    os.makedirs(os.path.join(r, "adir"), exist_ok=True)
    chk(lambda: L.run("path-has:adir::x", r)[0] == "unmeasured", "a path that is a folder is unmeasured")
    chk(lambda: L.run("cmd:true", r)[0] == "holds" and L.run("cmd:false", r)[0] == "fails", "cmd: exit 0 holds, 1 fails")
    chk(lambda: L.run("cmd:exit 2", r)[0] == "unmeasured", "cmd: exit 2 is unmeasured, not fails")
    chk(lambda: L.run("cmd:/no/such/program-xyz", r)[0] == "unmeasured", "cmd: a program that cannot start is unmeasured")
    chk(lambda: L.run("cmd:sleep 5", r, timeout=0.5)[0] == "unmeasured", "cmd: past its deadline is unmeasured")
    chk(lambda: L.run("cmd:test -f p.md", r)[0] == "holds", "cmd: runs from the root it is given")
    # OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ, third episode (2026-11-26): the list_dispatch tick has a bare
    # PATH, so a `cmd:python.exe ...` check exited 127 (unmeasured) and held the item. The runner adds the Windows dirs.
    import glob as _glob
    if os.path.exists("/proc/sys/fs/binfmt_misc/WSLInterop") and _glob.glob(
            "/mnt/c/Users/*/AppData/Local/Microsoft/WindowsApps/python.exe"):
        with patch.dict(os.environ, {"PATH": "/usr/bin:/bin"}):
            chk(lambda: L.run("cmd:command -v python.exe", r)[0] == "holds",
                "cmd: python.exe is found on a bare tick PATH (the Windows dirs are added)")
    chk(lambda: "/mnt/c/Windows/System32" in L.cmd_path("/usr/bin:/bin", wsl=True, isdir=lambda d: True,
                                                        globber=lambda g: ["/mnt/c/Users/x/WindowsApps"])
        .split(":") and L.cmd_path("/usr/bin:/bin", wsl=False) == "/usr/bin:/bin",
        "cmd_path adds the Windows dirs on WSL only, each once")
    chk(lambda: L.run("nonsense", r)[0] == "unmeasured", "an unreadable check is unmeasured")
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
        v, out = L.run("cmd:ssh mandrake@archmagi-wsl", r)
        chk(lambda: v == "unmeasured" and "REAL-SSH mandrake@archmagi-wsl" in out,
            "an ssh with no command reaches ssh and reads unmeasured")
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


def t_a_refused_close_names_its_repair():
    """`rimflow close` hands a refusal on with the repair that the closing run can do in the same run."""
    L = LE()
    iid = "RIMMANDRAKE_TEST_LIST_EFFECT_REFUSED_FOR_A_GUARD"
    for cause, _, _, repair in L.CLOSE_CAUSES:
        cut = ("close refused (%s): %s guard" % (cause, "context " * 120))[:600]
        chk(lambda: L.close_repair(iid, cut) == (cause, repair.format(item=iid)),
            "a named refusal keeps its repair after the body keyword is truncated: " + cause)
    legacy = "close refused (an owed criterion): close: A has not earned its close: guard this fix died 1 time(s)"
    chk(lambda: L.close_repair(iid, legacy)[0] == "a guard" and "cli.py guard " + iid in L.close_repair(iid, legacy)[1],
        "a readable specific guard cause outranks a legacy generic criterion heading")
    chk(lambda: L.close_repair(iid, "close refused (a cause this tool does not know): odd") is None
        and L.close_repair(iid, "") is None, "an unknown cause has no repair")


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
                  t_a_check_that_already_holds_is_refused_at_attach_unless_seen_failing_at_filing,
                  t_file_and_effect_record_the_check_and_its_red_reading,
                  t_a_refused_close_names_its_repair,
                  t_a_close_of_an_item_already_done_is_not_a_refusal, t_a_refused_close_says_its_own_cause):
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
