#!/usr/bin/env python3
"""stage_draw_order_live.py -- put each pair of kinds on a throwaway map, both ways round, prove their order, take pictures.

    python3 src/RimMandrake/SouthDrawsFront/stage_draw_order_live.py --game Steve3 --out <folder> [--scenes pairs,room,...]
    ... --no-map        use the map that is open      ... --no-pictures   a headless game: the heights alone
    ... --clear-only    clear the field and stop      ... --cost          fill the map, and give what the order costs a frame

Needs that game up at its main menu or on a throwaway map, and its bridge lock held by the caller (game_lock.py). It starts a
debug colony, clears a field, puts each scene in its own rect, judges it (prove_draw_order_live.py) with the camera on it, and
saves a picture with the setting on and one with it off (vanilla). The scenes:
  pairs    a table of every kind against every kind: the row's kind stands one cell SOUTH of the column's kind, so each pair of
           kinds stands both ways round. Kinds: person, one lying, a dead one, a small and a large animal, a large and a small
           plant, a building, a turret (moving parts), a door, an item, a chunk, fire
  room     a furnished room, where vanilla's order inside one place must stay: who lies in a bed, a meal on a table, guns on a
           shelf, a lamp on a wall, a person on a chair, doors, a workbench, a flower in a pot
  walk     a person every half cell on the way past a tree and a wall (they walk while the game runs)
  canopy   (by name only, with --no-map) people, animals and things among the plants of a grown forest map that has a dark of its own
  watchers the owner's own pair (2026-12-31), when the Watchers and Long Shade are loaded: each burrower north of a shadespire
Exit 0 every scene holds, 1 one does not, 2 UNMEASURED. The map is not saved.
"""
import argparse
import glob
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
sys.path[:0] = [HERE, UTILS]
import prove_draw_order_live as P  # noqa: E402

RULE = P.RULE
SETTINGS = "RimMandrake.SouthDrawsFront.SouthDrawsFrontSettings"


# One client for the whole run: a client for each call costs seconds of start on a busy machine.
CLIENT = """
import sys, json
import rimbridge_client as c
h, p, t = c.resolve_endpoint(None, None, None, None)
rb = c.RimBridge(h, p, t, timeout=300)
rb.connect()
print("\\x01up", flush=True)
for line in sys.stdin:
    q = json.loads(line)
    try: o = rb.call(q["tool"], q["args"])
    except Exception as e: o = {"success": False, "error": "%s: %s" % (type(e).__name__, e)}
    print("\\x01" + json.dumps(o), flush=True)
"""


class Game:
    """One game's bridge, through the bridge client with its guards."""

    def __init__(self, name):
        self.name, self.p = name, None

    def _open(self):
        # WSL on Guardian drops some starts of a Windows program (`accept4 failed 110`): nothing ran, and another socket often works.
        doors = sorted(d for d in glob.glob("/run/WSL/*_interop") if not d.endswith("/1_interop"))
        said = ""
        self.err = tempfile.TemporaryFile("w+", errors="replace")       # of its own: a note of the client in the middle of a long reply breaks the reply
        for _try in range(10):
            if _try and doors:
                os.environ["WSL_INTEROP"] = doors[_try % len(doors)]
            self.p = subprocess.Popen(["bash", "-c", 'eval "$(python3 "$1/game_instance.py" env "$2")"; cd "$1"; exec python.exe -u -c "$3"', "_", UTILS, self.name, CLIENT],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err, text=True, errors="replace")
            for line in self.p.stdout:
                if line.startswith("\x01up"):
                    return
                said = line
            self.err.seek(0)
            said += self.err.read()
            time.sleep(3)          # wait-for: a client that did not start, before the next of ten tries
        raise RuntimeError("no bridge client for %s: %s" % (self.name, said[-300:]))

    def call(self, tool, **args):
        if self.p is None or self.p.poll() is not None:
            self._open()
        args.pop("_timeout", None)      # the caller's own word for a long call: the client waits 300 s for each, and the bridge refuses a parameter it does not know
        self.p.stdin.write(json.dumps({"tool": tool, "args": args}) + "\n")
        self.p.stdin.flush()
        for line in self.p.stdout:
            if line.startswith("\x01"):
                d = json.loads(line[1:])
                if isinstance(d.get("content"), list):
                    d = json.loads(d["content"][0]["text"])
                inner = d.get("result")
                return inner if isinstance(inner, dict) else d
        raise RuntimeError("%s: the bridge client ended with no answer" % tool)

    def static(self, method):
        return self.call("jawa/static_call", type=RULE, method=method, args="").get("result")

    def setting(self, on):
        r = self.call("jawa/mod_settings_field", action="set", typeName=SETTINGS, field="southDrawsFront", value=str(on).lower())
        self.static("Reprint")
        return r


