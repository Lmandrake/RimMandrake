#!/usr/bin/env python3
"""waitalive — one long wait for a job, that checks that the job lives. For `claude -p` runs, whose turn ends the run.

  waitalive.py run [--name N] [--max DUR] [--silence DUR] [--progress FILE] -- CMD...   start CMD and wait for its end
  waitalive.py attach NAME [--max DUR] [--silence DUR] [--progress FILE]                wait again for a job of this run

  Call it in ONE foreground Bash call with the tool's `timeout` at 3420000. --max: default and highest 55m. --silence:
  default 10m. The sign of life is growth of CMD's output, of a progress source, or of the CPU time of its process tree.
  Progress sources: --progress FILE or FOLDER (its newest file), and with no flag the job log of a ./publish in the job
  and the run folder of a live scenario (`scene.py`) in the job. A ./publish worker's CPU time counts. The CPU time of a
  Windows program (python.exe, the game) cannot be read: with no progress source, silence then reads COULD NOT LOOK,
  never HUNG. A HUNG line names each reading and what to read next.
  It prints the tail of the output and one verdict line last, and kills nothing:
    0 FINISHED rc=0 | 1 FINISHED rc=N | 2 usage | 3 HUNG (pid) | 4 STILL RUNNING at --max (pid; attach takes it)
    5 COULD NOT LOOK (pid when it still runs) | 6 DIED with no exit code | 7 STOPPED: a write-now stop order for this run (`pipe stop
    --write-now`) ends the wait at once and kills nothing; the order's text reaches the agent when this call returns
  state: $WAITALIVE_STATE, else <data root>/waitalive (rmpaths.py); verdicts.jsonl there holds each verdict.
Page: design/specs/2026-11-23-long-waits/boundary.md
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
# budget: danger=the wait outlives the one-hour prompt cache; ends no work: it reads STILL RUNNING; attach waits again
MAX_WAIT_S = 3300       # under the one-hour prompt cache (page, LIMITS)
# budget: danger=a hung job holds its caller; ends no work: the silence bound of a progress guard: it reads HUNG and kills
# budget: nothing
SILENCE_S = 600
CPU_SHARE = 0.01        # CPU growth under 1% of the silence bound is a poll loop, not work
CPU_MIN_S = 0.05
# budget: danger=a supervisor that never starts holds its caller; never reached in the 14 days to 2026-11-24; no record of its
# budget: run
START_S = 30
KEEP_DAYS = 14
TAIL_LINES = 20
TICK = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
FINISHED, FAILED, USAGE, HUNG, RUNNING, BLIND, DIED, STOPPED = range(8)
# ends no work: how often the wait reads the control store for a write-now order to this run (one indexed read).
# Danger without it: a run inside one long command never sees the order (its PostToolUse hook waits for the call), and
# the order's deadline kills it: 2 of 3 such kills in the 7 days to 2026-11-26 (stuck-items study, part 8).
STOP_POLL_S = 5
# ends no work: how often a progress folder (a scene's run folder) is read. Danger without it: a folder of 344 files on D:
# took 0.5 s to read (2026-12-03), a quarter of each 2 s look. 10 s is 1/60 of the default silence bound.
FOLDER_POLL_S = 10.0


class CouldNotLook(Exception):
    pass


def dur(s):
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([smh]?)\s*", str(s))
    if not m or float(m.group(1)) <= 0:
        raise argparse.ArgumentTypeError("bad duration %r (use 90, 90s, 5m, 2h)" % s)
    return float(m.group(1)) * {"": 1, "s": 1, "m": 60, "h": 3600}[m.group(2)]


def human(s):
    s = int(round(s))
    return "%ds" % s if s < 60 else "%dm%02ds" % (s // 60, s % 60) if s < 3600 else "%dh%02dm" % (s // 3600, s % 3600 // 60)


def state_root():
    env = os.environ.get("WAITALIVE_STATE")
    if env:
        return env
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    try:
        import rmpaths
        return os.path.join(str(rmpaths.rm_data_root()), "waitalive")
    except Exception as e:  # noqa: BLE001  no root: no state can be kept or read
        raise CouldNotLook("no state folder: %s: %s" % (type(e).__name__, e))


def scope_dir(root):
    """The jobs of one detached run (or of one window's shells) have their own folder: two runs may use one name."""
    who = os.environ.get("RM_DETACHED_UNIT") or os.environ.get("RM_ROLE_UNIT") or "window"
    return os.path.join(root, re.sub(r"[^A-Za-z0-9_.-]", "_", who))


def job_name(name):
    return re.sub(r"[^A-Za-z0-9_.~-]", "_", name).lstrip(".") or "job"


def write_json(path, obj):
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    os.replace(tmp, path)


def read_json(path):
    """-> the object, or None when there is no such file. Anything else that is wrong is COULD NOT LOOK."""
    if not os.path.lexists(path):       # a record is only ever added (write_json), never taken away
        return None
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        raise CouldNotLook("%s cannot be read (%s: %s)" % (path, type(e).__name__, e))
    if not isinstance(d, dict):
        raise CouldNotLook("%s holds no record" % path)
    return d


# ------------------------------------------------------------------------------------------------ the process tree

def stat_of(pid):
    """-> (state, ppid, session, cpu ticks with its reaped children, start ticks) or None when it is gone."""
    try:
        with open("/proc/%s/stat" % pid, "rb") as f:
            x = f.read().rsplit(b")", 1)[1].split()
        return x[0].decode(), int(x[1]), int(x[3]), sum(int(v) for v in x[11:15]), int(x[19])
    except (FileNotFoundError, ProcessLookupError):     # the process is gone; any other error is not an answer
        return None
    except (OSError, IndexError, ValueError) as e:
        raise CouldNotLook("/proc/%s/stat cannot be read (%s: %s)" % (pid, type(e).__name__, e))


def boot_id():
    try:
        with open("/proc/sys/kernel/random/boot_id") as f:
            return f.read().strip()
    except OSError as e:
        raise CouldNotLook("the boot id cannot be read (%s: %s)" % (type(e).__name__, e))


def alive(pid, start):
    st = stat_of(pid)
    return bool(st and st[0] not in ("Z", "X") and st[4] == start)


def tree_of(job, extra=()):
    """-> ({pid: stat} of every process, the pids of the job's tree): its session, the `extra` roots (a publish worker
    that left the session), and every descendant of them."""
    procs = {}
    for p in os.listdir("/proc"):
        if p.isdigit():
            st = stat_of(p)
            if st:
                procs[int(p)] = st
    roots = set(extra)
    mine = {p for p, st in procs.items() if st[2] == job or p == job or p in roots}
    grew = True
    while grew:
        more = {p for p, st in procs.items() if st[1] in mine} - mine
        grew = bool(more)
        mine |= more
    return procs, mine


def tree_cpu(job, extra=()):
    """-> CPU seconds of the job's process tree: its session, the `extra` roots, and every descendant."""
    procs, mine = tree_of(job, extra)
    return sum(procs[p][3] for p in mine) / float(TICK)


def argv_of(pid):
    """-> the argument list of pid; [] when it is gone. Any other error is COULD NOT LOOK."""
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as f:
            return [a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a]
    except (FileNotFoundError, ProcessLookupError):     # the process is gone; any other error is not an answer
        return []
    except OSError as e:
        raise CouldNotLook("/proc/%d/cmdline cannot be read (%s: %s)" % (pid, type(e).__name__, e))


def is_windows(pid):
    """True when pid is a Windows program that WSL interop runs: its Linux side is a copy of /init that sleeps, and its
    CPU time is counted on Windows, where /proc cannot see it (measured 2026-12-03: `cmd.exe /c ping` reads exe=/init,
    0 ticks). A link that cannot be read is not a Windows process."""
    if pid == 1:
        return False
    try:
        return os.readlink("/proc/%d/exe" % pid) == "/init"
    except OSError:     # could-not-look-ok: gone, or not ours; such a process is no part of the job's tree
        return False


def win_name(argv):
    exe = next((a for a in argv[1:] if a.lower().endswith(".exe")), argv[0] if argv else "?")
    return os.path.basename(exe.replace("\\", "/"))


# ------------------------------------------------------------------------------------------------ the supervisor

def supervise(d):
    """The job's parent: in its own session, with no pipe of the caller. It writes job.json and, at the end, exit.json."""
    with open(os.path.join(d, "spec.json"), encoding="utf-8") as f:
        spec = json.load(f)
    if os.fork():
        os._exit(0)
    os.setsid()
    boot = boot_id()
    with open(os.path.join(d, "out"), "ab") as out:
        try:
            p = subprocess.Popen(spec["cmd"], stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                 start_new_session=True)
        except OSError as e:
            write_json(os.path.join(d, "exit.json"), {"rc": 127 if isinstance(e, FileNotFoundError) else 126, "at": time.time(),
                                                      "start_error": "%s: %s" % (type(e).__name__, e)})
            os._exit(0)
    st = stat_of(p.pid)
    me = stat_of(os.getpid())
    write_json(os.path.join(d, "job.json"), {"pid": p.pid, "start": st and st[4], "boot": boot, "cmd": spec["cmd"],
                                             "sup": os.getpid(), "sup_start": me and me[4], "at": time.time()})
    rc = p.wait()
    write_json(os.path.join(d, "exit.json"), {"signal": -rc, "at": time.time()} if rc < 0 else {"rc": rc, "at": time.time()})
    os._exit(0)


def running(d):
    """True while the job of folder `d` (or the supervisor that will record its end) runs."""
    if read_json(os.path.join(d, "exit.json")) is not None:
        return False
    job = read_json(os.path.join(d, "job.json"))
    return bool(job) and lives(job, boot_id())


def lives(job, boot):
    """True while the job of record `job` (or its supervisor) runs on the boot `boot`. A job record is written once and
    the boot does not change under a wait, so a wait reads both once (running() reads them each time)."""
    if job.get("boot") != boot:
        return False
    return alive(job.get("pid"), job.get("start")) or alive(job.get("sup"), job.get("sup_start"))


def prune(root, now):
    """Delete the folders of jobs that ended over KEEP_DAYS ago. It never decides a verdict."""
    try:
        for s in os.listdir(root):
            for n in os.listdir(os.path.join(root, s)) if os.path.isdir(os.path.join(root, s)) else []:
                d = os.path.join(root, s, n)
                if (os.path.isfile(os.path.join(d, "spec.json")) and now - os.path.getmtime(d) > KEEP_DAYS * 86400
                        and not running(d)):
                    shutil.rmtree(d, ignore_errors=True)
    except (OSError, CouldNotLook):
        pass


def take_folder(scope, name, cmd, cwd, note):
    """-> (folder, attach?). A live job of the same command in the same folder is attached to. Any other taken name gets
    a number: a job's folder is never reused, so no wait and no attach can read the end of another job."""
    n, d = 1, os.path.join(scope, name)
    while True:
        try:
            os.mkdir(d)
            break
        except FileExistsError:
            pass
        spec = read_json(os.path.join(d, "spec.json"))      # None: another run writes it at this moment
        if spec and spec.get("cmd") == cmd and spec.get("cwd") == cwd and running(d):
            note("NOTE: job %s already runs this command; this wait attaches to it" % os.path.basename(d))
            return d, True
        n += 1
        d = os.path.join(scope, "%s-%d" % (name, n))
    if n > 1:
        note("NOTE: the name %s is taken; this job is %s" % (name, os.path.basename(d)))
    return d, False


TAKE_GEN, TAKE_GAME = "RM_HOST_GUARD_GEN", "RM_HOST_GUARD_GAME"   # game_lock.GEN_ENV, game_lock.GAME_ENV


def take_env(environ, gl=None):
    """-> the variables that let the job drive under the caller's game take: the job runs in its own session, outside
    the caller's process tree, so game_lock (a judge_beside look, a deploy) would read the caller's own hold as another
    run's. One take crosses (RM_HOST_GUARD_GAME names one game): {} when the caller already carries one, holds no game,
    holds two, holds only his hold, or the lock cannot be read (the job still runs, as before)."""
    if environ.get(TAKE_GEN):
        return {}
    try:
        if gl is None:
            rimflow = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow")
            if rimflow not in sys.path:
                sys.path.insert(0, rimflow)
            import game_lock as gl
        held = []
        for g in gl.games():
            r = gl.query(g, pipe=False)
            if r.get("mine") and not r.get("owner_hold") and r.get("generation") is not None:
                held.append((g, r["generation"]))
    except Exception:  # noqa: BLE001 - a take that cannot be read is not handed on; the job runs regardless
        return {}
    if len(held) != 1:
        return {}
    g, gen = held[0]
    wsl = [x for x in (environ.get("WSLENV") or "").split(":") if x]
    for k in (TAKE_GEN, TAKE_GAME):
        if k not in wsl:
            wsl.append(k)
    return {TAKE_GEN: str(gen), TAKE_GAME: str(g), "WSLENV": ":".join(wsl)}


def driver_env(environ, owner=None, comm=None):
    """-> {RM_DRIVER_PID: the caller's claude or codex process} for the job, or {}. The job runs in its own session, so
    no claude stands above it and its supervisor's parent becomes systemd --user, every detached run's ancestor: a
    game_lock.py wait in a job recorded that as its holder, and another detached run read the claim as its own and took
    the game within the minute (ArchBig, 2026-12-15 02:05). With the caller's driver named, the job's take is the
    caller's, as when the caller makes it. {} when the caller already names one, or stands under no claude or codex."""
    if environ.get("RM_DRIVER_PID"):
        return {}
    try:
        if owner is None or comm is None:
            rimflow = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow")
            if rimflow not in sys.path:
                sys.path.insert(0, rimflow)
            import driver_lock as dl
            owner, comm = owner or dl.owner_pid, comm or dl._comm
        pid = owner()
        if comm(pid) not in ("claude", "codex"):
            return {}
    except Exception:  # noqa: BLE001 - a driver that cannot be read is not handed on; the job runs regardless
        return {}
    wsl = [x for x in (environ.get("WSLENV") or "").split(":") if x]
    if "RM_DRIVER_PID" not in wsl:
        wsl.append("RM_DRIVER_PID")
    return {"RM_DRIVER_PID": str(pid), "WSLENV": ":".join(wsl)}


def start(scope, name, cmd, note):
    """-> the job's folder, started (or the live one it attaches to)."""
    try:
        os.makedirs(scope, exist_ok=True)
        cwd = os.getcwd()
        d, attach = take_folder(scope, name, cmd, cwd, note)
        if attach:
            return d
        write_json(os.path.join(d, "spec.json"), {"cmd": cmd, "cwd": cwd})
    except OSError as e:
        raise CouldNotLook("the state folder cannot be written (%s: %s); the command was not started"
                           % (type(e).__name__, e))
    job_env = dict(os.environ)
    job_env.update(driver_env(job_env))
    job_env.update(take_env(job_env))       # each adds its names to the WSLENV the other left
    try:
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "_supervise", d], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, timeout=START_S,
                           env=job_env)
    except (OSError, subprocess.SubprocessError) as e:
        raise CouldNotLook("the supervisor of %s gave no answer (%s)" % (d, type(e).__name__))
    t = time.time()
    while time.time() - t < START_S:
        if os.path.exists(os.path.join(d, "job.json")) or os.path.exists(os.path.join(d, "exit.json")):
            return d
        time.sleep(0.02)
    raise CouldNotLook("no sign of the start of %s in %d s (supervisor exit %s)" % (d, START_S, r.returncode))


