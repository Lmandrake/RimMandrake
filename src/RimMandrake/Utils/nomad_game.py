#!/usr/bin/env python3
"""nomad_game.py - NomadH1: the headless RimWorld whose process runs in a container on Nomad, the user's work laptop.

For every other program NomadH1 is game `j` of Archmagi: its lock, log, mods, settings and saves are in <instances root>/j
here. This file is the far half: it copies that folder to Nomad, starts and stops the container, and keeps the one
connection that carries the bridge port and the log. Page: design/specs/2026-12-23-more-test-games/nomad_boundary.md.
Tests: src/RimMandrake/rimflow/selftest_nomad_game.py.

    python3 src/RimMandrake/Utils/nomad_game.py state            the profile, the container and the connection
    python3 src/RimMandrake/Utils/game_instance.py launch NomadH1 --wait | stop --instance NomadH1      start and stop it

Nomad sleeps, travels and changes networks. No answer from Nomad raises NoAnswer, which reads COULD NOT LOOK everywhere.
Only the Colima profile `rimtest` is touched: the profile `default` holds the user's own tailscale container.
"""
import contextlib
import io
import json
import os
import shlex
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
_RF = os.path.join(os.path.dirname(HERE), "rimflow")
for _p in (HERE, _RF):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import driver_lock  # noqa: E402
import game_instance  # noqa: E402

LETTER, NAME, MACHINE, SSH_HOST = "j", "NomadH1", "Nomad", "nomad"
EXE = "RimWorld"                    # the Linux build's program; the folder of the Windows build has none of this name
PROFILE, CONTAINER, IMAGE, VOLUME = "rimtest", "nomadh1", "rimtest:1", "rw"
PAGE = "design/specs/2026-12-23-more-test-games/NOMAD_TRIAL.md"

# budget: danger=a closed laptop holds a query or a claim; evidence=0.5 s for a call to an awake Nomad (2026-12-23)
CONNECT_S = 8
# budget: danger=a hung colima or docker on Nomad holds a release for ever; longest=25 s (the profile's start, 2026-12-23)
CALL_S = 300
# budget: danger=an old answer reads as now in `query all`; ends no work: a claim always asks again
ANSWER_AGE_S = 60
BEAT_S = 30.0                       # the keeper's sign of life
POLL_S = 5.0                        # the keeper's look at the lock and the connection
# budget: danger=the game keeps the laptop's memory after Archmagi is gone; counted in signs of life that stay the same, so
# budget: the time that the Mac sleeps does not count and a short loss of the network does not end a sitting
GUARD_BEATS = 20
# budget: danger=a connection that never comes up holds a start; longest=2 s for a connection to an awake Nomad
LINK_S = 60

# What the game keeps for itself on Nomad, or what is Archmagi's alone: neither copied there nor back.
SKIP_DIRS = {"game", "Logs", "BundleCache", "TextureCache", "ShaderCache", "DefDump", "Screenshots", "HardwareProfile"}
SKIP_FILES = ("DRIVER_LOCK", "Player", "bridge_token", "nomad_")

