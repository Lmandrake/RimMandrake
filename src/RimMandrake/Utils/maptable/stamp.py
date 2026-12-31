#!/usr/bin/env python3
"""stamp.py - the marked places of the plan, and no other, on the planet: a list of edits that `maptable replay` runs. No game is needed.

    python3 stamp.py <dump folder> <list.jsonl> --base <save> [--first <list.jsonl>]... [--islands] [--plan-out <folder>]

A planet that no stamp has touched carries thousands of old marks of the called-out kinds (2,175 tiles on the planet of 2026-12-30), and the game
shows each famous one and each one on a day-side road. The stamp takes every mark of a called-out kind off, then puts the marks that
design/specs/2026-12-30-marks-and-landforms/build.py places on THIS planet, each with its name. Then each other mark that is not true of its
tile goes (needs.py, mark_needs.csv), and the radiation lies on the Wastes. A mark of the plan that is not true stops the stamp.
--islands: the lone islands of islands.csv, on a planet that is painted already. --first: lists that stand on the save already and not in the dump. --base: the save that the list is replayed on.
"""
import argparse
import collections
import csv
import datetime
import gzip
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import needs            # noqa: E402
import planet as P      # noqa: E402
import record as R      # noqa: E402
import repaint          # noqa: E402

PLAN = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE)))), "design", "specs", "2026-12-30-marks-and-landforms")
# the kinds for which the plan names no landmark: the name of a place stands on its landmark, so each gets one of ours
OWN = {"Uplink": "RM_Landmark_Uplink", "Junk field": "RM_Landmark_JunkField", "Rich lode": "RM_Landmark_RichLode", "Giant bones": "RM_Landmark_GiantBones",
       "Old harbor": "RM_Landmark_IslandHarbor"}
RADIATION = "RM_AmbientRadiation"
WORK_S = 1800      # danger: a build that hangs holds the command. It takes about 20 s.


