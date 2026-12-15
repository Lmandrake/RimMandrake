#!/usr/bin/env python3
"""selftest_game_version_guard.py - the RimWorld version guard (design/specs/2026-12-03-game-version-guard/boundary.md).

One section per promise of the page, named as the promise. Fake installs and fake games (fake_two_games.py); no game,
no Steam. The MSBuild probe evaluates the real props with fake installs; with no MSBuild that runs it says
COULD NOT LOOK. Exit 0 PASS; 1 FAIL; unmeasured_exit.UNMEASURED_RC (75) with the unmeasured phrase when no check failed
and one or more could not look (UNMEASURED to the runner, the door and the tip check, never a pass).
"""
import contextlib
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import fake_two_games as F  # noqa: E402
import game_instance as G  # noqa: E402
import unmeasured_exit as UE  # noqa: E402

FAILS = []
UNREAD = []   # checks that could not take their reading: printed and counted, never a FAIL and never a silent pass
OLD, NEW = "1.6.4871 rev590\n", "1.7.5028 rev893\n"


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def _gv():
    try:
        import game_version
        return game_version
    except ImportError as e:
        check(False, "game_version.py imports (%s)" % e)
        return None


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def t_the_expected_version_is_one_setting(tmp):
    GV = _gv()
    if not GV:
        return
    _write(os.path.join(tmp, "p.props"), "<Project><PropertyGroup><RimWorldExpectedVersion Condition=\"x\">1.6"
                                         "</RimWorldExpectedVersion></PropertyGroup></Project>")
    real = GV.expected(os.path.join(F.REPO, "src", "Directory.Build.props"))
    check(re.match(r"^\d+\.\d+$", real or "") is not None, "the repo's props name one major.minor: %r" % real)
    check(real == "1.7", "the games run 1.7 since 2026-12-04 (RIMMANDRAKE_PLAN_CUTOVER_ALL_GAMES_TO_ONE_SEVEN_HE_SEES_"
                         "NO_NEED_FOR_ONE_SIX): %r" % real)
    ref = getattr(GV, "reference", None)
    try:
        got = ref(os.path.join(F.REPO, "src", "Directory.Build.props")) if ref else None
    except GV.CouldNotLook as e:
        got = "could not look: %s" % e
    check(got == "1.6", "the mods still compile against 1.6, a setting apart from the games' (strategy §6): %r" % got)
    if ref:
        both = os.path.join(tmp, "both.props")
        _write(both, "<Project><RimWorldExpectedVersion>1.7</RimWorldExpectedVersion>"
                     "<RimWorldReferenceVersion>1.6</RimWorldReferenceVersion></Project>")
        check(GV.expected(both) == "1.7" and ref(both) == "1.6", "each element is read apart")
        try:
            r = ref(os.path.join(tmp, "p.props"))
            check(False, "a props file with no RimWorldReferenceVersion is could-not-look, never a default (got %r)" % r)
        except GV.CouldNotLook:
            check(True, "a props file with no RimWorldReferenceVersion is could-not-look, never a default")
    props = os.path.join(tmp, "p.props")
    check(GV.expected(props) == "1.6", "a props file's element is read")
    for name, text in (("absent", None), ("empty", ""), ("words", "one point six\n"),
                       ("no element", "<Project></Project>"),
                       ("two elements", "<Project><RimWorldExpectedVersion>1.6</RimWorldExpectedVersion>"
                                        "<RimWorldExpectedVersion>1.7</RimWorldExpectedVersion></Project>")):
        p = os.path.join(tmp, "bad_" + name.replace(" ", "_"))
        if text is not None:
            _write(p, text)
        try:
            got = GV.expected(p)
            check(False, "a setting %s is could-not-look, never a default (got %r)" % (name, got))
        except GV.CouldNotLook:
            check(True, "a setting %s is could-not-look, never a default" % name)


def t_a_launch_of_a_game_of_another_version_is_refused(w):
    _write(os.path.join(w.game_dir, "Version.txt"), NEW)
    r = w.gi("launch", "a")
    check(r.returncode == G.EX_REFUSED and "1.7.5028" in r.stderr and "1.6" in r.stderr and "RimWorldExpectedVersion" in r.stderr,
          "launch a of a 1.7 install refuses, naming both versions and the setting (rc %s: %s)" % (r.returncode, r.stderr.strip()[-300:]))
    check("change RimWorldExpectedVersion in src/Directory.Build.props" in r.stderr,
          "launch refusal offers changing the project version setting")
    check(w.gi("pid", "a").stdout.strip() == "" and w.log_lines("cmd") == [], "the refused launch of a started nothing")
    # the named game: its own copy reads 1.7 (game a's stays 1.6)
    _write(os.path.join(w.game_dir, "Version.txt"), OLD)
    bgame = os.path.join(w.b_dir, "game")
    r = w.gi("install", "b")
    _write(os.path.join(bgame, "Version.txt"), NEW)
    r = w.gi("launch", "b")
    check(r.returncode == G.EX_REFUSED and "1.7.5028" in r.stderr and w.gi("pid", "b").stdout.strip() == "",
          "launch b of its own 1.7 copy refuses and starts nothing (rc %s: %s)" % (r.returncode, r.stderr.strip()[-200:]))
    _write(os.path.join(bgame, "Version.txt"), "not a version\n")   # a deleted one is copied again from game a's 1.6
    r = w.gi("launch", "b")
    check(r.returncode == G.EX_REFUSED and "could not be read" in r.stderr and w.gi("pid", "b").stdout.strip() == "",
          "launch b whose Version.txt cannot be read refuses with the reason (rc %s: %s)" % (r.returncode, r.stderr.strip()[-200:]))
    _write(os.path.join(bgame, "Version.txt"), OLD)


def t_the_fake_world_routes_no_real_log(w):
    """2026-12-05 tip check red at 7fd2807b31: the fake world named no RM_GAME_A_USERDATA, so log_route.shared_root() was
    the real LocalLow of this machine. Once the real Logs was a junction, each fake 1.7 start took the real start-window
    lock and waited for the real Logs.a/Player.log, which a fake game never writes: two launches met their 60 s and
    120 s deadlines (rc 124), and a real start of ArchBig waited behind the test's lock."""
    print("-- t_the_fake_world_routes_no_real_log")
    r = w.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); import log_route; print(log_route.shared_root())"
               % HERE])
    root = r.stdout.strip()
    inside = bool(root) and os.path.realpath(root).startswith(os.path.realpath(w.tmp) + os.sep)
    check(r.returncode == 0 and inside,
          "the fake world's log route root is inside its own folder (rc %s: %s %s)" % (
              r.returncode, root, r.stderr.strip()[-200:]))


def t_rw_game_up_refuses_game_a_of_another_version(w):
    sh = os.path.join(w.repo, "infrastructure/stevedesktop/rw_game.sh")
    _write(os.path.join(w.game_dir, "Version.txt"), NEW)
    r = w.run([sh, "up"], RW_GAME_GUARDED="1", FAKE_NO_STEAM="1")
    check(r.returncode == 3 and "1.7.5028" in (r.stdout + r.stderr) and w.gi("pid", "a").stdout.strip() == ""
          and "Steam not running" not in r.stdout,
          "rw_game.sh up of a 1.7 game a exits 3 before Steam or the game (rc %s: %s %s)" % (
              r.returncode, r.stdout.strip()[-200:], r.stderr.strip()[-200:]))
    _write(os.path.join(w.game_dir, "Version.txt"), OLD)


def t_rw_game_up_starts_a_1_7_game_a(w):
    """2026-12-04, Steve1 on 1.7.5028: `rw_game.sh up --wait` started RimWorldWin64.exe by its fixed name, which 1.7's
    folder lacks (it runs RimWorld.exe), then read the bridge port from <logdir>/Player.log, and 1.7 writes
    <logdir>/Logs/Player.log: "FAILED: no RimWorldWin64 process 60 s after Start-Process". Game a on 1.7 starts the exe
    its folder holds, and up --wait finds the port in the fresh 1.7 log."""
    sh = os.path.join(w.repo, "infrastructure/stevedesktop/rw_game.sh")
    setting = os.path.join(w.tmp, "games_17_rw.props")
    _write(setting, "<Project><RimWorldExpectedVersion>1.7</RimWorldExpectedVersion>"
                    "<RimWorldReferenceVersion>1.6</RimWorldReferenceVersion></Project>")
    old_exe, new_exe = os.path.join(w.game_dir, "RimWorldWin64.exe"), os.path.join(w.game_dir, "RimWorld.exe")
    os.replace(old_exe, new_exe)
    _write(os.path.join(w.game_dir, "Version.txt"), NEW)
    try:
        r = w.run([sh, "up", "--wait"], RW_GAME_GUARDED="1", RM_RIMWORLD_VERSION_FILE=setting, FAKE_A_LOG_SUB="Logs",
                  RW_UP_WAIT_S="40", timeout=120)
        out = r.stdout + r.stderr
        starts = [ln for ln in w.log_lines("START") if "steam://" not in ln]
        check(r.returncode == 0 and "bridge up on port 5174" in out,
              "rw_game.sh up --wait of a 1.7 game a finds the port in Logs/Player.log (rc %s: %s)" % (r.returncode, out.strip()[-300:]))
        check(starts and "RimWorld.exe" in starts[-1] and "RimWorldWin64.exe" not in starts[-1],
              "it starts the RimWorld.exe its folder holds (%s)" % (starts[-1][-200:] if starts else "no start"))
    finally:
        if os.path.exists(new_exe):
            os.replace(new_exe, old_exe)
        _write(os.path.join(w.game_dir, "Version.txt"), OLD)


def t_fake_a_saw_reads_the_configured_log_subfolder(w):
    from unittest.mock import patch

    with patch.dict(w.env, FAKE_A_LOG_SUB="Logs"):
        r = w.py("import os, runpy, time\n"
                 "time.sleep = lambda _: None\n"
                 "runpy.run_path(os.environ['FAKE_GAME_SCRIPT'])")
        check(r.returncode == 0, "the fake game writes its 1.7 record (%s)" % r.stderr.strip())
        check(w.a_saw() == {"argv": [], "port": None, "token": None},
              "the fake game's launch record is readable from the 1.7 Logs folder")


