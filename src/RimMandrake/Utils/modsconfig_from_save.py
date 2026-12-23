#!/usr/bin/env python3
"""
modsconfig_from_save.py — rebuild a ModsConfig.xml from the mod list a SAVEGAME
records inside itself.

WHY. 2026-09-07: a peer window swapped ModsConfig.xml to a 6-mod vanilla list for a
quicktest without first backing up the live 599-mod list. The newest config backup on
disk was two days old and 596 mods, so restoring from it would silently have dropped
three of the owner's mods — and a mod list that is quietly three short is the kind of
thing nobody notices until a def is missing.

🔑 THE SAVE IS THE BETTER SOURCE. Every .rws records `<modIds>` (with `<modNames>` and
`<modSteamIds>` beside it) in its header — the exact list, IN LOAD ORDER, that the save
was made with. That is strictly better than a config backup: it cannot be stale
relative to the save, because it IS the save's own list, and a save can only be loaded
with the mods it was made with anyway.

So when a mod list is lost, do not hunt for the freshest backup. Take it from the
newest savegame you care about.

    python3 modsconfig_from_save.py <save.rws>                 # report only
    python3 modsconfig_from_save.py <save.rws> --out FILE.xml  # write a ModsConfig

⚠️ This writes a FILE. It deliberately does NOT install over the live
Config/ModsConfig.xml — a running game does not see a new list, and an in-game list
change writes over it (skills/rimworld-start-prep/SKILL.md section 3). The next start
reads what is installed.
"""
import argparse
import os
import re
import sys

HEAD_BYTES = 600_000          # the meta block lives at the very top of the file


def mod_list(path):
    head = open(path, encoding="utf-8", errors="replace").read(HEAD_BYTES)
    out = {}
    for tag in ("modIds", "modNames", "modSteamIds"):
        m = re.search(r"<%s>(.*?)</%s>" % (tag, tag), head, re.S)
        out[tag] = re.findall(r"<li>([^<]*)</li>", m.group(1)) if m else []
    m = re.search(r"<gameVersion>([^<]*)</gameVersion>", head)
    out["gameVersion"] = m.group(1) if m else None
    return out


def list_version(save_version):
    """The <version> the written list carries: the version of this game's install when its major.minor differs from the
    save's. RimWorld resets a list of another major.minor to Core + DLC at the next start ("Mods config data is from
    version 1.6.4871 rev590 while we are running 1.7.5028 rev893. Resetting.", Steve1 2026-12-04), and every walk save
    made before the 1.7 move records 1.6. When the game's version cannot be read, the save's own, and it says so.
    -> (version, note or None)."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import game_instance
        import game_version as GV
        line, mm = GV.installed(game_instance.game_dir())
    except Exception as e:  # noqa: BLE001 - no reading: the save's own stamp, named as such
        if not save_version:
            try:
                save_version = GV.expected()      # neither reads: the version the games run (src/Directory.Build.props)
            except Exception:  # noqa: BLE001
                save_version = ""
        return save_version, "the game's version could not be read (%s): the list keeps the save's stamp %s" % (
            e, save_version)
    m = re.match(r"\s*(\d+)\.(\d+)", save_version or "")
    if m and "%s.%s" % m.groups() == mm:
        return save_version, None
    return line, "the save records %s and this game runs %s: the list carries %s" % (save_version, line, line)


def is_live_config(path):
    from game_paths import MODS_CONFIG, win_to_wsl

    live = win_to_wsl(MODS_CONFIG) if os.name != "nt" else MODS_CONFIG
    if os.path.normcase(os.path.realpath(path)) == os.path.normcase(os.path.realpath(live)):
        return True
    try:
        return os.path.samefile(path, live)
    except FileNotFoundError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("save")
    ap.add_argument("--out")
    ap.add_argument("--known-expansions", default="ludeon.rimworld.royalty,"
                    "ludeon.rimworld.ideology,ludeon.rimworld.biotech,"
                    "ludeon.rimworld.anomaly,ludeon.rimworld.odyssey")
    a = ap.parse_args()

    if not os.path.exists(a.save):
        sys.exit("no such save: %s" % a.save)
    d = mod_list(a.save)
    ids = d["modIds"]
    if not ids:
        sys.exit("no <modIds> block found in the first %d bytes — wrong file?" % HEAD_BYTES)

    print("%s" % os.path.basename(a.save))
    print("  gameVersion : %s" % d["gameVersion"])
    print("  mods        : %d (in load order)" % len(ids))
    print("  first 6     : %s" % ids[:6])
    names = d["modNames"]
    if names and len(names) == len(ids):
        print("  last 3      : %s" % ["%s (%s)" % (i, n) for i, n in zip(ids[-3:], names[-3:])])

    if not a.out:
        print("\nreport only. --out FILE.xml to write a ModsConfig.")
        return 0

    if is_live_config(a.out):
        sys.exit("REFUSING: --out points to the live ModsConfig.xml. Choose a separate output file.")

    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import retired_mods
    gone = [i for i in ids if retired_mods.out_of_every_list(i)]
    if gone:
        ids = [i for i in ids if i not in gone]
        print("  left out    : %s (retired_mods.json: out of every list; the save only warns at load)" % ", ".join(gone))

    version, note = list_version(d["gameVersion"])
    if note:
        print("  version     : %s" % note)
    ke = "\n".join("    <li>%s</li>" % e for e in a.known_expansions.split(",") if e)
    body = "\n".join("    <li>%s</li>" % i for i in ids)
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n'
           "<ModsConfigData>\n"
           "  <version>%s</version>\n"
           "  <activeMods>\n%s\n  </activeMods>\n"
           "  <knownExpansions>\n%s\n  </knownExpansions>\n"
           "</ModsConfigData>\n" % (version, body, ke))
    open(a.out, "w", encoding="utf-8", newline="\n").write(xml)
    print("\nwrote %s  (%d mods)" % (a.out, len(ids)))
    print("⚠️ install it with RimWorld CLOSED — the game rewrites ModsConfig.xml from")
    print("   memory on exit, so a write made while it runs is discarded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
