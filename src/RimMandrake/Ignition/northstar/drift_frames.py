"""Load Ignition's smoke-drift look save (drift_look.py) and take frames of its two rows while the game runs, for a
fresh judge to read whether the smoke drifts and slowly changes (item
RIMMANDRAKE_MAKE_IGNITION_SMOKE_DRIFT_AND_SIGN_THE_SKY_PALL). The save is never written again. Not a test of any bar (raw
calls: EXPLORED).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\northstar\\drift_frames.py --game ArchBig

Prints FRAME <row> +<ticks> <path> per frame and LOG <path>.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
sys.path.insert(0, HERE)
import common as K  # noqa: E402
import drift_look as D  # noqa: E402

FRAMES = (0, 20, 40, 60, 120, 240, 480)   # ticks after the load: 20-tick steps (a third of a second at speed 1) show the
                                          # smooth pan, the later ones show the slow change of the whole plume


def main():
    import scene
    game = scene.LAUNCH.get("game") or "ArchBig"
    con = K.standard_contract("Ignition smoke-drift look: frames of the saved column while it runs (a look, no bar)",
                              ["corner_chunk"], ticks=1)
    log = {"frames": {}}
    with scene.open(game, contract=con, needs={"mods": [K.S.MOD], "map": D.SAVE, "calm": "standard"}) as s:
        s.stage(station=(0, 0, 3, 3), things={"corner_chunk": dict(thing="Wall", at=(1, 2), stuff="BlocksGranite", faction="none")})
        log["sky"] = D.sky(s)
        print("SKY %s" % json.dumps(log["sky"], default=str)[:400], flush=True)
        done = 0
        for t in FRAMES:
            if t > done:
                K.play(s, t - done)
                done = t
            for row in ("grass", "tar"):
                p = str(getattr(s.shot(rect=D.rect(row), name="f%04d_%s" % (t, row), zoom=D.ZOOM), "path", ""))
                log["frames"].setdefault(row, []).append({"tick": t, "path": p})
                print("FRAME %s +%d %s" % (row, t, p), flush=True)
        log["cost"] = D.scalars(s, D.PAINT)
        folder = s.run_dir
    with open(os.path.join(folder, "drift_frames.json"), "w", encoding="utf-8") as f:
        json.dump(log, f, indent=1, default=str)
    print("LOG %s" % os.path.join(folder, "drift_frames.json"))


if __name__ == "__main__":
    main()
