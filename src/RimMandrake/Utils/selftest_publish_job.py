#!/usr/bin/env python3
"""Selftest of publish_job.py: a ./publish outlives the command that started it, and a second call reads its end.
Page: design/specs/2026-11-29-publish-outlives-its-caller/boundary.md. One test per promise, named as the promise.

The red case is 2026-11-29: three publishes waited for a tree-check slot past the 10-minute limit of the command that
started them, and each was killed with its commit made but not landed. Here a planted holder takes the one slot, the
caller is killed the way a tool limit kills (SIGKILL of its process group and of every process under it), then the
holder lets go.

    python3 selftest_publish_job.py        exit 0 all green, 1 a red
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import shared_lists

PUBLISH_PY = os.path.join(HERE, "publish.py")
BASE = tempfile.mkdtemp(prefix="pubjob-", dir=os.path.expanduser("~/.cache"))
# at the door this test runs under a publish that holds a slot: a holder that inherits the mark passes the gate at once
# and holds nothing (treecheck_slots.HELD_ENV), so every process here starts without it
for _k in ("RM_TREECHECK_SLOT_HELD", "PUBLISH_INLINE", "PUBLISH_JOB"):
    os.environ.pop(_k, None)
__import__("atexit").register(shutil.rmtree, BASE, True)
TREE_CHECKS = os.path.join("src", "RimMandrake", "Utils", "publish_tree_checks.json")
GATE = os.path.join(BASE, ".treecheck-slots")
FAILS = []
# budget: danger=a publish that never lands (the code before this page: the killed caller took the publish with it)
# budget: holds the test with no end; evidence=that code; longest=4s (a landing here after the holder let go, load 30,
# budget: 2026-11-29), 30x
LAND_WAIT_S = 120
# budget: danger=a second call that never returns holds the test; longest=4s here (2026-11-29), 30x
CALL_S = 120

HOLDER = r'''
import importlib.util, os, sys, time
spec = importlib.util.spec_from_file_location("treecheck_slots", sys.argv[1]); m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
with m.Gate(sys.argv[2], n=1, say_s=0.5, poll_s=0.05) as g:
    g.take("tree checks")
    open(sys.argv[3], "w").write("in")
    time.sleep(600)
'''

PROBE = r'''
import os
with open(os.environ["PUBJOB_PROBE_LOG"], "a") as f:
    f.write("probe %s\n" % ("JOB-ENV-SEEN" if os.environ.get("PUBLISH_JOB") else "clean"))
print("probe green")
'''


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        FAILS.append(what)


def g(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def clone(tmp):
    """Return a work clone whose source edit selects one pipeline probe and takes the tree-check slot."""
    bare, seed, work = (os.path.join(tmp, n) for n in ("origin.git", "seed", "work"))
    g("init", "-q", "--bare", "-b", "main", bare, cwd=tmp)
    g("clone", "-q", bare, seed, cwd=tmp)
    real = json.load(open(os.path.join(HERE, "publish_tree_checks.json"), encoding="utf-8"))
    os.makedirs(os.path.join(seed, os.path.dirname(TREE_CHECKS)))
    json.dump({"timeout_s": 120, "skip_when_only": real["skip_when_only"], "checks": []},
              open(os.path.join(seed, TREE_CHECKS), "w"))
    shared_lists.write_pipeline_tests(seed, {"pipeline_files": ["src/*.py"], "tests": [
        {"test": "probe.py", "inputs": ["src/*.py"]},
    ]})
    open(os.path.join(seed, "probe.py"), "w").write(PROBE)
    os.makedirs(os.path.join(seed, "src"), exist_ok=True)
    open(os.path.join(seed, "src", "x.py"), "w").write("x = 1\n")
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
        g("config", k, v, cwd=seed)
    g("add", "-A", cwd=seed)
    g("commit", "-q", "-m", "base", cwd=seed)
    g("push", "-q", "origin", "HEAD:main", cwd=seed)
    g("clone", "-q", bare, work, cwd=tmp)
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
        g("config", k, v, cwd=work)
    return work, bare


def env_for(tmp):
    # PUBLISH_SMALL_LANE_MAX=1: the one pipeline test here stands for a wide publish that waits for the held slot
    e = dict(os.environ, PUBLISH_RM_ROOT=BASE, RM_TREECHECK_SLOTS="1", PUBJOB_PROBE_LOG=os.path.join(tmp, "probe.log"),
             PUBLISH_SMALL_LANE_MAX="1")
    for k in ("RM_TREECHECK_SLOT_HELD", "PUBLISH_INLINE", "PUBLISH_JOB"):
        e.pop(k, None)
    return e


def probes(tmp):
    p = os.path.join(tmp, "probe.log")
    return open(p).read().split("\n")[:-1] if os.path.exists(p) else []


def hold(tmp):
    """-> a planted holder of the one slot, once it holds."""
    flag = os.path.join(tmp, "held.flag")
    h = subprocess.Popen([sys.executable, "-c", HOLDER, os.path.join(HERE, "treecheck_slots.py"), GATE, flag],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + 20
    while not os.path.exists(flag) and time.time() < deadline:
        time.sleep(0.05)
    check(os.path.exists(flag), "sanity: the planted holder holds the slot")
    return h


def descendants(pid):
    kids, out = {}, []
    if sys.platform == "darwin":
        r = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True, check=False)
        for ln in r.stdout.splitlines():
            parts = ln.split()
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                kids.setdefault(int(parts[1]), []).append(int(parts[0]))
    else:
        for d in os.listdir("/proc"):
            if d.isdigit():
                try:
                    kids.setdefault(int(open("/proc/%s/stat" % d).read().rsplit(")", 1)[1].split()[1]), []).append(int(d))
                except (OSError, ValueError, IndexError):
                    pass
    todo = [pid]
    while todo:
        p = todo.pop()
        for c in kids.get(p, []):
            out.append(c)
            todo.append(c)
    return out


def start_caller(work, tmp, args, name):
    """A shell that runs ./publish, as the tool's Bash call does: its own process group, its output in a file."""
    log = os.path.join(tmp, name + ".log")
    cmd = "%s %s %s" % (sys.executable, PUBLISH_PY, " ".join(_q(a) for a in args))
    p = subprocess.Popen(["bash", "-c", cmd], cwd=work, env=env_for(tmp), stdout=open(log, "w"),
                         stderr=subprocess.STDOUT, start_new_session=True)
    return p, log


