#!/usr/bin/env python3
r"""game_version.py - does each game of this machine read the RimWorld version that our work expects?

Page: design/specs/2026-12-03-game-version-guard/boundary.md (RIMMANDRAKE_PROTECT_ONE_SIX_GAMES_STEAM_UPDATED_ARCHBIG).
On 2026-12-03 at 1:38 PM PST Steam replaced ArchBig's RimWorld 1.6 with 1.7.5028 rev893 (the public branch moved to
1.7; AutoUpdateBehavior 0). Every mod, the bridge, the def dump and the canonical save are 1.6, and nothing read a
version before it launched or copied a game.

The one setting of the games is the element RimWorldExpectedVersion in src/Directory.Build.props (a major.minor): the
RimWorld every game runs, and the version the bridge companion targets. Every tool that stages a build already carries
that file. To move the games to another version, change that element (the owner's decision). Since 2026-12-04 it reads
1.7 (RIMMANDRAKE_PLAN_CUTOVER_ALL_GAMES_TO_ONE_SEVEN_HE_SEES_NO_NEED_FOR_ONE_SIX).

The element RimWorldReferenceVersion in the same file is the RimWorld whose assemblies and Data our net472 mods are built
and checked against (reference()): MSBuild chooses RimWorldManaged by it, and game_paths.GAME_DATA reads its Data. Our
1.6 DLLs load on 1.7 unchanged (design/specs/2026-12-03-rimworld-1-7-move/strategy.md §1, §6: one build for both).

    python3 src/RimMandrake/Utils/game_version.py expected          the major.minor our work expects
    python3 src/RimMandrake/Utils/game_version.py check [--json]    one line per game of this machine
    python3 src/RimMandrake/Utils/game_version.py refuse [<game>]   nothing and exit 0 when the game may start;
                                                                     else the refusal and exit 3

Exit: 0 every game reads the expected version (check) / may start (refuse); 3 a game reads another version or Steam
will update it; 2 could not look.
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
VERSION_FILE = os.path.join(REPO, "src", "Directory.Build.props")
SETTING = "RimWorldExpectedVersion in src/Directory.Build.props"
REFERENCE_SETTING = "RimWorldReferenceVersion in src/Directory.Build.props"
FILE_ENV = "RM_RIMWORLD_VERSION_FILE"       # a test's own props file (or one line, major.minor); never a second setting
GAMES_FILE = os.path.join(HERE, "game_versions.json")   # per-game exceptions to the project's version
GAMES_ENV = "RM_GAME_VERSIONS_FILE"                     # a test's own exceptions file
_ELEM = re.compile(r"<RimWorldExpectedVersion\b[^>]*>([^<]*)</RimWorldExpectedVersion>")
_REF_ELEM = re.compile(r"<RimWorldReferenceVersion\b[^>]*>([^<]*)</RimWorldReferenceVersion>")
APPMANIFEST = "appmanifest_294100.acf"
BACKUP_GLOB = "rimworld-%s*"                # the copies under <agent storage root>/backups (2026-12-03)
EX_OK, EX_BLIND, EX_OFF = 0, 2, 3
_MM = re.compile(r"^\s*(\d+)\.(\d+)\s*$")
_VER = re.compile(r"^\s*(\d+)\.(\d+)\.(\d+)")


class CouldNotLook(RuntimeError):
    pass


def setting_path():
    return os.environ.get(FILE_ENV, "").strip() or VERSION_FILE


def _setting(path, elem, name, what):
    p = path or setting_path()
    try:
        with open(p, encoding="utf-8-sig") as f:
            text = f.read()
    except OSError as e:
        raise CouldNotLook("the %s RimWorld version %s cannot be read: %s" % (what, p, e))
    el = elem.findall(text)
    if "<Project" in text and len(el) != 1:
        raise CouldNotLook("%s holds %d %s elements, not one" % (p, len(el), name))
    val = el[0] if el else (text.strip().splitlines()[0] if text.strip() else "")
    m = _MM.match(val)
    if not m:
        raise CouldNotLook("the %s RimWorld version %s holds %r, not one major.minor such as 1.7" % (what, p, val[:40]))
    return "%s.%s" % (m.group(1), m.group(2))


def expected(path=None):
    """The major.minor every game runs (the RimWorldExpectedVersion element of a props file, else the file's first
    line). Raises CouldNotLook for an absent file, a missing element or a malformed value: never a default."""
    return _setting(path, _ELEM, "RimWorldExpectedVersion", "expected")


def reference(path=None):
    """The major.minor our mods are built and their defs checked against (the RimWorldReferenceVersion element of a
    props file, else the file's first line). Raises CouldNotLook as expected() does."""
    return _setting(path, _REF_ELEM, "RimWorldReferenceVersion", "reference")


def exceptions(path=None):
    """{game name: major.minor} of the games that run another version than the project's. Raises CouldNotLook for a
    file that cannot be read or holds a value that is not a major.minor (an absent file: no exceptions)."""
    p = path or os.environ.get(GAMES_ENV, "").strip() or GAMES_FILE
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f).get("games") or {}
    except (OSError, ValueError, AttributeError) as e:
        raise CouldNotLook("%s cannot be read: %s" % (p, e))
    bad = {k: v for k, v in d.items() if not isinstance(v, str) or not _MM.match(v)}
    if bad:
        raise CouldNotLook("%s holds values that are not a major.minor: %s" % (p, bad))
    return {k.lower(): v.strip() for k, v in d.items()}


