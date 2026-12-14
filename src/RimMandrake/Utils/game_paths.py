#!/usr/bin/env python3
r"""game_paths.py — one place that knows where RimWorld lives.

Import this instead of hardcoding `C:\...` in a new script:

    from game_paths import MODS_CONFIG, WORKSHOP, LOCAL_MODS, GAME_DATA, DEF_DUMP

WHY THIS EXISTS
===============
Every Utils script grew its own `C:\Users\Mandrake\...` literal. Under WSL
those cannot be opened, so each script failed — and each failed by naming a
missing FILE:

    cannot read ModsConfig: [Errno 2] No such file or directory: 'C:\Users\...'
    FileNotFoundError: 'C:\...\DefDump\defs\ThingDef.json'

Nobody reads that as "wrong interpreter". They read it as "the config is gone"
and go looking for a deleted file. That single misleading message is how
"refresh.py only works under python.exe" hardened into project doctrine and
into CLAUDE.md, when the truth was two unresolved path literals. Fixed
2026-08-13; `refresh.py` and `deploy_custom_mods.py` now run identically under
both interpreters.

⚠️ **`os.path.expanduser("~")` is NOT a fix.** Under WSL it resolves to the
Linux home (`/home/<user>`), not the Windows profile, so it silently builds a
path that will never exist. `rimworld_loadset.py` had exactly this. The same
trap bit the bridge client's `DEFAULT_PLAYER_LOG`.

THE RULE
========
Windows form first, `/mnt/c` form second, whichever exists wins. If neither
exists we return the FIRST candidate rather than None, so the caller's own
error message still names a concrete path a human can go and look at — an
error saying `None` is worse than one naming a plausible file.
"""

import os
import re

__all__ = ["MODS_CONFIG", "DEF_DUMP", "DUMP_ROOT", "CAPTURES", "PLAYER_LOG",
           "PREV_LOG", "IDEOS", "SAVES", "WORKSHOP", "LOCAL_MODS", "GAME_DATA", "game_data", "WrongRimWorldData",
           "LOCALLOW", "STEAM", "GAME_DIR", "A_GAME_DIR", "COMPANION_DLL", "resolve", "win_to_wsl", "wsl_to_win", "describe", "captures",
           "newest_capture", "KEEP_MARKER", "player_log_in", "A_LOG_SUB"]


def resolve(win, wsl):
    """First of (win, wsl) that exists; else win, so errors stay concrete."""
    for p in (win, wsl):
        if p and os.path.exists(p):
            return p
    return win


def win_to_wsl(p):
    r"""`D:\a\b` -> `/mnt/d/a/b`. A path already in POSIX form is returned as is."""
    m = re.match(r"^([A-Za-z]):[\\/]*(.*)$", p)
    if not m:
        return p
    return "/mnt/%s/%s" % (m.group(1).lower(), m.group(2).replace("\\", "/"))


def wsl_to_win(p):
    r"""`/mnt/d/a/b` -> `D:\a\b`. Anything not under /mnt/<drive> is returned as is."""
    m = re.match(r"^/mnt/([a-zA-Z])(?:/(.*))?$", p)
    if not m:
        return p
    return "%s:\\%s" % (m.group(1).upper(), (m.group(2) or "").replace("/", "\\"))


def _root(env, win, wsl):
    """(win, wsl) for a root, overridden by env var `env` in either form.

    🔑 **One machine, one set of env vars** (GAME_PATHS_REWIRE_ONE_ENV_PER_MACHINE,
    2026-10-25). Archmagi sets none and keeps the literals below. SteveDesktop's game
    lives on D:\\SteamLibrary under Windows user sjlewis, whose LocalLow holds its
    user data (the game there is ours outright, owner 2026-10-25). WSLENV `/p` hands Windows python the Windows form and WSL the /mnt form,
    so both forms are accepted here."""
    v = os.environ.get(env, "").strip()
    return _forms(v) if v else (win, wsl)


def _forms(v):
    """(win, wsl) of one path given in either form."""
    if v.startswith("/"):
        return wsl_to_win(v), v
    return v, win_to_wsl(v)


