#!/usr/bin/env python3
"""Live proof of the living effects of the world map. Page: design/specs/2026-12-30-world-map-effects/boundary.md.

  moves-while-paused   the clock held at two times gives two pictures; held at one time it gives one picture.
  switch-acts-at-once  with the effect off the picture is the picture without effects, and no redraw of the planet is asked for.
  follows-the-tile     one bare land tile becomes the Forge: lava is drawn there; the tile is put back and the old picture comes back.
  far-away-only        the clouds and the rings move far away, and are gone when the camera stands over the ground.

It needs a game with pictures and a disposable save with our planet. It writes one tile and puts it back; the switches of the player come
back at the end. The caller holds the game:
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "living effects proof" -- \\
        python3 src/RimMandrake/BiomesShell/prove_world_effects_live.py --game <game> --pictures <folder>
Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no game, no world, no such biome on this planet).
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]
from prove_world_sea_looks_live import STILL, RedrawUnmeasured, change, surface_info  # noqa: E402

FX, SEA, WORLD = "RimMandrake.Biomes.RM_WorldEffects", "RimMandrake.Biomes.RM_WorldSeaLooks", "RimMandrake.Biomes.RM_WorldLook"
VIEWS = {   # effect: a biome of which the middle tile is looked at, camera altitude, two clock times. Quiet effects change little: LOW.
    "RM_FxLava": ("RM_TheForge", 135, 30, 60), "RM_FxAurora": ("RUT_Umbra", 200, 30, 45), "RM_FxGlow": ("RM_TheRot", 150, 30, 60),
    "RM_FxFire": ("RM_Pyrelands", 150, 30, 110), "RM_FxStorm": ("RM_Abyss", 190, 30, 90), "RM_FxSand": ("RM_Stillsand", 150, 30, 50)}
FAR = {"RM_FxClouds": ("-50,10,1000", 30, 75), "RM_FxRings": ("-20,16,1200", 30, 75)}      # effect: longitude, latitude and distance; two clock times
LOW = 0.35       # mean change of a pixel in the middle half, 0 to 255


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a = a.parse_args()
    import game as G
    import numpy as np
    import worldgeom
    G.use_game(a.game)
    rows, out = [], os.path.abspath(a.pictures)
    os.makedirs(os.path.join(out, "dump"), exist_ok=True)

    try:
        with G.Game(folder=os.path.join(out, "dump")) as g:
            def ask(type, method, *args):
                more = {"args": "|".join(args)} if args else {}
                return str(g.call("jawa/static_call", type=type, method=method, **more)["result"])

            def row(promise, said, ok):
                rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
                print("%-10s %-20s %s" % (rows[-1], promise, said), flush=True)

            def shot(name, only, clock):
                ask(FX, "Switch", "only", only)
                ask(SEA, "Switch", "clock", str(clock))
                return g.picture(os.path.join(out, name + ".png"))

            try:
                n = g.call("jawa/world_info_get")["tilesCount"]
                V = np.asarray(worldgeom.Geometry(n).vec, float)
                tiles = g.tiles(range(n))
                try:
                    g.call("jawa/world_selection", select=-1)
                except G.GameSays:
                    pass
                print(ask(FX, "Info"), flush=True)
                for fx, (biome, altitude, t0, t1) in VIEWS.items():
                    mine = [i for i, t in tiles.items() if t.biome == biome]
                    if not mine:
                        row("moves-while-paused", "%s: no tile of %s on this planet" % (fx, biome), None)
                        continue
                    mean = V[mine].sum(0)
                    g.look(mine[int(np.argmax(V[mine] @ (mean / np.linalg.norm(mean))))], altitude, select=False)
                    time.sleep(1.5)   # wait-for: the camera stops
                    bare, one = shot(fx + "_off", "none", t0), shot(fx + "_a", fx, t0)
                    same, two = shot(fx + "_a_again", fx, t0), shot(fx + "_b", fx, t1)
                    seen, still, moved = change(bare, one, 0.5), change(one, same, 0.5), change(one, two, 0.5)
                    row("moves-while-paused", "%s: drawn %.2f, held clock %.2f, %d s later %.2f" % (fx, seen, still, t1 - t0, moved),
                        seen >= LOW and moved >= LOW and still <= STILL)
                    row("switch-acts-at-once", "%s: off again %.2f" % (fx, change(bare, shot(fx + "_off_again", "none", t0), 0.5)),
                        change(bare, os.path.join(out, fx + "_off_again.png"), 0.5) <= STILL)

                for fx, (far, t0, t1) in FAR.items():
                    if not any(t.biome == "RM_TheScald" for t in tiles.values()):
                        row("far-away-only", "%s: no tile of RM_TheScald on this planet" % fx, None)
                        continue
                    ask(FX, "Switch", "look", far)
                    time.sleep(3)   # wait-for: the camera stops and the clouds are there
                    bare, one = shot(fx + "_off", "none", t0), shot(fx + "_a", fx, t0)
                    seen, moved = change(bare, one, 0.9), change(one, shot(fx + "_b", fx, t1), 0.9)
                    ask(FX, "Switch", "look", ",".join(far.split(",")[:2] + ["200"]))
                    time.sleep(3)   # wait-for: the camera stops and the clouds are gone
                    shot(fx + "_near_off", "none", t0)
                    time.sleep(1)   # wait-for: the clouds of the game, which come back for "none", thin away over the ground
                    near = change(shot(fx + "_near_off", "none", t0), shot(fx + "_near", fx, t0), 0.9)
                    row("far-away-only", "%s: drawn far away %.2f, %d s later %.2f, near the ground %.2f" % (fx, seen, t1 - t0, moved, near),
                        seen >= LOW and moved >= LOW / 2 and near <= STILL)

                forge_tiles = [i for i, t in tiles.items() if t.biome == "RM_TheForge"]
                if not forge_tiles:
                    row("follows-the-tile", "no tile of RM_TheForge on this planet", None)
                else:
                    forge = V[forge_tiles].sum(0)
                    norm = np.linalg.norm(forge)
                    axis = forge / norm if norm > 0 else V[forge_tiles[0]]
                    land = next((int(i) for i in np.argsort(-(V @ axis)) if tiles[int(i)].biome != "RM_TheForge"
                                 and all(tiles[int(k)].biome != "RM_TheForge" for k in np.argsort(-(V @ V[int(i)]))[:80])
                                 and tiles[int(i)].elev > 0 and tiles[int(i)].hills == 1 and not tiles[int(i)].rivers and not tiles[int(i)].roads
                                 and not tiles[int(i)].mutators and not tiles[int(i)].landmark), None)
                    if land is None:
                        row("follows-the-tile", "no bare flat land tile away from RM_TheForge on this planet", None)
                    else:
                        g.look(land, 127, select=False)
                        time.sleep(1.5)   # wait-for: the camera stops
                        before, old, new = shot("tile_before", "RM_FxLava", 30), g.tiles([land])[land].line(), g.tiles([land])[land]
                        new.biome = "RM_TheForge"
                        try:
                            g.put([new])
                            surface_info(g, lambda: ask(WORLD, "Info"), tile_edit=True)
                            lava = change(shot("tile_no_lava", "none", 30), shot("tile_lava", "RM_FxLava", 30))
                            row("follows-the-tile", "tile %d becomes the Forge: lava changes it by %.2f" % (land, lava), lava >= 1.0)
                        finally:
                            g.put([type(new).parse(old)])
                            surface_info(g, lambda: ask(WORLD, "Info"), tile_edit=True)
                        back = change(before, shot("tile_back", "RM_FxLava", 30))
                        row("follows-the-tile", "put back: tile as before %s, picture %.2f" % (g.tiles([land])[land].line() == old, back),
                            g.tiles([land])[land].line() == old and back <= STILL)
            finally:
                for call in ((FX, "Switch", "only", ""), (SEA, "Switch", "clock", "-1")):
                    try:
                        ask(*call)
                    except G.GameSays:
                        pass
    except (G.GameSays, RedrawUnmeasured) as error:
        rows.append("UNMEASURED")
        print("UNMEASURED: %s" % error)

    got = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows or not rows else "PASS"
    print("RESULT: %s (%d readings)" % (got, len(rows)))
    return {"PASS": 0, "FAIL": 1}.get(got, 2)


if __name__ == "__main__":
    sys.exit(main())