# kind of the probe: (how it is put there, the def). Things as wide as a cell or wider, so that pictures of two rows meet.
KINDS = {
    "person": ("pawn", "Colonist", ""), "personLying": ("pawn", "Colonist", "downed"), "corpse": ("pawn", "Colonist", "kill"),
    "smallAnimal": ("pawn", "Cat", ""), "bigAnimal": ("pawn", "Elephant", ""),
    "bigPlant": ("plant", "Plant_TreeOak", ""), "smallPlant": ("plant", "Plant_TallGrass", ""),
    "building": ("build", "Wall", ""), "movingBuilding": ("build", "Turret_MiniTurret", ""), "door": ("build", "Door", ""),
    "item": ("item", "Gun_ChargeLance", ""), "chunk": ("item", "ChunkGranite", ""), "fire": ("fire", "Fire", ""),
}
STEP_X, STEP_Z = 5, 6
# the animal and the ring of earth round its hole (a thing of its own)
BURROWERS = (("RM_Ennuk", "RM_WatcherSign_Dimple"), ("RM_Tivvet", "RM_WatcherSign_StonePock"), ("RM_Piinnok", "RM_WatcherSign_SandDimple"),
             ("RM_Unblinking", "RM_WatcherSign_RedHole"), ("RM_Kuvvel", "RM_WatcherSign_IcePock"), ("RM_Ulvoss", "RM_WatcherSign_CrustHole"),
             ("RM_Mollugh", "RM_WatcherSign_MatHole"), ("RM_Watcher", "RM_WatcherSign_SeamGlint"))


def ids(reply):
    return re.findall(r'"(?:id|thingId|pawnId|ThingID)": "?([A-Za-z_]*\d+)"?', json.dumps(reply))


