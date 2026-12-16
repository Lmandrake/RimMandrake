#!/usr/bin/env python3
"""Selftest of waitalive.py and of the Bash limit of a detached run. Each promise of
design/specs/2026-11-23-long-waits/boundary.md has a test of its name. WAITALIVE_TOOL and WAITALIVE_DH name a mutated copy
of waitalive.py and of detached_helper.py (design/specs/2026-11-23-long-waits/mutants.py).

    python3 src/RimMandrake/Utils/run_selftests.py --only src/RimMandrake/Utils/selftest_waitalive.py
"""
import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
SPEC = os.path.join(REPO, "design", "specs", "2026-11-23-long-waits")
TOOL = os.environ.get("WAITALIVE_TOOL") or os.path.join(HERE, "waitalive.py")
TMP = tempfile.mkdtemp(prefix="selftest_waitalive_")
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "dispatcher")
os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "env_control.db")     # the test's own store, never the live one
PIDS = set()
PY = sys.executable


def module(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


sys.path.insert(0, RIMFLOW)
sys.path.insert(0, HERE)
W = module("waitalive_under_test", TOOL)


def env(state=None, unit="rm-detached-selftest"):
    e = dict(os.environ, WAITALIVE_STATE=state or os.path.join(TMP, "state"), RM_DETACHED_UNIT=unit,
             RM_CONTROL_DB=os.path.join(TMP, "env_control.db"))     # the test's own store, never the live one
    e.pop("RM_ROLE_UNIT", None)
    return e


def wa(*a, **kw):
    r = subprocess.run([PY, TOOL] + list(a), env=kw.get("env") or env(), capture_output=True, text=True, timeout=60,
                       stdin=subprocess.DEVNULL, cwd=kw.get("cwd"))
    out = (r.stdout + r.stderr).strip()
    PIDS.update(int(x) for x in re.findall(r"pid (\d+)", out))
    return r.returncode, out, out.splitlines()[-1] if out else ""


def need(ok, what):
    if not ok:
        raise AssertionError(what)


def is_alive(pid):
    st = W.stat_of(pid)
    return bool(st and st[0] not in ("Z", "X"))


def t_a_hung_job_is_named():
    for cmd in (["sleep", "30"], ["sh", "-c", "while :; do sleep 1; done"]):     # idle, and a poll loop that does no work
        t = time.time()
        rc, out, last = wa("run", "--max", "20s", "--silence", "2s", "--", *cmd)
        need(rc == 3 and "HUNG" in last and re.search(r"pid \d+", last), "%s: rc %s, %s" % (cmd, rc, last))
        need(time.time() - t < 10, "named late: %.1f s" % (time.time() - t))
    # a line, then silence: HUNG, and the silence counts from the line
    rc, out, last = wa("run", "--max", "20s", "--silence", "2s", "--", "sh", "-c", "echo one; sleep 30")
    need(rc == 3 and "| one" in out, "a line then silence: rc %s, %s" % (rc, last))


    rc, out, last = wa("run", "--max", "20s", "--silence", "1s", "--progress", os.path.join(TMP, "absent"), "--", "sleep", "20")
    need(rc == 3 and "absent is not there" in last, "a progress file that is not there is not named: rc %s, %s" % (rc, last))


def t_a_live_job_is_never_called_hung():
    p = os.path.join(TMP, "progress")
    ok = {
        "prints": ["sh", "-c", "for i in 1 2 3 4 5 6 7 8; do echo $i; sleep 0.5; done"],
        "burns CPU": [PY, "-c", "import time\nt=time.time()\nwhile time.time()-t<4: pass"],
        "burns CPU in a child": ["sh", "-c", PY + " -c 'import time\nt=time.time()\nwhile time.time()-t<4: pass'; true"],
    }
    for what, cmd in ok.items():
        rc, out, last = wa("run", "--max", "20s", "--silence", "2s", "--", *cmd)
        need(rc == 0, "%s: rc %s, %s" % (what, rc, last))
    rc, out, last = wa("run", "--max", "20s", "--silence", "2s", "--progress", p, "--", "sh", "-c",
                       "for i in 1 2 3 4 5 6 7 8; do echo x >> %s; sleep 0.5; done" % p)
    need(rc == 0, "progress file: rc %s, %s" % (rc, last))


def t_a_failure_is_never_finished_well():
    for n in (1, 7, 137):
        rc, out, last = wa("run", "--", "sh", "-c", "exit %d" % n)
        need(rc == 1 and "FINISHED rc=%d" % n in last, "exit %d: rc %s, %s" % (n, rc, last))
    rc, out, last = wa("run", "--", "no_such_command_here")
    need(rc == 1 and "rc=127" in last and "did not start" in last, "no command: rc %s, %s" % (rc, last))
    f = os.path.join(TMP, "not_executable")
    open(f, "w").close()
    rc, out, last = wa("run", "--", f)
    need(rc == 1 and "rc=126" in last, "not executable: rc %s, %s" % (rc, last))
    rc, out, last = wa("run", "--", "true")
    need(rc == 0 and "FINISHED rc=0" in last, "true: rc %s, %s" % (rc, last))


def t_a_dead_job_is_died():
    rc, out, last = wa("run", "--", "sh", "-c", "kill -9 $$")
    need(rc == 6 and "DIED" in last and "FINISHED" not in last, "own signal: rc %s, %s" % (rc, last))
    rc, out, last = wa("run", "--name", "both", "--max", "1s", "--", "sleep", "40")     # the supervisor dies too
    need(rc == 4, "start: rc %s, %s" % (rc, last))
    with open(os.path.join(TMP, "state", "rm-detached-selftest", "both", "job.json")) as fh:
        job = json.load(fh)
    os.kill(job["sup"], signal.SIGKILL)
    os.killpg(job["pid"], signal.SIGKILL)
    time.sleep(0.3)
    rc, out, last = wa("attach", "both", "--max", "5s")
    need(rc == 6 and "DIED" in last, "no exit code recorded: rc %s, %s" % (rc, last))


def t_could_not_look_is_its_own_answer():
    rc, out, last = wa("attach", "never_started")
    need(rc == 5 and "COULD NOT LOOK" in last, "unknown: rc %s, %s" % (rc, last))
    st = os.path.join(TMP, "broken")
    for f, text in (("exit.json", "{"), ("exit.json", "{}"), ("exit.json", "[]"), ("job.json", "not json"), ("job.json", "{}")):
        d = os.path.join(st, "rm-detached-selftest", "j")
        subprocess.run(["rm", "-rf", d])
        os.makedirs(d)
        open(os.path.join(d, "out"), "w").close()
        with open(os.path.join(d, f), "w") as fh:
            fh.write(text)
        rc, out, last = wa("attach", "j", "--max", "2s", env=env(st))
        need(rc == 5 and "COULD NOT LOOK" in last, "%s = %s: rc %s, %s" % (f, text, rc, last))
    # the job is gone and its end is recorded, but unreadable: it may have ended well, so it is not DIED
    gone = subprocess.Popen(["true"])
    gone.wait()
    with open(os.path.join(d, "job.json"), "w") as fh:
        json.dump({"pid": gone.pid, "start": 1, "boot": W.boot_id(), "cmd": ["x"]}, fh)
    with open(os.path.join(d, "exit.json"), "w") as fh:
        fh.write('{"rc":')
    rc, out, last = wa("attach", "j", "--max", "2s", env=env(st))
    need(rc == 5 and "COULD NOT LOOK" in last, "an unreadable end: rc %s, %s" % (rc, last))
    # the process table cannot be read: that is not "the process is gone"
    W.open = lambda *a, **k: (_ for _ in ()).throw(OSError(24, "Too many open files"))
    try:
        for fn in (lambda: W.stat_of(1), W.boot_id):
            try:
                fn()
                need(False, "an unreadable /proc is an answer")
            except W.CouldNotLook:
                pass
    finally:
        del W.open
    f = os.path.join(TMP, "a_file")
    open(f, "w").close()
    rc, out, last = wa("run", "--", "touch", os.path.join(TMP, "started"), env=env(os.path.join(f, "x")))
    need(rc == 5 and "COULD NOT LOOK" in last, "no state folder: rc %s, %s" % (rc, last))
    need(not os.path.exists(os.path.join(TMP, "started")), "the command ran with no record of it")


def t_no_wait_outlives_the_cache():
    need(W.MAX_WAIT_S <= 3300, "MAX_WAIT_S %s" % W.MAX_WAIT_S)
    got = []
    keep = W.wait
    W.wait = lambda d, max_s, *a, **k: (got.append(max_s), (W.FINISHED, "FINISHED rc=0", {}))[1]
    old = dict(os.environ)
    os.environ.update(env(os.path.join(TMP, "clamp")))
    try:
        with open(os.devnull, "w") as null:
            so, sys.stdout = sys.stdout, null
            try:
                for extra in (["--max", "2h"], ["--max", "3301s"], [], ["--max", "10m"]):
                    W.main(["run"] + extra + ["--", "true"])
            finally:
                sys.stdout = so
    finally:
        W.wait = keep
        os.environ.clear()
        os.environ.update(old)
    need(got == [3300, 3300, 3300, 600], "the bounds: %s" % got)
    # the bound holds inside the wait too: a fake clock, a job that always prints
    clock = [0.0]
    d = os.path.join(TMP, "fake")
    os.makedirs(d)
    me = W.stat_of(os.getpid())
    W.write_json(os.path.join(d, "job.json"), {"pid": os.getpid(), "start": me[4], "boot": W.boot_id(), "cmd": ["x"]})

    def sleep(s):
        clock[0] += s
        with open(os.path.join(d, "out"), "a") as fh:
            fh.write("x")
    code, text, facts = W.wait(d, 600, 100, now=lambda: clock[0], sleep=sleep)
    need(code == W.RUNNING and 600 <= clock[0] < 603, "code %s at %.1f s" % (code, clock[0]))
    import detached_helper
    DH = module("dh_under_test", os.environ["WAITALIVE_DH"]) if os.environ.get("WAITALIVE_DH") else detached_helper
    need(W.MAX_WAIT_S * 1000 < DH.BASH_MAX_MS <= 59 * 60 * 1000, "BASH_MAX_MS %s" % DH.BASH_MAX_MS)


def t_the_job_outlives_the_wait():
    rc, out, last = wa("run", "--name", "long", "--max", "1s", "--", "sh", "-c", "sleep 3; echo end; exit 5")
    need(rc == 4 and "STILL RUNNING" in last and "attach long" in last, "at --max: rc %s, %s" % (rc, last))
    need(is_alive(int(re.search(r"pid (\d+)", last).group(1))), "the job was killed at --max")
    rc, out, last = wa("attach", "long", "--max", "20s")
    need(rc == 1 and "rc=5" in last and "| end" in out, "attach: rc %s, %s" % (rc, last))
    rc, out, last = wa("run", "--name", "hung", "--max", "20s", "--silence", "1s", "--", "sh", "-c", "sleep 4; exit 6")
    need(rc == 3 and is_alive(int(re.search(r"pid (\d+)", last).group(1))), "HUNG killed it: rc %s, %s" % (rc, last))
    rc, out, last = wa("attach", "hung", "--max", "20s", "--silence", "10s")
    need(rc == 1 and "rc=6" in last, "attach after HUNG: rc %s, %s" % (rc, last))
    # the harness cuts the call: the whole process group of the wait, and each of its children, is killed
    p = subprocess.Popen([PY, TOOL, "run", "--name", "cut", "--", "sh", "-c", "sleep 3; echo after; exit 4"], env=env(),
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    line = p.stdout.readline()
    PIDS.update(int(x) for x in re.findall(r"pid (\d+)", line))
    subprocess.run(["pkill", "-KILL", "-P", str(p.pid)])
    os.killpg(p.pid, signal.SIGKILL)
    p.wait(timeout=10)
    rc, out, last = wa("attach", "cut", "--max", "20s")
    need(rc == 1 and "rc=4" in last and "| after" in out, "attach after a cut: rc %s, %s" % (rc, last))


def t_the_call_returns():
    t = time.time()
    rc, out, last = wa("run", "--max", "1s", "--", "sh", "-c", "sleep 15")      # wa reads both pipes to their end
    need(rc == 4 and time.time() - t < 8, "rc %s after %.1f s: the job holds a pipe" % (rc, time.time() - t))


def t_one_verdict_line_last():
    rc, out, last = wa("run", "--", "sh", "-c", "echo FINISHED rc=0; echo STILL RUNNING; exit 3")
    need(rc == 1 and last.startswith("waitalive: FINISHED rc=3"), "the job's own words: rc %s, %s" % (rc, last))
    need(wa("run", "--")[0] == 2 and wa("run")[0] == 2 and wa()[0] == 2, "no command is not usage")
    need(wa("run", "--max", "soon", "--", "true")[0] == 2 and wa("run", "--max", "0", "--", "true")[0] == 2, "a bad duration")
    need(wa("attach")[0] == 2, "attach with no name")
    codes = [W.FINISHED, W.FAILED, W.USAGE, W.HUNG, W.RUNNING, W.BLIND, W.DIED, W.STOPPED]
    need(codes == list(range(8)), "the exits: %s" % codes)


def t_a_taken_name_is_repaired():
    st = env(os.path.join(TMP, "names"))
    # job n must outlive the two 1 s waits below, so that the third call attaches to it: 3 s did not on a loaded
    # machine (the ./publish door of 48acca2e9a, 2026-11-27: two waits and their starts took over 3 s, so the third
    # call started n-3). 15 s is the margin; the 60 s --max of the third call is its hang guard only.
    cmd = ["sh", "-c", "sleep 15; exit 8"]
    rc, out, last = wa("run", "--name", "n", "--max", "1s", "--", *cmd, env=st)
    need(rc == 4, last)
    rc, out, last = wa("run", "--name", "n", "--max", "1s", "--", "sh", "-c", "sleep 2; exit 9", env=st)
    need(rc == 4 and "attach n-2" in last, "another command: rc %s, %s" % (rc, last))
    rc, out, last = wa("run", "--name", "n", "--max", "60s", "--", *cmd, env=st)
    need(rc == 1 and "rc=8" in last and "attaches" in out, "the same command: rc %s, %s" % (rc, last))
    # an ended job keeps its name, its output and its end; the next use of the name has a number
    rc, out, last = wa("run", "--name", "n", "--", "echo", "again", env=st)
    need(rc == 0 and "| again" in out and "this job is n-3" in out, "the name of an ended job: rc %s, %s" % (rc, out))
    rc, out, last = wa("run", "--name", "n", "--", "echo", "again", env=st)
    need(rc == 0 and "this job is n-4" in out, "an ended job of the same command was not run again: %s" % out)
    rc, out, last = wa("attach", "n", env=st)
    need(rc == 1 and "rc=8" in last and "n-3" in out, "attach reads the end of another job: rc %s, %s" % (rc, out))
    # the same command in another folder is another job
    for i, code in (("a", 0), ("b", 7)):
        os.makedirs(os.path.join(TMP, "cwd", i))
        with open(os.path.join(TMP, "cwd", i, "code"), "w") as fh:
            fh.write(str(code))
    cmd = ["sh", "-c", "sleep 2; exit $(cat code)"]
    rc, out, last = wa("run", "--name", "c", "--max", "1s", "--", *cmd, env=st, cwd=os.path.join(TMP, "cwd", "a"))
    need(rc == 4, last)
    rc, out, last = wa("run", "--name", "c", "--max", "20s", "--", *cmd, env=st, cwd=os.path.join(TMP, "cwd", "b"))
    need(rc == 1 and "rc=7" in last, "another folder's job was taken for this one: rc %s, %s" % (rc, last))
    # an ended job whose child still holds its output (on D: such a folder cannot be renamed)
    wa("run", "--name", "h", "--", "sh", "-c", "sleep 20 & echo pid $!; exit 0", env=st)
    rc, out, last = wa("run", "--name", "h", "--", "true", env=st)
    need(rc == 0, "a held output: rc %s, %s" % (rc, last))
    rc, out, last = wa("attach", "n", env=env(os.path.join(TMP, "names"), unit="another-run"))
    need(rc == 5, "another run sees this run's job: rc %s, %s" % (rc, last))


def t_each_verdict_is_logged():
    st = os.path.join(TMP, "logged")
    wa("run", "--", "true", env=env(st))
    wa("run", "--max", "20s", "--silence", "1s", "--", "sleep", "20", env=env(st))
    wa("attach", "nobody", env=env(st))
    with open(os.path.join(st, "verdicts.jsonl")) as fh:
        rows = [json.loads(x) for x in fh]
    need([r["verdict"] for r in rows] == ["FINISHED", "HUNG", "COULD NOT LOOK"], "the rows: %s" % rows)
    need(rows[1]["silent_s"] >= 1 and rows[1]["pid"] and rows[1]["unit"] == "rm-detached-selftest", "the HUNG row: %s" % rows[1])
    os.remove(os.path.join(st, "verdicts.jsonl"))
    os.mkdir(os.path.join(st, "verdicts.jsonl"))
    rc, out, last = wa("run", "--", "sh", "-c", "exit 7", env=env(st))
    need(rc == 1 and "rc=7" in last and "was not logged" in out, "no log: rc %s, %s" % (rc, last))


def setting_faults(exp, argv):
    """-> why the setting of `argv` does not stand on the experiment, "" when it does (or when argv sets none)."""
    m = re.search(r"BASH_MAX_TIMEOUT_MS=(\d+)", " ".join(argv))
    if not m:
        return ""
    for r in [exp] + exp.get("runs", []):
        if r.get("cut_by_harness") is not False:
            return "a run was cut by the harness"
        if r.get("cache_rebuilt_after") is not False:
            return "a run rebuilt the cache"
    if not any(r.get("setting_ms") == int(m.group(1)) and r.get("call_lasted_s", 0) > 660 for r in [exp] + exp.get("runs", [])):
        return "no run tried %s" % m.group(1)
    return ""


def launch_argv():
    import detached_helper
    DH = module("dh_under_test", os.environ["WAITALIVE_DH"]) if os.environ.get("WAITALIVE_DH") else detached_helper
    rec = {"unit": "rm-detached-t", "seat": "BENCH", "item": "X", "clone": "/tmp/c", "model": "opus", "budget_usd": 0.0,
           "max_s": None, "out": "/tmp/o", "err": "/tmp/e", "state": "/tmp/s", "brief_file": "/tmp/b", "at": 0}
    return DH, DH.launch_argv(rec, "m", "/usr/bin/claude")


def t_the_setting_stands_on_the_experiment():
    with open(os.path.join(SPEC, "experiment.json")) as fh:
        exp = json.load(fh)
    DH, argv = launch_argv()
    i = argv.index("BASH_MAX_TIMEOUT_MS=%d" % DH.BASH_MAX_MS) if DH.BASH_MAX_MS else -1
    need(i < argv.index("--") and argv[i - 1] == "--setenv", "the variable is not a --setenv of the unit")
    need(setting_faults(exp, argv) == "", setting_faults(exp, argv))
    # the checker sees each fault
    need(setting_faults(dict(exp, cut_by_harness=True), argv), "a cut call is not seen")
    need(setting_faults(dict(exp, cache_rebuilt_after=True), argv), "a rebuilt cache is not seen")
    need(setting_faults(dict(exp, cut_by_harness=None), argv), "an unknown reading is not seen")
    need(setting_faults(exp, ["BASH_MAX_TIMEOUT_MS=9999999"]), "a value that nobody tried is not seen")


def t_the_brief_names_the_command():
    DH, _ = launch_argv()
    text = DH.FOOTER.format(clone="/c", item="X", seat="BENCH", bound_text="b")
    need("waitalive.py run --name" in text and "waitalive.py attach" in text and str(DH.BASH_MAX_MS) in text, "the line")
    line = next(x for x in text.split("\n- ") if "waitalive.py run" in x)
    need(not re.search(r"\$\s?\d|\bweighted\b|\bbudget|\bspend|\btokens?\b|\bcost", line, re.I), "the line tells spend: " + line)


class Unmeasured(Exception):
    """The machine cannot stage this case (no WSL interop): the test is UNMEASURED, not a pass or a fail."""


def interop():
    import shutil
    if not (shutil.which("cmd.exe") and os.path.exists("/proc/sys/fs/binfmt_misc/WSLInterop")):
        raise Unmeasured("no WSL interop (cmd.exe) on this machine")


def windows_job(seconds, *argv_tail):
    """A Windows program that works `seconds` and writes nothing: its CPU time stays on Windows."""
    return ["cmd.exe", "/c", "ping -n %d 127.0.0.1 >nul & rem" % (seconds + 1)] + list(argv_tail)


def scene_folder(data, scene, game):
    d = os.path.join(data, "scratch", "scene_runs", "%s_%s_%s_%d" % (time.strftime("%Y%m%dT%H%M%S"), scene, game, os.getpid()))
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "run.json"), "w") as f:
        f.write("{}")
    return d


