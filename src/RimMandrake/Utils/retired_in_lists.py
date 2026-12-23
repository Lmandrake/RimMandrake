#!/usr/bin/env python3
"""retired_in_lists.py - a retired mod is in no mod list that we keep.

The danger: a retired mod that stays in one kept list comes back into a game the next time that list is used, and nothing
says so. The retired mods are the rows of infrastructure/state/facts/retired_mods.json (retired_mods.py reads them).

    python3 src/RimMandrake/Utils/retired_in_lists.py check            the lists of this repo
    python3 src/RimMandrake/Utils/retired_in_lists.py check --machine  also each game's ModsConfig.xml and HanSolo's lists
                                                                       on the machine where the command runs

A list that we keep, in the repo: ModsConfig.FULL.LATEST.xml, ModsConfig.MINIMAL.xml, ModsConfig.VANILLA_BRIDGE*.xml, each
ModsConfig.<PROFILE>.RULED_*.xml, manifest.FULL.json and each design/concepts/<Mod>/version/small_list.json. The other files
of infrastructure/state/modlists/ and deployed/config/ are history and keep what they held. On a machine: the
Config/ModsConfig.xml of each game, and under ~/hansolo/runs/ each ModsConfig*.xml of an outbox/ or tools/live/ folder and the
newest work/ModsConfig.FIRSTLANDING.r<N>.xml (HanSolo's tools build other lists from that one).

A list of the repo may hold no retired mod. A list of a machine may hold no mod whose row says `outOf: every list`; any other
retired mod in it is a NOTE, because a start save's own list keeps the donors that the save was made with.

Exit 0: no fault. Exit 1: a list holds a mod that it may not hold; each is named. Exit 2: a list could not be read, or none was
found, and no list that was read has a fault.
Test: selftest_retired_in_lists.py.
"""
import argparse
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "rimflow")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import retired_mods  # noqa: E402

KEPT_PATTERNS = ("ModsConfig.FULL.LATEST.xml", "ModsConfig.MINIMAL.xml", "ModsConfig.VANILLA_BRIDGE*.xml",
                 "ModsConfig.*.RULED_*.xml", "manifest.FULL.json")


def repo_lists(repo=REPO):
    """-> the paths of the lists that the repo keeps."""
    store = os.path.join(repo, "infrastructure", "state", "modlists")
    out = [p for pat in KEPT_PATTERNS for p in sorted(glob.glob(os.path.join(store, pat)))]
    return out + sorted(glob.glob(os.path.join(repo, "design", "concepts", "*", "version", "small_list.json")))


def hansolo_lists(home=None):
    """-> the paths of the lists that HanSolo keeps in its run folders, [] when this machine has no ~/hansolo."""
    runs = os.path.join(home or os.path.expanduser("~/hansolo"), "runs")
    out = []
    for sub in (("outbox",), ("tools", "live")):
        out += sorted(glob.glob(os.path.join(runs, "*", *sub, "ModsConfig*.xml")))
    for run in sorted(glob.glob(os.path.join(runs, "*", "work"))):
        rounds = [p for p in glob.glob(os.path.join(run, "ModsConfig.FIRSTLANDING.r*.xml")) if re.search(r"\.r\d+\.xml$", p)]
        out += sorted(rounds, key=lambda p: int(re.search(r"\.r(\d+)\.xml$", p).group(1)))[-1:]
    return out


def game_lists():
    """-> [(game name, path of its ModsConfig.xml)] for the games of this machine."""
    import game_instance
    import game_names
    mach = game_names.machine()
    out = []
    for letter, name in zip(game_names.letters_on(mach), game_names.names_on(mach)):
        cfg = game_instance.a_config_dir() if letter == "a" else os.path.join(game_instance.data_dir(letter), "Config")
        out.append((name, os.path.join(cfg, "ModsConfig.xml")))
    return out


def _ids(node):
    """-> every string of a small_list.json or a manifest, its keys too (`also` names a mod by its key). Prose is no
    fault: a retired mod is matched on the whole string."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield k
            yield from _ids(v)
    elif isinstance(node, list):
        for v in node:
            yield from _ids(v)
    elif isinstance(node, str):
        yield node


def read_ids(path):
    """-> the ids of one list. Raises OSError, ValueError or ET.ParseError when the list cannot be read."""
    if path.endswith(".json"):
        with open(path, encoding="utf-8") as fh:
            return [s.strip() for s in _ids(json.load(fh))]
    active = ET.parse(path).getroot().find("activeMods")
    if active is None:
        raise ValueError("no <activeMods>")
    return [(li.text or "").strip() for li in active.findall("li")]


def check(paths, forbidden=retired_mods.is_retired, out=print):
    """-> (count of lists that hold a mod `forbidden` names, count of lists that could not be read)."""
    bad = blind = 0
    for p in paths:
        try:
            held = sorted({i.lower() for i in read_ids(p) if retired_mods.is_retired(i)})
        except (OSError, ValueError, ET.ParseError) as e:
            blind += 1
            out("NOT READ  %s: %s" % (p, e))
            continue
        faults = [i for i in held if forbidden(i)]
        notes = [i for i in held if i not in faults]
        if faults:
            bad += 1
            out("RETIRED   %s holds %s" % (p, ", ".join(faults)))
        if notes:
            out("NOTE      %s keeps %s" % (p, ", ".join(notes)))
    return bad, blind


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("verb", choices=("check",))
    ap.add_argument("--machine", action="store_true", help="also the games' lists and HanSolo's lists on this machine")
    a = ap.parse_args(argv)
    kept, theirs = repo_lists(), []
    if a.machine:
        games = game_lists()
        for name, p in games:
            print("game      %s: %s" % (name, p))
        theirs = [p for _n, p in games] + hansolo_lists()
    bad, blind = check(kept)
    more = check(theirs, retired_mods.out_of_every_list)
    bad, blind = bad + more[0], blind + more[1]
    print("%d lists: %d hold a mod that they may not hold, %d not read" % (len(kept) + len(theirs), bad, blind))
    return 1 if bad else 2 if blind or not kept else 0


if __name__ == "__main__":
    sys.exit(main())
