#!/usr/bin/env python3
"""fake_two_games.py - a machine with RimWorlds on it and no Windows, for the second-game selftests.

Fake games are real Linux processes, so "the other game lives" is a fact about a process, not about a mock. Shims named
powershell.exe, taskkill.exe and tasklist.exe go FIRST on PATH: they list, stop and start only those processes. The
taskkill shim does what the real one does, /IM takes every game, so a site that regresses to killing by name really does
take both. It refuses any pid that is not a fake game, and World() asserts its shims resolve before anything runs: a Linux
pid handed to the real taskkill could name an unrelated Windows process.
"""
import json
import os
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

FAKE_GAME = r'''#!/usr/bin/env python3
# A game: writes its bridge line to -logfile, records the environment it got, sleeps. --ignore-term survives a graceful stop;
# --linger takes 1.5 s to close after one.
import json, os, signal, sys, time
a = sys.argv[1:]
if "--ignore-term" in a:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
if "--linger" in a:              # a real game takes seconds to close after a graceful stop
    signal.signal(signal.SIGTERM, lambda *_: (time.sleep(1.5), sys.exit(0)))
if "-logfile" in a and os.environ.get("FAKE_IGNORE_LOGFILE"):   # 1.7: -logfile is ignored, the log is the user's default
    _d = os.path.join(os.environ["FAKE_IGNORE_LOGFILE"], "Logs")
    os.makedirs(_d, exist_ok=True)
    with open(os.path.join(_d, "Player.log"), "a") as f:
        p = os.environ.get("FAKE_GAME_PORT") or os.environ.get("GABP_SERVER_PORT")
        f.write("[RimBridge] %s\n" % (("GABP server connected to GABS on port %s" % p) if p else "Failed to start server"))
elif "-logfile" in a:
    with open(a[a.index("-logfile") + 1].replace("\\", "/"), "w") as f:
        p = os.environ.get("FAKE_GAME_PORT") or os.environ.get("GABP_SERVER_PORT")
        f.write("[RimBridge] %s\n" % (("GABP server connected to GABS on port %s" % p) if p else "Failed to start server"))
for x in a:
    if x.startswith("-savedatafolder="):
        with open(os.path.join(x.split("=", 1)[1], "game_saw.json"), "w") as f:
            json.dump({"argv": a, "port": os.environ.get("GABP_SERVER_PORT"), "token": os.environ.get("GABP_TOKEN")}, f)
# game a (no -savedatafolder, no -logfile): Unity's own log in LocalLow, rotated to Player-prev.log, the standalone port
# line and a token unless a GABP pair leaked into its environment; what it saw goes to a_saw.json beside the log
if not any(x.startswith("-savedatafolder=") for x in a) and "-logfile" not in a and os.environ.get("FAKE_A_LOGDIR"):
    d = os.path.join(os.environ["FAKE_A_LOGDIR"], os.environ.get("FAKE_A_LOG_SUB", ""))   # 1.7 writes Logs\Player.log
    os.makedirs(d, exist_ok=True)
    log = os.path.join(d, "Player.log")
    if os.path.exists(log):
        os.replace(log, os.path.join(d, "Player-prev.log"))
    p = os.environ.get("GABP_SERVER_PORT")
    with open(log, "w") as f:
        f.write(("[RimBridge] GABP server connected to GABS on port %s\n" % p) if p else
                "[RimBridge] GABP server running standalone on port 5174\n[RimBridge] Bridge token: faketoken\n")
    with open(os.path.join(d, "a_saw.json"), "w") as f:
        json.dump({"argv": [x for x in a if x not in ("--ignore-term", "--linger")], "port": p, "token": os.environ.get("GABP_TOKEN")}, f)
time.sleep(600)
'''