class Stage:
    def __init__(self, g, x0, z0):
        self.g, self.x0, self.z0, self.code, self.said, self.judged = g, x0, z0, 0, [], 0

    def note(self, r, what, ok=None):
        if not (r.get("success", True) if ok is None else ok):
            print("   %s: %s" % (what, json.dumps(r)[:700]))

    def put(self, wanted):
        """wanted: [(how, def, then, x, z)]; one call for each kind of tool."""
        g = self.g
        for how, tool in (("plant", "jawa/set_plants"), ("build", "jawa/build_batch"), ("item", "jawa/spawn_batch")):
            of = [w for w in wanted if w[0] == how]
            for stuff in sorted({w[2] for w in of}):
                every = ["%s:%d,%d%s" % (d, x, z, ",%s" % rot[0] if rot else "") for _, d, s, x, z, *rot in of if s == stuff]
                extra = {"growth": 1.0, "clearFirst": False} if how == "plant" else {"faction": "player"} if how == "build" else {}
                if how == "build":
                    extra.update(wipeExisting=False, stuff=stuff or "")
                for i in range(0, len(every), 200):
                    self.note(g.call(tool, ops=";".join(every[i:i + 200]), **{k: v for k, v in extra.items() if v != ""}), "%s %s" % (how, stuff))
        for _, d, then, x, z in [w for w in wanted if w[0] == "pawn"]:
            r = g.call("jawa/spawn_pawn", kindDef=d, x=x, z=z, faction="player" if d == "Colonist" else "none")
            got = ids(r)
            self.note(r, "spawn " + d, bool(got))
            if then and got:
                self.note(g.call("jawa/pawn_force_incapacitate", pawn=got[0], action=then), then)
        for _, d, _, x, z in [w for w in wanted if w[0] == "fire"]:
            # vanilla starts a fire only where something burns; the thing itself may stand anywhere
            r = g.call("jawa/spawn_batch", ops="Fire:%d,%d" % (x, z))
            self.note(r, "fire")

    def look(self, name, x, z, w, h, out, need=(), pictures=True, ppc=64):
        g = self.g
        g.call("rimworld/jump_camera_to_cell", x=x + w // 2, z=z + h // 2)
        g.call("rimworld/set_camera_zoom", rootSize=max(w * 0.4, h * 0.62, 12))
        time.sleep(1)           # wait-for: the frames that bring the new view
        code, lines = P.judge(P.read(g.static), need)
        self.judged += 1
        print("%s: %s\n   %s" % (name, ["HOLDS", "FAILS", "UNMEASURED"][code], "\n   ".join(lines)))
        self.code = 1 if 1 in (self.code, code) else max(self.code, code)
        if not pictures:
            return
        win = subprocess.run(["wslpath", "-w", out], capture_output=True, text=True).stdout.strip()
        for label, on in (("on", True), ("vanilla", False)):
            self.note(g.setting(on), "setting")
            time.sleep(1.5)     # wait-for: the frames that print the map mesh again after the switch
            path = os.path.join(out, "%s_%s.png" % (name, label))
            r = g.call("jawa/artboard_capture", x=x, z=z, w=w, h=h, ppc=ppc, frames=8, path=win + "\\" + os.path.basename(path))
            print("   %s: %s" % (label, path if os.path.isfile(path) else "NO FILE " + json.dumps(r)[:300]))
        g.setting(True)


def pairs(s, out, pictures):
    kinds = list(KINDS)
    w, h = len(kinds) * STEP_X + 2, len(kinds) * STEP_Z + 2
    wanted = []
    for i, south in enumerate(kinds):
        for j, north in enumerate(kinds):
            for k, dz in ((south, 0), (north, 1)):
                how, d, then = KINDS[k]
                wanted.append((how, d, then or ("Steel" if d in ("Door", "Wall") else ""), s.x0 + 2 + j * STEP_X, s.z0 + 2 + i * STEP_Z + dz))
    s.put(wanted)
    # Every pair whose pictures can meet; the others stand side by side without touching (a door and a lamp are one cell high).
    s.look("pairs", s.x0, s.z0, w, h, out, need=("bigPlant>person", "bigPlant>smallAnimal", "bigPlant>corpse", "bigPlant>item", "bigPlant>building",
           "person>bigPlant", "item>person", "person>item", "building>person", "person>building", "corpse>person", "person>corpse"), pictures=pictures, ppc=32)
    print("   the table: rows from the bottom, columns from the left: " + ", ".join(kinds))


def room(s, out, pictures):
    x, z = s.x0 + 72, s.z0 + 2
    walls = [("build", "Wall", "BlocksGranite", x + i, zz) for i in range(14) for zz in (z, z + 11) if not (i in (4, 9))] \
        + [("build", "Wall", "BlocksGranite", xx, z + i) for i in range(1, 11) for xx in (x, x + 13) if i != 5]
    s.put(walls + [("build", "Door", "Steel", x + 4, z), ("build", "Door", "Steel", x + 9, z + 11), ("build", "Door", "Steel", x, z + 5, 1),
                   ("build", "Door", "Steel", x + 13, z + 5, 1),
                   ("build", "Bed", "WoodLog", x + 2, z + 8, 2), ("build", "Bed", "WoodLog", x + 4, z + 8, 0), ("build", "Bed", "WoodLog", x + 6, z + 9, 1),
                   ("build", "Table2x2c", "WoodLog", x + 6, z + 4), ("build", "DiningChair", "WoodLog", x + 6, z + 3, 0),
                   ("build", "DiningChair", "WoodLog", x + 7, z + 6, 2), ("build", "DiningChair", "WoodLog", x + 8, z + 4, 3),
                   ("build", "Shelf", "WoodLog", x + 11, z + 9, 0), ("build", "Shelf", "WoodLog", x + 11, z + 2, 2),
                   ("build", "TableMachining", "Steel", x + 10, z + 6, 0), ("build", "Battery", "", x + 1, z + 1, 0),
                   ("build", "PlantPot", "WoodLog", x + 3, z + 4), ("build", "WallLamp", "", x + 6, z + 10, 0), ("build", "StandingLamp", "", x + 2, z + 6)])
    s.put([("item", "MealSimple", "", x + 6, z + 5), ("item", "MealFine", "", x + 7, z + 4), ("item", "Gun_AssaultRifle", "", x + 10, z + 9),
           ("item", "Gun_BoltActionRifle", "", x + 11, z + 9), ("item", "Gun_Revolver", "", x + 11, z + 2), ("item", "Steel", "", x + 9, z + 2),
           ("item", "Apparel_Parka", "", x + 8, z + 2), ("plant", "Plant_Rose", "", x + 3, z + 4),
           ("pawn", "Colonist", "", x + 7, z + 6), ("pawn", "Colonist", "", x + 6, z + 3), ("pawn", "Colonist", "", x + 10, z + 5),
           ("pawn", "Colonist", "", x + 2, z + 5), ("pawn", "Colonist", "downed", x + 4, z + 3), ("pawn", "Colonist", "", x + 4, z + 1),
           ("pawn", "Colonist", "", x + 12, z + 10)])
    s.look("room", x - 2, z - 2, 18, 16, out, pictures=pictures)


def walk(s, out, pictures):
    x, z = s.x0 + 72, s.z0 + 24
    s.put([("build", "Wall", "BlocksGranite", x + 6, z + i) for i in range(3, 9)] + [("plant", "Plant_TreeOak", "", x + 2, z + 4), ("plant", "Plant_TreeOak", "", x + 10, z + 5)]
          + [("pawn", "Colonist", "", x + 1 + 2 * i, z + 9) for i in range(6)] + [("pawn", "Elephant", "", x + 12, z + 7)])
    s.g.call("jawa/safe_advance", ticks=45)     # wandering people are between two cells
    s.look("walk", x - 1, z, 16, 13, out, pictures=pictures)


def watchers(s, out, pictures):
    x, z = s.x0 + 72, s.z0 + 40
    there = s.g.call("jawa/get_defs", defs="ThingDef/RM_Shadespire;ThingDef/RM_Watcher", fields="altitudeLayer")
    if json.dumps(there).count('"altitudeLayer"') < 2:
        print("watchers: not loaded, left out: " + json.dumps(there)[:300])
        return
    s.g.call("jawa/set_terrain_batch", ops="Sand:%d,%d,44,14" % (x - 2, z - 1))
    want = []
    for i, (b, sign) in enumerate(BURROWERS):
        at = (x + 1 + 5 * i, z + 3 + i % 2)
        want += [("plant", "RM_Shadespire", "", x + 1 + 5 * i, z + 1), ("pawn", b, "", *at), ("item", sign, "", *at)]
    # who is looked at opens its eyes: a person beside every second one, held where they stand
    want += [("pawn", "Colonist", "", x + 3 + 5 * i, z + 4) for i in range(0, 8, 2)]
    s.put(want)
    s.g.call("jawa/safe_advance", ticks=240)
    s.put([w for w in want if w[1].startswith("RM_WatcherSign")])     # one with nobody at home is gone by now
    s.look("watchers", x - 2, z - 1, 42, 13, out, pictures=pictures, ppc=48)


def cost(s, x0=60, x1=190):
    """A full map (170 pawns, 2400 items, 1500 walls, 200 turrets on 130 x 130 cells), all of it in view: the time that drawing takes,
    in turn with the order on and off (ProbeCost)."""
    rng, g = random.Random(5), s.g
    for kind, n in (("Colonist", 8), ("Elephant", 5), ("Cat", 8), ("Muffalo", 5), ("Hare", 8)):
        for _ in range(n):
            g.call("jawa/spawn_pawn", kindDef=kind, x=rng.randrange(x0, x1), z=rng.randrange(x0, x1), count=5, faction="player" if kind == "Colonist" else "none")
    cells = [(x, z) for x in range(x0, x1) for z in range(x0, x1)]
    rng.shuffle(cells)
    s.put([("item", ("ChunkGranite", "Gun_AssaultRifle", "Steel", "MealSimple")[i % 4], "", *c) for i, c in enumerate(cells[:2400])]
          + [("build", "Wall", "BlocksGranite", *c) for c in cells[2400:3900]] + [("build", "Turret_MiniTurret", "Steel", *c) for c in cells[3900:4100]])
    g.call("rimworld/jump_camera_to_cell", x=(x0 + x1) // 2, z=(x0 + x1) // 2)
    for size in (60, 24):
        g.call("rimworld/set_camera_zoom", rootSize=size)
        time.sleep(3)           # wait-for: the frames that bring the new view
        for _ in range(3):
            print("cost, camera size %d: %s" % (size, g.static("ProbeCost")))


def canopy(s, out, pictures):
    """On a grown map of a forest with a dark of its own (Greentide): under the dark, where people lie in the second band."""
    x, z = s.x0, s.z0
    want = []
    for i, south in enumerate((("plant", "Plant_TreeOak", ""), ("build", "Wall", "BlocksGranite"), ("build", "Turret_MiniTurret", "Steel"), ("item", "ChunkGranite", ""),
                               ("pawn", "Colonist", ""), ("pawn", "Elephant", ""))):
        for j, north in enumerate((("pawn", "Colonist", ""), ("pawn", "Elephant", ""), ("pawn", "Cat", ""), ("pawn", "Colonist", "kill"), ("item", "ChunkGranite", ""))):
            want += [(*south, x + 1 + 4 * j, z + 1 + 4 * i), (*north, x + 1 + 4 * j, z + 2 + 4 * i)]
    s.g.call("jawa/set_fog", action="unfogAll")
    s.put(want)
    s.look("canopy", x - 2, z - 2, 24, 28, out, pictures=pictures, ppc=48)


SCENES = {"pairs": pairs, "room": room, "walk": walk, "watchers": watchers}
ON_A_GROWN_MAP = {"canopy": canopy}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--game", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--scenes", default=",".join(SCENES))
    ap.add_argument("--no-map", action="store_true", help="use the map that is open")
    ap.add_argument("--no-pictures", action="store_true")
    ap.add_argument("--clear-only", action="store_true")
    ap.add_argument("--cost", action="store_true")
    ap.add_argument("--at", default="25,25", help="the field's south-west cell")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    g = Game(a.game)
    if not a.no_map:
        print("map:", json.dumps(g.call("rimworld/start_debug_game_ready"))[:200])
    info = {}
    for _ in range(60):          # start_debug_game_ready may answer before the map is drivable
        info = g.call("jawa/map_info")
        if info.get("success"):
            break
        time.sleep(5)            # wait-for: the next look at whether the debug map is there
    else:
        print("UNMEASURED no map: " + json.dumps(info)[:300])
        return 2
    g.call("rimworld/pause_game", pause=True)
    x0, z0 = (int(v) for v in a.at.split(","))
    if a.scenes in ON_A_GROWN_MAP:
        s = Stage(g, x0, z0)
        ON_A_GROWN_MAP[a.scenes](s, out, not a.no_pictures)
        return s.code
    # One field for all scenes, wide enough that no wild plant of the map stands in a scene's view.
    field = "%d,%d,126,96" % (x0 - 8, z0 - 8)
    g.call("jawa/destroy_batch", rects=field, categories="All")
    g.call("jawa/set_terrain_batch", ops="SoilRich:" + field)
    if a.clear_only:
        return 0
    s = Stage(g, x0, z0)
    if a.cost:
        cost(s)
        return 0
    for name in a.scenes.split(","):
        SCENES[name](s, out, not a.no_pictures)
    if not s.judged:
        print("UNMEASURED no scene was judged")
        return 2
    return s.code


if __name__ == "__main__":
    sys.exit(main())
