#!/usr/bin/env python3
"""Selftest of publish_job.py: a ./publish outlives the command that started it, and a second call reads its end.
Page: design/specs/2026-11-29-publish-outlives-its-caller/boundary.md. One test per promise, named as the promise.

The red case is 2026-11-29: three publishes waited for a tree-check slot past the 10-minute limit of the command that
started them, and each was killed with its commit made but not landed. Here a planted holder takes the one slot, the
caller is killed the way a tool limit kills (SIGKILL of its process group and of every process under it), then the
holder lets go.

    python3 selftest_publish_job.py        exit 0 all green, 1 a red
"""
import io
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


def clone(tmp, *, checks=None, extra_files=None):
    """Return a work clone whose source edit selects one pipeline probe and takes the tree-check slot."""
    bare, seed, work = (os.path.join(tmp, n) for n in ("origin.git", "seed", "work"))
    g("init", "-q", "--bare", "-b", "main", bare, cwd=tmp)
    g("clone", "-q", bare, seed, cwd=tmp)
    real = json.load(open(os.path.join(HERE, "publish_tree_checks.json"), encoding="utf-8"))
    os.makedirs(os.path.join(seed, os.path.dirname(TREE_CHECKS)))
    json.dump({"timeout_s": 120, "skip_when_only": real["skip_when_only"], "checks": list(checks or [])},
              open(os.path.join(seed, TREE_CHECKS), "w"))
    shared_lists.write_pipeline_tests(seed, {"pipeline_files": ["src/*.py"], "tests": [
        {"test": "probe.py", "inputs": ["src/*.py"]},
    ]})
    open(os.path.join(seed, "probe.py"), "w").write(PROBE)
    os.makedirs(os.path.join(seed, "src"), exist_ok=True)
    open(os.path.join(seed, "src", "x.py"), "w").write("x = 1\n")
    for rel, content in (extra_files or {}).items():
        full = os.path.join(seed, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        open(full, "w").write(content)
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
        g("config", k, v, cwd=seed)
    g("add", "-A", cwd=seed)
    g("commit", "-q", "-m", "base", cwd=seed)
    g("push", "-q", "origin", "HEAD:main", cwd=seed)
    g("clone", "-q", bare, work, cwd=tmp)
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
        g("config", k, v, cwd=work)
    return work, bare


def env_for(tmp, extra=None):
    # PUBLISH_SMALL_LANE_MAX=1: the one pipeline test here stands for a wide publish that waits for the held slot
    e = dict(os.environ, PUBLISH_RM_ROOT=BASE, RM_TREECHECK_SLOTS="1", PUBJOB_PROBE_LOG=os.path.join(tmp, "probe.log"),
             PUBLISH_SMALL_LANE_MAX="1", RM_PUBLISH_LOAD_GATE="0")
    for k in ("RM_TREECHECK_SLOT_HELD", "PUBLISH_INLINE", "PUBLISH_JOB", "RM_ROLE_UNIT", "RM_DETACHED_UNIT",
              "RM_PUBLISH_RUN"):
        e.pop(k, None)
    if extra:
        e.update(extra)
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


def start_caller(work, tmp, args, name, extra_env=None):
    """A shell that runs ./publish, as the tool's Bash call does: its own process group, its output in a file."""
    log = os.path.join(tmp, name + ".log")
    cmd = "%s %s %s" % (sys.executable, PUBLISH_PY, " ".join(_q(a) for a in args))
    p = subprocess.Popen(["bash", "-c", cmd], cwd=work, env=env_for(tmp, extra_env), stdout=open(log, "w"),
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


def t_a_crash_is_said_before_its_exit_is_written(tmp):
    """`./publish -F <a file that is not there>` ended with exit 1 and no word: the caller stops at result.json, and
    Python printed the traceback after it."""
    import publish_job
    seen, real_write, real_err = {}, publish_job._write, sys.stderr

    def write(path, text):
        seen[os.path.basename(path)] = sys.stderr.getvalue()
        real_write(path, text)

    def crash(_argv):
        raise FileNotFoundError("no such message file")
    os.environ[publish_job.JOB_ENV] = tmp
    publish_job._write, sys.stderr = write, io.StringIO()
    try:
        rc = publish_job.run_worker([], crash)
    except FileNotFoundError:
        rc = "raised"
    finally:
        publish_job._write, sys.stderr = real_write, real_err
        os.environ.pop(publish_job.JOB_ENV, None)
    check(rc == 1 and "no such message file" in seen.get("result.json", ""),
          "a-crash-is-said-before-its-exit-is-written: exit 1, and the error is on stderr when result.json is written "
          "(rc %r, stderr then %r)" % (rc, seen.get("result.json", "")[-120:]))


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


def t_a_queued_job_lands_its_asked_commit(tmp):
    """A3: a queued publish job whose clone's HEAD moves after the ask lands the asked commit, not the new HEAD."""
    work, bare = clone(tmp)
    h = hold(tmp)
    try:
        open(os.path.join(work, "src", "x.py"), "a").write("asked = 1\n")
        p, log = start_caller(work, tmp, ["-m", "asked commit", "src/x.py"], "asked")
        check(wait_text(log, "for a tree-check slot"),
              "sanity: the asked job waits for the held slot (%r)" % open(log).read()[-300:])
        asked_head = g("rev-parse", "HEAD", cwd=work)
        # Clone's HEAD moves after the ask while the job is queued.
        open(os.path.join(work, "src", "x.py"), "a").write("later_unasked = 2\n")
        g("add", "--", "src/x.py", cwd=work)
        g("commit", "-q", "-m", "later unasked commit", cwd=work)
        new_head = g("rev-parse", "HEAD", cwd=work)
        check(new_head != asked_head, "sanity: HEAD moved after the ask")
    finally:
        h.kill()
        h.wait()
    try:
        rc = p.wait(timeout=CALL_S)
    except subprocess.TimeoutExpired:
        p.kill()
        rc = None
    out = open(log).read()
    origin_tip = g("rev-parse", "main", cwd=bare)
    origin_x = g("show", "main:src/x.py", cwd=bare)
    origin_subj = g("log", "-1", "--format=%s", "main", cwd=bare)
    check(rc == 0 and ("PUBLISHED " + origin_tip) in out,
          "a-queued-job-lands-its-asked-commit: queued job lands cleanly after HEAD moved (rc %s, out %r)"
          % (rc, out[-400:]))
    check("asked = 1" in origin_x and "later_unasked = 2" not in origin_x and origin_subj == "asked commit",
          "a-queued-job-lands-its-asked-commit: origin/main received the asked commit, not the new HEAD "
          "(subj %r, src/x.py %r)" % (origin_subj, origin_x))
    check(g("rev-parse", "HEAD", cwd=work) == new_head,
          "a-queued-job-lands-its-asked-commit: clone HEAD stays on the unasked commit (nothing discarded)")

    # Part 2: bare ./publish (no paths) pins HEAD at ask time; a further commit made while queued does not ride along.
    h2 = hold(tmp)
    try:
        p2, log2 = start_caller(work, tmp, [], "asked_bare")
        check(wait_text(log2, "for a tree-check slot"),
              "sanity: bare ./publish waits for the held slot (%r)" % open(log2).read()[-300:])
        open(os.path.join(work, "src", "x.py"), "a").write("third_unasked = 3\n")
        g("add", "--", "src/x.py", cwd=work)
        g("commit", "-q", "-m", "third unasked commit", cwd=work)
        third_head = g("rev-parse", "HEAD", cwd=work)
    finally:
        h2.kill()
        h2.wait()
    try:
        rc2 = p2.wait(timeout=CALL_S)
    except subprocess.TimeoutExpired:
        p2.kill()
        rc2 = None
    out2 = open(log2).read()
    origin_x2 = g("show", "main:src/x.py", cwd=bare)
    origin_subj2 = g("log", "-1", "--format=%s", "main", cwd=bare)
    check(rc2 == 0 and "PUBLISHED " in out2 and "later_unasked = 2" in origin_x2
          and "third_unasked = 3" not in origin_x2 and origin_subj2 == "later unasked commit"
          and g("rev-parse", "HEAD", cwd=work) == third_head,
          "a-queued-job-lands-its-asked-commit: bare ./publish lands its pinned HEAD, not the later commit "
          "(rc2 %s, subj %r, x %r)" % (rc2, origin_subj2, origin_x2))


def t_a_later_ask_replaces_an_unstarted_job(tmp):
    """A3: a later ask replaces a job that has not started, under a new job identity, and the replaced job reports
    REPLACED; a job that has already started is not replaced."""
    work, bare = clone(tmp)
    h = hold(tmp)
    p1 = p2 = None
    try:
        open(os.path.join(work, "src", "x.py"), "a").write("v1 = 1\n")
        p1, log1 = start_caller(work, tmp, ["-m", "ask one", "src/x.py"], "ask1")
        check(wait_text(log1, "for a tree-check slot"),
              "sanity: ask one waits for the held slot (%r)" % open(log1).read()[-300:])
        jobs_dir = os.path.join(work, ".git", "publish-jobs")
        first_ids = sorted(os.listdir(jobs_dir))
        check(len(first_ids) == 1, "sanity: one job record created for ask one (%s)" % first_ids)
        first_id = first_ids[0]

        # Later ask arrives while ask one is still queued (has not started).
        open(os.path.join(work, "src", "x.py"), "a").write("v2 = 2\n")
        p2, log2 = start_caller(work, tmp, ["-m", "ask two", "src/x.py"], "ask2")
        check(wait_text(log2, "for a tree-check slot"),
              "a-later-ask-replaces-an-unstarted-job: ask two enters the queue (%r)" % open(log2).read()[-300:])
        try:
            rc1 = p1.wait(timeout=20)
        except subprocess.TimeoutExpired:
            p1.kill()
            rc1 = None
        out1 = open(log1).read()
        all_ids = sorted(os.listdir(jobs_dir))
        second_ids = [j for j in all_ids if j != first_id]
        check(len(second_ids) == 1, "a-later-ask-replaces-an-unstarted-job: ask two has a new job identity (%s)" % all_ids)
        second_id = second_ids[0] if second_ids else ""
        res1_path = os.path.join(jobs_dir, first_id, "result.json")
        res1 = json.load(open(res1_path)) if os.path.exists(res1_path) else {}
        check(rc1 not in (None, 0) and "REPLACED" in out1 and res1.get("status") == "REPLACED"
              and res1.get("replaced_by") == second_id,
              "a-later-ask-replaces-an-unstarted-job: replaced job exits non-zero and reports REPLACED "
              "(rc1 %s, res1 %r, out1 %r)" % (rc1, res1, out1[-300:]))
    finally:
        h.kill()
        h.wait()
        if p1 is not None and p1.poll() is None:
            p1.kill()
    try:
        rc2 = p2.wait(timeout=CALL_S) if p2 is not None else None
    except subprocess.TimeoutExpired:
        p2.kill()
        rc2 = None
    out2 = open(log2).read() if p2 is not None else ""
    origin_x = g("show", "main:src/x.py", cwd=bare)
    origin_subj = g("log", "-1", "--format=%s", "main", cwd=bare)
    check(rc2 == 0 and "PUBLISHED " in out2 and "v2 = 2" in origin_x and origin_subj == "ask two",
          "a-later-ask-replaces-an-unstarted-job: ask two lands its commit (rc2 %s, subj %r, out2 %r)"
          % (rc2, origin_subj, out2[-300:]))
    check(len(probes(tmp)) == 1,
          "a-later-ask-replaces-an-unstarted-job: replaced job never ran the wide probe (%s)" % probes(tmp))


def t_origin_move_after_early_checks_reruns_touched_checks(tmp):
    """A3: cheap form checks run before the wide-slot wait; when origin/main moves after early checks finished, the
    door re-runs only the checks whose inputs the move touched against the commit that lands (and refuses if the
    combination fails)."""
    touched_log = os.path.join(tmp, "touched.log")
    untouched_log = os.path.join(tmp, "untouched.log")
    touched_py = (
        "import os, sys\n"
        "a = open('a.txt').read().strip()\n"
        "x = open('src/x.py').read().strip()\n"
        "with open(%r, 'a') as f:\n"
        "    f.write(a + '|' + ('mine2' if 'mine = 2' in x else 'mine' if 'mine' in x else 'base') + '\\n')\n"
        "if a == 'BREAK_WITH_MINE' and 'mine = 2' in x:\n"
        "    print('FAIL touched interaction red')\n"
        "    sys.exit(1)\n"
        "print('touched green')\n"
    ) % touched_log
    untouched_py = (
        "with open(%r, 'a') as f:\n"
        "    f.write(open('b.txt').read().strip() + '\\n')\n"
        "print('untouched green')\n"
    ) % untouched_log
    checks = [
        {"test": "form_touched.py", "form": True, "seconds": 0.2, "inputs": ["a.txt", "src/*.py"], "fix": "fix a"},
        {"test": "form_untouched.py", "form": True, "seconds": 0.2, "inputs": ["b.txt", "src/*.py"], "fix": "fix b"},
    ]
    work, bare = clone(tmp, checks=checks, extra_files={
        "form_touched.py": touched_py,
        "form_untouched.py": untouched_py,
        "a.txt": "a0\n",
        "b.txt": "b0\n",
    })
    peer = os.path.join(tmp, "peer")
    g("clone", "-q", bare, peer, cwd=tmp)
    for k, v in (("user.name", "p"), ("user.email", "p@example.invalid"), ("core.hooksPath", "/dev/null")):
        g("config", k, v, cwd=peer)

    # Part 1: origin/main moves a.txt (touched) after early checks pass; form_touched re-runs against the landing
    # commit and sees a1 + mine; form_untouched does NOT re-run.
    h = hold(tmp)
    try:
        open(os.path.join(work, "src", "x.py"), "a").write("mine = 1\n")
        p, log = start_caller(work, tmp, ["-m", "mine passes with a1", "src/x.py"], "early1")
        check(wait_text(log, "for a tree-check slot"),
              "sanity: early1 waits for the held slot (%r)" % open(log).read()[-300:])
        early_t = open(touched_log).read().splitlines() if os.path.exists(touched_log) else []
        early_u = open(untouched_log).read().splitlines() if os.path.exists(untouched_log) else []
        check(early_t == ["a0|mine"] and early_u == ["b0"],
              "origin-move-after-early-checks-reruns-touched-checks: cheap form checks ran before the wide-slot wait "
              "(touched=%s, untouched=%s)" % (early_t, early_u))
        # Peer advances origin/main on a.txt while early1 waits for the wide slot.
        open(os.path.join(peer, "a.txt"), "w").write("a1\n")
        g("commit", "-q", "-am", "peer moves a.txt", cwd=peer)
        g("push", "-q", "origin", "HEAD:main", cwd=peer)
    finally:
        h.kill()
        h.wait()
    try:
        rc = p.wait(timeout=CALL_S)
    except subprocess.TimeoutExpired:
        p.kill()
        rc = None
    out = open(log).read()
    after_t = open(touched_log).read().splitlines() if os.path.exists(touched_log) else []
    after_u = open(untouched_log).read().splitlines() if os.path.exists(untouched_log) else []
    check(rc == 0 and "PUBLISHED " in out and after_t == ["a0|mine", "a1|mine"] and after_u == ["b0"],
          "origin-move-after-early-checks-reruns-touched-checks: touched early check re-ran against the landing "
          "commit and untouched did not (rc %s, touched=%s, untouched=%s, out=%r)"
          % (rc, after_t, after_u, out[-300:]))

    # Part 2: origin/main moves a.txt so the combined landing commit fails form_touched (while origin/main alone passes).
    # The door re-runs form_touched against the landing commit and refuses.
    h2 = hold(tmp)
    try:
        open(os.path.join(work, "src", "x.py"), "a").write("mine = 2\n")
        p2, log2 = start_caller(work, tmp, ["-m", "mine breaks with origin", "src/x.py"], "early2")
        check(wait_text(log2, "for a tree-check slot"),
              "sanity: early2 waits for the held slot (%r)" % open(log2).read()[-300:])
        g("pull", "-q", "--rebase", cwd=peer)
        open(os.path.join(peer, "a.txt"), "w").write("BREAK_WITH_MINE\n")
        g("commit", "-q", "-am", "peer breaks interaction", cwd=peer)
        g("push", "-q", "origin", "HEAD:main", cwd=peer)
        tip_before = g("rev-parse", "main", cwd=bare)
    finally:
        h2.kill()
        h2.wait()
    try:
        rc2 = p2.wait(timeout=CALL_S)
    except subprocess.TimeoutExpired:
        p2.kill()
        rc2 = None
    out2 = open(log2).read()
    check(rc2 == 2 and "REFUSED" in out2 and "form_touched.py" in out2
          and g("rev-parse", "main", cwd=bare) == tip_before,
          "origin-move-after-early-checks-reruns-touched-checks: red interaction after origin move refuses landing "
          "(rc2 %s, out2 %r)" % (rc2, out2[-400:]))


def t_one_wide_job_per_run(tmp):
    """A3: one wide job per run across clones; a second wide ask from the same run does not take a second wide slot
    while the first is running (and does not replace a started job), while a different run can take the free slot."""
    pause_flag = os.path.join(tmp, "pause.flag")
    entered_1 = os.path.join(tmp, "entered_1.flag")
    entered_2 = os.path.join(tmp, "entered_2.flag")
    entered_other = os.path.join(tmp, "entered_other.flag")
    open(pause_flag, "w").write("hold")
    pause_probe = (
        "import os, time\n"
        "if os.path.exists('src/job1.py') and not os.path.exists(%r):\n"
        "    open(%r, 'w').write('in')\n"
        "    end = time.monotonic() + 60\n"
        "    while os.path.exists(%r) and time.monotonic() < end:\n"
        "        time.sleep(0.05)\n"
        "if os.path.exists('src/job2.py'):\n"
        "    open(%r, 'w').write('in')\n"
        "if os.path.exists('src/other_run.py'):\n"
        "    open(%r, 'w').write('in')\n"
        "print('probe green')\n"
    ) % (entered_1, entered_1, pause_flag, entered_2, entered_other)

    work1, bare = clone(tmp, extra_files={"probe.py": pause_probe})
    work2 = os.path.join(tmp, "work2")
    work3 = os.path.join(tmp, "work3")
    for w in (work2, work3):
        g("clone", "-q", bare, w, cwd=tmp)
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
            g("config", k, v, cwd=w)

    # Give this test its own RM_ROOT with 2 wide slots.
    rm_root = os.path.join(tmp, "rm_root")
    os.makedirs(rm_root, exist_ok=True)
    run_a = {"PUBLISH_RM_ROOT": rm_root, "RM_TREECHECK_SLOTS": "2", "RM_ROLE_UNIT": "rm-test-run-alpha"}
    run_b = {"PUBLISH_RM_ROOT": rm_root, "RM_TREECHECK_SLOTS": "2", "RM_ROLE_UNIT": "rm-test-run-beta"}

    open(os.path.join(work1, "src", "job1.py"), "w").write("job1 = 1\n")
    p1, log1 = start_caller(work1, tmp, ["-m", "run alpha job1", "src/job1.py"], "run_a1", extra_env=run_a)
    deadline = time.time() + 20
    while not os.path.exists(entered_1) and time.time() < deadline:
        time.sleep(0.05)
    check(os.path.exists(entered_1), "sanity: job1 of run alpha entered wide checks (%r)" % open(log1).read()[-300:])

    # Start job2 of the SAME run (run alpha) from a DIFFERENT clone (work2) while slot 1 is free.
    open(os.path.join(work2, "src", "job2.py"), "w").write("job2 = 2\n")
    p2, log2 = start_caller(work2, tmp, ["-m", "run alpha job2", "src/job2.py"], "run_a2", extra_env=run_a)

    # Meanwhile, a DIFFERENT run (run beta) CAN take slot 1 concurrently and finish while job1 still runs!
    open(os.path.join(work3, "src", "other_run.py"), "w").write("other_run = 3\n")
    p3, log3 = start_caller(work3, tmp, ["-m", "run beta other", "src/other_run.py"], "run_b", extra_env=run_b)
    try:
        rc3 = p3.wait(timeout=30)
    except subprocess.TimeoutExpired:
        p3.kill()
        rc3 = None
    # By the time run beta finished in slot 1, job2 of run alpha MUST STILL NOT have entered wide checks!
    check(os.path.exists(entered_other) and rc3 == 0,
          "one-wide-job-per-run: another run uses the second wide slot concurrently (rc3 %s, log3 %r)"
          % (rc3, open(log3).read()[-300:]))
    check(not os.path.exists(entered_2) and p1.poll() is None,
          "one-wide-job-per-run: a second wide job of the same run (even in another clone) does not run concurrently "
          "with or replace the started job (entered_2=%s, p1_poll=%s, log2=%r)"
          % (os.path.exists(entered_2), p1.poll(), open(log2).read()[-300:]))

    # Release job1: job1 finishes, then job2 starts and finishes.
    os.unlink(pause_flag)
    try:
        rc1 = p1.wait(timeout=CALL_S)
    except subprocess.TimeoutExpired:
        p1.kill()
        rc1 = None
    try:
        rc2 = p2.wait(timeout=CALL_S)
    except subprocess.TimeoutExpired:
        p2.kill()
        rc2 = None
    check(rc1 == 0 and "PUBLISHED " in open(log1).read(),
          "one-wide-job-per-run: started job1 finishes and lands (rc1 %s, log1 %r)" % (rc1, open(log1).read()[-300:]))
    check(rc2 == 0 and os.path.exists(entered_2) and "PUBLISHED " in open(log2).read(),
          "one-wide-job-per-run: queued job2 runs after job1 finishes and lands (rc2 %s, entered_2=%s, log2 %r)"
          % (rc2, os.path.exists(entered_2), open(log2).read()[-300:]))


def t_prune_looks_at_a_process_only_for_an_expired_record(tmp):
    """_prune reads a worker's liveness (a ps spawn on macOS) only for a record old enough to remove; a young record is
    kept with no look, an expired dead one is removed, an expired live one is kept."""
    import publish_job as pj
    from unittest.mock import patch
    root = os.path.join(tmp, "jobs")
    now = time.time()
    records = {}

    def mk(name, age, reported, alive=False):
        d = os.path.join(root, name)
        os.makedirs(d)
        pid = len(records) + 1
        records[pid] = (name, alive)
        open(os.path.join(d, "pid"), "w").write("%d 123\n" % pid)
        open(os.path.join(d, "result.json"), "w").write('{"rc": 0}')
        if reported:
            open(os.path.join(d, "reported"), "w").write("x")
        os.utime(os.path.join(d, "result.json"), (now - age, now - age))

    for i in range(5):
        mk("young-%d" % i, 60, True)
    between = (pj.READ_KEEP_S + pj.KEEP_S) / 2
    mk("read-expired", between, True)
    mk("unread-kept", between, False)
    mk("old-dead", pj.KEEP_S + 60, False)
    mk("old-live", pj.KEEP_S + 60, False, alive=True)
    looks = []

    def fake(pid):
        name, alive = records[pid]
        looks.append(name)
        return "123" if alive else "999"

    with patch.object(pj, "_start_ticks", side_effect=fake):
        kept = pj._prune(pj._jobs(root))
    names = sorted(os.path.basename(j.dir) for j in kept)
    check(sorted(looks) == ["old-dead", "old-live", "read-expired"],
          "prune-looks-at-a-process-only-for-an-expired-record: only expired records checked (%s)" % looks)
    check(names == ["old-live", "unread-kept"] + ["young-%d" % i for i in range(5)]
          and all(not os.path.isdir(os.path.join(root, name)) for name in ("old-dead", "read-expired")),
          "prune-looks-at-a-process-only-for-an-expired-record: kept %s; expired dead records removed" % names)


def t_follow_looks_at_liveness_once_a_second(tmp):
    """Follow.to_end reads result.json every POLL_S but the worker's liveness (a ps spawn on macOS) at most every
    ALIVE_S; it still returns the worker's rc, and a worker that dies with no result still reads DIED_EXIT."""
    import publish_job as pj
    import threading
    from unittest.mock import patch
    d = os.path.join(tmp, "job")
    os.makedirs(d)
    for n in ("out.log", "err.log"):
        open(os.path.join(d, n), "w").close()
    open(os.path.join(d, "pid"), "w").write("%d 123\n" % os.getpid())
    looks = []
    def alive_tok(pid):
        looks.append(pid)
        return "123"
    def land():
        time.sleep(2.0)
        open(os.path.join(d, "result.json"), "w").write('{"rc": 0}')
    th = threading.Thread(target=land)
    th.start()
    with patch.object(pj, "_start_ticks", side_effect=alive_tok):
        rc = pj.Follow(pj.Job(d)).to_end()
    th.join()
    check(rc == 0 and len(looks) <= 4, "follow-looks-at-liveness-once-a-second: rc %s, %d liveness looks in a 2 s follow "
          "(want at most 4)" % (rc, len(looks)))
    os.remove(os.path.join(d, "result.json"))
    with patch.object(pj, "_start_ticks", return_value=None):
        rc = pj.Follow(pj.Job(d)).to_end()
    check(rc == pj.DIED_EXIT, "follow-looks-at-liveness-once-a-second: a dead worker with no result reads DIED_EXIT (%s)"
          % rc)


def main():
    for t in (t_a_killed_caller_still_lands, t_a_second_call_reports_the_end, t_a_read_end_is_not_read_again,
              t_a_second_call_follows_a_running_publish, t_a_refusal_keeps_its_exit_and_its_stream,
              t_an_ended_refusal_is_run_again, t_a_crash_is_said_before_its_exit_is_written, t_a_stdin_message_reaches_the_worker, t_a_second_m_is_a_paragraph,
              t_follow_result_during_drain,
              t_start_ticks_distinguishes_blind_from_gone,
              t_a_queued_job_lands_its_asked_commit,
              t_a_later_ask_replaces_an_unstarted_job,
              t_origin_move_after_early_checks_reruns_touched_checks,
              t_one_wide_job_per_run,
              t_prune_looks_at_a_process_only_for_an_expired_record,
              t_follow_looks_at_liveness_once_a_second):
        tmp = tempfile.mkdtemp(prefix=t.__name__[2:20] + "-", dir=BASE)
        try:
            t(tmp)
        except Exception as e:                       # a crash of one test is a red of that promise, named
            check(False, "%s crashed: %r" % (t.__name__[2:].replace("_", "-"), e))
    print("%s: %d red" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
