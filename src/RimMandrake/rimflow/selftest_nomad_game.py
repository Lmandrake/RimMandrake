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
env = dict(os.environ, PATH=os.path.join(box, "bin") + ":" + os.environ["PATH"], RW=os.path.join(box, "rw"), BOX=box)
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
UP, CONT = os.path.join(box, "up"), os.path.join(box, "container")
def pid():
    try:
        p = int(open(CONT).read()); os.kill(p, 0)
        return p if open("/proc/%d/stat" % p).read().split(")")[1].split()[0] != "Z" else 0
    except (OSError, ValueError): return 0
def end():
    if pid(): os.killpg(pid(), signal.SIGKILL); time.sleep(0.05)
if me == "colima":
    if a[0] == "list":
        print('{"name":"default","status":"Running"}')
        print('{"name":"rimtest","status":"%s"}' % ("Running" if os.path.exists(UP) else "Stopped"))
    elif a[0] == "start": open(UP, "w").close()
    elif a[0] == "stop":
        end(); os.path.exists(UP) and os.remove(UP)
    sys.exit(0)
if not os.path.exists(UP): sys.stderr.write("no engine\n"); sys.exit(1)
a = a[2:]
if a[0] == "ps": os.path.exists(CONT) and print("HAS nomadh1")
elif a[0] == "inspect":
    if not os.path.exists(CONT): sys.exit(1)
    p = pid(); print("IS", "true" if p else "false", p, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
elif a[0] == "rm": end(); os.path.exists(CONT) and os.remove(CONT)
elif a[0] == "stop":
    if pid(): os.kill(pid(), signal.SIGTERM); time.sleep(0.3)
    end()
elif a[0] == "exec": os.execvp("sh", a[2:])
elif a[0] == "run" and a[1] == "--rm": os.execvp("sh", a[a.index("sh"):])
elif a[0] == "run":
    p = subprocess.Popen(["sh", os.path.join(box, "game.sh")], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    open(CONT, "w").write(str(p.pid))
sys.exit(0)
'''
# The game: a log that grows, a save and settings written in play, and last words at its end.
GAME = r'''cd "$RW/save"; mkdir -p Logs; trap 'echo "last words" >> Logs/Player.log; exit 0' TERM
[ -f ../game/RimWorld ] && [ -f ../token ] || { echo "no game files" >> Logs/Player.log; exit 1; }
echo "GABP server connected to GABS on port 5183" >> Logs/Player.log
mkdir -p Saves Config TextureCache; echo played > Saves/made_in_play.rws; echo x > TextureCache/big
echo game > Config/ModsConfig.xml; echo "<PrefsData>game</PrefsData>" > Config/Prefs.xml
n=0; while :; do n=$((n+1)); echo "line $n" >> Logs/Player.log; sleep 0.05; done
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
J = os.path.join(INST, "j")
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


def mac():
    """-> (the profile is up, the container's process lives), read in the folder and not through the code under test."""
    try:
        with open("/proc/%s/stat" % read(os.path.join(BOX, "container")).strip()) as f:
            live = f.read().split(")")[1].split()[0] != "Z"
    except (OSError, IndexError):       # no container yet: "/proc//stat" is the machine's own file
        live = False
    return os.path.exists(os.path.join(BOX, "up")), live


def fresh():
    """NomadH1 as it stands before a claim: its folder on Archmagi, nothing running, Nomad awake."""
    away(False)
    GL.release("j", force="the next test")
    k = N._load(N.LINK) or {}
    if k.get("keeper"):
        try:
            os.kill(k["keeper"]["pid"], signal.SIGKILL)
        except OSError:
            pass
    for f in ("up", "calls.log", "ssh.log", "home/lease", "home/guard.log"):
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
    check([(x["state"], x["code"]) for x in rows] == [("UNKNOWN", 2)], "query all gives its row as could not look", rows)
    check(state_line() == (2, True), "the state command says could not look too", state_line())
    away(False)
    real, N._state_text = N._state_text, lambda: (_ for _ in ()).throw(N.Fault("on Nomad, exit 9: no engine"))
    try:                                # a look while the profile stops: colima still says Running and docker has no engine
        check(state_line() == (2, True), "a look while the profile stops is a line, not a traceback")
    finally:
        N._state_text = real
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
    away(True)
    check(until(lambda: "Nomad does not answer since" in GL.query("j")["line"]), "query adds since when", GL.query("j"))
    q = GL.query("j")
    check(q["state"] == "HELD" and q["code"] == 75, "the game stays the run's", q)
    for verb in (("pid", "NomadH1"), ("stop", "--instance", "NomadH1")):
        rc, out = cli("game_instance", *verb)
        check(rc == 2 and "BLIND" in out and "not running" not in out, "%s says BLIND" % verb[0], (rc, out))
    away(False)
    check(until(lambda: "does not answer" not in GL.query("j")["line"]), "the connection comes back by itself", GL.query("j"))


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
    write(os.path.join(J, "game", "Version.txt"), "1.7.5028 rev1000\n", OLD)
    rc, out = cli("game_instance", "launch", "NomadH1")
    check(rc == 3 and "1.7.5028" in out and "1.7.5041" in out and "NOMAD_TRIAL.md" in out and not mac()[0],
          "an older game is refused with its repair", (rc, out))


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
    keep = os.stat(os.path.join(rw, "game/RimWorld")).st_ino
    text = GI.launch("j")[1]
    sent = int(text.split("copied ", 1)[1].split(" ", 1)[0])
    check(sent <= 4 and "deleted 1 there" in text, "the next start sends the new file, the lists and no more", text)
    have = {os.path.relpath(os.path.join(d, f), rw) for d, _s, fs in os.walk(rw) for f in fs}
    check(not [x for x in have if os.path.basename(x).startswith("Player") and x != "save/Logs/Player.log"],
          "the log stays on Archmagi on the next start too", have)
    check(not os.path.exists(os.path.join(rw, "game/Mods/Mine/a.xml")) and read(os.path.join(rw, "game/Mods/Mine/b.xml")) == "two"
          and os.stat(os.path.join(rw, "game/RimWorld")).st_ino == keep, "the mod folder there is the one here")


def t_the_log_is_a_file_on_archmagi():
    fresh()
    up()
    log = GI.log_path("j")
    check(until(lambda: "line 5\n" in read(log)), "the log grows on Archmagi", read(log))
    away(True)
    until(N.link_down)
    away(False)
    until(lambda: not N.link_down())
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
    rc, out = cli("game_lock", "release", "NomadH1")
    check(rc == 0 and "RELEASED" in out and mac() == (False, False), "a release stops both", (rc, out, mac()))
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
    check(until(lambda: mac() == (False, False) and N._load(N.SESSION) is None)
          and not os.path.exists(os.path.join(BOX, "home/guard.log")),
          "a holder that is killed leaves nothing running (stopped by the keeper, not the guard)",
          (mac(), N._load(N.SESSION), read(os.path.join(BOX, "home/guard.log"))))
    fresh()
    up()
    away(True)
    r = GL.release("NomadH1")
    check(r["ok"] and "COULD NOT LOOK" in r["line"] and "guard" in r["line"] and not os.path.exists(GI.lock_path("j")),
          "an away Nomad does not hold the lock", r["line"])
    away(False)
    check(until(lambda: mac() == (False, False) and N._load(N.SESSION) is None)
          and not os.path.exists(os.path.join(BOX, "home/guard.log")),
          "and the game ends when Nomad is back (stopped by the keeper, not the guard)",
          (mac(), N._load(N.SESSION), read(os.path.join(BOX, "home/guard.log"))))


def rimtest_calls():
    calls = [json.loads(x) for x in read(os.path.join(BOX, "calls.log")).splitlines()]
    bad = [c for c in calls if not (c[:3] == ["docker", "--context", "colima-rimtest"] or c == ["colima", "list", "--json"]
                                    or (c[0] == "colima" and c[2:4] == ["-p", "rimtest"]))]
    return calls, bad


def t_the_guard_stops_the_game_when_archmagi_is_gone():
    fresh()
    up()
    ses = N._load(N.SESSION)
    before = len(read(os.path.join(BOX, "calls.log")).splitlines())
    os.kill(N._load(N.LINK)["keeper"]["pid"], signal.SIGKILL)
    check(until(lambda: "does not answer" in GL.query("j")["line"], 3), "a dead keeper reads as no connection", GL.query("j")["line"])
    check(until(lambda: mac() == (False, False), 20), "no sign of life: the guard stops both", mac())
    check(until(lambda: ses["session"] in read(os.path.join(BOX, "home/guard.log"))), "it writes what it did")
    calls, bad = rimtest_calls()
    guard_calls = calls[before:]
    check(not bad and ["colima", "stop", "-p", "rimtest"] in guard_calls
          and any(c[:4] == ["docker", "--context", "colima-rimtest", "stop"] for c in guard_calls),
          "the guard's commands name rimtest too", (bad, guard_calls))
    # a later start: the old guard sees another session in the lease and ends, and the game goes on
    write(os.path.join(BOX, "up"), "")
    write(os.path.join(BOX, "home/lease"), "later 1\n")
    p = subprocess.run([sys.executable, os.path.join(TMP, "ssh.py"), BOX, "sh %s/home/guard.sh %s" % (BOX, ses["session"])],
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


def main():
    for f in (t_nomadh1_is_claimed_by_name_and_never_by_any,
              t_a_nomad_that_does_not_answer_reads_could_not_look,
              t_a_held_game_says_that_nomad_went_away,
              t_a_start_needs_the_callers_own_hold,
              t_a_start_of_another_rimworld_version_is_refused,
              t_a_start_copies_only_what_changed,
              t_the_log_is_a_file_on_archmagi,
              t_a_stop_brings_back_what_the_game_wrote,
              t_no_hold_no_game_on_the_mac,
              t_the_guard_stops_the_game_when_archmagi_is_gone,
              t_only_the_profile_rimtest_is_touched):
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
