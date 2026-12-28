#!/usr/bin/env python3
"""selftest_game_instance.py - two fake games on one machine: stop one by pid, the other lives (fake_two_games.py).

Sections run by name; GI_ONLY=stop,sites runs some (selftest_second_game_mutants.py uses it). No game, no Windows.
"""
import tempfile
import os
import re
import shlex
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import fake_two_games as F  # noqa: E402
import game_instance as G  # noqa: E402

FAILS = []
SHELL_SITES = {"src/RimMandrake/Utils/loadsweep/biome_load_proof.sh": ("REPO", "."),
               "src/RimMandrake/Utils/loadsweep/sweep_load.sh": ("DIR", "src/RimMandrake/Utils/loadsweep"),
               "src/RimMandrake/Utils/rimbench/gl_sheet_run.sh": ("REPO", ".")}


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def stdout(r):
    return r.stdout.strip()


def names(w):
    check(G.check_name("B") == "b" and G.port("a") == 5174 and G.port("b") == 5175 and G.port("c") == 5176, "port is 5174 plus the index")
    # 2026-11-21 (Pyrelands visit 2): launch a --wait returned 1 at 600 s while his full list was still loading (the
    # bridge answered at about 14.5 min); the slowest full-list cold load on record is about 25 min
    # 2026-12-13, SteveDesktop: a detached run's shell had no RM_GAME_INSTANCES, and `game_lock.py query all` listed
    # Steve1 and Steve2 only, while Steve3 was held (game_instance.free never offered Steve3 there either)
    saved = {k: os.environ.pop(k, None) for k in ("RM_GAME_INSTANCES", "RM_HOST")}
    try:
        for host, want in (("stevedesktop", ["a", "b", "c", "d"]), ("archmagi", ["a", "b"])):
            os.environ["RM_HOST"] = host
            check(G.instances() == want, "with no RM_GAME_INSTANCES, %s's games are the ones game_names places there: %s"
                  % (host, G.instances()))
        os.environ["RM_GAME_INSTANCES"] = "b"
        check(G.instances() == ["b"], "RM_GAME_INSTANCES still narrows the games: %s" % G.instances())
    finally:
        for k, v in saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v
    check(G.WAIT_S >= 1500, "launch --wait outlasts a full-list cold load (WAIT_S %d s >= 1500)" % G.WAIT_S)
    for bad in ("bb", "1", "b.", "a b"):
        try:
            G.check_name(bad)
            check(False, "bad name %r refused" % bad)
        except G.InstanceError:
            check(True, "bad name %r refused" % bad)
    check(w.gi("env").stdout == "" and w.gi("env", "a").stdout == "", "game a's environment is nothing at all")
    r = w.gi("pid", instance="bb")
    check(r.returncode == G.EX_REFUSED and "bad game instance" in r.stderr, "a typo'd RM_GAME_INSTANCE refuses by name, never game a")
    e = dict(re.findall(r"export (\w+)='?([^'\n]*)'?", w.gi("env", "b", WSLENV="X/p").stdout))
    token = open(os.path.join(w.b_dir, "bridge_token.txt")).read()
    check(e.get("RM_GAME_INSTANCE") == "b" and e.get("RM_GAME_USERDATA") == w.b_dir and e.get("RM_GAME_LOGDIR") == w.b_dir
          and e.get("GABP_SERVER_PORT") == "5175" and e.get("GABP_TOKEN") == token and token
          and e.get("RIMFLOW_DRIVER_LOCK") == os.path.join(w.b_dir, "DRIVER_LOCK.json"), "game b's environment: %s" % sorted(e))
    for v in ("RM_GAME_INSTANCE", "GABP_TOKEN", "GABP_SERVER_PORT", "RM_GAME_USERDATA/p", "RM_GAME_LOGDIR/p", "RIMFLOW_DRIVER_LOCK/p", "RM_DATA_ROOT/p"):
        check(v in e.get("WSLENV", "").split(":"), "%s crosses to Windows python" % v)
    check(e.get("WSLENV", "").split(":").count("X/p") == 1, "an existing WSLENV is kept")
    e2 = dict(re.findall(r"export (\w+)='?([^'\n]*)'?", w.gi("env", "b").stdout))
    check(e2.get("GABP_TOKEN") == token, "the token is kept, so a loop's environment survives a game restart")


def owners():
    table = {r'"C:\Program Files (x86)\Steam\steamapps\common\RimWorld\RimWorldWin64.exe" -disable-compute-shaders': "a",
             r'D:\SteamLibrary\steamapps\common\RimWorld\RimWorldWin64.exe': "a",
             r'x.exe -savedatafolder=D:\ClaudeWork\rimmandrake\instances\b -logfile D:\y\Player.log': "b",
             r'x.exe "-savedatafolder=D:\Claude Work\instances\b" -logfile y': "b",
             r'x.exe -savedatafolder="D:\Claude Work\instances\c" -logfile y': "c",
             r'x.exe -savedatafolder=D:/ClaudeWork/INSTANCES/B/': "b",
             r'x.exe -savedatafolder=D:\ClaudeWork\instances\b\ -logfile y': "b",
             r'x.exe -savedatafolder=/tmp/instances/b': "b",
             r'x.exe -savedatafolder=D:\ClaudeWork\instances\bb': "a",
             r'x.exe -savedatafolder=D:\ClaudeWork\instances_trial\b': "a",
             r'x.exe -savedatafolder=D:\DevSaveData': "a",
             r'x.exe -logfile D:\instances\b\Player.log': "a"}
    for cmd, want in table.items():
        check(G.owner(cmd) == want, "owner %s of: %s" % (want, cmd))


