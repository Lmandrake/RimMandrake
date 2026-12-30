#!/usr/bin/env python3
"""Live proof of the sea looks of the globe: the two promises that no offline test can read.
Page: design/specs/2026-12-29-world-sea-looks/boundary.md.

  moves-while-paused   the game is paused; with the look on, two pictures a second apart differ over the sea; with the clock held they
                       do not; with the look off they do not.
  follows-the-biome    one bare land tile near the sea becomes this sea: one tile more is drawn and its picture changes; the tile is
                       put back: the old count and the old picture come back.

It needs a game with pictures, a disposable save with our planet and the deployed Biomes. It writes one tile and puts it back, and it
puts the switches back. The caller holds the game:
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "sea looks proof" -- \\
        python3 src/RimMandrake/BiomesShell/prove_world_sea_looks_live.py --game <game> --pictures <folder>
Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no game, no world, no such sea on this planet).
    --selftest   the judge of two pictures, offline
"""
import argparse
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]

LOOKS, WORLD = "RimMandrake.Biomes.RM_WorldSeaLooks", "RimMandrake.Biomes.RM_WorldLook"
SEA = {"boil": ("RM_TheScald", 260), "milk": ("RM_GreySea", 330), "glass": ("RM_TwilightSea", 330)}   # biome, camera altitude
MOVED, STILL = 1.0, 0.15    # mean change of a pixel, 0 to 255. Between the two the answer is UNMEASURED.
FRAME = 0.10                # part of the picture around its middle that is compared: only sea lies there, no name and no place


