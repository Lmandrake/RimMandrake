#!/usr/bin/env python3
r"""game_instance.py - which RimWorld on this machine: a name, its environment, and stopping it by process id.

design/RimMandrake/two_rimworld_instances_2026-11-07.md (rung one passed on SteveDesktop, 2026-11-07). An instance is a
letter. `a` is today's game and needs nothing set, so nobody who has not asked changes behaviour. `b` and on run from the
same install with their own data folder, log, bridge port, token and driver lock; RM_GAME_INSTANCE=b says which one a
process means, and game_paths, rimbridge_client and driver_lock follow that name even over a stale RM_GAME_USERDATA
(SteveDesktop's .bashrc exports game a's folder into every shell).

    python3 src/RimMandrake/Utils/game_instance.py env b            export lines: eval "$(... env b)"; nothing for a
    python3 src/RimMandrake/Utils/game_instance.py pid [b]          the pid, or nothing when it is not running
    python3 src/RimMandrake/Utils/game_instance.py stop [PID] [--force] [--instance b] [--for "why"] [--wait-s S]   taskkill /PID, never /IM; only
                                                                    when `rimflow bridge idle` says TAKEABLE
    python3 src/RimMandrake/Utils/game_instance.py stop --broken --instance b  confirm broken disk health, then stop by PID
    python3 src/RimMandrake/Utils/game_instance.py prepare b        seed the folder and its own install (safe while another
                                                                    game runs)
    python3 src/RimMandrake/Utils/game_instance.py install b [--refresh]   copy the install into <root>/b/game (game a's
                                                                    is only read)
    python3 src/RimMandrake/Utils/game_instance.py launch a|b [--wait] [--front "<reason>"]   behind his windows, no
                                                                    focus (launch_behind.py), unless --front names why
    python3 src/RimMandrake/Utils/game_instance.py status
    python3 src/RimMandrake/Utils/game_instance.py free [--busy a] [--for "why"]   the first game a run may take, else 3
    python3 src/RimMandrake/Utils/game_instance.py leftovers        games up with nobody holding them (may be stopped)
    python3 src/RimMandrake/Utils/game_instance.py sizes [--over GB] [--idle-min M] [--stop-free]   private memory of each game, as JSON; a
                                                                    swollen game nobody holds is stopped, a held one never

Exit 0 ok; 1 confirmed stop failed; 2 BLIND (could not look); 3 REFUSED, with the reason.

Whose game is it? Only the process's command line can say, because both games have one image name and one window title:
`-savedatafolder=...\instances\<letter>` is that instance, and anything else is `a` (Steam's launch, a direct launch with
no folder, a private -savedatafolder). The match is on the path's last two parts rather than on this machine's root, so a
shell that resolved the root differently still cannot read B as A. A closing game shows an empty command line in the
process list; the RimWorld 1.7 log header still holds it (_log_owner). A game that neither names is nobody's: stop
refuses, and running() says True, because a guess here is what can kill someone else's game.

Launch recipe fixes from the trial: the token is written from here and read back (Set-Content wrote nothing and raised no
error); Prefs.xml carries a window size beside <fullscreen>False</fullscreen> (the -screen-* flags alone left B
fullscreen); and seeding reads no other game's state, so it works with A up. Player.log sits in the data folder, because
modset_builder builds PLAYERLOG from there. Unity does not rotate under -logfile, so launch moves the old one to .prev.

Game a starts through Steam (steam://rungameid/294100), as it always has, unless Steam will not: a direct game with
steam_appid.txt joins Steam's session for app 294100, and while Steam counts it, rungameid logs `LaunchApp changed task to
WaitingPrevProcess`, then Completed, and starts nothing (MEASURED on Archmagi 2026-11-16 21:21 and 21:23 PST, game b up,
no game a: RIMMANDRAKE_LAUNCH_BOTH_GAMES_STEAM_REFUSES_A_BESIDE_B). launch reads Steam's answer in its console_log.txt
and then starts RimWorldWin64.exe itself, as Steam would: the game folder as working directory, Steam's flags, no
-savedatafolder or -logfile (Unity's own Player.log in LocalLow, which game_paths reads) and no GABP pair (a b-shell
exports one through WSLENV; game a must bind 5174 and write its `Bridge token:` line). So every tool reads it as before.
Steam silent while another game lives is the same direct start; Steam silent with no other game is waited on (its cloud
sync alone took 29 s).
A named game is always started directly, and needs steam_appid.txt (Workshop through Steam); so does a direct game a.
INHERITED_FLAGS (Archmagi's -disable-compute-shaders, a Steam launch option) come from Steam's own last "Game process
added" line, or from a running game's command line, and go on every direct start.

free answers the first game (RM_GAME_INSTANCES, else the games game_names places on this machine) a live run may take: not --busy (a live run of the caller's
already drives it) and `rimflow bridge idle` TAKEABLE for that game. Up or down does not matter, so no run waits for a
game while one is free, and none is handed a game another run holds. leftovers lists games up whose bridge is takeable:
an idle leftover nobody holds, which stop may take down; a held game is never one, and a hold by the asker's own window
is a hold (leftovers asks for every holder, the asker included).

Each named game has its own install (RIMMANDRAKE_SPLIT_SECOND_GAME_MODS_FOLDER_SHARED_WITH_FIRST, rung three of the design
note): <root>/<letter>/game holds a copy of the game's files, its own Mods and its own BridgeTools, so a deploy or a
companion build for b (RM_GAME_INSTANCE=b: game_paths.GAME_DIR and LOCAL_MODS follow it) never writes a folder game a has
loaded. Steam's Workshop folder stays shared: nothing of ours writes there. `install` copies game a's install once (about
2.5 GB, MEASURED 2026-11-20) and only reads game a's folder.

The per-game hold (`pipe off game:a`, control.game_held): while it stands, stop and launch of that game refuse unless the
caller passes despite (the Conductor, on purpose, with its reason), and free and leftovers never offer it.

Selftest: selftest_game_instance.py (two fake games, real processes, no Windows). Planted faults:
selftest_second_game_mutants.py.
"""
import argparse
import atexit
import contextlib
import datetime
import json
import os
import re
import shlex
import shutil
import socket
import select
import subprocess
import sys
import threading
import time
import uuid

_RF = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow")
if _RF not in sys.path:
    sys.path.insert(0, _RF)
if __name__ == "__main__":          # nomad_game imports this module: its Blind must be the one that main() catches
    sys.modules["game_instance"] = sys.modules["__main__"]
import game_names  # noqa: E402  (the one map from a game's letter to its name: ArchBig, ArchSmall, Steve1, Steve2)


def _n(name):
    """-> the name people read for game letter `name` on this machine ('b' -> 'ArchSmall' on Archmagi)."""
    return game_names.show(name)


def _named(fn):
    """launch and stop build their answers from many format strings: each answer, and each refusal, reads the games
    by name (game_names.name_text), whoever calls them (the CLI, maturation's deploy restart)."""
    import functools

    @functools.wraps(fn)
    def wrap(*a, **k):
        try:
            rc, text = fn(*a, **k)
        except Refused as e:
            raise Refused(game_names.name_text(str(e)))
        return rc, game_names.name_text(text)
    return wrap

GAME_EXE = "RimWorldWin64.exe"
# RimWorld 1.7 (Waylith) runs as RimWorld.exe and its folder holds no RimWorldWin64.exe (ArchBig, 1.7.5028, since
# 2026-12-03 13:38 PST). The process list names both, so a 1.7 game is seen; a direct start uses the exe the folder holds.
GAME_EXES = (GAME_EXE, "RimWorld.exe")
DEFAULT = "a"
BASE_PORT = 5174
INSTANCE_ENV = "RM_GAME_INSTANCE"
ROOT_ENV = "RM_INSTANCES_ROOT"
LIST_OK = "GAME-LIST-OK"            # the list's last line: without it an empty answer is a blind instrument, not "no game"
SESSION_OK = "SESSION-OK"           # the session query's last line: without it a missing answer is Blind, not desktop session 1
PORT_LINE = "GABP server connected to GABS on port"     # env mode's line; there is no "Bridge token:" line in that mode
WINDOW = (1280, 720)
INHERITED_FLAGS = ("-disable-compute-shaders",)  # Archmagi's Steam launch option for A; B is started like A on the same GPU
LAUNCH_SEEN_S = 15
STEAM_SEEN_S = 120          # Steam's launch of a: cloud sync took 29 s on 2026-11-16 before the process came
STEAM_ANSWER_S = 15         # its WaitingPrevProcess came 1 s after the URL, both times measured
STEAM_URL = "steam://rungameid/294100"
INSTANCES_ENV = "RM_GAME_INSTANCES"
A_PORT_RE = re.compile(r"\[RimBridge\][^\n]*on port\s+(\d+)")
# --wait's bound. Danger: a game that stays alive but never starts its bridge (a hung load) would hold a --wait caller
# forever; process exit and a failed bridge already end the wait sooner. Evidence of a hung load: none measured yet, so
# the bound sits past the slowest measured cold load (his full list: ~14.5 min on 2026-11-21, ~25 min in the
# rimworld-load-round skill) instead of under it. At 600 s it reported a healthy full-list load as failed (2026-11-21).
WAIT_S = 3600
EX_BLIND, EX_REFUSED = 2, 3
WIN_DIRS = ("/mnt/c/Windows/System32/WindowsPowerShell/v1.0", "/mnt/c/Windows/System32")
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
PREFS_TEMPLATE = os.path.join(REPO, "infrastructure", "stevedesktop", "Prefs.template.xml")
RIMFLOW_CLI = os.path.join(REPO, "src", "RimMandrake", "rimflow", "cli.py")
MINIMAL_LIST = os.path.join(REPO, "infrastructure", "state", "modlists", "ModsConfig.MINIMAL.xml")
SITE_REGISTRY = os.path.join(REPO, "src", "RimMandrake", "Utils", "modcheck", "test_site_saves.json")
# Mod settings that decide which defs exist, so one mod list loads one def set on every game. Cherry Picker's file is the
# campaign's removal list: ArchSmall had none, so its saves kept 66 research projects ArchBig removes and loaded on ArchBig
# with 132 errors (2026-11-27, RIMMANDRAKE_CLASS_SUN_SAVE_LOAD_ERRORS_DLC_WAS_LOADED).
DEF_SHAPING_SETTINGS = ("Mod_3521312241_Mod_CherryPicker.xml",)
# RimWorld 1.7 stops at a modal "Your graphics driver ... is outdated ... Show this warning again next time?" until a hand
# answers it; the answer is Config/DriverWarningDismissed.txt (Steve2, 2026-12-04: 48 minutes at that dialog while Steve1,
# whose Config held the file, went on). A named game gets game a's copy with the def-shaping settings.
SEEDED_CONFIG = DEF_SHAPING_SETTINGS + ("DriverWarningDismissed.txt",)
INSTALL_SUB = "game"                # <root>/<letter>/game: a named game's own install
# What a named game's install copies from game a's (MEASURED 2026-11-20 on Archmagi: about 2.5 GB with Mods). Anything
# else in game a's folder (ModsRetired, _ModsAside, Source, Transient, crash dumps) is not the game's to load.
INSTALL_DIRS = ("Data", "MonoBleedingEdge", "RimWorldWin64_Data", "BridgeTools", "Mods")
# RimWorld 1.7 (Waylith, RimWorld.exe): the engine is the top-level files (about 290: the exe, its DLLs, Assets.zip,
# RimWorld.runtimeconfig.json) and a vulkan folder; every top-level file is copied. A refresh from a 1.7 install over a
# 1.6 copy deletes the 1.6 engine, or exe_in() would still start RimWorldWin64.exe on 1.7 Data
# (RIMMANDRAKE_PLAN_CUTOVER_ALL_GAMES_TO_ONE_SEVEN_HE_SEES_NO_NEED_FOR_ONE_SIX, 2026-12-04).
INSTALL_DIRS_17 = ("Data", "vulkan", "BridgeTools", "Mods")
ENGINE_16 = ("RimWorldWin64.exe", "UnityPlayer.dll", "UnityCrashHandler64.exe", "RimWorldWin64_Data", "MonoBleedingEdge")
INSTALL_FILES = (GAME_EXE, "UnityPlayer.dll", "UnityCrashHandler64.exe", "Version.txt", "steam_appid.txt", "EULA.txt",
                 "Licenses.txt", "SteamInputDefaultConfiguration.vdf")