def t_a_named_1_7_game_is_seen_up_by_its_own_port_line(w):
    """1.7 ignores -logfile: Steve2's log went to the user's default Logs/Player.log (shared with Steve1's), and
    game_instance's named launch waited for its port in <its folder>/Player.log, which was never written (2026-12-04).
    log_route.py points the user's Logs at the named game's own folder during its start, so the launch reads its own
    port line (5175 for b) in its folder's Logs/Player.log, and the default log of game a's user stays game a's."""
    shared = os.path.join(w.tmp, "a_user")
    os.makedirs(os.path.join(shared, "Config"), exist_ok=True)
    setting = os.path.join(w.tmp, "games_17_named.props")
    _write(setting, "<Project><RimWorldExpectedVersion>1.7</RimWorldExpectedVersion>"
                    "<RimWorldReferenceVersion>1.6</RimWorldReferenceVersion></Project>")
    _write(os.path.join(w.game_dir, "Version.txt"), NEW)
    try:
        w.gi("install", "b", RM_RIMWORLD_VERSION_FILE=setting)
        _write(os.path.join(w.b_dir, "game", "Version.txt"), NEW)
        r = w.gi("launch", "b", "--wait", FAKE_IGNORE_LOGFILE=shared, RM_GAME_A_USERDATA=shared,
                 RM_RIMWORLD_VERSION_FILE=setting, timeout=120)
        out = r.stdout + r.stderr
        own = os.path.join(w.b_dir, "Logs", "Player.log")
        own_text = open(own).read() if os.path.exists(own) else ""
        check(r.returncode == 0 and "bridge on port 5175" in out and "port 5175" in own_text,
              "a named game whose log went to the default 1.7 Logs/Player.log is seen up by its own port line, in its "
              "own folder (rc %s: %s)" % (r.returncode, out.strip()[-300:]))
        a_dir = os.path.join(shared, "Logs.a")
        check(os.path.islink(os.path.join(shared, "Logs"))
              and os.path.realpath(os.path.join(shared, "Logs")) == os.path.realpath(a_dir)
              and not os.path.exists(os.path.join(a_dir, "Player.log")),
              "the user's default Logs points at game a's own folder again, and no line of b is in it")
    finally:
        _write(os.path.join(w.game_dir, "Version.txt"), OLD)
        if os.path.isdir(os.path.join(w.b_dir, "game")):
            _write(os.path.join(w.b_dir, "game", "Version.txt"), OLD)
        b = w.gi("pid", "b").stdout.strip()
        if b.isdigit():
            w.gi("stop", b, "--instance", "b")
            F.wait_dead(int(b))


def t_a_launch_of_a_game_of_the_expected_version_goes_on(w):
    _write(os.path.join(w.game_dir, "Version.txt"), OLD)
    r = w.gi("launch", "b")
    b = w.gi("pid", "b").stdout.strip()
    check(r.returncode == 0 and b.isdigit(), "launch b of a 1.6 copy starts it (rc %s: %s %s)" % (
        r.returncode, r.stdout.strip()[-200:], r.stderr.strip()[-200:]))
    if b.isdigit():
        w.gi("stop", b, "--instance", "b")
        F.wait_dead(int(b))


_BUILD_STUB = ("import sys, build as B\n"
               "B.regenerate_canonical_saves = lambda: print('WROTE canonical saves')\n"
               "B.build = lambda clean, gm: sys.exit('REACHED THE BUILD against ' + B.GAME_ROOT)\n"
               "sys.exit(B.main(sys.argv[1:]))\n")


def _companion_build(w, game):
    """build.py main for `game` in the fake world, its writes and its compile stubbed: (rc, stdout + stderr)."""
    r = w.run([sys.executable, "-c", _BUILD_STUB, "--gm", "--instance", game],
              cwd=os.path.join(F.REPO, "src", "RimMandrake", "bridgetools"))
    return r.returncode, r.stdout + r.stderr


def t_a_companion_build_for_a_game_of_another_version_is_refused(w):
    """RIMMANDRAKE_FIX_COMPANION_BUILD_FAILS_ON_ARCHBIG_ONE_SEVEN: a build for a game whose install reads another version
    refuses before any write, naming the game, both versions, the setting and every game that reads the expected version."""
    setting = os.path.join(w.tmp, "games_17_refuse.props")
    _write(setting, "<Project><RimWorldExpectedVersion>1.7</RimWorldExpectedVersion>"
                    "<RimWorldReferenceVersion>1.6</RimWorldReferenceVersion></Project>")
    keep = w.env.get("RM_RIMWORLD_VERSION_FILE")
    w.env["RM_RIMWORLD_VERSION_FILE"] = setting
    bgame = os.path.join(w.b_dir, "game")
    _write(os.path.join(w.game_dir, "Version.txt"), OLD)
    _write(os.path.join(bgame, "Version.txt"), NEW)
    try:
        rc, out = _companion_build(w, "a")
        check(rc not in (0, None) and "REACHED THE BUILD" not in out and "WROTE" not in out and "ArchBig" in out
              and "1.6.4871" in out and "1.7" in out and "RimWorldExpectedVersion" in out and "ArchSmall" in out,
              "a companion build for ArchBig on 1.6 is refused before any write, naming the game, both versions, the "
              "setting and the 1.7 game (rc %s: %s)" % (rc, out.strip()[-400:]))
        _write(os.path.join(w.game_dir, "Version.txt"), "not a version\n")
        rc, out = _companion_build(w, "a")
        check(rc not in (0, None) and "REACHED THE BUILD" not in out and "could not be read" in out,
              "a companion build whose install's version cannot be read is refused with the reason (rc %s: %s)" % (
                  rc, out.strip()[-300:]))
        rc, out = _companion_build(w, "b")
        check("REACHED THE BUILD against " + bgame in out and "WROTE" in out,
              "a companion build for ArchSmall on 1.7 goes on against its own install (rc %s: %s)" % (rc, out.strip()[-300:]))
    finally:
        if keep is None:
            w.env.pop("RM_RIMWORLD_VERSION_FILE", None)
        else:
            w.env["RM_RIMWORLD_VERSION_FILE"] = keep
        _write(os.path.join(w.game_dir, "Version.txt"), OLD)
        shutil.rmtree(bgame, ignore_errors=True)


_TARGET_STUB = ("import sys, build as B\n"
                "B.regenerate_canonical_saves = lambda: None\n"
                "B.build = lambda clean, gm: sys.exit('REACHED THE BUILD against %s for RimWorld %s' % (\n"
                "    B.GAME_ROOT, getattr(B, 'TARGET', '<no target>')))\n"
                "sys.exit(B.main(sys.argv[1:]))\n")


def t_the_companion_targets_the_version_its_game_expects(w):
    """RIMMANDRAKE_PLAN_CUTOVER_ALL_GAMES_TO_ONE_SEVEN_HE_SEES_NO_NEED_FOR_ONE_SIX: all games run 1.7 and the 1.6
    companion build is deleted. A build for a 1.7 game targets 1.7; a game kept on 1.6 in game_versions.json is refused
    (builds only for 1.7), and a 1.7 game whose install reads 1.6 is refused."""
    setting = os.path.join(w.tmp, "games_17.props")
    _write(setting, "<Project><RimWorldExpectedVersion>1.7</RimWorldExpectedVersion>"
                    "<RimWorldReferenceVersion>1.6</RimWorldReferenceVersion></Project>")
    keep = w.env.get("RM_RIMWORLD_VERSION_FILE")
    w.env["RM_RIMWORLD_VERSION_FILE"] = setting
    _write(w.versions, '{"games": {"ArchSmall": "1.6"}}')
    bgame = os.path.join(w.b_dir, "game")
    _write(os.path.join(w.game_dir, "Version.txt"), NEW)
    _write(os.path.join(bgame, "Version.txt"), OLD)

    def build(game):
        r = w.run([sys.executable, "-c", _TARGET_STUB, "--gm", "--instance", game],
                  cwd=os.path.join(F.REPO, "src", "RimMandrake", "bridgetools"))
        return r.returncode, r.stdout + r.stderr
    try:
        rc, out = build("a")
        check("REACHED THE BUILD against %s for RimWorld 1.7" % w.game_dir in out,
              "a companion build for ArchBig on 1.7 goes on, targeting 1.7 (rc %s: %s)" % (rc, out.strip()[-300:]))
        rc, out = build("b")
        check(rc not in (0, None) and "REACHED THE BUILD" not in out and "ArchSmall" in out
              and "1.6.4871" in out and "builds only for 1.7" in out,
              "a companion build for a game kept on 1.6 is refused now that the 1.6 companion is gone (rc %s: %s)" % (
                  rc, out.strip()[-300:]))
        _write(os.path.join(w.game_dir, "Version.txt"), OLD)
        rc, out = build("a")
        check(rc not in (0, None) and "REACHED THE BUILD" not in out and "ArchBig" in out and "1.7" in out,
              "a companion build for ArchBig reading 1.6 while it expects 1.7 is refused (rc %s: %s)" % (rc, out.strip()[-300:]))
    finally:
        if keep is None:
            w.env.pop("RM_RIMWORLD_VERSION_FILE", None)
        else:
            w.env["RM_RIMWORLD_VERSION_FILE"] = keep
        _write(w.versions, '{"games": {}}')
        _write(os.path.join(w.game_dir, "Version.txt"), OLD)
        shutil.rmtree(bgame, ignore_errors=True)