# ------------------------------------------------------------------------------------------------ the wait

def size_of(path):
    try:
        s = os.stat(path)
        return s.st_size, s.st_mtime_ns
    except FileNotFoundError:       # not written yet; any other error is not an answer
        return None
    except OSError as e:
        raise CouldNotLook("%s cannot be read (%s: %s)" % (path, type(e).__name__, e))


def stop_order(unit=None):
    """-> the act id of a write-now stop order that waits for this run (RM_ROLE_UNIT, else RM_DETACHED_UNIT), or None.
    A store that is missing or cannot be read answers None: the wait goes on, and the hook and the kill still act."""
    unit = unit or os.environ.get("RM_ROLE_UNIT") or os.environ.get("RM_DETACHED_UNIT")
    db = os.environ.get("RM_CONTROL_DB") or os.path.expanduser("~/.local/state/rimmandrake/control/control.db")
    if not unit or not os.path.exists(db):
        return None
    import sqlite3
    try:
        # budget: danger=a locked store holds the wait; ends no work: a locked read answers None and the wait goes on
        c = sqlite3.connect("file:%s?mode=ro" % db, uri=True, timeout=0.5)
        try:
            r = c.execute("SELECT act FROM stops WHERE unit=? AND mode='write_now' AND state IN ('pending','seen') "
                          "ORDER BY id DESC LIMIT 1", (unit,)).fetchone()
        finally:
            c.close()
    except sqlite3.Error:   # could-not-look-ok: NOT A COLLAPSE: the wait goes on as before; the hook and the kill act
        return None
    return r[0] if r else None