COPY_TIMEOUT_S = 1800   # danger: a copy that never ends holds the run (robocopy's retry defaults held BENCH 3.6 h on
                        # 2026-11-02, tool_traps.md); the copy of 2.5 GB takes minutes, so 30 min is far past a real one
# What crosses from WSL to python.exe. .claude/settings.json sets the same list for every agent shell, so a game that is
# only named (RM_GAME_INSTANCE=b) still reaches the tool (selftest_game_instance.py name_crosses checks the copy).
_WSLENV = ("RM_GAME_INSTANCE", "RM_GAME_USERDATA/p", "RM_GAME_LOGDIR/p", "GABP_SERVER_PORT", "GABP_TOKEN",
           "RIMFLOW_DRIVER_LOCK/p", "RM_INSTANCES_ROOT/p", "RM_GAME_A_LOGDIR/p", "RM_GAME_A_USERDATA/p",
           "RM_DATA_ROOT/p")   # python.exe cannot run Lodestar's helper: without it a driver-lock tool died RmDataRootUnset
_SAVE_RE = re.compile(r'"-savedatafolder=([^"]*)"|-savedatafolder="([^"]*)"|-savedatafolder=([^\s"]+)', re.I)


def _far(name):
    """The far half of game `name`, whose process runs on another machine (game_names.runs_on; nomad_game.Far)."""
    import nomad_game
    return nomad_game.of(name)


class InstanceError(ValueError):
    """A bad instance name, or a folder that will not hold what it was given. str() is the reason."""


class Blind(RuntimeError):
    """The process list could not be read. Never means "no game"."""


class Refused(RuntimeError):
    """An act that would land on the wrong game or an unmeasured machine. str() is the reason."""


def check_name(name):
    """A game as typed (ArchSmall, archbig, b, game:b, archmagi.b) -> its letter on this machine. Raises InstanceError
    naming an unknown name or another machine's game (game_names.letter)."""
    if name is None or not str(name).strip():
        raise InstanceError("bad game instance %r: name a game (%s)" % (name, game_names.known()))
    try:
        return game_names.letter(name)
    except game_names.GameNameError as e:
        raise InstanceError("bad game instance: %s" % e)


def current():
    """The instance this process means: RM_GAME_INSTANCE, else a."""
    return check_name(os.environ.get(INSTANCE_ENV, "").strip() or DEFAULT)


def port(name=None):
    return BASE_PORT + ord(check_name(name or current())) - ord("a")


def _native(p):
    """The path in this interpreter's form: WSL python gets /mnt/d/x, Windows python gets D:\\x."""
    p = str(p)
    if os.name == "nt":
        m = re.match(r"^/mnt/([a-zA-Z])(?:/(.*))?$", p)
        return "%s:\\%s" % (m.group(1).upper(), (m.group(2) or "").replace("/", "\\")) if m else p
    m = re.match(r"^([A-Za-z]):[\\/]*(.*)$", p)
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/")) if m else p


def win_path(p):
    m = re.match(r"^/mnt/([a-zA-Z])(?:/(.*))?$", p)
    return "%s:\\%s" % (m.group(1).upper(), (m.group(2) or "").replace("/", "\\")) if m else p


def root():
    """RM_INSTANCES_ROOT (SteveDesktop's testcentre_env.sh sets it), else <data root>/instances (rmpaths.py)."""
    v = os.environ.get(ROOT_ENV, "").strip()
    if v:
        return _native(v)
    import rmpaths
    return rmpaths.rm_str("instances")


def data_dir(name=None):
    name = check_name(name or current())
    if name == DEFAULT:
        raise InstanceError("%s has no instance folder: it is Steam's install, in its usual place" % _n(DEFAULT))
    return os.path.join(root(), name)


def log_path(name=None):
    return os.path.join(data_dir(name), "Player.log")


def token_path(name=None):
    return os.path.join(data_dir(name), "bridge_token.txt")


def lock_path(name=None):
    return os.path.join(data_dir(name), "DRIVER_LOCK.json")


def a_game_dir():
    """Game a's install, Steam's (RM_STEAMAPPS, else C:\\Program Files (x86)\\Steam\\steamapps), whatever this shell
    names."""
    import game_paths
    return game_paths.A_GAME_DIR


def game_dir(name=None):
    """The install a game runs from: a's is Steam's; a named game's is <root>/<letter>/game, its own."""
    name = check_name(name or current())
    if name == DEFAULT:
        return a_game_dir()
    return os.path.join(data_dir(name), INSTALL_SUB)


def _same_or_inside(p, top):
    def norm(x):
        return os.path.realpath(_native(x)).replace("\\", "/").rstrip("/").lower()
    return (norm(p) + "/").startswith(norm(top) + "/")


def _copy_tree(src, dst, files=None):
    """robocopy src -> dst (files: only those names, else the whole tree), bounded: /R:2 /W:5 and a timeout. Its exit
    0-7 is success; 8 and up is a failure, raised."""
    argv = ["timeout", "-k", "10", str(COPY_TIMEOUT_S), _exe("robocopy.exe"), win_path(src), win_path(dst)]
    argv += list(files) if files else ["/E"]
    argv += ["/R:2", "/W:5", "/NFL", "/NDL", "/NP", "/NJH"]
    r = _run_again(argv, timeout=COPY_TIMEOUT_S + 30)
    if r.returncode >= 8:       # the source is another game's live Mods folder, and its run may swap a mod under the copy
        r = _run_again(argv, timeout=COPY_TIMEOUT_S + 30)       # (SteveH2, 1 folder of 10,844): a second pass copies the rest
    if r.returncode >= 8 or lost_start(r):
        raise InstanceError("robocopy %s -> %s failed (exit %d): %s" % (
            src, dst, r.returncode, ((r.stdout or "") + (r.stderr or ""))[-600:]))  # cut-ok: the tail of a copy log
    return r.returncode


def _has_game(d):
    return any(os.path.exists(os.path.join(d, x)) for x in GAME_EXES)


def _remove_engine_16(dst):
    """Delete the 1.6 engine left in dst -> [what was deleted]."""
    gone = []
    for x in ENGINE_16:
        p = os.path.join(dst, x)
        if os.path.isdir(p):
            shutil.rmtree(p)
        elif os.path.exists(p):
            os.remove(p)
        else:
            continue
        gone.append(x)
    return gone


def install(name=None, refresh=False, copier=None, source=None, remover=None):
    """Copy game a's install into game `name`'s own folder (game_dir) -> (folder, [what was copied]). Reads game a's
    folder only; refuses a target inside it (or the reverse), so no route writes under game a. Without refresh an
    install that already has its exe is left as it is, so a deploy into it is not undone; refresh copies again over
    it (Mods included: /E adds and updates, never deletes). A 1.7 source (RimWorld.exe) gives every top-level file and
    INSTALL_DIRS_17, and a refresh from it deletes the 1.6 engine (ENGINE_16) left in the copy: each deletion is named in
    the list as "-<name>"."""
    name = check_name(name or current())
    if name == DEFAULT:
        raise InstanceError("%s is Steam's own install; only a named game gets a copy" % _n(DEFAULT))
    src, dst = _native(source or a_game_dir()), game_dir(name)
    if _same_or_inside(dst, src) or _same_or_inside(src, dst):
        raise Refused("%s's install %s and %s's %s overlap: a write for one would land in the other" % (
            _n(name), dst, _n(DEFAULT), src))
    if game_names.runs_on(name):        # another build of the game: Archmagi's Windows files are no source for it
        far = _far(name)
        if not os.path.exists(os.path.join(dst, far.EXE)):
            raise InstanceError("%s's install %s has no %s.\n  REPAIR: python3 src/RimMandrake/Utils/nomad_game.py install %s "
                                "(NomadH1: get the Linux files as %s says under \"The files\")" % (
                                    _n(name), dst, far.EXE, _n(name), far.PAGE))
        return dst, []
    copier = copier or _copy_tree
    remover = remover or _remove_engine_16
    # never a copy from an install of another RimWorld version (2026-12-03: Steam moved game a to 1.7 while every mod,
    # the bridge and the dump are 1.6; design/specs/2026-12-03-game-version-guard/boundary.md)
    import game_version
    try:    # the source must read the version the TARGET game expects (ArchBig may run 1.7 while ArchSmall stays 1.6)
        want = game_version.expected_for(_n(name))
    except game_version.CouldNotLook as e:
        want, why = None, str(e)
    off = game_version.refusal(_n(DEFAULT), src, act="copy from", want=want, expecter=_n(name)) if want else (
        "%s: will not copy from it: the version %s expects could not be read (%s)" % (_n(DEFAULT), _n(name), why))
    kept = _has_game(dst) and not refresh
    if off and not kept:
        raise Refused(off)
    # a kept copy is checked before game a: Steam can replace game a's install (2026-12-03 13:38 PST, RimWorld 1.7.5028
    # left no RimWorldWin64.exe there) while the named game's own copy is whole and is what it runs
    if not _has_game(src) and not kept:
        raise InstanceError("%s's install %s holds no %s" % (_n(DEFAULT), src, " or ".join(GAME_EXES)))
    waylith = not os.path.exists(os.path.join(src, GAME_EXE)) and os.path.exists(os.path.join(src, GAME_EXES[1]))
    if kept:
        # kept as it is (a deploy into it stays), but a top-level file game a has gained since is copied: a
        # steam_appid.txt written after the copy must reach b too, or b starts with no Steam and no Workshop
        gained = [] if off else [f for f in INSTALL_FILES if os.path.exists(os.path.join(src, f))
                                 and not os.path.exists(os.path.join(dst, f))]
        if gained:
            copier(src, dst, gained)
        return dst, gained
    os.makedirs(dst, exist_ok=True)
    done = []
    if waylith:
        files = sorted(f for f in os.listdir(src) if os.path.isfile(os.path.join(src, f)))
        dirs = INSTALL_DIRS_17
    else:
        files = [f for f in INSTALL_FILES if os.path.exists(os.path.join(src, f))]
        dirs = INSTALL_DIRS
    copier(src, dst, files)
    done += files
    for d in dirs:
        if os.path.isdir(os.path.join(src, d)):
            copier(os.path.join(src, d), os.path.join(dst, d), None)
            done.append(d + "/")
    if waylith:
        done += ["-" + x for x in remover(dst)]
    if not os.path.exists(os.path.join(dst, exe_in(src))):
        raise InstanceError("the copy into %s left no %s" % (dst, exe_in(src)))
    return dst, done


