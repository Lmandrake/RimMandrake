#!/usr/bin/env python3
"""stamp.py - the marked places of the plan, and no other, on the planet: a list of edits that `maptable replay` runs. No game is needed.

    python3 stamp.py <dump folder> <list.jsonl> --base <save> [--first <list.jsonl>]... [--plan-out <folder>]

A planet that no stamp has touched carries thousands of old marks of the called-out kinds (2,175 tiles on the planet of 2026-12-30), and the game
shows each famous one and each one on a day-side road. The stamp takes every mark of a called-out kind off, then puts the marks that
design/specs/2026-12-30-marks-and-landforms/build.py places on THIS planet, each with its name. The other marks stay as they are.
--first: lists that stand on the save already and not in the dump. --base: the save that the list is replayed on.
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
import planet as P      # noqa: E402
import record as R      # noqa: E402
import repaint          # noqa: E402

PLAN = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE)))), "design", "specs", "2026-12-30-marks-and-landforms")
# the kinds for which the plan names no landmark: the name of a place stands on its landmark, so each gets one of ours
OWN = {"Uplink": "RM_Landmark_Uplink", "Junk field": "RM_Landmark_JunkField", "Rich lode": "RM_Landmark_RichLode", "Giant bones": "RM_Landmark_GiantBones",
       "Old harbor": "RM_Landmark_IslandHarbor"}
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
        s.mutators = [m for m in s.mutators if ("mutator", m) not in marks]
        if t in plan or s.landmark and (("landmark", s.landmark[0]) in marks or s.landmark[0] in OWN.values()):
            s.landmark = None
        for r in plan.get(t, ()):
            s.mutators += [m for m in r["mutators"].split(";") if m and m not in s.mutators]
            if s.landmark is None or r["landmark"]:
                s.landmark = (r["landmark"] or OWN[r["idea"]], r["name"], False)
        if s != was:
            out[t] = s
    return out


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
    a.add_argument("--plan-out", help="keep the tables of build.py for this planet here")
    a = a.parse_args(argv)
    import game_paths
    save = os.path.join(game_paths.SAVES, a.base + ".rws")
    if not os.path.exists(save):
        raise SystemExit("no save %s" % save)
    p = P.read_dump(a.dump)
    for path in a.first:
        p = repaint.after(p, path)
    with tempfile.TemporaryDirectory() as d:
        folder = a.plan_out or d
        os.makedirs(folder, exist_ok=True)
        build(p, folder)
        marks, plan = plan_of(folder)
    new = stamp(p.tiles, marks, plan)
    if os.path.exists(a.list):
        raise SystemExit("%s is there already: take another name" % a.list)
    rec = R.Record(a.list)
    at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(save, "rb") as fh:
        sha = hashlib.sha256(fh.read()).hexdigest()
    rec.begin(sitting=os.path.splitext(os.path.basename(a.list))[0], base=a.base, base_sha256=sha, tiles=len(p.tiles), at=at)
    rec.add("stamp: the marked places of the plan, and no other", "I accept your marks and landforms plan.", at, {t: (p.tiles[t], s) for t, s in new.items()})
    carry = lambda tiles: sum(1 for s in tiles.values() if any(("mutator", m) in marks for m in s.mutators) or s.landmark and ("landmark", s.landmark[0]) in marks)
    print("%d tiles change; tiles with a called-out mark: %d before, %d after; the plan has %d marks on %d tiles" % (
        len(new), carry(p.tiles), carry(p.with_tiles(new).tiles), sum(map(len, plan.values())), len(plan)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
