#!/usr/bin/env python3
"""shoot.py: the real game pictures of the item size test.

    python3 src/RimMandrake/Utils/item_size/shoot.py --game Steve2 --out <folder> [--limit N]

Needs the game up with Repaint and RM_ItemSizeTest (make_test_mod.py) loaded, and its bridge held by the caller. It makes a new
map, lays five grounds with the same kind of dressing (plants, stone chunks, a wall, a table, three people), and takes each ground by
day, under a roof by day, and at night. In each of these 15 places it takes 7 scenes with the 7 items, each item at another size in
each scene, and one scene with no item. A scene whose items did not all land gets no picture and no
manifest row, and the run exits 1. A scene is taken off screen at 38 pixels a square (the default zoom in his window), at 23 (his
far zoom there; the default zoom on a 1080p screen) and at 14 (the far zoom on a 1080p screen). manifest.json holds the truth.
"""
import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent.parent / "SouthDrawsFront"), str(HERE.parent.parent / "Repaint")]
from make_test_mod import FEET, ITEMS, def_name  # noqa: E402

GROUNDS = {"rough stone": "Granite_Rough", "flagstone": "FlagstoneGranite", "sand": "Sand", "dark soil": "SoilRich", "tiled floor": "PavedTile"}
PLANT = {"dark soil": "Plant_Grass"}   # what grows there; on the others nothing does
LIGHTS = ("day", "shade", "dark")
VIEW = (42, 28)                       # squares of the far view
NEAR = (8, 5, 26, 17)                 # the near view inside it: x, z, w, h
SHOTS = {38: NEAR, 23: (0, 0) + VIEW, 14: (0, 0) + VIEW}
GAP = 4                               # no two items nearer than this many squares
PLACES = {g: (6 + 48 * (i % 3), 6 + 34 * (i // 3)) for i, g in enumerate(GROUNDS)}


def dressing(rng, ground):
    """-> (walls, tables, chunks, plants, people) as cells of the view; the middle stays open for items."""
    cells = [(x, z) for x in range(1, VIEW[0] - 1) for z in range(1, VIEW[1] - 1)]
    rng.shuffle(cells)
    wall = [(12 + i, 20) for i in range(7)]
    table = [(28, 9)]
    used = set(wall) | {(x, z) for x in range(26, 32) for z in range(7, 12)}
    free = [c for c in cells if c not in used]
    chunks, plants, people = free[:11], free[11:41], [c for c in free[41:] if 9 < c[0] < 33 and 6 < c[1] < 21][:3]
    return wall, table, chunks, plants if ground in PLANT else [], people


def places_for(rng, blocked, n):
    """n cells inside the near view, each GAP or more from the others and one or more from the dressing."""
    x0, z0, w, h = NEAR
    for _ in range(500):
        got = []
        cells = [(x, z) for x in range(x0 + 1, x0 + w - 1) for z in range(z0 + 1, z0 + h - 1)
                 if not any(abs(x - a) <= 1 and abs(z - b) <= 1 for a, b in blocked)]
        rng.shuffle(cells)
        for c in cells:
            if all(max(abs(c[0] - a), abs(c[1] - b)) >= GAP for a, b in got):
                got.append(c)
                if len(got) == n:
                    return got
    raise RuntimeError("no room for %d items" % n)


def plan(seed=20270101):
    """Every scene: each item meets each size once in each place (a Latin square), and one scene of eight has no item."""
    rng = random.Random(seed)
    out = {}
    for ground in GROUNDS:
        wall, table, chunks, plants, people = d = dressing(rng, ground)
        blocked = set(wall) | set(chunks) | set(plants) | set(people) | {(x, z) for x in range(26, 32) for z in range(7, 12)}
        scenes = []
        for light in LIGHTS:
            shift = rng.sample(range(7), 7)
            for s in range(7):
                spots = places_for(rng, blocked, 7)
                scenes.append({"light": light, "n": s, "items": [
                    {"item": it, "feet": FEET[(i + shift[s]) % 7], "at": spots[i]} for i, it in enumerate(ITEMS)]})
            scenes.append({"light": light, "n": 7, "items": []})
        out[ground] = {"dress": d, "scenes": scenes}
    return out


def page_plan(seed=7):
    """Five scenes for the owner's page, one on each ground: the dark, boring items (knife, pistol, hammer) at six sizes, each size once in
    a scene, and a crystal, a grub and a plate at their small true size. No scene of plan() comes back."""
    rng = random.Random(seed)
    out = {}
    for k, (ground, light) in enumerate(zip(GROUNDS, ("day", "shade", "day", "dark", "day"))):
        d = dressing(rng, ground)
        blocked = set().union(*map(set, d)) | {(x, z) for x in range(26, 32) for z in range(7, 12)}
        boring = [("Knife", "Pistol", "Hammer")[(n + k + n // 3) % 3] for n in range(6)]
        what = list(zip(boring, (0.75, 1.0, 1.25, 1.5, 2.0, 3.0))) + [("Glow", 0.5), ("Grub", 0.5), ("Plate", 1.0)]
        spots = places_for(rng, blocked, len(what))
        out[ground] = {"dress": d, "scenes": [{"light": light, "n": 0, "items": [{"item": i, "feet": f, "at": c} for (i, f), c in zip(what, spots)]}]}
    return out


def take_away(g, ox, oz, items):
    """The items of one scene off the map, before the next scene."""
    g.call("jawa/destroy_batch", rects=";".join("%d,%d,1,1" % (ox + i["at"][0], oz + i["at"][1]) for i in items), categories="Item")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--page", action="store_true", help="the five scenes of the owner's page, at 38 pixels a square")
    ap.add_argument("--limit", type=int, default=0, help="only this many scenes of each light, for a trial")
    a = ap.parse_args()
    from repaint_live import brief, new_map, win
    from stage_draw_order_live import Game
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    g = Game(a.game)
    say = lambda s: print(s, flush=True)  # noqa: E731
    if not new_map(g, "1,1,155,80", say):
        return 2
    noon = g.call("jawa/time_clock")["ticksGame"]
    todo = page_plan() if a.page else plan()
    shots = {38: (0, 0) + VIEW} if a.page else SHOTS
    rows, faults = [], 0
    for ground, (ox, oz) in PLACES.items():
        wall, table, chunks, plants, people = todo[ground]["dress"]
        say("%s: %s" % (ground, brief(g.call("jawa/set_terrain_batch", ops="%s:%d,%d,%d,%d" % (GROUNDS[ground], ox - 3, oz - 3, VIEW[0] + 5, VIEW[1] + 5), clearOverlays=True, _timeout=280))))
        say("  wall %s" % brief(g.call("jawa/build_batch", ops=";".join("Wall:%d,%d" % (ox + x, oz + z) for x, z in wall), stuff="BlocksGranite", readBack=0)))
        say("  table %s" % brief(g.call("jawa/build_batch", ops=";".join("Table2x2c:%d,%d" % (ox + x, oz + z) for x, z in table), stuff="WoodLog", readBack=0)))
        say("  chunks %s" % brief(g.call("jawa/spawn_batch", ops=";".join("ChunkGranite:%d,%d" % (ox + x, oz + z) for x, z in chunks))))
        if plants:
            say("  plants %s" % brief(g.call("jawa/set_plants", ops=";".join("%s:%d,%d" % (PLANT[ground], ox + x, oz + z) for x, z in plants), growth=1.0, clearFirst=False)))
        for x, z in people:
            r = g.call("jawa/spawn_pawn", kindDef="Colonist", x=ox + x, z=oz + z, faction="player")
            if not r.get("success"):
                say("  person: %s" % json.dumps(r)[:200])
    g.call("jawa/map_commit", _timeout=280)
    for light in LIGHTS:
        g.call("jawa/time_set_ticks", ticks=noon + (30000 if light == "dark" else 0), timeException=True)
        for ground, (ox, oz) in PLACES.items():
            g.call("jawa/set_roof_batch", ops="%s:%d,%d,%d,%d" % ("RoofConstructed" if light == "shade" else "None", ox - 3, oz - 3, VIEW[0] + 5, VIEW[1] + 5))
        say("%s: sky %s" % (light, json.dumps(g.call("jawa/fixed_sun", action="status").get("maps"))[:200]))
        for ground, (ox, oz) in PLACES.items():
            for s in [s for s in todo[ground]["scenes"] if s["light"] == light][-a.limit or None:]:
                if s["items"]:
                    r = g.call("jawa/spawn_batch", ops=";".join("%s:%d,%d" % (def_name(i["item"], i["feet"]), ox + i["at"][0], oz + i["at"][1]) for i in s["items"]))
                    if r.get("spawned", r.get("placed")) not in (len(s["items"]), None) or not r.get("success"):
                        say("  SPAWN FAULT, scene left out %s" % json.dumps(r)[:400])
                        faults += 1
                        take_away(g, ox, oz, s["items"])
                        continue
                for ppc, (x, z, w, h) in shots.items():
                    name = "%s_%s_%d_%d.png" % (ground.replace(" ", ""), light, s["n"], ppc)
                    r = g.call("jawa/artboard_capture", x=ox + x, z=oz + z, w=w, h=h, ppc=ppc, frames=3, path=win(out) + "\\" + name, _timeout=120)
                    if not (out / name).is_file():
                        say("  NO PICTURE %s %s" % (name, json.dumps(r)[:200]))
                        continue
                    rows.append({"file": name, "ground": ground, "light": light, "n": s["n"], "ppc": ppc, "glow": r.get("skyGlow"), "size": [w * ppc, h * ppc],
                                 "items": [{"item": i["item"], "feet": i["feet"], "px": i["feet"] * 1.15 / 1.75 * .3048 * ppc,
                                            "u": (i["at"][0] - x + .5) * ppc, "v": (z + h - i["at"][1] - .5) * ppc} for i in s["items"]]})
                if s["items"]:
                    take_away(g, ox, oz, s["items"])
        (out / "manifest.json").write_text(json.dumps(rows, indent=1))
        say("%s done: %d pictures" % (light, len(rows)))
    say("first exception: %s" % json.dumps(g.call("jawa/first_exception", action="read"))[:600])
    if faults:
        say("%d scene(s) left out: their items did not all land" % faults)
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