def hold_refusal(name, despite=None):
    """-> why game `name` may not be started, stopped or written now, or None. The per-game hold is a live `pipe off
    game:<g>` switch (control.game_held). despite: the caller's reason to act on a held game anyway (the Conductor, on
    purpose); it is said on stderr. A store that cannot be read refuses (could not look is never "not held"), except a
    store that does not exist on this machine: a hold is only ever written into it, so none can stand there."""
    name = check_name(name)
    rf = os.path.join(REPO, "src", "RimMandrake", "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import game_lock
    why, cause = game_lock.pipe_hold(name)
    why = why or cause
    if why and despite:
        sys.stderr.write("game_instance: %s is held (%s); acting anyway: %s\n" % (_n(name), why, despite))
        return None
    if why:
        return ("%s is held: %s\n  what passes: `./pipe on game:%s --why \"...\"`, or the act on purpose with "
                "--despite-hold \"<why>\"" % (_n(name), why, _n(name)))
    return None


def read_token(name=None):
    try:
        with open(token_path(name), encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def ensure_token(name=None):
    """The instance's bridge token, made once and kept, so a loop's exported environment survives a game restart."""
    have = read_token(name)
    if have:
        return have
    path, token = token_path(name), str(uuid.uuid4())
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(token)
        f.flush()
        os.fsync(f.fileno())
    if read_token(name) != token:
        raise InstanceError("the token did not read back from %s" % path)
    return token


def env(name=None):
    """The environment that means this instance. Game a is {}: nothing set is today's game."""
    name = check_name(name or current())
    if name == DEFAULT:
        return {}
    d = data_dir(name)
    have = [v for v in os.environ.get("WSLENV", "").split(":") if v]
    wslenv = have + [v for v in _WSLENV if v not in have]
    out = {INSTANCE_ENV: name, "RM_GAME_USERDATA": d, "RM_GAME_LOGDIR": d, "GABP_SERVER_PORT": str(port(name)),
           "GABP_TOKEN": ensure_token(name), "RIMFLOW_DRIVER_LOCK": lock_path(name), ROOT_ENV: root()}
    # game a's own log folder (SteveDesktop's testcentre_env.sh sets one), kept so `launch a` from this shell reads a's log
    a_log = os.environ.get("RM_GAME_A_LOGDIR") or os.environ.get("RM_GAME_LOGDIR", "")
    if a_log.strip() and not _under_root(a_log):
        out["RM_GAME_A_LOGDIR"] = a_log
    a_data = os.environ.get("RM_GAME_A_USERDATA") or os.environ.get("RM_GAME_USERDATA", "")
    if a_data.strip() and not _under_root(a_data):
        out["RM_GAME_A_USERDATA"] = a_data
    out["WSLENV"] = ":".join(wslenv)
    return out


def _under_root(p):
    """Is path p inside the instances root (a named game's folder, not game a's)?"""
    def norm(x):
        return _native(x).replace("\\", "/").rstrip("/").lower()
    return (norm(p) + "/").startswith(norm(root()) + "/")


def owner(cmdline):
    """The instance a game's command line says it is (see the module text); a game started from a named game's own
    install (<root>/<letter>/game/RimWorldWin64.exe) with no -savedatafolder is that game too."""
    m = _SAVE_RE.search(cmdline or "")
    if not m:
        e = re.search(r"[\\/]instances[\\/]([a-z])[\\/]%s[\\/](?:%s)" % (
            INSTALL_SUB, "|".join(re.escape(x.lower()) for x in GAME_EXES)), (cmdline or "").lower())
        return e.group(1) if e else DEFAULT
    parts = next(g for g in m.groups() if g is not None).replace("\\", "/").rstrip("/").lower().split("/")
    if len(parts) >= 2 and parts[-2] == "instances" and re.fullmatch("[a-z]", parts[-1]):
        return parts[-1]
    return DEFAULT


def _exe(name):
    """A Tailscale SSH session has no Windows dirs on PATH (testcentre_env.sh), so the full path is the fallback."""
    found = shutil.which(name)
    if found:
        return found
    for d in WIN_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return name


def _run(argv, timeout=60):
    return subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                          stdin=subprocess.DEVNULL)


LOST_START_TRIES = 3
# budget: danger=a WSL too busy to start a Windows program gets the same request again at once; ends no work
LOST_START_WAIT_S = 5


def lost_start(r):
    """True when WSL started no Windows program at all (exit 1, "UtilAcceptVsock ... accept4 failed", no output): under
    load that exit 1 reads as robocopy's own "files were copied" (2026-12-23, SteveH1's install without its Mods)."""
    return "UtilAcceptVsock" in (r.stderr or "") and not (r.stdout or "").strip()


def _run_again(argv, timeout=60):
    """_run for a request that is safe to ask again (a read, a copy that overwrites): a lost start is asked again, up to
    LOST_START_TRIES in all. Never for a start or a stop of a game: Windows may still act on the first request."""
    for n in range(LOST_START_TRIES):
        r = _run(argv, timeout=timeout)
        if not lost_start(r) or n + 1 == LOST_START_TRIES:
            return r
        time.sleep(LOST_START_WAIT_S)


def _ps_read(script, timeout=60):
    r = _ps(script, timeout)
    return _run_again(_ps_argv(script), timeout) if lost_start(r) else r


def _ps_argv(script):
    return [_exe("powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", script]


def _ps(script, timeout=60):
    return _run(_ps_argv(script), timeout)


# The game process list in a process that lists often: scene.py lists before each s.run (game_watcher, about 690 runs in
# one DirectSun herd rehearse). A new powershell.exe took 0.60 to 0.84 s a list; one warm powershell.exe answers the
# same query in 0.11 s (SteveDesktop, 2026-12-14). A process turns it on with warm_list() (scene_world.RealWorld on WSL;
# select() reads the pipe, so not on Windows). The warm shell never decides a list when it fails: an answer without
# LIST_OK, an ended shell or one silent for WARM_LIST_S ends it, and a new powershell.exe reads that list, as before.
# Selftest: selftest_game_instance_warm_list.py.
# budget: danger=a warm shell that never answers holds the scene before each run; longest=0.12s (a warm list, SteveDesktop
# budget: 2026-12-14); 10 s is over 10x, and the cold list after it keeps its own 60 s
WARM_LIST_S = 10.0
_WARM = {"on": False, "proc": None, "n": 0}
_WARM_LOCK = threading.Lock()


def _warm_argv():
    return [_exe("powershell.exe"), "-NoProfile", "-NonInteractive", "-Command", "-"]


def _warm_end():
    p, _WARM["proc"] = _WARM.get("proc"), None
    if p is not None:
        try:
            p.kill()
            p.wait(5)
        except (OSError, subprocess.SubprocessError):
            pass


def warm_list(on=True):
    """Answer this process's game process lists from one warm PowerShell (on), or from a new one each time (off, the
    default). Off ends the warm shell."""
    with _WARM_LOCK:
        _WARM["on"] = bool(on) and os.name != "nt"
        if not _WARM["on"]:
            _warm_end()


atexit.register(warm_list, False)


def _warm_ps(script):
    """-> the warm shell's answer to `script` (returncode, stdout, stderr), or None when it is not to be trusted (the
    caller then reads the list with a new powershell.exe)."""
    with _WARM_LOCK:
        if not _WARM["on"]:
            return None
        try:
            p = _WARM.get("proc")
            if p is None or p.poll() is not None:
                p = _WARM["proc"] = subprocess.Popen(_warm_argv(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                     stderr=subprocess.DEVNULL, bufsize=0)
            _WARM["n"] += 1
            mark = "RMWARM_END_%d_%d" % (os.getpid(), _WARM["n"])
            # one line: -Command - runs each line it reads; a failure inside prints an error row, then the mark
            p.stdin.write(("try { %s } catch { 'RMWARM_ERROR ' + $_ }; '%s'\n" % (script, mark)).encode("utf-8"))
            p.stdin.flush()
            buf, end = b"", time.monotonic() + WARM_LIST_S
            while mark.encode() not in buf:
                left = end - time.monotonic()
                if left <= 0 or not select.select([p.stdout], [], [], left)[0]:
                    raise OSError("the warm shell said nothing for %.0f s" % WARM_LIST_S)
                chunk = os.read(p.stdout.fileno(), 65536)
                if not chunk:
                    raise OSError("the warm shell ended")
                buf += chunk
        except (OSError, ValueError, subprocess.SubprocessError):
            _warm_end()
            return None
    text = buf.decode("utf-8", errors="replace").split(mark)[0]
    if LIST_OK not in text.replace("\r", "").splitlines():
        with _WARM_LOCK:
            _warm_end()
        return None
    return subprocess.CompletedProcess(_warm_argv(), 0, text, "")


def exe_in(gdir):
    """The game exe that the install folder gdir holds: RimWorldWin64.exe (1.6), else RimWorld.exe (1.7); GAME_EXE when
    it holds neither, so the start fails by that name."""
    for x in GAME_EXES:
        if os.path.exists(os.path.join(gdir, x)):
            return x
    return GAME_EXE


def _list_script(exes=GAME_EXES):
    # no double quotes: they do not survive the WSL interop command line
    names = " OR ".join("Name=''%s''" % x for x in ((exes,) if isinstance(exes, str) else exes))
    return ("$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; "
            "Get-CimInstance Win32_Process -Filter '%s' | ForEach-Object { '{0}|{1}|s{2}|{3}' -f $_.ProcessId, "
            "([DateTimeOffset]$_.CreationDate).ToUnixTimeMilliseconds(), $_.SessionId, $_.CommandLine }; '%s'" % (names, LIST_OK))


def _session_script():
    # no double quotes: they do not survive the WSL interop command line
    return ("$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; "
            "$p=Get-Process -Id $PID; "
            "$a=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())"
            ".IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator); "
            "'SESSION|{0}|{1}' -f $p.SessionId, $a; '%s'" % SESSION_OK)


def windows_session():
    """-> {'session': int, 'admin': bool} for the Windows session PowerShell starts in from this shell.
    Raises Blind when PowerShell fails or omits SESSION_OK."""
    try:
        r = _ps(_session_script())
    except (OSError, subprocess.SubprocessError) as e:
        raise Blind("the Windows session could not be read: %s: %s" % (type(e).__name__, e))
    lines = (r.stdout or "").replace("\r", "").splitlines()
    if r.returncode != 0 or SESSION_OK not in lines:
        raise Blind("the Windows session could not be read (exit %s): %s" % (r.returncode, (r.stderr or r.stdout or "")))
    for line in lines:
        m = re.match(r"^SESSION\|(\d+)\|(True|False)$", line.strip(), re.I)
        if m:
            return {"session": int(m.group(1)), "admin": m.group(2).lower() == "true"}
    raise Blind("the Windows session answer was malformed: %s" % " / ".join(lines[:5]))


def session_refusal(name, info=None):
    """-> why launching game `name` from this Windows session is refused, or None for a non-elevated desktop session
    (SessionId != 0 and not Administrator). HARNESS_REPAIR_CAUSE_FB21CC5D (2026-12-13): launching Steve2 over Windows
    OpenSSH (`ssh stevedesktop wsl.exe`) started RimWorld in Session 0 as Administrator, breaking SteamAPI.Init() and
    hiding Win32_Process.CommandLine from non-elevated Session-1 callers (blinding game_instance.py pid and testq)."""
    name = check_name(name or current())
    got = windows_session() if info is None else info
    bad = []
    if got["session"] == 0:
        bad.append("Windows session 0 (no desktop display)")
    if got["admin"]:
        bad.append("elevated/Administrator privileges")
    if not bad:
        return None
    return ("%s cannot launch from %s: a game started here breaks SteamAPI and hides its command line from "
            "desktop Session-1 callers, blinding game_instance and testq.\n"
            "  what passes: connect through a non-elevated Session-1 desktop WSL shell "
            "(for Guardian: `ssh mandrake@stevedesktop-wsl`, never Windows OpenSSH `ssh stevedesktop wsl.exe`)"
            % (_n(name), " with ".join(bad)))


def session_guard(name):
    """Raise Refused when this shell's Windows interop is Session 0 or elevated/Administrator."""
    off = session_refusal(name)
    if off:
        raise Refused(off)


LOG_HEAD_BYTES = 4096       # the 1.7 log header is about 600 bytes


def _log_heads():
    """-> the header, as {field: value}, of each game's newest two logs on this machine (RimWorld 1.7 writes Started,
    Process and Command there; a 1.6 log has no such header)."""
    dirs = []
    try:
        dirs = [os.path.join(root(), x, "Logs") for x in sorted(os.listdir(root())) if re.fullmatch("[a-z]", x)]
    except (OSError, RuntimeError):         # RuntimeError: rmpaths knows no data root in this shell
        pass
    for d in dirs + [os.path.dirname(a_player_log())]:
        for f in ("Player.log", "Player-prev.log"):
            try:
                with open(os.path.join(d, f), "rb") as fh:
                    text = fh.read(LOG_HEAD_BYTES).decode("utf-8", "replace").replace("\r", "")
            except OSError:
                continue
            yield dict(re.findall(r"^(Started|Process|Command):[ \t]+(.+)$", text.split("\n\n", 1)[0], re.M))


def _log_owner(pid_, start):
    """-> the instance that the log of process `pid_` (created at `start`, epoch s) names in its own command line, or None.
    One process holds a pid at a time, so a log that this pid started at or after the process's creation is that
    process's log; an older one is of an earlier process with the same number."""
    for head in _log_heads():
        if head.get("Process") != "pid %d" % pid_ or not head.get("Command"):
            continue
        try:
            began = datetime.datetime.strptime(head.get("Started", ""), "%Y-%m-%d %H:%M:%S.%f %z").timestamp()
        except ValueError:
            continue
        if began >= start:
            return owner(head["Command"])
    return None


def games(exe=GAME_EXES):
    """-> [{pid, start (epoch s), session (int or None), cmd, instance}]; instance is None when the command line could
    not be read, this process never read it while the game ran (_SEEN) and no game log names it (_log_owner). Raises
    Blind when the list did not answer: an empty list here is a measured "no game"."""
    try:
        script = _list_script(exe)
        r = _warm_ps(script) or _ps_read(script)
    except (OSError, subprocess.SubprocessError) as e:
        raise Blind("the process list did not answer: %s: %s" % (type(e).__name__, e))
    lines = (r.stdout or "").replace("\r", "").splitlines()
    if r.returncode != 0 or LIST_OK not in lines:
        raise Blind("the process list did not answer (exit %s): %s" % (r.returncode, (r.stderr or r.stdout or "")))
    rows, keys = [], set()
    for line in lines:
        m4 = re.match(r"(\d+)\|(\d*)\|s(\d+)\|(.*)$", line)
        if m4:
            pid_s, start_s, sess_s, cmd_s = m4.group(1), m4.group(2), int(m4.group(3)), m4.group(4)
        else:
            m = re.match(r"(\d+)\|(\d*)\|(.*)$", line)
            if not m:
                continue
            pid_s, start_s, sess_s, cmd_s = m.group(1), m.group(2), None, m.group(3)
        cmd = cmd_s.strip()
        key = (int(pid_s), start_s) if start_s else None
        inst = owner(cmd) if cmd else _SEEN.get(key)
        if inst is None and key and sess_s != 0:    # a session 0 game is a fault that procs() names, never read past
            inst = _log_owner(int(pid_s), int(start_s) / 1000.0)
        if key:
            keys.add(key)
            if inst is not None:
                _SEEN[key] = inst
        rows.append({"pid": int(pid_s), "start": int(start_s) / 1000.0 if start_s else None, "session": sess_s,
                     "cmd": cmd, "instance": inst})
    for gone in set(_SEEN) - keys:      # a process that left the list is forgotten: the memory holds live games only
        del _SEEN[gone]
    return rows


# (pid, creation ms) -> the instance its command line or its log named, for this process's life. A closing RimWorld reads an empty
# command line before it leaves the list; a game this process already attributed keeps its owner then, so another
# instance's stop does not blind this one's launch wait (HARNESS_REPAIR_CAUSE_8B4ECB27, Steve3's graceful stop during
# Steve2's load, 2026-12-14 15:31:49Z). Each look of rw_game.sh is a new process with an empty memory: it reads the
# closing game's log header (HARNESS_REPAIR_CAUSE_0B3F6FA7, SteveH1's reload during Steve1's load, 2026-12-27 04:42:01Z).
# A process that neither names still reads None (Blind). Only games in the newest list are kept.
_SEEN = {}


def procs(name=None):
    """This instance's games as [{pid, start}], oldest pid first. Raises Blind if any game's owner cannot be read."""
    name = check_name(name or current())
    if game_names.runs_on(name):
        return _far(name).procs()
    rows = games()
    unread = [g for g in rows if g["instance"] is None]
    if unread:
        pids_u = [g["pid"] for g in unread]
        s0 = [g["pid"] for g in unread if g.get("session") == 0]
        extra = (" (pid %s in Windows session 0 — likely launched elevated via Windows OpenSSH instead of desktop session 1)" % s0) if s0 else ""
        raise Blind("cannot read the command line of game pid %s, so it cannot be told apart%s" % (pids_u, extra))
    return [{"pid": g["pid"], "start": g["start"]} for g in sorted(rows, key=lambda g: g["pid"]) if g["instance"] == name]


def pids(name=None):
    return [p["pid"] for p in procs(name)]


def alive(pids_):
    """-> those of `pids_` still in the game process list, read by pid alone. For the wait after a stop of pids already
    attributed: a closing RimWorld reads an empty command line before it leaves the list, so pids() raised Blind on our
    own stopped game (Pyrelands visit 5, pid 15352, 2026-11-22 03:45 PST). Raises Blind when the list did not answer."""
    want = set(pids_)
    return sorted(g["pid"] for g in games() if g["pid"] in want)


def pid(name=None):
    """The instance's pid, or None. Two games on one instance share a save folder: say so, and answer the lower."""
    mine = pids(name)
    if len(mine) > 1:
        sys.stderr.write("game_instance: %d games on one instance: pids %s\n" % (len(mine), mine))
    return mine[0] if mine else None


def running(name=None):
    """Is this instance's game up? A game nobody can attribute counts as up. Raises Blind when the list did not answer."""
    name = check_name(name or current())
    if game_names.runs_on(name):
        return bool(procs(name))
    return any(g["instance"] in (name, None) for g in games())


def ps_process(name=None):
    """PowerShell for this instance's game process, for a script that reads `$p = <this>`. No game is @(), which `if ($p)`
    reads as false and a pipeline as nothing ($null would run a pipeline once). The list is read in Python, so there is
    one rule for whose game it is."""
    mine = pid(name)
    return "Get-Process -Id %d -ErrorAction SilentlyContinue" % mine if mine else "@()"


def ps_processes(name=None):
    mine = pids(name)
    return "Get-Process -Id %s -ErrorAction SilentlyContinue" % ",".join(map(str, mine)) if mine else "@()"


def live_holder(name, new_run=False):
    """-> why, when a live process other than this one's own take holds game `name`'s driver lock, else None
    (host_guard.crossing). Every detached run is seat BENCH, so `rimflow bridge idle` reads another BENCH run's hold as
    ours (MEASURED 2026-11-16 23:37 PST: a live BENCH holder on b, and bridge idle said TAKEABLE); the holder's process
    is the run, whatever its seat. A process that inherited its take (RM_HOST_GUARD_GEN) or is the holder's window is
    its own holder and passes."""
    rf = os.path.join(REPO, "src", "RimMandrake", "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import host_guard
    with host_guard.instance_env(None if name == DEFAULT else name):
        return host_guard.crossing(new_run=new_run)


def own_take(name):
    """-> the generation of game `name`'s live take that this process drives under (inherited RM_HOST_GUARD_GEN, or its
    own window's take), else None (host_guard._reentrant). `rw_game.sh down` takes its own RUNNER guard and stops under
    it; `rimflow bridge idle` read that guard as another seat's live hold, and the idle stop was refused 7 times in 7
    on 2026-11-26 (RIMMANDRAKE_UNBLOCK_IDLE_STOP_OWN_RUNNER_REFUSES_SEVEN_TIMES)."""
    rf = os.path.join(REPO, "src", "RimMandrake", "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import host_guard
    with host_guard.instance_env(None if name == DEFAULT else name):
        return host_guard._reentrant(host_guard.lock_path())


def child_env(name, base=None):
    """-> a copy of the environment aimed at game `name`: RM_GAME_INSTANCE, and RIMFLOW_DRIVER_LOCK with it when this
    shell pins one (that variable names the lock of the game RM_GAME_INSTANCE names: `env b` exports both). Changing
    one without the other made a child read game a's lock as game b's (RIMMANDRAKE_BUILD_ONE_GAME_LOCK_CLAIM_FOUR_
    RECORDS_DISAGREE, found by selftest_game_instance 2026-11-21)."""
    env = dict(os.environ if base is None else base)
    have = (env.get(INSTANCE_ENV) or DEFAULT).strip().lower() or DEFAULT
    if name == DEFAULT:
        env.pop(INSTANCE_ENV, None)
    else:
        env[INSTANCE_ENV] = name
    if "RIMFLOW_DRIVER_LOCK" in env and have != name:
        if name == DEFAULT:
            env.pop("RIMFLOW_DRIVER_LOCK")      # game a's own lock: driver_lock's default (none under a test ledger)
        else:
            env["RIMFLOW_DRIVER_LOCK"] = lock_path(name)
    return env


def bridge_host_args(name):
    """["--host", <machine>] when game `name` is this machine's today's game and the machine is not the default bridge
    host, else []. `rimflow bridge idle` with no --host reads ARCHMAGI's lock on every machine (ambient_bridge_host
    answers None for game a), so SteveDesktop's own game a was gated on whoever held Archmagi's bridge, e.g. the
    Conductor's walk (MEASURED 2026-11-20 12:40 PST on Steve's clone: `bridge idle` NOT TAKEABLE, BENCH holds, while
    `--host stevedesktop` said TAKEABLE). A named instance already carries its machine (<host>.<letter>)."""
    if name != DEFAULT:
        return []
    rf = os.path.join(REPO, "src", "RimMandrake", "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import model
    machine = (os.environ.get("RM_HOST") or socket.gethostname()).strip().lower()
    return ["--host", machine] if machine in model.BRIDGE_HOSTS and machine != model.DEFAULT_BRIDGE_HOST else []


def bridge_refusal(name, purpose=None, timeout=120, new_run=False, seat=None, despite=None):
    """None when this seat may stop game `name`, else why not and what would pass. RIMMANDRAKE_GUARD_GAME_STOP_BY_BRIDGE_HOLD
    (GPT review p2.F2: stop used to taskkill with no bridge check). The verdict is rimflow's own, not a second copy:
    `rimflow bridge idle` (the delegated gate) passes a bridge that is free, ours, or stale by the 20-min rule, and his
    OWNER hold only 20 min after his last interaction (an UNMEASURED reading of him refuses); it reads the game's
    driver lock, the one record (game_lock.py). Only its exit 0 with a TAKEABLE line passes: no answer is no permission. seat: the
    caller's seat, passed as `--seat` (the systemd tick names none in its env, and a seatless `rimflow` refuses: "I
    cannot tell which seat I am", RIMMANDRAKE_REPAIR_GIMMESOMESLACK_FORM_REFUSAL_AT_THE_RUN_FIVE); an env seat still
    wins, as in rimflow's own order."""
    purpose = purpose or "stop %s (game_instance.py stop)" % _n(name)
    held = live_holder(name, new_run)
    if held:
        return ("%s is another live driver's: %s\n  what passes: its run ends or releases it (another run's game "
                "is never stopped or handed out)" % (_n(name), held))
    if not new_run and own_take(name) is not None:
        return None          # this process drives under the game's live take: the bridge is ours, whatever its seat
    env = child_env(name)                  # the bridge of the game being stopped, whatever this shell drives
    host = bridge_host_args(name)
    try:
        r = subprocess.run([sys.executable, RIMFLOW_CLI, "bridge", "idle"] + host + ["--for", purpose]
                           + (["--seat", seat] if seat else [])
                           + (["--despite-hold", despite] if despite else []), env=env,
                           capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
        rc, out, text = r.returncode, r.stdout or "", ((r.stdout or "") + (r.stderr or "")).strip()
    except (OSError, subprocess.SubprocessError) as e:
        rc, out, text = None, "", str(e)
    if rc == 0 and re.search(r"^TAKEABLE  ", out, re.M):
        return None
    if rc not in (0, 1):
        text = "UNMEASURED: `rimflow bridge idle` gave no verdict (exit %s): %s" % (rc, text or "no output")
    return ("the bridge does not let this seat stop %s: %s\n  what passes: hold it yourself, then stop again  "
            "rimflow bridge take%s --for \"%s\"  (another seat's live hold needs --force; his OWNER hold is takeable "
            "only 20 min after his last interaction, --force included)"
            % (_n(name), text, " --host " + _n(host[1]) if host else "" if name == DEFAULT else " --host %s" % _n(name),
               purpose))


# stop's wait for the process to be gone. Danger: a game that ignores a graceful close (a modal on screen) would hold
# the caller forever; the bound ends the wait and the stop says "still running" (exit still 0). Without the wait, a launch right after
# a stop saw the closing process, said "already running" and started nothing (ArchBig, 2026-11-26). Hang guard: the
# longest real graceful close is UNMEASURED; seconds were seen (that ArchBig was still up ~1 s after its stop). The CLI
# waits by default; a caller of stop() that does its own wait (maturation's deploy restart) passes nothing and waits not.
STOP_WAIT_S = 120


@_named
def stop(pid_=None, force=False, name=None, purpose=None, despite=None, seat=None, broken=False,
         wait_s=0, sleep=time.sleep, clock=time.time, *, expected_start=None):
    """taskkill by process id -> (exit code, text). With no pid, every game of this instance; a pid must be this
    instance's, or Refused. Raises Blind when ownership cannot be read: nothing is signalled on a guess. Refused too
    while the bridge is not this seat's to act on (bridge_refusal): a stop is a reboot, the agent's to call only when
    the bridge is free, ours, or stale (owner, 2026-09-02; his OWNER hold by card 2026-10-30). A confirmed broken game
    uses the emergency stop rule (CLAUDE.md §Facts you cannot guess), including held games.
    expected_start pins an ordinary stop to a previously measured process (pid and start time)."""
    name = check_name(name or current())
    far = game_names.runs_on(name)
    if far and (broken or pid_ is not None):
        raise Refused("%s runs on %s: stop it by its name (stop --instance %s)" % (_n(name), far, _n(name)))
    if broken:
        import game_watcher
        reading, confirmed = game_watcher.confirm(name)
        if reading.state == "could_not_look":
            raise Blind("%s: %s" % (_n(name), reading.detail))
        if not confirmed or (pid_ is not None and pid_ != reading.pid):
            raise Refused("%s: this stop needs a confirmed broken process (%s: %s)" %
                          (_n(name), reading.state, reading.detail))
        if procs(name) != [{"pid": reading.pid, "start": reading.start}]:
            raise Refused("%s: the confirmed process changed before stop" % _n(name))
        pid_, force = reading.pid, True
        mine = [pid_]
    elif expected_start is not None:
        if procs(name) != [{"pid": pid_, "start": expected_start}]:
            raise Refused("%s: the process changed before stop" % _n(name))
        mine = [pid_]
    else:
        mine = pids(name)
    if pid_ is not None and pid_ not in mine:
        raise Refused("pid %s is not %s's (%s: %s)" % (pid_, _n(name), _n(name), mine or "not running"))
    targets = [pid_] if pid_ is not None else mine
    if not targets:
        return 0, "%s is not running" % _n(name)
    if not broken:
        held = hold_refusal(name, despite)
        if held:
            raise Refused(held)
        why = bridge_refusal(name, purpose, seat=seat, despite=despite)   # his pipe hold, passed on purpose there too
        if why:
            raise Refused(why)
    if far:
        return 0, "%s: %s" % (_n(name), _far(name).stop())
    rc, out = 0, []
    for p in targets:
        try:
            r = _run([_exe("taskkill.exe")] + (["/F"] if force else []) + ["/PID", str(p)])
        except (OSError, subprocess.SubprocessError) as e:
            if not broken:
                raise
            rc, out = 1, [str(e)]
            break
        rc = rc or r.returncode
        out.append(((r.stdout or "") + (r.stderr or "")).strip() or "taskkill /PID %d" % p)
    if rc == 0 and wait_s and not broken:    # the emergency stop is /F and nothing relaunches after it
        end, left = clock() + wait_s, targets
        try:
            while left:
                left = alive(left)        # by pid: a closing game reads an empty command line (alive's note)
                if not left or clock() >= end:
                    break
                sleep(0.5)
        except Blind as e:
            out.append("UNMEASURED whether %s is gone: %s" % (_n(name), e))
            left = []
        if left:      # exit stays 0: the stop was sent, and callers escalate to --force by their own wait
            out.append("%s still running after %g s: pid %s (a graceful stop only asks; --force takes it)" %
                       (_n(name), wait_s, ", ".join(map(str, left))))
    if broken:
        out.insert(0, "%s %s pid %d: %s (%s)" %
                   ("STOP FAILED" if rc else "STOPPED", _n(name), pid_, reading.state, reading.detail))
        rc = int(rc != 0)
    return rc, "\n".join(out)


# ---------------------------------------------------------------- seeding and launching a named instance

def _set_pref(text, tag, value, keep=False):
    m = re.search(r"<%s>[^<]*</%s>" % (tag, tag), text)
    if m:
        return text if keep else text[:m.start()] + "<%s>%s</%s>" % (tag, value, tag) + text[m.end():]
    at = re.search(r"<fullscreen>[^<]*</fullscreen>|<PrefsData>", text)
    if not at:
        raise InstanceError("Prefs has no place for <%s>" % tag)
    return text[:at.end()] + "\n  <%s>%s</%s>" % (tag, value, tag) + text[at.end():]


NO_AUTOSAVE_DAYS = "10000"      # the engine counts them in ticks as an int: 35,792 days or more overflow, and it saves on every tick


def seed_prefs(path, headless=False):
    """Prefs.xml with no fullscreen, runInBackground on, and a window size unless it already has one. Without the size B
    runs fullscreen whatever the flags say (MEASURED); without runInBackground it stops advancing unfocused.
    headless: and no autosave. The engine runs the autosave as a long event that waits until its window was drawn, and a
    headless game draws none: on day 14 (tick 840000) NomadH3 stood still for good, twice (2026-12-24)."""
    text = _seeded_prefs(path, headless)
    if text is not None:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)


def silence_prefs(path):
    """Master and music volume 0 in the Prefs.xml at `path` (from the template when there is none) -> True when it changed the file.
    launch_behind.silent_start asks it before each start: a game that he heard in a walk never starts loud for a test."""
    src = path if os.path.exists(path) else PREFS_TEMPLATE
    with open(src, encoding="utf-8", newline="") as f:
        was = f.read()
    text = was
    for tag in ("volumeMaster", "volumeMusic"):
        have = re.search(r"<%s>([^<]*)</%s>" % (tag, tag), text)
        if not have or have.group(1).strip() != "0":
            text = _set_pref(text, tag, "0")
    if src == path and text == was:
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return True


def _seeded_prefs(path, headless=False):
    """-> the Prefs.xml text seed_prefs would write at PATH, or None when the file already reads so. _unseeded asks without
    `headless`: a headless game that is up is not refused for its autosave, which its next start puts off."""
    src = path if os.path.exists(path) else PREFS_TEMPLATE
    with open(src, encoding="utf-8", newline="") as f:
        was = f.read()
    text = _set_pref(_set_pref(was, "fullscreen", "False"), "runInBackground", "True")
    text = _set_pref(_set_pref(text, "screenWidth", WINDOW[0], keep=True), "screenHeight", WINDOW[1], keep=True)
    if headless:
        text = _set_pref(text, "autosaveIntervalDays", NO_AUTOSAVE_DAYS)
    return text if src != path or text != was else None


def _unseeded(name, d):
    """-> what prepare would still have to write into game NAME's folder D besides its companion profile, [] when it is
    seeded already. A running game rewrites Prefs.xml from memory on exit, so a seed written under it is lost."""
    gaps = [] if _has_game(game_dir(name)) else ["its install"]
    gaps += [] if read_token(name) else ["its bridge token"]
    gaps += [] if os.path.exists(os.path.join(d, "Config", "ModsConfig.xml")) else ["Config/ModsConfig.xml"]
    return gaps + ([] if _seeded_prefs(os.path.join(d, "Config", "Prefs.xml")) is None else ["Config/Prefs.xml"])


def a_saves_dir():
    """Game a's own Saves folder (LocalLow), whatever game this shell names: the registered site saves live there. It lies
    beside game a's Config (a_config_dir: RM_GAME_A_USERDATA's, else the default user's, else the one Windows user's that
    holds RimWorld's); the default user's path alone sent walk_stage on SteveDesktop (user sjlewis) to rebuild every walk
    map (2026-12-12)."""
    import game_paths
    cfg = a_config_dir()
    for config, root in ((os.path.join(game_paths._DEF_LOW_WIN, "Config"), game_paths._DEF_LOW_WIN),
                         (os.path.join(game_paths._DEF_LOW_WSL, "Config"), game_paths._DEF_LOW_WSL)):
        if cfg == config:      # a Windows spelling on a Linux shell: os.path.dirname cannot split it
            return game_paths.resolve(os.path.join(game_paths._DEF_LOW_WIN, "Saves"),
                                      os.path.join(game_paths._DEF_LOW_WSL, "Saves"))
    return os.path.join(os.path.dirname(cfg), "Saves")


def _registered_saves(registry):
    """Every save name the site registry (modcheck/test_site_saves.json) records, at any depth under a `save` key."""
    with open(registry, encoding="utf-8") as f:
        doc = json.load(f)
    names, todo = set(), [doc]
    while todo:
        x = todo.pop()
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "save" and isinstance(v, str) and v:
                    names.add(v)
                else:
                    todo.append(v)
        elif isinstance(x, list):
            todo.extend(x)
    return names


def seed_site_saves(name=None, source=None, registry=SITE_REGISTRY):
    """-> the names copied. A named game has its own Saves folder, and the registered site saves were made on ArchBig, so a
    Pyrelands check on ArchSmall read "SiteError: programState 'Entry'" for a save it never had (2026-11-25 06:18 PST,
    RIMMANDRAKE_RERUN_TWO_HARNESS_REPAIRS_ON_FREE_ARCHMAGI_GAME). Copies each registered save the named game lacks from
    ArchBig's folder; never overwrites one it has, never copies one ArchBig lacks, never writes ArchBig's folder."""
    name = check_name(name or current())
    if name == DEFAULT:
        return []
    src, dst = source or a_saves_dir(), os.path.join(data_dir(name), "Saves")
    os.makedirs(dst, exist_ok=True)
    done = []
    for n in sorted(_registered_saves(registry)):
        s, d = os.path.join(src, n + ".rws"), os.path.join(dst, n + ".rws")
        if os.path.exists(d) or not os.path.isfile(s):
            continue
        shutil.copyfile(s, d + ".part")
        os.replace(d + ".part", d)
        done.append(n)
    return done


USERS_ROOT = r"C:\Users" if os.name == "nt" else "/mnt/c/Users"     # a test's own; Windows Python reads C:\ itself


def a_config_dir():
    """Game a's own Config folder (LocalLow), whatever game this shell names: RM_GAME_A_USERDATA's, else the default
    user's (Archmagi's Mandrake), else the one Windows user's LocalLow that holds RimWorld's Config (SteveDesktop:
    sjlewis). 2026-12-04: with every game expecting 1.7 the Workshop check read game a's list on SteveDesktop through
    ssh with no test-centre environment, and the default user's path made the reading COULD NOT LOOK on every beat."""
    import game_paths
    given = os.environ.get("RM_GAME_A_USERDATA", "").strip()
    if given:
        return os.path.join(given, "Config")
    if os.path.isdir(game_paths._DEF_LOW_WSL) or not os.path.isdir(USERS_ROOT):
        return game_paths.resolve(os.path.join(game_paths._DEF_LOW_WIN, "Config"),
                                  os.path.join(game_paths._DEF_LOW_WSL, "Config"))
    import glob
    hits = glob.glob(os.path.join(USERS_ROOT, "*", "AppData", "LocalLow", "Ludeon Studios", "RimWorld by Ludeon Studios",
                                  "Config"))
    if len(hits) == 1:
        return hits[0]
    return game_paths.resolve(os.path.join(game_paths._DEF_LOW_WIN, "Config"), os.path.join(game_paths._DEF_LOW_WSL, "Config"))


def seed_def_settings(name=None, source=None):
    """-> the names copied. Each SEEDED_CONFIG file of ArchBig's Config goes into the named game's Config when the
    named game lacks it or holds a different one: ArchBig's is the curated copy. Never copies a file ArchBig lacks, never
    deletes, never writes ArchBig's folder; every other mod setting stays the named game's own."""
    name = check_name(name or current())
    if name == DEFAULT:
        return []
    src, dst = source or a_config_dir(), os.path.join(data_dir(name), "Config")
    os.makedirs(dst, exist_ok=True)
    done = []
    for n in SEEDED_CONFIG:
        s, d = os.path.join(src, n), os.path.join(dst, n)
        if not os.path.isfile(s):
            continue
        with open(s, "rb") as f:
            want = f.read()
        if os.path.isfile(d):
            with open(d, "rb") as f:
                if f.read() == want:
                    continue
        with open(d + ".part", "wb") as f:
            f.write(want)
        os.replace(d + ".part", d)
        done.append(n)
    return done


def prepare(name=None):
    """Seed the folder a named instance needs. It reads no other game's state, so it works while A runs; it refuses while
    its own game runs and the folder is not seeded yet: that game rewrites Prefs from memory on exit. A running game whose
    folder is seeded already (live 2026-11-23: Steve2's worker keeps its game up between jobs, and 46 of 53 Steve2 jobs
    were refused at this step) only gets its companion profile renewed, as game a's `rw_game.sh init` does. Keeps
    whatever list and Prefs are already there."""
    name = check_name(name or current())
    d = data_dir(name)
    if re.search(r"\s", d):
        raise Refused("instance folder %r has whitespace: the launch's -savedatafolder is unquoted, as measured" % d)
    # a far game reads this folder only at its start: whether it runs changes nothing here, and Nomad may not answer
    up = not game_names.runs_on(name) and running(name)
    if up and _unseeded(name, d):
        raise Refused("%s is running; it rewrites Prefs.xml on exit, so %s cannot be seeded now. Stop it first" % (
            _n(name), ", ".join(_unseeded(name, d))))
    for sub in ("Config", "JawaBench"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    try:
        seed_site_saves(name)
    except (OSError, ValueError) as e:      # a check on a save b lacks still says so by name (SiteError), so go on
        sys.stderr.write("game_instance: could not seed %s's site saves from ArchBig's: %s\n" % (_n(name), e))
    if not up:
        install(name)
        ensure_token(name)
        seed_prefs(os.path.join(d, "Config", "Prefs.xml"), headless=game_names.is_headless(name))
        try:
            seed_def_settings(name)
        except (OSError, ValueError) as e:  # the game still starts; its def set then differs from ArchBig's, said here
            sys.stderr.write("game_instance: could not copy ArchBig's def-shaping mod settings to %s: %s\n" % (_n(name), e))
        mods = os.path.join(d, "Config", "ModsConfig.xml")
        if not os.path.exists(mods):
            shutil.copyfile(MINIMAL_LIST, mods)
    expires = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 30 * 86400))
    with open(os.path.join(d, "JawaBench", "companion_profile.json"), "w", encoding="utf-8") as f:
        json.dump({"profile": "test", "expiresUtc": expires, "campaignSaves": "",
                   "why": "second game %s: the game and every save in %s are the runner's (game_instance prepare)"
                   % (name, win_path(d))}, f, indent=2)
    return d


def _steam_running():
    """Is Steam up? Raises Blind when Windows could not be asked (the WSL link drops for minutes): that is never "no"."""
    r = _ps("(Get-Process steam -ErrorAction SilentlyContinue | Select-Object -First 1).Id; '%s'" % LIST_OK)
    lines = (r.stdout or "").replace("\r", "").split()
    if LIST_OK not in lines:
        raise Blind("could not ask Windows whether Steam runs (rc %s): %s" % (r.returncode, (r.stderr or "").strip()))
    return any(l.isdigit() for l in lines)


def _need_appid(what, name=DEFAULT):
    gd = game_dir(name)
    if not os.path.exists(os.path.join(gd, "steam_appid.txt")):
        raise Refused("%s holds no steam_appid.txt, so %s would get no Steam and no Workshop mods; write 294100 into it "
                      "(Valve's documented file; Steam's own launch of game a is unchanged by it)" % (gd, what))


def steam_log_path():
    """Steam's console_log.txt: Steam's install is three folders above game a's common/RimWorld (never a named game's
    own install, which is not under Steam)."""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(a_game_dir()))), "logs", "console_log.txt")


def _steam_log_tail(start=None, size=2 << 20):
    """-> (text from byte `start`, or the last `size` bytes; the end offset). ("", None) when it cannot be read."""
    try:
        with open(steam_log_path(), "rb") as f:
            f.seek(0, 2)
            end = f.tell()
            f.seek(start if start is not None and start <= end else max(0, end - size))
            return f.read().decode("utf-8", "replace").replace("\r", ""), end
    except OSError:
        return "", None


def steam_flags():
    """The INHERITED_FLAGS on Steam's own last launch of the game (its "Game process added" line for app 294100 with no
    -savedatafolder): where Archmagi's -disable-compute-shaders comes from, read from Steam itself."""
    text, _ = _steam_log_tail()
    added = [ln for ln in text.splitlines() if "Game process added : AppID 294100" in ln and "-savedatafolder" not in ln]
    last = added[-1].split() if added else []
    return [f for f in INHERITED_FLAGS if f in last or f + '",' in last]


def inherited_flags(rows=None):
    """INHERITED_FLAGS from Steam's last launch, or any running game's command line (a b started beside a carries them)."""
    cmds = [(g["cmd"] or "").split() for g in (games() if rows is None else rows)]
    have = set(steam_flags()) | {f for f in INHERITED_FLAGS for c in cmds if f in c}
    return [f for f in INHERITED_FLAGS if f in have]


def _steam_answer(start, sleep, clock):
    """-> 'refused' (WaitingPrevProcess), 'working' (any other LaunchApp task after start), or None (nothing said in
    STEAM_ANSWER_S, or the log unreadable)."""
    t0 = clock()
    while True:
        text, _ = _steam_log_tail(start)
        tasks = re.findall(r"GameAction \[AppID 294100, ActionID \d+\] : LaunchApp changed task to (\w+)", text)
        if "WaitingPrevProcess" in tasks:
            return "refused"
        if [t for t in tasks if t not in ("CheckShaderDepotManifest", "Completed")] or "Game process added" in text:
            return "working"
        if clock() - t0 >= STEAM_ANSWER_S or start is None:
            return None
        sleep(1)


def _steam_url():
    subprocess.run([_exe("cmd.exe"), "/c", "start", "", STEAM_URL], cwd="/mnt/c" if os.path.isdir("/mnt/c") else None,
                   capture_output=True, timeout=60, stdin=subprocess.DEVNULL)


def _start_direct_a(flags, front=None):
    """RimWorldWin64.exe as Steam starts it: the game folder, Steam's flags, no GABP pair (port 5174, the token line)."""
    import launch_behind
    gd = win_path(a_game_dir())
    script = launch_behind.start_script("%s\\%s" % (gd, exe_in(a_game_dir())), gd, flags,
                                        env_remove=("GABP_SERVER_PORT", "GABP_TOKEN"), front=front)
    r = _ps(script)
    if r.returncode != 0:
        raise Refused("the start of %s failed (exit %d): %s" % (GAME_EXE, r.returncode, (r.stderr or "").strip()))


def fire_a(sleep=time.sleep, clock=time.time, front=None):
    """Send game a's launch -> (route, text): 'steam' when Steam took it (or is still working on it), 'direct' when
    Steam refused it, or said nothing while another game lives, and this started the exe itself. Waits for nothing
    else; the caller waits for the process (launch, launch_ready). Both starts run inside launch_behind.guarded: the
    game opens behind his windows and takes no focus, unless front names a reason."""
    import launch_behind
    with _log_window(DEFAULT, "the start of %s" % _n(DEFAULT), sleep, clock) as w:
        (route, text), note = launch_behind.guarded(lambda: _fire_a(sleep, clock, front), a_player_log(), front, game=DEFAULT)
        w.wait_open(lambda: pid(DEFAULT), sleep=sleep, clock=clock)
    return route, "; ".join(x for x in (text, note, w.text()) if x)


@contextlib.contextmanager
def _log_window(name, purpose, sleep=time.sleep, clock=time.time):
    """log_route.window for a start of game `name`, its refusals and failures as Refused: on RimWorld 1.7 a start with no
    route of its own truncates the live Player.log of the machine's other game (log_route.py,
    design/specs/2026-12-04-one-log-per-game/boundary.md)."""
    import log_route
    try:
        with log_route.window(name, purpose, sleep, clock) as w:
            yield w
    except log_route.Refused as e:
        raise Refused(str(e))
    except OSError as e:
        raise Refused("the Player.log route of %s failed (%s: %s); not starting it, as its start could truncate the "
                      "other game's live log (log_route.py status)" % (_n(name), type(e).__name__, e))


def _fire_a(sleep, clock, front=None):
    rows = games()
    others = sorted({g["instance"] or "?" for g in rows if g["instance"] != DEFAULT})
    _, start = _steam_log_tail()
    _steam_url()
    said = _steam_answer(start, sleep, clock)
    if said == "working" or (said is None and not others):
        return "steam", "through Steam (%s)" % ("Steam is launching it" if said else "Steam has not said yet; no other game up")
    _need_appid("%s started directly" % _n(DEFAULT))
    flags = inherited_flags(rows)
    _start_direct_a(flags, front)
    return "direct", ("directly (Steam %s while %s runs), flags %s" % (
        "answered WaitingPrevProcess" if said else "said nothing", ",".join(_n(o) for o in others) or "?", " ".join(flags) or "none"))


def a_player_log():
    """Game a's Player.log from any shell: a b-shell's RM_GAME_LOGDIR is b's folder (env), so RM_GAME_A_LOGDIR, which
    env() keeps when it replaces one, then game_paths' own reading in a shell on game a, then its default LocalLow. Each
    folder is read by game_paths.player_log_in (Logs, or Logs.a once log_route made it; never the Logs junction)."""
    import game_paths
    keep = os.environ.get("RM_GAME_A_LOGDIR", "").strip()
    if keep:
        return game_paths.player_log_in(_native(keep))
    if current() == DEFAULT:
        return game_paths.PLAYER_LOG
    have = os.environ.get("RM_GAME_LOGDIR", "").strip()
    if have and not _under_root(have):
        return game_paths.player_log_in(_native(have))
    return game_paths.player_log_in(game_paths.resolve(game_paths._DEF_LOW_WIN, game_paths._DEF_LOW_WSL))


def _launch_a(wait, wait_s, sleep, clock, front=None):
    log = a_player_log()
    t0 = clock()
    t_file = time.time()
    route, how = fire_a(sleep, clock, front)
    t_fired = clock()           # Steam's answer may have taken STEAM_ANSWER_S; the process window starts now
    up, seen_s = None, STEAM_SEEN_S if route == "steam" else LAUNCH_SEEN_S
    while up is None and clock() - t_fired < seen_s:
        up = pid(DEFAULT)
        if up is None:
            sleep(1)
    if up is None:
        return 1, "no game a process %d s after the launch, %s" % (seen_s, how)
    if not wait:
        return 0, "started game a %s, pid %d" % (how, up)
    while clock() - t0 < wait_s:
        text = ""
        try:
            if os.path.getmtime(log) >= t_file - 5:
                text = _read(log)
        except OSError:
            pass
        m = A_PORT_RE.search(text)
        if m and int(m.group(1)) == port(DEFAULT):
            return 0, "started game a %s, pid %d, bridge on port %d after %d s" % (how, up, port(DEFAULT), clock() - t0)
        if m or "[RimBridge] Failed to start server" in text:
            return 1, "game a pid %d, %s: its bridge is not on port %d (%s): a GABP pair reached it, or the port is taken" % (
                up, how, port(DEFAULT), m.group(0) if m else "Failed to start server")
        if up not in pids(DEFAULT):
            return 1, "game a exited during the load (%s); last of %s:\n%s" % (how, log, text[-1500:])  # cut-ok: the tail of a game log the message names; the log is the full text
        sleep(5)
    return 1, "no port line in %s after %d s; game a pid %d (%s) is left running" % (log, wait_s, up, how)


def version_guard(name):
    """Raise Refused when the game's install does not read the RimWorld version our work expects (src/RimWorldVersion.txt),
    or its version cannot be read. A named game is read after prepare, which makes its copy (from an install of the
    expected version only)."""
    import game_version
    off = game_version.refusal(_n(name), game_dir(name))
    if off:
        raise Refused(off)


# Danger guarded: one copy per launch grows the archive without end. Measured logs are 0.04-0.6 MB (instances b and c,
# 2026-12-20; Archmagi's launch_ready archive: 221 logs in 126 MB), so 60 per game is under 40 MB and spans weeks of runs.
LOG_ARCHIVE_KEEP = 60


def _logs_of(name):
    """-> the log files a start of game `name` rotates away: game a's Player.log; a named game's -logfile and Logs log."""
    return [a_player_log()] if name == DEFAULT else _named_logs(name, data_dir(name))


def _log_archive_dir(name):
    """launch_ready's archive (scratch/playerlog_archive/<game>): one place holds every game's old logs."""
    import rmpaths
    return os.path.join(rmpaths.rm_str("scratch"), "playerlog_archive", name)


def archive_logs(name):
    """Copy each log a start of `name` is about to rotate away into its archive -> the copies made. A relaunch keeps
    only one .prev (Unity's Player-prev.log in 1.7, our own .prev in 1.6), so the session before it was lost
    (SharedWorkSpots-20261217T032942Z: about 900,000 ticks of log evidence). Copied, never moved: a reader of the live log
    still finds it. Named by the log's own mtime, so a log already kept is not copied twice. Never raises: a launch never
    fails on its archive."""
    made = []
    try:
        dst_dir = _log_archive_dir(name)
        for i, src in enumerate(_logs_of(name)):
            if not os.path.isfile(src) or not os.path.getsize(src):
                continue
            stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(os.path.getmtime(src)))
            dst = os.path.join(dst_dir, "Player.%s.%d.log" % (stamp, i))
            if os.path.exists(dst):
                continue
            os.makedirs(dst_dir, exist_ok=True)
            shutil.copy2(src, dst)
            made.append(dst)
        if made:
            old = sorted((os.path.join(dst_dir, f) for f in os.listdir(dst_dir)), key=os.path.getmtime)
            for f in old[:-LOG_ARCHIVE_KEEP]:
                os.remove(f)
    except OSError as e:
        print("log archive: COULD NOT COPY (%s: %s); the launch goes on" % (type(e).__name__, e), file=sys.stderr)
    return made


@_named
def launch(name=None, wait=False, wait_s=WAIT_S, sleep=time.sleep, clock=time.time, despite=None, front=None):
    """Start a game -> (exit code, text). Game a through Steam, or directly when Steam will not (fire_a); a named game
    directly. Raises Refused for no Steam, a direct start with no steam_appid.txt, or a game whose Version.txt does not
    read the expected RimWorld version (version_guard); a game already up is ok, with its
    pid. wait: until this run's log has the port line. Every start opens behind his windows and takes no focus
    (launch_behind.guarded); front="<reason>" (an owner sitting) lets it come to the front."""
    name = check_name(name or current())
    far = game_names.runs_on(name)
    up = None if far else pid(name)     # a far game is up for its holder only: _launch_far reads whose start it is
    if up:
        return 0, "game %s already running, pid %d" % (name, up)
    held = hold_refusal(name, despite)
    if held:
        raise Refused(held)
    if far:
        return _launch_far(name, wait, wait_s, sleep, clock)
    session_guard(name)
    if not _steam_running():
        raise Refused("Steam is not running, and a game started now would have no Workshop mods (rw_game.sh up starts it)")
    archive_logs(name)
    if name == DEFAULT:
        version_guard(name)
        stamped = launch_stamp(name)
        line = list_line(name)
        rc, text = _launch_a(wait, wait_s, sleep, clock, front)
        return rc, "%s; %s%s" % (text, line, stamped)
    d = prepare(name)
    version_guard(name)
    _need_appid("game %s" % name, name)
    stamped = launch_stamp(name)
    line = list_line(name)
    rc, text = _launch_named(name, d, wait, wait_s, sleep, clock, front)
    return rc, "%s; %s%s" % (text, line, stamped)


def _launch_far(name, wait, wait_s, sleep, clock):
    """The start of a game whose process runs on another machine, under the caller's own live hold only: the end of that
    hold is what stops the game (nomad_game.keep). A Steam, a desktop session and a window have no part in it."""
    far = _far(name)
    other = live_holder(name)
    if other:
        raise Refused("%s is another live driver's: %s" % (_n(name), other))
    cur, problem = far.holder()
    if problem:
        raise Blind("the lock of %s is %s" % (_n(name), problem))
    if cur is None:
        raise Refused("nobody holds %s, so nothing would stop it on %s.\n  REPAIR: python3 src/RimMandrake/rimflow/game_lock.py "
                      "claim %s --for \"<what>\"" % (_n(name), game_names.runs_on(name), _n(name)))
    if far.started_under(cur.get("generation")):
        return 0, "game %s already running on %s" % (name, game_names.runs_on(name))
    archive_logs(name)
    prepare(name)
    version_guard(name)
    off = far.version_refusal()
    if off:
        raise Refused(off)
    stamped = launch_stamp(name)
    line = list_line(name)
    try:
        rc, text = far.launch(cur.get("generation"), wait, wait_s, sleep, clock)
    except far.Fault as e:
        rc, text = 1, "%s did not start: %s" % (_n(name), e)
    return rc, "%s; %s%s" % (text, line, stamped)


def launch_stamp(name):
    """stamp_list on the list and the install of the game `name` is about to start, after every_list_mods.ensure put the mods
    that every game loads into that list (South Draws Front), whoever wrote it."""
    try:
        import every_list_mods
        said = every_list_mods.ensure(mods_config(name), game_dir(name))[1]
    except Exception as e:      # noqa: BLE001 - a launch never fails on this step
        said = "; the mods of every list COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)
    return said + stamp_list(mods_config(name), game_dir(name))


def stamp_list(config, install_dir):
    """Give the list the coming load reads the <version> of the game that reads it, when its major.minor differs.

    Danger: RimWorld resets a ModsConfig.xml stamped for another major.minor to Core + DLC and says so only in its
    log, so the load runs without the mods. A run's own script wrote a list stamped 1.6 and its full-list load never
    reached the bridge in 45 minutes (HanSolo FirstLanding-20261220T003459Z NOTES.md; RimMandrake lesson
    20261206T074725Z); every launch passes here, whoever wrote the list. modlist_swap.stamp_live is the one stamper.
    -> "" when nothing changed, else "; list restamped <old> -> <new>" or "; list stamp COULD NOT LOOK (...)". Never
    raises: a launch never fails on its stamp."""
    def stamp():
        with open(config, encoding="utf-8-sig", errors="replace") as f:
            m = re.search(r"<version>([^<]*)</version>", f.read())
        return m.group(1).strip() if m else None

    def mm(v):
        m = re.match(r"\s*(\d+)\.(\d+)", v or "")
        return m.groups() if m else None
    try:
        import game_version
        import modlist_swap
        have = game_version.installed(install_dir)[0]
        old = stamp()
        modlist_swap.stamp_live(config, have=have)
        new = stamp()
    except Exception as e:      # noqa: BLE001 - CouldNotLook (no Version.txt, no list) and any read fault
        return "; list stamp COULD NOT LOOK (%s: %s): a list of another major.minor loads as Core + DLC" % (
            type(e).__name__, e)
    if mm(new) != mm(have):
        return "; list stamp FAILED: the list reads %s and the game %s, so the load resets it to Core + DLC" % (new, have)
    return "; list restamped %s -> %s" % (old, new) if new != old else ""


def mods_config(name=None):
    """The ModsConfig.xml that the named game's next load reads: ArchBig's LocalLow Config, else <root>/<letter>/Config."""
    name = check_name(name or current())
    if name == DEFAULT:
        return os.path.join(a_config_dir(), "ModsConfig.xml")
    return os.path.join(data_dir(name), "Config", "ModsConfig.xml")


def list_line(name):
    """The launch's list line (list_journal.launch_line): what the load reads, against modset_builder's last write of
    it (RIMMANDRAKE_TRACE_ARCHSMALL_TIER_SWAP_UNDONE_BEFORE_LAUNCH). Never raises: a launch never fails on its line."""
    try:
        import list_journal
        return list_journal.launch_line(mods_config(name), name, label=_n(name))
    except Exception as e:      # noqa: BLE001
        return "list: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)


def _named_logs(name, d):
    """-> the logs a named game may write: its -logfile (1.6) and its own folder's Logs/Player.log (1.7, where log_route
    points the user's Logs junction during the named game's start). No log of another game: the default 1.7 log of game
    a's user holds game a's lines (design/specs/2026-12-04-one-log-per-game/boundary.md)."""
    return [log_path(name), os.path.join(d, "Logs", "Player.log")]


def _fresh_text(paths, since):
    """-> the text of each of `paths` written at or after `since` (epoch seconds), joined."""
    parts = []
    for p in paths:
        try:
            if os.path.getmtime(p) >= since:
                parts.append(_read(p))
        except OSError:
            continue
    return "\n".join(parts)


# The 1.7 engine's switches for a game with no window (RimWorldWaylith Program.cs reads -Headless: no graphics device, no
# sound, the game loop runs) and with no crash dialog, which nobody could close. The 1.6 switches -batchmode -nographics
# mean nothing to it. Page: design/specs/2026-12-23-more-test-games/boundary.md.
HEADLESS_ARGS = ("-Headless", "-NoCrashDialog")


def _launch_named(name, d, wait, wait_s, sleep, clock, front=None):
    log = log_path(name)
    started = time.time()
    if os.path.exists(log):
        os.replace(log, log + ".prev")
    wd = win_path(d)
    gdir = win_path(game_dir(name))
    headless = game_names.is_headless(name)
    args = ["-savedatafolder=%s" % wd, "-logfile", "%s\\Player.log" % wd]
    args += list(HEADLESS_ARGS) if headless else ["-screen-fullscreen", "0", "-screen-width", str(WINDOW[0]),
                                                  "-screen-height", str(WINDOW[1])]
    args += inherited_flags()
    import launch_behind
    script = launch_behind.start_script("%s\\%s" % (gdir, exe_in(game_dir(name))), gdir, args,
                                        env_set=(("GABP_SERVER_PORT", port(name)), ("GABP_TOKEN", ensure_token(name))),
                                        front=front)
    with _log_window(name, "the start of %s" % _n(name), sleep, clock) as w:
        # 1.7: its own Logs\Player.log
        r, behind = launch_behind.guarded(lambda: _ps(script), w.log or log, front, game=name, windowless=headless)
        if r.returncode == 0:
            w.wait_open(lambda: pid(name), sleep=sleep, clock=clock)
    behind = "; ".join(x for x in (behind, w.text()) if x)
    if r.returncode != 0:
        return 1, "the start of %s failed (exit %d): %s" % (GAME_EXE, r.returncode, (r.stderr or ""))
    t0 = clock()
    up = None
    while up is None and clock() - t0 < LAUNCH_SEEN_S:
        up = pid(name)
        if up is None:
            sleep(1)
    if up is None:
        return 1, "no game %s process %d s after its start" % (name, LAUNCH_SEEN_S)
    if not wait:
        return 0, "started game %s, pid %d, port %d; %s" % (name, up, port(name), behind)
    logs = _named_logs(name, d)
    while clock() - t0 < wait_s:
        text = _read(log)
        if "%s %d" % (PORT_LINE, port(name)) in text + "\n" + _fresh_text(logs[1:], started - 2):
            return 0, "started game %s, pid %d, bridge on port %d after %d s; %s" % (name, up, port(name), clock() - t0,
                                                                                    behind)
        if "[RimBridge] Failed to start server" in text:
            return 1, "game %s pid %d: [RimBridge] Failed to start server (the port is taken, or the pair did not carry)" % (
                name, up)
        if up not in pids(name):
            return 1, "game %s exited during the load; last of %s:\n%s" % (name, log, text[-1500:])  # cut-ok: the tail of a game log the message names; the log is the full text
        sleep(5)
    return 1, "no port line in %s after %d s; game %s pid %d is left running" % (log, wait_s, name, up)


def instances():
    """The games a run may be given on this machine: RM_GAME_INSTANCES (letters, comma separated), else the letters that
    game_names places on this machine (SteveDesktop: a, b, c; Archmagi: a, b). A fixed a,b left Steve3 out of
    `game_lock.py query all` in a shell without the variable (2026-12-13)."""
    have = [check_name(x) for x in os.environ.get(INSTANCES_ENV, "").replace(" ", "").split(",") if x]
    here = game_names.machine()
    return have or [check_name(l) for _n, _k, m, l in game_names.GAMES if m == here]


def free(busy=(), purpose=None, refusal=None):
    """-> (the first game a live run may take, or None; {game: why not}). A game in `busy` (a live run already drives
    it) is not free; any other is free when its bridge is takeable (bridge_refusal: free, ours, or stale), up or down."""
    refusal = refusal or (lambda n, p: bridge_refusal(n, p, new_run=True))
    why = {}
    for n in instances():
        if n in busy:
            why[n] = "a live run drives it"
            continue
        no = hold_refusal(n) or refusal(n, purpose or "take %s for a live run (game_instance.py free)" % _n(n))
        if no:
            why[n] = no.splitlines()[0]
            continue
        return n, why
    return None, why


def held_by_anyone(name):
    """-> why game `name` has a holder, the asker's own window included, else None: its per-game hold, or a live
    holder of its driver lock. leftovers asks this first: inside the Conductor's own process tree `rimflow bridge idle`
    reads the Conductor's walk hold on game a as ours, and leftovers said to stop ArchBig (MEASURED 2026-11-20)."""
    return hold_refusal(name) or live_holder(name, new_run=True)


def leftovers(busy=(), refusal=None, holder=None):
    """-> [{instance, pid}]: games up that nobody holds (not busy, no holder at all, bridge takeable): an idle leftover
    may be stopped."""
    refusal = refusal or bridge_refusal
    holder = holder or held_by_anyone
    rows = games()
    if any(g["instance"] is None for g in rows):
        raise Blind("cannot read a game's command line, so no game can be called nobody's")
    return [{"instance": g["instance"], "pid": g["pid"]} for g in sorted(rows, key=lambda g: (g["instance"], g["pid"]))
            if g["instance"] not in busy and not holder(g["instance"])
            and not refusal(g["instance"], "is %s an idle leftover" % _n(g["instance"]))]


SIZE_OK = "SIZE-OK"                 # the size query's last line: without it no size was read


def private_gb(pids_):
    """-> {pid: private memory in GiB} of the live processes among `pids_`. Raises Blind when Windows did not answer."""
    if not pids_:
        return {}
    try:
        r = _ps("Get-Process -Id %s -ErrorAction SilentlyContinue | ForEach-Object { '{0}|{1}' -f $_.Id, "
                "$_.PrivateMemorySize64 }; '%s'" % (",".join(str(int(p)) for p in pids_), SIZE_OK))
    except (OSError, subprocess.SubprocessError) as e:
        raise Blind("the game sizes did not answer: %s: %s" % (type(e).__name__, e))
    lines = (r.stdout or "").replace("\r", "").splitlines()
    if SIZE_OK not in lines:
        raise Blind("the game sizes did not answer (exit %s): %s" % (r.returncode, (r.stderr or r.stdout or "").strip()))
    return {int(m.group(1)): int(m.group(2)) / 2.0 ** 30 for m in (re.match(r"(\d+)\|(\d+)$", x.strip()) for x in lines) if m}


def free_minutes(rows, holder, path=None, now=None):
    """-> ({instance: why it is held or None}, {instance: minutes that nobody has held this process}). The start of each
    free time is kept in free_since.json, by process: a holder, or a new process, starts the time again."""
    path, now = path or os.path.join(root(), "free_since.json"), time.time() if now is None else now
    try:
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}                        # no record: the time starts now, so a lost file only stops a game later
    held, new = {g["instance"]: holder(g["instance"]) for g in rows}, {}
    for g in rows:
        k, who = g["instance"], [g["pid"], g["start"]]
        if not held[k]:
            was = old.get(k) or {}
            new[k] = {"who": who, "since": was["since"] if was.get("who") == who else now}
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(new, f)
    os.replace(tmp, path)
    return held, {k: (now - r["since"]) / 60.0 for k, r in new.items()}