def change(a, b, part=FRAME):
    """Mean change of a pixel in the middle part of two pictures."""
    import numpy as np
    from PIL import Image
    a, b = (np.asarray(Image.open(p).convert("RGB") if isinstance(p, str) else p, dtype=float) for p in (a, b))
    h, w = a.shape[:2]
    dy, dx = max(1, int(h * part / 2)), max(1, int(w * part / 2))
    cut = (slice(h // 2 - dy, h // 2 + dy), slice(w // 2 - dx, w // 2 + dx))
    return float(abs(a[cut] - b[cut]).mean())


def verdict(value, want_moved):
    if value >= MOVED:
        return "PASS" if want_moved else "FAIL"
    if value <= STILL:
        return "FAIL" if want_moved else "PASS"
    return "UNMEASURED"


class RedrawUnmeasured(RuntimeError):
    pass


def surface_info(game, read_info, *, tile_edit=False):
    """Regenerate terrain on the game thread before reading its build report."""
    result = game.call("jawa/world_commit", lazy=False, clearCaches=tile_edit, recalcPaths=tile_edit)
    if not any(step["step"] == "WorldDrawLayer_Terrain.RegenerateNow" and step["status"] == "ok"
               for step in result.get("steps", ())):
        raise RedrawUnmeasured("the bridge did not regenerate surface terrain")
    report = read_info()
    if report.startswith(("never built", "failed:")):
        raise RedrawUnmeasured(report)
    return report


def selftest():
    import numpy as np
    flat = np.zeros((100, 160, 3), "uint8")
    all_of_it, corner = flat + 9, flat.copy()
    corner[:20, :20] = 250
    bad = []
    if verdict(change(flat, all_of_it), True) != "PASS" or verdict(change(flat, all_of_it), False) != "FAIL":
        bad.append("a picture that changed is not seen")
    if verdict(change(flat, flat), True) != "FAIL" or verdict(change(flat, flat), False) != "PASS":
        bad.append("a picture that stands still is not seen")
    if verdict(change(flat, corner), False) != "PASS":
        bad.append("a change outside the middle counts")
    if verdict(0.5, True) != "UNMEASURED" or verdict(0.5, False) != "UNMEASURED":
        bad.append("a doubtful change gets a verdict")
    class Game:
        report = "boil: 0 tiles"

        def call(self, name, **args):
            assert name == "jawa/world_commit" and not args.get("lazy")
            self.report = "boil: 312 tiles"
            return {"steps": [{"step": "WorldDrawLayer_Terrain.RegenerateNow", "status": "ok"}]}

    game = Game()
    if surface_info(game, lambda: game.report) != "boil: 312 tiles":
        bad.append("the proof accepts a stale report before terrain regeneration")
    print("RESULT: %s" % ("FAIL: " + "; ".join(bad) if bad else "PASS (picture judge and redraw freshness, 5 cases)"))
    return 1 if bad else 0


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game")
    a.add_argument("--pictures")
    a.add_argument("--selftest", action="store_true")
    a = a.parse_args()
    if a.selftest:
        return selftest()
    if not (a.game and a.pictures):
        print("UNMEASURED: give --game and --pictures")
        return 2
    import game as G
    import numpy as np
    import worldgeom
    G.use_game(a.game)
    rows, dump = [], os.path.join(os.path.abspath(a.pictures), "dump")
    os.makedirs(dump, exist_ok=True)

    with G.Game(folder=dump) as g:
        def ask(type, method, *args):
            more = {"args": "|".join(args)} if args else {}
            return str(g.call("jawa/static_call", type=type, method=method, **more)["result"])

        def info():
            return ask(WORLD, "Info")

        def switch(look, on):
            ask(LOOKS, "Switch", look, "true" if on else "false")
            return surface_info(g, info)

        def shot(name):
            return g.picture(os.path.join(os.path.abspath(a.pictures), name + ".png"))

        def drawn(look, s):
            m = re.search(r"\b%s: (\d+) tiles" % look, s)
            return int(m.group(1)) if m else 0

        def row(promise, look, said, got):
            rows.append(got)
            print("%-10s %-20s %s: %s" % (got, promise, look, said), flush=True)

        if not g.call("rimworld/get_game_info").get("state", {}).get("paused", True):
            g.call("rimworld/set_time_speed", speed="Paused")
        n = g.call("jawa/world_info_get")["tilesCount"]
        geom = worldgeom.Geometry(n)
        V = np.asarray(geom.vec, float)
        tiles = g.tiles(range(n))
        initial = info()
        was = {k: ("%s=True" % k) in initial for k in SEA}
        try:
            g.call("jawa/world_selection", select=-1)
        except G.GameSays:
            pass
        try:
            for look, (biome, altitude) in SEA.items():
                mine = [i for i, t in tiles.items() if t.biome == biome]
                if not mine:
                    row("moves-while-paused", look, "no tile of %s on this planet" % biome, "UNMEASURED")
                    continue
                mean = V[mine].sum(0)
                here = mine[int(np.argmax(V[mine] @ (mean / np.linalg.norm(mean))))]
                on = switch(look, True)
                g.look(here, 135, select=False)
                time.sleep(1.5)   # wait-for: the camera stops, or the planet begins its redraw

                ask(LOOKS, "Switch", "clock", "-1")
                p = shot(look + "_runs_0")
                time.sleep(1.0)   # wait-for: the second that the promise names
                d = change(p, shot(look + "_runs_1"))
                if look != "milk":      # the glass lies still, and the waves over it bend its light
                    row("moves-while-paused", look, "a second apart, paused, on: %.2f" % d, verdict(d, True))
                ask(LOOKS, "Switch", "clock", "100")
                p = shot(look + "_held_0")
                time.sleep(1.0)   # wait-for: the second that the promise names
                d = change(p, shot(look + "_held_1"))
                row("moves-while-paused", look, "a second apart, clock held: %.2f" % d, verdict(d, False))
                if look == "milk":      # the milk is nearly still, so its motion is read over two minutes of its clock
                    ask(LOOKS, "Switch", "clock", "220")
                    d = change(p, shot(look + "_later"))
                    row("moves-while-paused", look, "120 s of the clock later: %.2f" % d, verdict(d, True))
                    ask(LOOKS, "Switch", "clock", "100")

                # the bare land tile nearest to the sea's middle; the game turns the icon of a landmark anew at each redraw, so none of those
                land = [i for i in np.argsort(-(V @ (mean / np.linalg.norm(mean)))) if tiles[int(i)].biome != biome]
                land = next(int(i) for i in land if tiles[int(i)].elev > 0 and tiles[int(i)].hills == 1 and not tiles[int(i)].rivers
                            and not tiles[int(i)].roads and not tiles[int(i)].mutators and not tiles[int(i)].landmark)
                g.look(land, 127, select=False)
                time.sleep(1.5)   # wait-for: the camera stops, or the planet begins its redraw
                p = shot(look + "_tile_before")
                old = g.tiles([land])[land].line()
                new = g.tiles([land])[land]
                new.biome = biome
                count = drawn(look, on)
                try:
                    g.put([new])
                    more = drawn(look, surface_info(g, info, tile_edit=True))
                    d = change(p, shot(look + "_tile_becomes_the_sea"))
                    row("follows-the-biome", look, "tile %d becomes %s: %d tiles drawn, before %d" % (land, biome, more, count),
                        "PASS" if more == count + 1 else "FAIL")
                    row("follows-the-biome", look, "and its picture changes: %.2f" % d, verdict(d, True))
                finally:
                    g.put([type(new).parse(old)])
                    restored = surface_info(g, info, tile_edit=True)
                back = drawn(look, restored)
                d = change(p, shot(look + "_tile_put_back"))
                same = g.tiles([land])[land].line() == old
                row("follows-the-biome", look, "put back: %d tiles drawn, tile as before: %s" % (back, same),
                    "PASS" if back == count and same else "FAIL")
                row("follows-the-biome", look, "and its old picture comes back: %.2f" % d, verdict(d, False))

                ask(LOOKS, "Switch", "clock", "-1")
                off = switch(look, False)
                row("switches-redraw", look, "off: %d tiles drawn" % drawn(look, off), "PASS" if drawn(look, off) == 0 else "FAIL")
                g.look(here, 135, select=False)
                time.sleep(1.5)   # wait-for: the camera stops, or the planet begins its redraw
                p = shot(look + "_off_0")
                time.sleep(1.0)   # wait-for: the second that the promise names
                d = change(p, shot(look + "_off_1"))
                row("moves-while-paused", look, "a second apart, look off: %.2f" % d, verdict(d, False))
        except (G.GameSays, RedrawUnmeasured) as error:
            rows.append("UNMEASURED")
            print("UNMEASURED: %s" % error)
        finally:
            ask(LOOKS, "Switch", "clock", "-1")
            for look, on in was.items():
                ask(LOOKS, "Switch", look, "true" if on else "false")

    got = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows or not rows else "PASS"
    print("RESULT: %s (%d readings)" % (got, len(rows)))
    return {"PASS": 0, "FAIL": 1}.get(got, 2)


if __name__ == "__main__":
    sys.exit(main())