def _q(a):
    import shlex
    return shlex.quote(a)


def wait_text(log, text, s=20):
    deadline = time.time() + s
    while time.time() < deadline:
        if text in (open(log).read() if os.path.exists(log) else ""):
            return True
        time.sleep(0.05)
    return False


def kill_like_a_tool_limit(p):
    """SIGKILL the caller's whole process group and every process under its shell (a tree kill)."""
    tree = descendants(p.pid)
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except OSError:
        pass
    for c in tree:
        try:
            os.kill(c, signal.SIGKILL)
        except OSError:
            pass
    p.wait()


def origin_has(bare, subject, s=LAND_WAIT_S):
    deadline = time.time() + s
    while time.time() < deadline:
        r = subprocess.run(["git", "log", "-1", "--format=%H %s", "main"], cwd=bare, capture_output=True, text=True)
        if r.stdout.strip().endswith(" " + subject):
            return r.stdout.split()[0]
        time.sleep(0.2)
    return None


def again(work, tmp, args, stdin=None):
    r = subprocess.run([sys.executable, PUBLISH_PY] + args, cwd=work, env=env_for(tmp), capture_output=True, text=True,
                       timeout=CALL_S, input=stdin)
    return r


STATE = {}      # what one promise's scene leaves for the next promise that reads it (the order is main()'s)


def t_a_killed_caller_still_lands(tmp):
    work, bare = clone(tmp)
    h = hold(tmp)
    open(os.path.join(work, "src", "x.py"), "a").write("y = 2\n")
    args = ["-m", "killed caller lands", "src/x.py"]
    p, log = start_caller(work, tmp, args, "first")
    waited = wait_text(log, "for a tree-check slot")
    check(waited, "sanity: the first call waits for the held slot (%r)" % open(log).read()[-300:])
    kill_like_a_tool_limit(p)
    h.kill()
    h.wait()
    sha = origin_has(bare, "killed caller lands")
    deadline = time.time() + 10
    jobs_dir = os.path.join(work, ".git", "publish-jobs")
    while time.time() < deadline and not any(
            os.path.exists(os.path.join(jobs_dir, j, "result.json")) for j in os.listdir(jobs_dir)):
        time.sleep(0.05)
    check(bool(sha), "a-killed-caller-still-lands: the commit landed on origin after its caller was killed "
          "(origin main: %s)" % g("log", "-1", "--format=%h %s", "main", cwd=bare))
    STATE.update(work=work, tmp=tmp, args=args, sha=sha)