DOCKERFILE = """FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends libicu76 libssl3t64 libstdc++6 libgcc-s1 libvulkan1 \\
    zlib1g socat procps ca-certificates && rm -rf /var/lib/apt/lists/*
ENV HOME=/rw/home LANG=C.UTF-8
"""
# The bridge listens on the container's own localhost only; socat hands it to the open port. The engine writes its log under
# the home folder whatever -logfile says, so that folder is a link into the volume's save folder. The container's output is
# no log: it had 331 lines when the log had 2,304 (2026-12-23).
START_SH = """#!/bin/sh
own="/rw/home/.config/unity3d/Ludeon Studios/RimWorld by Ludeon Studios"
mkdir -p "$own" /rw/save/Logs
[ -L "$own/Logs" ] || { rm -rf "$own/Logs"; ln -s /rw/save/Logs "$own/Logs"; }
socat TCP-LISTEN:%(open)d,fork,reuseaddr TCP:127.0.0.1:%(port)d &
cd /rw/game
export GABP_SERVER_PORT=%(port)d GABP_TOKEN="$(cat /rw/token)"
exec ./RimWorld -savedatafolder=/rw/save -logfile /rw/save/Player.log -Headless -NoCrashDialog
"""
# On Nomad: every docker and colima command goes to this profile's own engine.
PRELUDE = """export PATH=/opt/homebrew/bin:/usr/local/bin:$PATH
d() { docker --context colima-%(profile)s "$@"; }
c() { v=$1; shift; colima "$v" -p %(profile)s "$@"; }
""" % {"profile": PROFILE}
# R is this game's folder on Nomad, under the agent storage root: the lease (the newest sign of life) and the guard.
R_SH = """R="${RM_NOMAD_HOME:-$(python3 "$HOME/dev/Lodestar/bin/lib/agent_storage.py")/RimMandrake/nomadh1}"
"""
# The guard. $1 is the session. The lease's first word is the session of the newest start: another word ends this guard.
GUARD_SH = PRELUDE + R_SH + """last=; same=0
while sleep "${RM_NOMAD_GUARD_S:-%(beat)d}"; do
  now=$(cat "$R/lease" 2>/dev/null)
  case "$now" in "$1 "*) ;; *) exit 0;; esac
  if [ "$now" = "$last" ]; then same=$((same + 1)); else same=0; last=$now; fi
  if [ "$same" -ge %(beats)d ]; then
    d stop -t 10 %(container)s; c stop
    echo "$(date) the guard stopped $1: no sign of life" >> "$R/guard.log"; exit 0
  fi
done
""" % {"beat": BEAT_S, "beats": GUARD_BEATS, "container": CONTAINER}


class NoAnswer(game_instance.Blind):
    """Nomad did not answer. Never means "the game is down" and never means that a test failed."""


class Fault(RuntimeError):
    """Nomad answered and an act on it failed. str() is the reason."""


# --- one call to Nomad ---------------------------------------------------------------------------------------------
def _ssh(*opts):
    """-> the ssh argv up to the command. ServerAlive ends a call within 30 s when the laptop goes to sleep under it.
    RM_NOMAD_SSH: a selftest's stand-in for ssh and Nomad; a test without it never reaches the real laptop."""
    stub = os.environ.get("RM_NOMAD_SSH")
    if stub:
        return shlex.split(stub) + list(opts)
    if os.environ.get("RIMFLOW_LEDGER"):
        raise NoAnswer("%s does not answer: a test names no RM_NOMAD_SSH" % MACHINE)
    if os.name == "nt":
        raise NoAnswer("%s is reached from WSL only: run this with WSL python3" % MACHINE)
    return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=%d" % CONNECT_S, "-o", "ServerAliveInterval=10",
            "-o", "ServerAliveCountMax=3", "-o", "LogLevel=ERROR"] + list(opts) + [SSH_HOST]


def _no_answer(cause):
    said = [ln for ln in str(cause or "").strip().splitlines() if ln.strip()]
    return NoAnswer("%s does not answer (%s)" % (MACHINE, said[-1].strip() if said else "ssh gave no reason"))