# ------------------------------------------------------------------------------------------------ the progress sources

def safe(text):
    return "".join(c if c.isalnum() else "_" for c in text)


def dir_sig(path):
    """-> (entries, newest mtime_ns, newest path) over a folder and the folders in it, or None when it is not there."""
    try:
        top = list(os.scandir(path))
    except FileNotFoundError:
        return None
    except OSError as e:
        raise CouldNotLook("%s cannot be read (%s: %s)" % (path, type(e).__name__, e))
    n, newest, who = 0, 0, path
    for e in top:
        items = [e]
        try:
            if e.is_dir(follow_symlinks=False):
                items += list(os.scandir(e.path))
        except OSError:     # could-not-look-ok: a folder gone between the two reads holds no newer file
            pass
        for x in items:
            try:
                m = x.stat(follow_symlinks=False).st_mtime_ns
            except OSError:     # could-not-look-ok: gone between the list and the stat
                continue
            n += 1
            if m > newest:
                newest, who = m, x.path
    return n, newest, who


def path_sig(path):
    """-> the sign of a named progress source: a folder's dir_sig, a file's size and time, None when it is not there."""
    return dir_sig(path) if os.path.isdir(path) else size_of(path)


def git_dir_of(cwd):
    d = cwd
    while True:
        g = os.path.join(d, ".git")
        if os.path.isdir(g):
            return g
        if os.path.isfile(g):
            try:
                with open(g, encoding="utf-8") as f:
                    t = f.read().strip()
            except OSError:     # could-not-look-ok: no publish job is found; the output and the CPU still read
                return None
            return os.path.join(d, t[len("gitdir:"):].strip()) if t.startswith("gitdir:") else None
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def publish_jobs(pids, argv=argv_of):
    """-> [(job folder, worker pid or None)] of each ./publish caller among pids. A ./publish runs its work in a worker of
    its own session (publish_job.py), outside the job's tree: its folder is <git dir>/publish-jobs/<time_ns>-<caller pid>,
    and its file `pid` holds "worker-pid start-ticks"."""
    found = []
    for pid in pids:
        if not any(os.path.basename(a) == "publish.py" for a in argv(pid)[:3]):
            continue
        try:
            g = git_dir_of(os.readlink("/proc/%d/cwd" % pid))
        except OSError:     # could-not-look-ok: the caller ended; its output already counts
            continue
        root = g and os.path.join(g, "publish-jobs")
        try:
            names = [n for n in os.listdir(root) if n.endswith("-%d" % pid)] if root else []
        except OSError:     # could-not-look-ok: no job folder yet; the next look finds it
            names = []
        for n in names:
            jd = os.path.join(root, n)
            try:
                with open(os.path.join(jd, "pid"), encoding="utf-8") as f:
                    w = f.read().split()
                st = stat_of(int(w[0]))
                worker = int(w[0]) if st and str(st[4]) == w[1] else None
            except (OSError, ValueError, IndexError):     # could-not-look-ok: no worker yet, or it ended
                worker = None
            found.append((jd, worker))
    return found