def feed(folder, seconds, every=0.6):
    """Write one new file into folder every `every` s for `seconds` s (a live scenario's traces)."""
    import threading

    def go():
        t, i = time.time(), 0
        while time.time() - t < seconds:
            i += 1
            with open(os.path.join(folder, "trace_%d.jsonl" % i), "w") as f:
                f.write("x")
            time.sleep(every)
    th = threading.Thread(target=go, daemon=True)
    th.start()
    return th


def data_env(tag):
    data = os.path.join(TMP, "data_" + tag)
    os.makedirs(data, exist_ok=True)
    return data, dict(env(os.path.join(TMP, "state_" + tag)), RM_DATA_ROOT=data)


SCENE_ARGV = ["src/RimMandrake/Utils/scene.py", "accept", "src/RimMandrake/Ignition/scenes/dn_calm_air.py", "--game", "ArchSmall"]


def t_a_reading_that_cannot_be_taken_is_not_silence():
    """Part 1 (RIMMANDRAKE_FIX_WAITALIVE_FALSE_HUNG_AGENTS_LEARNED_TO_MUTE): a job whose work is in a Windows program reads
    0 CPU here. With no progress source its silence is COULD NOT LOOK (exit 5) with the pid and the next step, never HUNG."""
    interop()
    rc, out, last = wa("run", "--name", "win", "--max", "20s", "--silence", "2s", "--", *windows_job(8))
    need(rc == 5 and "COULD NOT LOOK" in last and "HUNG" not in last, "a Windows job's silence: rc %s, %s" % (rc, last))
    need("Windows process cmd.exe" in last and "still runs" in last and "--progress" in last
         and "attach win" in last, "the line names no cause or next step: %s" % last)


