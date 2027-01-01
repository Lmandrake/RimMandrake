#!/usr/bin/env python3
"""nomad_game.py - NomadH1, NomadH2 and on: headless RimWorlds that run in containers on Nomad, the user's work laptop.

For every other program NomadH1 is game `j` of Archmagi (NomadH2 is `k`, and so on; game_names.py lists them): its lock, log,
mods, settings and saves are in <instances root>/j here. This file is the far half: it copies that folder to Nomad, starts and
stops the container, and keeps the one connection that carries the bridge port and the log. Each game has a virtual machine,
a container, a keeper and a guard of its own, so no act on one game reaches another.
Page: design/specs/2026-12-23-more-test-games/nomad_boundary.md. Tests: src/RimMandrake/rimflow/selftest_nomad_game.py.

    python3 src/RimMandrake/Utils/nomad_game.py state [GAME]     the profile, the container and the connection of each game
    python3 src/RimMandrake/Utils/nomad_game.py install GAME     make its folder here from NomadH1's (once, and after an update)
    python3 src/RimMandrake/Utils/game_instance.py launch NomadH1 --wait | stop --instance NomadH1      start and stop it

Nomad sleeps, travels and changes networks. No answer from Nomad raises NoAnswer, which reads COULD NOT LOOK everywhere.
Only the games' own Colima profiles are touched: the profile `default` holds the user's own tailscale container.
"""
import contextlib
import io
import json
import os
import shlex
import signal
import socket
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
import game_names  # noqa: E402

MACHINE, SSH_HOST = "Nomad", "nomad"
EXE = "RimWorld"                    # the Linux build's program; the folder of the Windows build has none of this name
IMAGE, VOLUME = "rimtest:1", "rw"
# One virtual machine of a game. Danger of more: the user's laptop runs short of memory or disk for the user's own work.
# Readings of 2026-12-24: NOMAD_TRIAL.md, "How many games Nomad carries".
# The disk holds the files of a game with the longest mod list here (38 mods: 3.9 GB), the texture cache that this list makes
# (3.3 GB) and CACHE_ROOM_KB. It takes from the Mac only what is written on it: 54 GB for six games that all have that list, and
# never more than 89 GB. Six games took 32 GB when the Mac had 78 GB more free (2026-12-25; the page's "Disk").
VM = "--cpus 4 --memory 5 --disk 12"
# A start with less room than this deletes the texture cache first: the longest list makes 3.3 GB of it.
CACHE_ROOM_KB = 4 << 20
# What a start may put on the disk: its size (in GB of 10^9, so about 7% stays for docker and the file system) less that room.
# Danger: NomadH1 had 4.9 GB of old test saves and 5.8 GB of game files on its 12 GB, and no start could go on (2027-01-01).
FILES_B = int(VM.split("--disk ")[1].split()[0]) * 10 ** 9 - CACHE_ROOM_KB * 1024
# Less than this is a full disk: a write of some MB fails before the last KB is gone.
FULL_KB = 16 << 10
NO_SPACE = "No space left on device"
NO_ENGINE = ("error during connect", "Cannot connect to the Docker daemon")    # docker's words for an engine that is not there
PAGE = "design/specs/2026-12-23-more-test-games/NOMAD_TRIAL.md"

# budget: danger=a closed laptop holds a query or a claim; evidence=0.5 s for a call to an awake Nomad (2026-12-23)
CONNECT_S = 8
# budget: danger=a hung colima or docker on Nomad holds a release for ever; longest=25 s (the profile's start, 2026-12-23)
CALL_S = 300
# budget: danger=an old answer reads as now in `query all`; ends no work: a claim always asks again
ANSWER_AGE_S = 60
BEAT_S = 30.0                       # the keeper's sign of life
POLL_S = 5.0                        # the keeper's look at the lock and the connection
LOOK_S = 10.0                       # a waiting launch's look at the disk and the process of the game
# budget: danger=the game keeps the laptop's memory after Archmagi is gone; counted in signs of life that stay the same, so
# budget: the time that the Mac sleeps does not count and a short loss of the network does not end a sitting
GUARD_BEATS = 20
# budget: danger=a connection that never comes up holds a start; longest=2 s for a connection to an awake Nomad
LINK_S = 60

# What the game keeps for itself on Nomad, or what is Archmagi's alone: neither copied there nor back.
SKIP_DIRS = {"game", "Logs", "BundleCache", "TextureCache", "ShaderCache", "DefDump", "Screenshots", "HardwareProfile"}
SKIP_FILES = ("DRIVER_LOCK", "Player", "bridge_token", "nomad_")
# The traces and log copies that the game writes: a stop brings them here and no start sends them. The game deletes old ones there by
# its own rule, so each start sent all of them again: 2,035 MB for NomadH3 (2026-12-31).
TRACES = "save/JawaBench/tps/"
# What walk_port.py (HanSolo) moved out of the game to put back later: Archmagi's alone. 1.2 GB of it stood on NomadH1's disk.
ASIDE = "_WalkPortAside"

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
# The guard. $1 is the session. The lease's first word is the session of the newest start: another word ends this guard.
GUARD_SH = """last=; same=0
while sleep "${RM_NOMAD_GUARD_S:-%(beat)d}"; do
  now=$(cat "$R/lease" 2>/dev/null)
  case "$now" in "$1 "*) ;; *) exit 0;; esac
  if [ "$now" = "$last" ]; then same=$((same + 1)); else same=0; last=$now; fi
  if [ "$same" -ge %(beats)d ]; then
    d stop -t 10 %(container)s; c stop
    echo "$(date) the guard stopped $1: no sign of life" >> "$R/guard.log"; exit 0
  fi
done
"""
# The far half of the keeper's connection: the log to its output, the signs of life to the lease. The reader of the log ends with
# the game's container, or alone when docker drops it: the last word tells the two apart. The signs of life go on after the game
# ended, because its run still holds it.
CARRY_SH = """echo LINKED 1>&2
{ d exec %(container)s sh -c 'tail -c +'"$1"' -F "${RW:-/rw}/save/Logs/Player.log" 2>/dev/null'
  sleep 1       # docker writes down the end of a container a moment after the end of its reader
  case "$(d inspect -f '{{.State.Running}} {{.State.OOMKilled}}' %(container)s 2>/dev/null)" in
    "true "*) echo LOG_DROPPED 1>&2;; "false true") echo GAME_ENDED OUT_OF_MEMORY 1>&2;; *) echo GAME_ENDED 1>&2;; esac
} </dev/null & t=$!
while read -r l; do echo "$l" > "$R/lease"; done
kill $t 2>/dev/null
"""


