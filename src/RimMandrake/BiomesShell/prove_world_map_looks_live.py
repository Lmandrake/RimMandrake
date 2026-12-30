#!/usr/bin/env python3
"""Live proof and pictures of the looks of the world map. Page: design/specs/2026-12-29-world-map-look/boundary.md.

  at-once-and-back        each look draws on the open globe with no restart, loads its own pictures and no other, and the choice Today
                          frees them all and brings the old picture back.
  no-weave-from-orbit     the picture of the whole planet repeats no ground tile by tile, like cloth. The sea floor lies on the sphere of the
                          surface; when both are drawn, each tile shows a dark dot. That is seen only while the ORBIT layer is viewed.
  the-world-is-only-read  the tiles, links and landmarks are the same after each look as before.

It takes the same three pictures in each look (Fever Wood, the coast of the Scald, the whole globe) and prints the time of one redraw
and the memory of the pictures. It needs a game with pictures, with a save of our planet loaded; nothing is written to the save. The
choice of the player comes back at the end. The caller holds the game:
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "world map looks" -- \\
        python3 src/RimMandrake/BiomesShell/prove_world_map_looks_live.py --game <game> --pictures <folder> [--looks Orbit,LowSun]
Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no game, no world, a planet without these places).
"""
import argparse
import hashlib
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]
from prove_world_sea_looks_live import MOVED, STILL, RedrawUnmeasured, change  # noqa: E402

LOOKS, WORLD, EFFECTS = ("RimMandrake.Biomes." + n for n in ("RM_WorldLooks", "RM_WorldLook", "RM_WorldEffects"))
VIEWS = {"fever": ((11922, 200), "RM_FeverWood"), "scald": ((4380, 200), "RM_TheScald"), "globe": ((4380, 480), None)}   # (tile, altitude), a biome that must be near
ORBIT = (("sun", "-20,10,1000"), ("cold", "130,10,1000"))      # longitude, latitude, distance: from about 425 on the game views the orbit layer
WEAVE, NO_WEAVE = 0.27, 0.22    # the median repeat of the hot side, 0 to 1: 0.30 to 0.45 in four looks with the floor printed through, 0.00 to 0.18
                                # without it (2026-12-30). Between the two the answer is UNMEASURED.
BACK = 4.0        # of the middle pixel, not of all: the Scald boils and its steam drifts between two pictures of one look (0.8 of 255 measured at its
                  # coast, 0 elsewhere); another look moves the middle pixel by 6.7 and more, also on the globe with its black sky
REDRAW_S = 60     # danger: a planet that never ends its redraw holds the command. A redraw takes under 3 s.


def middle(one, other):
    """How far the middle pixel of two pictures differs, of 255. What moves by itself, less than half of the picture, does not count."""
    import numpy as np
    from PIL import Image
    a, b = (np.asarray(Image.open(p).convert("RGB").resize((800, 532)), float) for p in (one, other))
    return float(np.median(np.abs(a - b).mean(2)))