def stop(w):
    # the instrument first: this shim's kill by name really takes both, so "the other lives" below can fail
    a, b = w.start_a(), w.start_b()
    w.run(["taskkill.exe", "/F", "/IM", "RimWorldWin64.exe"])
    check(F.wait_dead(a) and F.wait_dead(b), "control: taskkill /IM takes both fake games")
    w.clear()

    a, b = w.start_a(), w.start_b()
    check(stdout(w.gi("pid")) == str(a), "pid: nothing set is game a")
    check(stdout(w.gi("pid", "b")) == str(b) and stdout(w.gi("pid", instance="b")) == str(b), "pid b, by argument and by environment")
    r = w.gi("stop", str(b), "--instance", "b")
    check(r.returncode == 0 and F.wait_dead(b), "stop b's pid: b is gone")
    check(F.alive(a), "stop b's pid: a lives")
    check(w.kills() == ["taskkill /PID %d" % b], "the only signal sent was /PID b: %s" % w.kills())
    check(stdout(w.gi("pid", "b")) == "" and w.gi("pid", "b").returncode == 0, "pid b is empty once it stopped")
    w.clear()

    a, b = w.start_a(), w.start_b()
    r = w.gi("stop", str(a))
    check(r.returncode == 0 and F.wait_dead(a), "stop a's pid, nothing set: a is gone")
    check(F.alive(b), "stop a's pid: b lives")
    w.clear()

    a, b = w.start_a(), w.start_b()
    r = w.gi("stop", instance="b")
    check(r.returncode == 0 and F.wait_dead(b) and F.alive(a), "stop with no pid under RM_GAME_INSTANCE=b takes b alone")
    r = w.gi("stop")
    check(r.returncode == 0 and F.wait_dead(a), "stop with no pid, nothing set, takes a")
    check(w.gi("stop").returncode == 0 and "not running" in w.gi("stop").stdout, "stopping a stopped game is fine, and says so")
    w.clear()

    a, b = w.start_a(), w.start_b()
    r = w.gi("stop", str(a), "--instance", "b", RM_HOST="archmagi")
    check(r.returncode == G.EX_REFUSED and "not ArchSmall's" in r.stderr and F.alive(a), "b cannot stop a's pid: refused, a lives")
    check(w.kills() == [], "the refused stop sent nothing")
    r = w.gi("stop", str(b))
    check(r.returncode == G.EX_REFUSED and F.alive(b), "a cannot stop b's pid: refused, b lives")
    r = w.gi("stop", "999999")
    check(r.returncode == G.EX_REFUSED and F.alive(a) and F.alive(b), "a pid that is no game: refused")
    w.clear()

    a = w.start("--linger", "-disable-compute-shaders")
    r = w.gi("stop", str(a))
    check(r.returncode == 0 and stdout(w.gi("pid")) == "",
          "stop returns once the game is gone, not while it closes (a launch right after a stop said 'already "
          "running' and started nothing, 2026-11-26)")
    w.clear()

    a = w.start("--ignore-term", "-disable-compute-shaders")
    b = w.start_b()
    r = w.gi("stop", "--wait-s", "1")
    check(not F.wait_dead(a, 0.5) and F.alive(b), "a graceful stop is graceful: a game that ignores it stays up")
    check(r.returncode == 0 and "still running" in r.stdout,
          "and the stop says so, exit still 0: callers escalate by their own wait (modcheck restart_onto_list refuses "
          "on any other exit and would never reach its --force): %r" % r.stdout[-120:])
    w.gi("stop", str(a), "--force")
    check(F.wait_dead(a) and F.alive(b), "--force takes that pid, and b lives")
    w.clear()


def blind(w):
    a, b = w.start_a(), w.start_b()
    for mode in ("fail", "silent"):
        for args in (("pid",), ("stop",), ("stop", str(b), "--instance", "b"), ("status",)):
            r = w.gi(*args, FAKE_PS_MODE=mode)
            check(r.returncode == G.EX_BLIND and "BLIND" in r.stderr, "%s, %s: BLIND, never 'no game' (exit %d)" % (mode, args, r.returncode))
    r = w.gi("stop", FAKE_PS_MODE="unreadable")
    check(r.returncode == G.EX_BLIND and "command line" in r.stderr, "a command line that cannot be read: stop refuses by name")
    check(F.alive(a) and F.alive(b) and w.kills() == [], "nothing was signalled while blind: %s" % w.kills())
    r = w.py("import game_instance as G; print(G.running()); print(G.running('b')); print(G.running('c'))", FAKE_PS_MODE="unreadable")
    check(r.stdout.split() == ["True", "True", "True"], "running() counts an unattributable game as up: %s" % r.stdout.split())
    r = w.py("import game_instance as G; print(G.alive([%d, %d, 999999]))" % (a, b), FAKE_PS_MODE="unreadable")
    check(r.stdout.strip() == str(sorted([a, b])), "alive() reads stopped pids by pid, also with the command line "
          "unreadable (a closing game): %s %s" % (r.stdout.strip(), r.stderr[-200:]))
    w.clear()
    r = w.py("import game_instance as G; print(G.running()); print(G.games())")
    check(r.stdout.split() == ["False", "[]"], "no game at all is a measured no: %s %s" % (r.stdout.split(), r.stderr[-200:]))


def paths(w):
    code = "import game_paths as P; print(P.MODS_CONFIG); print(P.PLAYER_LOG); print(P.SAVES)"
    r = w.py(code)
    check(r.stdout.split()[0].replace("\\", "/") == os.path.join(w.a_dir, "Config/ModsConfig.xml"), "nothing set: game_paths follows its environment as before")
    r = w.py(code, instance="b")
    out = r.stdout.replace("\\", "/").split()
    check(out and out[0] == os.path.join(w.b_dir, "Config/ModsConfig.xml") and out[1] == os.path.join(w.b_dir, "Player.log"),
          "RM_GAME_INSTANCE=b beats game a's exported folders: %s %s" % (out, r.stderr[-200:]))
    r = w.py("import game_paths", instance="bb")
    check(r.returncode != 0 and "bad game instance" in r.stderr, "a typo'd instance stops game_paths by name, never game a's folders")
    r = w.py("import sys, game_paths; print('game_instance' in sys.modules)")
    check(r.stdout.split() == ["False"], "nothing set imports nothing new into game_paths")