class NoAnswer(game_instance.Blind):
    """Nomad did not answer. Never means "the game is down" and never means that a test failed."""


class Fault(RuntimeError):
    """Nomad answered and an act on it failed. str() is the reason."""


# --- one call to Nomad ---------------------------------------------------------------------------------------------
# The home network's own way to Nomad, when both stand on it. `ssh nomad` goes through a relay in another city: 1 to 2 MB/s and 40 ms
# a call; the home network gave 50 MB/s (2026-12-24). Nomad tells its address at each start; the host key still has to be Nomad's.
LAN = "nomad_lan.json"


def _lan():
    """-> the ssh option for the address on the home network, when it takes a connection now, else []."""
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
        with open(os.path.join(game_instance.root(), LAN), encoding="utf-8") as f:
            d = json.load(f)
        socket.create_connection((d["ip"], d["port"]), timeout=1).close()
        return ["-o", "HostName=" + d["ip"]]
    return []


def _by_lan(argv):
    return any(a.startswith("HostName=") for a in argv)


def forget_lan():
    with contextlib.suppress(OSError):
        os.remove(os.path.join(game_instance.root(), LAN))


def learn_lan(said):
    """Keep the first address in `said` (Nomad's own answer) that takes a connection from here."""
    forget_lan()
    for ip in said.split():
        with contextlib.suppress(OSError):
            socket.create_connection((ip, 22), timeout=1).close()
            with open(os.path.join(game_instance.root(), LAN), "w", encoding="utf-8") as f:
                json.dump({"ip": ip, "port": 22}, f)
            return


def _ssh(*opts):
    """-> the ssh argv up to the command. ServerAlive ends a call within 30 s when the laptop goes to sleep under it.
    RM_NOMAD_SSH: a selftest's stand-in for ssh and Nomad; a test without it never reaches the real laptop."""
    stub = os.environ.get("RM_NOMAD_SSH")
    if stub:
        return shlex.split(stub) + _lan() + list(opts)
    if os.environ.get("RIMFLOW_LEDGER"):
        raise NoAnswer("%s does not answer: a test names no RM_NOMAD_SSH" % MACHINE)
    if os.name == "nt":
        raise NoAnswer("%s is reached from WSL only: run this with WSL python3" % MACHINE)
    return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=%d" % CONNECT_S, "-o", "ServerAliveInterval=10",
            "-o", "ServerAliveCountMax=3", "-o", "LogLevel=ERROR"] + _lan() + list(opts) + [SSH_HOST]


def _no_answer(cause):
    said = [ln for ln in str(cause or "").strip().splitlines() if ln.strip()]
    return NoAnswer("%s does not answer (%s)" % (MACHINE, said[-1].strip() if said else "ssh gave no reason"))


# --- the small records beside the lock ------------------------------------------------------------------------------
SESSION, LINK, ANSWER = "nomad_session.json", "nomad_link.json", "nomad_answer.json"


def _keeper_lives(k):
    """Does the keeper that link record `k` names still run? One that is this process's own child ends as a zombie, which
    still has its pid and start time."""
    ident = (k or {}).get("keeper") or {}
    if ident.get("pid") and os.name != "nt":
        with contextlib.suppress(OSError):
            os.waitpid(ident["pid"], os.WNOHANG)
    return driver_lock.process_alive(ident) is True


# --- the copy, both ways --------------------------------------------------------------------------------------------
def _kept_here(rel):
    top = rel.split("/", 1)
    return (len(top) > 1 and top[0] in SKIP_DIRS) or top[0].startswith(SKIP_FILES)


# Run in a container of the image beside the game's own: what reads and writes the volume.
INSIDE = "d run --rm -i -v %s:/rw %s sh -c " % (VOLUME, IMAGE)
LIST_SH = INSIDE + shlex.quote("cd \"${RW:-/rw}\" && mkdir -p game save && date '+NOW %s' && find game save -type f "
                               "-printf '%s %T@ %p\\n'")


def _copy(src, dst):
    import shutil
    shutil.copyfileobj(src, dst, 1 << 20)


