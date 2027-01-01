#!/usr/bin/env python3
"""every_list_mods.py - the mods of ours that every game loads, in one place, and the step that puts them in a list. No AI.
The same step takes out each mod that no list may hold (retired_mods.json, `outOf: every list`).

Owner, 2026-12-22: "Make sure for all plants and animals in our entire game with size > 1 that they are set to be in proper
sorted order so south draws before north for overlap purposes". The sort is a mod (src/RimMandrake/SouthDrawsFront). On that
day no small list and no HanSolo run's list named the mod that held it, so nothing was sorted in any game being tested.

Owner, 2026-12-25: "I think every biome tester map should just have Huge Things from now on, ok? It's fundamental to Baroque
Biomes." BIOME is that list: a list that loads a mod of ours with a BiomeDef in it (holds_biome) loads Huge Things too, in front of
our other mods, and the launch step puts the source's current build into the game with it.

EVERY is the one list. Who reads it, so that a new list has it with nothing to remember:
  modset_builder.resolve_tier      every tier, so every small_list.json and every joint walk
  small_list.judge                 `small_list.py check` fails a list without it
  modcheck.runner.compose_test_list every composed modcheck/testq list, so it matches what launch loads
  game_instance.launch_stamp       the list of the coming load, whoever wrote it (a HanSolo run writes its own list by its own
                                   script); rw_game.sh runs the same step for game a of Guardian

User card, 2026-12-23, on when the ten old face mods leave: "Now". A list that a run copies from a savegame or from an old
backup still names them, so the launch is where they are kept out. A save that names an absent mod only warns at load.

The user, 2026-12-31, on the look of the interface: "we need to capture this for all other UI's we're developing in the game, for the
whole game, so it's all of one cloth." WALK is the mod that brings that look. A list of a game that he walks gets it at the run's
deploy and at the start of the walk (HanSolo harness/menu_shell.sh, which brings main's build with it); no other list does.

    python3 src/RimMandrake/Utils/every_list_mods.py ensure <ModsConfig.xml> <game folder>    exit 0 it is there or was added,
                                                                                            1 it could not be added
    python3 src/RimMandrake/Utils/every_list_mods.py walk <ModsConfig.xml> <game folder>      the same for the WALK mods
"""
import functools
import glob
import hashlib
import json
import os
import re
import shutil
import sys

SOUTH = "mandrake.rm.southdrawsfront"
EVERY = {SOUTH: "SouthDrawsFront"}          # packageId -> its folder in the game's Mods
HUGE = "mandrake.rm.hugethings"
BIOME = {HUGE: "HugeThings"}                # the same, for a list that loads a biome of ours
WALK = {"mandrake.rut.menushell": "MenuShell"}      # the same, for a list of a game that he walks
ADDED = {**EVERY, **BIOME}                  # what the launch may add: a list or a save from before it came still stands
HARMONY = "brrainz.harmony"                 # each of them patches with Harmony
OURS = "mandrake."
AFTER = (HARMONY, "neku.largepawns")        # what Huge Things' About.xml asks to load after, besides the game's own
SOURCE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BENCH = os.path.expanduser("~/rm/bench/src/RimMandrake")       # each machine's clone of origin/main
SHIPPED = ("About", "Assemblies", "Defs", "Languages", "Patches", "Textures", "Sounds", "LoadFolders.xml")


def source_of(places=(SOURCE, BENCH)):
    """-> the first src/RimMandrake that holds the BIOME mods, or None. HanSolo's frozen tools hold no mod: there it is the bench clone."""
    return next((p for p in places if all(glob.glob(os.path.join(p, f, "Assemblies", "*.dll")) for f in BIOME.values())), None)


def missing_from(pids, biome=False):
    """The mods that a list lacks. biome: the list loads a biome of ours."""
    have = {_norm(p) for p in pids}
    return [p for p in ADDED if p not in have and (biome or p in EVERY)]


@functools.lru_cache(maxsize=None)
def holds_biome(folder):
    """Does the mod folder hold a BiomeDef, in any Defs folder of it (a composed mod keeps one for each part)?"""
    for base, _dirs, files in os.walk(folder or ""):
        if "Defs" in os.path.relpath(base, folder).split(os.sep):
            for name in files:
                if name.endswith(".xml"):
                    with open(os.path.join(base, name), "rb") as f:
                        if re.search(rb"<BiomeDef[\s>]", f.read()):
                            return True
    return False


def list_holds_biome(pids, folder_of):
    """folder_of: packageId -> the folder of that mod, or None."""
    return any(p.startswith(OURS) and holds_biome(folder_of(p)) for p in map(_norm, pids) if folder_of(p))


def _installed(install_dir, pids):
    """-> {packageId: folder} of those mods in the game's Mods."""
    mods, want, out = os.path.join(install_dir, "Mods"), set(pids), {}
    for name in sorted(os.listdir(mods)) if os.path.isdir(mods) else ():
        if len(out) == len(want):
            break
        try:
            pid = _package_id(os.path.join(mods, name))
        except Exception:       # noqa: BLE001 - a stranger's broken About.xml says nothing about our mods
            continue
        if pid in want:
            out.setdefault(pid, os.path.join(mods, name))
    return out