def t_a_refresh_from_a_1_7_install_makes_a_whole_1_7_copy(tmp):
    """Steve2's move to 1.7 (2026-12-04) goes through `game_instance.py install b --refresh` from Steve1's 1.7 install.
    1.7 runs RimWorld.exe with about 290 top-level files and no RimWorldWin64_Data; the copy took only 1.6's file list
    and refused a source with no RimWorldWin64.exe. A refresh over a 1.6 copy must also delete the 1.6 engine, or
    exe_in() still starts RimWorldWin64.exe on 1.7 Data. Mods and BridgeTools in the copy stay."""
    case = tempfile.mkdtemp(dir=tmp)
    src, dst = os.path.join(case, "a"), os.path.join(case, "b", "game")
    for rel in ("RimWorld.exe", "Assembly-CSharp.dll", "UnityStubs.dll", "Assets.zip", "RimWorld.runtimeconfig.json",
                "steam_appid.txt", os.path.join("Data", "Core", "x.xml"), os.path.join("vulkan", "vulkan-1.dll"),
                os.path.join("ModsRetired", "junk")):
        _write(os.path.join(src, rel), "x")
    _write(os.path.join(src, "Version.txt"), NEW)
    for rel in ("RimWorldWin64.exe", "UnityPlayer.dll", "UnityCrashHandler64.exe",
                os.path.join("RimWorldWin64_Data", "Managed", "Assembly-CSharp.dll"),
                os.path.join("MonoBleedingEdge", "x.dll"), os.path.join("Mods", "OurMod", "About.xml"),
                os.path.join("BridgeTools", "JawaBench", "JawaBench.BridgeTools.dll")):
        _write(os.path.join(dst, rel), "old")
    _write(os.path.join(dst, "Version.txt"), OLD)
    setting = os.path.join(case, "games_17.props")
    _write(setting, "<Project><RimWorldExpectedVersion>1.7</RimWorldExpectedVersion>"
                    "<RimWorldReferenceVersion>1.6</RimWorldReferenceVersion></Project>")
    keep_env, keep_dir = os.environ.get("RM_RIMWORLD_VERSION_FILE"), G.game_dir
    os.environ["RM_RIMWORLD_VERSION_FILE"] = setting
    G.game_dir = lambda name=None: dst

    def copier(s_, d_, files=None):
        if files is None:
            shutil.copytree(s_, d_, dirs_exist_ok=True)
            return
        os.makedirs(d_, exist_ok=True)
        for f in files:
            shutil.copy(os.path.join(s_, f), os.path.join(d_, f))
    try:
        try:
            got, err = G.install("b", refresh=True, source=src, copier=copier), None
        except Exception as e:  # noqa: BLE001
            got, err = None, e
        have = lambda *rel: os.path.exists(os.path.join(dst, *rel))  # noqa: E731
        check(err is None, "a refresh of a 1.6 copy from a 1.7 install goes on when the game expects 1.7 (%r)" % err)
        check(all(have(f) for f in ("RimWorld.exe", "Assembly-CSharp.dll", "UnityStubs.dll", "Assets.zip",
                                    "RimWorld.runtimeconfig.json")) and have("Data", "Core", "x.xml")
              and have("vulkan", "vulkan-1.dll"), "every top-level file of the 1.7 install, Data and vulkan are copied")
        check(open(os.path.join(dst, "Version.txt")).read() == NEW, "the copy reads 1.7")
        check(not any(have(x) for x in ("RimWorldWin64.exe", "UnityPlayer.dll", "UnityCrashHandler64.exe",
                                        "RimWorldWin64_Data", "MonoBleedingEdge")),
              "the 1.6 engine is gone from the copy: %s" % sorted(os.listdir(dst)))
        check(have("Mods", "OurMod", "About.xml") and have("BridgeTools", "JawaBench", "JawaBench.BridgeTools.dll"),
              "the copy's own Mods and BridgeTools stay")
        check(not have("ModsRetired"), "a folder the game does not run is not copied")
        check(G.exe_in(dst) == "RimWorld.exe", "the copy starts RimWorld.exe (%s)" % G.exe_in(dst))
        check(got is not None and "-RimWorldWin64_Data" in got[1], "each deletion is named in the result (%r)" % (got,))
    finally:
        G.game_dir = keep_dir
        if keep_env is None:
            os.environ.pop("RM_RIMWORLD_VERSION_FILE", None)
        else:
            os.environ["RM_RIMWORLD_VERSION_FILE"] = keep_env


def t_game_a_s_list_is_read_on_every_machine(tmp):
    """With every game expecting 1.7 (2026-12-04) the Workshop check reads game a's ModsConfig on SteveDesktop too, and
    game_instance.a_config_dir() named user Mandrake's LocalLow there, which SteveDesktop (user sjlewis) does not have:
    the standing reading of SteveDesktop went COULD NOT LOOK on every beat. Game a's Config is RM_GAME_A_USERDATA's,
    else the default user's, else the one Windows user's LocalLow that holds RimWorld's Config."""
    import game_paths as GP
    users = os.path.join(tmp, "Users")
    cfg = os.path.join(users, "sjlewis", "AppData", "LocalLow", "Ludeon Studios", "RimWorld by Ludeon Studios", "Config")
    os.makedirs(cfg)
    keep = (GP._DEF_LOW_WSL, getattr(G, "USERS_ROOT", None), os.environ.pop("RM_GAME_A_USERDATA", None))
    GP._DEF_LOW_WSL = os.path.join(tmp, "Users", "Mandrake", "nowhere")
    G.USERS_ROOT = users
    try:
        got = G.a_config_dir()
        check(got == cfg, "no default user here: game a's Config is the one user's that holds RimWorld's (%s)" % got)
        other = os.path.join(users, "someone", "AppData", "LocalLow", "Ludeon Studios", "RimWorld by Ludeon Studios", "Config")
        os.makedirs(other)
        got = G.a_config_dir()
        check(got != cfg and got != other, "two users hold one: no guess between them (%s)" % got)
        # Game a's Saves folder follows the same user (2026-12-12: walk_stage on Steve1 looked for its walk save under
        # C:\Users\Mandrake, never found it, and rebuilt the walk map, about ten minutes, on every staging).
        shutil.rmtree(other)
        got = G.a_saves_dir()
        check(got == os.path.join(os.path.dirname(cfg), "Saves"), "game a's Saves is beside its Config (%s)" % got)
        os.environ["RM_GAME_A_USERDATA"] = os.path.join(tmp, "given")
        got = G.a_config_dir()
        check(got == os.path.join(tmp, "given", "Config"), "RM_GAME_A_USERDATA names it (%s)" % got)
        got = G.a_saves_dir()
        check(got == os.path.join(tmp, "given", "Saves"), "RM_GAME_A_USERDATA names game a's Saves too (%s)" % got)
    finally:
        GP._DEF_LOW_WSL = keep[0]
        if keep[1] is None:
            if hasattr(G, "USERS_ROOT"):
                del G.USERS_ROOT
        else:
            G.USERS_ROOT = keep[1]
        os.environ.pop("RM_GAME_A_USERDATA", None)
        if keep[2] is not None:
            os.environ["RM_GAME_A_USERDATA"] = keep[2]


def t_a_composed_list_carries_the_version_of_its_game(tmp):
    """Steve1 (1.7.5028), 8:50 AM PST 2026-12-04: modlist_swap.py --minimal copied the stored MINIMAL list, stamped
    1.6.4871 rev590, over the live list; modcheck's compose_test_list appended the mods and kept that stamp; the game
    logged "Mods config data is from version 1.6.4871 rev590 while we are running 1.7.5028 rev893. Resetting." and came up
    on Core alone, with no bridge. A composed list carries the version of the game that reads it."""
    sys.path.insert(0, os.path.join(HERE, "modcheck"))
    import runner
    import modset_builder

    def compose(stamp, game, ids=("a.mod",)):
        p = os.path.join(tempfile.mkdtemp(dir=tmp), "ModsConfig.xml")
        _write(p, "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<ModsConfigData>\n%s  <activeMods>\n"
                  "    <li>ludeon.rimworld</li>\n    <li>ray1203.simplecamerasetting</li>\n  </activeMods>\n"
                  "</ModsConfigData>\n" % ("  <version>%s</version>\n" % stamp if stamp else ""))
        keep = modset_builder.game_version
        modset_builder.game_version = lambda: game
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                runner.compose_test_list(list(ids), config_path=p, zoom_installed=True)
        finally:
            modset_builder.game_version = keep
        text = open(p, encoding="utf-8").read()
        return re.findall(r"<version>([^<]*)</version>", text), text
    got, text = compose("1.6.4871 rev590", "1.7.5028 rev893")
    check(got == ["1.7.5028 rev893"] and "<li>a.mod</li>" in text,
          "a composed list's 1.6 stamp is replaced by the 1.7 game's version, the mod still composed (%s)" % got)
    got, _ = compose("1.7.4999 rev1", "1.7.5028 rev893")
    check(got == ["1.7.4999 rev1"], "the same major.minor is kept as it is (%s)" % got)
    got, _ = compose(None, "1.7.5028 rev893")
    check(got == ["1.7.5028 rev893"], "a list with no stamp gains the game's (%s)" % got)
    got, _ = compose("1.6.4871 rev590", None)
    check(got == ["1.6.4871 rev590"], "a game version that cannot be read leaves the file's own stamp (%s)" % got)
    got, _ = compose("1.6.4871 rev590", "1.7.5028 rev893", ids=("ray1203.simplecamerasetting",))
    check(got == ["1.7.5028 rev893"], "the stamp is fixed even when no mod is added (%s)" % got)


def t_a_named_1_7_game_starts_past_the_driver_warning(tmp):
    """Steve2 on 1.7.5028, 10:27 AM PST 2026-12-04: the game stopped after its graphics start-up, 48 minutes, at a modal
    "Your graphics driver (NVIDIA 560.94) is outdated ... Show this warning again next time?" (screenshot of
    SteveDesktop, 11:39 AM). Steve1 passed it: its Config holds DriverWarningDismissed.txt; Steve2's own Config did not.
    A named game's Config gets game a's DriverWarningDismissed.txt, as it gets the def-shaping settings."""
    src = os.path.join(tmp, "a_config")
    _write(os.path.join(src, "DriverWarningDismissed.txt"), "NVIDIA 560.94")
    root = os.path.join(tmp, "instances_dw")
    keep = os.environ.get("RM_INSTANCES_ROOT")
    os.environ["RM_INSTANCES_ROOT"] = root
    try:
        done = G.seed_def_settings("b", source=src)
        got = os.path.join(root, "b", "Config", "DriverWarningDismissed.txt")
        check(os.path.isfile(got) and open(got).read() == "NVIDIA 560.94" and "DriverWarningDismissed.txt" in done,
              "game a's dismissal of the driver warning is copied into the named game's Config (%s)" % done)
        check(G.seed_def_settings("b", source=src) == [], "a second seeding copies nothing")
    finally:
        if keep is None:
            os.environ.pop("RM_INSTANCES_ROOT", None)
        else:
            os.environ["RM_INSTANCES_ROOT"] = keep