def measured(project, path=None):
    """{packageId: evidence} of the Workshop mods measured working on `project` though they do not declare it
    (game_versions.json, "workshop_measured" -> major.minor -> packageId -> evidence). Raises CouldNotLook as
    exceptions() does."""
    p = path or os.environ.get(GAMES_ENV, "").strip() or GAMES_FILE
    if not os.path.exists(p):
        return {}
    try:
        with open(p, encoding="utf-8") as f:
            d = (json.load(f).get("workshop_measured") or {}).get(project) or {}
    except (OSError, ValueError, AttributeError) as e:
        raise CouldNotLook("%s cannot be read: %s" % (p, e))
    return {str(k).lower(): str(v) for k, v in d.items()}


def expected_for(label):
    """The major.minor game `label` (its name, e.g. ArchBig) expects: its exception, else the project's."""
    return exceptions().get((label or "").lower()) or expected()


def installed(install_dir):
    """-> (Version.txt's first line, its major.minor). Raises CouldNotLook when the file is absent or unparsable."""
    p = os.path.join(install_dir, "Version.txt")
    try:
        with open(p, encoding="utf-8-sig", errors="replace") as f:
            line = f.readline().strip()
    except OSError as e:
        raise CouldNotLook("%s cannot be read: %s" % (p, e))
    m = _VER.match(line)
    if not m:
        raise CouldNotLook("%s holds %r, not a RimWorld version" % (p, line[:40]))
    return line, "%s.%s" % (m.group(1), m.group(2))


def _game_name(name):
    import game_instance as G
    return G._n(name)


