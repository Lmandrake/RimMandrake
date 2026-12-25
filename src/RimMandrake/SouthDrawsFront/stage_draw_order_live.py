#!/usr/bin/env python3
"""stage_draw_order_live.py -- stage overlapping large animals and plants on a throwaway map, prove their order, take pictures.

    python3 src/RimMandrake/SouthDrawsFront/stage_draw_order_live.py --game ArchSmall --out Transient/draw_order

Needs that game up at its main menu or on a throwaway map, and its bridge lock held by the caller (game_lock.py). It starts a
debug colony, clears a field, spawns each scene in its own rect, runs prove_draw_order_live.py's judge on each (camera on
that scene), and saves a picture with the setting on and one with it off (vanilla) of each:
  standing   three elephants in a column          trees     oaks, a poplar and an agave a cell or two apart
  behind     elephants north of oaks              lying     downed elephants, and a dead one, in a column
With --biomes also `mats` (ground mats and roses) and `prime` (our largest plant with an elephant and an oak north of it).
Exit 0 every scene holds, 1 one does not, 2 UNMEASURED. The map is not saved.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
sys.path[:0] = [HERE, UTILS]
import prove_draw_order_live as P  # noqa: E402

RULE = "RimMandrake.SouthDrawsFront.SouthDrawsFrontPatches"
SETTINGS = "RimMandrake.SouthDrawsFront.SouthDrawsFrontSettings"


class Game:
    """One game's bridge, by the client's own command line."""

    def __init__(self, name):
        self.name = name

    def call(self, tool, _timeout=90, **args):
        # WSL on Guardian drops some starts of a Windows program (`accept4 failed 110`): nothing ran, and another socket often works.
        doors = sorted(d for d in glob.glob("/run/WSL/*_interop") if not d.endswith("/1_interop"))
        for _try in range(10):
            if _try and doors:
                os.environ["WSL_INTEROP"] = doors[_try % len(doors)]
            p = subprocess.run(["bash", "-c", 'eval "$(python3 "$1/game_instance.py" env "$2")"; cd "$1"; exec python.exe rimbridge_client.py '
                                '--call "$3" --json "$4" --yes-i-know-this-is-live --timeout "$5"', "_", UTILS, self.name, tool, json.dumps(args), str(_timeout)],
                               capture_output=True, text=True, timeout=_timeout + 90)
            i = p.stdout.find("{")
            if i >= 0:
                d = json.JSONDecoder().raw_decode(p.stdout[i:])[0]
                inner = d.get("result")
                return inner if isinstance(inner, dict) else d
            time.sleep(3)          # wait-for: a bridge that answered no JSON, before the next of ten tries
        raise RuntimeError("%s: no JSON: %s %s" % (tool, p.stdout[-300:], p.stderr[-300:]))

    def setting(self, on):
        r = self.call("jawa/mod_settings_field", action="set", typeName=SETTINGS, field="southDrawsFront", value=str(on).lower())
        self.call("jawa/static_call", type=RULE, method="Reprint", args="")
        return r


# name: (the kinds of pair it must hold, [(plant, dx, dz)], [(animal kind, dx, dz, what happens to it)])
SCENES = {
    "standing": (("pair",), [], [("Elephant", 6, 5, ""), ("Elephant", 6, 6, ""), ("Elephant", 7, 7, "")]),
    "trees": (("plants",), [("Plant_TreeOak", 5, 4), ("Plant_TreePoplar", 6, 5), ("Plant_TreeOak", 6, 7), ("Plant_Agave", 4, 5)], []),
    "behind": (("mixed",), [("Plant_TreeOak", 5, 5), ("Plant_TreeOak", 9, 6), ("Plant_TreeOak", 7, 9)],
               [("Elephant", 5, 7, ""), ("Thrumbo", 9, 8, "")]),
    "lying": (("pair",), [], [("Elephant", 6, 4, "downed"), ("Elephant", 6, 5, "kill"), ("Elephant", 7, 6, "downed"), ("Elephant", 6, 7, "")]),
}
BIOMES = {      # --biomes: plants of Baroque Biomes that kept their own layer before 2026-12-22, and the largest plant of ours
    "mats": (("plants",), [("RM_Masonmat", 4, 4), ("RM_Masonmat", 4, 5), ("RM_Whipfuzz", 6, 4), ("RM_Whipfuzz", 6, 5),
                           ("Plant_Rose", 8, 4), ("Plant_Rose", 8, 5)], []),
    "prime": (("mixed", "plants"), [("RM_AgariluxPrime", 7, 3), ("Plant_TreeOak", 9, 6)], [("Elephant", 5, 6, "")]),
}


def ids(reply):
    return re.findall(r'"(?:id|thingId|pawnId|ThingID)": "?([A-Za-z_]*\d+)"?', json.dumps(reply))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--game", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--biomes", action="store_true", help="also the scenes with plants of Baroque Biomes")
    ap.add_argument("--no-map", action="store_true", help="use the map that is open")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    g = Game(a.game)
    if not a.no_map:
        print("map:", json.dumps(g.call("rimworld/start_debug_game_ready", _timeout=280))[:200])
    for _ in range(60):          # start_debug_game_ready may answer before the map is drivable
        info = g.call("jawa/map_info")
        if info.get("success"):
            break
        time.sleep(5)            # wait-for: the next look at whether the debug map is there
    else:
        print("UNMEASURED no map: " + json.dumps(info)[:300])
        return 2
    g.call("rimworld/pause_game", pause=True)
    scenes = dict(SCENES, **(BIOMES if a.biomes else {}))
    # One field for all scenes, wide enough that no wild plant of the map stands in a scene's view.
    code, x0, z0 = 0, 70, 70
    g.call("jawa/destroy_batch", rects="%d,%d,106,76" % (x0 - 20, z0 - 20), categories="All")
    g.call("jawa/set_terrain_batch", ops="SoilRich:%d,%d,106,76" % (x0 - 20, z0 - 20))
    for n, (name, (need, plants, beasts)) in enumerate(scenes.items()):
        ox, oz = x0 + (n % 3) * 24, z0 + (n // 3) * 24
        if plants:
            r = g.call("jawa/set_plants", ops=";".join("%s:%d,%d" % (d, ox + dx, oz + dz) for d, dx, dz in plants), growth=1.0, clearFirst=False)
            if r.get("planted") != len(plants):
                print("  plants: " + json.dumps(r)[:900])
        for kind, dx, dz, then in beasts:
            r = g.call("jawa/spawn_pawn", kindDef=kind, x=ox + dx, z=oz + dz, faction="none")
            got = ids(r)
            if not got:
                print("  spawn %s: %s" % (kind, json.dumps(r)[:300]))
            if then and got:
                k = g.call("jawa/pawn_force_incapacitate", pawn=got[0], action=then)
                if not k.get("success", True):
                    print("  %s: %s" % (then, json.dumps(k)[:200]))
        if any(b[3] for b in beasts):       # the red flash of the damage that felled them lasts 16 ticks
            g.call("jawa/safe_advance", ticks=20)
        g.call("rimworld/jump_camera_to_cell", x=ox + 7, z=oz + 7)
        g.call("rimworld/set_camera_zoom", rootSize=12)
        time.sleep(2)           # wait-for: the frames that print the map mesh and draw the pawns in the new view
        r = g.call("jawa/static_call", type=RULE, method="Probe", args="")
        verdict, lines = P.judge(P.parse(str(r.get("result")).strip().strip('"')), need)
        print("%s: %s" % (name, ["HOLDS", "FAILS", "UNMEASURED"][verdict]))
        print("   " + "\n   ".join(lines))
        code = 1 if 1 in (code, verdict) else max(code, verdict)
        for label, on in (("on", True), ("vanilla", False)):
            w = g.setting(on)
            time.sleep(1.5)     # wait-for: the frames that print the map mesh again after the switch
            path = os.path.join(out, "%s_%s.png" % (name, label))
            win = subprocess.run(["wslpath", "-w", out], capture_output=True, text=True).stdout.strip()
            cap = g.call("jawa/artboard_capture", x=ox + 1, z=oz + 1, w=13, h=13, ppc=64, frames=8, path=win + "\\" + os.path.basename(path))
            print("   %s: %s %s" % (label, "saved" if os.path.isfile(path) else "NO FILE", "" if cap.get("success") else json.dumps(cap)[:300]), "" if w.get("success") else json.dumps(w)[:300])
        g.setting(True)
    return code


if __name__ == "__main__":
    sys.exit(main())