def _install_case(tmp, src_ver, dst_has_exe, refresh, dst_has_appid=False):
    case = tempfile.mkdtemp(dir=tmp)
    src, dst = os.path.join(case, "a"), os.path.join(case, "b", "game")
    os.makedirs(src)
    os.makedirs(dst)
    for f in (G.GAME_EXE, "steam_appid.txt"):
        _write(os.path.join(src, f), "x")
    if src_ver is not None:
        _write(os.path.join(src, "Version.txt"), src_ver)
    if dst_has_exe:
        _write(os.path.join(dst, G.GAME_EXE), "x")
        _write(os.path.join(dst, "Version.txt"), OLD)
    if dst_has_appid:
        _write(os.path.join(dst, "steam_appid.txt"), "294100")
    calls = []
    keep = G.game_dir
    G.game_dir = lambda name=None: dst
    try:
        try:
            def copier(s_, d_, files=None):
                calls.append((s_, d_, files))
                for f in files or []:
                    shutil.copy(os.path.join(s_, f), os.path.join(d_, f))
            got = G.install("b", refresh=refresh, source=src, copier=copier)
            return got, None, calls, dst
        except Exception as e:  # noqa: BLE001
            return None, e, calls, dst
    finally:
        G.game_dir = keep


def t_no_copy_is_made_from_an_install_of_another_version(tmp):
    for label, ver, has, ref in (("a first copy", NEW, False, False), ("a refresh", NEW, True, True),
                                 ("a first copy from an unreadable version", None, False, False)):
        got, err, calls, _ = _install_case(tmp, ver, has, ref)
        check(isinstance(err, (G.Refused, G.InstanceError)) and calls == [] and "1.6" in str(err),
              "%s from a %s source is refused and copies nothing (%r, %d copies)" % (label, ver and ver.strip(), err, len(calls)))
    got, err, calls, _ = _install_case(tmp, OLD, False, False)
    check(err is None and calls, "a first copy from a 1.6 source goes on (%r)" % err)


def t_a_kept_copy_takes_no_file_from_a_source_of_another_version(tmp):
    got, err, calls, dst = _install_case(tmp, NEW, True, False)
    check(err is None and got == (dst, []) and calls == [],
          "a kept copy takes nothing from a 1.7 source, though it lacks steam_appid.txt (%r, %r, %d copies)" % (got, err, len(calls)))
    got, err, calls, dst = _install_case(tmp, OLD, True, False)
    check(err is None and got == (dst, ["steam_appid.txt"]) and len(calls) == 1,
          "a kept copy still gains a missing top-level file from a 1.6 source (%r, %r)" % (got, err))


def t_the_reading_counts_each_game_off_the_expected_version(tmp):
    GV = _gv()
    if not GV:
        return
    steam = os.path.join(tmp, "steamapps")
    a = os.path.join(steam, "common", "RimWorld")
    b = os.path.join(tmp, "inst", "b", "game")
    _write(os.path.join(a, "Version.txt"), OLD)
    _write(os.path.join(b, "Version.txt"), NEW)
    _write(os.path.join(steam, "appmanifest_294100.acf"),
           '"AppState"\n{\n\t"buildid"\t\t"23969874"\n\t"TargetBuildID"\t\t"27117547"\n\t"AutoUpdateBehavior"\t\t"0"\n'
           '\t"UserConfig"\n\t{\n\t\t"BetaKey"\t\t""\n\t}\n}\n')
    want, rows = GV.check([("a", a), ("b", b), ("c", os.path.join(tmp, "nowhere"))])
    by = {r["game"]: r for r in rows}
    check(want == GV.expected() and by["a"]["match"] is True and by["a"]["steam_update_pending"] is True
          and by["a"]["steam"]["buildid"] == "23969874", "a 1.6 Steam game with a queued update: match, pending (%s)" % by["a"])
    check(by["b"]["match"] is False and "steam" not in by["b"], "a 1.7 own copy: off, no Steam fields (%s)" % by["b"])
    check("could_not_look" in by["c"] and GV.off(by["c"]) is None, "a game with no Version.txt: could not look, never ok")
    check(GV.off(by["a"]) is True and GV.off(by["b"]) is True, "both the pending and the 1.7 game count as off")
    label = GV._game_name("a")
    _write(os.environ[GV.GAMES_ENV], json.dumps({"games": {label: "1.7"}}))
    _write(os.path.join(a, "Version.txt"), NEW)
    try:
        _, rows = GV.check([("a", a)])
        check(rows[0]["match"] and rows[0]["steam_update_pending"] and GV.off(rows[0]) is True,
              "a matching Steam game with a version exception still reports a queued update")
    finally:
        _write(os.environ[GV.GAMES_ENV], '{"games": {}}')
        _write(os.path.join(a, "Version.txt"), OLD)
    _write(os.path.join(steam, "appmanifest_294100.acf"), '"AppState"\n{\n\t"buildid"\t\t"23969874"\n\t"TargetBuildID"\t\t"0"\n}\n')
    _, rows = GV.check([("a", a)])
    check(GV.off(rows[0]) is False, "TargetBuildID 0 (no update queued) on a 1.6 game is not off")


def t_the_standing_reading_rings_one_fixed_alarm(tmp):
    import ops_watch as O
    rules = json.load(open(os.path.join(HERE, "..", "rimflow", "fixtures", "settings", "Utils", "ops_watch_rules.json")))
    tg = [t for t in rules["targets"] if t.get("key") == getattr(O, "GAMEVER_KEY", None)]
    check(len(tg) == 1 and tg[0].get("alarm") is True and tg[0].get("name") == "OPS_RIMWORLD_VERSION_OFF_RESTORE"
          and tg[0].get("op") == ">" and tg[0].get("value") == 0, "one alarm target with the fixed name on the key: %s" % tg)
    if not hasattr(O, "rimworld_version_reading"):
        check(False, "ops_watch has rimworld_version_reading")
        return
    ok16 = {"name": "ArchSmall", "game": "b", "version": "1.6.4871 rev590", "major_minor": "1.6", "match": True, "expected": "1.6"}
    off17 = {"name": "ArchBig", "game": "a", "version": "1.7.5028 rev893", "major_minor": "1.7", "match": False, "expected": "1.6"}
    pend = {"name": "Steve1", "game": "a", "version": "1.6.4871 rev590", "major_minor": "1.6", "match": True, "expected": "1.6",
            "steam": {"buildid": "23969874", "TargetBuildID": "27117547"}, "steam_update_pending": True}
    keep = O.load_hosts
    O.load_hosts = lambda: [("here", "Archmagi", None), ("stevedesktop", "SteveDesktop", "x")]
    try:
        os.environ["RM_OPS_GAMEVER"] = json.dumps({"here": json.dumps({"expected": "1.6", "games": [off17, ok16]}),
                                                   "stevedesktop": json.dumps({"expected": "1.6", "games": [pend]})})
        p = O.rimworld_version_reading(0)[O.GAMEVER_KEY]
        check(p["m"] == "MEASURED" and p["v"] == 2 and "ArchBig" in p["x"]["cause"] and "Steve1" in p["x"]["cause"],
              "a 1.7 game and a pending Steam update count 2, each named: %s" % p)
        os.environ["RM_OPS_GAMEVER"] = json.dumps({"here": json.dumps({"expected": "1.6", "games": [ok16]})})
        p = O.rimworld_version_reading(0)[O.GAMEVER_KEY]
        check(p["m"] == "MEASURED" and p["v"] == 0 and "SteveDesktop" in str(p["x"]["unread"]),
              "every game read on 1.6: 0, and the unread host is named: %s" % p)
        os.environ["RM_OPS_GAMEVER"] = json.dumps({})
        p = O.rimworld_version_reading(0)[O.GAMEVER_KEY]
        check(p["m"] == "UNMEASURED" and p["v"] is None, "no game read: UNMEASURED, never 0: %s" % p)
    finally:
        O.load_hosts = keep
        os.environ.pop("RM_OPS_GAMEVER", None)


WINDOWS_DOTNETS = ("/mnt/c/Users/*/.dotnet/dotnet.exe", "/mnt/c/Program Files/dotnet/dotnet.exe")


def t_rw_game_log_freshness_keeps_subseconds(tmp):
    sh = os.path.join(F.REPO, "infrastructure/stevedesktop/rw_game.sh")
    logdir = os.path.join(tmp, "freshness")
    root, nested = (os.path.join(logdir, rel) for rel in ("Player.log", "Logs/Player.log"))
    for path, port, nanos in ((root, 5174, 100_000_000), (nested, 5175, 300_000_000)):
        _write(path, "[RimBridge] on port %s\n" % port)
        timestamp = 1_700_000_000_000_000_000 + nanos
        os.utime(path, ns=(timestamp, timestamp))
    with open(sh, encoding="utf-8") as f:
        functions = f.read().split("# One driver per game", 1)[0]
    result = subprocess.run(
        ["bash", "-c", functions + '\nprintf "%s\\n" "$(newest_log)" "$(newest_log "$1")" "$(newest_log "$2")"',
         sh, "2023-11-14 22:13:20.200000000 +0000", "2023-11-14 22:13:20.400000000 +0000"],
        env={**os.environ, "RM_GAME_INSTANCE": "a", "RM_STEAMAPPS": tmp, "RM_GAME_USERDATA": logdir,
             "RM_GAME_LOGDIR": logdir}, capture_output=True, text=True, timeout=10,
    )
    check(result.returncode == 0 and result.stdout.splitlines() == [nested, nested, ""],
          "same-second logs are ordered by subsecond time and stale bridge ports are rejected (%r)" % result.stdout)