def storage_root():
    """The agent storage root: RM_GAME_BACKUPS_ROOT (a test's own), else Lodestar's helper. Raises CouldNotLook."""
    root = os.environ.get("RM_GAME_BACKUPS_ROOT", "").strip()
    if root:
        return root
    import subprocess
    try:
        r = subprocess.run([sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")],
                           capture_output=True, text=True,
                           timeout=30)  # budget: danger=a hung helper holds a launch refusal or a beat; evidence=it prints one line from a config read; longest=1s (one measured run, 2026-12-03)
    except (OSError, subprocess.SubprocessError) as e:
        raise CouldNotLook("the agent storage root cannot be read: %s" % e)
    if r.returncode != 0 or not r.stdout.strip():
        raise CouldNotLook("the agent storage root cannot be read: agent_storage.py exit %d: %s" % (
            r.returncode, (r.stderr or "").strip()[-200:]))   # cut-ok: the tail of a helper's error
    return r.stdout.strip()


def backups(want):
    """Each install copy of `want` under <agent storage root>/backups (holds a Version.txt that reads it). Raises
    CouldNotLook when the storage root cannot be read."""
    out = []
    for d in sorted(glob.glob(os.path.join(storage_root(), "backups", BACKUP_GLOB % want, "RimWorld"))):
        try:
            if installed(d)[1] == want:
                out.append(d)
        except CouldNotLook:
            continue        # a copy whose version cannot be read is not offered
    return out


def refusal(label, install_dir, act="start", want=None, copies=None, expecter=None):
    """None when install_dir reads the expected major.minor; else the refusal text: the game, both versions and the ways
    through. expecter: the game whose expectation `want` is (a copy's target), else `label`. A version that cannot be
    read (either one) is a refusal too, with its reason."""
    expecter = expecter or label
    try:
        want = want or expected_for(expecter)
    except CouldNotLook as e:
        return "%s: will not %s %s: %s" % (label, act, install_dir, e)
    try:
        line, mm = installed(install_dir)
    except CouldNotLook as e:
        return "%s: will not %s it: its RimWorld version could not be read (%s); %s expects %s" % (label, act, e, expecter, want)
    if mm == want:
        return None
    unlisted = ""
    if copies is None:
        try:
            copies = backups(want)
        except CouldNotLook as e:
            copies, unlisted = [], " (the %s copies could not be listed: %s)" % (want, e)
    return ("%s: will not %s it: its install %s reads RimWorld %s, and %s expects %s (%s, or its line in %s). "
            "To go on: use a game that reads %s (`python3 src/RimMandrake/Utils/game_version.py check`)%s; or, once the "
            "owner decides that %s runs %s, change its line in %s. If the owner moves the project to %s, change %s." % (
                label, act, install_dir, line, expecter, want, SETTING, os.path.basename(GAMES_FILE), want,
                (", or the %s copy %s" % (want, " or ".join(copies)) if copies else "") + unlisted, expecter, mm,
                os.path.relpath(GAMES_FILE, REPO), mm, SETTING))


def steam_manifest(install_dir):
    """The appmanifest beside a Steam-managed install (<steamapps>/common/RimWorld), as a dict of its fields, or None
    when the install is not under a steamapps folder. Raises CouldNotLook when the manifest should be there and is not."""
    common = os.path.dirname(os.path.normpath(install_dir))
    if os.path.basename(common).lower() != "common":
        return None
    p = os.path.join(os.path.dirname(common), APPMANIFEST)
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError as e:
        raise CouldNotLook("%s cannot be read: %s" % (p, e))
    fields = {}
    for k in ("buildid", "TargetBuildID", "AutoUpdateBehavior", "StateFlags", "ScheduledAutoUpdate", "BetaKey"):
        m = re.search(r'"%s"\s+"([^"]*)"' % k, text, re.I)
        fields[k] = m.group(1) if m else None
    return fields


def row(name, install_dir, project, label=None):
    """One game's reading: {game, name, dir, expected, version, major_minor, match, steam?, steam_update_pending?} or
    {..., could_not_look}."""
    label = label or _game_name(name)
    want = exceptions().get(label.lower()) or project
    r = {"game": name, "name": label, "dir": install_dir, "expected": want}
    try:
        r["version"], r["major_minor"] = installed(install_dir)
        r["match"] = r["major_minor"] == want
    except CouldNotLook as e:
        r["could_not_look"] = str(e)
        return r
    try:
        m = steam_manifest(install_dir)
    except CouldNotLook as e:
        r["steam"] = {"could_not_look": str(e)}
        return r
    if m is not None:
        r["steam"] = m
        tgt, have = m.get("TargetBuildID"), m.get("buildid")
        r["steam_update_pending"] = bool(tgt and have and tgt not in ("0", have))
    return r


def check(games=None):
    """-> (the project's major.minor, [row]) for each game of this machine (game_instance.instances()), or the given
    [(name, install_dir)] or [(name, install_dir, label)]. Raises CouldNotLook when the setting cannot be read."""
    want = expected()
    if games is None:
        import game_instance as G
        games = [(n, G.game_dir(n)) for n in G.instances()]
    return want, [row(*g[:2], want, *(g[2:3])) for g in games]


def games_reading(want=None, games=None):
    """-> (the games whose install reads `want` (default: the project's major.minor) as [(letter, name, install)], in
    game_instance.instances() order, and the reading of every game as one line, for a refusal). A game kept on another
    version is listed only by what its install reads, never by its exception. Raises CouldNotLook when the setting
    cannot be read."""
    project, rows = check(games)
    want = want or project
    hits = [(r["game"], r["name"], r["dir"]) for r in rows if r.get("major_minor") == want]
    seen = "; ".join("%s %s" % (r["name"], ("reads %s" % r["version"]) if "version" in r else
                                ("could not be read (%s)" % r["could_not_look"])) for r in rows)
    return hits, seen


# The Workshop danger that stays (the Conductor, ct_000594): a Workshop mod that drops its 1.6 files while a 1.6 game
# still loads it. Each game that expects the project's version and reads it: every mod of its ModsConfig.xml that loads
# from the Workshop (not from the game's own Mods folder) must still name the project's version in supportedVersions,
# and must not have version folders of a newer version with none of the project's. Cached by the mtimes of the
# Workshop's appworkshop_294100.acf and of each list, so a beat reads three files unless Steam or a list changed.
_VDIR = re.compile(r"^v?(\d+)\.(\d+)$", re.I)
CACHE_ENV = "RM_GAME_VERSION_CACHE"


def _active_ids(path):
    import xml.etree.ElementTree as ET
    root = ET.parse(path).getroot()
    act = root.find("activeMods")
    return [(li.text or "").strip().lower() for li in (act.findall("li") if act is not None else []) if (li.text or "").strip()]


def _about(folder):
    """(packageId, [supportedVersions], [version folder names], LoadFolders text or '') of a mod folder, or None."""
    for c in ("About/About.xml", "About/about.xml", "about/About.xml", "about/about.xml"):
        p = os.path.join(folder, c)
        try:
            with open(p, encoding="utf-8-sig", errors="replace") as f:
                raw = f.read()
            break
        except OSError:
            continue
    else:
        return None
    # the mod's own packageId is the root's child; a dependency's (modDependencies, loadAfter) comes first in many
    # About.xml files (87 of Archmagi's Workshop folders named brrainz.harmony first, 2026-12-03)
    own = re.sub(r"<(modDependencies\w*|loadAfter\w*|loadBefore\w*|incompatibleWith\w*)\b.*?</\1>", "", raw,
                 flags=re.I | re.S)
    m = re.search(r"<packageId>\s*([^<]+?)\s*</packageId>", own, re.I)
    sv = re.search(r"<supportedVersions>(.*?)</supportedVersions>", own, re.I | re.S)
    vers = [v.strip() for v in re.findall(r"<li>\s*([^<]+?)\s*</li>", sv.group(1))] if sv else []
    try:
        top = os.listdir(folder)
    except OSError:
        top = []
    lf = ""
    for x in top:
        if x.lower() == "loadfolders.xml":
            try:
                with open(os.path.join(folder, x), encoding="utf-8-sig", errors="replace") as f:
                    lf = f.read()
            except OSError:
                pass
    return ((m.group(1).strip().lower() if m else ""), vers, [x for x in top if _VDIR.match(x)], lf)


def lacks(want, about):
    """The reason a mod folder holds no files for `want`, or None."""
    _pid, vers, vdirs, lf = about
    if want not in vers:
        return "supportedVersions %s lacks %s" % (",".join(vers) or "(none)", want)
    wt = tuple(int(x) for x in want.split("."))
    have = {tuple(int(g) for g in _VDIR.match(d).groups()) for d in vdirs}
    newer = [v for v in have if v > wt]
    if newer and wt not in have and not re.search(r"<v%s>" % re.escape(want), lf or "", re.I):
        return "version folders %s, none for %s" % (",".join(sorted(vdirs)), want)
    return None


def _cache_path():
    """The Workshop check's cache file. Raises CouldNotLook when the storage root cannot be read."""
    p = os.environ.get(CACHE_ENV, "").strip()
    return p or os.path.join(storage_root(), "scratch", "game_version", "workshop_check.json")


_ACF_ITEM = re.compile(r'"(\d+)"\s*\{[^{}]*?"manifest"\s+"(\d+)"', re.S)


def _workshop_items(acf):
    """{wsid: manifest} of appworkshop_294100.acf's installed items, or {} when it lists none (every folder is read)."""
    with open(acf, encoding="utf-8", errors="replace") as f:
        text = f.read()
    i = text.find('"WorkshopItemsInstalled"')
    return dict(_ACF_ITEM.findall(text[i:])) if i >= 0 else {}


def _load_cache(path):
    """The cache's dict; {} when there is none to keep (no path, or another layout). Raises OSError/ValueError when the
    file cannot be read: the caller then reads every folder again."""
    if not path or not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        got = json.load(f)
    return got if isinstance(got, dict) and got.get("v") == 2 else {}


def workshop_check(rows, project, workshop=None, configs=None):
    """{"games": [names], "checked": n, "lost": [{games, packageId, wsid, why}]} for the Workshop mods that each game
    expecting `project` (and reading it) loads; {"could_not_look": why} when the Workshop or a list cannot be read.
    Each Workshop folder's reading is cached by the manifest id that appworkshop_294100.acf gives it, and each game's own
    Mods folder by its folder names, so a pass re-reads only what Steam or a deploy changed (a cold read of Archmagi's
    1268 folders took 10.4 s, and their stats alone 5.8 s, 2026-12-03)."""
    games = [r for r in rows if r.get("match") and r.get("expected") == project]
    if not games:
        return {"games": [], "checked": 0, "lost": []}
    try:
        if workshop is None:
            import game_paths
            workshop = game_paths.WORKSHOP
        acf = os.path.join(os.path.dirname(os.path.dirname(os.path.normpath(workshop))), "appworkshop_294100.acf")
        if configs is None:
            import game_instance as G
            configs = {r["name"]: G.mods_config(r["game"]) for r in games}
        items = _workshop_items(acf)
        # The manifest and cache can outlive the content directory.
        with os.scandir(workshop) as entries:
            if items:
                next(entries, None)
            else:
                items = {entry.name: None for entry in entries}
    except (OSError, KeyError, ImportError) as e:
        return {"could_not_look": "Workshop or list not readable: %s" % e}
    try:
        cache_file = _cache_path()
    except CouldNotLook:
        cache_file = None       # no storage root: every folder is read, nothing is kept
    try:
        cache = _load_cache(cache_file)
    except (OSError, ValueError) as e:
        print("game_version: the Workshop cache %s cannot be read (%s): every folder is read again" % (cache_file, e),
              file=sys.stderr)
        cache = {}
    folders, locals_ = cache.get("folders") or {}, cache.get("local") or {}
    changed = False
    try:
        want = {}
        for r in games:
            mods = os.path.join(r["dir"], "Mods")
            seen = locals_.get(mods) or {}
            names = os.listdir(mods) if os.path.isdir(mods) else []
            now = {}
            for d in names:
                if d not in seen:
                    a = _about(os.path.join(mods, d))
                    seen[d], changed = (a[0] if a else ""), True
                now[d] = seen[d]
            if set(now) != set(locals_.get(mods) or {}):
                changed = True
            locals_[mods] = now
            local = {pid for pid in now.values() if pid}
            for pid in _active_ids(configs[r["name"]]):
                if pid not in local:
                    want.setdefault(pid, []).append(r["name"])
        lost, known, checked = [], [], 0
        try:
            proven = measured(project)
        except CouldNotLook as e:
            return {"could_not_look": str(e)}
        for d, man in sorted(items.items()):
            got = folders.get(d)
            if man is None or not got or got.get("m") != man:
                a = _about(os.path.join(workshop, d))
                got, changed = {"m": man, "a": list(a) if a else None}, True
                folders[d] = got
            a = got.get("a")
            if not a or a[0] not in want:
                continue
            checked += 1
            why = lacks(project, a)
            if why and a[0].lower() in proven:
                known.append({"games": want[a[0]], "packageId": a[0], "wsid": d, "why": why,
                              "measured": proven[a[0].lower()]})
            elif why:
                lost.append({"games": want[a[0]], "packageId": a[0], "wsid": d, "why": why})
        for d in [d for d in folders if d not in items]:
            del folders[d]
            changed = True
    except (OSError, ValueError, SyntaxError) as e:     # ET.ParseError is a SyntaxError
        return {"could_not_look": "Workshop or list not readable: %s: %s" % (type(e).__name__, e)}
    if cache_file and changed:
        try:
            os.makedirs(os.path.dirname(cache_file), exist_ok=True)
            tmp = cache_file + ".tmp%d" % os.getpid()
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"v": 2, "folders": folders, "local": locals_}, f)
            os.replace(tmp, cache_file)
        except OSError as e:
            print("game_version: the Workshop cache %s was not written: %s" % (cache_file, e), file=sys.stderr)
    out = {"games": [r["name"] for r in games], "checked": checked, "lost": lost}
    if known:
        out["known"] = known
    return out


