#!/usr/bin/env python3
"""selftest_nomad_game.py - the promises of design/specs/2026-12-23-more-test-games/nomad_boundary.md, one test each.

Nomad here is a folder: RM_NOMAD_SSH names a stand-in that runs each command in this machine's sh, with a `colima` and a
`docker` that keep their state in that folder. A file `away` in it makes every call end as ssh ends for a closed laptop. The
keeper, the guard, the copies and the locks are the real code. No live game, lock or laptop is read or written.
"""
import atexit
import contextlib
import io
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

TMP = tempfile.mkdtemp(prefix="st_nomad_")
HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
BOX, INST, STEAM = (os.path.join(TMP, x) for x in ("nomad", "instances", "steam"))
for _k in list(os.environ):
    if _k.startswith(("RM_GAME", "RM_HOST_GUARD", "RIMFLOW_", "RM_NOMAD", "GABP", "RM_CONTROL")) or _k in (
            "RM_DRIVER_PID", "RM_ROLE_UNIT", "RM_ATTEMPT_ID"):
        os.environ.pop(_k)
os.makedirs(os.path.join(TMP, "ledger", "items"))
os.environ.update(
    RM_HOST="archmagi", RM_INSTANCES_ROOT=INST, RM_DATA_ROOT=TMP, RM_STEAMAPPS=STEAM, RM_GAME_A_USERDATA=os.path.join(TMP, "a"),
    RIMFLOW_LEDGER=os.path.join(TMP, "ledger"), RIMFLOW_SEAT="BENCH", RM_CONTROL_DB=os.path.join(TMP, "control.db"),
    RM_DRIVER_PID=str(os.getpid()), RM_NOMAD_SSH="%s %s %s" % (sys.executable, os.path.join(TMP, "ssh.py"), BOX),
    RM_NOMAD_HOME=os.path.join(BOX, "home"), RM_NOMAD_POLL_S="0.2", RM_NOMAD_BEAT_S="0.1", RM_NOMAD_GUARD_S="0.2")