def _copy_build(pid, install_dir, source):
    """Put the source's build of the mod into the game when the game's DLL is another one -> text. The step runs only while the
    game is down, and only for a mod that the step itself adds: a run that names the mod brought its own build."""
    src, dest = os.path.join(source or "", BIOME[pid]), os.path.join(install_dir, "Mods", BIOME[pid])

    def dlls(d):
        out = {}
        for p in glob.glob(os.path.join(d, "Assemblies", "*.dll")):
            with open(p, "rb") as f:
                out[os.path.basename(p)] = hashlib.md5(f.read()).hexdigest()
        return out
    if not source or not dlls(src) or dlls(src) == dlls(dest):
        return ""
    new, old = dest + ".new", dest + ".old"
    for p in (new, old):
        shutil.rmtree(p, ignore_errors=True)
    os.makedirs(new)
    for name in SHIPPED:
        p = os.path.join(src, name)
        if not os.path.exists(p) and name in ("Textures", "Sounds"):
            p = os.path.join(dest, name)        # a slim clone holds no media: the game keeps its own
        if os.path.isdir(p):
            shutil.copytree(p, os.path.join(new, name))
        elif os.path.isfile(p):
            shutil.copy2(p, new)
    if os.path.isdir(dest):
        os.rename(dest, old)
    os.rename(new, dest)
    shutil.rmtree(old, ignore_errors=True)
    return "; copied the current build of %s into the game" % BIOME[pid]


def _norm(p):
    p = str(p or "").strip().lower()
    return p[:-len("_steam")] if p.endswith("_steam") else p


def _package_id(folder):
    import xml.etree.ElementTree as ET
    try:
        return _norm(ET.parse(os.path.join(folder, "About", "About.xml")).getroot().findtext("packageId"))
    except FileNotFoundError:
        return None


def _follow_swap_books(old, new, books=None):
    """modset_builder.py proves that a list is still the tier it wrote by the md5 in its swap marker, and --restore refuses
    any other list (it did, ArchSmall 2026-12-22 13:14 PST, after this step's own added line). So a marker that names the list
    as it was before the added line now names it as it is. -> how many markers moved."""
    if books is None:
        import rmpaths
        try:
            books = rmpaths.rm_str("modset_swaps")
        except rmpaths.RmDataRootUnset:
            return 0                        # no agent storage on this shell: modset_builder keeps no book there either
    n = 0
    for marker in glob.glob(os.path.join(books, "*", "ModsConfig.swap-active.json")):
        try:
            with open(marker, encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError):
            continue                        # modset_builder names an unreadable marker itself
        if isinstance(m, dict) and m.get("tier_md5") == old:
            m["tier_md5"] = new
            with open(marker + ".tmp", "w", encoding="utf-8") as f:
                json.dump(m, f)
            os.replace(marker + ".tmp", marker)
            n += 1
    return n


def _write(config, raw, new, books):
    tmp = config + ".every.tmp"
    with open(tmp, "wb") as f:
        f.write(new.encode("utf-8"))
    os.replace(tmp, config)
    _follow_swap_books(hashlib.md5(raw).hexdigest(), hashlib.md5(new.encode("utf-8")).hexdigest(), books)


def drop_retired(config, books=None):
    """Take each mod that no list may hold out of activeMods -> text, "" when the list holds none. Never raises: a launch
    never fails on this step."""
    try:
        import retired_mods
        with open(config, "rb") as f:
            raw = f.read()
        text = raw.decode("utf-8-sig")
        block = re.search(r"<activeMods>(.*?)</activeMods>", text, re.S)
        if not block:
            return ""                       # ensure says that the list has no activeMods
        gone = []

        def keep(m):
            if not m.group(1) or not retired_mods.out_of_every_list(_norm(m.group(1))):
                return m.group(0)
            gone.append(_norm(m.group(1)))
            return ""
        body = re.sub(r"<!--.*?-->|[ \t]*<li>\s*([^<\s]+)\s*</li>[ \t]*(?:\r?\n)?", keep, block.group(1), flags=re.S)
        if not gone:
            return ""
        _write(config, raw, text[:block.start(1)] + body + text[block.end(1):], books)
        return "; took the retired %s out of the list" % ", ".join(gone)
    except Exception as e:      # noqa: BLE001
        return "; retired mods COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)


def ensure(config, install_dir, books=None, source=""):
    """The step of each launch: drop_retired, then _add_missing -> (ok, text). source: where the current builds are ("": source_of; None:
    nowhere). text is "" when nothing changed."""
    source = source_of() if source == "" else source
    dropped = drop_retired(config, books)
    ok, said = _add_missing(config, install_dir, books, source)
    return ok, dropped + said