def list_refusal(config, label, install_dir, workshop=None, act="write"):
    """None when the stored list `config`, written onto game `label` (its install `install_dir`), loads no Workshop mod
    that lost the version that game expects (workshop_check, the standing reading's own decider); else the refusal text,
    naming the lost mods and the ways through. A list, Workshop or setting that cannot be read is a refusal too.
    The danger: a hand --restore-full put the 1.6-era FULL.LATEST (79 such mods) on ArchBig on 2026-12-15 and the
    version alarm rang (OPS_RIMWORLD_VERSION_OFF_RESTORE_WZOJ); the owner ruled 2026-11-24 the full list is not needed."""
    try:
        want = expected_for(label)
    except CouldNotLook as e:
        return "will not %s %s onto %s: %s" % (act, config, label, e)
    if not os.path.isfile(config):
        ws = {"could_not_look": "the list %s could not be read: no such file" % config}
    else:
        r = {"game": label, "name": label, "dir": install_dir, "expected": want, "match": True}
        ws = workshop_check([r], want, workshop=workshop, configs={label: config})
    way = ("To go on: leave %s on its small list (modset_builder.py --tier <tier> --apply, or modlist_swap.py --minimal "
           "--apply); or measure each mod working on %s and name it under workshop_measured in %s; or pass "
           '--despite-lost "<why>" to %s it anyway.' % (label, want, os.path.relpath(GAMES_FILE, REPO), act))
    if "could_not_look" in ws:
        return "will not %s %s onto %s: could not look at its Workshop mods (%s). %s" % (
            act, config, label, ws["could_not_look"], way)
    lost = ws.get("lost") or []
    if not lost:
        return None
    names = [x["packageId"] for x in lost]
    return ("will not %s %s onto %s: it loads %d Workshop mod(s) that lost RimWorld %s (%s%s), which the version alarm "
            "counts (disk.rimworld_version_off). The owner ruled 2026-11-24 that the full list is no longer needed. %s"
            % (act, config, label, len(names), want, ", ".join(names[:8]),
               " and %d more" % (len(names) - 8) if len(names) > 8 else "", way))