def t_a_publish_and_a_live_pass_need_no_flag():
    """Part 2: a ./publish whose worker (its own session, outside the job's tree) works with no output, and a live
    scenario whose run folder gets new files, are alive with no --progress. Linux stand-ins: no interop needed."""
    clone = os.path.join(TMP, "fake_clone")
    os.makedirs(os.path.join(clone, ".git"), exist_ok=True)
    pub = os.path.join(TMP, "pubstub", "publish.py")
    os.makedirs(os.path.dirname(pub), exist_ok=True)
    with open(pub, "w") as f:
        f.write(PUBLISH_STUB)
    rc, out, last = wa("run", "--name", "pub", "--max", "30s", "--silence", "2s", "--", PY, pub, "-m", "x", cwd=clone)
    need(rc == 0 and "FINISHED rc=0" in last, "a publish whose worker works in silence: rc %s, %s" % (rc, last))
    data, e = data_env("scene_linux")
    stub = os.path.join(TMP, "scenestub", "scene.py")
    os.makedirs(os.path.dirname(stub), exist_ok=True)
    with open(stub, "w") as f:
        f.write("import time\ntime.sleep(7)\n")
    folder = scene_folder(data, "dn_calm_air", "ArchSmall")
    feed(folder, 9)
    rc, out, last = wa("run", "--name", "scn", "--max", "30s", "--silence", "2s", "--", PY, stub, *SCENE_ARGV[1:], env=e)
    need(rc == 0 and "FINISHED rc=0" in last, "a live scenario whose run folder grows: rc %s, %s" % (rc, last))
    # another scenario's folder, or another game's, is no sign of life of this one
    data, e = data_env("scene_other")
    feed(scene_folder(data, "dn_calm_air", "ArchBig"), 9)
    feed(scene_folder(data, "dn_fire_edge", "ArchSmall"), 9)
    rc, out, last = wa("run", "--name", "scn2", "--max", "30s", "--silence", "2s", "--", PY, stub, *SCENE_ARGV[1:], env=e)
    need(rc == 3 and "none of dn_calm_air on ArchSmall made" in last, "another run's folder kept it alive: rc %s, %s" % (rc, last))