class Far:
    """One game that runs on Nomad. of(name) gives it."""

    EXE, PAGE, Fault = EXE, PAGE, Fault     # what game_instance reads of a far game

    def __init__(self, letter):
        self.letter, self.name = letter, game_names.show_key("archmagi." + letter)
        if game_names.RUNS_ON.get(self.name) != MACHINE:
            raise game_instance.InstanceError("%s does not run on %s" % (self.name, MACHINE))
        n = self.name[len("NomadH"):]
        self.container, self.profile = self.name.lower(), "rimtest" + (n if n != "1" else "")
        # On Nomad: every docker and colima command goes to this game's own profile.
        self.prelude = ("export PATH=/opt/homebrew/bin:/usr/local/bin:$PATH\n"
                        "d() { docker --context colima-%s \"$@\"; }\n"
                        "c() { v=$1; shift; colima \"$v\" -p %s \"$@\"; }\n" % (self.profile, self.profile))
        # R is this game's folder on Nomad, under the agent storage root: the lease (the newest sign of life) and the guard.
        self.r_sh = ("R=\"${RM_NOMAD_HOME:-$(python3 \"$HOME/dev/Lodestar/bin/lib/agent_storage.py\")/RimMandrake}/%s\"\n"
                     % self.container)
        self.guard_sh = self.prelude + self.r_sh + GUARD_SH % {"beat": BEAT_S, "beats": GUARD_BEATS, "container": self.container}
        self.carry = self.r_sh + CARRY_SH % {"container": self.container}

    def far(self, script, *args, timeout=CALL_S, ok=(0,)):
        """Run `script` with sh on Nomad -> its output. Raises NoAnswer when ssh gets no answer, Fault for any other exit."""
        cmd = "sh -c %s nomad %s" % (shlex.quote(self.prelude + script), " ".join(shlex.quote(str(a)) for a in args))
        try:
            argv = _ssh()
            p = subprocess.run(argv + [cmd], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=timeout)
            if p.returncode == 255 and _by_lan(argv):       # another machine has that address now, or its door is shut
                forget_lan()
                p = subprocess.run(_ssh() + [cmd], stdin=subprocess.DEVNULL, capture_output=True, text=True,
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

    # --- the small records beside the lock
    def _path(self, name):
        return os.path.join(game_instance.data_dir(self.letter), name)

    def _load(self, name):
        try:
            with open(self._path(name), encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else None
        except (OSError, ValueError):
            return None

    def _save(self, name, d):
        tmp = self._path("%s.%d.tmp" % (name, os.getpid()))
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(tmp, self._path(name))

    def _drop(self, name):
        with contextlib.suppress(OSError):
            os.remove(self._path(name))

    def answers(self, fresh=True):
        """-> (True, None) when Nomad answers, else (False, why). Not fresh: an answer of the last minute serves."""
        # one record for all: with a closed laptop each question takes up to 24 s, and `query all` asks for every game
        at, got = os.path.join(game_instance.root(), ANSWER), None
        if not fresh:
            with contextlib.suppress(OSError, ValueError), open(at, encoding="utf-8") as f:
                got = json.load(f)
            if got and 0 <= time.time() - got.get("at", 0) < ANSWER_AGE_S:
                return bool(got.get("ok")), got.get("why")
        why = None
        try:
            self.far("true", timeout=3 * CONNECT_S)
        except NoAnswer as e:
            why = str(e)
        with contextlib.suppress(OSError):
            with open("%s.%d.tmp" % (at, os.getpid()), "w", encoding="utf-8") as f:
                json.dump({"at": time.time(), "ok": why is None, "why": why}, f)
            os.replace("%s.%d.tmp" % (at, os.getpid()), at)
        return why is None, why

    def link_words(self):
        """-> why the started game has no bridge now, in words for one line, or None. Danger: a run stops and starts its own game
        for minutes at a time; its old keeper is ended then, and that read "Nomad does not answer" (2026-12-31)."""
        k = None
        while True:
            seen, s, k = k, self._load(SESSION), self._load(LINK)
            if self._changing():
                return "its run stops or starts it now, so it has no bridge until that is done"
            if not s or not k or k.get("session") != s.get("session"):
                return None
            at = time.strftime("%H:%M %Z", time.localtime(k["since"]))
            again = "a launch by its run starts it again: python3 src/RimMandrake/Utils/game_instance.py launch %s --wait" % self.name
            if not _keeper_lives(k):
                if k != seen:               # a stop or a start that ended between the two looks wrote another record
                    continue
                return "its keeper on Archmagi ended, so it has no bridge and its log stands still; " + again
            if k.get("link") == "ended":
                why = (": its virtual machine of %s GB had no memory left, so do less in one start (each new map takes more)"
                       % VM.split("--memory ")[1].split()[0] if "OUT_OF_MEMORY" in (k.get("why") or "") else ", and nobody stopped it")
                return "its game ended at %s%s; %s" % (at, why, again)
            if k.get("link") == "down":
                return "%s does not answer since %s: its bridge and its log stand still" % (MACHINE, at)
            return None

    def _state_text(self):
        return self.far("l=$(colima list --json) || exit 9\nprintf '%%s\\n' \"$l\"\n"
                   "printf '%%s\\n' \"$l\" | grep '\"name\":\"%s\"' | grep -q '\"status\":\"Running\"' || exit 0\n"
                   "d ps -a --filter name='^/%s$' --format 'HAS {{.Names}}' || exit 9\n"
                   "d inspect -f 'IS {{.State.Running}} {{.State.Pid}} {{.State.StartedAt}}' %s 2>/dev/null || true"
                   % (self.profile, self.container, self.container))

    def state(self):
        """-> {profile: running|stopped|absent, container: running|stopped|absent, pid, start}, read on Nomad now."""
        try:
            out = self._state_text()
        except NoAnswer:
            raise
        except Fault as e:
            raise game_instance.Blind("%s: %s" % (self.name, e))
        r = {"profile": "absent", "container": "absent", "pid": None, "start": None}
        for ln in out.splitlines():
            if ln.startswith("{"):
                row = json.loads(ln)
                if row.get("name") == self.profile:
                    r["profile"] = "running" if row.get("status") == "Running" else "stopped"
            elif ln.startswith("IS "):
                _is, up, pid, at = ln.split()
                r["container"] = "running" if up == "true" else "stopped"
                if up == "true":
                    import calendar
                    r.update(pid=int(pid), start=float(calendar.timegm(time.strptime(at[:19], "%Y-%m-%dT%H:%M:%S"))))
        return r

    def procs(self):
        """game_instance.procs' answer for NomadH1: [{pid, start}] (the pid inside the virtual machine). NoAnswer is Blind."""
        s = self.state()
        return [{"pid": s["pid"], "start": s["start"]}] if s["container"] == "running" else []

    # --- the folder on Archmagi
    def install(self):
        """Make this game's folder on Archmagi from NomadH1's -> the line to show: the game's files, the Workshop mods and the
        bridge, never a mod that a run deployed, a save or a setting. Again after an update of NomadH1's files."""
        first = every()[0]
        if self is first:
            raise game_instance.Refused("%s is where the others come from: %s says how to get its files" % (self.name, PAGE))
        if self.holder()[0]:
            raise game_instance.Refused("%s is held: a run may use its files now" % self.name)
        src, dst = game_instance.game_dir(first.letter), game_instance.game_dir(self.letter)
        os.makedirs(os.path.join(dst, "Mods"), exist_ok=True)
        keep = [m for m in os.listdir(os.path.join(src, "Mods")) if m.isdigit() or m == "SouthDrawsFront"]
        for args in (["--delete", "--exclude=/Mods/", "--exclude=/%s/" % ASIDE, src + "/", dst + "/"],
                     [os.path.join(src, "Mods", m) for m in keep] + [os.path.join(dst, "Mods") + "/"]):
            p = subprocess.run(["rsync", "-rt"] + args, capture_output=True, text=True, timeout=game_instance.COPY_TIMEOUT_S)
            if p.returncode:
                raise Fault("the copy of %s's files failed: %s" % (first.name, p.stderr.strip()[-800:]))  # cut-ok: the tail of one command's words
        game_instance.prepare(self.letter)
        return "%s: installed in %s from %s's files, %d mods with it" % (self.name, dst, first.name, len(keep))

    # --- the copy, both ways
    def local_files(self):
        """-> {path on the volume: (size, time in s, path here)}: the game's folder as game/..., the data folder as save/...
        `find` lists 8,500 files on the Windows drive in 2 s; os.walk with os.stat took 51 s (2026-12-23)."""
        d = game_instance.data_dir(self.letter)
        p = subprocess.run(["find", d, "(", "-path", os.path.join(d, ASIDE), "-o", "-path", os.path.join(d, "game", ASIDE), ")", "-prune",
                            "-o", "-type", "f", "-printf", "%s %T@ %P\\0"], capture_output=True, timeout=CALL_S)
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

    def far_files(self):
        """-> ({path on the volume: (size, time in s)}, the clock of Nomad's virtual machine)."""
        out, now = {}, None
        for ln in self.far(LIST_SH).splitlines():
            size, at, path = (ln.split(" ", 2) + ["", ""])[:3]
            if size == "NOW":
                now = float(at)
            elif not (path.startswith("save/") and _kept_here(path[5:])):
                out[path] = (int(size), int(float(at)))
        if now is None:
            raise Fault("the list of files on %s has no clock line" % MACHINE)
        return out, now

    def push(self, say=lambda s: None):
        """Make the volume hold what Archmagi's folder holds -> (files sent, bytes, files deleted). An interrupted copy leaves
        a file of another size or time, so the next push sends that file again. What goes is deleted first: a new mod set
        beside the old one filled the disk. The oldest saves stay on Archmagi when FILES_B has no room for all of them."""
        here = self.local_files()
        there, _now = self.far_files()
        over = sum(v[0] for k, v in here.items() if not k.startswith(TRACES)) + sum(
            v[0] for k, v in there.items() if k.startswith(TRACES)) - FILES_B
        left = []
        for k in sorted((k for k in here if k.startswith("save/Saves/")), key=lambda k: here[k][1]):
            if over <= 0:
                break
            over -= here.pop(k)[0]
            left.append(k)
        if left:
            say("%d old saves stay on Archmagi, the disk has no room for them (to send one: `touch` it in %s and start again)"
                % (len(left), os.path.join(game_instance.data_dir(self.letter), "Saves")))
        send = sorted((k for k, v in here.items() if there.get(k) != v[:2] and not k.startswith(TRACES)),
                      key=lambda k: (k == "game/Version.txt", k))
        gone = sorted(k for k in there if k not in here and not k.startswith(TRACES))
        dead = "".join(k + "\0" for k in gone).encode("utf-8", "surrogateescape")
        script = INSIDE + shlex.quote("cd \"${RW:-/rw}\" && head -c %d | xargs -r -0 rm -f && tar -xf - && chmod 600 token " % len(dead) +
                                   "&& rm -f delete.lst && mkdir -p game/Mods && find game/Mods -mindepth 1 -type d -empty -delete")
        cmd = "sh -c %s" % shlex.quote(self.prelude + script)
        p = subprocess.Popen(_ssh("-C") + [cmd], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        port = game_instance.port(self.letter)
        try:
            p.stdin.write(dead)
            p.stdin.flush()
            with tarfile.open(fileobj=p.stdin, mode="w|", format=tarfile.GNU_FORMAT) as t:
                for name, body in (("token", game_instance.ensure_token(self.letter)),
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

    def pull(self, session):
        """Copy back each setting and save that the game wrote -> (files brought back, files left as they are on Archmagi). A
        file that Archmagi changed after the start stays: a run edits the mod list while its game is down."""
        there, _now = self.far_files()
        here = self.local_files()
        want, left = [], []
        for k, v in sorted(there.items()):
            if not k.startswith("save/") or v[1] < session["far_at"] - 1 or (k in here and here[k][:2] == v):
                continue
            (left if k in here and here[k][1] > session["at"] else want).append(k)
        if want:
            cmd = "sh -c %s" % shlex.quote(self.prelude + INSIDE + shlex.quote("cd \"${RW:-/rw}\" && tar -cf - --null -T -"))
            with tempfile.TemporaryFile() as names, tempfile.TemporaryFile() as err:
                names.write("".join(k + "\0" for k in want).encode("utf-8"))
                names.seek(0)
                p = subprocess.Popen(_ssh("-C") + [cmd], stdin=names, stdout=subprocess.PIPE, stderr=err)
                root = game_instance.data_dir(self.letter)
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

    def follow(self, folder, writer, into):
        """Bring the trace files of one bridge session (tps_*_<writer>_*.jsonl in `folder`, a path in the container) up to
        date in the folder `into`. The game only appends to them, so a call copies what is new; a file that became shorter
        is copied whole. `into` is not the game's folder on Archmagi: a copy there would keep pull() from the last rows."""
        where = "${RW:-/rw}/" + folder[len("/rw/"):]
        inside = "cd \"%s\" && " % where
        listed = self.far("d exec %s sh -c %s" % (self.container, shlex.quote(
            inside + "find . -maxdepth 1 -type f -name %s -printf '%%s %%f\\n'" % shlex.quote("tps_*_%s_*.jsonl" % writer))))
        for ln in listed.splitlines():
            size, name = ln.split(" ", 1)
            here = os.path.join(into, os.path.basename(name))
            have = os.path.getsize(here) if os.path.exists(here) else 0
            if have == int(size):
                continue
            if have > int(size):
                have = 0
            cmd = "sh -c %s" % shlex.quote(self.prelude + "d exec %s sh -c %s" % (self.container, shlex.quote(
                inside + "tail -c +%d %s" % (have + 1, shlex.quote("./" + name)))))
            with open(here, "ab" if have else "wb") as f:
                p = subprocess.run(_ssh("-C") + [cmd], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.PIPE, timeout=CALL_S)
            if p.returncode:
                said = p.stderr.decode("utf-8", "replace")
                raise _no_answer(said) if p.returncode == 255 else Fault("the trace %s could not be read on %s: %s" % (name, MACHINE, said.strip()))

    def _finish_log(self):
        """The last bytes of the game's log, after its end."""
        log = game_instance.log_path(self.letter)
        have = os.path.getsize(log) if os.path.exists(log) else 0
        cmd = "sh -c %s" % shlex.quote(self.prelude + INSIDE + shlex.quote("tail -c +%d \"${RW:-/rw}/save/Logs/Player.log\"" % (have + 1)))
        with open(log, "ab") as f:
            p = subprocess.run(_ssh("-C") + [cmd], stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.PIPE, timeout=CALL_S)
        if p.returncode == 255:
            raise _no_answer(p.stderr.decode("utf-8", "replace"))

    # --- the disk of the virtual machine
    def _make_room(self):
        """Before a start, with no container of the game up -> the words for its line, or None when nothing was deleted. The game
        makes the cache again at its next load; packs of older mod versions stay in it for good."""
        out = self.far(INSIDE + shlex.quote(
            "cd \"${RW:-/rw}\" && free() { df --output=size,avail -k . | tail -n 1 | { read -r _s a; echo \"$a\"; }; } && a=$(free) && "
            "if [ \"$a\" -lt %d ] && [ -d save/TextureCache ]; then rm -rf save/TextureCache && echo \"$a $(free)\"; fi"
            % CACHE_ROOM_KB))
        if not out.split():
            return None
        had, has = (int(x) * 1024 / 1e9 for x in out.split())
        return "its disk had %.1f GB free: the texture cache was deleted, %.1f GB are free now" % (had, has)

    def _room_or_restart(self, say):
        """_make_room(), which works in a container; a full disk refuses every new container, so nothing could ever be
        deleted. Then the texture cache is deleted from the machine itself, and the machine is stopped and started: its disk
        grows to VM's size at a start, and no container of the game is up here."""
        try:
            return self._make_room()
        except Fault as e:
            if NO_SPACE.lower() not in str(e).lower():
                raise
        say("its disk was full and no container could be made: the texture cache was deleted, and the virtual machine was stopped "
            "and started, to grow it")
        self.far("c ssh -- sudo rm -rf /var/lib/docker/volumes/%s/_data/save/TextureCache 1>&2; true" % VOLUME)
        self.far("c stop 1>&2", timeout=CALL_S * 4)
        self._up_profile("stopped", say)
        return self._make_room()

    def _state_or_restart(self, say):
        """state(), at a start. A virtual machine that booted with a full disk has no docker engine, so nothing on it can be
        read and state() is Blind for ever. A start holds the game and removes its container anyway, so the machine is
        stopped here: the start that follows grows its disk to VM's size and starts docker again."""
        try:
            return self.state()
        except NoAnswer:
            raise
        except game_instance.Blind as e:
            if not any(words in str(e) for words in NO_ENGINE):
                raise
        say("docker did not answer on its running virtual machine (a full disk stops docker's start): the machine was "
            "stopped and started")
        self.far("c stop 1>&2", timeout=CALL_S * 4)
        return {"profile": "stopped"}

    def _full_disk(self, told):
        """-> the cause and the repair when the game's disk is full, else None. told: the log says so. Raises NoAnswer."""
        try:
            size, free, cache = (int(x) for x in self.far(
                "d exec %s sh -c %s" % (self.container, shlex.quote(
                    "cd \"${RW:-/rw}\" && df --output=size,avail -k . | tail -n 1 && { du -sk save/TextureCache 2>/dev/null || echo 0; } "
                    "| { read -r k _p; echo \"$k\"; }"))).split())
        except Fault:                       # the container ended under the look: the caller's look at the process tells that
            if not told:
                return None
            numbers = "its log says \"%s\"" % NO_SPACE
        else:
            if not told and free >= FULL_KB:
                return None
            numbers = "%.1f GB free of %.1f GB, its texture cache has %.1f GB" % tuple(x * 1024 / 1e9 for x in (free, size, cache))
        return ("the disk of %s on %s is full: %s. Its log cannot grow, so its load cannot be followed; the game is left running.\n"
                "  REPAIR: python3 src/RimMandrake/Utils/game_instance.py stop --instance %s, then launch it again: a start with "
                "little room deletes the texture cache.\n  Full again after that: this mod list needs a larger --disk in VM of "
                "src/RimMandrake/Utils/nomad_game.py, and a release of %s before the next start, because a disk grows only when "
                "its virtual machine starts" % (self.name, MACHINE, numbers, self.name, self.name))

    # --- the start
    def _change_lock(self):
        """-> the path of the lock that a start or a stop holds (a WSL-side file: the instances folder is a Windows drive)."""
        import hashlib
        d = "/run/user/%d" % os.getuid()    # by its path: a shell without XDG_RUNTIME_DIR must meet the same file
        d = d if os.path.isdir(d) else tempfile.gettempdir()
        key = hashlib.sha256(game_instance.data_dir(self.letter).encode()).hexdigest()[:12]
        return os.path.join(d, "rm-%s-%s.lock" % (self.container, key))

    @contextlib.contextmanager
    def _one_at_a_time(self):
        """One start or stop at a time on this machine."""
        with open(self._change_lock(), "w") as f:
            import fcntl                    # Windows Python has none; it only reads this module
            fcntl.flock(f, fcntl.LOCK_EX)
            yield

    def _changing(self):
        """Does a start or a stop of this game run now? Older copies of this file hold the same lock. Windows Python cannot see
        that lock and says no."""
        if os.name == "nt":
            return False
        import fcntl
        try:
            with open(self._change_lock()) as f:
                fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        except FileNotFoundError:           # no start or stop since this machine booted
            pass
        return False

    def holder(self):
        """-> (the lock's record while a live run or the owner holds the game, else None; what could not be read)."""
        cur, problem = driver_lock._read(game_instance.lock_path(self.letter))
        if problem or cur is None:
            return None, problem
        return (cur if driver_lock._alive(cur)[0] or driver_lock.owner_held(cur) else None), None

    def started_under(self, gen):
        """Does the game that lock generation `gen` started run now, with its keeper? Any other one is started again: a game that
        an earlier holder left, and a game with no keeper, which has no bridge here."""
        ses = self._load(SESSION)
        return (bool(ses) and ses.get("gen") == gen and not ses.get("fetched") and
                _keeper_lives(self._load(LINK)) and bool(self.procs()))

    def version_refusal(self):
        """-> why the Linux files are not the version that Archmagi's install reads, or None. Steam updates the install on
        Archmagi and never these files: a test on an older game would answer for another game."""
        import game_version
        try:
            want = game_version.installed(game_instance.a_game_dir())[0]
            have = game_version.installed(game_instance.game_dir(self.letter))[0]
        except game_version.CouldNotLook as e:
            return "the RimWorld version could not be compared with Archmagi's install: %s" % e
        if want == have:
            return None
        return ("%s's Linux files are RimWorld %s and Archmagi's install is %s.\n  REPAIR: get the new Linux files as %s says "
                "under \"How to get a new version\"" % (self.name, have, want, PAGE))

    def _up_profile(self, have, say=lambda s: None):
        """Start the profile when it is down, and make it, its image and its volume when they are not there."""
        flags = "--activate=false --ssh-config=false --mount none " + VM      # an older, smaller disk grows at its start
        if have == "absent":
            flags += " --arch aarch64 --vm-type vz --root-disk 5"
        # the guard of the last start ends here: its 10 minutes must not run out under the copy
        self.far(self.r_sh + "mkdir -p \"$R\" && echo starting > \"$R/lease\"\n" + ("" if have == "running" else "c start %s 1>&2 || exit 1\n" % flags),
                 timeout=CALL_S * 4 if have == "absent" else CALL_S)
        # below the user's own programs: six busy games leave the Mac's processor 1% to 3% idle. It cost the games no speed.
        self.far("for p in $(lsof -t \"$HOME/.colima/_lima/_disks/colima-%s/datadisk\" 2>/dev/null); do renice 10 $p >/dev/null 2>&1; "
                 "done; true" % self.profile)
        if have == "absent":
            self._seed(say)
        self.far(
            "d image inspect %s >/dev/null 2>&1 || printf '%%s' \"$1\" | d build -q -t %s - 1>&2 || exit 1\n"
            "d volume create %s >/dev/null" % (IMAGE, IMAGE, VOLUME), DOCKERFILE, timeout=CALL_S * 4 if have == "absent" else CALL_S)

    def _seed(self, say):
        """A new game takes its image and its files from a game that runs on Nomad now, inside the Mac. The first start of
        NomadH2 took 17 min for 1,270 MB over the network (2026-12-24). It only reads the other game's volume, and with no
        other game up, or a copy that fails, the network copy after it does the whole work."""
        for g in every():
            if g is self or (g._load(SESSION) or {"fetched": True}).get("fetched"):      # not up now
                continue
            try:
                self.far("o() { docker --context colima-%s \"$@\"; }\n"
                         "o image inspect %s >/dev/null || exit 1\no save %s | d load >/dev/null || exit 1\nd volume create %s >/dev/null\n"
                         "o run --rm -v %s:/rw:ro %s sh -c 'cd \"${RW:-/rw}\" && tar -cf - game' | "
                         "d run --rm -i -v %s:/rw %s sh -c 'cd \"${RW:-/rw}\" && tar -xf -'"
                         % (g.profile, IMAGE, IMAGE, VOLUME, VOLUME, IMAGE, VOLUME, IMAGE), timeout=CALL_S * 4)
                say("the game's files came from %s's on %s" % (g.name, MACHINE))
                return
            except Fault as e:
                say("no files from %s: %s" % (g.name, e))

    def start(self, gen, say=lambda s: None):
        """Copy, start the container under the hold of lock generation `gen`, and start its keeper -> the session."""
        with self._one_at_a_time():
            old = self._load(SESSION)
            if old:
                self._end_keeper()
            s = self._state_or_restart(say)
            learn_lan(self.far("for i in 0 1 2 3 4 5 6 7 8 9; do ipconfig getifaddr en$i 2>/dev/null; done; true"))
            self._up_profile(s["profile"], say)
            self.far("d rm -f %s >/dev/null 2>&1; true" % self.container)
            room = self._room_or_restart(say)
            if room:
                say(room)
            n, size, gone = self.push(say)
            say("copied %d files (%.1f MB) to %s, deleted %d there" % (n, size / 1e6, MACHINE, gone))
            log = game_instance.log_path(self.letter)
            if os.path.exists(log):
                os.replace(log, log + ".prev")
            sid = uuid.uuid4().hex[:12]
            port = game_instance.port(self.letter)
            out = self.far(self.r_sh + "printf '%%s' \"$2\" > \"$R/guard.sh\" && echo \"$1 0\" > \"$R/lease\" || exit 1\n"
                      "nohup sh \"$R/guard.sh\" \"$1\" </dev/null >/dev/null 2>&1 &\n"
                      "d run --rm -v %s:/rw %s sh -c 'rm -f \"${RW:-/rw}/save/Logs/Player.log\"; date +%%s' || exit 1\n"
                      "d run -d --name %s -v %s:/rw -p 127.0.0.1:%d:%d %s sh /rw/start.sh >/dev/null"
                      % (VOLUME, IMAGE, self.container, VOLUME, port, port + 1, IMAGE), sid, self.guard_sh)
            ses = {"session": sid, "gen": gen, "at": time.time(), "far_at": float(out.split()[-1])}
            self._save(SESSION, ses)
            self._drop(LINK)
            self._spawn_keeper(sid)
            return ses

    def _spawn_keeper(self, sid):
        """The keeper lives in its own unit: a run's end kills every process of the run's unit, and the keeper is what stops
        the game after that end."""
        argv = [sys.executable, os.path.abspath(__file__), "keep", sid, "--game", self.name]
        env = dict(os.environ, RM_INSTANCES_ROOT=game_instance.root())
        if not os.environ.get("RM_NOMAD_SSH"):
            keys = ["RM_INSTANCES_ROOT", "PATH", "HOME", "RM_DATA_ROOT", "RM_HOST"]
            unit = ["systemd-run", "--user", "--collect", "--quiet", "--unit", "rm-%s-keeper-%s" % (self.container, sid)]
            r = subprocess.run(unit + ["--setenv=%s=%s" % (k, env[k]) for k in keys if env.get(k)] + argv, capture_output=True,
                               text=True, env=env, timeout=CALL_S)
            if r.returncode == 0:
                return
            sys.stderr.write("nomad_game: no unit for the keeper (%s); it runs beside this process\n" % r.stderr.strip())
        subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)

    def launch(self, gen, wait=False, wait_s=3600, sleep=time.sleep, clock=time.time):
        """-> (exit, text). wait: until the game's log on Archmagi has the bridge's port line."""
        said = []
        t0 = clock()
        ses = self.start(gen, said.append)
        log, port = game_instance.log_path(self.letter), game_instance.port(self.letter)
        while True:
            k = self._load(LINK) or {}
            if k.get("session") == ses["session"] and k.get("link") in ("up", "ended"):     # ended: the wait below says so
                break
            if time.time() - ses["at"] > LINK_S:
                raise NoAnswer("%s was started, and then %s did not answer: %s" % (self.name, MACHINE, k.get("why") or
                                                                                  "its keeper wrote nothing"))
            sleep(0.5)
        text = "started %s on %s, port %d; %s" % (self.name, MACHINE, port, "; ".join(said))
        if not wait:
            return 0, text
        looked = clock()
        while clock() - t0 < wait_s:
            body = game_instance._read(log)
            told = NO_SPACE in body
            if told or clock() - looked > LOOK_S:  # NoAnswer goes up as Blind: could not look, not a failed start
                looked = clock()
                full = self._full_disk(told)
                if full:
                    return 1, "%s; %s" % (text, full)
                if not self.procs():
                    return 1, "%s ended during its load; the last of %s:\n%s" % (self.name, log, body[-1500:])  # cut-ok: the tail of a log that the message names
            if "%s %d" % (game_instance.PORT_LINE, port) in body:
                return 0, "%s; bridge up after %d s" % (text, clock() - t0)
            if "[RimBridge] Failed to start server" in body:
                return 1, "%s; [RimBridge] Failed to start server" % text
            sleep(1)
        return 1, "no port line in %s after %d s; %s is left running" % (log, wait_s, self.name)

    # --- the stop
    def _end_keeper(self):
        """End the keeper of the last start, unless it is this process, so that nobody else writes the log."""
        k = self._load(LINK) or {}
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

    def stop(self, whole=False, session=None):
        """Stop the game, bring back its log, settings and saves -> the line to show. whole: the profile stops too, so the Mac
        has its memory back. session: act only while that start is the newest one (the keeper's call). Raises NoAnswer."""
        with self._one_at_a_time():
            ses = self._load(SESSION)
            if session and (ses or {}).get("session") != session:
                return "a later start has the game"
            said = []
            s = self.state()                     # NoAnswer leaves the keeper alive: it stops the game when Nomad is back
            if ses:
                self._end_keeper()
            if s["container"] == "running":
                self.far("d stop -t 10 %s >/dev/null" % self.container)
                said.append("the game stopped")
            if ses and s["profile"] == "running" and not ses.get("fetched"):
                try:
                    self._finish_log()
                    got, left = self.pull(ses)
                    said.append("%d settings and saves brought back" % len(got))
                    if left:
                        said.append("left as they are on Archmagi: %s" % ", ".join(x[5:] for x in left))
                    self._save(SESSION, dict(ses, fetched=True))
                except Fault as e:          # the memory of the Mac is worth more than a save
                    said.append("NOT BROUGHT BACK: %s" % e)
            if whole:
                if s["profile"] == "running":
                    self.far(self.r_sh + "echo none > \"$R/lease\"; c stop 1>&2")
                    said.append("the container and the profile %s on %s are stopped" % (self.profile, MACHINE))
                self._drop(SESSION)
            self._drop(LINK)
            return "; ".join(said) or "nothing of it ran on %s" % MACHINE

    def give_back(self):
        """What a release does before the lock is free -> the words for its line. Never raises: a lock is always released."""
        if not self._load(SESSION):
            return "nothing was started on %s" % MACHINE
        try:
            return self.stop(whole=True)
        except NoAnswer as e:
            return ("COULD NOT LOOK at the game: %s; its guard there stops the game and gives the memory back after %d minutes "
                    "awake" % (e, GUARD_BEATS * BEAT_S / 60))
        except Exception as e:  # noqa: BLE001
            return "the game was NOT STOPPED: %s: %s; its guard on %s stops it" % (type(e).__name__, e, MACHINE)

    # --- the keeper
    def keep(self, sid):
        """The keeper of start `sid`: ends when that start is no longer the newest, or stops the game when its holder is gone."""
        poll = float(os.environ.get("RM_NOMAD_POLL_S") or POLL_S)
        me = {"platform": "wsl", "pid": os.getpid(), "start": driver_lock._proc_start(os.getpid()),
              "host": driver_lock._local_host(), "boot_id": driver_lock.current_boot_id()}
        link, now, free = _Link(self, sid), None, 0

        def tell(what, why=None):
            nonlocal now
            if what != now:
                now = what
                with contextlib.suppress(OSError):
                    self._save(LINK, {"session": sid, "keeper": me, "link": what, "since": time.time(), "why": why})

        def end(*_a):
            link.close()
            os._exit(0)
        signal.signal(signal.SIGTERM, end)
        tell("starting")
        while True:
            ses = self._load(SESSION)
            if ses is None and os.path.exists(self._path(SESSION)):
                time.sleep(poll)            # a Windows drive under load does not always read; the next look decides
                continue
            if (ses or {}).get("session") != sid:
                break
            if link.p is None:
                link.open()
            why = link.ended()
            if why:
                if "LOG_DROPPED" not in link._said():       # Nomad answers then: the next look opens the connection again
                    tell("down", why)
                if _by_lan(link.p.args):
                    forget_lan()
                link.close()
            else:
                link.beat()
                if link.up():
                    ended = link.game_ended()
                    tell("ended" if ended else "up", ended)
            cur, problem = self.holder()
            free = 0 if problem or (cur and cur.get("generation") == ses.get("gen")) else free + 1
            if free >= 2:                   # two looks: a lock that is renewed is away from its place for a moment
                link.close()
                try:
                    self.stop(whole=True, session=sid)
                    break
                except NoAnswer as e:
                    tell("down", str(e))
                except Fault as e:
                    sys.stderr.write("nomad_game keeper: %s\n" % e)
                    break                   # the guard on Nomad has the rest
                time.sleep(poll * 6)
            time.sleep(poll)
        link.close()


class _Link:
    """The one ssh connection of the keeper: the bridge port here, the log into its file, the sign of life there."""

    def __init__(self, game, sid):
        self.game, self.sid, self.p, self.n, self.last = game, sid, None, 0, 0.0

    def open(self):
        port, log = game_instance.port(self.game.letter), game_instance.log_path(self.game.letter)
        have = os.path.getsize(log) if os.path.exists(log) else 0
        cmd = "sh -c %s nomad %d" % (shlex.quote(self.game.prelude + self.game.carry), have + 1)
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
        said = self._said()
        if self.p is not None and self.p.poll() is None and "LOG_DROPPED" not in said:
            return None
        said = [x for x in said if x != "LINKED"]
        return said[-1] if said else "the connection ended"

    def game_ended(self):
        """-> the far half's word that the container of the game does not run, while Nomad and this connection do, or None."""
        return next((x for x in self._said() if x.startswith("GAME_ENDED")), None)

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


_GAMES = {}


def of(name):
    """-> the Far of a game: its name, its letter or its key."""
    letter = game_names.letter(name, "archmagi")
    if letter not in _GAMES:
        _GAMES[letter] = Far(letter)
    return _GAMES[letter]


def every():
    """-> the Far of each game that runs on Nomad."""
    return [of(n) for n, _k, _m, _l in game_names.HEADLESS if game_names.RUNS_ON.get(n) == MACHINE]


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(prog="nomad_game.py", description="The far half of the games on Nomad. Start and stop a game "
                                 "with game_instance.py launch|stop.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("state", help="the profile, the container and the connection of each game").add_argument("game", nargs="?")
    sub.add_parser("install", help="make a game's folder on Archmagi from NomadH1's").add_argument("game")
    k = sub.add_parser("keep", help="the keeper of one start (a start runs it)")
    k.add_argument("session")
    k.add_argument("--game", default="NomadH1")
    a = ap.parse_args(argv)
    if a.cmd == "keep":
        of(a.game).keep(a.session)
        return 0
    if a.cmd == "install":
        try:
            print(of(a.game).install())
        except (game_instance.InstanceError, game_instance.Refused, Fault) as e:
            print("NOT INSTALLED: %s" % e)
            return 1
        return 0
    rc = 0
    for g in [of(a.game)] if a.game else every():
        try:
            s = g.state()
        except game_instance.Blind as e:    # NoAnswer, or a look while the profile stops
            print("%s: COULD NOT LOOK: %s" % (g.name, e))
            rc = 2
            continue
        words, link = g.link_words(), (g._load(LINK) or {}).get("link") or "none"
        print("%s: profile %s %s, container %s, connection %s" % (g.name, g.profile, s["profile"], s["container"],
                                                                  "none: " + words if words else link))
    return rc


if __name__ == "__main__":
    sys.exit(main())