def list_refusal_here(config, act="write"):
    """list_refusal for the game this process means (game_instance.current(): RM_GAME_INSTANCE, else a)."""
    import game_instance as G
    try:
        name = G.current()
        return list_refusal(config, _game_name(name), G.game_dir(name), act=act)
    except Exception as e:  # noqa: BLE001 - a game that cannot be named or found is a refusal with its reason
        return "will not %s %s: the game it is for could not be read (%s: %s); pass --despite-lost \"<why>\" to %s it " \
               "anyway" % (act, config, type(e).__name__, e, act)


def off(r):
    """True when a row reads another version or Steam will update it; None when it could not be read."""
    if "could_not_look" in r:
        return None
    return (not r["match"]) or bool(r.get("steam_update_pending"))


def line(r):
    if "could_not_look" in r:
        return "%-9s COULD NOT LOOK: %s" % (r["name"], r["could_not_look"])
    s = "%-9s %-18s %s  %s" % (r["name"], r["version"], "ok" if r["match"] else "OFF (expects %s)" % r["expected"], r["dir"])
    st = r.get("steam")
    if st:
        if "could_not_look" in st:
            s += "  | Steam manifest: COULD NOT LOOK (%s)" % st["could_not_look"]
        else:
            s += "  | Steam buildid %s target %s AutoUpdateBehavior %s BetaKey %r%s" % (
                st.get("buildid"), st.get("TargetBuildID"), st.get("AutoUpdateBehavior"), st.get("BetaKey") or "",
                "  STEAM WILL UPDATE IT" if r.get("steam_update_pending") else "")
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(prog="game_version.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("expected")
    s = sub.add_parser("check")
    s.add_argument("--json", action="store_true")
    s.add_argument("--defer", action="store_true", help=argparse.SUPPRESS)   # accepted from an older ops_watch; no effect
    s = sub.add_parser("refuse")
    s.add_argument("game", nargs="?")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "expected":
            print(expected())
            return EX_OK
        if a.cmd == "refuse":
            import game_instance as G
            name = G.check_name(a.game or G.current())
            why = refusal(_game_name(name), G.game_dir(name))
            if why:
                print("REFUSED: %s" % why, file=sys.stderr)
                return EX_OFF
            return EX_OK
        want, rows = check()
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e, file=sys.stderr)
        return EX_BLIND
    ws = workshop_check(rows, want)
    if a.json:
        print(json.dumps({"expected": want, "games": rows, "workshop": ws}))
    else:
        print("expected RimWorld %s (%s)" % (want, SETTING))
        for r in rows:
            print(line(r))
        if "could_not_look" in ws:
            print("Workshop: COULD NOT LOOK: %s" % ws["could_not_look"])
        else:
            print("Workshop: %d mod(s) that %s load(s) checked for %s; %d lost it%s" % (
                ws["checked"], ", ".join(ws["games"]) or "no %s game" % want, want, len(ws["lost"]),
                "".join("\n  LOST %s (%s) for %s: %s" % (x["packageId"], x["wsid"], ",".join(x["games"]), x["why"])
                        for x in ws["lost"])
                + "".join("\n  KNOWN %s (%s) for %s: %s; measured working: %s" % (
                    x["packageId"], x["wsid"], ",".join(x["games"]), x["why"], x["measured"]) for x in ws.get("known", []))))
    offs = [off(r) for r in rows]
    if any(o for o in offs) or ws.get("lost"):
        return EX_OFF
    if "could_not_look" in ws:
        return EX_BLIND
    return EX_BLIND if any(o is None for o in offs) else EX_OK


if __name__ == "__main__":
    sys.exit(main())