def plan_of(folder):
    """({(type, kind)} that the plan calls out, {tile: its rows of called_out_tiles.csv})."""
    with open(os.path.join(folder, "table.csv"), encoding="utf-8") as fh:
        marks = {(r["type"], r["kind"]) for r in csv.DictReader(fh) if r["class"] == "CALLED OUT"} | {("landmark", k) for k in OWN.values()}
    rows = collections.defaultdict(list)
    with open(os.path.join(folder, "called_out_tiles.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows[int(r["tile"])].append(r)
    return marks, dict(rows)


def stamp(tiles, marks, plan):
    """{tile: its new state} for each tile of `tiles` that changes: the marks of the plan and no other of a called-out kind."""
    out = {}
    for t, was in tiles.items():
        s = was.copy()
        own = {m for r in plan.get(t, ()) for m in r["mutators"].split(";")}
        s.mutators = [m for m in s.mutators if m in own or ("mutator", m) not in marks]
        if t in plan or s.landmark and (("landmark", s.landmark[0]) in marks or s.landmark[0] in OWN.values()):
            s.landmark = None
        for r in plan.get(t, ()):
            s.mutators += [m for m in r["mutators"].split(";") if m and m not in s.mutators]
            if s.landmark is None or r["landmark"]:
                s.landmark = (r["landmark"] or OWN[r["idea"]], r["name"], False)
        if s != was:
            out[t] = s
    return out


def islands(p):
    """{tile: its new state} for the lone islands of islands.csv: land in the middle of a sea. Their marks come with the plan, which reads the same file."""
    out = {}
    with open(os.path.join(PLAN, "islands.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            t = int(r["tile"])
            if p.tiles[t].biome not in P.SEAS or any(p.tiles[n].biome not in P.SEAS for n in p.near(t)):
                raise SystemExit("tile %d of islands.csv is not open sea on this planet" % t)
            s = out[t] = p.tiles[t].copy()
            s.biome, s.elev, s.heat, s.hills = r["biome"], float(r["height_m"]), float(r["heat_c"]), P.HILLS.index(r["hills"])
            s.mutators, s.landmark = [], None
    return out


def radiation(p, taken):
    """The radiation of the land belongs to the Wastes: the plan's share of them (1 map in 20), the lowest flat pans with no sea beside."""
    wastes = [t for t, s in p.tiles.items() if s.biome == "RM_Wastes"]
    if any(RADIATION in p.tiles[t].mutators for t in wastes):
        return {}
    pans = [t for t in wastes if t not in taken and p.tiles[t].hills == 1 and not any(p.tiles[n].biome in P.SEAS for n in p.near(t))]
    out = {}
    for t in sorted(pans, key=lambda t: (p.tiles[t].elev, t * 2654435761 % 2 ** 32))[:round(len(wastes) / 20)]:
        out[t] = p.tiles[t].copy()
        out[t].mutators.append(RADIATION)
    return out


def whole(p, marks, plan):
    """{tile: its new state}: the marks of the plan, every other mark true of its tile, and the radiation on the Wastes."""
    q = p.with_tiles(stamp(p.tiles, marks, plan))
    q = q.with_tiles(needs.mend(needs.Ground(q), {t: [m for r in rows for m in r["mutators"].split(";")] for t, rows in plan.items()}))
    q = q.with_tiles(radiation(q, set(plan) | {o["tile"] for o in p.places if o.get("isSettlement")}))
    ground = needs.Ground(q)
    bad = [(t, k, why) for t in q.tiles for _, k, why in needs.untrue(ground, t)]
    if bad:
        raise SystemExit("%d marks would not be true of their tile: %s" % (len(bad), bad[:10]))
    return {t: s for t, s in q.tiles.items() if s != p.tiles[t]}


def dump(p, folder):
    """The planet as a dump folder, the form that build.py reads."""
    os.makedirs(folder, exist_ok=True)
    with gzip.open(os.path.join(folder, "states.txt.gz"), "wt", encoding="utf-8") as fh:
        fh.write("\n".join(p.tiles[t].line() for t in sorted(p.tiles)))
    for name, rows in (("places.json", p.places), ("regions.json", list(p.regions.values())), ("dry.json", sorted(p.dry))):
        with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
            json.dump(rows, fh)


def build(p, folder):
    """The plan worked out again for this planet, written into `folder`."""
    with tempfile.TemporaryDirectory() as d:
        dump(p, d)
        r = subprocess.run([sys.executable, os.path.join(PLAN, "build.py"), "--planet", d, "--out", folder], capture_output=True, text=True, timeout=WORK_S)
    if r.returncode:
        raise SystemExit("build.py places no marks on this planet: %s" % (r.stdout + r.stderr)[-1500:])


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("dump")
    a.add_argument("list")
    a.add_argument("--base", required=True, help="the name of the save that the list is for")
    a.add_argument("--first", action="append", default=[], help="a list that the save holds and the dump does not; may be given again")
    a.add_argument("--islands", action="store_true", help="put the lone islands of islands.csv on the planet first, as an edit of its own")
    a.add_argument("--plan-out", help="keep the tables of build.py for this planet here")
    a = a.parse_args(argv)
    import game_paths
    save = os.path.join(game_paths.SAVES, a.base + ".rws")
    if not os.path.exists(save):
        raise SystemExit("no save %s" % save)
    p = P.read_dump(a.dump)
    for path in a.first:
        if any(b is None for e in R.Record(path).edits for b, _ in e["regions"]):
            raise SystemExit("%s makes a region, and only the game gives a region its number: replay the list, dump the planet, and stamp that dump" % path)
        p = repaint.after(p, path)
    ground, p = p, p.with_tiles(islands(p)) if a.islands else p
    with tempfile.TemporaryDirectory() as d:
        folder = a.plan_out or d
        os.makedirs(folder, exist_ok=True)
        build(p, folder)
        marks, plan = plan_of(folder)
    new = whole(p, marks, plan)
    if os.path.exists(a.list):
        raise SystemExit("%s is there already: take another name" % a.list)
    rec = R.Record(a.list)
    at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(save, "rb") as fh:
        sha = hashlib.sha256(fh.read()).hexdigest()
    rec.begin(sitting=os.path.splitext(os.path.basename(a.list))[0], base=a.base, base_sha256=sha, tiles=len(p.tiles), at=at)
    if a.islands:
        rec.add("the lone islands of islands.csv", "I accept your marks and landforms plan.", at, {t: (ground.tiles[t], s) for t, s in p.tiles.items() if s != ground.tiles[t]})
    rec.add("stamp: the marked places of the plan, and each other mark true of its tile", "I accept your marks and landforms plan. | Yes, I'm happy with the mark placement and repaint. | I'm growing concerned that not enough care was taken for some placement", at, {t: (p.tiles[t], s) for t, s in new.items()})
    carry = lambda tiles: sum(1 for s in tiles.values() if any(("mutator", m) in marks for m in s.mutators) or s.landmark and ("landmark", s.landmark[0]) in marks)
    print("%d tiles change; tiles with a called-out mark: %d before, %d after; the plan has %d marks on %d tiles" % (
        len(new), carry(p.tiles), carry(p.with_tiles(new).tiles), sum(map(len, plan.values())), len(plan)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