# --- the roots everything else hangs off ---------------------------------
#   RM_GAME_USERDATA  the game's save-data folder (Config, Saves, Ideos, DefDump);
#                     the LocalLow, or the `-savedatafolder=` if launched with one.
#   RM_GAME_LOGDIR    where Unity writes Player.log (the Windows user's LocalLow);
#                     defaults to RM_GAME_USERDATA's default, which is the same place.
#   RM_STEAMAPPS      the Steam library's steamapps folder holding RimWorld.
_DEF_LOW_WIN = r"C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios"
_DEF_LOW_WSL = "/mnt/c/Users/Mandrake/AppData/LocalLow/Ludeon Studios/RimWorld by Ludeon Studios"
_LOW_WIN, _LOW_WSL = _root("RM_GAME_USERDATA", _DEF_LOW_WIN, _DEF_LOW_WSL)
_LOG_WIN, _LOG_WSL = _root("RM_GAME_LOGDIR", _DEF_LOW_WIN, _DEF_LOW_WSL)
_STEAM_WIN, _STEAM_WSL = _root("RM_STEAMAPPS", r"C:\Program Files (x86)\Steam\steamapps",
                               "/mnt/c/Program Files (x86)/Steam/steamapps")
# A named game (RM_GAME_INSTANCE=b, game_instance.py) beats both path variables: SteveDesktop's .bashrc exports game a's
# folder into every shell, and a tool following that would write a's ModsConfig on b's behalf. Nothing set imports nothing.
# A named game also has its own install (game_instance.game_dir: <instances root>/<letter>/game, with its own Mods and
# BridgeTools), so GAME_DIR, LOCAL_MODS and GAME_DATA follow the name and a deploy for b never writes the folder game a
# loaded (RIMMANDRAKE_SPLIT_SECOND_GAME_MODS_FOLDER_SHARED_WITH_FIRST). WORKSHOP stays Steam's: nothing of ours writes it.
_GAME_WIN, _GAME_WSL = os.path.join(_STEAM_WIN, r"common\RimWorld"), os.path.join(_STEAM_WSL, "common/RimWorld")
#: Game a's install, Steam's, whatever game this process names (game_instance.install copies from it).
A_GAME_DIR = resolve(_GAME_WIN, _GAME_WSL)
if os.environ.get("RM_GAME_INSTANCE", "").strip().lower() not in ("", "a"):
    import sys
    if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import game_instance as _instance
    _LOW_WIN, _LOW_WSL = _LOG_WIN, _LOG_WSL = _forms(_instance.data_dir())
    _GAME_WIN, _GAME_WSL = _forms(os.path.join(_instance.data_dir(), _instance.INSTALL_SUB))

LOCALLOW = resolve(_LOW_WIN, _LOW_WSL)
STEAM = resolve(_STEAM_WIN, _STEAM_WSL)
#: This game's install folder (RimWorldWin64.exe, Data/, Mods/, BridgeTools/): Steam's for game a, its own for b.
GAME_DIR = resolve(_GAME_WIN, _GAME_WSL)
#: This game's deployed bridge companion (build.py --apply --instance writes it): the census and the DLL checks read it.
COMPANION_DLL = os.path.join(GAME_DIR, "BridgeTools", "JawaBench", "JawaBench.BridgeTools.dll")

MODS_CONFIG = resolve(os.path.join(_LOW_WIN, r"Config\ModsConfig.xml"),
                      os.path.join(_LOW_WSL, "Config/ModsConfig.xml"))
DUMP_ROOT = resolve(os.path.join(_LOW_WIN, "DefDump"),
                    os.path.join(_LOW_WSL, "DefDump"))
CAPTURES = os.path.join(DUMP_ROOT, "captures")

#: A capture directory carrying this file is never pruned. `refresh.py --freeze`
#: writes it into the capture it freezes, so the producer can enforce retention
#: without knowing anything about this repo or its registry.
KEEP_MARKER = ".keep"

#: A capture id is the ISO-8601 instant it was taken, with `:` made filesystem
#: safe — `2026-08-21T08-20-20Z`. That is the whole pointer mechanism.
_CAPTURE_ID = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}Z$")


def captures(root=None):
    """-> [capture id] oldest first. [] when the dump is still the flat layout.

    🔑 **Sorting is lexicographic AND that is exact**, because the ids are
    ISO-8601 with fixed-width fields. No date parsing, nothing to get wrong in a
    second language — the C# producer sorts the same strings the same way.
    """
    root = root or CAPTURES
    try:
        return sorted(d for d in os.listdir(root)
                      if _CAPTURE_ID.match(d)
                      and os.path.isdir(os.path.join(root, d)))
    except OSError:
        return []


def newest_capture(root=None):
    """-> absolute path of the newest capture, or None under the flat layout."""
    ids = captures(root)
    return os.path.join(root or CAPTURES, ids[-1]) if ids else None


