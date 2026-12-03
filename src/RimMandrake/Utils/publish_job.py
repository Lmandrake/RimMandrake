#!/usr/bin/env python3
"""publish_job — a ./publish outlives the command that started it, and a second call reads its end.

`./publish` runs publish.py's work in a worker process of its own session, double-forked, so the worker is no child of
the calling shell. The caller only follows the worker's output and returns its exit code. A command that is killed (a
10-minute tool limit, `timeout N ./publish`, a closed terminal, a SIGKILL of the caller's process tree) ends the
caller, not the publish: the commit lands. The same `./publish` called again in the same clone with the same arguments
attaches to that worker while it runs, or prints its whole output and its exit code when it ended unread.

    PUBLISH_INLINE=1 ./publish ...     run in this process, as before this page (a signal to it ends the publish)

State: <git dir>/publish-jobs/<time_ns>-<pid>/ in the clone: job.json (the call), pid ("pid starttime" of the
worker), out.log, err.log, message.txt (an `-F -` message), result.json ({"rc": N}, written by the worker as it ends),
reported (a caller printed the end). Page: design/specs/2026-11-29-publish-outlives-its-caller/boundary.md.
"""
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import time_budget  # noqa: E402  the hang guard of a local call (CALL_S)
PUBLISH_PY = os.path.join(HERE, "publish.py")
JOB_ENV = "PUBLISH_JOB"             # set only for the worker; the worker removes it, so its checks never see it
INLINE_ENV = "PUBLISH_INLINE"
JOBS = "publish-jobs"
DIED_EXIT = 6                       # the worker ended with no exit code (SIGKILL, the machine)
NO_START_EXIT = 5                   # the worker never wrote its pid: could not look
POLL_S = 0.05                       # ends no work: how often a caller reads the worker's output
# budget: danger=a worker that never starts (exec failed, fork refused) holds its caller with no end; evidence=none seen;
# budget: longest=0.1s (fork and exec at load 30, 2026-11-29; START_S is over 100 times it)
START_S = 30
KEEP_S = 14 * 86400                 # ends no work: an unread ended job's record is removed after this (disk only)
READ_KEEP_S = 86400                 # ends no work: a read job's record goes sooner (every rimflow --publish makes one)
NOTE_S = 6 * 3600                   # ends no work: an unread end of another call is named for this long


def _start_ticks(pid):
    """-> the start token of pid (clock ticks on Linux, epoch seconds where /proc is absent), or None when pid is gone
    (or is a zombie). Any other failure to read is raised: could not look is not "gone"."""
    if sys.platform.startswith("linux"):
        try:
            with open("/proc/%d/stat" % pid) as f:
                st = f.read().rsplit(")", 1)[1].split()
        except (FileNotFoundError, ProcessLookupError):
            if not os.path.exists("/proc/self/stat"):
                raise OSError("no /proc mounted")
            return None
        return None if st[0] == "Z" else st[19]
    try:
        r = subprocess.run(["ps", "-o", "state=", "-o", "lstart=", "-p", str(pid)],
                           env=dict(os.environ, LC_ALL="C"), stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=time_budget.CALL_S)
    except subprocess.SubprocessError as e:
        raise OSError("ps failed: %s" % e) from e
    parts = (r.stdout or "").split()
    if r.returncode and not parts:
        if (r.stderr or "").strip():
            raise OSError("ps exited %d: %s" % (r.returncode, r.stderr.strip()))
        return None
    if len(parts) < 6:
        raise OSError("ps line unparseable: %r" % r.stdout)
    if parts[0].startswith("Z"):
        return None
    try:
        return str(int(time.mktime(time.strptime(" ".join(parts[1:]), "%a %b %d %H:%M:%S %Y"))))
    except (ValueError, OverflowError) as e:
        raise OSError("ps start unparseable: %s" % e) from e


def _read(path, default=None):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return default


def _write(path, text):
    tmp = "%s.tmp-%d" % (path, os.getpid())
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, path)


class Job:
    def __init__(self, d):
        self.dir = d
        try:
            meta = json.loads(_read(os.path.join(d, "job.json"), "{}") or "{}")
        except ValueError:
            meta = {}
        self.meta = meta if isinstance(meta, dict) else {}

    def path(self, name):
        return os.path.join(self.dir, name)

    def pid(self):
        """-> (pid, start ticks) the worker wrote, or None before it wrote them."""
        t = (_read(self.path("pid"), "") or "").split()
        return (int(t[0]), t[1]) if len(t) == 2 and t[0].isdigit() and t[1] != "None" else None

    def result(self):
        r = _read(self.path("result.json"))
        try:
            return json.loads(r) if r else None
        except ValueError:
            return None

    def alive(self):
        p = self.pid()
        return bool(p) and _start_ticks(p[0]) == p[1]

    def reported(self):
        return os.path.exists(self.path("reported"))

    def mark_reported(self):
        try:
            _write(self.path("reported"), time.strftime("%Y-%m-%dT%H:%M:%S%z"))
        except OSError:
            pass

    def ended_at(self):
        try:
            return os.path.getmtime(self.path("result.json"))
        except OSError:
            try:
                return os.path.getmtime(self.path("pid"))
            except OSError:
                return os.path.getmtime(self.dir) if os.path.isdir(self.dir) else 0

    def summary(self):
        r = self.result()
        out = _read(self.path("out.log"), "") or ""
        sha = next((ln.split()[1] for ln in out.splitlines() if ln.startswith("PUBLISHED ") and len(ln.split()) > 1), None)
        if r is None:
            return "is running" if self.alive() else "ended with no exit code (killed)"
        if r.get("rc") == 0 and sha:
            return "landed %s" % sha
        return "ended with exit %s" % r.get("rc")