def far(script, *args, stdin=None, timeout=CALL_S, ok=(0,)):
    """Run `script` with sh on Nomad -> its output. Raises NoAnswer when ssh gets no answer, Fault for any other exit."""
    cmd = "sh -c %s nomad %s" % (shlex.quote(PRELUDE + script), " ".join(shlex.quote(str(a)) for a in args))
    try:
        p = subprocess.run(_ssh() + [cmd], stdin=stdin or subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise _no_answer("a call took more than %d s" % timeout)
    except OSError as e:
        raise _no_answer(e)
    if p.returncode == 255:
        raise _no_answer(p.stderr)
    if p.returncode not in ok:
        raise Fault("on %s, exit %d: %s" % (MACHINE, p.returncode, (p.stderr or p.stdout).strip()[-800:]))  # cut-ok: the tail of one command's words
    return p.stdout


# --- the small records beside the lock ------------------------------------------------------------------------------
def _path(name):
    return os.path.join(game_instance.data_dir(LETTER), name)


def _load(name):
    try:
        with open(_path(name), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _save(name, d):
    tmp = _path("%s.%d.tmp" % (name, os.getpid()))
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, _path(name))


def _drop(name):
    with contextlib.suppress(OSError):
        os.remove(_path(name))


SESSION, LINK, ANSWER = "nomad_session.json", "nomad_link.json", "nomad_answer.json"


def answers(fresh=True):
    """-> (True, None) when Nomad answers, else (False, why). Not fresh: an answer of the last minute serves."""
    if not fresh:
        got = _load(ANSWER)
        if got and 0 <= time.time() - got.get("at", 0) < ANSWER_AGE_S:
            return bool(got.get("ok")), got.get("why")
    why = None
    try:
        far("true", timeout=3 * CONNECT_S)
    except NoAnswer as e:
        why = str(e)
    if os.path.isdir(game_instance.data_dir(LETTER)):
        with contextlib.suppress(OSError):
            _save(ANSWER, {"at": time.time(), "ok": why is None, "why": why})
    return why is None, why


def _keeper_lives(k):
    """Does the keeper that link record `k` names still run? One that is this process's own child ends as a zombie, which
    still has its pid and start time."""
    ident = (k or {}).get("keeper") or {}
    if ident.get("pid") and os.name != "nt":
        with contextlib.suppress(OSError):
            os.waitpid(ident["pid"], os.WNOHANG)
    return driver_lock.process_alive(ident) is True


def link_down():
    """-> since when (epoch) the keeper of the running start has no connection to Nomad, or None. A keeper that ended has
    none: its last record says when it was up."""
    s, k = _load(SESSION), _load(LINK)
    if not s or not k or k.get("session") != s.get("session"):
        return None
    return k["since"] if k.get("link") == "down" or not _keeper_lives(k) else None


def _state_text():
    return far("l=$(colima list --json) || exit 9\nprintf '%%s\\n' \"$l\"\n"
               "printf '%%s\\n' \"$l\" | grep '\"name\":\"%s\"' | grep -q '\"status\":\"Running\"' || exit 0\n"
               "d ps -a --filter name='^/%s$' --format 'HAS {{.Names}}' || exit 9\n"
               "d inspect -f 'IS {{.State.Running}} {{.State.Pid}} {{.State.StartedAt}}' %s 2>/dev/null || true"
               % (PROFILE, CONTAINER, CONTAINER))


def state():
    """-> {profile: running|stopped|absent, container: running|stopped|absent, pid, start}, read on Nomad now."""
    try:
        out = _state_text()
    except NoAnswer:
        raise
    except Fault as e:
        raise game_instance.Blind("%s: %s" % (NAME, e))
    r = {"profile": "absent", "container": "absent", "pid": None, "start": None}
    for ln in out.splitlines():
        if ln.startswith("{"):
            row = json.loads(ln)
            if row.get("name") == PROFILE:
                r["profile"] = "running" if row.get("status") == "Running" else "stopped"
        elif ln.startswith("IS "):
            _is, up, pid, at = ln.split()
            r["container"] = "running" if up == "true" else "stopped"
            if up == "true":
                import calendar
                r.update(pid=int(pid), start=float(calendar.timegm(time.strptime(at[:19], "%Y-%m-%dT%H:%M:%S"))))
    return r


def procs():
    """game_instance.procs' answer for NomadH1: [{pid, start}] (the pid inside the virtual machine). NoAnswer is Blind."""
    s = state()
    return [{"pid": s["pid"], "start": s["start"]}] if s["container"] == "running" else []


# --- the copy, both ways --------------------------------------------------------------------------------------------
def _kept_here(rel):
    top = rel.split("/", 1)
    return (len(top) > 1 and top[0] in SKIP_DIRS) or top[0].startswith(SKIP_FILES)


def local_files():
    """-> {path on the volume: (size, time in s, path here)}: the game's folder as game/..., the data folder as save/...
    `find` lists 8,500 files on the Windows drive in 2 s; os.walk with os.stat took 51 s (2026-12-23)."""
    d = game_instance.data_dir(LETTER)
    p = subprocess.run(["find", d, "-type", "f", "-printf", "%s %T@ %P\\0"], capture_output=True, timeout=CALL_S)
    if p.returncode:                    # a short list would delete the rest on Nomad
        raise Fault("the files of %s could not be listed: %s" % (d, p.stderr.decode("utf-8", "replace").strip()))
    out = {}
    for row in p.stdout.decode("utf-8", "surrogateescape").split("\0")[:-1]:
        size, at, rel = row.split(" ", 2)
        if rel.startswith("game/"):
            out[rel] = (int(size), int(float(at)), os.path.join(d, rel))
        elif not _kept_here(rel):
            out["save/" + rel] = (int(size), int(float(at)), os.path.join(d, rel))
    return out


_IN = "d run --rm -i -v %s:/rw %s sh -c " % (VOLUME, IMAGE)
_LIST = _IN + shlex.quote("cd \"${RW:-/rw}\" && mkdir -p game save && date '+NOW %s' && find game save -type f "
                          "-printf '%s %T@ %p\\n'")


def far_files():
    """-> ({path on the volume: (size, time in s)}, the clock of Nomad's virtual machine)."""
    out, now = {}, None
    for ln in far(_LIST).splitlines():
        size, at, path = (ln.split(" ", 2) + ["", ""])[:3]
        if size == "NOW":
            now = float(at)
        elif not (path.startswith("save/") and _kept_here(path[5:])):
            out[path] = (int(size), int(float(at)))
    if now is None:
        raise Fault("the list of files on %s has no clock line" % MACHINE)
    return out, now


def push():
    """Make the volume hold what Archmagi's folder holds -> (files sent, bytes, files deleted). An interrupted copy leaves
    a file of another size or time, so the next push sends that file again."""
    here = local_files()
    there, _now = far_files()
    send = sorted((k for k, v in here.items() if there.get(k) != v[:2]), key=lambda k: (k == "game/Version.txt", k))
    gone = sorted(k for k in there if k not in here)
    script = _IN + shlex.quote("cd \"${RW:-/rw}\" && tar -xf - && chmod 600 token && xargs -r -0 rm -f < delete.lst "
                               "&& rm -f delete.lst")
    cmd = "sh -c %s" % shlex.quote(PRELUDE + script)
    p = subprocess.Popen(_ssh("-C") + [cmd], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    port = game_instance.port(LETTER)
    try:
        with tarfile.open(fileobj=p.stdin, mode="w|", format=tarfile.GNU_FORMAT) as t:
            for name, body in (("delete.lst", "".join(k + "\0" for k in gone)), ("token", game_instance.ensure_token(LETTER)),
                               ("start.sh", START_SH % {"port": port, "open": port + 1})):
                ti = tarfile.TarInfo(name)
                body = body.encode("utf-8")
                ti.size, ti.mode, ti.mtime = len(body), 0o755, int(time.time())
                t.addfile(ti, io.BytesIO(body))
            for k in send:
                ti = t.gettarinfo(here[k][2], arcname=k)
                ti.uid = ti.gid = 0
                ti.uname = ti.gname = "root"
                ti.mode, ti.mtime = 0o755, int(ti.mtime)
                with open(here[k][2], "rb") as f:
                    t.addfile(ti, f)
        p.stdin.close()
    except BrokenPipeError:             # the far side ended first; its own words are below
        with contextlib.suppress(OSError):
            p.stdin.close()
    said = p.stdout.read().decode("utf-8", "replace")
    rc = p.wait()
    if rc == 255:
        raise _no_answer(said)
    if rc:
        raise Fault("the copy to %s failed, exit %d: %s" % (MACHINE, rc, said.strip()[-800:]))  # cut-ok: the tail of one command's words
    return len(send), sum(here[k][0] for k in send), len(gone)


def pull(session):
    """Copy back each setting and save that the game wrote -> (files brought back, files left as they are on Archmagi). A
    file that Archmagi changed after the start stays: a run edits the mod list while its game is down."""
    there, _now = far_files()
    here = local_files()
    want, left = [], []
    for k, v in sorted(there.items()):
        if not k.startswith("save/") or v[1] < session["far_at"] - 1 or (k in here and here[k][:2] == v):
            continue
        (left if k in here and here[k][1] > session["at"] else want).append(k)
    if want:
        cmd = "sh -c %s" % shlex.quote(PRELUDE + _IN + shlex.quote("cd \"${RW:-/rw}\" && tar -cf - --null -T -"))
        with tempfile.TemporaryFile() as names, tempfile.TemporaryFile() as err:
            names.write("".join(k + "\0" for k in want).encode("utf-8"))
            names.seek(0)
            p = subprocess.Popen(_ssh("-C") + [cmd], stdin=names, stdout=subprocess.PIPE, stderr=err)
            root = game_instance.data_dir(LETTER)
            fault = None
            try:
                with tarfile.open(fileobj=p.stdout, mode="r|") as t:
                    for ti in t:
                        if ti.isfile() and ti.name in want:       # a name that was not asked for is never written
                            dst = os.path.join(root, *ti.name[5:].split("/"))
                            os.makedirs(os.path.dirname(dst), exist_ok=True)
                            with open(dst + ".part", "wb") as f:
                                _copy(t.extractfile(ti), f)
                            os.utime(dst + ".part", (ti.mtime, ti.mtime))
                            os.replace(dst + ".part", dst)
            except tarfile.TarError as e:
                fault = e
            p.stdout.close()
            rc = p.wait()
            err.seek(0)
            said = err.read().decode("utf-8", "replace")
        if rc == 255:
            raise _no_answer(said)
        if rc or fault:
            raise Fault("the copy from %s failed, exit %d: %s" % (MACHINE, rc, said.strip() or fault))
    return want, left


def _copy(src, dst):
    import shutil
    shutil.copyfileobj(src, dst, 1 << 20)


def _finish_log():
    """The last bytes of the game's log, after its end."""
    log = game_instance.log_path(LETTER)
    have = os.path.getsize(log) if os.path.exists(log) else 0
    cmd = "sh -c %s" % shlex.quote(PRELUDE + _IN + shlex.quote("tail -c +%d \"${RW:-/rw}/save/Logs/Player.log\"" % (have + 1)))
    with open(log, "ab") as f:
        p = subprocess.run(_ssh("-C") + [cmd], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.PIPE, timeout=CALL_S)
    if p.returncode == 255:
        raise _no_answer(p.stderr.decode("utf-8", "replace"))


# --- the start ------------------------------------------------------------------------------------------------------
@contextlib.contextmanager
def _one_at_a_time():
    """One start or stop at a time on this machine (a WSL-side file: the instances folder is a Windows drive)."""
    import hashlib
    d = "/run/user/%d" % os.getuid()    # by its path: a shell without XDG_RUNTIME_DIR must meet the same file
    d = d if os.path.isdir(d) else tempfile.gettempdir()
    key = hashlib.sha256(game_instance.data_dir(LETTER).encode()).hexdigest()[:12]
    with open(os.path.join(d, "rm-nomadh1-%s.lock" % key), "w") as f:
        import fcntl                    # Windows Python has none; it only reads this module
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def holder():
    """-> (the lock's record while a live run or the owner holds the game, else None; what could not be read)."""
    cur, problem = driver_lock._read(game_instance.lock_path(LETTER))
    if problem or cur is None:
        return None, problem
    return (cur if driver_lock._alive(cur)[0] or driver_lock.owner_held(cur) else None), None


def started_under(gen):
    """Does the game that lock generation `gen` started run now, with its keeper? Any other one is started again: a game that
    an earlier holder left, and a game with no keeper, which has no bridge here."""
    ses = _load(SESSION)
    return (bool(ses) and ses.get("gen") == gen and not ses.get("fetched") and
            _keeper_lives(_load(LINK)) and bool(procs()))


def version_refusal():
    """-> why the Linux files are not the version that Archmagi's install reads, or None. Steam updates the install on
    Archmagi and never these files: a test on an older game would answer for another game."""
    import game_version
    try:
        want = game_version.installed(game_instance.a_game_dir())[0]
        have = game_version.installed(game_instance.game_dir(LETTER))[0]
    except game_version.CouldNotLook as e:
        return "the RimWorld version could not be compared with Archmagi's install: %s" % e
    if want == have:
        return None
    return ("%s's Linux files are RimWorld %s and Archmagi's install is %s.\n  REPAIR: get the new Linux files as %s says "
            "under \"How to get a new version\"" % (NAME, have, want, PAGE))


def _up_profile(have):
    """Start the profile when it is down, and make it, its image and its volume when they are not there."""
    flags = "--activate=false --ssh-config=false --mount none"
    if have == "absent":
        flags += " --arch aarch64 --vm-type vz --cpus 4 --memory 12 --disk 3 --root-disk 5"
    # the guard of the last start ends here: its 10 minutes must not run out under the copy
    far(R_SH + "mkdir -p \"$R\" && echo starting > \"$R/lease\"\n" + ("" if have == "running" else "c start %s 1>&2 || exit 1\n" % flags) +
        "d image inspect %s >/dev/null 2>&1 || printf '%%s' \"$1\" | d build -q -t %s - 1>&2 || exit 1\n"
        "d volume create %s >/dev/null" % (IMAGE, IMAGE, VOLUME), DOCKERFILE, timeout=CALL_S * 4 if have == "absent" else CALL_S)


def start(gen, say=lambda s: None):
    """Copy, start the container under the hold of lock generation `gen`, and start its keeper -> the session."""
    with _one_at_a_time():
        old = _load(SESSION)
        if old:
            _end_keeper()
        s = state()
        _up_profile(s["profile"])
        far("d rm -f %s >/dev/null 2>&1; true" % CONTAINER)
        n, size, gone = push()
        say("copied %d files (%.1f MB) to %s, deleted %d there" % (n, size / 1e6, MACHINE, gone))
        log = game_instance.log_path(LETTER)
        if os.path.exists(log):
            os.replace(log, log + ".prev")
        sid = uuid.uuid4().hex[:12]
        port = game_instance.port(LETTER)
        out = far(R_SH + "printf '%%s' \"$2\" > \"$R/guard.sh\" && echo \"$1 0\" > \"$R/lease\" || exit 1\n"
                  "nohup sh \"$R/guard.sh\" \"$1\" </dev/null >/dev/null 2>&1 &\n"
                  "d run --rm -v %s:/rw %s sh -c 'rm -f \"${RW:-/rw}/save/Logs/Player.log\"; date +%%s' || exit 1\n"
                  "d run -d --name %s -v %s:/rw -p 127.0.0.1:%d:%d %s sh /rw/start.sh >/dev/null"
                  % (VOLUME, IMAGE, CONTAINER, VOLUME, port, port + 1, IMAGE), sid, GUARD_SH)
        ses = {"session": sid, "gen": gen, "at": time.time(), "far_at": float(out.split()[-1])}
        _save(SESSION, ses)
        _drop(LINK)
        _spawn_keeper(sid)
        return ses


def _spawn_keeper(sid):
    """The keeper lives in its own unit: a run's end kills every process of the run's unit, and the keeper is what stops
    the game after that end."""
    argv = [sys.executable, os.path.abspath(__file__), "keep", sid]
    env = dict(os.environ, RM_INSTANCES_ROOT=game_instance.root())
    if not os.environ.get("RM_NOMAD_SSH"):
        keys = ["RM_INSTANCES_ROOT", "PATH", "HOME", "RM_DATA_ROOT", "RM_HOST"]
        unit = ["systemd-run", "--user", "--collect", "--quiet", "--unit", "rm-nomadh1-keeper-" + sid]
        r = subprocess.run(unit + ["--setenv=%s=%s" % (k, env[k]) for k in keys if env.get(k)] + argv, capture_output=True,
                           text=True, env=env, timeout=CALL_S)
        if r.returncode == 0:
            return
        sys.stderr.write("nomad_game: no unit for the keeper (%s); it runs beside this process\n" % r.stderr.strip())
    subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)


def launch(gen, wait=False, wait_s=3600, sleep=time.sleep, clock=time.time):
    """-> (exit, text). wait: until the game's log on Archmagi has the bridge's port line."""
    said = []
    t0 = clock()
    ses = start(gen, said.append)
    log, port = game_instance.log_path(LETTER), game_instance.port(LETTER)
    while True:
        k = _load(LINK) or {}
        if k.get("session") == ses["session"] and k.get("link") == "up":
            break
        if time.time() - ses["at"] > LINK_S:
            raise NoAnswer("%s was started, and then %s did not answer: %s" % (NAME, MACHINE, k.get("why") or
                                                                              "its keeper wrote nothing"))
        sleep(0.5)
    text = "started %s on %s, port %d; %s" % (NAME, MACHINE, port, "; ".join(said))
    if not wait:
        return 0, text
    looked = clock()
    while clock() - t0 < wait_s:
        body = game_instance._read(log)
        if "%s %d" % (game_instance.PORT_LINE, port) in body:
            return 0, "%s; bridge up after %d s" % (text, clock() - t0)
        if "[RimBridge] Failed to start server" in body:
            return 1, "%s; [RimBridge] Failed to start server" % text
        if clock() - looked > 10:
            looked = clock()
            if not procs():             # NoAnswer goes up as Blind: could not look, not a failed start
                return 1, "%s ended during its load; the last of %s:\n%s" % (NAME, log, body[-1500:])  # cut-ok: the tail of a log that the message names
        sleep(1)
    return 1, "no port line in %s after %d s; %s is left running" % (log, wait_s, NAME)


# --- the stop -------------------------------------------------------------------------------------------------------
def _end_keeper():
    """End the keeper of the last start, unless it is this process, so that nobody else writes the log."""
    k = _load(LINK) or {}
    ident = k.get("keeper") or {}
    if not ident.get("pid") or ident["pid"] == os.getpid():
        return
    with contextlib.suppress(OSError):
        if _keeper_lives(k):
            os.kill(ident["pid"], signal.SIGTERM)
            for _ in range(100):
                if not _keeper_lives(k):
                    break
                time.sleep(0.1)


def stop(whole=False, session=None):
    """Stop the game, bring back its log, settings and saves -> the line to show. whole: the profile stops too, so the Mac
    has its memory back. session: act only while that start is the newest one (the keeper's call). Raises NoAnswer."""
    with _one_at_a_time():
        ses = _load(SESSION)
        if session and (ses or {}).get("session") != session:
            return "a later start has the game"
        said = []
        s = state()                     # NoAnswer leaves the keeper alive: it stops the game when Nomad is back
        if ses:
            _end_keeper()
        if s["container"] == "running":
            far("d stop -t 10 %s >/dev/null" % CONTAINER)
            said.append("the game stopped")
        if ses and s["profile"] == "running" and not ses.get("fetched"):
            try:
                _finish_log()
                got, left = pull(ses)
                said.append("%d settings and saves brought back" % len(got))
                if left:
                    said.append("left as they are on Archmagi: %s" % ", ".join(x[5:] for x in left))
                _save(SESSION, dict(ses, fetched=True))
            except Fault as e:          # the memory of the Mac is worth more than a save
                said.append("NOT BROUGHT BACK: %s" % e)
        if whole:
            if s["profile"] == "running":
                far(R_SH + "echo none > \"$R/lease\"; c stop 1>&2")
                said.append("the container and the profile %s on %s are stopped" % (PROFILE, MACHINE))
            _drop(SESSION)
        _drop(LINK)
        return "; ".join(said) or "nothing of it ran on %s" % MACHINE


def give_back():
    """What a release does before the lock is free -> the words for its line. Never raises: a lock is always released."""
    if not _load(SESSION):
        return "nothing was started on %s" % MACHINE
    try:
        return stop(whole=True)
    except NoAnswer as e:
        return ("COULD NOT LOOK at the game: %s; its guard there stops the game and gives the memory back after %d minutes "
                "awake" % (e, GUARD_BEATS * BEAT_S / 60))
    except Exception as e:  # noqa: BLE001
        return "the game was NOT STOPPED: %s: %s; its guard on %s stops it" % (type(e).__name__, e, MACHINE)


# --- the keeper -----------------------------------------------------------------------------------------------------
_CARRY = R_SH + """echo LINKED 1>&2
d exec %s sh -c 'tail -c +'"$1"' -F "${RW:-/rw}/save/Logs/Player.log" 2>/dev/null' </dev/null & t=$!
while read -r l; do echo "$l" > "$R/lease"; done
kill $t 2>/dev/null
""" % CONTAINER


class _Link:
    """The one ssh connection of the keeper: the bridge port here, the log into its file, the sign of life there."""

    def __init__(self, sid):
        self.sid, self.p, self.n, self.last = sid, None, 0, 0.0

    def open(self):
        port, log = game_instance.port(LETTER), game_instance.log_path(LETTER)
        have = os.path.getsize(log) if os.path.exists(log) else 0
        cmd = "sh -c %s nomad %d" % (shlex.quote(PRELUDE + _CARRY), have + 1)
        self.err = tempfile.TemporaryFile()
        with open(log, "ab") as out:
            self.p = subprocess.Popen(_ssh("-C", "-o", "ExitOnForwardFailure=yes", "-L", "127.0.0.1:%d:127.0.0.1:%d" % (
                port, port)) + [cmd], stdin=subprocess.PIPE, stdout=out, stderr=self.err)

    def close(self):
        if self.p is None:
            return
        with contextlib.suppress(OSError):
            self.p.stdin.close()
        self.p.terminate()
        self.p.wait()
        self.p = None

    def ended(self):
        """-> why the connection is down, or None while it stands."""
        if self.p is not None and self.p.poll() is None:
            return None
        said = [x for x in self._said() if x != "LINKED"]
        return said[-1] if said else "the connection ended"

    def up(self):
        """Nomad runs the far half of this connection: ssh has opened the port here before that."""
        return self.p is not None and "LINKED" in self._said()

    def _said(self):
        return os.pread(self.err.fileno(), 1 << 16, 0).decode("utf-8", "replace").strip().splitlines()

    def beat(self):
        if self.n and time.time() - self.last < float(os.environ.get("RM_NOMAD_BEAT_S") or BEAT_S):
            return
        self.n, self.last = self.n + 1, time.time()
        with contextlib.suppress(OSError):
            self.p.stdin.write(("%s %d\n" % (self.sid, self.n)).encode())
            self.p.stdin.flush()


def keep(sid):
    """The keeper of start `sid`: ends when that start is no longer the newest, or stops the game when its holder is gone."""
    poll = float(os.environ.get("RM_NOMAD_POLL_S") or POLL_S)
    me = {"platform": "wsl", "pid": os.getpid(), "start": driver_lock._proc_start(os.getpid()),
          "host": driver_lock._local_host(), "boot_id": driver_lock.current_boot_id()}
    link, now, free = _Link(sid), None, 0

    def tell(what, why=None):
        nonlocal now
        if what != now:
            now = what
            with contextlib.suppress(OSError):
                _save(LINK, {"session": sid, "keeper": me, "link": what, "since": time.time(), "why": why})

    def end(*_a):
        link.close()
        os._exit(0)
    signal.signal(signal.SIGTERM, end)
    tell("starting")
    while True:
        ses = _load(SESSION)
        if ses is None and os.path.exists(_path(SESSION)):
            time.sleep(poll)            # a Windows drive under load does not always read; the next look decides
            continue
        if (ses or {}).get("session") != sid:
            break
        if link.p is None:
            link.open()
        why = link.ended()
        if why:
            tell("down", why)
            link.close()
        else:
            link.beat()
            if link.up():
                tell("up")
        cur, problem = holder()
        free = 0 if problem or (cur and cur.get("generation") == ses.get("gen")) else free + 1
        if free >= 2:                   # two looks: a lock that is renewed is away from its place for a moment
            link.close()
            try:
                stop(whole=True, session=sid)
                break
            except NoAnswer as e:
                tell("down", str(e))
            except Fault as e:
                sys.stderr.write("nomad_game keeper: %s\n" % e)
                break                   # the guard on Nomad has the rest
            time.sleep(poll * 6)
        time.sleep(poll)
    link.close()


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="nomad_game.py", description="NomadH1's far half. Start and stop the game with "
                                 "game_instance.py launch|stop.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("state", help="the profile, the container and the connection")
    sub.add_parser("keep", help="the keeper of one start (a start runs it)").add_argument("session")
    a = ap.parse_args(argv)
    if a.cmd == "keep":
        keep(a.session)
        return 0
    try:
        s = state()
    except game_instance.Blind as e:    # NoAnswer, or a look while the profile stops
        print("%s: COULD NOT LOOK: %s" % (NAME, e))
        return 2
    link = "down" if link_down() else (_load(LINK) or {}).get("link") or "none"
    print("%s: profile %s %s, container %s, connection %s" % (NAME, PROFILE, s["profile"], s["container"], link))
    return 0


if __name__ == "__main__":
    sys.exit(main())
