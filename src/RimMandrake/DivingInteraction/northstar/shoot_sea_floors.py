"""One fresh map of each sea floor, two pictures of it where its beasts are thickest: wide (118 x 63 cells) and near (48 x 26).

    python3 src/RimMandrake/DivingInteraction/northstar/shoot_sea_floors.py [--seas RM_TheScald,...] --out <folder>

Run it in the environment of a claimed game that draws pictures (`game_instance.py env <Game>`). Prints one JSON line a floor:
the pictures as the game wrote them, and the count of its animals by kind. Exit 2: could not look.
"""
import argparse
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import run_sea_floor_animals_live as animals  # noqa: E402

floors = animals.floors
VIEWS = {"wide": (30, 118, 63), "near": (12, 48, 26)}      # camera root size; the cells that it shows across and up


def beasts(rb):
    """[kind, x, z, body size of the grown race] of every wild animal of the map."""
    facts = animals.kind_facts()
    return [(p["kind"], p["x"], p["z"], facts.get(p["kind"], (1, None))[1] or 0)
            for p in floors.call(rb, "jawa/list_pawns", limit=5000)["pawns"] if not p.get("faction") and not p.get("dead")]


def thickest(at, size, w, h):
    """The middle of the w x h rectangle that shows the most wild animals: a large one counts up to three, one at the edge half."""
    if not at:
        raise floors.CouldNotLook("no animal on the map")

    def shown(cx, cz):
        return sum((1 + min(body, 2)) * (1 - max(abs(x - cx) / float(w), abs(z - cz) / float(h)))
                   for _, x, z, body in at if abs(x - cx) < w // 2 and abs(z - cz) < h // 2)
    xs = range(w // 2 + 3, size - w // 2 - 2, 3) or [size // 2]
    zs = range(h // 2 + 3, size - h // 2 - 2, 3) or [size // 2]
    return max((shown(cx, cz), cx, cz) for cx in xs for cz in zs)[1:]


def shoot(rb, name, x, z, root):
    floors.call(rb, "jawa/clear_ui")
    rb.call("jawa/window_list_close", {"typeName": "EditWindow_Log"})
    for _ in range(20):
        floors.call(rb, "rimworld/jump_camera_to_cell", x=x, z=z)
        floors.call(rb, "rimworld/set_camera_zoom", rootSize=root)
        cam = floors.call(rb, "rimworld/get_camera_state")
        if cam["mapPosition"] == {"x": x, "z": z} and abs(cam["rootSize"] - root) < 0.5:
            break
        time.sleep(0.25)  # wait-for: the camera, which still glides to the new map's middle
    else:
        raise floors.CouldNotLook("the camera did not come to %d,%d: %s" % (x, z, cam["mapPosition"]))
    return floors.call(rb, "rimworld/take_screenshot", fileName=name)["path"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seas", default=",".join(floors.SEAS))
    ap.add_argument("--size", type=int, default=250)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    try:
        floors.ensure_game()
        with floors.connect() as rb:
            tile = 1000 + 37 * (int(time.time()) % 2000)
            for sea in a.seas.split(","):
                tile = floors.free_tile(rb, tile + 37)
                row = animals.read_floor(rb, sea, a.size, tile, "sea-floor-1")
                row.pop("ids")
                floors.call(rb, "jawa/world_view", show=False)
                floors.call(rb, "jawa/set_fog", action="unfog", rect="0,0,%d,%d" % (a.size, a.size))
                row["pictures"] = {}
                at = beasts(rb)
                for which, (root, w, h) in VIEWS.items():
                    x, z = thickest(at, a.size, w, h)
                    name = "%s_%s.png" % (sea[3:], which)
                    shutil.copy(shoot(rb, "sea_floor_" + name[:-4], x, z, root), os.path.join(a.out, name))
                    row["pictures"][which] = {"file": name, "middle": [x, z], "root": root,
                                              "beasts": [b for b in at if abs(b[1] - x) <= w // 2 + 1 and abs(b[2] - z) <= h // 2 + 1]}
                print(json.dumps(row), flush=True)
    except (floors.CouldNotLook, OSError) as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