def weave(picture, distance=1000):
    """How strongly the ground repeats at 0.6 to 1.9 tile widths, 0 to 1: the median over the disc of the strongest peak of the autocorrelation."""
    import numpy as np
    from PIL import Image
    im = np.asarray(Image.open(picture).convert("L"), float)
    high, wide = im.shape
    tile = 2.62 * (high / 2) / (np.tan(np.radians(10)) * (distance - 100))      # a tile in pixels at the middle: the camera sees 20 degrees
    n = int(max(9 * tile, 150))

    def blur(a, s):
        fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.fftfreq(a.shape[1])
        return np.fft.ifft2(np.fft.fft2(a) * np.exp(-2 * (np.pi * s) ** 2 * (fx ** 2 + fy ** 2))).real

    w = np.hanning(n)[:, None] * np.hanning(n)
    over = np.fft.fftshift(np.fft.ifft2(abs(np.fft.fft2(w, s=(2 * n, 2 * n))) ** 2).real)
    y, x = np.indices(over.shape) - n
    ring, found = (np.hypot(x, y) > 0.6 * tile) & (np.hypot(x, y) < 1.9 * tile) & (over > over.max() * 0.3), []
    r = high * 0.32
    for cy in range(int(high / 2 - r), int(high / 2 + r), n // 2):
        for cx in range(int(wide / 2 - r), int(wide / 2 + r), n // 2):
            if np.hypot(cx - wide / 2, cy - high / 2) > r:
                continue
            a = im[cy - n // 2:cy - n // 2 + n, cx - n // 2:cx - n // 2 + n]
            if a.shape != (n, n) or min(cy, cx) < n // 2:
                continue
            a = blur(a, 1) - blur(a, 3 * tile)           # without the grain, without the tone of the land
            a = (a - (a * w).sum() / w.sum()) * w
            c = np.fft.fftshift(np.fft.ifft2(abs(np.fft.fft2(a, s=(2 * n, 2 * n))) ** 2).real)
            if c[n, n] <= 1e-6 * n * n:                  # a flat window has no drawing, so no repeat
                found.append(0.0)
                continue
            c = np.where(over > over.max() * 0.3, c / np.maximum(over, 1e-9), 0) / (c[n, n] / over[n, n])
            top = np.max([np.roll(c, (dy, dx), (0, 1)) for dy in range(-2, 3) for dx in range(-2, 3)], 0)
            tops = c[ring & (c >= top)]                  # a summit, not the side of the middle one
            found.append(max(float(tops.max()), 0.0) if tops.size else 0.0)
    return float(np.median(found)) if found else None


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a.add_argument("--looks", default="Orbit,LowSun,Relief,Chart")
    a.add_argument("--views", default="fever,scald,globe")
    a.add_argument("--stay", action="store_true", help="only the pictures of the looks named, no proof; the last look stays chosen")
    a.add_argument("--reread", action="store_true", help="first read looks.xml and the pictures again, and compile the shaders again")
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

            def row(promise, said, ok):
                rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
                print("%-10s %-24s %s" % (rows[-1], promise, said), flush=True)

            def drawn():
                """The game redraws the dirty layers over some frames; a RegenerateNow in between breaks its own terrain layer."""
                end = time.time() + REDRAW_S
                while time.time() < end:
                    time.sleep(0.3)   # wait-for: the frames in which the game redraws its dirty layers
                    info = ask(LOOKS, "Info")
                    if info.startswith("busy=False"):
                        return info
                raise RedrawUnmeasured("the planet did not finish its redraw in %d s" % REDRAW_S)

            def choose(look):
                said = ask(LOOKS, "Choose", look)
                if said.startswith("no look"):
                    raise RedrawUnmeasured(said)
                return drawn()

            def shots(look):
                out = {}
                for v in a.views.split(","):
                    (tile, altitude), _ = VIEWS[v]
                    g.look(tile, altitude, select=False)
                    time.sleep(1.5)   # wait-for: the camera stops
                    out[v] = g.picture(os.path.join(folder, "%s_%s.png" % (look, v)))
                return out

            def world():
                t = g.tiles(range(g.call("jawa/world_info_get")["tilesCount"]))
                return hashlib.sha256("\n".join(t[i].line() for i in sorted(t)).encode()).hexdigest(), t

            was = None
            try:
                was = re.search(r"chosen=(\w+)", ask(LOOKS, "Info")).group(1)
                if a.reread:
                    print(ask(LOOKS, "Reload", "true"))
                    ask("Waylith.Rendering.MeshBatchRenderer", "ReloadAllShaders")
                try:
                    g.call("jawa/world_selection", select=-1)
                except G.GameSays:
                    pass
                g.look(VIEWS["scald"][0][0], 200, select=False)      # the planet is shown, or its layers never redraw
                if a.stay:
                    for look in a.looks.split(","):
                        print(choose(look), flush=True)
                        shots(look)
                    return 0
                before, tiles = world()
                for v in a.views.split(","):
                    (tile, _), biome = VIEWS[v]
                    if tile not in tiles:
                        raise RedrawUnmeasured("this planet has no tile %d for view %s" % (tile, v))
                    if biome and not any(tiles[b].biome == biome for b in range(tile - 400, tile + 400) if b in tiles):
                        raise RedrawUnmeasured("this planet has no %s near tile %d" % (biome, tile))
                print(choose("Today"), flush=True)
                old = shots("Today")
                for look in a.looks.split(","):
                    info = choose(look)
                    print(info, flush=True)
                    if "drawn=%s " % look not in info:
                        row("at-once-and-back", "%s is not drawn" % look, False)
                        continue
                    n = int(re.search(r"pictures=(\d+)", info).group(1))
                    row("at-once-and-back", "%s draws with %d pictures of its own, no restart" % (look, n), "loaded=%s " % look in info and n > 3)
                    new = shots(look)
                    for v in new:
                        d = change(old[v], new[v], 0.5)
                        row("at-once-and-back", "%s, %s: the picture changed by %.2f" % (look, v, d), True if d >= MOVED else False if d <= STILL else None)
                    for v, at in ORBIT:
                        ask(EFFECTS, "Switch", "look", at)
                        time.sleep(1.5)   # wait-for: the camera stops
                        far = g.picture(os.path.join(folder, "%s_orbit_%s.png" % (look, v)))
                        if v == "sun":      # the ranges of the cold side are as fine as a tile, so only a person judges that picture
                            d = weave(far)
                            row("no-weave-from-orbit", "%s: the ground repeats at the width of a tile by %s" % (look, d if d is None else "%.2f" % d),
                                None if d is None or NO_WEAVE < d < WEAVE else d <= NO_WEAVE)
                    row("the-world-is-only-read", "%s: tiles, links and landmarks as before" % look, world()[0] == before)
                info = choose("Today")
                row("at-once-and-back", "Today keeps no picture: %s" % info.split(" | ")[0], "loaded=none pictures=0" in info and "materials=0" in info)
                back = shots("Today_again")
                for v in back:
                    d = middle(old[v], back[v])
                    row("at-once-and-back", "Today, %s: the old picture is back (%.2f)" % (v, d), d < BACK)
            finally:
                if not a.stay and was is not None:
                    try:
                        ask(LOOKS, "Choose", was)
                    except (G.GameSays, OSError):
                        pass
    except (G.GameSays, RedrawUnmeasured, OSError) as error:
        rows.append("UNMEASURED")
        print("UNMEASURED: %s" % error)

    got = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows or not rows else "PASS"
    print("RESULT: %s (%d readings)" % (got, len(rows)))
    return {"PASS": 0, "FAIL": 1}.get(got, 2)


if __name__ == "__main__":
    sys.exit(main())
