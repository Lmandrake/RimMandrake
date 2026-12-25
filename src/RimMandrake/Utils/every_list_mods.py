#!/usr/bin/env python3
"""every_list_mods.py - the mods of ours that every game loads, in one place, and the step that puts them in a list. No AI.
The same step takes out each mod that no list may hold (retired_mods.json, `outOf: every list`).

Owner, 2026-12-22: "Make sure for all plants and animals in our entire game with size > 1 that they are set to be in proper
sorted order so south draws before north for overlap purposes". The sort is a mod (src/RimMandrake/SouthDrawsFront). On that
day no small list and no HanSolo run's list named the mod that held it, so nothing was sorted in any game being tested.

EVERY is the one list. Who reads it, so that a new list has it with nothing to remember:
  modset_builder.resolve_tier      every tier, so every small_list.json and every joint walk
  small_list.judge                 `small_list.py check` fails a list without it
  modcheck.runner.compose_test_list every composed modcheck/testq list, so it matches what launch loads
  game_instance.launch_stamp       the list of the coming load, whoever wrote it (a HanSolo run writes its own list by its own
                                   script); rw_game.sh runs the same step for game a of Guardian

User card, 2026-12-23, on when the ten old face mods leave: "Now". A list that a run copies from a savegame or from an old
backup still names them, so the launch is where they are kept out. A save that names an absent mod only warns at load.

    python3 src/RimMandrake/Utils/every_list_mods.py ensure <ModsConfig.xml> <game folder>    exit 0 it is there or was added,
                                                                                            1 it could not be added
"""
import glob
import hashlib
import json
import os
import re
import sys

SOUTH = "mandrake.rm.southdrawsfront"
EVERY = {SOUTH: "SouthDrawsFront"}          # packageId -> its folder in the game's Mods
HARMONY = "brrainz.harmony"                 # each of them patches with Harmony


def missing_from(pids):
    have = {_norm(p) for p in pids}
    return [p for p in EVERY if p not in have]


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
            if not retired_mods.out_of_every_list(_norm(m.group(1))):
                return m.group(0)
            gone.append(_norm(m.group(1)))
            return ""
        body = re.sub(r"[ \t]*<li>\s*([^<\s]+)\s*</li>[ \t]*(?:\r?\n)?", keep, block.group(1))
        if not gone:
            return ""
        _write(config, raw, text[:block.start(1)] + body + text[block.end(1):], books)
        return "; took the retired %s out of the list" % ", ".join(gone)
    except Exception as e:      # noqa: BLE001
        return "; retired mods COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)


def ensure(config, install_dir, books=None):
    """The step of each launch: drop_retired, then _add_missing -> (ok, text). text is "" when nothing changed."""
    dropped = drop_retired(config, books)
    ok, said = _add_missing(config, install_dir, books)
    return ok, dropped + said


def _add_missing(config, install_dir, books=None):
    """Add each EVERY mod the list lacks to the end of its activeMods -> (ok, text). text is "" when nothing changed.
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
        if not lack:
            return True, ""
        if HARMONY not in {_norm(p) for p in active}:
            return True, "; %s not added: the list has no Harmony" % ", ".join(lack)
        absent = [p for p in lack if _package_id(os.path.join(install_dir, "Mods", EVERY[p])) != p]
        add = [p for p in lack if p not in absent]
        if add:
            at = block.end(1)
            tail = re.search(r"\s*$", block.group(1)).group(0)
            new = text[:at - len(tail)] + "".join("\n    <li>%s</li>" % p for p in add) + (tail or "\n  ") + text[at:]
            _write(config, raw, new, books)
        said = "; added %s to the list" % ", ".join(add) if add else ""
        if absent:
            said += "; %s NOT INSTALLED in %s, so large plants and animals load unsorted: deploy_custom_mods.py --mod %s --apply" % (
                ", ".join(absent), os.path.join(install_dir, "Mods"), EVERY[absent[0]])
        return not absent, said
    except Exception as e:      # noqa: BLE001
        return False, "; South Draws Front COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("act", choices=["ensure"])
    ap.add_argument("config", help="the ModsConfig.xml of the coming load")
    ap.add_argument("game", help="that game's folder (holds Mods)")
    a = ap.parse_args()
    ok, said = ensure(a.config, a.game)
    print("list: " + (said[2:] if said else "holds %s" % ", ".join(EVERY)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
