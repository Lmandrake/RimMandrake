#!/usr/bin/env python3
"""Live proof and pictures of the thin snow on the cold land of the world map. Page: design/specs/2026-12-30-world-map-thin-snow/boundary.md.

  the-snow-lies-on-cold-land-only  in each look, 100 % whitens a part of the cold view and leaves most of it bare; 200 % whitens more; at every
                                   strength the hot view stays as it is.
  at-once                          the strength changes the picture with no redraw of the planet, and 0 % brings the bare picture back.

The living effects stand still meanwhile. Nothing is written to the save; the look, the strength and the effects come back at the end. It needs a
game with pictures and a save of our planet. The caller holds the game:
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "thin snow" -- \\
        python3 src/RimMandrake/BiomesShell/prove_world_thin_snow_live.py --game <game> --pictures <folder> [--looks Orbit]
--views "name:tile:height,.." takes only pictures, each at 0, 100 and 200 %, with the effects as the player has them. --reread reads looks.xml and
the shaders again first. Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no game, no world, another planet).
"""
import argparse
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]

LOOKS, EFFECTS = "RimMandrake.Biomes.RM_WorldLooks", "RimMandrake.Biomes.RM_WorldEffects"
COLD, HOT = (17677, 250), (11922, 200)      # (tile, height): the border of the Umbra, the Blue Desert and the Sleeping Ice; the Fever Wood
FREEZES, WARM = -30.0, 5.0                  # the mean temperature that shows that this is our planet: the cold tile lies under the one, the hot tile over the other
WHITER = 6.0                                # of 255: a pixel that became this much lighter carries snow
SEEN, THIN, NONE = 0.05, 0.60, 0.002        # share of such pixels: from SEEN on snow is seen, over THIN it is no thin dust, under NONE nothing changed
REDRAW_S = 60                               # danger: a planet that never ends its redraw holds the command. A redraw takes under 3 s.


class Unmeasured(RuntimeError):
    pass