def scene_of(argv):
    """-> (script, game or None) when argv runs scene.py (one live scenario), else None. scene_world.run_dir names its run
    folder <time>_<script>_<game>_<pid> under <data root>/scratch/scene_runs."""
    for i, a in enumerate(argv):
        if os.path.basename(a.replace("\\", "/")) == "scene.py":
            rest = argv[i + 1:]
            script = next((os.path.splitext(os.path.basename(x.replace("\\", "/")))[0] for x in rest if x.endswith(".py")),
                          None)
            game = None
            for j, x in enumerate(rest):
                if x == "--game" and j + 1 < len(rest):
                    game = rest[j + 1]
                elif x.startswith("--game="):
                    game = x.split("=", 1)[1]
            return script and safe(script), game and safe(game)
    return None


def scene_runs_root():
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import rmpaths
    return rmpaths.rm_str("scratch", "scene_runs")


def scene_sig(root, scenes, since):
    """-> (folder, entries, newest mtime_ns, newest path) of the newest run folder of one of `scenes` made since the wall
    time `since`, or None when there is none yet."""
    floor = time.strftime("%Y%m%dT%H%M%S", time.localtime(since - 120))
    try:
        names = os.listdir(root)
    except FileNotFoundError:
        return None
    except OSError as e:
        raise CouldNotLook("%s cannot be read (%s: %s)" % (root, type(e).__name__, e))
    keys = ["_%s_%s_" % (s, g) if g else "_%s_" % s for s, g in scenes]
    mine = sorted(n for n in names if n[:15] >= floor and any(k in n[15:] + "_" for k in keys))
    if not mine:
        return None
    sig = dir_sig(os.path.join(root, mine[-1]))
    return (os.path.join(root, mine[-1]),) + tuple(sig or (0, 0, ""))