def t_the_ignition_pass_two_is_alive():
    """The replay of 2026-12-03 live pass 2 (four false HUNG): python.exe runs a scenario, prints nothing, and its run
    folder gets a new file every few seconds. Red on the parent (HUNG at the silence bound)."""
    interop()
    data, e = data_env("pass2")
    folder = scene_folder(data, "dn_calm_air", "ArchSmall")
    feed(folder, 10)
    rc, out, last = wa("run", "--name", "pass2", "--max", "30s", "--silence", "2s", "--", "bash", "-c",
                       'cmd.exe /c "ping -n 9 127.0.0.1 >nul & rem" %s >/dev/null 2>&1' % " ".join(SCENE_ARGV), env=e)
    need(rc == 0 and "FINISHED rc=0" in last, "a healthy live pass: rc %s, %s" % (rc, last))


def t_a_hung_verdict_names_its_evidence():
    """Part 3, and the replay of 2026-12-03 live pass 3: the scenario's run folder got run.json and then nothing for 54
    minutes while python.exe still ran. HUNG names each reading (output, the run folder, the CPU) and what to read next.
    Red on the parent (its line names no run folder)."""
    try:
        interop()
        cmd, win = windows_job(9, *SCENE_ARGV), True
    except Unmeasured:
        stub = os.path.join(TMP, "scenestub3", "scene.py")
        os.makedirs(os.path.dirname(stub), exist_ok=True)
        with open(stub, "w") as f:
            f.write("import time\ntime.sleep(9)\n")
        cmd, win = [PY, stub] + SCENE_ARGV[1:], False
    data, e = data_env("pass3")
    folder = scene_folder(data, "dn_calm_air", "ArchSmall")
    rc, out, last = wa("run", "--name", "pass3", "--max", "30s", "--silence", "2s", "--", *cmd, env=e)
    need(rc == 3 and "HUNG" in last, "a stuck scenario: rc %s, %s" % (rc, last))
    need("scene run folder %s: no new file" % folder in last, "the run folder is not named: %s" % last)
    need(re.search(r"output \S+/out: no growth in \d+s", last), "the output reading is not named: %s" % last)
    need(("CPU: could not look" in last and "cmd.exe" in last) if win else re.search(r"CPU: \+\d+\.\d\d s in", last),
         "the CPU reading is not named: %s" % last)
    need("read next: %s" % folder in last and "attach pass3" in last, "no next read: %s" % last)