def whiter(bare, snowed):
    """The share of the pixels in the middle half of the picture that became lighter."""
    import numpy as np
    from PIL import Image
    a, b = (np.asarray(Image.open(p).convert("L") if isinstance(p, str) else p, float) for p in (bare, snowed))
    h, w = a.shape
    cut = (slice(h // 4, h - h // 4), slice(w // 4, w - w // 4))
    return float((b[cut] - a[cut] >= WHITER).mean())


def redrew(before, after):
    """Info() before a Snow() and Info() after its picture -> True when the planet was drawn again meanwhile, or still is. A redraw of 3 s or less is
    over before the picture, so busy= does not show it: what Info() says after " | " is the record of the last drawing, with its own times."""
    return not after.startswith("busy=False") or before.partition(" | ")[2] != after.partition(" | ")[2]


def judge(cold_thin, cold_strong, hot_thin, hot_strong, back):
    """[(promise, what was read, passed)] of the shares of one look."""
    p, q = "the-snow-lies-on-cold-land-only", "at-once"
    return [(p, "100 %% whitens %.0f %% of the cold view, and %.0f %% stays bare" % (100 * cold_thin, 100 - 100 * cold_thin), SEEN <= cold_thin <= THIN),
            (p, "200 %% whitens %.0f %%" % (100 * cold_strong), cold_strong > cold_thin),
            (p, "the hot view changes by %.2f %% and %.2f %%" % (100 * hot_thin, 100 * hot_strong), max(hot_thin, hot_strong) <= NONE),
            (q, "0 %% again: %.2f %% differs from the bare picture" % (100 * back), back <= NONE)]


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a.add_argument("--looks", default="Orbit,LowSun,Relief,Chart")
    a.add_argument("--views")
    a.add_argument("--reread", action="store_true")
    a = a.parse_args()
    import game as G
    G.use_game(a.game)
    rows, folder = [], os.path.abspath(a.pictures)
    os.makedirs(folder, exist_ok=True)
    try:
        with G.Game(folder=os.path.join(folder, "dump")) as g:
            def ask(type, method, *args):
                more = {"args": "|".join(args)} if args else {}
                return str(g.call("jawa/static_call", type=type, method=method, **more)["result"])

            def choose(look):
                said = ask(LOOKS, "Choose", look)
                if said.startswith("no look"):
                    raise Unmeasured(said)
                end = time.time() + REDRAW_S
                while time.time() < end:
                    time.sleep(0.3)   # wait-for: the frames in which the game redraws its dirty layers
                    info = ask(LOOKS, "Info")
                    if info.startswith("busy=False"):
                        if "drawn=%s " % look not in info:
                            raise Unmeasured("%s is not drawn: %s" % (look, info[:300]))
                        return info
                raise Unmeasured("the planet did not finish its redraw in %d s" % REDRAW_S)

            def shot(name, tile, high, strength):
                before = ask(LOOKS, "Info")
                ask(LOOKS, "Snow", str(strength))
                g.look(tile, high, select=False)
                time.sleep(1.5)   # wait-for: the camera stops
                taken = g.picture(os.path.join(folder, name + ".png"))
                if redrew(before, ask(LOOKS, "Info")):
                    rows.append("FAIL")
                    print("%-5s %-32s %s: the planet was drawn again for the strength %s" % ("FAIL", "at-once", name, strength), flush=True)
                return taken

            was = strong = effects = None
            try:
                info = ask(LOOKS, "Info")
                if " snow=" not in info:
                    raise Unmeasured("this build has no thin snow: %s" % info[:200])
                was, strong = re.search(r"chosen=(\w+)", info).group(1), re.search(r" snow=([\d.]+)", info).group(1)
                effects = re.search(r"strength=([\d.]+)", ask(EFFECTS, "Info")).group(1)
                if a.reread:
                    ask(LOOKS, "Reload", "false")
                    ask("Waylith.Rendering.MeshBatchRenderer", "ReloadAllShaders")
                try:
                    g.call("jawa/world_selection", select=-1)
                except G.GameSays:
                    pass
                g.look(*COLD, select=False)                 # the planet is shown, or its layers never redraw
                for look in a.looks.split(","):
                    print(choose(look), flush=True)
                    if a.views:
                        for v in a.views.split(","):
                            name, tile, high = v.split(":")
                            for s in (0, 1, 2):
                                print(shot("%s_%s_%d" % (look, name, s), int(tile), float(high), s), flush=True)
                        continue
                    tiles = g.tiles([COLD[0], HOT[0]])
                    if tiles[COLD[0]].heat > FREEZES or tiles[HOT[0]].heat < WARM:
                        raise Unmeasured("this is not our planet: %.0f C where the land is frozen, %.0f C in the Fever Wood" % (tiles[COLD[0]].heat, tiles[HOT[0]].heat))
                    ask(EFFECTS, "Switch", "strength", "0")
                    read = {(n, s): shot("%s_%s_%s" % (look, n, s), *at, s) for n, at in (("cold", COLD), ("hot", HOT)) for s in (0, 1, 2)}
                    back = shot("%s_cold_again" % look, *COLD, 0)
                    for promise, said, ok in judge(*(whiter(read[n, 0], read[n, s]) for n, s in (("cold", 1), ("cold", 2), ("hot", 1), ("hot", 2))), whiter(read["cold", 0], back)):
                        rows.append("PASS" if ok else "FAIL")
                        print("%-5s %-32s %s: %s" % (rows[-1], promise, look, said), flush=True)
            finally:
                for args in ((LOOKS, "Snow", strong), (EFFECTS, "Switch", "strength", effects), (LOOKS, "Choose", was)):
                    if args[-1] is not None:
                        try:
                            ask(*args)
                        except (G.GameSays, OSError):
                            pass
    except (G.GameSays, Unmeasured, OSError) as error:
        rows.append("UNMEASURED")
        print("UNMEASURED: %s" % error)
    if a.views and not rows:
        return 0
    got = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows or not rows else "PASS"
    print("RESULT: %s (%d readings)" % (got, len(rows)))
    return {"PASS": 0, "FAIL": 1}.get(got, 2)


if __name__ == "__main__":
    sys.exit(main())