for _p in (UTILS, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

SSH = r'''
import json, os, signal, subprocess, sys, time
box, opts, cmd = sys.argv[1], sys.argv[2:-1], sys.argv[-1]
with open(os.path.join(box, "ssh.log"), "a") as f:
    f.write(json.dumps(opts + [cmd]) + "\n")
away = os.path.join(box, "away")
if os.path.exists(away):
    sys.stderr.write("ssh: connect to host nomad port 22: Operation timed out\n"); sys.exit(255)
if [o for o in opts if o.startswith("HostName=")] and os.path.exists(os.path.join(box, "other_host")):
    sys.stderr.write("Host key verification failed.\n"); sys.exit(255)
env = dict(os.environ, PATH=os.path.join(box, "bin") + ":" + os.environ["PATH"], RW=os.path.join(box, "rw"), BOX=box)
# Measure the trace payload at the SSH boundary, including any bytes the reader discards.
if "/save/JawaBench/tps" in cmd and "tail -c" in cmd:
    result = subprocess.run(["sh", "-c", cmd], env=env, stdout=subprocess.PIPE)
    with open(os.path.join(box, "trace_transfers.log"), "a") as f:
        f.write(json.dumps(result.stdout.decode("utf-8")) + "\n")
    sys.stdout.buffer.write(result.stdout)
    sys.exit(result.returncode)
p = subprocess.Popen(["sh", "-c", cmd], env=env, start_new_session=True)
def end(*_a):
    try: os.killpg(p.pid, signal.SIGKILL)
    except OSError: pass
    os._exit(255)
signal.signal(signal.SIGTERM, end)
while p.poll() is None:
    if "-L" in opts and os.path.exists(away):
        sys.stderr.write("Timeout, server nomad not responding.\n"); end()
    time.sleep(0.02)
sys.exit(p.returncode)
'''
TOOL = "#!" + sys.executable + r'''
import json, os, signal, subprocess, sys, time
me, a, box = os.path.basename(sys.argv[0]), sys.argv[1:], os.environ["BOX"]
with open(os.path.join(box, "calls.log"), "a") as f:
    f.write(json.dumps([me] + a) + "\n")
# each profile has an engine of its own: its state and its volume carry the name's end ("" for rimtest, "2" for rimtest2)
if me == "colima" and a[:1] == ["list"]:
    prof = "rimtest"
elif me == "colima":
    prof = a[a.index("-p") + 1] if "-p" in a else ""
elif me == "docker":
    prof = a[1][len("colima-"):] if a[:1] == ["--context"] and len(a) > 1 and a[1].startswith("colima-") else ""
else:
    prof = ""
if not prof.startswith("rimtest"):
    sys.stderr.write("refused profile %r\n" % (prof,)); sys.exit(1)
end_ = prof[len("rimtest"):]
UP, CONT = os.path.join(box, "up" + end_), os.path.join(box, "container" + end_)
os.environ["RW"] = os.path.join(box, "rw" + end_)
os.makedirs(os.environ["RW"], exist_ok=True)
def pid():
    try:
        p = int(open(CONT).read()); os.kill(p, 0)
        return p if open("/proc/%d/stat" % p).read().split(")")[1].split()[0] != "Z" else 0
    except (OSError, ValueError): return 0
def end():
    if pid(): os.killpg(pid(), signal.SIGKILL); time.sleep(0.05)
def stopping(what):
    lock = os.path.join(os.environ["RM_INSTANCES_ROOT"], "k" if end_ == "2" else "j", "DRIVER_LOCK.json")
    with open(os.path.join(box, "stops.log"), "a") as f:
        f.write(json.dumps([what, os.path.exists(lock)]) + "\n")
if me == "colima":
    if a[0] == "list":
        print('{"name":"default","status":"Running"}')
        for n in ("", "2"):
            n and not os.path.exists(os.path.join(box, "made2")) or print('{"name":"rimtest%s","status":"%s"}' % (n, "Running" if os.path.exists(os.path.join(box, "up" + n)) else "Stopped"))
    elif a[0] == "start":
        open(UP, "w").close(); open(os.path.join(box, "made" + end_), "w").close()
        if os.path.exists(os.path.join(box, "stopped" + end_)) and os.path.exists(os.path.join(box, "full_disk")) and not open(os.path.join(box, "full_disk")).read():
            os.remove(os.path.join(box, "full_disk"))           # the disk grows when its virtual machine starts
        if os.path.exists(os.path.join(box, "stopped" + end_)) and os.path.exists(os.path.join(box, "dead_engine")):
            os.remove(os.path.join(box, "dead_engine"))
    elif a[0] == "ssh":                                          # the machine itself: it works with no room and no docker
        if not os.path.exists(UP): sys.stderr.write("not running\n"); sys.exit(1)
        if "TextureCache" in " ".join(a) and os.path.exists(os.path.join(box, "full_disk")) and open(os.path.join(box, "full_disk")).read():
            os.remove(os.path.join(box, "full_disk"))
    elif a[0] == "stop":
        stopping("profile"); end(); os.path.exists(UP) and os.remove(UP); open(os.path.join(box, "stopped" + end_), "w").close()
    sys.exit(0)
if not os.path.exists(UP): sys.stderr.write("no engine\n"); sys.exit(1)
if os.path.exists(os.path.join(box, "dead_engine")):                        # the machine runs and its docker never started
    sys.stderr.write('error during connect: Get "http://%2Fdocker.sock/v1.56/containers/json": EOF\n'); sys.exit(1)
a = a[2:]
if a[0] == "ps": os.path.exists(CONT) and print("HAS nomadh" + (end_ or "1"))
elif a[0] == "inspect":
    if not os.path.exists(CONT): sys.exit(1)
    p = pid(); oom = os.path.exists(os.path.join(box, "oom")) and not p
    a[2].startswith("{{.State.Running}}") and (print("true" if p else "false", "true" if oom else "false"), sys.exit(0))
    print("IS", "true" if p else "false", p, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
elif a[0] == "rm": end(); os.path.exists(CONT) and os.remove(CONT)
elif a[0] == "stop":
    stopping("container")
    if pid(): os.kill(pid(), signal.SIGTERM); time.sleep(0.3)
    end()
elif a[0] == "exec":
    if not pid(): sys.stderr.write("Error response from daemon: container is not running\n"); sys.exit(1)
    p = subprocess.Popen(a[2:])
    while p.poll() is None:
        if not pid(): p.kill(); sys.exit(137)
        time.sleep(0.02)
    sys.exit(p.returncode)
elif a[0] == "run" and os.path.exists(os.path.join(box, "full_disk")):     # no container can be made on a full disk
    sys.stderr.write("docker: Error response from daemon: failed to set up container networking: write "
                     "/var/lib/docker/containers/x/.tmp-resolv.conf.hash1: no space left on device\n"); sys.exit(125)
elif a[0] == "run" and a[1] == "--rm": os.execvp("sh", a[a.index("sh"):])
elif a[0] == "run":
    os.environ["PORT"] = a[a.index("-p") + 1].split(":")[1]
    p = subprocess.Popen(["sh", os.path.join(box, "game.sh")], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    open(CONT, "w").write(str(p.pid))
sys.exit(0)
'''
# The game: a log that grows, a save and settings written in play, and last words at its end.
GAME = r'''cd "$RW/save"; mkdir -p Logs; trap 'echo "last words" >> Logs/Player.log; exit 0' TERM
[ -f ../game/RimWorld ] && [ -f ../token ] || { echo "no game files" >> Logs/Player.log; exit 1; }
[ -f "$BOX/full_at_load" ] && { cat "$BOX/full_at_load" >> Logs/Player.log; [ -s "$BOX/full_at_load" ] || echo 0 > "$BOX/free_kb"; exec sleep 60; }
echo "GABP server connected to GABS on port $PORT" >> Logs/Player.log
mkdir -p Saves Config TextureCache; echo played > Saves/made_in_play.rws; echo x > TextureCache/big
echo game > Config/ModsConfig.xml; echo "<PrefsData>game</PrefsData>" > Config/Prefs.xml
n=0; while :; do n=$((n+1)); echo "line $n" >> Logs/Player.log; sleep 0.05; done
'''

# The disk of the game's virtual machine: a file `free_kb` in the folder sets its free room, and `cache_kb` its cache size.
DF = r'''#!/bin/sh
printf '1K-blocks Avail\n6100576 %s\n' "$(cat "$BOX/free_kb" 2>/dev/null || echo 5000000)"
'''
DU = r'''#!/bin/sh
for p; do :; done
if [ -f "$BOX/cache_kb" ] && [ -e "$p" ]; then printf '%s\t%s\n' "$(cat "$BOX/cache_kb")" "$p"; else exec /usr/bin/du "$@"; fi
'''


def write(path, text, at=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    if at:
        os.utime(path, (at, at))


write(os.path.join(TMP, "ssh.py"), SSH)
for _t in ("colima", "docker"):
    write(os.path.join(BOX, "bin", _t), TOOL)
    os.chmod(os.path.join(BOX, "bin", _t), 0o755)
write(os.path.join(BOX, "bin", "df"), DF)
os.chmod(os.path.join(BOX, "bin", "df"), 0o755)
write(os.path.join(BOX, "bin", "du"), DU)
os.chmod(os.path.join(BOX, "bin", "du"), 0o755)
write(os.path.join(BOX, "game.sh"), GAME)
VERSION = "1.7.5041 rev1065\n"
write(os.path.join(STEAM, "common", "RimWorld", "Version.txt"), VERSION)

import game_instance as GI       # noqa: E402
import game_lock as GL           # noqa: E402
import game_names as GN          # noqa: E402
import game_wait as GW           # noqa: E402
import nomad_game as N           # noqa: E402
import rimbridge_client as RC    # noqa: E402

FAILS = []
H1 = N.of("NomadH1")
J, K = os.path.join(INST, "j"), os.path.join(INST, "k")
OLD = time.time() - 9000
LIST = "<ModsConfigData><version>%s</version><activeMods><li>one</li></activeMods></ModsConfigData>" % VERSION.strip()


def check(cond, msg, detail=""):
    print(("ok   " if cond else "FAIL ") + msg + ("" if cond else "  %s" % (detail,))[:900])
    if not cond:
        FAILS.append(msg)
    return bool(cond)


def cli(tool, *args):
    p = subprocess.run([sys.executable, os.path.join(UTILS if tool == "game_instance" else HERE, tool + ".py"), *args],
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def until(fn, s=15):
    end = time.time() + s
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.05)
    return bool(fn())


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def away(yes):
    p = os.path.join(BOX, "away")
    if yes:
        write(p, "")
    elif os.path.exists(p):
        os.remove(p)


def mac(n=""):
    """-> (the profile is up, the container's process lives), read in the folder and not through the code under test. n: "2" for
    NomadH2's."""
    try:
        with open("/proc/%s/stat" % read(os.path.join(BOX, "container" + n)).strip()) as f:
            live = f.read().split(")")[1].split()[0] != "Z"
    except (OSError, IndexError):       # no container yet: "/proc//stat" is the machine's own file
        live = False
    return os.path.exists(os.path.join(BOX, "up" + n)), live


def fresh():
    """NomadH1 as it stands before a claim: its folder on Archmagi, nothing running, Nomad awake."""
    away(False)
    GL.release("j", force="the next test")
    k = H1._load(N.LINK) or {}
    if k.get("keeper"):
        try:
            os.kill(k["keeper"]["pid"], signal.SIGKILL)
        except OSError:
            pass
    if os.path.exists(os.path.join(INST, "nomad_answer.json")):
        os.remove(os.path.join(INST, "nomad_answer.json"))
    for f in ("free_kb", "cache_kb", "full_at_load", "full_disk", "dead_engine", "oom", "stopped", "up", "calls.log", "ssh.log", "home/nomadh1/lease", "home/nomadh1/guard.log"):
        if os.path.exists(os.path.join(BOX, f)):
            os.remove(os.path.join(BOX, f))
    if mac()[1]:
        os.killpg(int(read(os.path.join(BOX, "container"))), signal.SIGKILL)
    shutil.rmtree(os.path.join(BOX, "rw"), True)
    os.makedirs(os.path.join(BOX, "rw"))
    shutil.rmtree(J, True)
    for rel, text in (("game/RimWorld", "exe"), ("game/Version.txt", VERSION), ("game/Mods/Mine/a.xml", "one"),
                      ("game/Mods/SouthDrawsFront/About/About.xml", "<x/>"), ("Config/ModsConfig.xml", LIST),
                      ("Config/Prefs.xml", "<PrefsData>\n</PrefsData>"), ("Saves/kept.rws", "one"),
                      ("JawaBench/companion_profile.json", "{}"), ("DefDump/big.txt", "x")):
        write(os.path.join(J, rel), text, OLD)


def claim():
    r = GL.claim("NomadH1", "a selftest", seat="BENCH")
    check(r["ok"], "NomadH1 is claimed", r["line"])


def up():
    claim()
    rc, text = GI.launch("NomadH1", wait=True, wait_s=30)
    check(rc == 0 and "bridge up" in text, "NomadH1 starts", text)
    return text


def t_nomadh1_is_claimed_by_name_and_never_by_any():
    fresh()
    rc, out = cli("game_lock", "query", "nomadh1")
    check(rc == 0 and "NomadH1: FREE" in out, "query takes the name and reads FREE", (rc, out))
    claim()
    check(os.path.isfile(os.path.join(J, "DRIVER_LOCK.json")), "the lock is j/DRIVER_LOCK.json on Archmagi")
    rc, out = cli("game_lock", "query", "archmagi.j")
    check(rc == 75 and "NomadH1: HELD by BENCH" in out, "the key names the same lock", (rc, out))
    r = GL.release("NomadH1")
    check(r["ok"] and GL.query("j")["state"] == "FREE", "it is released", r["line"])
    check((GI.port("j"), GN.elsewhere("NomadH1", "stevedesktop")) == (5183, ("archmagi", "j")), "its port and its machine")
    check("j" not in GI.instances() and "NomadH1" not in {r[0] for k in ("tier", "full") for r in GW.wanted(k)} and
          "archmagi.j" not in GN.keys_on("archmagi") and "j" not in {r["game"] for r in GL.query_all()},
          "no list for `any game` holds it")
    said = str(RC._picture_refusal("rimworld/take_screenshot", 5183))
    check("NomadH1" in said, "a picture call to it is refused by name")
    check("ArchBig" in said and "Steve1" not in said, "and the refusal names the windowed games of Archmagi, not of Guardian", said)


def state_line():
    """-> (the exit of `nomad_game.py state`, whether its line says COULD NOT LOOK)."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            rc = N.main(["state"])
    except GI.Blind as e:
        return "traceback", str(e)
    return rc, "COULD NOT LOOK" in out.getvalue()


def t_a_nomad_that_does_not_answer_reads_could_not_look():
    fresh()
    away(True)
    rc, out = cli("game_lock", "query", "NomadH1")
    check(rc == 2 and "COULD NOT LOOK" in out and "Nomad does not answer" in out and "FREE" not in out and "ail" not in out,
          "a free game on an away Nomad reads COULD NOT LOOK, exit 2", (rc, out))
    r = GL.claim("NomadH1", "a selftest", seat="BENCH")
    check(not r["ok"] and r["code"] == 2 and "COULD NOT LOOK" in r["line"] and not os.path.exists(GI.lock_path("j")),
          "a claim is refused with exit 2 and takes no lock", r)
    r = GW.wait("a selftest", seat="BENCH", only="NomadH1", poll_s=0.1, say=lambda _s: None)
    check(not r["ok"] and r["code"] == 2, "a wait ends at once and does not wait on a closed laptop", r)
    rows = GL.query_headless()
    check([(x["state"], x["code"]) for x in rows if x["game"] == "j"] == [("UNKNOWN", 2)], "query all gives its row as could not look", rows)
    check(state_line() == (2, True), "the state command says could not look too", state_line())
    away(False)
    real, N.Far._state_text = N.Far._state_text, lambda _self: (_ for _ in ()).throw(N.Fault("on Nomad, exit 9: no engine"))
    try:                                # a look while the profile stops: colima still says Running and docker has no engine
        check(state_line() == (2, True), "a look while the profile stops is a line, not a traceback")
    finally:
        N.Far._state_text = real
        away(True)
    os.makedirs(os.path.join(INST, "b"), exist_ok=True)
    os.environ["RIMFLOW_DRIVER_LOCK"] = os.path.join(TMP, "a.lock")
    try:
        rc, out = cli("game_lock", "query", "all")
    finally:
        del os.environ["RIMFLOW_DRIVER_LOCK"]
    check(rc == 0 and "NomadH1: COULD NOT LOOK" in out, "query all keeps the exit of the other games", (rc, out))
    away(False)
    check(GL.query("NomadH1")["state"] == "FREE", "an awake Nomad reads FREE at once")


def t_a_held_game_says_that_nomad_went_away():
    fresh()
    up()
    check("does not answer" not in GL.query("j")["line"], "a held game with its connection says nothing of it")
    check(until(lambda: (H1._load(N.LINK) or {}).get("link") == "up"), "its connection is up", H1._load(N.LINK))
    k = H1._load(N.LINK)
    H1._save(N.LINK, dict(k, since=k["since"] - 3 * 3600))    # it came up hours ago: that is not when Nomad went away
    lost = time.time()
    away(True)
    check(until(lambda: "Nomad does not answer since" in GL.query("j")["line"]), "query adds since when", GL.query("j"))
    q = GL.query("j")
    times = {time.strftime("%H:%M %Z", time.localtime(t)) for t in range(int(lost), int(time.time()) + 1)}
    check(any("does not answer since %s:" % t in q["line"] for t in times),
          "and the time is the one at which the connection was lost", (sorted(times), q["line"]))
    check(q["state"] == "HELD" and q["code"] == 75, "the game stays the run's", q)
    for verb in (("pid", "NomadH1"), ("stop", "--instance", "NomadH1")):
        rc, out = cli("game_instance", *verb)
        check(rc == 2 and "BLIND" in out and "not running" not in out, "%s says BLIND" % verb[0], (rc, out))
    away(False)
    check(until(lambda: "does not answer" not in GL.query("j")["line"]), "the connection comes back by itself", GL.query("j"))


def t_a_game_that_its_run_restarts_is_never_called_away():
    """NomadH3 and NomadH5, 2026-12-31 9:37 AM: each run had stopped its own game to start it with other mods. `query` said
    "Nomad does not answer since 09:21", the time at which the connection of the start before had come UP, and a worker was
    sent to repair three healthy games."""
    fresh()
    up()
    said, going = [], []
    real_stop, real_push = N.Far._finish_log, N.Far.push

    def look(step, real):
        def f(self, *a):
            going.append(step)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                state_rc = N.main(["state", "NomadH1"])
            said.append((step, GL.query("j")["line"], state_rc, out.getvalue(), self.link_words()))
            return real(self, *a)
        return f
    N.Far._finish_log, N.Far.push = look("stop", real_stop), look("start", real_push)
    try:
        GI.stop(name="j")
        check("does not answer" not in GL.query("j")["line"] and H1.link_words() is None, "after the stop nothing is said of a connection",
              GL.query("j")["line"])
        GI.launch("NomadH1", wait=True, wait_s=30)
    finally:
        N.Far._finish_log, N.Far.push = real_stop, real_push
    check(going == ["stop", "start"], "both were looked at while they ran", going)
    for step, line, state_rc, state_out, words in said:
        check("HELD" in line and "does not answer" not in line and "stops or starts it now" in line and words in line,
              "query during a %s says that the run does it" % step, line)
        check(state_rc == 0 and "does not answer" not in state_out and "stops or starts it now" in state_out and words in state_out,
              "state during a %s says that the run does it" % step, (state_rc, state_out))
    check(H1.link_words() is None and "stops or starts" not in GL.query("j")["line"], "a game that is up says nothing", GL.query("j")["line"])


def t_a_held_game_that_ended_says_so():
    fresh()
    up()
    os.killpg(int(read(os.path.join(BOX, "container"))), signal.SIGKILL)
    check(until(lambda: "its game ended" in GL.query("j")["line"]), "query says that the game ended", GL.query("j")["line"])
    q = GL.query("j")
    check("does not answer" not in q["line"] and q["state"] == "HELD" and "game_instance.py launch NomadH1" in q["line"],
          "Nomad is not blamed, the run keeps its game, and the repair stands there", q["line"])
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        N.main(["state", "NomadH1"])
    check("its game ended" in out.getvalue(), "the state command says it too", out.getvalue())
    check("memory" not in q["line"], "a game that ended for another reason is not said to be out of memory", q["line"])
    rc, text = GI.launch("NomadH1", wait=True, wait_s=30)
    check(rc == 0 and "bridge up" in text and mac() == (True, True) and until(lambda: H1.link_words() is None),
          "the run's next launch brings it back", (rc, text, H1.link_words()))
    # NomadH1, 2026-12-31: Linux killed the game three times in 28 minutes, and only the kernel's log in the machine said why
    write(os.path.join(BOX, "oom"), "")
    os.killpg(int(read(os.path.join(BOX, "container"))), signal.SIGKILL)
    check(until(lambda: "no memory left" in GL.query("j")["line"]) and "5 GB" in GL.query("j")["line"],
          "a game that Linux killed for its memory says so, with the size of its machine", GL.query("j")["line"])


def t_a_log_reader_that_ended_alone_is_opened_again():
    fresh()
    up()
    log = GI.log_path("j")
    until(lambda: "line 5\n" in read(log))
    pids = subprocess.run(["pgrep", "-f", "^tail -c .*%s" % os.path.join(BOX, "rw/save/Logs/Player.log")], capture_output=True, text=True).stdout.split()
    check(len(pids) == 1, "one reader of the log runs", pids)
    for p in pids:
        os.kill(int(p), signal.SIGKILL)
    n, said = read(log).count("\n"), set()
    check(until(lambda: said.add(H1.link_words()) or read(log).count("\n") > n + 5), "the log grows again under the same start", read(log)[-200:])
    check(not [x for x in said if x and "does not answer" in x], "and Nomad was never said to be away", said)
    check(until(lambda: H1.link_words() is None) and mac() == (True, True), "and the game was not touched", H1.link_words())
    GI.stop(name="j")
    check(read(log) == read(os.path.join(BOX, "rw/save/Logs/Player.log")) and read(log).endswith("last words\n"),
          "after the stop the reopened log is whole, each line once", read(log)[-200:])


def t_a_start_needs_the_callers_own_hold():
    fresh()
    rc, out = cli("game_instance", "launch", "NomadH1")
    check(rc == 3 and "nobody holds NomadH1" in out and not mac()[0], "a start without a hold is refused", (rc, out))
    other = subprocess.Popen(["sleep", "60"])
    try:
        ident = dict(GL.driver_lock.my_identity(), pid=other.pid, start=GL.driver_lock._proc_start(other.pid))
        GL.driver_lock.acquire(GI.lock_path("j"), "BENCH", "another run", ident)
        rc, out = cli("game_instance", "launch", "NomadH1")
        check(rc == 3 and "another live driver" in out and not mac()[0], "a start under another run's hold is refused", (rc, out))
    finally:
        other.kill()
        other.wait()


def t_a_start_of_another_rimworld_version_is_refused():
    fresh()
    claim()
    for version in ("1.7.5028 rev1000", "1.7.5041 rev1064"):
        write(os.path.join(J, "game", "Version.txt"), version + "\n", OLD)
        rc, out = cli("game_instance", "launch", "NomadH1")
        check(rc == 3 and version in out and VERSION.strip() in out and "NOMAD_TRIAL.md" in out and not mac()[0],
              f"a game at {version} is refused with its repair", (rc, out))


def t_a_start_copies_only_what_changed():
    fresh()
    claim()
    write(os.path.join(J, "DRIVER_LOCK.json.queue", "waiter.json"), "{}")
    write(os.path.join(J, "Player.log"), "old log\n")
    rc, text = GI.launch("NomadH1", wait=True, wait_s=30)
    check(rc == 0 and "bridge up" in text, "NomadH1 starts", text)
    rw = os.path.join(BOX, "rw")
    check(read(os.path.join(rw, "game/Mods/Mine/a.xml")) == "one" and "copied" in text, "the first start copies the game", text)
    have = {os.path.relpath(os.path.join(d, f), rw) for d, _s, fs in os.walk(rw) for f in fs}
    check(not [x for x in have if "DRIVER_LOCK" in x or "DefDump" in x or "bridge_token" in x or "nomad_" in x
               or (os.path.basename(x).startswith("Player") and x != "save/Logs/Player.log")],
          "the lock, the log and Archmagi's own files stay on Archmagi", have)
    tok = GI.read_token("j")
    check(read(os.path.join(rw, "token")) == tok
          and tok not in text + read(os.path.join(BOX, "calls.log")) + read(os.path.join(BOX, "ssh.log")),
          "the password reaches the container in the copy and stands in no command")
    GI.stop(name="j")
    write(os.path.join(J, "game/Mods/Mine/b.xml"), "two")
    os.remove(os.path.join(J, "game/Mods/Mine/a.xml"))
    write(os.path.join(J, "Config/ModsConfig.xml"), LIST, OLD)
    write(os.path.join(J, "game/Mods/SouthDrawsFront/About/About.xml"), "<y/>")     # the same size, a new time
    write(os.path.join(J, "Saves/kept.rws"), "three", OLD)                          # the same time, a new size
    keep = os.stat(os.path.join(rw, "game/RimWorld")).st_ino
    text = GI.launch("j")[1]
    sent = int(text.split("copied ", 1)[1].split(" ", 1)[0])
    check(sent <= 6 and "deleted 1 there" in text, "the next start sends the new and changed files, the lists and no more", text)
    check(read(os.path.join(rw, "game/Mods/SouthDrawsFront/About/About.xml")) == "<y/>"
          and read(os.path.join(rw, "save/Saves/kept.rws")) == "three",
          "a file there whose size or time differs is sent again", text)
    have = {os.path.relpath(os.path.join(d, f), rw) for d, _s, fs in os.walk(rw) for f in fs}
    check(not [x for x in have if os.path.basename(x).startswith("Player") and x != "save/Logs/Player.log"],
          "the log stays on Archmagi on the next start too", have)
    check(not os.path.exists(os.path.join(rw, "game/Mods/Mine/a.xml")) and read(os.path.join(rw, "game/Mods/Mine/b.xml")) == "two"
          and os.stat(os.path.join(rw, "game/RimWorld")).st_ino == keep, "the mod folder there is the one here")


def t_a_trace_of_an_earlier_sitting_is_never_sent():
    """2026-12-31: each start sent every old trace and log copy (2,035 MB for NomadH3), and the game on Nomad deleted them again."""
    fresh()
    claim()
    write(os.path.join(J, "JawaBench/tps/logs/Player_1_old.log"), "an earlier sitting")
    write(os.path.join(J, "JawaBench/tps/tps_1_old_1.jsonl"), "an earlier sitting")
    there = os.path.join(BOX, "rw/save/JawaBench/tps")
    write(os.path.join(there, "tps_1_there_1.jsonl"), "a sitting that was not brought back")
    rc, text = GI.launch("NomadH1", wait=True, wait_s=30)
    check(rc == 0 and read(os.path.join(BOX, "rw/save/JawaBench/companion_profile.json"))
          == read(os.path.join(J, "JawaBench/companion_profile.json")) != "", "the rest of the folder is sent", text)
    check(not os.path.exists(os.path.join(there, "logs/Player_1_old.log")) and not os.path.exists(os.path.join(there, "tps_1_old_1.jsonl")),
          "no trace and no log copy is sent", os.listdir(there))
    check(os.path.exists(os.path.join(there, "tps_1_there_1.jsonl")), "none is deleted there: the game has its own rule for them")
    write(os.path.join(there, "logs/Player_2_new.log"), "this sitting")
    GI.stop(name="j")
    check(read(os.path.join(J, "JawaBench/tps/logs/Player_2_new.log")) == "this sitting"
          and read(os.path.join(J, "JawaBench/tps/logs/Player_1_old.log")) == "an earlier sitting",
          "a stop brings this sitting's back, and the old ones stay on Archmagi")


def t_a_full_disk_ends_the_launch_wait_with_its_cause():
    check(N.LOOK_S <= 10, "a waiting launch looks at the disk every 10 s", N.LOOK_S)
    old_look = N.LOOK_S
    try:
        # the log tells it (df stays non-full and LOOK_S > wait_s so only the log scan can end the wait);
        # and a log that could not take even that line (only the periodic df poll can end the wait)
        for what, line, look_s, free_text in (
                ("the log says it", "WARN Texture cache write failed: No space left on device\n", 60.0, "5.1 GB free of 6.2 GB"),
                ("the log says nothing", "", 1.0, "0.0 GB free of 6.2 GB")):
            N.LOOK_S = look_s
            fresh()
            claim()
            write(os.path.join(BOX, "rw/save/TextureCache/v47/a.zip"), "made by an earlier load")
            write(os.path.join(BOX, "cache_kb"), "3222656")
            write(os.path.join(BOX, "full_at_load"), line)
            at = time.time()
            rc, text = GI.launch("NomadH1", wait=True, wait_s=25)
            check(rc == 1 and time.time() - at < 20 and "no port line" not in text, "the wait ends early: " + what, (time.time() - at, text))
            check("the disk of NomadH1 on Nomad is full" in text and free_text in text
                  and "its texture cache has 3.3 GB" in text and "REPAIR:" in text and "stop --instance NomadH1" in text,
                  "the cause, cache size and repair stand in it: " + what, text)
    finally:
        N.LOOK_S = old_look


def t_a_start_with_little_room_deletes_the_texture_cache():
    check(4_000_000 <= N.CACHE_ROOM_KB <= (4 << 20), "the texture-cache room threshold is 4 GB", N.CACHE_ROOM_KB)
    cache = os.path.join(BOX, "rw/save/TextureCache/v47/a.zip")
    save, game = os.path.join(BOX, "rw/save/Saves/kept.rws"), os.path.join(BOX, "rw/game/RimWorld")
    for free, stays in ((N.CACHE_ROOM_KB, True), (N.CACHE_ROOM_KB - 1, False)):
        fresh()
        claim()
        write(cache, "made by an earlier load")
        write(save, "one", OLD)
        write(game, "exe", OLD)
        write(os.path.join(BOX, "free_kb"), str(free))
        # keep both files open across launch so a deleted-and-recreated file cannot reuse the old inode
        with open(save, "rb") as sf, open(game, "rb") as gf:
            save_ino, game_ino = os.fstat(sf.fileno()).st_ino, os.fstat(gf.fileno()).st_ino
            rc, text = GI.launch("NomadH1", wait=True, wait_s=30)
        check(rc == 0 and os.path.exists(cache) == stays and ("texture cache was deleted" in text) != stays,
              "%d KB free: the cache %s" % (free, "stays" if stays else "goes, and the line says so"), text)
        check(read(save) == "one" and os.stat(save).st_ino == save_ino and os.stat(game).st_ino == game_ino,
              "the saves and the game stay untouched on Nomad", (os.stat(save).st_ino, save_ino, os.stat(game).st_ino, game_ino))


def t_a_start_on_a_full_disk_restarts_the_machine_and_goes_on():
    """NomadH3, 2026-12-28: its running machine had the old 6 GB disk, full to the last byte; the step that makes room runs
    in a container, no container could be made, and the game never started again."""
    fresh()
    claim()
    write(os.path.join(BOX, "up"), "")                  # the machine runs, so a start alone would not start it again
    write(os.path.join(BOX, "full_disk"), "")
    rc, text = GI.launch("NomadH1", wait=True, wait_s=30)
    check(rc == 0 and "disk was full" in text, "the start goes on after a restart of the machine, and says so", (rc, text))
    calls = [json.loads(x) for x in read(os.path.join(BOX, "calls.log")).splitlines()]
    stop_i = next((i for i, c in enumerate(calls) if c[:2] == ["colima", "stop"]), -1)
    start_i = next((i for i, c in enumerate(calls) if c[:2] == ["colima", "start"]), -1)
    check(not os.path.exists(os.path.join(BOX, "full_disk")) and os.path.exists(os.path.join(BOX, "stopped")) and 0 <= stop_i < start_i,
          "the machine was stopped and started", (stop_i, start_i, calls))


def t_a_start_never_fills_the_disk():
    """NomadH1, 2027-01-01: its 12 GB were full at the third start. It held the mods that walk_port.py had set aside (1.2 GB and
    growing), 4.9 GB of old test saves, and each new mod set beside the one it replaced, because the old files went last."""
    aside = ("game/_WalkPortAside/20270101T230533Z/Old/a.xml", "_WalkPortAside/20270101T230533Z/Prefs.xml")
    fresh()
    claim()
    rw = os.path.join(BOX, "rw")
    for rel in aside:
        write(os.path.join(J, rel), "set aside")
    for rel in ("game/_WalkPortAside/x/Old/a.xml", "save/_WalkPortAside/x/Prefs.xml"):
        write(os.path.join(rw, rel), "sent by an earlier start")
    rc, text = GI.launch("NomadH1", wait=True, wait_s=30)
    sent = [os.path.join(d, f) for d, _s, fs in os.walk(rw) for f in fs if "_WalkPortAside" in d]
    check(rc == 0 and not sent, "what a port set aside is never sent, and what was sent goes", (text, sent))
    check(all(os.path.exists(os.path.join(J, rel)) for rel in aside), "it stays on Archmagi")
    GI.stop(name="j")

    # the old files go before the new ones come: the far side's own order, read at the moment the copy ends
    fresh()
    claim()
    write(os.path.join(rw, "game/Mods/Gone/big.dds"), "the mod set of the last run")
    real, seen = N.Far.local_files, {}
    def cut(self):                      # a copy that breaks off at its first new file
        out = real(self)
        out["game/Mods/New/gone_before_read.dds"] = (5, 5, os.path.join(J, "no such file"))
        return out
    N.Far.local_files = cut
    try:
        GI.launch("NomadH1", wait=True, wait_s=30)
    except Exception as e:
        seen["fault"] = e
    finally:
        N.Far.local_files = real
    check("fault" in seen and until(lambda: not os.path.exists(os.path.join(rw, "game/Mods/Gone/big.dds"))),
          "the old files are deleted before the new ones are sent", seen)

    old_room = N.FILES_B
    try:
        fresh()
        claim()
        for i, name in enumerate(("oldest", "older", "newest")):
            write(os.path.join(J, "Saves/%s.rws" % name), "s" * 1000, OLD + 10 * (i + 1))
        os.remove(os.path.join(J, "Saves/kept.rws"))
        write(os.path.join(rw, "save/Saves/oldest.rws"), "s" * 1000, OLD + 10)
        N.FILES_B = sum(v[0] for v in N.of("NomadH1").local_files().values()) - 1500
        rc, text = GI.launch("NomadH1", wait=True, wait_s=30)
        there = sorted(f for f in os.listdir(os.path.join(rw, "save/Saves")) if f != "made_in_play.rws")
        check(rc == 0 and there == ["newest.rws"], "the oldest saves stay on Archmagi when the disk has no room for all", (text, there))
        check("2 old saves" in text and "touch" in text, "the line says so, and how to send one", text)
        GI.stop(name="j")
        check({"oldest.rws", "older.rws", "newest.rws"} <= set(os.listdir(os.path.join(J, "Saves"))),
              "no save is deleted on Archmagi", os.listdir(os.path.join(J, "Saves")))
        write(os.path.join(J, "Config/ModsConfig.xml"), LIST, OLD)
        touched = time.time() + 10
        os.utime(os.path.join(J, "Saves/oldest.rws"), (touched, touched))
        rc, text = GI.launch("NomadH1", wait=True, wait_s=30)
        there = sorted(f for f in os.listdir(os.path.join(rw, "save/Saves")) if f != "made_in_play.rws")
        check(rc == 0 and there == ["oldest.rws"], "touching an old save sends it on the next start", (text, there))
    finally:
        N.FILES_B = old_room
    check(N.FILES_B + N.CACHE_ROOM_KB * 1024 <= 12e9, "files and the texture cache fit on the disk", N.FILES_B)


def t_a_full_disk_of_full_size_is_freed_from_outside_docker():
    """NomadH1, 2027-01-01: its disk had VM's size already, so a restart grew nothing and no container could ever be made."""
    fresh()
    claim()
    write(os.path.join(BOX, "up"), "")
    write(os.path.join(BOX, "full_disk"), "stays after a restart")
    rc, text = GI.launch("NomadH1", wait=True, wait_s=30)
    check(rc == 0 and "disk was full" in text, "the start goes on", (rc, text))
    calls = [json.loads(x) for x in read(os.path.join(BOX, "calls.log")).splitlines()]
    sh = [c for c in calls if c[:2] == ["colima", "ssh"]]
    check(sh and all("TextureCache" in " ".join(c) and "Saves" not in " ".join(c) for c in sh), "only the texture cache goes", sh)
    ssh_i = next((i for i, c in enumerate(calls) if c[:2] == ["colima", "ssh"]), -1)
    stop_i = next((i for i, c in enumerate(calls) if c[:2] == ["colima", "stop"]), -1)
    start_i = next((i for i, c in enumerate(calls) if c[:2] == ["colima", "start"]), -1)
    check(0 <= ssh_i < stop_i < start_i, "the texture cache is cleared before the machine restarts", (ssh_i, stop_i, start_i))


def t_a_start_on_a_machine_with_no_docker_restarts_it_and_goes_on():
    """NomadH2, 2026-12-28: its virtual machine booted with a full disk, so docker never started; a start reads the state
    through docker first, and so it never reached the step that restarts a full machine."""
    fresh()
    claim()
    write(os.path.join(BOX, "up"), "")
    write(os.path.join(BOX, "dead_engine"), "")
    rc, text = GI.launch("NomadH1", wait=True, wait_s=30)
    check(rc == 0 and "docker did not answer" in text, "the start restarts the machine, goes on, and says so", (rc, text))
    check(not os.path.exists(os.path.join(BOX, "dead_engine")), "the machine was stopped and started")


def t_the_log_is_a_file_on_archmagi():
    fresh()
    up()
    log = GI.log_path("j")
    check(until(lambda: "line 5\n" in read(log)), "the log grows on Archmagi", read(log))
    away(True)
    until(H1.link_words)
    away(False)
    until(lambda: not H1.link_words())
    check("already running" in GI.launch("NomadH1")[1], "a second start under the same hold starts nothing")
    n = read(log).count("\n")
    check(until(lambda: read(log).count("\n") > n + 5), "it goes on after a lost connection", read(log)[-200:])
    GI.stop(name="j")
    check(read(log) == read(os.path.join(BOX, "rw/save/Logs/Player.log")) and read(log).endswith("last words\n"),
          "after the stop it is whole, each line once", read(log)[-200:])


def t_a_stop_brings_back_what_the_game_wrote():
    fresh()
    up()
    until(lambda: read(os.path.join(BOX, "rw/save/Config/ModsConfig.xml")) == "game\n")
    time.sleep(1.1)
    write(os.path.join(J, "Config/ModsConfig.xml"), "Archmagi's new list")
    write(os.path.join(BOX, "rw/save/Config/ModsConfig.xml"), "game later\n", time.time() + 5)
    text = GI.stop(name="j")[1]
    check(read(os.path.join(J, "Saves/made_in_play.rws")) == "played\n" and read(os.path.join(J, "Config/Prefs.xml")) == "<PrefsData>game</PrefsData>\n",
          "the save and the setting of the game are here", text)
    check(read(os.path.join(J, "Config/ModsConfig.xml")) == "Archmagi's new list" and "Config/ModsConfig.xml" in text,
          "a file that Archmagi changed after the start stays, by name", text)
    check(not os.path.exists(os.path.join(J, "TextureCache")) and read(os.path.join(J, "Saves/kept.rws")) == "one",
          "the game's own cache stays there, and an old save stays as it was")


def t_no_hold_no_game_on_the_mac():
    fresh()
    up()
    check(mac() == (True, True), "the profile and the game run while it is held", mac())
    stops = os.path.join(BOX, "stops.log")
    write(stops, "")
    rc, out = cli("game_lock", "release", "NomadH1")
    check(rc == 0 and "RELEASED" in out and mac() == (False, False), "a release stops both", (rc, out, mac()))
    seen = [json.loads(x) for x in read(stops).splitlines()]
    check(seen == [["container", True], ["profile", True]], "and both stop before the lock is free", seen)
    fresh()
    held = os.path.join(TMP, "held")
    p = subprocess.Popen([sys.executable, os.path.join(HERE, "game_lock.py"), "run", "NomadH1", "--for", "a run that dies",
                          "--despite-old-companion", "a selftest", "--", "sh", "-c", "%s %s launch NomadH1 --wait && touch %s; "
                          "sleep 60" % (sys.executable, os.path.join(UTILS, "game_instance.py"), held)],
                         start_new_session=True, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         env={k: v for k, v in os.environ.items() if k != "RM_DRIVER_PID"})
    check(until(lambda: os.path.exists(held), 40) and mac() == (True, True), "a run holds and starts it", mac())
    os.killpg(p.pid, signal.SIGKILL)
    p.wait()
    check(until(lambda: mac() == (False, False) and H1._load(N.SESSION) is None)
          and not os.path.exists(os.path.join(BOX, "home/nomadh1/guard.log")),
          "a holder that is killed leaves nothing running (stopped by the keeper, not the guard)",
          (mac(), H1._load(N.SESSION), read(os.path.join(BOX, "home/nomadh1/guard.log"))))
    fresh()
    up()
    away(True)
    r = GL.release("NomadH1")
    check(r["ok"] and "COULD NOT LOOK" in r["line"] and "guard" in r["line"] and not os.path.exists(GI.lock_path("j")),
          "an away Nomad does not hold the lock", r["line"])
    away(False)
    check(until(lambda: mac() == (False, False) and H1._load(N.SESSION) is None)
          and not os.path.exists(os.path.join(BOX, "home/nomadh1/guard.log")),
          "and the game ends when Nomad is back (stopped by the keeper, not the guard)",
          (mac(), H1._load(N.SESSION), read(os.path.join(BOX, "home/nomadh1/guard.log"))))


def rimtest_calls(profiles=("rimtest",)):
    ctx, profs = {"colima-" + p for p in profiles}, set(profiles)
    calls = [json.loads(x) for x in read(os.path.join(BOX, "calls.log")).splitlines()]
    bad = [c for c in calls if not ((c[:2] == ["docker", "--context"] and len(c) > 2 and c[2] in ctx)
                                    or c == ["colima", "list", "--json"]
                                    or (c[0] == "colima" and len(c) > 3 and c[2] == "-p" and c[3] in profs))]
    return calls, bad


def tree_snap(root):
    snap = {}
    for d, _s, fs in os.walk(root):
        for f in fs:
            p = os.path.join(d, f)
            st = os.stat(p)
            snap[os.path.relpath(p, root)] = (st.st_ino, st.st_size, int(st.st_mtime), read(p))
    return snap


def t_the_guard_stops_the_game_when_archmagi_is_gone():
    fresh()
    up()
    ses = H1._load(N.SESSION)
    before = len(read(os.path.join(BOX, "calls.log")).splitlines())
    os.kill(H1._load(N.LINK)["keeper"]["pid"], signal.SIGKILL)
    check(until(lambda: "its keeper on Archmagi ended" in GL.query("j")["line"], 3) and "does not answer" not in GL.query("j")["line"],
          "a dead keeper is named as the cause, and Nomad is not", GL.query("j")["line"])
    check(until(lambda: mac() == (False, False), 20), "no sign of life: the guard stops both", mac())
    check(until(lambda: ses["session"] in read(os.path.join(BOX, "home/nomadh1/guard.log"))), "it writes what it did")
    calls, bad = rimtest_calls()
    guard_calls = calls[before:]
    check(not bad and ["colima", "stop", "-p", "rimtest"] in guard_calls
          and any(c[:4] == ["docker", "--context", "colima-rimtest", "stop"] for c in guard_calls),
          "the guard's commands name rimtest too", (bad, guard_calls))
    # a later start: the old guard sees another session in the lease and ends, and the game goes on
    write(os.path.join(BOX, "up"), "")
    write(os.path.join(BOX, "home/nomadh1/lease"), "later 1\n")
    p = subprocess.run([sys.executable, os.path.join(TMP, "ssh.py"), BOX, "sh %s/home/nomadh1/guard.sh %s" % (BOX, ses["session"])],
                       timeout=30)
    check(p.returncode == 0 and mac()[0], "the guard of an earlier start leaves a later one alone", mac())


def t_only_the_profile_rimtest_is_touched():
    fresh()
    up()
    GL.release("NomadH1")
    calls, bad = rimtest_calls()
    check(len(calls) > 8 and not bad, "every command names rimtest", bad)
    first = next(c for c in calls if c[:2] == ["colima", "start"])
    check({"--activate=false", "--ssh-config=false"} <= set(first), "the start leaves the user's docker and ssh settings alone",
          first)


def second():
    """NomadH2 as `nomad_game.py install` makes it, not running."""
    GL.release("k", force="the next test")
    shutil.rmtree(K, True)
    shutil.rmtree(os.path.join(BOX, "rw2"), True)
    if os.path.exists(os.path.join(BOX, "made2")):
        os.remove(os.path.join(BOX, "made2"))
    rc = N.main(["install", "NomadH2"])
    check(rc == 0, "NomadH2 is installed")


def t_each_game_on_nomad_has_a_machine_a_port_and_a_keeper_of_its_own():
    games = N.every()
    for what in ("letter", "container", "profile", "prelude", "r_sh", "guard_sh", "carry"):
        check(len({getattr(g, what) for g in games}) == len(games) > 1, "no two games share the %s" % what)
    check(len({GI.port(g.letter) for g in games}) == len(games), "no two games share the port")
    check((H1.container, H1.profile, GI.port("j")) == ("nomadh1", "rimtest", 5183), "NomadH1 keeps its names: older tools run it too")
    fresh()
    for i in range(12):
        write(os.path.join(J, "game/Data/f%d.dat" % i), "d%d" % i, OLD)
    second()
    up()
    rw1_game = tree_snap(os.path.join(BOX, "rw", "game"))
    rw1_top = sorted(os.listdir(os.path.join(BOX, "rw")))
    before_h2 = len(read(os.path.join(BOX, "calls.log")).splitlines())
    r = GL.claim("NomadH2", "a selftest", seat="BENCH")
    rc, text = GI.launch("NomadH2", wait=True, wait_s=30)
    check(r["ok"] and rc == 0 and "port 5184" in text and "bridge up" in text, "NomadH2 starts beside NomadH1", (r["line"], text))
    check(mac() == mac("2") == (True, True), "both run", (mac(), mac("2")))
    sent = int(text.split("copied ", 1)[1].split(" ", 1)[0])
    check("the game's files came from NomadH1's on Nomad" in text and sent < 10
          and os.path.exists(os.path.join(BOX, "rw2", "game", "Data", "f11.dat"))
          and not os.path.exists(os.path.join(BOX, "rw2", "game", "Mods", "Mine")),
          "its first start takes the files that are on Nomad, and not the other run's mods", text)
    check(tree_snap(os.path.join(BOX, "rw", "game")) == rw1_game
          and sorted(os.listdir(os.path.join(BOX, "rw"))) == rw1_top
          and read(os.path.join(BOX, "rw", "game", "Mods", "Mine", "a.xml")) == "one",
          "seeding NomadH2 changes nothing in NomadH1's volume")
    calls, bad = rimtest_calls(("rimtest", "rimtest2"))
    h2_calls = calls[before_h2:]
    h2_start = next((c for c in h2_calls if c[:4] == ["colima", "start", "-p", "rimtest2"]), [])
    h1_reads = [c for c in h2_calls if c[:3] == ["docker", "--context", "colima-rimtest"]]
    check(not bad and {"--activate=false", "--ssh-config=false"} <= set(h2_start)
          and any(c[3:5] == ["run", "--rm"] and "rw:/rw:ro" in c for c in h1_reads)
          and all(c[3:5] == ["image", "inspect"] or c[3:4] == ["save"]
                  or (c[3:5] == ["run", "--rm"] and "rw:/rw:ro" in c) for c in h1_reads),
          "NomadH2 only touches rimtest2 and reads rimtest read-only", (bad, h2_start, h1_reads))
    GL.release("NomadH1")
    check(mac() == (False, False) and mac("2") == (True, True), "the release of one leaves the other", (mac(), mac("2")))
    up()
    check(mac() == mac("2") == (True, True), "NomadH1 is back up before NomadH2's keeper dies", (mac(), mac("2")))
    ses2 = N.of("k")._load(N.SESSION)
    os.kill(N.of("k")._load(N.LINK)["keeper"]["pid"], signal.SIGKILL)
    check(until(lambda: mac("2") == (False, False) and ses2["session"] in read(os.path.join(BOX, "home/nomadh2/guard.log")), 20)
          and mac() == (True, True), "the guard of one leaves the other", (mac(), mac("2")))
    GL.release("NomadH2")
    GL.release("NomadH1")
    check(not rimtest_calls(("rimtest", "rimtest2"))[1], "every command across both games names only rimtest or rimtest2")


def t_the_home_network_is_used_only_while_it_reaches_nomad():
    fresh()
    door = socket.socket()
    door.bind(("127.0.0.1", 0))
    door.listen(64)
    port = door.getsockname()[1]
    rec = os.path.join(INST, N.LAN)
    N.forget_lan()
    ipconfig = os.path.join(BOX, "bin", "ipconfig")
    write(ipconfig, "#!/bin/sh\n[ \"$1\" = getifaddr ] && [ \"$2\" = en0 ] && echo 127.0.0.1\n")
    os.chmod(ipconfig, 0o755)
    real_conn = N.socket.create_connection
    N.socket.create_connection = (
        lambda addr, *a, **kw: real_conn(("127.0.0.1", port) if addr == ("127.0.0.1", 22) else addr, *a, **kw))
    try:
        up()
        ssh_calls = [json.loads(x) for x in read(os.path.join(BOX, "ssh.log")).splitlines()]
        check(os.path.exists(rec) and json.loads(read(rec)) == {"ip": "127.0.0.1", "port": 22},
              "a start asks Nomad for its address on the home network and records it", read(rec))
        check(any("HostName=127.0.0.1" in c for c in ssh_calls),
              "the start uses the address it learned for later calls", ssh_calls[-3:])
    finally:
        N.socket.create_connection = real_conn
        if os.path.exists(ipconfig):
            os.remove(ipconfig)
        GL.release("NomadH1")
    write(rec, json.dumps({"ip": "127.0.0.1", "port": port}))
    saved = {k: os.environ.pop(k) for k in ("RM_NOMAD_SSH", "RIMFLOW_LEDGER") if k in os.environ}
    try:
        real_argv = N._ssh()
    finally:
        os.environ.update(saved)
    joined = " ".join(real_argv).lower()
    check(real_argv[0] == "ssh" and real_argv[-1] == N.SSH_HOST
          and "HostName=127.0.0.1" in real_argv and "BatchMode=yes" in real_argv
          and "stricthostkeychecking=no" not in joined
          and "stricthostkeychecking=accept-new" not in joined
          and "userknownhostsfile=/dev/null" not in joined
          # the key's name is the HostKeyAlias of `Host nomad` in the ssh config: nothing in the call may replace it
          and "hostkeyalias" not in joined and "-F" not in real_argv,
          "the real ssh call over the home network keeps host-key verification", real_argv)
    last = lambda: json.loads(read(os.path.join(BOX, "ssh.log")).splitlines()[-1])
    check(H1.answers()[0] and "HostName=127.0.0.1" in last(), "an address that takes a connection is used", last())
    write(os.path.join(BOX, "other_host"), "")
    check(H1.answers()[0] and "HostName=127.0.0.1" not in last() and not os.path.exists(rec),
          "another machine at that address: the usual way answers, and the address is forgotten", last())
    os.remove(os.path.join(BOX, "other_host"))
    write(rec, json.dumps({"ip": "127.0.0.1", "port": port}))
    door.close()
    check(H1.answers()[0] and "HostName=127.0.0.1" not in last(), "an address that takes no connection is not used", last())
    N.learn_lan("")
    check(not os.path.exists(rec), "a Nomad with no address here leaves none")


def t_an_installed_game_has_the_files_and_no_runs_work():
    fresh()
    write(os.path.join(J, "game", "Mods", "2009463077", "About", "About.xml"), "<harmony/>", OLD)
    second()
    have = {os.path.relpath(os.path.join(d, f), K) for d, _s, fs in os.walk(K) for f in fs}
    check({"game/RimWorld", "game/Mods/2009463077/About/About.xml", "game/Mods/SouthDrawsFront/About/About.xml",
           "Config/ModsConfig.xml", "Config/Prefs.xml", "bridge_token.txt", "JawaBench/companion_profile.json"} <= have,
          "the game, the Workshop mods, a mod list and a password", have)
    check(not [x for x in have if "Mine" in x or "kept.rws" in x or "LOCK" in x] and GI.read_token("k") != GI.read_token("j"),
          "no mod or save of a run, and a password of its own", have)
    write(os.path.join(K, "game", "Mods", "Mine", "a.xml"), "a run's")
    write(os.path.join(J, "game", "RimWorld"), "newer exe")
    check(N.main(["install", "NomadH2"]) == 0 and read(os.path.join(K, "game", "RimWorld")) == "newer exe"
          and read(os.path.join(K, "game", "Mods", "Mine", "a.xml")) == "a run's", "again: the new files, and the deployed mods stay")
    GL.claim("NomadH2", "a selftest", seat="BENCH")
    check(N.main(["install", "NomadH2"]) == 1 and N.main(["install", "NomadH1"]) == 1, "a held game and NomadH1 are refused")
    GL.release("NomadH2")


def t_any_headless_takes_the_first_free_one():
    fresh()
    GL.release("k", force="the next test")
    shutil.rmtree(K, True)
    write(os.path.join(K, "game", "RimWorld"), "exe", OLD)
    check({r[0] for r in GW.wanted("headless")} == {"NomadH1"}, "an incomplete headless install is not offered",
          GW.wanted("headless"))
    me = GL.driver_lock.my_identity()
    other = subprocess.Popen(["sleep", "60"])
    try:
        GL.driver_lock.acquire(GI.lock_path("j"), "BENCH", "another run",
                               dict(me, pid=other.pid, start=GL.driver_lock._proc_start(other.pid)))
        why = ("--despite-old-companion", "a selftest")
        rc, out = cli("game_lock", "claim", "--any", "--list", "headless", "--for", "bars, no picture", *why)
        check(rc == 75 and "NomadH2: CLAIMED" not in out and not os.path.exists(GI.lock_path("k")),
              "claim --any --list headless skips an incomplete install", (rc, out))
        w = subprocess.Popen([sys.executable, os.path.join(HERE, "game_lock.py"), "wait", "--any", "--list", "headless",
                              "--for", "bars, no picture", "--poll", "0.1", *why],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            check(until(lambda: os.path.isdir(GI.lock_path("j") + ".queue"), 5) and w.poll() is None
                  and not os.path.exists(GI.lock_path("k")),
                  "wait --any --list headless skips an incomplete install")
        finally:
            w.terminate()
            w_out, w_err = w.communicate(timeout=10)
        check(w.returncode != 0 and "NomadH2: CLAIMED" not in w_out + w_err,
              "wait --any --list headless did not claim the incomplete install", (w.returncode, w_out, w_err))
        second()
        check({r[0] for r in GW.wanted("headless")} == {"NomadH1", "NomadH2"}, "the installed headless games of this machine",
              GW.wanted("headless"))
        rc, out = cli("game_lock", "wait", "--any", "--list", "headless", "--for", "bars, no picture", *why)
        check(rc == 0 and "NomadH2: CLAIMED" in out, "a wait for any headless game takes the free one at once", (rc, out))
        GL.release("NomadH2")
        rc, out = cli("game_lock", "claim", "--any", "--list", "headless", "--for", "bars, no picture", *why)
        check(rc == 0 and "NomadH2: CLAIMED" in out, "and a claim too", (rc, out))
    finally:
        other.kill()
        other.wait()
        GL.release("NomadH2")


def t_a_scene_run_reads_its_trace_from_nomad():
    fresh()
    up()
    import scene_core
    import scene_world
    far = os.path.join(BOX, "rw/save/JawaBench/tps")
    row = '{"kind":"scene","run":"r1","seq":%d,"rec":"%s"}\n'
    write(os.path.join(far, "tps_1_w1_1.jsonl"), row % (1, "start") + row % (2, "tick"))
    write(os.path.join(far, "tps_1_other_1.jsonl"), row % (9, "close"))
    W = scene_world.RealWorld()
    W.letter = "j"                      # what connect() leaves
    take = lambda: [r["seq"] for r in W.read_trace("/rw/save/JawaBench/tps", "w1", "r1")]      # noqa: E731
    got = take()
    check(got == [1, 2], "the rows of the run are read, and no other session's", got)
    transfers = os.path.join(BOX, "trace_transfers.log")
    write(transfers, "")
    with open(os.path.join(far, "tps_1_w1_1.jsonl"), "a", encoding="utf-8") as f:
        f.write(row % (3, "tick"))
    write(os.path.join(far, "tps_1_w1_2.jsonl"), row % (4, "close"))
    got = take()
    check(got == [1, 2, 3, 4], "a trace that grew, and its next file, are read by the next look", got)
    chunks = [json.loads(line) for line in read(transfers).splitlines()]
    check(sorted(chunks) == sorted([row % (3, "tick"), row % (4, "close")]),
          "the next look transfers only the new trace bytes", chunks)
    write(os.path.join(far, "tps_1_w1_1.jsonl"), row % (5, "start"))
    got = take()
    check(got == [4, 5], "a file that became shorter is read again from its start", got)
    write(os.path.join(far, "tps_1_w1_2.jsonl"), "")
    got = take()
    check(got == [5], "a file truncated to empty drops its old rows", got)
    check(not os.path.exists(os.path.join(J, "JawaBench/tps")), "the instance folder gets no copy before the stop")
    away(True)
    try:
        got = take()
    except scene_core.Fault as e:
        got = str(e)
    check("COULD_NOT_LOOK" in str(got) and "Nomad" in str(got), "a Nomad that does not answer is COULD_NOT_LOOK, never no rows", got)
    away(False)


def main():
    for f in (t_a_scene_run_reads_its_trace_from_nomad,
              t_nomadh1_is_claimed_by_name_and_never_by_any,
              t_a_nomad_that_does_not_answer_reads_could_not_look,
              t_a_held_game_says_that_nomad_went_away,
              t_a_game_that_its_run_restarts_is_never_called_away,
              t_a_held_game_that_ended_says_so,
              t_a_log_reader_that_ended_alone_is_opened_again,
              t_a_start_needs_the_callers_own_hold,
              t_a_start_of_another_rimworld_version_is_refused,
              t_a_start_copies_only_what_changed,
              t_a_trace_of_an_earlier_sitting_is_never_sent,
              t_a_full_disk_ends_the_launch_wait_with_its_cause,
              t_a_start_with_little_room_deletes_the_texture_cache,
              t_a_start_on_a_full_disk_restarts_the_machine_and_goes_on,
              t_a_start_never_fills_the_disk,
              t_a_full_disk_of_full_size_is_freed_from_outside_docker,
              t_a_start_on_a_machine_with_no_docker_restarts_it_and_goes_on,
              t_the_log_is_a_file_on_archmagi,
              t_a_stop_brings_back_what_the_game_wrote,
              t_no_hold_no_game_on_the_mac,
              t_the_guard_stops_the_game_when_archmagi_is_gone,
              t_only_the_profile_rimtest_is_touched,
              t_each_game_on_nomad_has_a_machine_a_port_and_a_keeper_of_its_own,
              t_the_home_network_is_used_only_while_it_reaches_nomad,
              t_an_installed_game_has_the_files_and_no_runs_work,
              t_any_headless_takes_the_first_free_one):
        print("== " + f.__name__[2:], flush=True)
        try:
            f()
        except Exception as e:      # noqa: BLE001
            import traceback
            check(False, f.__name__, "%s: %s\n%s" % (type(e).__name__, e, traceback.format_exc()[-400:]))
    fresh()
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    atexit.register(shutil.rmtree, TMP, True)
    sys.exit(main())