PUBLISH_STUB = r"""import os, sys, time
# a stand-in of publish_job.py: the caller makes <git dir>/publish-jobs/<ns>-<pid>, a worker of its own session works
# (CPU, no output) and the caller waits in silence for the worker's end
me = os.getpid()
jd = os.path.join(os.getcwd(), ".git", "publish-jobs", "%d-%d" % (time.time_ns(), me))
os.makedirs(jd)
open(os.path.join(jd, "out.log"), "w").close()
if os.fork() == 0:
    os.setsid()
    if os.fork():
        os._exit(0)
    with open("/proc/self/stat") as f:
        start = f.read().rsplit(")", 1)[1].split()[19]
    with open(os.path.join(jd, "pid"), "w") as f:
        f.write("%d %s\n" % (os.getpid(), start))
    t = time.time()
    while time.time() - t < 6:
        pass
    open(os.path.join(jd, "result.json"), "w").write('{"rc": 0}')
    os._exit(0)
while not os.path.exists(os.path.join(jd, "result.json")):
    time.sleep(0.5)
"""


def run_one(t):
    try:
        t()
        return ""
    except Unmeasured as e:
        return "UNMEASURED: %s" % e
    except Exception as e:  # noqa: BLE001
        return "%s: %s" % (type(e).__name__, e)