def sizes(over=None, stop_free=False, seat=None, sizer=None, holder=None, stopper=None, idle_min=None, free_path=None,
          now=None):
    """-> [{game, pid, private_gb, over, holder, act}] for each game up on this machine, by its name. Danger it guards: one
    swollen game takes the memory of the others (Steve1's session of 2026-12-14 grew to 23.9 GB private while a normal game
    held 3.5 GB; design/RimMandrake/stevedesktop_fourth_game_2026-12-14.md). `over`: the private size in GB past which a
    game is swollen. A swollen game that a run or the owner holds is only reported (act "held"), never ended. With
    stop_free a swollen game that nobody holds is stopped (act "stopped"), through stop() and its own bridge check, pinned
    to the process that was measured. The next holder starts it again.
    `idle_min`: a game that nobody has held for so long is stopped too (his order of 2026-11-25: "If you're not running the
    live game, kill them for the memory and simplicity."); each row then says who holds it and its free minutes."""
    rows = games()
    if any(g["instance"] is None for g in rows):
        raise Blind("cannot read a game's command line, so no size can be given to a game")
    got = (sizer or private_gb)([g["pid"] for g in rows])
    holder, stopper, out = holder or held_by_anyone, stopper or stop, []
    held, free_for = free_minutes(rows, holder, free_path, now) if idle_min is not None else ({}, {})
    for g in sorted(rows, key=lambda g: (g["instance"], g["pid"])):
        size = got.get(g["pid"])
        if size is None:
            continue                    # it closed between the two reads
        row = {"game": _n(g["instance"]), "pid": g["pid"], "private_gb": round(size, 2),
               "over": over is not None and size > over, "holder": None, "act": None}
        idle = free_for.get(g["instance"])
        if idle_min is not None:
            row["holder"], row["free_min"] = held[g["instance"]], None if idle is None else round(idle, 1)
        idle = idle is not None and idle >= idle_min
        if row["over"] or idle:
            row["holder"] = holder(g["instance"])
            row["act"] = "held" if row["holder"] else "free"
            if stop_free and not row["holder"]:
                why = ("swollen: %.1f GB private, over %g GB" % (size, over) if row["over"] else
                       "nobody has held it for %d min" % free_for[g["instance"]])
                try:
                    rc, text = stopper(g["pid"], name=g["instance"], purpose=why, seat=seat, expected_start=g["start"])
                    row["act"], row["said"] = "stopped" if rc == 0 else "stop failed", text
                except Refused as e:    # a run took it between the two reads: it is that run's game now
                    row["act"], row["said"] = "held", str(e)
        out.append(row)
    return out