# budget: danger=a git that hangs (a stuck mount) holds the caller before any publish starts; ends no work: the call then
# budget: runs inline, where publish's own git calls carry GIT_TIMEOUT_S; longest=0.01s (rev-parse at load 30, 2026-11-29)
GIT_DIR_TIMEOUT_S = 300


def git_dir(cwd):
    """-> the clone's absolute git dir, or None (not a clone, or git could not answer): then the call runs inline."""
    try:
        r = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=cwd, capture_output=True, text=True,
                           timeout=GIT_DIR_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def _jobs(root):
    """-> the job records under root. An unreadable root is raised (entry then runs the call inline, and says so)."""
    names = sorted(os.listdir(root))
    return [Job(os.path.join(root, n)) for n in names if os.path.isdir(os.path.join(root, n))]


def _prune(jobs):
    now, kept = time.time(), []
    for j in jobs:
        age = now - j.ended_at()
        if not j.alive() and (age > KEEP_S or (j.reported() and age > READ_KEEP_S)):
            shutil.rmtree(j.dir, ignore_errors=True)
        else:
            kept.append(j)
    return kept


def call_key(cwd, argv, stdin_msg):
    """The identity of one call: the same clone folder, the same arguments, the same `-F -` message."""
    h = hashlib.sha1(stdin_msg.encode("utf-8", "surrogateescape")).hexdigest() if stdin_msg is not None else None
    return [os.path.realpath(cwd), list(argv), h]


def stdin_file_arg(argv):
    """-> (start, end) slice of the -F/--file stdin option in argv, or None."""
    for i, a in enumerate(argv):
        if a == "--":
            return None
        if a in ("-F-", "--file=-"):
            return i, i + 1
        if a in ("-F", "--file") and i + 1 < len(argv) and argv[i + 1] == "-":
            return i, i + 2
    return None


def _say(text, err=False):
    print("publish: " + text, file=sys.stderr if err else sys.stdout, flush=True)


class Follow:
    """Copy a job's out.log to stdout and err.log to stderr from offset 0, as they grow."""

    def __init__(self, job):
        self.job, self.at = job, {"out.log": 0, "err.log": 0}

    def drain(self):
        for name, stream in (("out.log", sys.stdout), ("err.log", sys.stderr)):
            try:
                with open(self.job.path(name), "rb") as f:
                    f.seek(self.at[name])
                    data = f.read()
            except OSError:
                continue
            if data:
                self.at[name] += len(data)
                stream.flush()
                stream.buffer.write(data)
                stream.buffer.flush()

    def to_end(self):
        """Follow until the worker writes its result or dies. -> its exit code."""
        while True:
            r = self.job.result()
            dead = r is None and bool(self.job.pid()) and not self.job.alive()
            if dead:
                r = self.job.result()                  # the result may land between the two reads
            self.drain()
            if r is not None:
                self.job.mark_reported()
                rc = r.get("rc")
                return rc if isinstance(rc, int) else 1
            if dead:
                self.drain()
                self.job.mark_reported()
                _say("the publish process (pid %s) ended with no exit code (killed, or the machine stopped it); its "
                     "output is in %s. A local commit may wait: run ./publish again" % (self.job.pid()[0], self.job.dir),
                     err=True)
                return DIED_EXIT
            time.sleep(POLL_S)


