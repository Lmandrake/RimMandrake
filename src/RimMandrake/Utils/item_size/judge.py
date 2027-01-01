#!/usr/bin/env python3
"""judge.py: blind reads of the item size scenes, and the score of each cell.

    python3 src/RimMandrake/Utils/item_size/judge.py read  <folder> --ppc 38 [--ppc 23] [--tag a] [--jobs 5] [--per 4] [--limit N]
    python3 src/RimMandrake/Utils/item_size/judge.py score <folder>

`read` shows a judge (picture_judge.py: Gemini, then Claude) four pictures a call, each of another ground or light, under names that tell
nothing. The question says that some pictures hold nothing. Answers land in <folder>/reads/<tag>_<ppc>_<call>.json; a call that is there is
not asked again. `score` matches each answer to the truth in manifest.json: SEEN when a find lies on the item (within 1.2 squares, and
at least 24 pixels), TOLD when its name fits too. The chance line matches the same answers to the items of ANOTHER scene, so it shows
how often a find falls on an item by luck. A model's eye is not a person's eye: these reads only narrow the sizes.
"""
import argparse
import collections
import json
import random
import re
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

QUESTION = """Each picture is a piece of a screenshot of a colony game seen from straight above, at the size at which the player sees it.
You are the player, and you look over your map for things that somebody could pick up. For each picture, list every loose object and every
small creature that lies on the ground. Some pictures hold none at all, and a wrong find counts against you as much as a miss.
Do not list: people, plants, big grey rock chunks, walls, the wooden table, or marks and seams of the ground itself.
For each find give x and y in thousandths of the picture's width and height, counted from the top left corner; what it is, in one to
three words ("unknown" when something lies there and you cannot tell what); and how sure you are that something lies there, 0 to 100.
Look at the pictures only as they are: do not crop, enlarge or process them.
Answer with JSON and nothing else, one key for each picture by its number: {"01": [{"x": 512, "y": 300, "what": "...", "sure": 80}], "02": []}"""
NAMES = {"Knife": "knife|blade|dagger|sword|machete", "Pistol": "gun|pistol|blaster|rifle|firearm|revolver|weapon", "Hammer": "hammer|mallet|maul|dumbbell|barbell|mace",
         "Plate": "tray|plate|meal|food|bowl|dish|soup", "Box": "box|crate|chest|container|case|parts|bin", "Glow": "crystal|gem|shard|jewel",
         "Grub": "grub|larva|worm|maggot|caterpillar|insect|bug|slug"}


def jobs_of(rows, ppcs, per, seed):
    """Calls of `per` pictures: no two of one ground in a call, so that no picture gives another one away."""
    rng, out = random.Random(seed), []
    for ppc in ppcs:
        by = collections.defaultdict(list)
        for r in rows:
            if r["ppc"] == ppc:
                by[r["ground"]].append(r)
        for v in by.values():
            rng.shuffle(v)
        n = 0
        while any(by.values()):
            full = sorted((g for g in by if by[g]), key=lambda g: (-len(by[g]), rng.random()))[:per]
            call = [by[g].pop() for g in full]
            rng.shuffle(call)
            out.append((ppc, n, call))
            n += 1
    return out


def read(folder, ppcs, tag, jobs, per, limit):
    import picture_judge
    rows = json.loads((folder / "manifest.json").read_text())
    (folder / "reads").mkdir(exist_ok=True)
    todo = jobs_of(rows, ppcs, per, tag)[:limit or None]

    def one(job):
        ppc, n, call = job
        dst = folder / "reads" / ("%s_%d_%03d.json" % (tag, ppc, n))
        if dst.exists():
            return "kept"
        with tempfile.TemporaryDirectory() as t:
            pics = []
            for i, r in enumerate(call):
                pics.append(Path(t) / ("picture%d.png" % (i + 1)))
                shutil.copy(folder / r["file"], pics[-1])
            try:
                a = picture_judge.ask(QUESTION, pics, name="item size test: find loose objects")
                got = json.loads(re.search(r"\{.*\}", str(a), re.S).group(0))
            except Exception as e:  # noqa: BLE001  (a call that failed is UNMEASURED: no file, and a second run asks again)
                return "UNMEASURED %s: %s" % (type(e).__name__, str(e)[:160])
        ans = {r["file"]: next((v for k, v in got.items() if re.sub(r"\D", "", k).lstrip("0") == str(i + 1)), None) for i, r in enumerate(call)}
        dst.write_text(json.dumps({"provider": a.provider, "model": a.model, "seconds": a.seconds, "ppc": ppc, "answers": ans}, indent=1))
        return a.provider
    with ThreadPoolExecutor(jobs) as ex:
        print(collections.Counter(ex.map(one, todo)))