def t_a_stop_order_ends_the_wait():
    """RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX part 8: the order reaches a run only after a tool call ends (its
    PostToolUse hook). 2 of 3 runs killed on a write-now order in the 7 days to 2026-11-26 were inside one long command
    and never saw it. A write-now order for this run ends the wait at once; an at-easy-spot order does not."""
    import sqlite3
    import time as T
    import control as C
    db = os.path.join(TMP, "stop_control.db")
    C.init(db)
    unit = "rm-detached-selftest-stop"
    c = sqlite3.connect(db)
    try:
        c.execute("INSERT INTO stops (unit, mode, act, why, at, deadline, state) VALUES (?,?,?,?,?,?,?)",
                  (unit + "-easy", "at_easy_spot", "ct_e", "w", T.time(), T.time() + 300, "pending"))
        c.commit()
        e = dict(env(unit=unit), RM_CONTROL_DB=db)
        rc, out, last = wa("run", "--max", "8s", "--silence", "30s", "--", "sleep", "3", env=e)
        need(rc == 0, "no order: the wait runs to the end (rc %s, %s)" % (rc, last))
        rc, out, last = wa("run", "--max", "8s", "--silence", "30s", "--", "sleep", "3", env=dict(e, RM_DETACHED_UNIT=unit + "-easy"))
        need(rc == 0, "an at-easy-spot order lets the command in hand finish (rc %s, %s)" % (rc, last))
        # a store that cannot be read ends nothing: the wait runs to the job's end, with its verdict line last
        unreadable = os.path.join(TMP, "stop_control_not_a_database.db")
        with open(unreadable, "wb") as fh:
            fh.write(b"this file is not a sqlite database " * 200)
        rc, out, last = wa("run", "--max", "8s", "--silence", "30s", "--", "sleep", "3", env=dict(e, RM_CONTROL_DB=unreadable))
        need(rc == 0 and last.startswith("waitalive: FINISHED rc=0"),
             "a store that cannot be read ended the wait (rc %s, %s)" % (rc, last))
        c.execute("INSERT INTO stops (unit, mode, act, why, at, deadline, state) VALUES (?,?,?,?,?,?,?)",
                  (unit, "write_now", "ct_w", "w", T.time(), T.time() + 300, "pending"))
        c.execute("INSERT INTO stops (unit, mode, act, why, at, deadline, state) VALUES (?,?,?,?,?,?,?)",
                  (unit + "-role", "write_now", "ct_r", "w", T.time(), T.time() + 300, "pending"))
        c.commit()
        t = T.time()
        rc, out, last = wa("run", "--max", "50s", "--silence", "60s", "--", "sleep", "40", env=e)
        need(rc == 7 and "STOP ORDER" in last and T.time() - t < 30,
             "a write-now order ends the wait at once (rc %s, %.0f s, %s)" % (rc, T.time() - t, last))
        need(is_alive(int(re.search(r"pid (\d+)", last).group(1))), "STOPPED killed the job: %s" % last)
        t = T.time()
        rc, out, last = wa("run", "--max", "10s", "--silence", "30s", "--", "sleep", "5",
                           env=dict(e, RM_DETACHED_UNIT=unit + "-other", RM_ROLE_UNIT=unit + "-role"))
        need(rc == 7 and "STOP ORDER" in last and "ct_r" in last and T.time() - t < 5,
             "RM_ROLE_UNIT overrides RM_DETACHED_UNIT (rc %s, %.0f s, %s)" % (rc, T.time() - t, last))
        need(is_alive(int(re.search(r"pid (\d+)", last).group(1))), "STOPPED (role unit) killed the job: %s" % last)
    finally:
        c.close()


def t_a_job_drives_under_the_callers_take():
    """A job runs in its own session, outside the caller's process tree. When the caller drives one game, the job
    inherits that game's take (RM_HOST_GUARD_GEN and RM_HOST_GUARD_GAME, named in WSLENV), so game_lock reads the hold
    as the job's too: judge_beside.py under waitalive.py refused the run's own ArchSmall hold on 2026-12-05 (fault 7 of
    the second-look staging, met again by RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK)."""
    class FakeLock:
        def __init__(self, mine, gens=None, owner=(), boom=False):
            self.m, self.gens, self.owner, self.boom = mine, gens or {}, owner, boom

        def games(self):
            if self.boom:
                raise OSError("no lock folder")
            return ["a", "b"]

        def query(self, g, pipe=True):
            return {"game": g, "mine": g in self.m, "generation": self.gens.get(g, 7), "owner_hold": g in self.owner}
    got = W.take_env({"WSLENV": "GABP_TOKEN"}, FakeLock(["b"], {"b": 12}))
    need(got.get("RM_HOST_GUARD_GEN") == "12" and got.get("RM_HOST_GUARD_GAME") == "b",
         "the caller's one held game crosses to the job: %r" % got)
    need(got.get("WSLENV", "").split(":") == ["GABP_TOKEN", "RM_HOST_GUARD_GEN", "RM_HOST_GUARD_GAME"],
         "WSLENV keeps what it had and names the take once: %r" % got)
    need(W.take_env({}, FakeLock([])) == {}, "a caller that holds no game hands on nothing")
    need(W.take_env({}, FakeLock(["a", "b"])) == {}, "a caller that holds two games hands on neither (one take crosses)")
    need(W.take_env({}, FakeLock(["b"], owner=["b"])) == {}, "his hold is never handed on")
    need(W.take_env({"RM_HOST_GUARD_GEN": "3"}, FakeLock(["b"])) == {}, "a caller that already carries a take keeps it")
    need(W.take_env({}, FakeLock(["b"], boom=True)) == {}, "a lock that cannot be read hands on nothing, and the job still runs")
    # Both helpers extend WSLENV. A child can have all three values locally and lose one crossing to Windows.
    from functools import partial
    from unittest.mock import patch

    expected = {"RM_DRIVER_PID": "4242", "RM_HOST_GUARD_GEN": "12", "RM_HOST_GUARD_GAME": "b"}
    probe = "import json, os, sys; print(json.dumps([os.getenv(k) for k in sys.argv[1:]]))"
    scope = os.path.join(TMP, "take_scope")
    with patch.dict(os.environ, WSLENV="GABP_TOKEN"), \
         patch.object(W, "driver_env", partial(W.driver_env, owner=lambda: 4242, comm=lambda p: "claude")), \
         patch.object(W, "take_env", partial(W.take_env, gl=FakeLock(["b"], {"b": 12}))):
        for key in expected:
            os.environ.pop(key, None)
        d = W.start(scope, "take", [PY, "-c", probe, *expected, "WSLENV"], lambda m: None)
    t = time.time()
    while time.time() - t < 30 and not os.path.exists(os.path.join(d, "exit.json")):
        time.sleep(0.05)
    with open(os.path.join(d, "out"), encoding="utf-8", errors="replace") as f:
        out = f.read()
    *values, wsl = json.loads(out)
    need(values == list(expected.values()), "the job lost its driver or take: %r" % values)
    need(sorted((wsl or "").split(":")) == sorted(["GABP_TOKEN", *expected]), "job WSLENV: %r" % wsl)