class Look:
    """The three readings of a job: its output (with each progress source) and the CPU time of its process tree. Each
    look notes which reading moved; `last` is the time of the last sign of life."""

    def __init__(self, d, job, progress, need, t, slow_s=FOLDER_POLL_S):
        self.out, self.job, self.progress, self.need = os.path.join(d, "out"), job, progress, need
        self.slow_s, self.slow = slow_s, {}      # a folder is read at most once per slow_s: {name: (time, sign)}
        self.root = None
        self.workers, self.scenes, self.win = {}, set(), {}
        self.sigs, self.moved, self.blind = {}, {}, {}
        self.cpu = self.c = None
        self.n = 0
        self.last = self.t0 = t
        self.look(t)
        self.cpu_from = t

    def folder(self, name, t, read):
        """-> the sign of a folder reading, read again only once per slow_s (a folder on D: takes up to 0.5 s)."""
        if name not in self.slow or t - self.slow[name][0] >= self.slow_s:
            self.slow[name] = (t, read())
        return self.slow[name][1]

    def sources(self, t):
        """-> {reading name: sign}. A reading that cannot be taken is in self.blind, never a sign."""
        s = {"output": size_of(self.out)}
        if self.progress:
            s["progress " + self.progress] = self.folder("progress", t, lambda: path_sig(self.progress))
        for jd in self.workers:
            s["publish job log " + os.path.join(jd, "out.log")] = (size_of(os.path.join(jd, "out.log")),
                                                                    size_of(os.path.join(jd, "err.log")))
        if self.scenes:
            try:
                self.root = self.root or scene_runs_root()
                s["scene run folder"] = self.folder("scene", t, lambda: scene_sig(self.root, self.scenes,
                                                                                    self.job.get("at") or time.time()))
                self.blind.pop("scene run folder", None)
            except Exception as e:  # noqa: BLE001  no data root, or the folder cannot be read: that reading is blind
                self.blind["scene run folder"] = "%s: %s" % (type(e).__name__, e)
        return s

    def look(self, t):
        """-> True when a reading moved since the last look."""
        life, new_root = False, False
        if self.job:
            args = {}       # each process's argument list is read once per look, by publish_jobs and the loop below

            def argv(p):
                if p not in args:
                    args[p] = argv_of(p)
                return args[p]
            procs, mine = tree_of(self.job["pid"], [w for w in self.workers.values() if w])
            for jd, w in publish_jobs(mine, argv):
                if w and self.workers.get(jd) != w:
                    new_root = True
                self.workers[jd] = w      # None once it ended: a pid that is reused later is no part of the job
            if new_root:
                procs, mine = tree_of(self.job["pid"], [w for w in self.workers.values() if w])
            for p in mine:
                if is_windows(p):
                    self.win[p] = win_name(argv(p))
                sc = scene_of(argv(p))
                if sc and sc[0]:
                    self.scenes.add(sc)
            c = sum(procs[p][3] for p in mine) / float(TICK)
            self.n = len(mine)
            if self.cpu is None or new_root:
                self.cpu = c        # a worker newly joined brings its past CPU time: a base, not growth
            elif c - self.cpu >= self.need:
                life = True
                self.cpu = c
            self.cpu = min(self.cpu, c)     # a child that nobody reaped took its CPU time with it
            self.c = c
        for name, sig in self.sources(t).items():
            if name not in self.sigs:
                self.moved[name] = t
            elif sig != self.sigs[name]:
                self.moved[name] = t
                life = True
            self.sigs[name] = sig
        if life:
            self.last, self.cpu_from = t, t
            self.cpu = self.c if self.c is not None else self.cpu
            self.win = {}
        return life

    def evidence(self, t):
        """-> (text of the three readings, could the CPU be read, is there a progress source, path to read next)."""
        parts, nxt = [], []
        o = self.sigs.get("output")
        parts.append("output %s: no growth in %s (%d bytes)" % (self.out, human(t - self.moved.get("output", self.t0)),
                                                                 o[0] if o else 0))
        for name, sig in self.sigs.items():
            if name == "output":
                continue
            quiet = human(t - self.moved.get(name, self.t0))
            if name == "scene run folder":
                if sig:
                    parts.append("scene run folder %s: no new file in %s (%d files, newest %s)" % (
                        sig[0], quiet, sig[1], os.path.basename(sig[3]) or "none"))
                    nxt.append(sig[0])
                else:
                    parts.append("scene run folder: none of %s made since the job started (under %s)" % (
                        ", ".join(sorted("%s on %s" % (s, g or "any game") for s, g in self.scenes)),
                        self._root_name()))
            elif name.startswith("progress "):
                p = name[len("progress "):]
                parts.append(("the progress file %s is not there" % p) if sig is None
                             else "progress %s: no change in %s" % (p, quiet))
                nxt.append(p)
            else:
                parts.append("%s: no growth in %s" % (name, quiet))
                nxt.append(name.split(" ", 3)[-1])
        for name, why in self.blind.items():
            parts.append("%s: could not look (%s)" % (name, why))
        readable = not self.win
        if readable:
            parts.append("CPU: +%.2f s in %s over %d processes (a sign of life is +%.2f s)" % (
                max(0.0, (self.c or 0.0) - (self.cpu or 0.0)), human(t - self.cpu_from), self.n, self.need))
        else:
            parts.append("CPU: could not look: the work is in the Windows %s, whose CPU time stays on Windows" % (
                ", ".join("process %s (pid %d)" % (n, p) for p, n in sorted(self.win.items()))))
        has_source = len(self.sigs) > 1
        nxt.append(self.out)
        return "; ".join(parts), readable, has_source, nxt

    @staticmethod
    def _root_name():
        try:
            return scene_runs_root()
        except Exception:  # noqa: BLE001  only a name in a line
            return "the scene_runs folder"

    def facts(self):
        return {"cpu": "could not look" if self.win else round(max(0.0, (self.c or 0.0) - (self.cpu or 0.0)), 2),
                "windows": sorted(set(self.win.values())), "sources": sorted(k for k in self.sigs if k != "output"),
                "blind": sorted(self.blind)}