SHIM_LIB = r'''
import os, re, signal, subprocess, sys
FAKE = os.environ["FAKE_GAME_SCRIPT"]
def games():
    out = []
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open("/proc/%s/cmdline" % d, "rb") as f:
                    argv = f.read().decode("utf-8", "replace").split("\0")[:-1]
            except OSError:
                continue
            if len(argv) >= 2 and argv[1] == FAKE:
                out.append((int(d), argv[2:]))
    return sorted(out)
def log(line):
    with open(os.environ["FAKE_KILL_LOG"], "a") as f:
        f.write(line + "\n")
def start_ms(pid):
    with open("/proc/%d/stat" % pid) as f:
        ticks = int(f.read().rsplit(")", 1)[1].split()[19])
    with open("/proc/stat") as f:
        btime = [int(ln.split()[1]) for ln in f if ln.startswith("btime")][0]
    return int((btime + ticks / os.sysconf("SC_CLK_TCK")) * 1000)
def steam(url):
    # Steam as measured on Archmagi 2026-11-16 (its console_log.txt): while a game it counts for app 294100 lives (a game
    # it started, or a direct game that joined it through steam_appid.txt), rungameid answers WaitingPrevProcess, then
    # Completed, and starts nothing. Otherwise it creates the game with his launch options and logs "Game process added".
    # FAKE_STEAM=lets starts it anyway (a game Steam does not count); FAKE_STEAM=mute writes nothing and starts nothing.
    import time as _t
    mode = os.environ.get("FAKE_STEAM", "")
    if "rungameid/294100" not in url or mode == "mute":
        return
    path = os.path.join(os.path.dirname(os.environ["RM_STEAMAPPS"]), "logs", "console_log.txt")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    def say(text):
        with open(path, "a") as f:
            f.write("[%s] %s\n" % (_t.strftime("%Y-%m-%d %H:%M:%S"), text))
    act = "GameAction [AppID 294100, ActionID 9] : LaunchApp changed task to %s with \"\""
    say('ExecuteSteamURL: "%s"' % url)
    say(act % "CheckShaderDepotManifest")
    if games() and mode != "lets":
        say(act % "WaitingPrevProcess")
        say(act % "Completed")
        return
    say(act % "CreatingProcess")
    flags = os.environ.get("FAKE_STEAM_FLAGS", "-disable-compute-shaders").split()
    env = {k: v for k, v in os.environ.items() if not k.startswith("GABP_")}     # the game gets Steam's environment
    p = subprocess.Popen([sys.executable, FAKE] + flags, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    say('Game process added : AppID 294100 ""C:\\Game\\RimWorldWin64.exe" %s", ProcID %d, IP 0.0.0.0:0'
        % (" ".join(flags), p.pid))
    say(act % "Completed")
'''

POWERSHELL = "#!/usr/bin/env python3\n" + SHIM_LIB + r"""
script = sys.argv[-1]
mode = os.environ.get("FAKE_PS_MODE", "")
log("PS " + script.replace("\n", " "))
if mode == "fail":
    sys.stderr.write("fake powershell: failed\n"); sys.exit(1)
if mode == "silent":
    sys.exit(0)
m = re.search(r"Get-Process -Id (\d+)", script)
if "SESSION-OK" in script:
    sess = os.environ.get("FAKE_PS_SESSION", "1|False")
    if sess == "fail":
        sys.stderr.write("fake powershell: session query failed\n"); sys.exit(1)
    elif sess == "no_marker":
        print("SESSION|1|False")
    elif sess == "bad_line":
        print("GARBAGE")
        print("SESSION-OK")
    else:
        print("SESSION|%s" % sess)
        print("SESSION-OK")
elif "Filter 'Name=''RimWorldWin64.exe'''" in script or "Filter 'Name=''" in script:
    for pid, argv in games():
        if mode == "unreadable_session0":
            print("%d|%d|s0|" % (pid, start_ms(pid)))
        elif mode == "unreadable":
            print("%d|%d|" % (pid, start_ms(pid)))
        else:
            cmd = ' '.join(['"C:\\Game\\RimWorldWin64.exe"'] + [a for a in argv if a not in ("--ignore-term", "--linger")])
            print("%d|%d|s1|%s" % (pid, start_ms(pid), cmd))
    print("GAME-LIST-OK")
elif "Get-NetTCPConnection" in script:
    wanted = re.search(r"LocalPort (\d+)", script).group(1)
    for pid, argv in games():
        if any(a.startswith("-savedatafolder=") for a in argv) == (wanted != "5174"):
            print(pid)
elif "Get-Process steam" in script:
    if os.environ.get("FAKE_STEAM_BLIND"):      # the WSL link is down: powershell.exe never ran
        sys.exit(1)
    if not os.environ.get("FAKE_NO_STEAM"):
        print(4242)
    print("GAME-LIST-OK")
elif "Start-Process 'steam://" in script:
    log("START " + script)
    steam(re.search(r"'(steam://[^']*)'", script).group(1))
elif "Start-Process" in script or "-MethodName Create" in script:
    log("START " + script)
    env = dict(os.environ)
    for k in re.findall(r"Remove-Item[^;]*?Env:(\w+)", script) + re.findall(r",Env:(\w+)", script):
        env.pop(k, None)
    for k, v in re.findall(r"\$env:(\w+)='([^']*)'", script):
        env[k] = v
    if "-MethodName Create" in script:      # launch_behind.start_script: a WMI start with its own environment block
        drop = re.search(r"@\(([^)]*)\) -notcontains", script).group(1)
        for k in re.findall(r"'(\w+)'", drop):
            env.pop(k, None)
        for k, v in re.findall(r"'(\w+)=([^']*)'", script[script.index("+ @("):script.index("$su")]):
            env[k] = v
        cl = script[script.index("CommandLine=(") + 13:script.index("); CurrentDirectory")]
        args = re.findall(r"'([^']*)'", cl)[1:]
        args = [a for a in args if a != " "]
    else:
        args = re.findall(r"'([^']*)'", script[script.index("-ArgumentList"):]) if "-ArgumentList" in script else []
    subprocess.Popen([sys.executable, FAKE] + args, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
elif m:
    alive = [p for p, _ in games() if p == int(m.group(1))]
    print(os.environ.get("FAKE_PS_PROCESS_REPLY", "PROCESS %d" % alive[0]) if alive else "")
elif "Get-CimInstance Win32_Process -Filter 'ProcessId=" in script:
    print("fake cmdline")
else:
    print(os.environ.get("FAKE_PS_REPLY", ""))
"""