def launch(w):
    a = w.start_a()
    r = w.gi("launch", "a")
    check(r.returncode == 0 and "already running" in r.stdout and w.log_lines("cmd") == [], "launch a with a up starts nothing")
    r = w.gi("launch", "b", FAKE_NO_STEAM="1")
    check(r.returncode == G.EX_REFUSED and "Steam is not running" in r.stderr, "no Steam: refused by name")
    r = w.gi("launch", "b", FAKE_STEAM_BLIND="1")
    check(r.returncode == G.EX_BLIND and "Steam is not running" not in r.stderr, "Steam could not be looked for: blind, never "
          "\"not running\": rc %s %s" % (r.returncode, r.stderr[-200:]))
    appid = os.path.join(w.game_dir, "steam_appid.txt")
    os.rename(appid, appid + ".away")
    r = w.gi("launch", "b")
    check(r.returncode == G.EX_REFUSED and "steam_appid.txt" in r.stderr, "no steam_appid.txt (Archmagi's folder): refused")
    os.rename(appid + ".away", appid)

    a_cfg = os.path.join(w.a_dir, "Config", "ModsConfig.xml")
    open(a_cfg, "w").write("game a's list")
    waited = "import game_instance as G; rc, t = G.launch('b', wait=True, wait_s=%d); print(t); print('RC', rc)"
    r = w.py(waited % 20)
    b = stdout(w.gi("pid", "b"))
    check("RC 0" in r.stdout and "bridge on port 5175" in r.stdout and b.isdigit(), "launch b --wait reads the port line: %s %s" % (r.stdout, r.stderr[-200:]))
    saw = w.saw()
    token = open(os.path.join(w.b_dir, "bridge_token.txt")).read()
    check(saw["port"] == "5175" and saw["token"] == token, "the game got the port and the token that were written")
    argv = saw["argv"]
    check(argv[0] == "-savedatafolder=" + w.b_dir and argv[argv.index("-logfile") + 1].replace("\\", "/") == w.b_dir + "/Player.log"
          and argv[argv.index("-screen-fullscreen") + 1] == "0" and argv[argv.index("-screen-width") + 1] == "1280", "command line: %s" % argv)
    check(argv.count("-disable-compute-shaders") == 1, "b inherits game a's -disable-compute-shaders (Archmagi's Steam option): %s" % argv)
    prefs = open(os.path.join(w.b_dir, "Config", "Prefs.xml"), encoding="utf-8").read()
    check("<screenWidth>1280</screenWidth>" in prefs and "<screenHeight>720</screenHeight>" in prefs
          and "<fullscreen>False</fullscreen>" in prefs and "<runInBackground>True</runInBackground>" in prefs, "Prefs carries the window size")
    check(os.path.exists(os.path.join(w.b_dir, "Config", "ModsConfig.xml"))
          and '"test"' in open(os.path.join(w.b_dir, "JawaBench", "companion_profile.json")).read(), "seeded with A up: list and test profile")
    check(F.alive(a) and open(a_cfg).read() == "game a's list" and w.kills() == [], "game a is untouched by b's launch")
    r = w.gi("launch", "b")
    check(r.returncode == 0 and "already running" in r.stdout and stdout(w.gi("pid", "b")) == b, "a second launch does not start a second b")
    # live 2026-11-23: Steve2's worker keeps b up between jobs; a prepare that refused a seeded, running b refused 46 of
    # 53 Steve2 jobs (REFUSED LOAD). Seeded already: it writes no Prefs, and only the companion profile is renewed.
    ppath = os.path.join(w.b_dir, "Config", "Prefs.xml")
    before = open(ppath, encoding="utf-8").read()
    prof = os.path.join(w.b_dir, "JawaBench", "companion_profile.json")
    os.remove(prof)
    r = w.gi("prepare", "b")
    check(r.returncode == 0 and open(ppath, encoding="utf-8").read() == before and os.path.exists(prof),
          "prepare of a seeded b while it runs succeeds, Prefs untouched, profile renewed (rc %s: %s)"
          % (r.returncode, r.stderr.strip()[-160:]))
    # not seeded: the guard stands, since b rewrites Prefs from memory on exit and the seed would be lost
    open(ppath, "w", encoding="utf-8").write(before.replace("<runInBackground>True", "<runInBackground>False"))
    r = w.gi("prepare", "b")
    check(r.returncode == G.EX_REFUSED and "rewrites Prefs" in r.stderr and "Prefs.xml" in r.stderr
          and "<runInBackground>False" in open(ppath, encoding="utf-8").read(),
          "prepare refuses while its own game runs and its Prefs still need the seed, writing nothing (%s)"
          % r.stderr.strip()[-160:])
    open(ppath, "w", encoding="utf-8").write(before)
    w.gi("stop", b, "--instance", "b")
    F.wait_dead(int(b))

    path = os.path.join(w.b_dir, "Config", "Prefs.xml")
    open(path, "w", encoding="utf-8").write(prefs.replace("<screenWidth>1280", "<screenWidth>1600"))
    w.gi("prepare", "b")
    check("<screenWidth>1600</screenWidth>" in open(path, encoding="utf-8").read(), "a size already there is kept")
    open(os.path.join(w.b_dir, "Player.log"), "w").write("old run\n")
    r = w.gi("launch", "b", "--wait")
    prev = os.path.join(w.b_dir, "Player.log.prev")
    check(r.returncode == 0 and os.path.exists(prev) and "old run" in open(prev).read(), "the old log is moved aside, not overwritten: %s" % r.stdout)
    w.gi("stop", "--instance", "b")
    F.wait_dead(int(stdout(w.gi("pid", "b")) or 0) or 1, 0.2)
    w.clear()
    a = w.start_a()
    r = w.py(waited % 3, FAKE_GAME_PORT="5174")
    check("RC 1" in r.stdout and "no port line" in r.stdout, "a port line naming the wrong port is not this game's: %s" % r.stdout[-120:])
    w.clear()


def rw_game(w):
    sh = os.path.join(w.repo, "infrastructure/stevedesktop/rw_game.sh")
    a, b = w.start_a(), w.start_b()
    with open(os.path.join(w.a_dir, "Player.log"), "w") as f:
        f.write("[RimBridge] GABP server running standalone on port 5174\n")
    with open(os.path.join(w.b_dir, "Player.log"), "w") as f:
        f.write("[RimBridge] GABP server connected to GABS on port 5175\n")
    r = w.run([sh, "status"], instance="b", RW_GAME_GUARDED="1")
    check(r.returncode == 0 and "running pid=PROCESS %d" % b in r.stdout and "Player.log: 5175" in r.stdout, "status under b reads b, and b's log: %s %s" % (r.stdout[:160], r.stderr[-100:]))
    r = w.run([sh, "status"], RW_GAME_GUARDED="1")
    check(r.returncode == 0 and "running pid=PROCESS %d" % a in r.stdout and "Player.log: 5174" in r.stdout, "status, nothing set, reads a and a's log")
    # b's own reason: b is up and its Prefs still need the seed (a seeded b that is up is let through, as a is)
    bp = os.path.join(w.b_dir, "Config", "Prefs.xml")
    btext = open(bp, encoding="utf-8").read() if os.path.exists(bp) else None  # a missing Prefs is unseeded already
    if btext is not None:
        open(bp, "w", encoding="utf-8").write(btext.replace("<runInBackground>True", "<runInBackground>False"))
    r = w.run([sh, "init"], instance="b", RW_GAME_GUARDED="1")
    check(r.returncode == G.EX_REFUSED, "init under b, with b up, refuses for b's own reason: %s %s" % (r.stdout, r.stderr[-120:]))
    if btext is not None:
        open(bp, "w", encoding="utf-8").write(btext)
    r = w.run([sh, "down"], instance="b", RW_GAME_GUARDED="1", timeout=120)
    check(r.returncode == 0 and "stopped (graceful)" in r.stdout and F.wait_dead(b), "down under b stops b: %s" % r.stdout)
    check(F.alive(a), "down under b: a lives")
    check(w.kills() == ["taskkill /PID %d" % b], "down sent one signal, /PID b: %s" % w.kills())
    r = w.run([sh, "init"], instance="b", RW_GAME_GUARDED="1")
    check(r.returncode == 0 and F.alive(a) and "<screenWidth>" in open(os.path.join(w.b_dir, "Config", "Prefs.xml"), encoding="utf-8").read(),
          "init under b works with a up, and seeds the window size: %s %s" % (r.stdout, r.stderr[-120:]))
    check(not os.path.exists(os.path.join(w.a_dir, "JawaBench")), "init under b wrote nothing in a's folder")
    r = w.run([sh, "up", "--wait"], instance="b", RW_GAME_GUARDED="1")
    b2 = stdout(w.gi("pid", "b"))
    check(r.returncode == 0 and b2.isdigit() and "bridge on port 5175" in r.stdout and F.alive(a), "up --wait under b starts b beside a: %s %s" % (r.stdout, r.stderr[-100:]))
    r = w.run([sh, "down"], RW_GAME_GUARDED="1", timeout=120)
    check(r.returncode == 0 and F.wait_dead(a), "down, nothing set, stops a")
    lives = lambda: b2.isdigit() and F.alive(int(b2))       # a wrong `up` leaves no pid: a FAIL above, never a crash here
    check(lives(), "down, nothing set: b lives")
    r = w.run([sh, "down"], RW_GAME_GUARDED="1", FAKE_PS_MODE="fail")
    check(r.returncode == 2 and "could not be read" in r.stdout and lives(), "down while blind refuses: %s" % r.stdout)
    w.clear()


