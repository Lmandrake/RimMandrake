"""Judge state for the weather half of the plumes bar on Ignition's second-look grid (item
RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK). The fresh judge of c49f97935b7d (sealed REFUSE,
2026-12-05 09:53Z) passed the fire smoke of column A and refused because no cell shows weather smoke. This loads the
second-look save, places one RM_IgnitionFixture_WeatherBank (a declared weather bank, 5 cells across) in the empty east
part of cell A4, and plays 900 ticks (15 air steps) under the steady east wind, so a bank drifts east beside the
campfire room. It does NOT save: the owner's save keeps its three colour columns as staged (playing on would let fresh
smoke repaint them). Leave the game as it is for judge_beside (scene sc_second_look_smoke).

    python.exe src\\RimMandrake\\Ignition\\northstar\\second_look_weather.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
sys.path.insert(0, HERE)
import common as K  # noqa: E402

SAVE = "IGNITION_0.1.0_SECOND_LOOK"
BANK = (30, 26)          # cell A4 is x 4..63, z 4..47; the campfire room is x 10..16, z 22..28
PLAY = 900


def main():
    import scene
    con = K.standard_contract("Ignition second-look grid: a weather bank in A4 for the judge (no save, no bar)", ["bank"], ticks=PLAY)
    with scene.open("ArchSmall", contract=con, needs={"mods": [K.S.MOD], "map": SAVE, "calm": "standard"}) as s:
        # `at` is local to the station (26, 22): the bank stands at map BANK
        s.stage(station=(26, 22, 10, 10), things={"bank": dict(thing="RM_IgnitionFixture_WeatherBank", at=(BANK[0] - 26, BANK[1] - 22))})
        K.play(s, PLAY)
        reads = s.read_many(reads=[("map", K.S.mp("smokeHead", (BANK[0] + d, BANK[1]))) for d in (1, 5, 10, 20)])
        mats = s.read_many(reads=[("map", K.S.mp("smokeMaterial", (BANK[0] + d, BANK[1]))) for d in (1, 5, 10, 20)])
        out = {"head": [getattr(r, "v", None) for r in reads], "mat": [getattr(r, "v", None) for r in mats]}
        print("WEATHER %s" % json.dumps(out, default=str), flush=True)
        sh = s.shot(rect=(4, 4, 60, 44), name="A4_weather", zoom=24)
        print("SHOT %s" % getattr(sh, "path", sh), flush=True)


if __name__ == "__main__":
    main()