TASKKILL = "#!/usr/bin/env python3\n" + SHIM_LIB + r'''
a = sys.argv[1:]
log("taskkill " + " ".join(a))
sig = signal.SIGKILL if "/F" in a else signal.SIGTERM
live = [p for p, _ in games()]
if "/IM" in a:
    targets = live
elif "/PID" in a:
    want = int(a[a.index("/PID") + 1])
    if want not in live:
        sys.stderr.write("fake taskkill: pid %d is no fake game\n" % want); sys.exit(128)
    targets = [want]
else:
    sys.exit(1)
for p in targets:
    os.kill(p, sig)
'''

CMD = "#!/usr/bin/env python3\n" + SHIM_LIB + r'''
log("cmd " + " ".join(sys.argv[1:]))
for x in sys.argv[1:]:
    if x.startswith("steam://"):
        steam(x)
'''

PYTHON_EXE = "#!/bin/sh\necho pong\n"

# robocopy: src dst [file ...] | /E, then flags. Copies with shutil, as the real one adds and updates, never deletes; exit 1
# is "files copied" (0-7 is success). It writes only where it is told: game_instance.install's own refusal is what keeps
# it out of game a's folder, and the selftest checks that.
ROBOCOPY = "#!/usr/bin/env python3\n" + SHIM_LIB + r'''
import shutil
a = [x for x in sys.argv[1:] if not re.fullmatch(r"/[A-Z]+(:\S*)?", x)]     # flags; a Linux path starts with / too
log("robocopy " + " ".join(sys.argv[1:]))
src, dst, files = a[0], a[1], a[2:]
os.makedirs(dst, exist_ok=True)
if files:
    for f in files:
        shutil.copyfile(os.path.join(src, f), os.path.join(dst, f))
elif "/E" in sys.argv:
    shutil.copytree(src, dst, dirs_exist_ok=True)
sys.exit(1)
'''

TASKLIST = "#!/usr/bin/env python3\n" + SHIM_LIB + r'''
live = games()
for p, _ in live:
    print('"RimWorldWin64.exe","%d","Console","1","1,000 K"' % p)
if not live:
    print("INFO: No tasks are running which match the specified criteria.")
'''