def sites(w):
    # northstar_driver/live_session.py
    code = ("import sys; sys.path.insert(0, %r); import live_session as L; L.time.sleep = lambda s: None; L.stop_game(); print('DONE')"
            % os.path.join(w.repo, "src/RimMandrake/Utils/northstar_driver"))
    for inst, mine, other in ((None, "a", "b"), ("b", "b", "a")):
        pids = {"a": w.start_a(), "b": w.start_b()}
        r = w.py(code, instance=inst, timeout=150)     # a mutant's wait runs out its 90 s
        check("DONE" in r.stdout and F.wait_dead(pids[mine]), "live_session.stop_game under %s stops %s: %s %s" % (inst, mine, r.stdout[-80:], r.stderr[-200:]))
        check(F.alive(pids[other]), "live_session.stop_game under %s: %s lives" % (inst, other))
        w.clear()

    # the three shell scripts: each kill line, cut out and run, because the rest of them starts the real Steam
    for rel, (var, base) in SHELL_SITES.items():
        text = open(os.path.join(w.repo, rel), encoding="utf-8").read()
        check("taskkill" not in text, "%s has no taskkill of its own" % rel)
        got = [ln.split(";")[0].strip() for ln in text.splitlines() if re.search(r"game_instance\.py.* stop", ln)]
        check(len(got) == 1, "%s has one stop line: %s" % (rel, got))
        script = "%s=%s; %s" % (var, shlex.quote(os.path.join(w.repo, base)), got[0] if got else "false")
        for inst, mine, other in ((None, "a", "b"), ("b", "b", "a")):
            pids = {"a": w.start_a(), "b": w.start_b()}
            w.run(["bash", "-c", script], instance=inst)
            check(F.wait_dead(pids[mine]) and F.alive(pids[other]), "%s under %s stops %s; %s lives" % (rel, inst, mine, other))
            w.clear()
        # the refusal, cut out and run too: a whole script whose refusal regressed would start the real Steam
        lines = text.splitlines()
        guard = [i for i, ln in enumerate(lines) if "RM_GAME_INSTANCE" in ln and "REFUSED" in ln]
        steam = [i for i, ln in enumerate(lines) if "steam.exe" in ln and not ln.startswith("#")]
        stops = [i for i, ln in enumerate(lines) if "game_instance.py" in ln]
        check(len(guard) == 1 and steam and stops and guard[0] < min(steam + stops), "%s refuses before its stop and its Steam" % rel)
        r = w.run(["bash", "-c", lines[guard[0]] if guard else "true"], instance="b")
        check(r.returncode == 2 and "REFUSED" in r.stdout, "%s refuses a named game, since it launches through Steam" % rel)
        r = w.run(["bash", "-c", lines[guard[0]] if guard else "false"])
        check(r.returncode == 0, "%s runs as before with nothing set" % rel)


OTHER = "CLAUDE_ARCHMAGI_OFFLINE1"      # another seat (RUNNER's bridge events are refused at replay, so not RUNNER)


def bridge(w):
    """RIMMANDRAKE_GUARD_GAME_STOP_BY_BRIDGE_HOLD (GPT review p2.F2): stop asks rimflow's own delegated verdict before
    any signal. Another seat's live hold, his OWNER hold inside his 45 min, or an UNMEASURED reading of him refuses;
    free, ours, stale (45 min) and his hold past his window pass. Real `rimflow bridge idle`, on the fake ledger."""
    refuse = (("another seat's live hold", [(OTHER, 120)], None),
              ("his OWNER hold, 5 min old", [("OWNER", 300)], None),
              ("his OWNER hold past 45 min, his last act UNMEASURED", [("OWNER", 3000)], "unmeasured"),
              ("game b, another seat's live hold on b's bridge", [(OTHER, 120, "archmagi.b")], None),
              # RIMMANDRAKE_FIX_STEVE_LANE_REFUSES_JOBS_BRIDGE_IDLE_SILENT foil: on SteveDesktop game a's bridge is
              # stevedesktop's, and another seat's live hold THERE still refuses
              ("SteveDesktop, another seat's live hold on stevedesktop's bridge", [(OTHER, 120, "stevedesktop")], None))
    allow = (("a free bridge", [], None), ("our own hold", [("BENCH", 120)], None),
             ("another seat's stale hold (46 min)", [(OTHER, 46 * 60)], None),
             ("his OWNER hold 50 min after his last act", [("OWNER", 3000)], None),
             ("game b, a live hold on game a's bridge only", [(OTHER, 120)], None),
             # 2026-11-20: the Conductor held ARCHMAGI's bridge for a walk and SteveDesktop's own game a was gated on
             # it (idle with no --host reads the default host, archmagi, on every machine)
             ("SteveDesktop, another seat's live hold on archmagi's bridge only", [(OTHER, 120)], None))
    for verdict, cases in (("refuses", refuse), ("allowed", allow)):
        for label, holds, owner in cases:
            inst = "b" if label.startswith("game b") else None
            w.bridge(*holds, machine="stevedesktop" if label.startswith("SteveDesktop") else "archmagi")
            if owner == "unmeasured":
                os.makedirs(w.env["RIMFLOW_OWNER_ACT_STAMP"])        # an unreadable ./bridge stamp: UNMEASURED
            p = w.start_b() if inst else w.start_a()
            r = w.gi("stop", instance=inst, RM_HOST="stevedesktop" if label.startswith("SteveDesktop") else "archmagi",
                     timeout=120)
            if verdict == "refuses":
                check(r.returncode == G.EX_REFUSED and F.alive(p) and w.kills() == [] and (
                      "rimflow bridge" in r.stderr or "what passes: its run ends or releases it" in r.stderr),
                      "stop with %s: refused, nothing sent, and says what would pass: %s %s"
                      % (label, r.returncode, r.stderr.strip()[-300:]))
            else:
                check(r.returncode == 0 and F.wait_dead(p) and w.kills() == ["taskkill /PID %d" % p],
                      "stop with %s: allowed, one /PID: %s %s" % (label, r.returncode, (r.stdout + r.stderr).strip()[-300:]))
            w.clear()
    # an answer that is not rimflow's TAKEABLE is no verdict: nothing is signalled on it
    saved = dict(os.environ)
    os.environ.update(w.env)
    real = G.RIMFLOW_CLI
    try:
        w.bridge()
        G.RIMFLOW_CLI = os.path.join(w.tmp, "no_such_cli.py")
        why = G.bridge_refusal("a")
        check(why is not None and "UNMEASURED" in why, "a rimflow that does not answer refuses, UNMEASURED: %s" % why)
        G.RIMFLOW_CLI = real
        check(G.bridge_refusal("a") is None, "control: the same call with rimflow answering passes a free bridge")
    finally:
        G.RIMFLOW_CLI = real
        os.environ.clear()
        os.environ.update(saved)
    w.bridge()


A_WAITED = "import game_instance as G; rc, t = G.launch('a', wait=True, wait_s=%d); print(t); print('RC', rc)"