def brief(name, full_list=None, mach=None):
    """A run brief's section naming the game it drives (maturation.game_brief, the Dispatch step's in-game runs).
    full_list: the visit's full-list checks; on a named game they cannot run (his full list on the second game beside
    the first does not fit in memory), so the brief says to record each UNMEASURED with that cause. mach: the machine
    whose game letter `name` is, when the run starts on another machine than this one (a driver of Steve2 launched from
    Archmagi: 'b' on 'stevedesktop')."""
    if mach:
        if not re.fullmatch("[a-zA-Z]", str(name or "").strip()):
            raise InstanceError("bad game instance %r: with a machine named, name the game by its letter there" % name)
        name = str(name).strip().lower()
    else:
        name = check_name(name)
    me, first, second = (game_names.show(x, mach) for x in (name, DEFAULT, "b"))
    extra = []
    if name != DEFAULT and full_list:
        # RIMMANDRAKE_ALIGN_SECOND_GAME_FULL_LIST_ROW_WITH_EXIT_READER (Pyrelands visit 6, 2026-11-23): the row this
        # names must carry the class, unrepaired cause and owner maturation.line_class counts as not_counted; a bare
        # UNMEASURED row read 'unclassed' and refused the exit on form (selftest_full_list_row_on_second_game.py)
        extra = ["- These checks need his full list, which %s cannot hold beside %s (memory): %s. Run every "
                 "other check on a tier list here; give each of these one row with result UNMEASURED, detail "
                 "`%s: tier list only beside %s`, class `SITE`, unrepaired `%s cannot hold his full list beside %s "
                 "in memory, so this check did not run here` and owner `%s: its full-list run of this check` (an "
                 "UNMEASURED row spends nothing, and its bar stays undecided); %s runs them later."
                 % (me, first, ", ".join(full_list), me, first, me, first, first, first)]
    return "\n".join([
        "## Your game: %s" % me, "",
        "This machine runs these RimWorld games: %s. This run drives **%s**: `RM_GAME_INSTANCE=%s` is set in "
        "your environment, so game_paths, the bridge client (port %d), `rimflow bridge take` and the driver lock all "
        "follow it. Every other game is another run's: never stop, restart or deploy over it, and never take its bridge."
        % (", ".join(game_names.names_on(mach or game_names.machine())), me, name, port(name)),
        "- Start yours, if it is down: `python3 src/RimMandrake/Utils/game_instance.py launch %s --wait` (%s goes "
        "through Steam, or directly with Steam's flags when Steam refuses beside another game; every other game directly)."
        % (me, first),
        "- Stop only yours, by pid: `python3 src/RimMandrake/Utils/game_instance.py stop --instance %s`. "
        "`game_instance.py status` shows every game." % me,
        ("- %s has its own install, Mods and BridgeTools (`%s`): with `RM_GAME_INSTANCE=%s` set, "
         "`deploy_custom_mods.py` and `bridgetools/build.py` write only there. Never deploy with another game named."
         % (me, win_path(game_dir(name)), name)) if name != DEFAULT else
        "- %s is Steam's install; %s has its own. Deploy only your own mod's files." % (first, second)] + extra + [""])


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def status_lines():
    """One line per game: up or stopped, its port, and who drives it, read from its lock (game_lock.py, the one record
    of who drives a game)."""
    rows = games()
    names = sorted({DEFAULT, current()} | {g["instance"] or "?" for g in rows})
    out = []
    if game_names.runs_on(current()):
        me = names.pop(names.index(current()))
        try:
            up = "running on %s" % game_names.runs_on(me) if procs(me) else "stopped"
        except Blind as e:
            up = "COULD NOT LOOK: %s" % e
        out.append("%-9s  %-22s  port %s  | %s" % (_n(me), up, port(me), _driver(me)))
    for n in names:
        mine = [g["pid"] for g in rows if (g["instance"] or "?") == n]
        out.append("%-9s  %-22s  port %s%s" % (_n(n), "running pid %s" % ",".join(map(str, mine)) if mine else "stopped",
                                             "?" if n == "?" else port(n), "" if n == "?" else "  | " + _driver(n)))
    return out


