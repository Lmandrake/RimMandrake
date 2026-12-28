#!/usr/bin/env python3
"""lore_take.py: `./lore take world <folder>` and `./lore take game` write what stands only on this machine into git.

The world export (a folder with ASHKARR_WORLDMAP_*.csv, made from a save) gives design/truestore/names/planet.jsonl: each region,
settlement and named landmark. The newest def dump of the game gives design/truestore/names/game.jsonl: each thing of ours that has a
description. The first line of each file names what it was made from. The writer then lands them with ./publish.
Page: design/specs/2026-12-28-lore-database/boundary.md.
"""
import csv
import json
import os
import re
import sqlite3

import lore_index as LI
from lore_meaning import CouldNotLook

OURS = "mandrake%"
NO_THING = re.compile(r"^(Corpse_|Blueprint_|Frame_|Minified)")


def _write(rm, name, rows, made_from):
    path = os.path.join(rm, LI.NAMES, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(json.dumps(made_from, ensure_ascii=False) + "\n")
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(path + ".tmp", path)
    print("%d rows -> %s" % (len(rows), path))


def dump():
    from game_paths import DUMP_ROOT
    path = os.path.join(DUMP_ROOT, "defs.sqlite")
    if not os.path.isfile(path):
        raise CouldNotLook("the def dump has no %s" % path)
    return sqlite3.connect("file:%s?mode=ro&immutable=1" % path.replace(" ", "%20"), uri=True)


def _table(folder, name):
    path = os.path.join(folder, "ASHKARR_WORLDMAP_%s.csv" % name)
    if not os.path.isfile(path):
        raise CouldNotLook("the world export has no %s" % path)
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def take_world(folder, rm):
    labels = {d: label for d, label in dump().execute("SELECT def_name, label FROM defs WHERE def_type IN ('BiomeDef','LandmarkDef') AND label IS NOT NULL")}
    tiles = {t["tile"]: t for t in _table(folder, "tiles")}

    def spoken(d):
        return re.sub(r"^the ", "", labels.get(d) or "") or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"^[A-Z]+_", "", d)).lower()

    def at(tile):
        t = tiles.get(tile) or {}
        return "at tile %s, in the %s%s, %s C" % (tile, spoken(t.get("biome", "?")), ", region %s" % t["region"] if t.get("region") else "", t.get("temp_c", "?"))

    rows = []
    for f in _table(folder, "features"):
        mine = [t for t in tiles.values() if t["region"] == f["name"]]
        kinds = {}
        for t in mine:
            kinds[spoken(t["biome"])] = kinds.get(spoken(t["biome"]), 0) + 1
        most = sorted(kinds, key=lambda k: -kinds[k])[:3]
        rows.append({"name": f["name"], "kind": "region", "text": "A region of the planet with %s tiles%s." % (f["tiles"], ", mostly " + ", ".join(most) if most else "")})
    for s in _table(folder, "settlements"):
        rows.append({"name": s["name"], "kind": "settlement", "tile": s["tile"], "text": "A settlement of the %s, %s.%s" % (
            s["faction"], at(s["tile"]), " Why there: %s." % s["why"].rstrip(".") if s.get("why") else "")})
    for m in _table(folder, "landmarks"):
        if m.get("name"):
            rows.append({"name": m["name"], "kind": "landmark", "tile": m["tile"], "text": "A landmark (%s), %s.%s" % (
                spoken(m["landmark"]), at(m["tile"]), " Why there: %s." % m["why"].rstrip(".") if m.get("why") else "")})
    info = os.path.join(folder, "world_info.json")
    _write(rm, "planet.jsonl", rows, {"made_from": os.path.abspath(folder), "at": LI._now(), "world_info": os.path.isfile(info)})


def take_game(rm):
    import game_defs
    db, rows, seen = dump(), [], set()
    when = dict(db.execute("SELECT key, value FROM provenance")).get("captured_utc")
    for d, kind, label, mod, text in db.execute(
            "SELECT def_name, def_type, label, mod_name, json_extract(json, '$.fields.description') FROM defs WHERE package_id LIKE ? ORDER BY def_type, def_name", (OURS,)):
        text = " ".join(str(text or "").split())
        if not label or len(text) < 20 or NO_THING.match(d) or (label, text) in seen or game_defs.in_game(kind, d, reuse_source=True).verdict == "CUT":
            continue
        seen.add((label, text))
        rows.append({"def": d, "type": kind, "label": label, "mod": re.sub(r"^RimMandrake:\s*", "", mod or ""), "text": text})
    _write(rm, "game.jsonl", rows, {"made_from": "def dump of %s" % when, "at": LI._now()})


def main(args, rm):
    if args[0] == "world" and len(args) == 2:
        take_world(args[1], rm)
    elif args[0] == "game" and len(args) == 1:
        take_game(rm)
    else:
        raise CouldNotLook("say: ./lore take world <folder>, or ./lore take game")
    return 0