class World:
    """One temp machine: shims on PATH, game a's folder, an instances root, a game install with steam_appid.txt."""

    def __init__(self, repo=REPO):
        self.repo = repo
        self.tmp = tempfile.mkdtemp(prefix="fake_two_games_")
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        self.game_script = os.path.join(self.tmp, "fake_game.py")
        with open(self.game_script, "w") as f:
            f.write(FAKE_GAME)
        for name, body in (("powershell.exe", POWERSHELL), ("taskkill.exe", TASKKILL), ("tasklist.exe", TASKLIST),
                           ("cmd.exe", CMD), ("python.exe", PYTHON_EXE), ("robocopy.exe", ROBOCOPY)):
            p = os.path.join(self.bin, name)
            with open(p, "w") as f:
                f.write(body)
            os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)
        self.kill_log = os.path.join(self.tmp, "kills.log")
        self.a_dir = os.path.join(self.tmp, "a_data")
        self.root = os.path.join(self.tmp, "instances")
        self.b_dir = os.path.join(self.root, "b")
        self.steamapps = os.path.join(self.tmp, "steamapps")
        self.game_dir = os.path.join(self.steamapps, "common", "RimWorld")
        os.makedirs(os.path.join(self.a_dir, "Config"))
        os.makedirs(self.game_dir)
        with open(os.path.join(self.game_dir, "steam_appid.txt"), "w") as f:
            f.write("294100")
        # game a's install as game_instance.install copies it into a named game's own folder
        os.makedirs(os.path.join(self.game_dir, "Mods", "SomeLib"))
        os.makedirs(os.path.join(self.game_dir, "BridgeTools", "JawaBench"))
        # a real install has a Data folder: without it game_paths.GAME_DATA refuses the fake install that reads the
        # version our work expects, and every tool that imports GAME_DATA (modset_builder) dies at import
        os.makedirs(os.path.join(self.game_dir, "Data", "Core"))
        for rel in ("RimWorldWin64.exe", "Version.txt", os.path.join("Mods", "SomeLib", "About.xml")):
            with open(os.path.join(self.game_dir, rel), "w") as f:
                # Version.txt reads the version our work expects: launch and install read it (game_version.py)
                f.write("1.6.4871 rev590\n" if rel == "Version.txt" else "fake")
        self.version_setting = os.path.join(self.tmp, "version_setting.props")
        with open(self.version_setting, "w") as f:
            f.write("<Project><PropertyGroup><RimWorldExpectedVersion>1.6</RimWorldExpectedVersion>"
                    "<RimWorldReferenceVersion>1.6</RimWorldReferenceVersion></PropertyGroup></Project>\n")
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("GABP_", "RM_GAME_", "RIMFLOW_", "RM_HOST", "WSLENV"))}
        self.env.update(PATH=self.bin + os.pathsep + os.environ["PATH"], RM_INSTANCES_ROOT=self.root,
                        RM_STEAMAPPS=self.steamapps, RM_GAME_USERDATA=self.a_dir, RM_GAME_LOGDIR=self.a_dir,
                        # game a's LocalLow is the fake one: log_route.shared_root() (its Logs junction and start-window
                        # lock) reads it, and the machine's real one held every fake 1.7 start (2026-12-05)
                        RM_GAME_A_USERDATA=self.a_dir,
                        FAKE_GAME_SCRIPT=self.game_script, FAKE_KILL_LOG=self.kill_log, PYTHONDONTWRITEBYTECODE="1",
                        FAKE_A_LOGDIR=self.a_dir,
                        RM_DATA_ROOT=os.path.join(self.tmp, "data"),
                        # the version guard (game_version.py) reads no exception, backup or cache of this machine
                        RM_GAME_VERSIONS_FILE=os.path.join(self.tmp, "game_versions.json"),
                        # the fake installs are 1.6 (RimWorldWin64.exe, Version.txt above): the fake machine's own
                        # setting says so, whatever the repo's games run (1.7 since 2026-12-04)
                        RM_RIMWORLD_VERSION_FILE=self.version_setting,
                        RM_GAME_BACKUPS_ROOT=os.path.join(self.tmp, "storage"),
                        RM_GAME_VERSION_CACHE=os.path.join(self.tmp, "workshop_check.json"),
                        # a fake machine has no audio devices: rw_game.sh's audio route step (game_audio_route.ps1) is off;
                        # selftest_rw_game_audio_route.py tests that step
                        RW_GAME_AUDIO_TO="")
        # rimflow's bridge on throwaway state: game_instance.stop asks `rimflow bridge idle` before any signal, and a
        # fake machine must never read (or let a live visit decide) the clone's own ledger, lock or BRIDGE mirror
        self.rf = os.path.join(self.tmp, "rimflow")
        os.makedirs(os.path.join(self.rf, "items"))
        os.makedirs(os.path.join(self.rf, "chat"))
        open(os.path.join(self.rf, "events.jsonl"), "w").close()
        for k in ("AGENT_SEAT", "CLAUDE_SESSION_ID", "CLAUDECODE", "RM_ROLE_UNIT"):
            self.env.pop(k, None)
        self.env.update(RIMFLOW_LEDGER=os.path.join(self.rf, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(self.rf, "items"),
                        RIMFLOW_SEAT="BENCH",
                        RIMFLOW_OWNER_CHAT_DIRS=os.path.join(self.rf, "chat"), RIMFLOW_OWNER_TERMINAL="0",
                        RIMFLOW_OWNER_ACT_STAMP=os.path.join(self.rf, "OWNER_LAST_ACT.json"),
                        RIMFLOW_DISPATCH_LOCK=os.path.join(self.rf, "dispatch.lock"),
                        RIMFLOW_BRIDGE_LOCK=os.path.join(self.rf, "bridge.lock"),
                        RIMFLOW_DRIVER_LOCK=os.path.join(self.rf, "DRIVER_LOCK.json"))
        for tool in ("powershell.exe", "taskkill.exe", "tasklist.exe", "cmd.exe", "python.exe", "robocopy.exe"):
            found = shutil.which(tool, path=self.env["PATH"])
            assert found and found.startswith(self.bin), "the %s shim does not resolve first: %s" % (tool, found)
        self.children = []

    def start(self, *args):
        p = subprocess.Popen([sys.executable, self.game_script] + list(args), stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.children.append(p)
        for _ in range(100):      # the shim lists /proc: wait until the fake game is really there
            if alive(p.pid):
                return p.pid
            time.sleep(0.02)
        raise AssertionError("fake game did not start")

    def start_a(self):
        return self.start("-disable-compute-shaders")

    def start_b(self):
        os.makedirs(self.b_dir, exist_ok=True)
        return self.start("-savedatafolder=" + self.b_dir)

    def run(self, argv, instance=None, timeout=60, cwd=None, **extra):
        env = dict(self.env, **extra)
        if instance:
            env["RM_GAME_INSTANCE"] = instance
            if instance != "a" and "RIMFLOW_DRIVER_LOCK" in env:     # as `game_instance.py env b` exports it
                env["RIMFLOW_DRIVER_LOCK"] = os.path.join(self.root, instance, "DRIVER_LOCK.json")
        # A command that outlasts its timeout is a failed check (rc 124, the cause in stderr), not a crash of the selftest:
        # a planted fault that makes `rw_game.sh up` hang must end on a FAIL line, the only verdict that counts as a kill.
        try:
            return subprocess.run(argv, env=env, capture_output=True, text=True, timeout=timeout, cwd=cwd or self.tmp,
                                  stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired as e:
            def _text(b):
                return b.decode("utf-8", "replace") if isinstance(b, bytes) else (b or "")
            return subprocess.CompletedProcess(argv, 124, _text(e.stdout),
                                               _text(e.stderr) + "timed out after %s s" % timeout)

    def gi(self, *args, instance=None, **extra):
        return self.run([sys.executable, os.path.join(self.repo, "src/RimMandrake/Utils/game_instance.py")] + list(args),
                        instance=instance, **extra)

    def py(self, code, instance=None, **extra):
        """Run code with Utils and rimflow importable -> CompletedProcess; the code's last stdout line is its answer."""
        head = ("import sys; sys.path[:0] = [%r, %r, %r]\n"
                % (os.path.join(self.repo, "src/RimMandrake/Utils"), os.path.join(self.repo, "src/RimMandrake/rimflow"),
                   os.path.join(self.repo, "src/RimMandrake")))
        return self.run([sys.executable, "-c", head + code], instance=instance, **extra)

    def kills(self):
        try:
            with open(self.kill_log) as f:
                return [ln.strip() for ln in f if ln.startswith("taskkill")]
        except OSError:
            return []

    def log_lines(self, prefix):
        try:
            with open(self.kill_log) as f:
                return [ln.strip() for ln in f if ln.startswith(prefix)]
        except OSError:
            return []

    def bridge(self, *holds, machine="archmagi"):
        """The fake machine's ledger is exactly these bridge takes: (seat, age_s[, host]) each, oldest first. Also emptied of
        his interaction sources, so an OWNER hold is judged by its own age alone unless a test adds one."""
        with open(self.env["RIMFLOW_LEDGER"], "w") as f:
            for seat, age_s, *host in holds:
                t = time.time() - age_s
                ev = {"seat": seat, "event": "bridge", "state": "taken", "purpose": "fake hold",
                      "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)), "tsn": int(t * 1e9)}
                ev.update({"host": host[0]} if host else {})
                f.write(json.dumps(ev) + "\n")
        for p in (self.env["RIMFLOW_DRIVER_LOCK"], self.env["RIMFLOW_OWNER_ACT_STAMP"],
                  os.path.join(self.rf, "events"),                                         # a take's shard
                  os.path.join(self.b_dir, "DRIVER_LOCK.json")):
            if os.path.isdir(p):
                shutil.rmtree(p)
            elif os.path.exists(p):
                os.remove(p)
        self.plant_locks(holds, machine)

    def plant_locks(self, holds, machine="archmagi"):
        """Each hold also in the game's lock, the one record of who drives a game (game_lock.py), as a live take leaves
        it: a fresh hold by a live process (a sleeper; this env's own seat's is this env's process, RM_DRIVER_PID), a
        hold 45+ min old by a process that has ended, his OWNER hold by his `bridge take`, which exits at once. Only the
        holds of `machine`'s own games: another machine's lock is not on this one."""
        self.env.pop("RM_DRIVER_PID", None)
        for p in getattr(self, "_holders", []):
            if p.poll() is None:
                p.kill()
                p.wait()
        self._holders = []
        boot = open("/proc/sys/kernel/random/boot_id").read().strip()
        tick = os.sysconf("SC_CLK_TCK")
        for seat, age_s, *host in holds:
            hk = (host[0] if host else "archmagi").lower()
            m, _dot, inst = hk.partition(".")
            if m != machine:
                continue
            path = os.path.join(self.b_dir, "DRIVER_LOCK.json") if inst == "b" else self.env["RIMFLOW_DRIVER_LOCK"]
            if seat != "OWNER" and age_s < 45 * 60:
                proc = subprocess.Popen(["sleep", "600"])
                self._holders.append(proc)
                import atexit
                atexit.register(proc.kill)              # a selftest that ends early leaves no sleeper behind
                with open("/proc/%d/stat" % proc.pid) as f:
                    start = round(int(f.read().rsplit(")", 1)[1].split()[19]) / tick, 2)
                pid = proc.pid
                if seat == self.env.get("RIMFLOW_SEAT"):
                    self.env["RM_DRIVER_PID"] = str(pid)
            else:
                ended = subprocess.Popen(["true"])
                ended.wait()
                pid, start = ended.pid, 1.0
            t = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - age_s))
            with open(path, "w") as f:
                json.dump({"seat": seat, "purpose": "fake hold", "acquired": t, "heartbeat": t, "generation": 1,
                           "identity": {"pid": pid, "start": start, "boot_id": boot, "platform": "wsl",
                                        "host": socket.gethostname()}}, f)

    def clear(self):
        """Every fake game down, by pid, whoever started it; the kill log emptied."""
        for pid in list_fakes(self.game_script):
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        for p in self.children:
            p.wait(timeout=10)
        self.children = []
        for _ in range(200):
            if not list_fakes(self.game_script):
                break
            time.sleep(0.02)
        if os.path.exists(self.kill_log):
            os.remove(self.kill_log)

    def saw(self):
        with open(os.path.join(self.b_dir, "game_saw.json")) as f:
            return json.load(f)

    def a_saw(self):
        """What the last game a saw (argv, port, token), or None when none started."""
        try:
            with open(os.path.join(self.a_dir, self.env.get("FAKE_A_LOG_SUB", ""), "a_saw.json")) as f:
                return json.load(f)
        except OSError:
            return None

    def steam_log(self):
        try:
            with open(os.path.join(self.tmp, "logs", "console_log.txt")) as f:
                return f.read()
        except OSError:
            return ""

    def close(self):
        self.clear()
        shutil.rmtree(self.tmp, ignore_errors=True)


def alive(pid):
    """A live process; a zombie's /proc/<pid>/cmdline reads empty."""
    try:
        with open("/proc/%d/cmdline" % pid, "rb") as f:
            return bool(f.read())
    except OSError:
        return False


def wait_dead(pid, s=5.0):
    t0 = time.time()
    while alive(pid) and time.time() - t0 < s:
        time.sleep(0.02)
    return not alive(pid)


def list_fakes(script):
    out = []
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open("/proc/%s/cmdline" % d, "rb") as f:
                    argv = f.read().split(b"\0")
            except OSError:
                continue
            if len(argv) >= 2 and argv[1].decode("utf-8", "replace") == script:
                out.append(int(d))
    return out