def _spawn(job, argv):
    """Start the worker: a grandchild in a session of its own, so neither the caller's process group, its session nor a
    walk of its child processes reaches the worker. The worker writes its pid file before it runs publish.py."""
    env = dict(os.environ)
    env[JOB_ENV] = job.dir
    out = os.open(job.path("out.log"), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    err = os.open(job.path("err.log"), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    sys.stdout.flush()
    sys.stderr.flush()
    child = os.fork()
    if child == 0:
        try:
            os.setsid()
            if os.fork():
                os._exit(0)
            nul = os.open(os.devnull, os.O_RDONLY)
            for src, dst in ((nul, 0), (out, 1), (err, 2)):
                if src == dst:
                    os.set_inheritable(dst, True)
                else:
                    os.dup2(src, dst)
            for fd in {nul, out, err} - {0, 1, 2}:
                os.close(fd)
            start = _start_ticks(os.getpid())
            if not start:
                os._exit(127)
            _write(job.path("pid"), "%d %s\n" % (os.getpid(), start))
            os.execve(sys.executable, [sys.executable, PUBLISH_PY] + list(argv), env)
        except BaseException:  # noqa: BLE001  the forked child must never return into the caller's code
            os._exit(127)
    os.waitpid(child, 0)
    os.close(out)
    os.close(err)
    began = time.monotonic()
    while job.pid() is None:
        if time.monotonic() - began > START_S:
            return False
        time.sleep(POLL_S)
    return True


def _caller_signals(job):
    """A signal to the caller ends the caller, not the publish (the point of this page). SIGINT (a person's Ctrl-C) is
    passed on as SIGTERM, so a person can still stop a publish at the terminal; the caller then follows it to its end."""
    def gone(signum, _frame):
        p = job.pid()
        try:
            _say("this call ended by signal %d; the publish goes on (pid %s). Run the same ./publish again in this clone "
                 "to read its end (output: %s)" % (signum, p[0] if p else "?", job.dir), err=True)
        except Exception:  # noqa: BLE001  the stream may be closed: the exit is what matters
            pass
        os._exit(128 + signum)

    def stop(signum, _frame):
        p = job.pid()
        if p and job.alive():
            try:
                os.kill(p[0], signal.SIGTERM)
            except OSError:
                pass
    for s in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, gone)
    signal.signal(signal.SIGINT, stop)


def run_worker(argv, main):
    """The worker side: run publish.main and write the exit code where the callers read it."""
    d = os.environ.pop(JOB_ENV)
    rc = 1
    try:
        rc = main(argv)
        return rc
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        raise
    finally:
        try:
            sys.stdout.flush()
            sys.stderr.flush()
            _write(os.path.join(d, "result.json"), json.dumps({"rc": rc, "ended": time.time()}))
        except OSError:
            pass


def entry(argv, main):
    """publish.py's __main__: the worker, the inline run, or a caller that starts (or finds) a worker."""
    if os.environ.get(JOB_ENV):
        return run_worker(argv, main)
    if os.environ.get(INLINE_ENV):
        return main(argv)
    cwd = os.getcwd()
    gd = git_dir(cwd)
    if not gd:
        return main(argv)                              # not a clone: publish.py refuses it by name, inline
    root = os.path.join(gd, JOBS)
    stdin_at = stdin_file_arg(argv)
    msg = sys.stdin.read() if stdin_at is not None else None
    key = call_key(cwd, argv, msg)
    try:
        os.makedirs(root, exist_ok=True)
        jobs = _prune(_jobs(root))
    except OSError as e:
        _say("could not keep a job record under %s (%s); running in this process, so a kill of this call ends the "
             "publish" % (root, e), err=True)
        if msg is not None:                            # stdin is read: hand the message on as -m
            argv = list(argv)
            argv[stdin_at[0]:stdin_at[1]] = ["-m", msg]
        return main(argv)
    for j in jobs:
        if j.reported() or j.meta.get("key") != key:
            continue
        r = j.result()
        if r is None and j.alive():
            _say("this same call is already running (pid %s, started %s); following it from its start"
                 % (j.pid()[0], j.meta.get("started", "?")))
            _caller_signals(j)
            return Follow(j).to_end()
        if r is None:
            r = j.result()                             # the result may land between result() and alive()
        if r is not None and r.get("rc") == 0:
            _say("this same call already ran (started %s) and nobody read its end; its output follows"
                 % j.meta.get("started", "?"))
            return Follow(j).to_end()
        _say("this same call ran before (started %s) and %s; running it again" % (j.meta.get("started", "?"), j.summary()))
        j.mark_reported()
    now = time.time()
    for j in jobs:
        if j.reported() or j.meta.get("key") == key or now - j.ended_at() > NOTE_S:
            continue
        _say("another ./publish in this clone (%s, started %s) %s" % (
            " ".join(j.meta.get("argv", []))[:160], j.meta.get("started", "?"), j.summary()))   # cut-ok: a one-line note naming a call, not stored text
    job = Job(os.path.join(root, "%d-%d" % (time.time_ns(), os.getpid())))
    os.makedirs(job.dir)
    wargv = list(argv)
    if msg is not None:
        _write(job.path("message.txt"), msg)
        wargv[stdin_at[0]:stdin_at[1]] = ["-F", job.path("message.txt")]
    _write(job.path("job.json"), json.dumps({"key": key, "argv": list(argv), "cwd": cwd, "caller": os.getpid(),
                                             "started": time.strftime("%Y-%m-%d %H:%M:%S %Z")}))
    job.meta = json.loads(_read(job.path("job.json")))
    _caller_signals(job)
    if not _spawn(job, wargv):
        _say("the publish process did not start within %d s (no pid in %s): could not look; nothing is known to have "
             "run" % (START_S, job.dir), err=True)
        return NO_START_EXIT
    return Follow(job).to_end()