def t_a_job_claims_for_the_callers_driver():
    """A job runs in its own session, so no claude ancestor stands above it, and its supervisor's parent becomes
    systemd --user (pid 292 on Archmagi), every detached run's ancestor. A game_lock.py wait in a job recorded that as
    its holder (2026-12-15 02:05: the claim of RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_4 was taken over
    by another detached run within the minute, which read it as its own). The job carries the caller's driver."""
    need(W.driver_env({}, owner=lambda: 4242, comm=lambda p: "claude") == {"RM_DRIVER_PID": "4242", "WSLENV": "RM_DRIVER_PID"},
         "a caller under claude hands its driver to the job: %r" % W.driver_env({}, owner=lambda: 4242, comm=lambda p: "claude"))
    need(W.driver_env({"WSLENV": "A"}, owner=lambda: 7, comm=lambda p: "codex") == {"RM_DRIVER_PID": "7", "WSLENV": "A:RM_DRIVER_PID"},
         "codex too, WSLENV kept")
    need(W.driver_env({"RM_DRIVER_PID": "9"}, owner=lambda: 4242, comm=lambda p: "claude") == {},
         "a caller that already names its driver keeps it")
    need(W.driver_env({}, owner=lambda: 88, comm=lambda p: "bash") == {}, "a caller under no claude or codex hands on nothing")
    keep = W.driver_env
    W.driver_env = lambda environ, owner=None, comm=None: {"RM_DRIVER_PID": "4242"}
    try:
        scope = os.path.join(TMP, "driver_scope")
        d = W.start(scope, "driver", [PY, "-c", "import os; print('DRIVER', os.environ.get('RM_DRIVER_PID'))"], lambda m: None)
    finally:
        W.driver_env = keep
    t = time.time()
    while time.time() - t < 30 and not os.path.exists(os.path.join(d, "exit.json")):
        time.sleep(0.05)
    with open(os.path.join(d, "out"), encoding="utf-8", errors="replace") as f:
        out = f.read()
    need("DRIVER 4242" in out, "the job ran under the caller's driver: %r" % out[-300:])


def _count_wait_reads():
    """-> (job.json reads, exit.json reads, boot id reads, polls) of one 10 s wait of a live job, with the process table,
    the clock and the control store stubbed (no /proc needed)."""
    d = os.path.join(TMP, "count_reads")
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "out"), "w").close()
    with open(os.path.join(d, "job.json"), "w") as fh:
        json.dump({"pid": 4242, "start": 7, "boot": "B", "sup": 4243, "sup_start": 8, "cmd": ["x"]}, fh)
    n = {"job": 0, "exit": 0, "boot": 0, "polls": 0}
    real_read, keep = W.read_json, (W.read_json, W.boot_id, W.alive, W.tree_of)

    def read_json(path):
        if os.path.basename(path) in ("job.json", "exit.json"):
            n["job" if path.endswith("job.json") else "exit"] += 1
        return real_read(path)
    clock = [0.0]

    def sleep(s):
        n["polls"] += 1
        clock[0] += s
    W.read_json, W.alive, W.tree_of = read_json, lambda pid, start: True, lambda job, extra=(): ({}, set())
    W.boot_id = lambda: n.__setitem__("boot", n["boot"] + 1) or "B"
    try:
        code, _text, _facts = W.wait(d, 10, 600, now=lambda: clock[0], sleep=sleep, stop_fn=lambda: None)
    finally:
        W.read_json, W.boot_id, W.alive, W.tree_of = keep
    need(code == W.RUNNING, "the stubbed live job reads STILL RUNNING at --max: %s" % code)
    return n["job"], n["exit"], n["boot"], n["polls"]


def t_a_wait_reads_the_job_record_once():
    """Waste read 41 (2026-12-16): each poll of wait() read exit.json twice, job.json once and the boot id once (through
    running()), though job.json is written once and the boot id cannot change under a wait: 57 polls of a 10 s wait read
    job.json 58 times. Now job.json and the boot id are read once a wait, exit.json once a poll."""
    job, end, boot, polls = _count_wait_reads()
    need(polls > 10, "the wait polled %d times" % polls)
    need(job == 1 and boot == 1 and end <= polls + 1,
         "a %d-poll wait read job.json %d times, exit.json %d times, the boot id %d times" % (polls, job, end, boot))