def t_a_second_call_reports_the_end(_tmp):
    work, tmp, args, sha = (STATE.get(k) for k in ("work", "tmp", "args", "sha"))
    if not work:
        return check(False, "a-second-call-reports-the-end: the scene of a-killed-caller-still-lands did not run")
    r = again(work, tmp, args)
    check(r.returncode == 0 and bool(sha) and ("PUBLISHED %s" % sha) in r.stdout and "already ran" in r.stdout,
          "a-second-call-reports-the-end: the same call again prints PUBLISHED <the landed sha> and exits 0 "
          "(rc %s, %r)" % (r.returncode, (r.stdout + r.stderr)[-400:]))
    check(probes(tmp) == ["probe clean"],
          "a-second-call-reports-the-end: the door ran once, not again for the second call; the worker's checks never "
          "see the job variable (%s)" % probes(tmp))


def t_a_read_end_is_not_read_again(_tmp):
    work, tmp, args = (STATE.get(k) for k in ("work", "tmp", "args"))
    if not work:
        return check(False, "a-read-end-is-not-read-again: the scene of a-killed-caller-still-lands did not run")
    r3 = again(work, tmp, args)
    check(r3.returncode != 0 and "already ran" not in r3.stdout,
          "a-read-end-is-not-read-again: a third call runs anew (nothing to publish), rc %s (%r)"
          % (r3.returncode, (r3.stdout + r3.stderr)[-300:]))


def t_a_second_call_follows_a_running_publish(tmp):
    work, bare = clone(tmp)
    h = hold(tmp)
    open(os.path.join(work, "src", "x.py"), "a").write("z = 3\n")
    args = ["-m", "followed", "src/x.py"]
    p, log = start_caller(work, tmp, args, "first")
    check(wait_text(log, "for a tree-check slot"), "sanity: the first call waits for the held slot")
    kill_like_a_tool_limit(p)
    p2, log2 = start_caller(work, tmp, args, "second")
    check(wait_text(log2, "already running"), "a-second-call-follows-a-running-publish: the same call while the first "
          "still waits says it follows it (%r)" % open(log2).read()[-300:])
    h.kill()
    h.wait()
    try:
        rc = p2.wait(timeout=CALL_S)
    except subprocess.TimeoutExpired:
        p2.kill()
        rc = None
    out = open(log2).read()
    sha = origin_has(bare, "followed", s=5)
    check(rc == 0 and bool(sha) and ("PUBLISHED %s" % sha) in out and "for a tree-check slot" in out,
          "a-second-call-follows-a-running-publish: it prints the output from the start and PUBLISHED <the landed "
          "sha>, exit 0 (rc %s, %r)" % (rc, out[-400:]))
    check(len(probes(tmp)) == 1, "a-second-call-follows-a-running-publish: one publish ran the door (%s)" % probes(tmp))


def t_a_refusal_keeps_its_exit_and_its_stream(tmp):
    work, _bare = clone(tmp)
    args = ["-m", "nothing", "src/x.py"]
    r = again(work, tmp, args)
    check(r.returncode == 2 and r.stderr.strip().splitlines()[-1:] and r.stderr.strip().splitlines()[-1].startswith(
          "REFUSED") and "REFUSED" not in r.stdout and "no change" in r.stdout,
          "a-refusal-keeps-its-exit-and-its-stream: exit 2, REFUSED last on stderr, the progress on stdout (rc %s, "
          "out %r, err %r)" % (r.returncode, r.stdout[-200:], r.stderr[-200:]))
    STATE.update(refused_work=work, refused_tmp=tmp, refused_args=args)


def t_an_ended_refusal_is_run_again(_tmp):
    work, tmp, args = (STATE.get(k) for k in ("refused_work", "refused_tmp", "refused_args"))
    if not work:
        return check(False, "an-ended-refusal-is-run-again: the scene of a-refusal-keeps-its-exit-and-its-stream did "
                     "not run")
    root = os.path.join(work, ".git", "publish-jobs")
    jobs = sorted(os.listdir(root))
    check(len(jobs) == 1 and os.path.exists(os.path.join(root, jobs[0], "reported")),
          "sanity: the refusal's record is marked read by its own caller (%s)" % jobs)
    for j in jobs:                                   # as if its caller had been killed before it read the end
        os.unlink(os.path.join(root, j, "reported"))
    r2 = again(work, tmp, args)
    check(r2.returncode == 2 and "running it again" in r2.stdout and "REFUSED" in r2.stderr,
          "an-ended-refusal-is-run-again: the same call after an unread refusal runs anew, it is not answered from the "
          "record (rc %s, %r)" % (r2.returncode, (r2.stdout + r2.stderr)[-300:]))