def wait(d, max_s, silence_s, progress=None, now=time.monotonic, sleep=time.sleep, stop_fn=None):
    """-> (verdict, text, facts). Reads the job of folder `d` until its end, its silence bound or max_s."""
    t0 = now()
    job = read_json(os.path.join(d, "job.json"))
    if job is not None and not (isinstance(job.get("pid"), int) and isinstance(job.get("start"), int)):
        raise CouldNotLook("%s names no process" % os.path.join(d, "job.json"))
    need = max(CPU_MIN_S, CPU_SHARE * silence_s)
    L = Look(d, job, progress, need, t0, min(FOLDER_POLL_S, silence_s / 4.0))
    facts = {"pid": job and job.get("pid"), "waited_s": 0, "silent_s": 0}
    stop_fn = stop_order if stop_fn is None else stop_fn
    polled = None
    boot = boot_id() if job else None
    while True:
        end = read_json(os.path.join(d, "exit.json"))
        if end is None and not (lives(job, boot) if job else running(d)):  # ended between the reads, or gone unrecorded
            sleep(0.3)
            end = read_json(os.path.join(d, "exit.json"))
            if end is None:
                if not job:
                    raise CouldNotLook("%s holds no job record" % d)
                return DIED, "DIED: the job is gone and recorded no exit code", facts
        t = now()
        facts.update(waited_s=round(t - t0, 1), silent_s=round(t - L.last, 1))
        if end is not None:
            facts["rc"] = end.get("rc")
            if end.get("signal"):
                return DIED, "DIED: signal %s ended the job; it has no exit code" % end["signal"], facts
            if not isinstance(end.get("rc"), int):
                raise CouldNotLook("%s names no exit code" % os.path.join(d, "exit.json"))
            why = " (the command did not start: %s)" % end["start_error"] if end.get("start_error") else ""
            return (FINISHED if end["rc"] == 0 else FAILED), "FINISHED rc=%d%s" % (end["rc"], why), facts
        L.look(t)
        silent = t - L.last
        facts["silent_s"] = round(silent, 1)
        if silent >= silence_s:
            ev, readable, has_source, nxt = L.evidence(t)
            facts.update(L.facts())
            read = "read next: %s" % ", ".join(dict.fromkeys(nxt))
            if not readable and not has_source:
                facts["still_runs"] = True
                return BLIND, ("COULD NOT LOOK: no sign of life in %s, but the CPU reading cannot be taken, so this is "
                               "not a hang: %s; pid %d still runs, nothing was killed; name the file or folder that the "
                               "work writes: waitalive.py attach NAME --progress PATH; %s"
                               % (human(silent), ev, job["pid"], read)), facts
            return HUNG, ("HUNG: no sign of life in %s: %s; pid %d still runs, nothing was killed; %s"
                          % (human(silent), ev, job["pid"], read)), facts
        if polled is None or t - polled >= STOP_POLL_S:
            polled = t
            order = stop_fn()
            if order:
                facts["stop_act"] = order
                return STOPPED, ("STOP ORDER (write-now, act %s) for this run: the wait ends, the job (pid %d) keeps "
                                 "running and nothing was killed. Write your LEFT OPEN: note now, then end your turn"
                                 % (order, job["pid"])), facts
        if t - t0 >= max_s:
            return RUNNING, "STILL RUNNING after %s; last sign of life %s ago; pid %d" % (
                human(t - t0), human(silent), job["pid"]), facts
        sleep(max(0.02, min(0.2 if t - t0 < 10 else 2.0, silence_s - silent, t0 + max_s - t)))