def match(items, finds, size, ppc):
    """-> {item index: find}. Each find goes to the nearest free item in reach, nearest pairs first."""
    reach = max(24, 1.2 * ppc)
    pairs = sorted((((i["u"] - f["x"] / 1000 * size[0]) ** 2 + (i["v"] - f["y"] / 1000 * size[1]) ** 2) ** .5, a, b)
                   for a, i in enumerate(items) for b, f in enumerate(finds))
    got, used = {}, set()
    for d, a, b in pairs:
        if d <= reach and a not in got and b not in used:
            got[a] = finds[b]
            used.add(b)
    return got


def table(folder):
    """-> (one row for each shown item and read, one row for each shown picture and read)."""
    rows = {r["file"]: r for r in json.loads((folder / "manifest.json").read_text())}
    shown, pics = [], []
    for f in sorted((folder / "reads").glob("*.json")):
        d = json.loads(f.read_text())
        for file, finds in d["answers"].items():
            if finds is None:
                continue
            r = rows[file]
            finds = [x for x in finds if isinstance(x.get("x"), (int, float)) and isinstance(x.get("y"), (int, float))]
            got = match(r["items"], finds, r["size"], r["ppc"])
            others = [o for o in rows.values() if o["ppc"] == r["ppc"] and o["ground"] == r["ground"] and o["items"] and o["file"] != file]
            luck = [len(match(o["items"], finds, r["size"], r["ppc"])) for o in others]
            pics.append({"file": file, "ppc": r["ppc"], "ground": r["ground"], "light": r["light"], "items": len(r["items"]), "finds": len(finds), "hits": len(got),
                         "luck": sum(luck) / len(luck) if luck else 0, "provider": d["provider"], "read": f.stem})
            for a, i in enumerate(r["items"]):
                w = str(got[a].get("what", "")) if a in got else ""
                shown.append({**i, "file": file, "ppc": r["ppc"], "ground": r["ground"], "light": r["light"], "provider": d["provider"], "read": f.stem,
                              "seen": a in got, "told": bool(w and re.search(NAMES[i["item"]], w, re.I)), "what": w})
    return shown, pics


def grid(shown, by, across, key):
    cell = collections.defaultdict(lambda: [0, 0])
    for s in shown:
        c = cell[s[by], s[across]]
        c[0] += s[key]
        c[1] += 1
    cols = sorted({k[1] for k in cell}, key=lambda v: (isinstance(v, str), v))
    print("%-13s" % key.upper() + "".join("%9s" % c for c in cols))
    for row in sorted({k[0] for k in cell}, key=str):
        print("%-13s" % row + "".join("%9s" % ("%d/%d" % tuple(cell[row, c]) if (row, c) in cell else "-") for c in cols))


def score(folder):
    shown, pics = table(folder)
    (folder / "scored.json").write_text(json.dumps(shown))
    print("reads: %s" % collections.Counter((p["provider"], p["ppc"]) for p in pics))
    for ppc in sorted({p["ppc"] for p in pics}, reverse=True):
        p = [x for x in pics if x["ppc"] == ppc]
        e, f = [x for x in p if not x["items"]], [x for x in p if x["items"]]
        print("\n== %d pixels a square: %d pictures with items, %d finds, %d on an item, by luck %.1f; %d empty pictures, %d finds in them"
              % (ppc, len(f), sum(x["finds"] for x in f), sum(x["hits"] for x in f), sum(x["luck"] for x in f), len(e), sum(x["finds"] for x in e)))
        s = [x for x in shown if x["ppc"] == ppc]
        for by in ("item", "ground", "light"):
            for key in ("seen", "told"):
                grid(s, by, "feet", key)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("act", choices=("read", "score"))
    ap.add_argument("folder", type=Path)
    ap.add_argument("--ppc", type=int, action="append")
    ap.add_argument("--tag", default="a")
    ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--per", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    read(a.folder, a.ppc or [38, 23], a.tag, a.jobs, a.per, a.limit) if a.act == "read" else score(a.folder)
