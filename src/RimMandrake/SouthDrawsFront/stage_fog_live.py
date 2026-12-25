#!/usr/bin/env python3
"""stage_fog_live.py -- stage large plants beside unexplored rock on a throwaway map and take each picture with the fog setting off
(what the game does) and on.

    python3 src/RimMandrake/SouthDrawsFront/stage_fog_live.py --game Steve1 --out <folder> [--only south,cave] [--no-map]

Needs that game up with Baroque Biomes and South Draws Front, and its bridge lock held by the caller (game_lock.py). Every scene is
a block of rock under a thick roof, its outer row explored and the rest not, with trees of the Greentide beside it:
  south, north, west, east   the tree stands on that side of the rock
  hidden                     one tree stands in the fog, its crown over open ground, beside one that is explored
  cave                       an unexplored cave (floor, steel, ore) beside a grove
  lift                       the same as south, then the fog opens: the picture of the first frame after it
  night, snow, wind          south again, at night with a lamp, under snow, and in a gale
  roof                       south again, a built roof over the west half of the ground before the rock
  animal                     a large animal behind the crown, for the copy over it
It reads the pictures itself: off against on, over fogged cells (the crown must appear) and over fogged cells that no large plant's
picture reaches (nothing may change). Exit 0 every scene holds, 1 one does not, 2 UNMEASURED. The map is not saved.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "Utils")]
import stage_draw_order_live as D  # noqa: E402

SETTINGS = "RimMandrake.SouthDrawsFront.SouthDrawsFrontSettings"
CROWNS = "RimMandrake.SouthDrawsFront.CrownsOverFog"
ROCK, W, H = "Granite", 19, 13          # a view at the zoom of the walk picture (52 pixels a cell) in a 1024 x 728 window
# name: (rock x, z, w, h; explored rows on that block's border), [(plant, x, z)], cells from the scene's corner
SCENES = {
    "south": ((2, 5, 20, 12), [("RM_Veluthar", 6, 2), ("RM_Kaddrath", 13, 1), ("RM_Zhorrel", 18, 2)]),
    "north": ((2, -6, 20, 10), [("RM_Veluthar", 6, 5), ("RM_Zhorrel", 13, 5), ("RM_Mourvel", 18, 6)]),
    "west": ((12, -4, 16, 24), [("RM_Veluthar", 9, 1), ("RM_Kaddrath", 8, 5)]),
    "east": ((-4, -4, 15, 24), [("RM_Veluthar", 13, 1), ("RM_Kaddrath", 14, 5)]),
    "hidden": ((8, -4, 20, 24), [("RM_Veluthar", 11, 2), ("RM_Zhorrel", 6, 1)]),
    "cave": ((6, 4, 16, 12), [("RM_Veluthar", 5, 1), ("RM_Zhorrel", 11, 1), ("RM_Kaddrath", 17, 1), ("RM_Mourvel", 3, 5)]),
}
WIDE = {"RM_Veluthar": 11.5, "RM_Kaddrath": 11, "RM_Mourvel": 10.5, "RM_Zhorrel": 7.5}    # cells across when full grown
SCENES["lift"] = SCENES["night"] = SCENES["snow"] = SCENES["wind"] = SCENES["roof"] = SCENES["south"]
SCENES["animal"] = ((2, 9, 20, 8), [("RM_Veluthar", 6, 2), ("RM_Kaddrath", 14, 2)])


class Game(D.Game):
    def switch(self, on):        # main() puts it back on every way out
        self.call("jawa/mod_settings_field", action="set", typeName=SETTINGS, field="crownsOverFog", value=str(on).lower())   # restore-check: ok main() of this file and of save_fog_live.py put it back in a finally
        self.call("jawa/static_call", type=D.RULE, method="Reprint", args="")

    def report(self, method="Report"):
        return str(self.call("jawa/static_call", type=CROWNS, method=method, args="").get("result")).strip().strip('"')

    def shot(self, out, name, ox, oz, target="frame", w=W, h=H, ppc=52):
        path = os.path.join(out, name + ".png")
        if os.path.exists(path):
            os.remove(path)
        win = subprocess.run(["wslpath", "-w", out], capture_output=True, text=True).stdout.strip()
        r = self.call("jawa/artboard_capture", x=ox, z=oz, w=w, h=h, ppc=ppc, frames=8, path=win + "\\" + name + ".png", target=target)
        if not os.path.isfile(path):
            print("   NO FILE %s: %s" % (name, json.dumps(r)[:400]))
            return None
        return path


def compare(off, on, fogged, reached):
    """-> (share of the fogged pixels within reach of a crown that changed, share of the other fogged pixels that changed)."""
    from PIL import Image, ImageChops
    a, b = Image.open(off).convert("RGB"), Image.open(on).convert("RGB")
    diff = ImageChops.difference(a, b).convert("L").load()
    px, tall = a.size[0] / W, a.size[1]
    counts = {True: [0, 0], False: [0, 0]}
    for x in range(0, a.size[0], 3):
        for y in range(0, a.size[1], 3):
            c = (int(x / px), int((tall - 1 - y) / px))
            if c in fogged:
                n = counts[c in reached]
                n[0] += 1
                n[1] += diff[x, y] > 12
    return tuple(None if n[0] == 0 else n[1] / n[0] for n in (counts[True], counts[False]))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--game", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default=",".join(SCENES))
    ap.add_argument("--no-map", action="store_true", help="use the map that is open")
    ap.add_argument("--target", default="frame", choices=("frame", "texture"))
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    g = Game(a.game)
    if not a.no_map:
        print("map:", json.dumps(g.call("rimworld/start_debug_game_ready", _timeout=280))[:200])
    for _ in range(60):
        info = g.call("jawa/map_info")
        if info.get("success"):
            break
        time.sleep(5)            # wait-for: the next look at whether the debug map is there
    else:
        print("UNMEASURED no map: " + json.dumps(info)[:300])
        return 2
    g.call("rimworld/pause_game", pause=True)
    g.call("jawa/set_fog", action="unfogAll")
    first = g.report()
    print("report:", first)
    if "available=1" not in first:
        print("UNMEASURED this game does not run the fog part (RimWorld 1.7 with this mod's shaders)")
        return 2
    g.call("jawa/time_set_ticks", ticks=15000, timeException=True, why="noon pictures")
    try:
        return scenes(g, a, out)
    finally:
        g.switch(True)           # the setting's own default, whatever a scene did


def scenes(g, a, out):
    code = 0
    ox, oz = 100, 100
    for name in a.only.split(","):
        (rx, rz, rw, rh), plants = SCENES[name]
        field = "%d,%d,64,56" % (ox - 20, oz - 20)
        g.call("jawa/set_fog", action="unfog", rect=field)
        g.call("jawa/destroy_batch", rects=field, categories="All")
        g.call("jawa/set_roof_batch", ops="None:" + field)
        g.call("jawa/set_terrain_batch", ops="SoilRich:" + field)
        g.call("jawa/set_weather_buildup", kind="snow", mode="set", rect=field, depth=0.0)
        g.call("jawa/weather_set", unlock=True)
        g.call("jawa/weather_set", weather="Clear", lockWeather=True)
        rock = "%d,%d,%d,%d" % (ox + rx, oz + rz, rw, rh)
        inner = (rx + 1, rz + 1, rw - 2, rh - 2)
        g.call("jawa/spawn_fill_area", rect=rock, thingDef=ROCK)
        g.call("jawa/set_roof_batch", ops="RoofRockThick:" + rock)
        if name in ("hidden", "cave"):
            hole = (rx + 1, rz + 4, 5, 5) if name == "hidden" else (rx + 3, rz + 2, 9, 5)
            g.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % (ox + hole[0], oz + hole[1], hole[2], hole[3]), categories="All")
            g.call("jawa/set_terrain_batch", ops="SoilRich:%d,%d,%d,%d" % (ox + hole[0], oz + hole[1], hole[2], hole[3]))
            if name == "cave":
                g.call("jawa/spawn_batch", ops="Steel:%d,%d,75;MineableSteel:%d,%d;MineableGold:%d,%d" % (ox + rx + 5, oz + rz + 4, ox + rx + 2, oz + rz + 2, ox + rx + 13, oz + rz + 3))
        stand = [(d, x, z) for d, x, z in plants]
        if name == "hidden":     # the first tree stands in the hole
            stand[0] = (stand[0][0], rx + 3, rz + 6)
        r = g.call("jawa/set_plants", ops=";".join("%s:%d,%d" % (d, ox + x, oz + z) for d, x, z in stand), growth=1.0, clearFirst=False)
        if r.get("planted") != len(stand):
            print("  plants: " + json.dumps(r)[:900])
        if name == "animal":
            print("  " + json.dumps(g.call("jawa/spawn_pawn", kindDef="Elephant", x=ox + 8, z=oz + 6, faction="none"))[:160])
        g.call("jawa/set_fog", action="refog", rect="%d,%d,%d,%d" % (ox + inner[0], oz + inner[1], inner[2], inner[3]))
        if name == "snow":
            g.call("jawa/set_weather_buildup", kind="snow", mode="set", rect=field, depth=1.0)
        if name == "roof":
            g.call("jawa/set_roof_batch", ops="RoofConstructed:%d,%d,%d,%d" % (ox + rx - 6, oz + rz - 5, 12, 5))
        if name == "night":
            g.call("jawa/spawn_batch", ops="TorchLamp:%d,%d" % (ox + 9, oz + 1))
            print("  sky: " + json.dumps(g.call("jawa/time_set_ticks", ticks=60000 * 5 + 42500, timeException=True, why="night picture"))[:160])
        if name == "wind":
            g.call("jawa/weather_set", unlock=True)
            g.call("jawa/weather_set", weather="RainyThunderstorm", lockWeather=True)
        if name in ("wind", "night", "animal"):
            g.call("jawa/safe_advance", ticks=150)
        g.call("rimworld/jump_camera_to_cell", x=ox + W // 2, z=oz + H // 2)
        g.report("Reset")
        g.switch(False)
        time.sleep(1.5)          # wait-for: the frames that print the map mesh again after the switch
        off = g.shot(out, name + "_off", ox, oz, a.target)
        g.switch(True)
        time.sleep(1.5)          # wait-for: the frames that print the map mesh again after the switch
        on = g.shot(out, name + "_on", ox, oz, a.target)
        print(name, g.report())
        fogged = {(x, z) for x in range(inner[0], inner[0] + inner[2]) for z in range(inner[1], inner[1] + inner[3])}
        explored = [p for i, p in enumerate(stand) if not (name == "hidden" and i == 0)]
        reached = {(x, z) for x, z in fogged for d, px, pz in explored if abs(x - px) <= WIDE[d] / 2 + 1 and -1 <= z - pz <= WIDE[d] + 1}
        if off is None or on is None:
            code = max(code, 2)
            continue
        crown, other = compare(off, on, fogged, reached)
        ok = (crown is None if name == "north" else crown is not None and crown > 0.1) and (other is None or other < 0.002)
        print("   %s: fog pixels that changed within a crown's reach %s, elsewhere %s" % ("HOLDS" if ok else "FAILS", crown, other))
        code = code if ok else 1
        if name == "night":
            g.call("jawa/time_set_ticks", ticks=60000 * 6 + 15000, timeException=True, why="noon pictures")
        if name == "lift":
            g.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % (ox + inner[0], oz + inner[1], inner[2], 4))
            g.shot(out, "lift_after", ox, oz, a.target)
    return code


if __name__ == "__main__":
    sys.exit(main())