def t_a_stdin_message_reaches_the_worker(tmp):
    work, bare = clone(tmp)
    open(os.path.join(work, "src", "x.py"), "a").write("w = 4\n")
    r = again(work, tmp, ["-F", "-", "src/x.py"], stdin="from stdin\n\nbody line\n")
    sha = origin_has(bare, "from stdin", s=5)
    body = g("log", "-1", "--format=%b", sha, cwd=bare).split("\n\n")[0].strip() if sha else ""  # trailers follow
    check(r.returncode == 0 and bool(sha) and body == "body line",
          "a-stdin-message-reaches-the-worker: `-F -` lands with the message read from the caller's stdin "
          "(rc %s, body %r, %r)" % (r.returncode, body, (r.stdout + r.stderr)[-300:]))
    open(os.path.join(work, "src", "x.py"), "a").write("w2 = 5\n")
    r2 = again(work, tmp, ["--file=-", "src/x.py"], stdin="from equals stdin\n")
    sha2 = origin_has(bare, "from equals stdin", s=5)
    check(r2.returncode == 0 and bool(sha2), "a-stdin-message-reaches-the-worker: `--file=-` also lands with stdin "
          "(rc %s, %r)" % (r2.returncode, (r2.stdout + r2.stderr)[-300:]))


def t_start_ticks_distinguishes_blind_from_gone(_tmp):
    import publish_job as pj
    from unittest.mock import patch
    me = pj._start_ticks(os.getpid())
    check(isinstance(me, str) and bool(me) and me != "None" and len(me.split()) == 1,
          "a-killed-caller-still-lands: _start_ticks reads this process's start token (%r)" % (me,))
    with patch.object(pj.sys, "platform", "linux"), patch("builtins.open", side_effect=FileNotFoundError), \
            patch.object(pj.os.path, "exists", return_value=False):
        try:
            got = pj._start_ticks(os.getpid())
        except OSError:
            got = "RAISED"
        check(got == "RAISED", "a-killed-caller-still-lands: missing /proc on Linux raises OSError, never gone (%r)"
              % (got,))


def t_follow_result_during_drain(tmp):
    """A worker that writes result.json and exits during Follow.drain() returns its rc, never DIED_EXIT."""
    import publish_job as pj
    job_dir = os.path.join(tmp, "job")
    os.makedirs(job_dir)
    open(os.path.join(job_dir, "out.log"), "w").write("")
    open(os.path.join(job_dir, "err.log"), "w").write("")
    open(os.path.join(job_dir, "pid"), "w").write("99999 12345\n")

    class RacingJob(pj.Job):
        def __init__(self, d):
            super().__init__(d)
            self._alive = True

        def alive(self):
            return self._alive

    job = RacingJob(job_dir)
    follow = pj.Follow(job)
    orig_drain = follow.drain

    def drain_and_finish():
        orig_drain()
        open(os.path.join(job_dir, "result.json"), "w").write(json.dumps({"rc": 0}))
        job._alive = False

    follow.drain = drain_and_finish
    rc = follow.to_end()
    check(rc == 0 and job.reported(),
          "a-second-call-follows-a-running-publish: worker finishing during drain returns rc 0, not DIED_EXIT "
          "(got rc %s)" % rc)


def t_a_second_m_is_a_paragraph(tmp):
    work, bare = clone(tmp)
    open(os.path.join(work, "src", "x.py"), "a").write("m = 6\n")
    r = again(work, tmp, ["-m", "two m subject", "-m", "two m body", "src/x.py"])
    sha = origin_has(bare, "two m subject", s=5)
    body = g("log", "-1", "--format=%b", "main", cwd=bare).split("\n\n")[0].strip() if sha else ""  # trailers follow
    check(r.returncode == 0 and bool(sha) and body == "two m body",
          "a-second-m-is-a-paragraph: the first -m is the subject and the second its body (rc %s, origin main: %r, "
          "body %r)" % (r.returncode, g("log", "-1", "--format=%s", "main", cwd=bare), body))


def main():
    for t in (t_a_killed_caller_still_lands, t_a_second_call_reports_the_end, t_a_read_end_is_not_read_again,
              t_a_second_call_follows_a_running_publish, t_a_refusal_keeps_its_exit_and_its_stream,
              t_an_ended_refusal_is_run_again, t_a_stdin_message_reaches_the_worker, t_a_second_m_is_a_paragraph,
              t_follow_result_during_drain,
              t_start_ticks_distinguishes_blind_from_gone):
        tmp = tempfile.mkdtemp(prefix=t.__name__[2:20] + "-", dir=BASE)
        try:
            t(tmp)
        except Exception as e:                       # a crash of one test is a red of that promise, named
            check(False, "%s crashed: %r" % (t.__name__[2:].replace("_", "-"), e))
    print("%s: %d red" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