# 🔴 **DEF_DUMP IS THE CAPTURE, NOT THE FOLDER THAT HOLDS CAPTURES.** Every
# reader wants "the current capture's manifest.json / defs/", and that is what
# this has always meant — so it keeps meaning it across the layout change
# (`DUMP_STORAGE_LAYOUT_RULING_1`, owner 2026-08-21: *"Option (a) all the way.
# Keep last three."*).
#
# ⚠️ **The fallback is what makes the migration safe.** Before the producer is
# changed there is no `captures/`, and this resolves to the flat `DefDump/`
# exactly as before; afterwards it resolves to the newest dated capture. Both
# layouts work with one line of code and no flag day.
#
# ⛔ Do NOT "simplify" this to `CAPTURES` — a reader that points at the folder of
# captures sees a directory of directories where it expects `defs/`, and the
# failure is a confusing empty result rather than an error.
DEF_DUMP = newest_capture() or DUMP_ROOT


#: Game a's own log folder once two 1.7 games share the Windows user (log_route.py): `Logs` is then a junction that points
#: at the starting game's folder during each start, and Logs.a is where game a's log really is. A reader never reads it
#: through the junction (design/specs/2026-12-04-one-log-per-game/boundary.md, readers-read-each-games-own-log).
A_LOG_SUB = "Logs.a"


def _log_sub(win, wsl):
    """The subfolder of a log dir that holds 1.7's Player.log: Logs.a when log_route made it, else Logs."""
    return A_LOG_SUB if os.path.isdir(resolve(os.path.join(win, A_LOG_SUB), os.path.join(wsl, A_LOG_SUB))) else "Logs"


def _log_folder(win, wsl):
    """(win, wsl) of the folder that holds this game's Player.log. RimWorld 1.7 (Waylith) writes Player.log and
    Player-prev.log in a Logs folder under the log dir (ArchBig, 1.7.5028, 2026-12-03); 1.6 writes them in the log dir.
    The newer Player.log wins, so a game that goes back to 1.6 is read right too. Where log_route made Logs.a (game a's
    own folder beside the Logs junction), Logs.a is read and Logs never is."""
    def mtime(p):
        try:
            return os.path.getmtime(p)
        except OSError:
            return None
    sub = _log_sub(win, wsl)
    root = mtime(resolve(os.path.join(win, "Player.log"), os.path.join(wsl, "Player.log")))
    logs = mtime(resolve(os.path.join(win, sub, "Player.log"), os.path.join(wsl, sub, "Player.log")))
    if logs is not None and (root is None or logs > root):
        return os.path.join(win, sub), os.path.join(wsl, sub)
    return win, wsl


def player_log_in(base):
    """The Player.log of the game whose log dir is `base` (either form): the rule of PLAYER_LOG, for a reader that is
    given its folder at call time (rimbridge_client, game_instance.a_player_log, the SteveDesktop worker), in the form
    `base` was given in."""
    win, wsl = _forms(str(base))
    lw, lx = _log_folder(win, wsl)
    return os.path.join(lx if str(base).startswith("/") else lw, "Player.log")   # in the form the caller gave


_LOG_WIN, _LOG_WSL = _log_folder(_LOG_WIN, _LOG_WSL)
# ⚠️ RimWorld's OWN Player.log, not the one under Ludeon Studios/RimWorld/. The
# distinction has cost a session before: this is the file the game appends to.
PLAYER_LOG = resolve(os.path.join(_LOG_WIN, "Player.log"),
                     os.path.join(_LOG_WSL, "Player.log"))
# Unity rotates Player.log -> Player-prev.log at launch, PRESERVING the old
# file's mtime, which makes it the anchor for "which run is this".
PREV_LOG = resolve(os.path.join(_LOG_WIN, "Player-prev.log"),
                   os.path.join(_LOG_WSL, "Player-prev.log"))
# Where the game keeps saved ideoligions (.rid) and savegames (.rws).
IDEOS = resolve(os.path.join(_LOW_WIN, "Ideos"),
                os.path.join(_LOW_WSL, "Ideos"))
SAVES = resolve(os.path.join(_LOW_WIN, "Saves"),
                os.path.join(_LOW_WSL, "Saves"))
WORKSHOP = resolve(os.path.join(_STEAM_WIN, r"workshop\content\294100"),
                   os.path.join(_STEAM_WSL, "workshop/content/294100"))
LOCAL_MODS = resolve(os.path.join(_GAME_WIN, "Mods"), os.path.join(_GAME_WSL, "Mods"))
_OWN_DATA = resolve(os.path.join(_GAME_WIN, "Data"), os.path.join(_GAME_WSL, "Data"))


class WrongRimWorldData(RuntimeError):
    """No install on this machine has a Data folder of the RimWorld version our work expects."""


_DATA_SEEN = []