def t_the_companion_project_uses_its_target_layout(tmp):
    dotnet = msbuild_dotnet()
    if not dotnet:
        could_not_look("companion project layout", "no dotnet with an SDK")
        return
    bridge = os.path.join(F.REPO, "src", "RimMandrake", "bridgetools", "JawaBench.BridgeTools")
    project = os.path.join(bridge, "JawaBench.BridgeTools.csproj")
    if dotnet.endswith(".exe"):
        project = subprocess.check_output(["wslpath", "-w", project], text=True).strip()
    env = {**os.environ, "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"}
    result = subprocess.run(
        [dotnet, "msbuild", project, "-nologo", "-p:RimWorldDir=GAME",
         "-getProperty:TargetFramework,RimWorldManagedDir,RimBridgeSdkDir,HarmonyDir,DefineConstants"],
        capture_output=True, text=True, timeout=60, env=env,
    )
    props = json.loads(result.stdout)["Properties"] if result.returncode == 0 else {}
    sdk_dir = props.get("RimBridgeSdkDir", "").replace(chr(92), "/")
    harm_dir = props.get("HarmonyDir", "").replace(chr(92), "/")
    check(props.get("TargetFramework") == "net10.0"
          and props.get("RimWorldManagedDir", "").replace(chr(92), "/") == "GAME"
          and sdk_dir.endswith("/1.7/Assemblies") and harm_dir.endswith("/1.7/Assemblies")
          and "JAWA_RW17" not in props.get("DefineConstants", "").split(";"),
          "the real companion project builds net10.0 against 1.7 root/SDK/Harmony with no JAWA_RW17 switch (%s)" %
          (props or (result.stdout + result.stderr).strip()))
    refused = subprocess.run(
        [dotnet, "msbuild", project, "-nologo", "-t:JawaRimWorldUnknown", "-p:JawaRimWorld=1.6"],
        capture_output=True, text=True, timeout=60, env=env,
    )
    out = (refused.stdout + refused.stderr).strip()
    check(refused.returncode != 0 and "1.7 only" in out,
          "passing -p:JawaRimWorld=1.6 to the companion project fails (rc %s: %s)" % (refused.returncode, out[-300:]))


def t_the_companion_scanner_accepts_waylith_types(tmp):
    bridge = os.path.join(F.REPO, "src", "RimMandrake", "bridgetools")
    sys.path.insert(0, bridge)
    try:
        import closure_scan as scan
    finally:
        sys.path.remove(bridge)
    # FIELD GENERICINST CLASS TypeRef(1) arity 1 CLASS TypeRef(2): Func<Texture>.
    tokens = scan.field_type_tokens(bytes.fromhex("06 15 12 05 01 12 09"))
    meta = scan.Meta.__new__(scan.Meta)
    for assembly, expected in (("UnityStubs", []), ("OptionalMod", [("OptionalMod", "UnityEngine.Texture")])):
        refs = {1: ("System.Core", "System.Func"), 2: (assembly, "UnityEngine.Texture")}
        meta.typeref_assembly = refs.__getitem__
        check(meta.optional_refs(tokens) == expected,
              "shared Unity texture delegate field is classified by its assembly (%s)" % assembly)


def t_companion_probe_uses_a_net10_sdk(tmp):
    from unittest.mock import patch

    shared = os.path.join(tmp, "shared", "dotnet")
    separate = os.path.join(tmp, "separate", "dotnet")
    for path in (shared, separate):
        _write(path, "")
    runs = []
    real_run = subprocess.run

    def run(args, **kwargs):
        cmd = args[0] if isinstance(args, (list, tuple)) and args else None
        if cmd not in (shared, separate) and os.path.basename(str(cmd or "")).lower() not in ("dotnet", "dotnet.exe"):
            return real_run(args, **kwargs)
        sdk = "10.0.404" if cmd == separate else "8.0.428"
        if len(args) > 1 and args[1] == "--list-sdks":
            return subprocess.CompletedProcess(args, 0, sdk + " [/sdk]\n", "")
        if len(args) > 1 and args[1] == "--version":
            return subprocess.CompletedProcess(args, 0, sdk + "\n", "")
        runs.append(cmd)
        rc = 0 if cmd == separate else 1
        return subprocess.CompletedProcess(args, rc, "", "NETSDK1045" if rc else "")

    with patch.dict(os.environ, RM_DOTNET10=separate), patch.object(shutil, "which", return_value=shared), \
            patch.object(subprocess, "run", side_effect=run):
        # Capture the fixture's verdict so this test reports the selection failure once.
        with patch.dict(t_companion_probes_report_only_measured_values.__globals__, FAILS=[], UNREAD=[]):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                t_companion_probes_report_only_measured_values(tmp)
        non_dotnet = subprocess.run([sys.executable, "-c", "print('ok')"], capture_output=True, text=True, timeout=10)
        check(non_dotnet.returncode == 0 and non_dotnet.stdout.strip() == "ok",
              "non-dotnet subprocess calls (such as rmpaths agent_storage.py) pass through the dotnet mock (rc %s: %s)" %
              (non_dotnet.returncode, (non_dotnet.stdout + non_dotnet.stderr).strip()))
        check(runs == [separate] and "FAIL" not in out.getvalue(),
              "the net10.0 probe fixture uses RM_DOTNET10 even with SDK 8 on PATH (%r: %s)" %
              (runs, out.getvalue().strip()))


def t_companion_probes_report_only_measured_values(tmp):
    bridge = os.path.join(F.REPO, "src", "RimMandrake", "bridgetools")
    sys.path.insert(0, bridge)
    try:
        from build import dotnet_for
    finally:
        sys.path.remove(bridge)
    try:
        preferred = dotnet_for("1.7")
    except SystemExit:
        preferred = None
    dotnet = msbuild_dotnet(preferred=preferred, minimum_sdk=10)
    if not dotnet:
        could_not_look("companion probe fixture", "no dotnet with an active SDK that targets net10.0")
        return
    from xml.sax.saxutils import quoteattr

    def build_path(path):
        return (subprocess.check_output(["wslpath", "-w", path], text=True).strip()
                if dotnet.endswith(".exe") else path)

    # JawaBenchMainQueue.cs is the real main-thread door (ctx.OnMain) that the texture census calls; the fixture
    # compiles it rather than a stub copy, so a change to the door is read here too.
    sources = ["BridgeProbeSelfTest/Program.cs", "JawaBench.BridgeTools/JawaBenchTextureMemoryTools.cs",
               "JawaBench.BridgeTools/JawaBenchLoadStallProbe.cs", "JawaBench.BridgeTools/JawaBenchMainQueue.cs"]
    items = "".join("<Compile Include=%s />" % quoteattr(build_path(os.path.join(bridge, f))) for f in sources)
    project = os.path.join(tmp, "bridge_probe_fixture", "probe.csproj")
    _write(project, '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
                    '<TargetFramework>net10.0</TargetFramework></PropertyGroup>'
                    '<ItemGroup>%s</ItemGroup></Project>' % items)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")) if "winbuild" not in sys.modules else None
    import winbuild  # noqa: E402   # a lost WSL launch of dotnet.exe is retried there
    result = winbuild.run_interop_captured(
        [dotnet, "run", "--project", build_path(project)],
        capture_output=True, text=True, timeout=60,
        env={**os.environ, "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"},
    )
    check(result.returncode == 0, "RimWorld 1.7 probe fixture (%s)" % (result.stdout + result.stderr).strip())


