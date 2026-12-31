#!/usr/bin/env python3
"""stamp_names.py - the names of lands and seas onto a save of the planet: a list of edits that `maptable replay` runs. No game is needed.

    python3 stamp_names.py <dump folder> <list.jsonl> --base <save> [--first <list.jsonl>]... [--out <folder>]

The stamp takes every old named region off the planet and gives each tile the name that regions.csv gives it on THIS planet
(build.py works the rules out again on the dump). Each tile of the Fall Line gets the mark RUT_FallLine and no other tile keeps it: the mod
Fall Line Arrivals lets wrecks fall where the mark stands. Nothing else of a tile changes. Then, with the game on a fresh copy of the save:

    python3 src/RimMandrake/Utils/maptable/cli.py replay <list.jsonl> --save-as <a new name>

--first: lists that stand on the save already and not in the dump. --base: the save that the list is replayed on. --out: keep the
tables of build.py for this planet there. A save is never written over: replay --save-as takes a new name.
"""
import argparse
import datetime
import hashlib
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [HERE, os.path.join(ROOT, "src", "RimMandrake", "Utils", "maptable"), os.path.join(ROOT, "src", "RimMandrake", "Utils")]
import build as B        # noqa: E402

FIRST_ID = -1000         # a new region stands in the list under -1000, -1001, ...: the game gives its own number at the replay
RADIUS = 100.0           # the planet of the game
MARK_OF = {"Fall Line": "RUT_FallLine"}      # a name that is a rule of play too: the mark that a map of its tiles is made and played by
SAID = ("Can anything be done with the placenames on the worldmap? They are faint white ghosts that seem far too large and rather in the "
        "way, while adding little. It would be worth a pass to have Fable revisit them, regenerate them based on what's really there now, "
        "and display them better. Yes, I'm happy with the mark placement and repaint. | There should be no Latnern Deeps area of the map. \"Help Yourself\" -> The Trembling. "
        "Sunreach -> Darkreach. [...] They should be evocative, not slapstick. [...] Lampless is good. Mould Marches -> The Marches. Fall Line was supposed to be a "
        "large area where things tend to fall from orbit onto the planet.")


def edit_of(p, region, labels, mark_of=MARK_OF):
    """(tiles {id: (before, after)}, regions [(before, after)]): every old region goes, each name of `labels` comes with its tiles.
    region: {tile: name}. A tile with no name ends in no region. mark_of: {name: the mark that its tiles carry and no other tile}."""
    import record as R
    ids, pairs = {}, []
    for k, l in enumerate(labels):
        ids[l["name"]] = FIRST_ID - k
        pairs.append((None, {"uniqueID": ids[l["name"]], "def": "Desert", "name": l["name"], "drawAngle": 0.0,
                             "maxDrawSizeInTiles": max(2.0, round(l["length"], 1)), "center_tile": l["tile"],
                             "drawCenter": dict(zip("xyz", (round(c * RADIUS, 4) for c in l["game"][1])))}))
    odd = sorted({n for n in region.values() if n not in ids})
    if odd:
        raise ValueError("tiles carry a name that has no line of letters: %s" % ", ".join(odd))
    tiles = {}
    for t, was in p.tiles.items():
        s = was.copy()
        s.region = ids[region[t]] if t in region else -1
        mark = mark_of.get(region.get(t))
        s.mutators = [m for m in s.mutators if m == mark or m not in mark_of.values()]
        if mark and mark not in s.mutators:
            s.mutators.append(mark)
        tiles[t] = (was, s)                           # each tile leaves its old region, so each is in the edit
    pairs += [(R.region_row(r), None) for _, r in sorted(p.regions.items())]
    return tiles, pairs


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("dump")
    a.add_argument("list")
    a.add_argument("--base", required=True, help="the name of the save that the list is for")
    a.add_argument("--first", action="append", default=[], help="a list that the save holds and the dump does not; may be given again")
    a.add_argument("--out", help="keep the tables of build.py for this planet here")
    a = a.parse_args(argv)
    import game_paths
    import planet as P
    import record as R
    import repaint
    save = os.path.join(game_paths.SAVES, a.base + ".rws")
    if not os.path.exists(save):
        raise SystemExit("no save %s" % save)
    if os.path.exists(a.list):
        raise SystemExit("%s is there already: take another name" % a.list)
    p = P.read_dump(a.dump)
    for path in a.first:
        p = repaint.after(p, path)
    with tempfile.TemporaryDirectory() as d:
        land, rows, region, labels = B.build(a.dump, a.out or d, p)
    tiles, pairs = edit_of(p, region, labels)
    rec = R.Record(a.list)
    at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(save, "rb") as fh:
        sha = hashlib.sha256(fh.read()).hexdigest()
    rec.begin(sitting=os.path.splitext(os.path.basename(a.list))[0], base=a.base, base_sha256=sha, tiles=len(p.tiles), at=at)
    rec.add("stamp: the names of lands and seas and no other, and the mark of the Fall Line on its tiles", SAID, at, tiles, regions=pairs)
    print("%d old names go, %d names come, on %d of %d tiles" % (len(p.regions), len(labels), len(region), len(p.tiles)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