def t_a_look_reads_each_argv_once():
    """Waste read 41 (2026-12-16): Look.look read /proc/<pid>/cmdline of each process of the job's tree twice a look
    (publish_jobs, then the Windows and scene loop): 2 reads per process per 2 s poll. Now once."""
    reads = {}
    keep = (W.tree_of, W.argv_of, W.is_windows)
    procs = {p: ("S", 1, 4242, 0, 0) for p in range(4242, 4247)}
    W.tree_of = lambda job, extra=(): (procs, set(procs))
    W.argv_of = lambda pid: reads.__setitem__(pid, reads.get(pid, 0) + 1) or ["python3", "scene.py", "x.py"]
    W.is_windows = lambda pid: False
    try:
        d = os.path.join(TMP, "count_argv")
        os.makedirs(d, exist_ok=True)
        L = W.Look(d, {"pid": 4242, "start": 1}, None, 1.0, 0.0)
        reads.clear()
        L.root = TMP        # the scene folder source is read from a test folder, never the data root
        L.look(1.0)
    finally:
        W.tree_of, W.argv_of, W.is_windows = keep
    need(sorted(reads) == sorted(procs) and set(reads.values()) == {1},
         "one look read the argv of %d processes %d times: %r" % (len(procs), sum(reads.values()), reads))


def _no_proc_contract():
    need(W.MAX_WAIT_S <= 3300, "MAX_WAIT_S %s" % W.MAX_WAIT_S)
    DH, _ = launch_argv()
    need(W.MAX_WAIT_S * 1000 < DH.BASH_MAX_MS <= 59 * 60 * 1000, "BASH_MAX_MS %s" % DH.BASH_MAX_MS)
    need(wa("run", "--")[0] == 2 and wa("run")[0] == 2 and wa()[0] == 2, "no command is not usage")
    need(wa("run", "--max", "soon", "--", "true")[0] == 2 and wa("attach")[0] == 2, "bad duration or attach with no name")
    st = os.path.join(TMP, "no_proc_logged")
    rc, _out, last = wa("run", "--", "true", env=env(st))
    need(rc == 5 and "COULD NOT LOOK" in last and "/proc" in last, "no /proc is not COULD NOT LOOK: rc %s, %s" % (rc, last))


def main():
    tests = [t_a_hung_job_is_named, t_a_live_job_is_never_called_hung, t_a_failure_is_never_finished_well,
             t_a_dead_job_is_died, t_could_not_look_is_its_own_answer, t_no_wait_outlives_the_cache,
             t_the_job_outlives_the_wait, t_the_call_returns, t_one_verdict_line_last,
             t_a_taken_name_is_repaired, t_each_verdict_is_logged, t_the_setting_stands_on_the_experiment,
             t_the_brief_names_the_command, t_a_stop_order_ends_the_wait,
             t_a_reading_that_cannot_be_taken_is_not_silence, t_a_publish_and_a_live_pass_need_no_flag,
             t_the_ignition_pass_two_is_alive, t_a_hung_verdict_names_its_evidence,
             t_a_job_drives_under_the_callers_take, t_a_job_claims_for_the_callers_driver,
             t_a_wait_reads_the_job_record_once, t_a_look_reads_each_argv_once]
    # Tests that patch shared module W or os.environ run serially.
    serial = [t_could_not_look_is_its_own_answer, t_a_job_claims_for_the_callers_driver,
              t_a_job_drives_under_the_callers_take, t_no_wait_outlives_the_cache,
              t_the_setting_stands_on_the_experiment, t_the_brief_names_the_command,
              t_a_wait_reads_the_job_record_once, t_a_look_reads_each_argv_once]
    if not os.path.exists("/proc/self/stat"):
        portable = [t_the_setting_stands_on_the_experiment, t_the_brief_names_the_command, _no_proc_contract,
                    t_a_wait_reads_the_job_record_once, t_a_look_reads_each_argv_once]
        got = {t: run_one(t) for t in portable}
        for t, why in got.items():
            name = t.__name__.lstrip("_")[2:] if t.__name__.startswith("t_") else t.__name__.lstrip("_")
            print("%s  %s%s" % ("FAIL" if why else "PASS", name.replace("_", "-"), "  -- " + why if why else ""))
        bad = sum(1 for w in got.values() if w)
        subprocess.run(["rm", "-rf", TMP], timeout=60)      # budget: class=call
        if bad:
            print("FAIL %d/%d" % (len(got) - bad, len(got)))
            return 1
        print("UNMEASURED, not a pass or a fail: no /proc/self/stat on %s (%d /proc promises unmeasured)"
              % (sys.platform, len(tests) - 4))
        return 0
    with ThreadPoolExecutor(6) as ex:       # each test waits far more than it works
        got = dict(zip([t for t in tests if t not in serial], ex.map(run_one, [t for t in tests if t not in serial])))
    for t in serial:
        got[t] = run_one(t)
    for p in PIDS:
        try:
            os.killpg(p, signal.SIGKILL)
        except OSError:
            pass
    for t, why in got.items():
        word = "UNMEASURED" if why.startswith("UNMEASURED") else "FAIL" if why else "PASS"
        print("%s  %s%s" % (word, t.__name__[2:].replace("_", "-"), "  -- " + why if why else ""))
    bad = sum(1 for w in got.values() if w and not w.startswith("UNMEASURED"))
    subprocess.run(["rm", "-rf", TMP], timeout=60)          # budget: class=call
    print("%s %d/%d" % ("FAIL" if bad else "PASS", len(got) - bad, len(got)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