def game_data():
    """The Data folder (Core and DLC defs) of the RimWorld version our mods are built and checked against (game_version.py
    reference(); the setting is RimWorldReferenceVersion in src/Directory.Build.props, apart from the version the games
    run since 2026-12-04), and, when no install here reads it, of the version the games run (expected(); SteveDesktop
    from 2026-12-04, whose games are both 1.7): this game's own install when it reads that version, else
    game a's (Steam's), else a named game's own copy (ArchSmall, Steve2), else a copy of that version under
    <agent storage root>/backups. Raises
    WrongRimWorldData, naming each install and its version, when none does: a reader never gets another version's defs.
    2026-12-03 1:38 PM PST: Steam moved ArchBig to 1.7.5028 and every reader of GAME_DATA read 1.7 defs for 1.6 work
    (design/specs/2026-12-03-game-version-guard/boundary.md). Read once per process."""
    if _DATA_SEEN:
        return _DATA_SEEN[0]
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import game_version as GV
    try:
        wants = [GV.reference()]
        try:
            games = GV.expected()
        except GV.CouldNotLook:
            games = None
        if games and games not in wants:
            wants.append(games)     # no reference install here (SteveDesktop from 2026-12-04): the games' own version
    except GV.CouldNotLook as e:
        raise WrongRimWorldData("no RimWorld Data folder is given: %s" % e)
    tried, version_read = [], False
    for want in wants:
        seen = set()

        def cands():
            yield GAME_DIR
            yield A_GAME_DIR
            try:
                import game_instance as GI
                for n in GI.instances():
                    if n != GI.DEFAULT:
                        yield GI.game_dir(n)
            except Exception as e:  # noqa: BLE001 - a named game that cannot be listed is named in the refusal
                tried.append("the named games' copies (%s: %s)" % (type(e).__name__, e))
            try:
                for d in GV.backups(want):
                    yield d
            except GV.CouldNotLook as e:
                tried.append("the %s copies under backups (%s)" % (want, e))
        for d in cands():
            key = os.path.normcase(os.path.realpath(d.replace("\\", "/")))
            if key in seen:
                continue
            seen.add(key)
            try:
                line, mm = GV.installed(d)
            except GV.CouldNotLook as e:
                if want == wants[0]:
                    tried.append("%s (%s)" % (d, e))
                continue
            version_read = True
            if mm == want:
                data = os.path.join(d, "Data")
                if os.path.isdir(data):
                    _DATA_SEEN.append(data)
                    return _DATA_SEEN[0]
                tried.append("%s reads %s but has no Data directory" % (d, line))
                continue
            if want == wants[0]:
                tried.append("%s reads %s" % (d, line))
    if not version_read:
        # no install's version could be read at all (a fake install in a test, a machine with no game): no evidence of
        # another version, so this game's own path, as before the guard
        _DATA_SEEN.append(_OWN_DATA)
        return _DATA_SEEN[0]
    want = " or ".join(wants)
    # The way through is the version the games run (the last of wants), never a restore of an older one: the owner
    # keeps no 1.6 game (2026-12-04). The reference setting is named for the day the mods' references move too.
    games = wants[-1]
    raise WrongRimWorldData("no RimWorld %s Data folder on this machine, so no def is read from another version: %s. "
                            "Install RimWorld %s (the version the games run) here, or copy such an install under "
                            "<agent storage root>/backups/rimworld-%s*/RimWorld; the mods' own reference version is "
                            "RimWorldReferenceVersion in src/Directory.Build.props" % (
                                want, "; ".join(tried) or "no install found", games, games))


def __getattr__(name):
    """GAME_DATA is read when a reader asks for it (`from game_paths import GAME_DATA` or game_paths.GAME_DATA), so a tool
    that reads no game data never meets a refusal."""
    if name == "GAME_DATA":
        return game_data()
    raise AttributeError("module %r has no attribute %r" % (__name__, name))


def describe():
    """Print what resolved to what, and flag anything missing. Run this first
    when a script says a game file does not exist."""
    try:
        data = game_data()
    except WrongRimWorldData as e:
        data = "REFUSED: %s" % e
    rows = [("ModsConfig.xml", MODS_CONFIG), ("DefDump root", DUMP_ROOT),
            ("current capture", DEF_DUMP),
            ("Player.log", PLAYER_LOG), ("Ideos/", IDEOS),
            ("Saves/", SAVES),
            ("workshop/294100", WORKSHOP), ("Mods/", LOCAL_MODS),
            ("Data/", data), ("game dir", GAME_DIR)]
    width = max(len(n) for n, _ in rows)
    for name, path in rows:
        print("  %-*s  %-7s %s" % (width, name,
                                   "ok" if os.path.exists(path) else "MISSING",
                                   path))


if __name__ == "__main__":
    print("resolved game paths (%s):"
          % ("WSL/Linux" if os.sep == "/" else "Windows"))
    describe()