def tail(path, n=TAIL_LINES):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 8000))
            return [x[:400] for x in f.read().decode("utf-8", "replace").splitlines()[-n:]]  # cut-ok: terminal display
    except OSError as e:
        return ["(output cannot be read: %s)" % e]


def log(root, rec):
    """One line of verdicts.jsonl; -> None, or why it could not be written."""
    try:
        with open(os.path.join(root, "verdicts.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        return None
    except OSError as e:
        return "%s: %s" % (type(e).__name__, e)


WORDS = {FINISHED: "FINISHED", FAILED: "FINISHED", HUNG: "HUNG", RUNNING: "STILL RUNNING", BLIND: "COULD NOT LOOK", DIED: "DIED",
         STOPPED: "STOPPED"}


def parser():
    ap = argparse.ArgumentParser(prog="waitalive.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    for v in ("run", "attach"):
        a = sub.add_parser(v)
        if v == "run":
            a.add_argument("--name")
        else:
            a.add_argument("name")
        a.add_argument("--max", type=dur, default=MAX_WAIT_S)
        a.add_argument("--silence", type=dur, default=SILENCE_S)
        a.add_argument("--progress", metavar="FILE|FOLDER")
    return ap


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["_supervise"]:
        return supervise(argv[1])
    cmd = []
    if "--" in argv:
        i = argv.index("--")
        argv, cmd = argv[:i], argv[i + 1:]
    args = parser().parse_args(argv)
    if args.verb == "run" and not cmd:
        print("waitalive: usage: run [--name N] [--max DUR] [--silence DUR] [--progress FILE] -- CMD...")
        return USAGE

    def note(text):
        print(text, flush=True)
    max_s = args.max
    if max_s > MAX_WAIT_S:
        note("NOTE: --max %s is past the prompt cache; this wait ends at %s (attach takes the rest)"
             % (human(max_s), human(MAX_WAIT_S)))
        max_s = MAX_WAIT_S
    name = job_name(args.name or "job-%s-%d" % (time.strftime("%H%M%S"), os.getpid()))
    facts, root, d = {}, None, None
    try:
        if not os.path.exists("/proc/self/stat"):
            raise CouldNotLook("no /proc on this machine: the sign of life cannot be read")
        root = state_root()
        scope = scope_dir(root)
        if args.verb == "run":
            prune(root, time.time())
            d = start(scope, name, cmd, note)
            name = os.path.basename(d)
            job = read_json(os.path.join(d, "job.json"))        # None: the command did not start
            note("waitalive: job %s, pid %s, output %s" % (name, job.get("pid") if job else "none", os.path.join(d, "out")))
        else:
            name = job_name(args.name)
            d = os.path.join(scope, name)
            if not os.path.isdir(d):
                d = None
                try:
                    known = sorted(os.listdir(scope))
                except OSError:
                    known = []
                raise CouldNotLook("no job %s of this run (its jobs: %s)" % (name, ", ".join(known) or "none"))
            if os.path.isdir("%s-2" % d):
                note("NOTE: the name %s was taken again later: %s" % (name, ", ".join(
                    sorted(x for x in os.listdir(scope) if re.fullmatch(re.escape(name) + r"-\d+", x)))))
        code, text, facts = wait(d, max_s, args.silence, args.progress)
    except (CouldNotLook, OSError) as e:
        code, text = BLIND, "COULD NOT LOOK: %s" % (e if isinstance(e, CouldNotLook) else "%s: %s" % (type(e).__name__, e))
    if d:
        for line in tail(os.path.join(d, "out")):
            print("| " + line)
        text += " | job %s, output %s" % (name, os.path.join(d, "out"))
        text = text.replace("attach NAME", "attach %s" % name)
        if code in (HUNG, RUNNING) or facts.get("still_runs"):
            text += " | wait again: waitalive.py attach %s" % name
    if root and os.path.isdir(root):
        bad = log(root, dict(facts, at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), verdict=WORDS[code], name=name,
                             unit=os.environ.get("RM_DETACHED_UNIT") or os.environ.get("RM_ROLE_UNIT"), silence_s=args.silence,
                             max_s=max_s))
        if bad:
            note("NOTE: the verdict was not logged (%s)" % bad)
    print("waitalive: " + text, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