def msbuild_dotnet(candidates=None, *, preferred=None, minimum_sdk=None):
    """Find an SDK host, optionally requiring a minimum active SDK major version.

    Try the preferred host first, then PATH, the per-user SDK and the Windows hosts.
    """
    if candidates is None:
        windows = [p for g in WINDOWS_DOTNETS for p in sorted(glob.glob(g))] if shutil.which("wslpath") else []
        candidates = [preferred, shutil.which("dotnet"), os.path.expanduser("~/.dotnet/dotnet"), *windows]
    for c in candidates:
        if not c or not os.path.isfile(c):
            continue
        try:
            args = [c, "--list-sdks" if minimum_sdk is None else "--version"]
            r = subprocess.run(args, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if r.returncode or not r.stdout.strip():
            continue
        if minimum_sdk is not None:
            version = re.search(r"(?m)^(\d+)\.\d+\.\d+\S*\s*$", r.stdout)
            if not version or int(version[1]) < minimum_sdk:
                continue
        return c
    return None


def could_not_look(what, why):
    line = "COULD NOT LOOK %s: %s" % (what, " ".join(why.split()))
    print(line)
    UNREAD.append(line)


class ProbeUnread(Exception):
    """The MSBuild probe's own apparatus failed: no reading of the props."""


def t_the_build_reads_managed_assemblies_of_the_expected_version(tmp):
    text = open(os.path.join(F.REPO, "src", "Directory.Build.props"), encoding="utf-8").read()
    groups = re.findall(r"<PropertyGroup Condition=\"([^\"]*)\">\s*<RimWorldManaged>", text)
    check(groups and all("StartsWith" in g and "RimWorldReferenceVersion" in g for g in groups),
          "every RimWorldManaged choice in the props reads its install's version against the reference version, not "
          "the games' (%d choices)" % len(groups))
    check(re.search(r"<Target Name=\"RimMandrakeRimWorldVersionWrong\"[^>]*BeforeTargets=\"[^\"]*CoreCompile", text) is not None
          and "<Error" in text.split("RimMandrakeRimWorldVersionWrong", 1)[-1],
          "a target before compile stops a build against another version")


    dotnet = msbuild_dotnet()
    if not dotnet:
        could_not_look("real MSBuild probe", "no dotnet with an SDK")
        return
    try:
        _msbuild_probe(dotnet, tmp)
    except ProbeUnread as e:
        could_not_look("real MSBuild probe", str(e))


def _msbuild_probe(dotnet, tmp):
    """Evaluate the real props with fake installs. Raises ProbeUnread when MSBuild itself gives no reading."""
    use_wslpath = dotnet.endswith(".exe")

    def build_path(path):
        if use_wslpath:
            try:
                return subprocess.check_output(["wslpath", "-w", path], text=True).strip()
            except (OSError, subprocess.CalledProcessError) as e:
                raise ProbeUnread("wslpath: %s: %s" % (type(e).__name__, e)) from e
        return path

    probe = tempfile.mkdtemp(dir=tmp)
    project = os.path.join(probe, "probe.proj")
    shutil.copyfile(os.path.join(F.REPO, "src", "Directory.Build.props"), os.path.join(probe, "guard.props"))
    _write(project, '<Project><Import Project="guard.props" />'
                    '<Target Name="Probe" DependsOnTargets="RimMandrakeRimWorldVersionWrong">'
                    '<Message Importance="high" Text="MANAGED=$(RimWorldManaged)" /></Target></Project>')
    installs = {key: os.path.join(probe, key) for key in "CDBKS"}

    def managed(key):
        return os.path.join(installs[key], "RimWorldWin64_Data", "Managed")

    def install(key, version):
        _write(os.path.join(installs[key], "Version.txt"), version)
        _write(os.path.join(managed(key), "Assembly-CSharp.dll"), "")

    def msbuild(target_project, *properties):
        try:
            return subprocess.run(
                [dotnet, "msbuild", build_path(target_project), "-nologo", "-t:Probe", *properties],
                capture_output=True, text=True, timeout=60,
                # the per-user Linux SDK stops at once where no libicu is installed; the probe formats no culture
                env={**os.environ, "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"},
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            raise ProbeUnread("%s: %s: %s" % (dotnet, type(e).__name__, e)) from e

    # a project that imports nothing of ours: when it does not run, MSBuild is at fault, not the props
    control = os.path.join(probe, "control.proj")
    _write(control, '<Project><Target Name="Probe"><Message Importance="high" Text="CONTROL" /></Target></Project>')
    r = msbuild(control)
    if r.returncode or "CONTROL" not in r.stdout:
        raise ProbeUnread("%s: msbuild did not run a trivial project (rc=%s): %s"
                          % (dotnet, r.returncode, (r.stdout + r.stderr).strip()[:600]))

    def run(*properties):
        return msbuild(project, *("-p:_RwInst%s=%s" % (key, build_path(path)) for key, path in installs.items()),
                       *properties)

    def selects(key, label):
        result = run()
        expected = "MANAGED=" + build_path(managed(key))
        lines = result.stdout.replace("\\", "/").splitlines()
        check(result.returncode == 0 and expected.replace("\\", "/") in [line.strip() for line in lines],
              "%s (%s)" % (label, (result.stdout + result.stderr).strip()))

    install("C", NEW)
    install("S", OLD)
    selects("S", "MSBuild selects Steve1's 1.6 backup when it is the only matching install (SteveDesktop, both games 1.7)")
    install("K", OLD)
    selects("K", "MSBuild selects the backup when it is the only matching install")
    result = run("-p:RimWorldReferenceVersion=1.7", "-p:RimWorldManaged=" + build_path(managed("C")))
    output = result.stdout + result.stderr
    check(result.returncode != 0 and "RimWorld version guard:" in output and NEW.split()[0] in output
          and "target '1.6'" in output and "RimWorldReferenceVersion" in output,
          "MSBuild rejects the 1.7 override against the version in the props (%s)" % output.strip())
    install("B", OLD)
    selects("B", "MSBuild selects ArchSmall ahead of a matching backup")
    install("D", OLD)
    selects("D", "MSBuild selects Steam D: ahead of matching ArchSmall and backup installs")
    install("C", OLD)
    selects("C", "MSBuild selects Steam C: ahead of matching Steam D:, ArchSmall, and backup installs")


def t_a_build_without_a_c_workshop_finds_the_workshop_mods_of_the_expected_version(tmp):
    """SteveDesktop has no C: Steam library since 2026-11-11, so a csproj's C: WorkshopRoot default named no folder and
    WreckedMachines failed CS0246 on PipeSystem (probe 0 of the 1.7 move, 2026-12-03). The props fill WorkshopRoot from
    the 1.6 game's own Mods folder only when the C: Workshop folder is absent."""
    text = open(os.path.join(F.REPO, "src", "Directory.Build.props"), encoding="utf-8").read()
    groups = re.findall(r"<PropertyGroup Condition=\"([^\"]*)\">\s*<WorkshopRoot>([^<]*)</WorkshopRoot>", text)
    check(len(groups) == 1, "the props fill WorkshopRoot in one place (%d)" % len(groups))
    if groups:
        cond, val = groups[0]
        check("'$(WorkshopRoot)' == ''" in cond, "a WorkshopRoot that a csproj or /p: set wins: %s" % cond)
        check("!Exists('C:\\Program Files (x86)\\Steam\\steamapps\\workshop\\content\\294100')" in cond,
              "a machine that holds the C: Workshop folder keeps it: %s" % cond)
        check(val.strip() == r"$(_RwInstB)\Mods" and "Exists('$(_RwInstB)\\Mods')" in cond,
              "the fill is the Mods folder of the 1.6 game's own copy: %s" % val)
        check(text.index("<WorkshopRoot>") > text.index("<_RwInstB>"), "the fill comes after _RwInstB is set")


def t_a_reader_of_game_data_gets_the_expected_version(tmp):
    """game_paths.GAME_DATA, read the way its readers read it (from game_paths import GAME_DATA), in a fresh process."""
    base = tempfile.mkdtemp(dir=tmp)
    steam = os.path.join(base, "steamapps")
    a = os.path.join(steam, "common", "RimWorld")
    root = os.path.join(base, "instances")
    b = os.path.join(root, "b", "game")
    spare = os.path.join(base, "storage", "backups", "rimworld-1.6.4871-rev590-x", "RimWorld")
    for d in (a, b, spare):
        os.makedirs(os.path.join(d, "Data", "Core"))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("RM_GAME_", "GABP_"))}
    # the games run 1.7 and the mods compile against 1.6: the def readers read 1.6 (2026-12-04)
    setting = os.path.join(base, "setting.props")
    _write(setting, "<Project><RimWorldExpectedVersion>1.7</RimWorldExpectedVersion>"
                    "<RimWorldReferenceVersion>1.6</RimWorldReferenceVersion></Project>")
    env.update(RM_STEAMAPPS=steam, RM_INSTANCES_ROOT=root, RM_GAME_BACKUPS_ROOT=os.path.join(base, "storage"),
               PYTHONDONTWRITEBYTECODE="1", RM_RIMWORLD_VERSION_FILE=setting)

    def read(**overrides):
        r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r)\n"
                            "try:\n    from game_paths import GAME_DATA; print('DATA', GAME_DATA)\n"
                            "except Exception as e:\n    print('RAISED', type(e).__name__, e)" % HERE],
                           env={**env, **overrides}, capture_output=True, text=True, timeout=120)
        return (r.stdout + r.stderr).strip()
    got = read()
    check(got == "DATA " + os.path.join(a, "Data"), "no install's version readable at all: this game's own Data, as "
          "before the guard, never a refusal on no evidence (%s)" % got)
    _write(os.path.join(a, "Version.txt"), OLD)
    _write(os.path.join(b, "Version.txt"), OLD)
    _write(os.path.join(spare, "Version.txt"), OLD)
    got = read()
    check(got == "DATA " + os.path.join(a, "Data"), "game a on 1.6: its own Data, as before (%s)" % got)
    shutil.rmtree(os.path.join(b, "Data"))
    got = read(RM_GAME_INSTANCE="b")
    check(got == "DATA " + os.path.join(a, "Data"),
          "a readable version without Data is skipped in favor of a complete install (%s)" % got)
    os.makedirs(os.path.join(b, "Data", "Core"))
    _write(os.path.join(a, "Version.txt"), NEW)
    got = read()
    check(got == "DATA " + os.path.join(b, "Data"), "game a on 1.7: ArchSmall's own 1.6 Data, never a's 1.7 (%s)" % got)
    _write(os.path.join(b, "Version.txt"), NEW)
    got = read()
    check(got == "DATA " + os.path.join(spare, "Data"), "a and b on 1.7: the 1.6 backup's Data (%s)" % got)
    _write(os.path.join(spare, "Version.txt"), NEW)
    got = read()
    # SteveDesktop from 2026-12-04: both games 1.7 and no 1.6 install its Windows python can reach; modcheck compose
    # refused every list there ("no RimWorld 1.6 Data folder on this machine"). The games' own 1.7 Data is read then.
    check(got == "DATA " + os.path.join(a, "Data"),
          "no 1.6 install at all: the Data of the version the games run (1.7), game a's own (%s)" % got[-300:])
    for d in (a, b, spare):
        _write(os.path.join(d, "Version.txt"), "1.5.4409 rev1182\n")
    got = read()
    check(got.startswith("RAISED") and "1.6" in got and "1.7" in got and "1.5.4409" in got and a in got and b in got,
          "neither the reference version nor the games' at all: a reader of game data refuses by name, naming each "
          "install and its version (%s)" % got[-400:])
    # 2026-12-04: the owner wants no 1.6 game kept ("I don't think we need to keep any 1.6 Rimworld instances around
    # anymore"); a refusal that sent an agent to put a 1.6 install back (Steam Betas version-1.6) sent it the wrong way.
    # The way through is the games' version: its install, or a copy of it under backups.
    check("version-1.6" not in got and "1.6 install back" not in got and "Betas" not in got
          and "rimworld-1.7*" in got and "RimWorldReferenceVersion" in got,
          "the refusal names the games' version (1.7) as the way through, never a 1.6 install to restore (%s)" % got[-400:])
    r = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); import game_paths; "
                        "print('SAVES', bool(game_paths.SAVES))" % HERE], env=env, capture_output=True, text=True, timeout=120)
    check(r.returncode == 0 and "SAVES True" in r.stdout, "a tool that reads no game data still imports game_paths (%s)" % (
        r.stdout + r.stderr).strip()[-200:])