def both_orders(w):
    """RIMMANDRAKE_LAUNCH_BOTH_GAMES_STEAM_REFUSES_A_BESIDE_B. Measured on Archmagi 2026-11-16 21:21 and 21:23 PST: with
    game b up and no game a, steam://rungameid/294100 logged `LaunchApp changed task to WaitingPrevProcess` and then
    Completed, and started nothing (b had joined Steam's session through steam_appid.txt). So `launch a` asks Steam
    first, reads Steam's answer, and on WaitingPrevProcess starts RimWorldWin64.exe itself with Steam's flags, no
    -savedatafolder or -logfile (Unity's own log, as Steam's launch gives it) and no GABP pair (port 5174, the token
    line), so every tool reads game a as before. Both orders start; the other game is never touched."""
    # b then a: Steam refuses, the direct start carries the flag Steam gave a (its own last launch, in its log) and
    # none of a b-shell's GABP pair
    os.makedirs(os.path.join(w.tmp, "logs"), exist_ok=True)
    with open(os.path.join(w.tmp, "logs", "console_log.txt"), "w") as f:
        f.write('[2026-11-16 22:00:44] Game process added : AppID 294100 ""C:\\Game\\RimWorldWin64.exe" '
                '-disable-compute-shaders", ProcID 14052, IP 0.0.0.0:0\n')
    b = w.start_b()
    b_shell = dict(re.findall(r"export (\w+)='?([^'\n]*)'?", w.gi("env", "b").stdout))     # eval "$(... env b)"
    check(b_shell.get("RM_GAME_A_LOGDIR") == w.a_dir and "GABP_TOKEN" in b_shell,
          "a b-shell keeps game a's log folder it replaced: %s" % b_shell.get("RM_GAME_A_LOGDIR"))
    r = w.py(A_WAITED % 20, timeout=200, **b_shell)
    a = stdout(w.gi("pid", "a"))
    saw = w.a_saw() or {}
    check("RC 0" in r.stdout and a.isdigit() and "WaitingPrevProcess" in w.steam_log(),
          "b then a: Steam answers WaitingPrevProcess and game a starts anyway: %s %s" % (r.stdout[-300:], r.stderr[-300:]))
    check("directly" in r.stdout and "port 5174" in r.stdout, "... directly, and --wait reads a's own port line: %s" % r.stdout[-200:])
    check(saw.get("argv") == ["-disable-compute-shaders"], "a's command line is Steam's (its flag, no -savedatafolder, no -logfile): %s" % saw)
    check(saw.get("port") is None and saw.get("token") is None, "a b-shell's GABP pair does not reach game a: %s" % saw)
    check(F.alive(b) and w.kills() == [], "game b is untouched by a's launch")
    r = w.gi("status", RM_HOST="archmagi")
    check(re.search(r"^ArchBig +running", r.stdout, re.M) and re.search(r"^ArchSmall +running", r.stdout, re.M), "both games up at once: %s" % r.stdout)
    w.clear()

    # a then b: nothing else up, so Steam's own launch (his launch options), then b beside it
    os.makedirs(os.path.join(w.tmp, "logs"), exist_ok=True)
    open(os.path.join(w.tmp, "logs", "console_log.txt"), "w").close()
    r = w.py(A_WAITED % 20, timeout=200)
    a = stdout(w.gi("pid", "a"))
    check("RC 0" in r.stdout and a.isdigit() and "through Steam" in r.stdout and "WaitingPrevProcess" not in w.steam_log(),
          "a alone: through Steam, as before: %s %s" % (r.stdout[-300:], r.stderr[-300:]))
    check([ln for ln in w.log_lines("START") if "RimWorldWin64.exe" in ln] == [], "a alone: no direct start")
    r = w.py("import game_instance as G; rc, t = G.launch('b', wait=True, wait_s=20); print(t); print('RC', rc)")
    b = stdout(w.gi("pid", "b"))
    check("RC 0" in r.stdout and b.isdigit() and a.isdigit() and F.alive(int(a)) and w.kills() == [], "a then b: both up, a untouched: %s" % r.stdout[-200:])
    w.clear()

    # Steam's answer unreadable while another game lives: a direct start rather than a wait on a launch that never comes
    b = w.start_b()
    r = w.py(A_WAITED % 20, timeout=200, FAKE_STEAM="mute")
    check("RC 0" in r.stdout and stdout(w.gi("pid", "a")).isdigit() and "directly" in r.stdout and F.alive(b),
          "Steam silent beside b: started directly: %s %s" % (r.stdout[-200:], r.stderr[-200:]))
    w.clear()

    # a direct start needs steam_appid.txt (Workshop through Steam) and Steam itself
    appid = os.path.join(w.game_dir, "steam_appid.txt")
    os.rename(appid, appid + ".away")
    b = w.start_b()
    r = w.gi("launch", "a")
    check(r.returncode == G.EX_REFUSED and "steam_appid.txt" in r.stderr and not stdout(w.gi("pid", "a")),
          "Steam refuses beside b and no steam_appid.txt: refused by name, nothing started: %s" % r.stderr[-200:])
    os.rename(appid + ".away", appid)
    w.clear()

    # the launcher drivers use (launch_ready.py RealEnv.launch) goes the same way
    b = w.start_b()
    r = w.py("import sys; sys.path.insert(0, %r); import launch_ready as L; L.RealEnv().launch(); print('RC 0')"
             % os.path.join(w.repo, "src/RimMandrake/bridgetools"))
    check("RC 0" in r.stdout and stdout(w.gi("pid", "a")).isdigit() and F.alive(b) and w.kills() == [],
          "launch_ready's launch of game a with b up starts a: %s %s" % (r.stdout[-200:], r.stderr[-300:]))
    w.clear()


def sizes_unit():
    """A swollen game is ended only when nobody holds it (Steve1's 23.9 GB session, 2026-12-14): sizes() with its three
    outside reads replaced (the process list, the sizes, the holders)."""
    keep, stops = G.games, []
    rows = [{"instance": "a", "pid": 11, "start": 1.0}, {"instance": "b", "pid": 12, "start": 2.0},
            {"instance": "c", "pid": 13, "start": 3.0}]
    held = {"a": "BENCH holds it"}

    def stopper(pid_, **k):
        stops.append((pid_, k.get("expected_start")))
        return 0, "stopped"

    def ask(**k):
        got = G.sizes(sizer=lambda p: {11: 23.9, 12: 18.0, 13: 3.5}, holder=held.get, stopper=k.pop("stopper", stopper), **k)
        return [(r["pid"], r["over"], r["act"]) for r in got]
    try:
        G.games = lambda: rows
        got = ask(over=16.0)
        check(got == [(11, True, "held"), (12, True, "free"), (13, False, None)] and not stops,
              "sizes --over marks the swollen games and ends none without --stop-free: %s %s" % (got, stops))
        got = ask(over=16.0, stop_free=True)
        check(got == [(11, True, "held"), (12, True, "stopped"), (13, False, None)] and stops == [(12, 2.0)],
              "--stop-free ends only the swollen game nobody holds, pinned to the measured process: %s %s" % (got, stops))

        def taken(pid_, **k):
            raise G.Refused("a run took it")
        got = ask(over=16.0, stop_free=True, stopper=taken)
        check(got[1] == (12, True, "held"), "a game a run took between the two reads is held, not a failure: %s" % (got,))
        del stops[:]
        with tempfile.TemporaryDirectory() as d:
            look = lambda now: ask(over=99.0, stop_free=True, idle_min=30, free_path=os.path.join(d, "free.json"), now=now)
            check([r[2] for r in look(0)] == [None] * 3 and [r[2] for r in look(29 * 60)] == [None] * 3 and not stops,
                  "--idle-min: a game free for less than the limit is left alone")
            held["b"] = "HANSOLO holds it"
            look(29.5 * 60)
            del held["b"]
            got = look(31 * 60)
            check([r[2] for r in got] == [None, None, "stopped"] and stops == [(13, 3.0)],
                  "--idle-min: only the game that nobody held the whole time is ended; a holder starts its time again: %s %s" % (got, stops))
            rows[2]["pid"], rows[2]["start"] = 13, 9.0
            check(look(32 * 60)[2][2] is None, "--idle-min: a new process starts its time again")
        G.games = lambda: [dict(rows[0], instance=None)]
        try:
            ask(over=16.0, stop_free=True)
            check(False, "a game whose owner cannot be read stops the look")
        except G.Blind:
            check(True, "a game whose owner cannot be read stops the look (Blind), and nothing is ended")
    finally:
        G.games = keep


