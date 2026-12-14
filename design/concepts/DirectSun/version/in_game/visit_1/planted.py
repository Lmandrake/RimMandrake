"""Planted fault for a DirectSun scene, run directly against the live game. Prints each component's verdict.

Usage: planted.py <scene> <row> [<value> <back>]
           runs <scene> with one settings row off (the mechanism its bar claims), then puts the row back on.
       planted.py <scene> cross:<row>+<other row>
           crossed rows: each time the scene writes <row>, the plant writes <other row> to the same value with it. A
           scene that asserts every row at its default at its start cannot take a row that is off beforehand
           (scene_settings_each_off reads UNMEASURED at start_defaults). With crossed rows the start holds, and the
           scene must read that <row>, switched off, takes the part of <other row> too.
       planted.py <scene> dead:<row>
           a dead switch: the scene's own writes of <row> are dropped, so the row stays as shipped. A scene whose foil
           switches <row> off must read its mechanism still at work (scene_animals_dash reads COULD NOT LOOK with
           shadeHopEnabled off beforehand: no dash under a hot sun is also what a cool map gives).

Run it under Windows Python from the clone root, with the game's environment (game_instance.py env <game>). It keeps
the first two maps (a quiet range's green room and range map) and drops the rest."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 6))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "CreatureBehaviors"))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
import live_direct_sun_scenes as S
from modcheck import TestContext
from northstar_driver.session import FastSession


def crossed(write, row, other):
    """-> a settings writer that writes `other` to the value of `row` whenever a write names `row`."""
    def writer(t, **values):
        if row in values:
            values = dict(values, **{other: values[row]})
        return write(t, **values)
    return writer


def dead(write, row):
    """-> a settings writer that never writes `row` (and writes the rest)."""
    def writer(t, **values):
        rest = {k: v for k, v in values.items() if k != row}
        return write(t, **rest) if rest else None
    return writer


def main(argv):
    scene, plant = argv[1], argv[2]
    val, back = (argv[3], argv[4]) if len(argv) > 4 else (False, True)
    cross = plant[len("cross:"):].split("+") if plant.startswith("cross:") else None
    if cross is not None and (len(cross) != 2 or not all(cross)):
        raise SystemExit("a crossed plant is cross:<row>+<other row>, not %r" % plant)
    dead_row = plant[len("dead:"):] if plant.startswith("dead:") else None
    chains = dict(S.suite.chains)
    with FastSession(strict=False, focus=False) as s:
        t = TestContext(s)
        S.bind(t)
        S.KEEP_TILES = {tile for i, tile in S.map_tiles(s) if i < 2}
        for i, tile in reversed(S.map_tiles(s)):
            if i >= 2:
                S.call(s, "jawa/map_drop", mapIndex=i, notifyPlayer=False)
        real_write = S.set_rows
        try:
            if cross:
                S.set_rows = crossed(real_write, cross[0], cross[1])
            elif dead_row:
                S.set_rows = dead(real_write, dead_row)
            else:
                S.set_rows(t, **{plant: val})
            try:
                chains[scene](t)
            finally:
                S.set_rows = real_write
                if not cross and not dead_row:
                    t2 = TestContext(s)
                    S.bind(t2)
                    S.set_rows(t2, **{plant: back})
            for c in t.components:
                print("%s %s %s" % (c.verdict, scene + "/" + c.name, str(c.detail or "")[:700]), flush=True)
        finally:
            # a direct run's settings writes are standalone writes: their deviation record is put back
            S.call(s, "jawa/mod_settings_field", action="revert")
        print("PLANTED %s" % (("crossed rows %s -> %s" % tuple(cross)) if cross else ("dead switch %s" % dead_row) if dead_row
                              else "%s=%s restored %s" % (plant, val, back)))


if __name__ == "__main__":
    main(sys.argv)