def _driver(name):
    rf = os.path.join(REPO, "src", "RimMandrake", "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import game_lock
    try:
        return game_lock.query(name, pipe=False)["line"]
    except Exception as e:  # noqa: BLE001  (could not look is said, never read as free)
        return "%s: COULD NOT LOOK (%s: %s)" % (_n(name), type(e).__name__, e)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(prog="game_instance.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for verb in ("env", "pid", "prepare"):
        sub.add_parser(verb).add_argument("name", nargs="?")
    if argv[:1] == ["session-check"]:
        sub.add_parser("session-check").add_argument("name", nargs="?")
    s = sub.add_parser("install")
    s.add_argument("name")
    s.add_argument("--refresh", action="store_true", help="copy again over an existing install (adds and updates)")
    s = sub.add_parser("launch")
    s.add_argument("name", nargs="?")
    s.add_argument("--wait", action="store_true")
    s.add_argument("--despite-hold", dest="despite", default=None, help="act on a held game on purpose: why")
    s.add_argument("--front", default=None, help="let the game come to the front, for a named reason (an owner "
                   "sitting); without it the game opens behind his windows and takes no focus")
    s = sub.add_parser("stop")
    s.add_argument("pid", nargs="?", type=int)
    s.add_argument("--force", action="store_true")
    s.add_argument("--instance", default=None)
    s.add_argument("--for", dest="purpose", default=None, help="what the stop is for (the bridge check records it)")
    s.add_argument("--despite-hold", dest="despite", default=None, help="act on a held game on purpose: why")
    s.add_argument("--wait-s", dest="wait_s", type=float, default=STOP_WAIT_S,
                   help="wait up to this long for the process to be gone (0: do not wait)")
    # Emergency stop requires the full flag. Keep ordinary help and parse errors as before.
    options = argv[:argv.index("--")] if "--" in argv else argv
    if "--broken" in options:
        s.add_argument("--broken", action="store_true", help="confirm broken disk health before a forced stop, including held games")
    sub.add_parser("status")
    s = sub.add_parser("free")
    s.add_argument("--busy", action="append", default=[], help="a game a live run already drives (repeatable)")
    s.add_argument("--for", dest="purpose", default=None)
    sub.add_parser("leftovers")
    s = sub.add_parser("sizes", help="private memory of each game up; --over marks swollen games")
    s.add_argument("--over", type=float, default=None, help="GB of private memory past which a game is swollen")
    s.add_argument("--stop-free", action="store_true", help="stop a swollen or idle game that nobody holds (never a held one)")
    s.add_argument("--idle-min", type=float, default=None, help="minutes without a holder past which a game is idle")
    s.add_argument("--seat", default=None)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "env":
            for k, v in env(a.name).items():
                print("export %s=%s" % (k, shlex.quote(v)))
        elif a.cmd == "pid":
            mine = pid(a.name)
            if mine:
                print(mine)
        elif a.cmd == "prepare":
            print("prepared %s" % prepare(a.name))
        elif a.cmd == "session-check":
            session_guard(a.name or current())
            print("ok")
        elif a.cmd == "install":
            where, done = install(a.name, a.refresh)
            print("%s install %s: %s" % (_n(check_name(a.name)), win_path(where),
                                              "copied " + ", ".join(done) if done else "already there, left as it is"))
        elif a.cmd == "status":
            print("\n".join(status_lines()))
        elif a.cmd == "free":
            got, why = free([check_name(x) for x in a.busy], a.purpose)
            if not got:
                raise Refused("no game is free: %s" % "; ".join("%s: %s" % (_n(k), v) for k, v in sorted(why.items())))
            print(_n(got))
        elif a.cmd == "sizes":
            print(json.dumps({"games": sizes(a.over, a.stop_free, a.seat, idle_min=a.idle_min)}))
        elif a.cmd == "leftovers":
            for g in leftovers():
                print("%s  pid %d  up, nobody holds it: may be stopped (game_instance.py stop --instance %s)" % (
                    _n(g["instance"]), g["pid"], _n(g["instance"])))
        else:
            if a.cmd == "stop":
                emergency = {"broken": True} if getattr(a, "broken", False) else {}
                rc, text = stop(a.pid, a.force, a.instance, a.purpose, a.despite, wait_s=a.wait_s, **emergency)
            else:
                rc, text = launch(a.name, a.wait, despite=a.despite, front=a.front)
            print(text)
            return rc
    except Blind as e:
        print("BLIND: %s" % game_names.name_text(str(e)), file=sys.stderr)
        return EX_BLIND
    except (Refused, InstanceError) as e:
        print("REFUSED: %s" % game_names.name_text(str(e)), file=sys.stderr)
        return EX_REFUSED
    return 0


if __name__ == "__main__":
    sys.exit(main())