def free(w):
    """A live run never waits for a game while one is free, and never takes one another run holds: `free` answers the
    first game whose bridge `rimflow bridge idle` calls takeable (free, ours or stale), up or down; --busy names games a
    live run already drives. An idle leftover (a game up with nobody holding it) is listed, and may be stopped."""
    a, b = w.start_a(), w.start_b()
    # The fake world leaves RM_GAME_INSTANCES unset, as in a detached shell.
    w.bridge((OTHER, 120, "stevedesktop"), (OTHER, 120, "stevedesktop.b"), machine="stevedesktop")
    r = w.gi("free", RM_HOST="stevedesktop", timeout=120)
    check(r.returncode == 0 and stdout(r) == "Steve3",
          "Steve1 and Steve2 held: Steve3 is free by default: %r %s" % (stdout(r), r.stderr[-200:]))
    w.bridge((OTHER, 120))
    r = w.gi("free", RM_HOST="archmagi", timeout=120)
    check(r.returncode == 0 and stdout(r) == "ArchSmall", "a held by another seat: b is the free game: %r %s" % (stdout(r), r.stderr[-200:]))
    w.bridge((OTHER, 120, "archmagi.b"))
    r = w.gi("free", RM_HOST="archmagi", timeout=120)
    check(r.returncode == 0 and stdout(r) == "ArchBig", "b held: a is free: %r %s" % (stdout(r), r.stderr[-200:]))
    w.bridge((OTHER, 120), (OTHER, 120, "archmagi.b"))
    r = w.gi("free", RM_HOST="archmagi", timeout=120)
    check(r.returncode == G.EX_REFUSED and "ArchBig" in r.stderr and "ArchSmall" in r.stderr and not stdout(r),
          "both held: refused, each game's reason said: %s" % r.stderr[-300:])
    w.bridge()
    r = w.gi("free", "--busy", "a", RM_HOST="archmagi", timeout=120)
    check(r.returncode == 0 and stdout(r) == "ArchSmall", "a live run on a (--busy a): b: %r" % stdout(r))
    r = w.gi("free", RM_HOST="archmagi", RM_GAME_INSTANCES="b", timeout=120)
    check(stdout(r) == "ArchSmall", "RM_GAME_INSTANCES narrows the games: %r" % stdout(r))
    check(F.alive(a) and F.alive(b) and w.kills() == [], "choosing a game stops nothing")

    w.bridge((OTHER, 120, "archmagi.b"))
    r = w.gi("leftovers", RM_HOST="archmagi", timeout=120)
    check(r.returncode == 0 and re.search(r"^ArchBig\s+pid %d" % a, r.stdout, re.M) and not re.search(r"^ArchSmall\s", r.stdout, re.M),
          "leftovers: a is up with nobody on it, b is held so not one: %s" % r.stdout)
    r = w.gi("stop", "--instance", "b", RM_HOST="archmagi", timeout=120)
    check(r.returncode == G.EX_REFUSED and F.alive(b), "the held game b is never stopped")
    r = w.gi("stop", "--instance", "a", RM_HOST="archmagi", timeout=120)
    check(r.returncode == 0 and F.wait_dead(a) and F.alive(b), "the idle leftover a may be stopped; b lives: %s" % r.stderr[-200:])
    # b held by the asker's own window: `bridge idle` reads it as ours (TAKEABLE), and it is still no leftover
    w.bridge(("BENCH", 120, "archmagi.b"))
    r = w.gi("leftovers", RM_HOST="archmagi", timeout=120)
    check(r.returncode == 0 and not re.search(r"^ArchSmall\s", r.stdout, re.M),
          "leftovers: b held by the asker's own window is not one: %s" % r.stdout)
    w.bridge()

    # Every detached run is seat BENCH, so `rimflow bridge idle` reads another BENCH run's hold as "ours" (MEASURED
    # 2026-11-16 23:37 PST: a live BENCH host_guard holder on b, and bridge idle said TAKEABLE). A live holder process
    # that is not this process's own take is someone else's game, whatever its seat.
    a = w.start_a()
    import subprocess
    guard = os.path.join(w.repo, "src/RimMandrake/rimflow/host_guard.py")
    lock_b = os.path.join(w.b_dir, "DRIVER_LOCK.json")
    holder = subprocess.Popen([sys.executable, guard, "run", "--seat", "BENCH", "--for", "another BENCH run drives b",
                               "--", "sleep", "60"], env=dict(w.env, RM_GAME_INSTANCE="b", RM_HOST="archmagi",
                                                              RIMFLOW_DRIVER_LOCK=lock_b),     # as `env b` sets it
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for _ in range(100):
            if os.path.exists(lock_b):
                break
            F.time.sleep(0.05)
        r = w.gi("free", RM_HOST="archmagi", RM_GAME_INSTANCES="b,a", timeout=120)
        check(stdout(r) == "ArchBig", "a live BENCH holder on b: b is not free, though bridge idle calls it ours: %r %s"
              % (stdout(r), r.stderr[-200:]))
        r = w.gi("leftovers", RM_HOST="archmagi", timeout=120)
        check(not re.search(r"^ArchSmall\s", r.stdout, re.M) and re.search(r"^ArchBig\s", r.stdout, re.M),
              "... and no leftover: %s" % r.stdout)
        r = w.gi("stop", "--instance", "b", RM_HOST="archmagi", timeout=120)
        check(r.returncode == G.EX_REFUSED and F.alive(b) and "driver lock is held" in r.stderr,
              "... and stop refuses it, b lives: %s" % r.stderr[-200:])
        r = w.gi("stop", "--instance", "a", RM_HOST="archmagi", timeout=120)
        check(r.returncode == 0 and F.wait_dead(a) and F.alive(b), "control: with b held, the unheld a may still be "
              "stopped, and b lives: %s" % (r.stdout + r.stderr)[-200:])
    finally:
        holder.kill()
        holder.wait()
    w.bridge()


FAKE_BROADCAST = """import json, os, sys
with open(os.environ["FAKE_BROADCAST_LOG"], "a") as f:
    f.write(json.dumps({"sentence": sys.argv[1:], "why": os.environ.get("RIMFLOW_WHY")}) + "\\n")
"""


def game_idle_ok(w):
    """GPT review p2.F9: `./game --idle-ok` read the report-only `bridge idle` and then announced, so another seat could
    take the bridge in the gap. It must TAKE the bridge (`bridge take --idle-ok`) before it acts, and take nothing for
    a refused gate or a typo'd state. The real ./game and real rimflow, in a tree whose broadcast/modlist/zoom are fakes."""
    import json
    t = os.path.join(w.tmp, "gametree")
    utils = os.path.join(t, "src", "RimMandrake", "Utils")
    os.makedirs(utils)
    os.symlink(os.path.join(w.repo, "src", "RimMandrake", "rimflow"), os.path.join(t, "src", "RimMandrake", "rimflow"))
    real_utils = os.path.join(w.repo, "src", "RimMandrake", "Utils")
    fakes = {"broadcast.py": FAKE_BROADCAST, "modlist_swap.py": "print('live currently matches: FULL')\n",
             "zoom_guard.py": "pass\n"}
    for f in os.listdir(real_utils):
        if f.endswith(".py") and f not in fakes:
            os.symlink(os.path.join(real_utils, f), os.path.join(utils, f))
    for f, body in fakes.items():
        with open(os.path.join(utils, f), "w") as fh:
            fh.write(body)
    with open(os.path.join(w.repo, "game")) as fh:
        game = os.path.join(t, "game")
        with open(game, "w") as out:
            out.write(fh.read())
    os.chmod(game, 0o755)
    blog = os.path.join(w.tmp, "broadcast.log")

    def run(*args):
        if os.path.exists(blog):
            os.remove(blog)
        r = w.run([game] + list(args), RM_HOST="archmagi", FAKE_BROADCAST_LOG=blog, timeout=120)
        sent = [json.loads(ln) for ln in open(blog)] if os.path.exists(blog) else []
        shards = os.path.join(w.rf, "events")       # a take lands in its seat's shard, BENCH's written as CONDUCTOR
        files = [w.env["RIMFLOW_LEDGER"]] + ([os.path.join(shards, f) for f in os.listdir(shards)] if os.path.isdir(shards) else [])
        takes = [json.loads(ln) for p in files for ln in open(p) if ln.strip()]
        takes = [e for e in takes if e.get("seat") in ("BENCH", "CONDUCTOR") and e.get("event") == "bridge" and e.get("state") == "taken"]
        return r, sent, takes

    w.bridge((OTHER, 120))
    r, sent, takes = run("--idle-ok", "--why", "restart for the look", "down")
    check(r.returncode == 1 and not sent and not takes and "rimflow bridge idle" in r.stderr,
          "./game --idle-ok with another seat's live hold: refused, nothing announced or taken: %s %s %s" % (r.returncode, sent, r.stderr.strip()[-200:]))
    w.bridge()
    r, sent, takes = run("--idle-ok", "--why", "restart for the look", "bogus")
    check(r.returncode == 2 and not sent and not takes, "./game --idle-ok with a typo'd state takes nothing: %s %s" % (r.returncode, takes))
    w.bridge()
    r, sent, takes = run("--idle-ok", "--why", "restart for the look", "down")
    check(r.returncode == 0 and len(takes) == 1 and takes[0].get("purpose") == "restart for the look",
          "./game --idle-ok on a free bridge TAKES it before acting: %s %s %s" % (r.returncode, takes, (r.stdout + r.stderr).strip()[-200:]))
    check(len(sent) == 1 and sent[0]["sentence"] == ["Game is down"] and (sent[0]["why"] or "").startswith("delegated: restart for the look ["),
          "... then announces, the take's reason on its why: %s" % sent)
    w.bridge()


def whole_repo():
    """No live tool kills by image name again. Prose may name it; a selftest may fake it."""
    import subprocess
    probe = subprocess.run(["git", "-C", F.REPO, "grep", "-c", "RimWorldWin64", "--", "src/RimMandrake/Utils/game_instance.py"],
                           capture_output=True, text=True)
    if probe.returncode != 0:       # the mutant copy has no git; a search that cannot see is not a pass
        return print("UNMEASURED: no git here to search for taskkill /IM")
    out = subprocess.run(["git", "-C", F.REPO, "grep", "-nE", r"taskkill.*/IM.*(RimWorld|GAME)|\"/IM\".*(RimWorld|GAME)", "--", "*.py", "*.sh", "*.ps1"],
                         capture_output=True, text=True).stdout
    bad = [ln for ln in out.splitlines() if not re.search(r"selftest|fake_two_games|^Transient/", ln.split(":")[0])]
    check(not bad, "no live taskkill /IM left: %s" % [b[:120] for b in bad])


SECTIONS = {"names": names, "stop": stop, "blind": blind, "paths": paths, "launch": launch, "rw_game": rw_game, "sites": sites,
            "bridge": bridge, "game_idle_ok": game_idle_ok, "both_orders": both_orders, "free": free}


def name_crosses():
    """Every agent shell of this repo forwards a named game to python.exe (.claude/settings.json env WSLENV carries
    game_instance._WSLENV), so a bare RM_GAME_INSTANCE=b reaches the bridge client, which then uses game b's own port:
    a tool never drives game a because the name stayed behind in WSL (2026-11-20: a game-b proof hit game a)."""
    import json
    top = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    try:
        have = json.load(open(os.path.join(top, ".claude", "settings.json"), encoding="utf-8")).get("env", {}).get("WSLENV", "")
    except (OSError, ValueError) as e:
        check(False, "name_crosses: .claude/settings.json could not be read: %s" % e)
        return
    missing = [v for v in G._WSLENV if v not in have.split(":")]
    check(not missing, "every agent shell forwards the named game to python.exe (settings.json WSLENV lacks %s)" % missing)
    check(G.port("b") != G.BASE_PORT, "a named game's port is never game a's")


def data_root_crosses():
    """The agent shell's WSLENV (.claude/settings.json env) replaces the machine's: SteveDesktop's testcentre_env.sh forwards
    RM_DATA_ROOT/p, and without it every python.exe tool that takes the driver lock (scene.py open, the lock in
    scene_world) died RmDataRootUnset on Steve1 (2026-12-11, RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_FOUR_RUN_TWO):
    Windows python cannot run Lodestar's helper, so it must be handed the data root. A name the WSL shell does not set
    is NOT harmless: it removes python.exe's inherited Windows value (Archmagi, 2026-12-11: python.exe read None and every
    northstar reload died), so rmpaths also reads the user's Windows environment (selftest_rmpaths.py, "windows:")."""
    import json
    top = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    try:
        have = json.load(open(os.path.join(top, ".claude", "settings.json"), encoding="utf-8")).get("env", {}).get("WSLENV", "")
    except (OSError, ValueError) as e:
        check(False, "data_root_crosses: .claude/settings.json could not be read: %s" % e)
        return
    check("RM_DATA_ROOT/p" in have.split(":"), "every agent shell hands python.exe the data root (settings.json WSLENV "
          "lacks RM_DATA_ROOT/p)")
    check("RM_DATA_ROOT/p" in G._WSLENV, "a named game's environment hands python.exe the data root (_WSLENV lacks RM_DATA_ROOT/p)")


def kept_copy_outlives_a():
    """A named game that already holds its own install starts from it while game a's install has no exe (2026-12-03
    13:38 PST: Steam replaced game a's RimWorld 1.6 with 1.7.5028, whose folder holds RimWorld.exe and no
    RimWorldWin64.exe, and ArchSmall's launch was refused although its own 1.6 copy was whole). A first copy still needs
    game a's exe."""
    import tempfile
    tmp = tempfile.mkdtemp(prefix="gi_kept_")
    src, dst = os.path.join(tmp, "a"), os.path.join(tmp, "b", "game")
    os.makedirs(src)
    os.makedirs(dst)
    open(os.path.join(dst, G.GAME_EXE), "w").close()
    # both read the version game b expects (a whole copy has its Version.txt): this test is about the exe. Never a
    # literal: ArchSmall expects 1.6 until its move and Steve2 (RM_HOST=stevedesktop) 1.7 already (2026-12-04)
    import game_version
    want = game_version.expected_for(G._n("b"))
    for d in (src, dst):
        with open(os.path.join(d, "Version.txt"), "w") as f:
            f.write("%s.9999 rev1\n" % want)
    keep = G.game_dir
    G.game_dir = lambda name=None: dst
    try:
        try:
            where, gained = G.install("b", source=src, copier=lambda *a: None)
            check(where == dst and gained == [], "a kept copy starts while game a has no exe (got %s, %s)" % (where, gained))
        except Exception as e:  # noqa: BLE001
            check(False, "a kept copy starts while game a has no exe: refused %s" % e)
        os.remove(os.path.join(dst, G.GAME_EXE))
        try:
            G.install("b", source=src, copier=lambda *a: None)
            check(False, "a first copy from a game a with no exe is refused")
        except G.InstanceError:
            pass
    finally:
        G.game_dir = keep


def lost_wsl_start_is_no_copy_and_no_list():
    """Under load WSL starts no Windows program at all and answers exit 1 with "UtilAcceptVsock" (Guardian, 2026-12-23 7:37 PM
    PST: a robocopy that never ran read as its own exit 1, "files were copied", and SteveH1's install had no Mods folder).
    A copy and a process list, which are safe to ask again, are asked again; a copy that never ran is a failure."""
    class R:
        def __init__(self, rc, out="", err=""):
            self.returncode, self.stdout, self.stderr = rc, out, err
    lost = R(1, err="<3>WSL (343484 - ) ERROR: UtilAcceptVsock:281: accept4 failed 110\n")
    calls = []

    def runs(*answers):
        left = list(answers)
        calls.clear()

        def run(argv, timeout=60):
            calls.append(argv)
            return left.pop(0) if len(left) > 1 else left[0]
        return run
    keep, keep_s = G._run, getattr(G, "LOST_START_WAIT_S", 0)
    G.LOST_START_WAIT_S = 0
    try:
        G._run = runs(lost, R(1, out="   Files :  3  3  0  0  0  0\n"))
        check(G._copy_tree("/mnt/d/a", "/mnt/d/b") == 1 and len(calls) == 2, "a copy that WSL never started runs again (%d calls)" % len(calls))
        G._run = runs(lost)
        try:
            G._copy_tree("/mnt/d/a", "/mnt/d/b")
            check(False, "a copy that never ran is no success")
        except G.InstanceError as e:
            check("UtilAcceptVsock" in str(e), "a copy that never ran is a failure that names its cause: %s" % e)
        moved = R(9, out="   Dirs :  10844  10843  0  0  1  0\n")      # a run changed Steve1's Mods under the copy (9:15 PM)
        G._run = runs(moved, R(1, out="ok"))
        try:
            check(G._copy_tree("/mnt/d/a", "/mnt/d/b") == 1 and len(calls) == 2, "a source that changed under the copy gets a second pass")
        except G.InstanceError as e:
            check(False, "a source that changed under the copy gets a second pass: %s" % str(e)[:120])
        G._run = runs(moved)
        try:
            G._copy_tree("/mnt/d/a", "/mnt/d/b")
            check(False, "a second pass that also fails is a failure")
        except G.InstanceError:
            check(len(calls) == 2, "a second pass that also fails is a failure, with no third (%d calls)" % len(calls))
        G._run = runs(moved, lost)
        try:
            G._copy_tree("/mnt/d/a", "/mnt/d/b")
            check(False, "a second pass that WSL never started is no success")
        except G.InstanceError as e:
            check("UtilAcceptVsock" in str(e), "a second pass that WSL never started fails naming its cause: %s" % e)
        G._run = runs(lost, R(0, out=G.LIST_OK + "\n"))
        try:
            check(G.games() == [] and len(calls) == 2, "a process list that WSL never started is asked again (%d calls)" % len(calls))
        except G.Blind as e:
            check(False, "a process list that WSL never started is asked again: %s" % e)
        G._run = runs(lost)
        try:
            G.games()
            check(False, "a process list that WSL never started is Blind, never empty")
        except G.Blind:
            check(len(calls) >= 2, "a process list that WSL never started is Blind after retrying (%d calls)" % len(calls))
        except G.InstanceError as e:
            check(False, "a process list that WSL never started must raise Blind, not InstanceError: %s" % e)
    finally:
        G._run, G.LOST_START_WAIT_S = keep, keep_s


def one_seven_exe_seen():
    """RimWorld 1.7 (Waylith; ArchBig reads 1.7.5028 since 2026-12-03 13:38 PST) runs as RimWorld.exe, and its folder
    holds no RimWorldWin64.exe. A list of RimWorldWin64.exe alone never saw the 1.7 game, so a launch read "no game a
    process" and a stop read "no game". The list names both, and a direct start uses the exe that the folder holds."""
    import tempfile

    class R:
        returncode, stderr = 0, ""
    keep_ps = G._ps
    line = '4321|1796339000000|"C:\\Program Files (x86)\\Steam\\steamapps\\common\\RimWorld\\RimWorld.exe"\n'

    def fake(script, timeout=60):
        r = R()
        r.stdout = (line if "Name=''RimWorld.exe''" in script else "") + G.LIST_OK + "\n"
        return r
    G._ps = fake
    try:
        got = G.pid("a")
        check(got == 4321, "a 1.7 game (RimWorld.exe) is game a's process (pid %s)" % got)
    except Exception as e:  # noqa: BLE001
        check(False, "a 1.7 game (RimWorld.exe) is game a's process: %s" % e)
    finally:
        G._ps = keep_ps
    tmp = tempfile.mkdtemp(prefix="gi_17_")
    open(os.path.join(tmp, "RimWorld.exe"), "w").close()
    exe = getattr(G, "exe_in", lambda d: G.GAME_EXE)(tmp)
    check(exe == "RimWorld.exe", "a direct start in a 1.7 folder starts RimWorld.exe (got %s)" % exe)
    open(os.path.join(tmp, "RimWorldWin64.exe"), "w").close()
    exe = getattr(G, "exe_in", lambda d: None)(tmp)
    check(exe == "RimWorldWin64.exe", "a 1.6 folder still starts RimWorldWin64.exe (got %s)" % exe)


def main():
    only = [s for s in os.environ.get("GI_ONLY", "").split(",") if s]
    check(os.path.dirname(os.path.abspath(G.__file__)) == HERE and os.path.dirname(os.path.abspath(F.__file__)) == HERE, "tests the copy beside it")
    if not only or "name_crosses" in only:
        name_crosses()
    if not only or "data_root" in only:
        data_root_crosses()
    if not only or "owners" in only:
        owners()
    if not only or "repo" in only:
        whole_repo()
    if not only or "kept_copy" in only:
        kept_copy_outlives_a()
    if not only or "lost_start" in only:
        lost_wsl_start_is_no_copy_and_no_list()
    if not only or "one_seven" in only:
        one_seven_exe_seen()
    if not only or "sizes" in only:
        sizes_unit()
    w = F.World(F.REPO)
    os.environ.update({k: v for k, v in w.env.items() if k in ("RM_INSTANCES_ROOT",)})
    try:
        for name, fn in SECTIONS.items():
            if not only or name in only:
                print("-- " + name)
                fn(w)
                w.clear()
    finally:
        w.close()
    print("%s selftest_game_instance: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