def t_a_game_may_be_kept_on_another_version(w):
    """game_versions.json names a game kept on another version (ArchBig on 1.7): its launch passes on that version and
    refuses on the project's; a copy for a 1.6 game from it is still refused; GAME_DATA readers still get 1.6."""
    _write(w.versions, '{"games": {"ArchBig": "1.7"}}')
    try:
        _write(os.path.join(w.game_dir, "Version.txt"), NEW)
        r = w.run([sys.executable, os.path.join(HERE, "game_version.py"), "refuse", "a"])
        check(r.returncode == 0, "ArchBig kept on 1.7 reading 1.7 may start (rc %s: %s)" % (r.returncode, r.stderr.strip()[-200:]))
        _write(os.path.join(w.game_dir, "Version.txt"), OLD)
        r = w.run([sys.executable, os.path.join(HERE, "game_version.py"), "refuse", "a"])
        check(r.returncode == 3 and "1.7" in r.stderr and "game_versions.json" in r.stderr,
              "ArchBig kept on 1.7 but reading 1.6 refuses, naming its line (rc %s: %s)" % (r.returncode, r.stderr.strip()[-200:]))
        r = w.gi("launch", "a")      # the launch itself reads the game's own line, not only `game_version.py refuse`
        check(r.returncode == G.EX_REFUSED and "game_versions.json" in r.stderr and w.gi("pid", "a").stdout.strip() == "",
              "launch a of ArchBig kept on 1.7 but reading 1.6 starts nothing (rc %s: %s)" % (r.returncode, r.stderr.strip()[-200:]))
        _write(os.path.join(w.game_dir, "Version.txt"), NEW)
        # a 1.7 game writes Logs\Player.log (FAKE_A_LOG_SUB): where Logs is a junction, the start window waits for it
        r = w.gi("launch", "a", FAKE_A_LOG_SUB="Logs")
        check(r.returncode == 0, "launch a of ArchBig kept on 1.7 reading 1.7 goes on (rc %s: %s %s)" % (
            r.returncode, r.stdout.strip()[-200:], r.stderr.strip()[-200:]))
        w.clear()
        _write(os.path.join(w.game_dir, "Version.txt"), NEW)
        r = w.gi("install", "b", "--refresh")
        check(r.returncode == G.EX_REFUSED and "ArchSmall expects 1.6" in r.stderr,
              "a refresh of ArchSmall (1.6) from ArchBig kept on 1.7 is refused (rc %s: %s)" % (r.returncode, r.stderr.strip()[-200:]))
    finally:
        _write(w.versions, '{"games": {}}')
        _write(os.path.join(w.game_dir, "Version.txt"), OLD)


def t_a_workshop_mod_that_lost_the_version_rings(tmp):
    GV = _gv()
    if not GV:
        return
    base = tempfile.mkdtemp(dir=tmp)
    steam = os.path.join(base, "steamapps")
    ws = os.path.join(steam, "workshop", "content", "294100")
    _write(os.path.join(steam, "workshop", "appworkshop_294100.acf"), "x")
    game = os.path.join(base, "b", "game")
    _write(os.path.join(game, "Version.txt"), OLD)
    _write(os.path.join(game, "Mods", "LocalHarmony", "About", "About.xml"),
           "<ModMetaData><packageId>brrainz.harmony</packageId></ModMetaData>")

    def mod(wsid, pid, vers, dirs=(), lf=""):
        _write(os.path.join(ws, wsid, "About", "About.xml"), "<ModMetaData><packageId>%s</packageId><supportedVersions>%s"
               "</supportedVersions></ModMetaData>" % (pid, "".join("<li>%s</li>" % v for v in vers)))
        for d in dirs:
            os.makedirs(os.path.join(ws, wsid, d), exist_ok=True)
        if lf:
            _write(os.path.join(ws, wsid, "LoadFolders.xml"), lf)
    mod("1", "a.keeps", ["1.5", "1.6"], ["1.5", "1.6"])
    mod("2", "a.dropped", ["1.7"], ["1.7"])
    mod("3", "a.foldergone", ["1.6", "1.7"], ["1.5", "1.7"])
    mod("4", "a.loadfolders", ["1.6", "1.7"], ["1.7"], "<loadFolders><v1.6><li>/</li></v1.6></loadFolders>")
    mod("5", "brrainz.harmony", ["1.5"])            # loaded from the game's own Mods, not this Workshop copy
    mod("6", "nobody.loads", ["1.7"])
    # a mod whose About names a dependency first is that mod, not its dependency (87 Archmagi folders read as Harmony)
    _write(os.path.join(ws, "7", "About", "About.xml"), "<ModMetaData><modDependencies><li><packageId>a.dropped"
           "</packageId></li></modDependencies><packageId>b.depends</packageId><supportedVersions><li>1.6</li>"
           "</supportedVersions></ModMetaData>")
    cfg = os.path.join(base, "ModsConfig.xml")
    _write(cfg, "<ModsConfigData><activeMods>%s</activeMods></ModsConfigData>" % "".join(
        "<li>%s</li>" % p for p in ("a.keeps", "a.dropped", "a.foldergone", "a.loadfolders", "brrainz.harmony")))
    rows = [{"game": "b", "name": "ArchSmall", "dir": game, "expected": "1.6", "match": True}]
    got = GV.workshop_check(rows, "1.6", workshop=ws, configs={"ArchSmall": cfg})
    lost = sorted(x["packageId"] for x in got.get("lost", []))
    check(lost == ["a.dropped", "a.foldergone"] and got.get("checked") == 4 and [x["wsid"] for x in got["lost"]
                                                                                if x["packageId"] == "a.dropped"] == ["2"],
          "a Workshop mod that a 1.6 game loads and that dropped 1.6 (its supportedVersions, or its 1.6 folder) is named; "
          "a local copy and an unloaded mod are not (%s)" % got)
    # a mod measured working on the version though it does not declare it (Cherry Picker on 1.7, probe 3 of the 1.7 move,
    # Steve1, 2026-12-03) is named apart, with its evidence, and does not ring (2026-12-04: the games moved to 1.7)
    _write(os.environ[GV.GAMES_ENV], json.dumps({"games": {}, "workshop_measured": {
        "1.6": {"a.dropped": "probe 9 PASS on a 1.6 game"}}}))
    try:
        got = GV.workshop_check(rows, "1.6", workshop=ws, configs={"ArchSmall": cfg})
    finally:
        _write(os.environ[GV.GAMES_ENV], '{"games": {}}')
    check(sorted(x["packageId"] for x in got.get("lost", [])) == ["a.foldergone"]
          and [(x.get("packageId"), x.get("measured")) for x in got.get("known", [])]
          == [("a.dropped", "probe 9 PASS on a 1.6 game")],
          "a mod measured working on the version without declaring it is known, with its evidence, never lost (%s)" % got)
    # the cache keys each folder on its manifest id in appworkshop_294100.acf: same id, same reading; a new id, a re-read
    acf = os.path.join(steam, "workshop", "appworkshop_294100.acf")

    def acf_with(man1):
        _write(acf, '"AppWorkshop"\n{\n\t"WorkshopItemsInstalled"\n\t{\n' + "".join(
            '\t\t"%s"\n\t\t{\n\t\t\t"size"\t\t"1"\n\t\t\t"timeupdated"\t\t"1"\n\t\t\t"manifest"\t\t"%s"\n\t\t}\n'
            % (w, man1 if w == "1" else "9") for w in "1234567") + "\t}\n}\n")
    os.environ["RM_GAME_VERSION_CACHE"] = os.path.join(base, "cache.json")
    try:
        acf_with("100")
        GV.workshop_check(rows, "1.6", workshop=ws, configs={"ArchSmall": cfg})
        mod("1", "a.keeps", ["1.7"], ["1.5", "1.6"])         # Steam replaced the files; the manifest id moves with them
        got = GV.workshop_check(rows, "1.6", workshop=ws, configs={"ArchSmall": cfg})
        check("a.keeps" not in [x["packageId"] for x in got["lost"]], "same manifest id: the cached reading stands (%s)" % got)
        acf_with("101")
        got = GV.workshop_check(rows, "1.6", workshop=ws, configs={"ArchSmall": cfg})
        check("a.keeps" in [x["packageId"] for x in got["lost"]], "a new manifest id: the folder is read again (%s)" % got)
        mod("1", "a.keeps", ["1.5", "1.6"], ["1.5", "1.6"])
        acf_with("102")
        GV.workshop_check(rows, "1.6", workshop=ws, configs={"ArchSmall": cfg})
        os.rename(ws, ws + ".moved")
        try:
            got = GV.workshop_check(rows, "1.6", workshop=ws, configs={"ArchSmall": cfg})
            check("could_not_look" in got, "a missing Workshop with an intact manifest and warm cache is unreadable (%s)" % got)
        finally:
            os.rename(ws + ".moved", ws)
    finally:
        os.environ.pop("RM_GAME_VERSION_CACHE", None)
    rows17 = [{"game": "a", "name": "ArchBig", "dir": game, "expected": "1.7", "match": True}]
    got = GV.workshop_check(rows17, "1.6", workshop=ws, configs={"ArchBig": cfg})
    check(got == {"games": [], "checked": 0, "lost": []}, "a game kept on 1.7 loads no 1.6 list (%s)" % got)
    got = GV.workshop_check(rows, "1.6", workshop=os.path.join(base, "nowhere"), configs={"ArchSmall": cfg})
    check("could_not_look" in got, "a Workshop that cannot be read is could-not-look, never 0 lost (%s)" % got)
    import ops_watch as O
    keep = O.load_hosts
    O.load_hosts = lambda: [("here", "Archmagi", None)]
    try:
        os.environ["RM_OPS_GAMEVER"] = json.dumps({"here": json.dumps({"expected": "1.6", "games": [
            {"name": "ArchSmall", "game": "b", "version": "1.6.4871 rev590", "major_minor": "1.6", "match": True,
             "expected": "1.6"}], "workshop": {"games": ["ArchSmall"], "checked": 4, "lost": [
                 {"games": ["ArchSmall"], "packageId": "a.dropped", "wsid": "2", "why": "supportedVersions 1.7 lacks 1.6"}]}})})
        p = O.rimworld_version_reading(0)[O.GAMEVER_KEY]
        check(p["m"] == "MEASURED" and p["v"] == 1 and "a.dropped" in p["x"]["cause"],
              "the standing reading counts the lost Workshop mod by name: %s" % p)
    finally:
        O.load_hosts = keep
        os.environ.pop("RM_OPS_GAMEVER", None)