def _place(active, pid):
    """-> the index in the list for a BIOME mod: in front of our first mod, and after the game's own and AFTER."""
    ids = [_norm(p) for p in active]
    first = next((i for i, p in enumerate(ids) if p.startswith(OURS)), len(ids))
    return max([first] + [i + 1 for i, p in enumerate(ids) if p in AFTER or p.startswith("ludeon.")])


def _add_missing(config, install_dir, books=None, source=None):
    """Add each EVERY mod the list lacks to the end of its activeMods, and each BIOME mod to its _place when the list holds a biome
    of ours -> (ok, text). text is "" when nothing changed.
    A list without Harmony (Core alone) is left as it is, and a mod that is not installed is named, never listed: RimWorld
    drops an absent mod with a warning. Never raises: a launch never fails on this step."""
    try:
        with open(config, "rb") as f:
            raw = f.read()
        text = raw.decode("utf-8-sig")
        block = re.search(r"<activeMods>(.*?)</activeMods>", text, re.S)
        if not block:
            return False, "; South Draws Front COULD NOT LOOK (%s has no activeMods)" % config
        active = re.findall(r"<li>\s*([^<\s]+)\s*</li>", re.sub(r"<!--.*?-->", "", block.group(1), flags=re.S))
        lack = missing_from(active)
        maybe = [p for p in missing_from(active, biome=True) if p not in lack]
        if maybe:
            folders = _installed(install_dir, [p for p in map(_norm, active) if p.startswith(OURS)])
            if list_holds_biome(active, folders.get):
                lack = maybe + lack
        if not lack:
            return True, ""
        if HARMONY not in {_norm(p) for p in active}:
            return True, "; %s not added: the list has no Harmony" % ", ".join(lack)
        copied = "".join(_copy_build(p, install_dir, source) for p in lack if p in BIOME)
        absent = [p for p in lack if _package_id(os.path.join(install_dir, "Mods", ADDED[p])) != p]
        add = [p for p in lack if p not in absent]
        if add:
            body = block.group(1)
            for p in add:
                spots = [m for m in re.finditer(r"<!--.*?-->|(<li>\s*[^<\s]+\s*</li>)", body, re.S) if m.group(1)]
                i = _place([re.sub(r"</?li>", "", m.group(0)) for m in spots], p) if p in BIOME else len(spots)
                at = spots[i - 1].end() if i else 0
                body = body[:at] + "\n    <li>%s</li>" % p + (body[at:] or "\n  ")
            _write(config, raw, text[:block.start(1)] + body + text[block.end(1):], books)
        said = ("; added %s to the list" % ", ".join(add) if add else "") + copied
        for p in absent:
            said += "; %s NOT INSTALLED in %s, so %s: deploy_custom_mods.py --mod %s --apply" % (
                p, os.path.join(install_dir, "Mods"), "a click on a large plant's picture misses it" if p in BIOME else
                "large plants and animals load unsorted", ADDED[p])
        return not absent, said
    except Exception as e:      # noqa: BLE001
        return False, "; the mods of every list COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)


def ensure_walk(config, install_dir, books=None):
    """Name each WALK mod in the list, in front of our first mod -> (ok, text); text is "" when nothing changed. A list without
    Harmony and a mod that is not in the game change nothing. Never raises: no walk waits for a look."""
    try:
        with open(config, "rb") as f:
            raw = f.read()
        text = raw.decode("utf-8-sig")
        block = re.search(r"<activeMods>(.*?)</activeMods>", text, re.S)
        if not block:
            return False, "; the look of the interface COULD NOT LOOK (%s has no activeMods)" % config
        body, said = block.group(1), ""
        for pid, folder in WALK.items():
            spots = [m for m in re.finditer(r"<!--.*?-->|<li>\s*([^<\s]+)\s*</li>", body, re.S) if m.group(1)]
            active = [m.group(1) for m in spots]
            if pid in map(_norm, active):
                continue
            if HARMONY not in map(_norm, active):
                return True, "; %s not added: the list has no Harmony" % pid
            if _package_id(os.path.join(install_dir, "Mods", folder)) != pid:
                return False, "; %s NOT INSTALLED in %s, so he sees the plain windows of the game" % (pid, os.path.join(install_dir, "Mods"))
            at = spots[_place(active, pid) - 1].end()
            body = body[:at] + "\n    <li>%s</li>" % pid + body[at:]
            said += "; added %s to the list" % pid
        if said:
            _write(config, raw, text[:block.start(1)] + body + text[block.end(1):], books)
        return True, said
    except Exception as e:      # noqa: BLE001
        return False, "; the look of the interface COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("act", choices=["ensure", "walk"])
    ap.add_argument("config", help="the ModsConfig.xml of the coming load")
    ap.add_argument("game", help="that game's folder (holds Mods)")
    a = ap.parse_args()
    if a.act == "walk":
        ok, said = ensure_walk(a.config, a.game)
        print("list: " + (said[2:] if said else "holds %s" % ", ".join(WALK)))
        return 0 if ok else 1
    ok, said = ensure(a.config, a.game)
    print("list: " + (said[2:] if said else "holds %s, and Huge Things when it holds a biome" % ", ".join(EVERY)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