def t_a_list_that_lost_the_version_is_not_written(tmp):
    """Run in its own process (selftest_full_list_lost_refused.py): it sets its own version setting and exceptions."""
    import subprocess
    t = os.path.join(os.path.dirname(os.path.abspath(__file__)), "selftest_full_list_lost_refused.py")
    env = {k: v for k, v in os.environ.items() if not k.startswith("RM_GAME_VERSION") and k != "RM_RIMWORLD_VERSION_FILE"}
    r = subprocess.run([sys.executable, t], capture_output=True, text=True, env=env,
                       timeout=600)  # budget: danger=a hung child holds the guard's whole selftest; evidence=temp dirs only, no game; longest=2s (2026-12-15)
    check(r.returncode == 0, "a stored list whose Workshop mods lost the game's version is not written (%s)"
          % (r.stdout + r.stderr).strip()[-600:])   # cut-ok: the tail of the child's report


def t_the_msbuild_probe_takes_a_dotnet_with_an_sdk(tmp):
    """A runtime-only dotnet answers `msbuild` with "No .NET SDKs were found": that is no reading of the props (the tip
    verifier's unit PATH, 2026-12-03). The probe takes the first dotnet that lists an SDK, else it could not look."""
    runtime, sdk, broken = (os.path.join(tmp, "dn", n) for n in ("runtime", "sdk", "broken"))
    for path, body in ((runtime, "exit 0"), (sdk, "echo '10.0.404 [/x/sdk]'"), (broken, "echo no; exit 1")):
        _write(path, "#!/bin/sh\n%s\n" % body)
        os.chmod(path, 0o755)
    absent = os.path.join(tmp, "dn", "absent")
    check(msbuild_dotnet([None, absent, runtime, broken, sdk]) == sdk, "a dotnet with no SDK is passed over")
    check(msbuild_dotnet([None, absent, runtime, broken]) is None, "no dotnet with an SDK is could-not-look, never a red")


def t_an_msbuild_probe_that_cannot_take_its_reading_is_not_a_fail(tmp):
    """The probe's own apparatus can fail with the props untouched: msbuild does not load, or the call meets its
    deadline. That is COULD NOT LOOK with the reason, never a FAIL. A wrong answer from an msbuild that runs stays a
    FAIL."""
    fakes = {
        "unloadable": "echo 'The command could not be loaded, possibly because:'; exit 1",
        "wrong": 'case "$2" in *control.proj) echo CONTROL; exit 0;; esac; echo no; exit 1',
    }
    for name, msbuild in fakes.items():
        path = os.path.join(tmp, "probe_fakes", name)
        _write(path, "#!/bin/sh\n%s\n" % msbuild)
        os.chmod(path, 0o755)

    def read(dotnet, run=subprocess.run):
        keep = (globals()["msbuild_dotnet"], subprocess.run, FAILS[:], UNREAD[:])
        out = io.StringIO()
        globals()["msbuild_dotnet"], subprocess.run = (lambda: os.path.join(tmp, "probe_fakes", dotnet)), run
        try:
            with contextlib.redirect_stdout(out):
                try:
                    t_the_build_reads_managed_assemblies_of_the_expected_version(tmp)
                except Exception as e:  # noqa: BLE001 - main() counts a crash as a FAIL; so does this reading
                    check(False, "raised %s" % type(e).__name__)
            return FAILS[len(keep[2]):], out.getvalue()
        finally:
            globals()["msbuild_dotnet"], subprocess.run = keep[0], keep[1]
            FAILS[:], UNREAD[:] = keep[2], keep[3]

    fails, out = read("unloadable")
    check(not fails and "COULD NOT LOOK real MSBuild probe:" in out and "could not be loaded" in out,
          "an msbuild that does not load is could-not-look with its reason (%d fails)" % len(fails))

    real = subprocess.run

    def hung(args, **kw):
        if args[2].endswith("probe.proj"):
            raise subprocess.TimeoutExpired(args, kw.get("timeout"))
        return real(args, **kw)

    fails, out = read("wrong", hung)
    check(not fails and "COULD NOT LOOK real MSBuild probe:" in out and "TimeoutExpired" in out,
          "an msbuild call that meets its deadline is could-not-look (%d fails)" % len(fails))
    fails, out = read("wrong")
    check(len(fails) == 6 and "COULD NOT LOOK" not in out,   # one per probe reading of the props
          "a wrong answer from an msbuild that runs stays a FAIL (%d fails)" % len(fails))


def main():
    tmp = tempfile.mkdtemp(prefix="gv_guard_")
    setting = os.path.join(tmp, "setting_16.props")   # these tests' installs read 1.6 as the expected version
    _write(setting, "<Project><RimWorldExpectedVersion>1.6</RimWorldExpectedVersion>"
                    "<RimWorldReferenceVersion>1.6</RimWorldReferenceVersion></Project>")
    os.environ.update(RM_GAME_VERSIONS_FILE=os.path.join(tmp, "game_versions.json"),
                      RM_GAME_VERSION_CACHE=os.path.join(tmp, "ws_cache.json"), RM_RIMWORLD_VERSION_FILE=setting)
    _write(os.environ["RM_GAME_VERSIONS_FILE"], '{"games": {}}')
    try:
        for fn in (t_the_expected_version_is_one_setting, t_a_reader_of_game_data_gets_the_expected_version,
                   t_rw_game_log_freshness_keeps_subseconds,
                   t_the_companion_project_uses_its_target_layout,
                   t_the_companion_scanner_accepts_waylith_types,
                   t_companion_probe_uses_a_net10_sdk, t_companion_probes_report_only_measured_values,
                   t_a_workshop_mod_that_lost_the_version_rings, t_a_list_that_lost_the_version_is_not_written,
                   t_no_copy_is_made_from_an_install_of_another_version,
                   t_a_kept_copy_takes_no_file_from_a_source_of_another_version,
                   t_a_refresh_from_a_1_7_install_makes_a_whole_1_7_copy,
                   t_game_a_s_list_is_read_on_every_machine,
                   t_a_composed_list_carries_the_version_of_its_game,
                   t_a_named_1_7_game_starts_past_the_driver_warning,
                   t_the_reading_counts_each_game_off_the_expected_version, t_the_standing_reading_rings_one_fixed_alarm,
                   t_the_build_reads_managed_assemblies_of_the_expected_version,
                   t_a_build_without_a_c_workshop_finds_the_workshop_mods_of_the_expected_version,
                   t_the_msbuild_probe_takes_a_dotnet_with_an_sdk,
                   t_an_msbuild_probe_that_cannot_take_its_reading_is_not_a_fail):
            print("-- " + fn.__name__)
            try:
                fn(tmp)
            except Exception as e:  # noqa: BLE001 - a crash in one promise's test is its FAIL, the others still run
                check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
        w = F.World(F.REPO)
        os.environ.update({k: v for k, v in w.env.items() if k in ("RM_INSTANCES_ROOT",)})
        w.versions = os.path.join(tmp, "game_versions.json")      # this machine's exceptions are not the test's
        _write(w.versions, '{"games": {}}')
        # The tests below name Archmagi's games (ArchBig, ArchSmall). A game's name comes from its letter on this machine
        # (game_names.machine), so on SteveDesktop game a reads Steve1 and the kept-game test went red there
        # (2026-12-03). RM_HOST pins the fake world to Archmagi's names on every machine.
        w.env.update(RM_GAME_VERSIONS_FILE=w.versions, RM_GAME_BACKUPS_ROOT=os.path.join(tmp, "no_storage"),
                     RM_GAME_VERSION_CACHE=os.path.join(tmp, "ws_cache.json"), RM_HOST="archmagi")
        try:
            t_the_fake_world_routes_no_real_log(w)
            for fn in (t_a_launch_of_a_game_of_another_version_is_refused, t_rw_game_up_refuses_game_a_of_another_version,
                       t_rw_game_up_starts_a_1_7_game_a, t_a_named_1_7_game_is_seen_up_by_its_own_port_line,
                       t_fake_a_saw_reads_the_configured_log_subfolder,
                       t_a_launch_of_a_game_of_the_expected_version_goes_on, t_a_game_may_be_kept_on_another_version,
                       t_a_companion_build_for_a_game_of_another_version_is_refused,
                       t_the_companion_targets_the_version_its_game_expects):
                print("-- " + fn.__name__)
                try:
                    fn(w)
                except Exception as e:  # noqa: BLE001
                    check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
                w.clear()
        finally:
            w.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    word, rc = verdict(FAILS, UNREAD)
    print("%s selftest_game_version_guard: %d failed, %d could not look%s"
          % (word, len(FAILS), len(UNREAD), (" - " + UE.UNMEASURED_PHRASE) if word == "UNMEASURED" else ""))
    return rc


def verdict(fails, unread):
    """-> (word, exit status). A FAIL wins; else a check that could not look makes the run UNMEASURED, never a pass: exit
    0 there read green on SteveDesktop (no net10.0 SDK in the tip check's unit) where Archmagi read the CS1061 break,
    2026-12-15 (unmeasured_exit.py)."""
    if fails:
        return "FAIL", 1
    return ("UNMEASURED", UE.UNMEASURED_RC) if unread else ("PASS", 0)


if __name__ == "__main__":
    sys.exit(main())
