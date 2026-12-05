"""Load Ignition's second-look save (after second_look_recolor.py), mark each cell (an in-save sign and floating labels
with the wind), save it again on the same tick, and capture every cell as the owner sees it: the paused, freshly loaded
save (since RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK the mod paints its smoke at load; before
it, nothing showed until the first air step). Item RIMMANDRAKE_STAGE_IGNITION_MIDDAY_SAVE_FOR_HIS_SECOND_LOOK. Not a test
of any bar (raw calls: EXPLORED).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\northstar\\second_look_capture.py --game ArchSmall

Prints AT_LOAD (the painted-smoke fields right after the load, before any tick), SAVED, one SHOT line per picture and
LOG <path>. The pictures are taken with no tick played (what the paused save shows when he loads it).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
sys.path.insert(0, HERE)
import common as K  # noqa: E402
import second_look_grid as G  # noqa: E402

SAVE = "IGNITION_0.1.0_SECOND_LOOK"
ZOOM = 24


def _v(x):
    return getattr(x, "v", None) if getattr(x, "state", "") == "ok" else None


def fields(s):
    """-> {cell id: {head: [smokeHead x1..x8 east of the source], mat: [smokeMaterial ...]}}."""
    out = {}
    for cid, _c, kind, (x0, z0, _w, _h) in G.cells():
        sx, sz = G.SOURCE[kind]
        pts = [(x0 + sx + d, z0 + sz) for d in (1, 3, 6, 10, 15, 20)]
        try:
            hv = s.read_many(reads=[("map", K.S.mp("smokeHead", p)) for p in pts])
            mv = s.read_many(reads=[("map", K.S.mp("smokeMaterial", p)) for p in pts])
            out[cid] = {"head": [_v(x) if _v(x) is None else round(float(_v(x)), 3) for x in hv], "mat": [_v(x) for x in mv]}
        except Exception as e:
            out[cid] = "unread: %s" % e
    return out


def marks():
    """-> (sign ops, label ops): one sign per cell, a title label and two wind arrows per cell."""
    signs, labels = [], []
    for cid, col, kind, (x0, z0, _w, _h) in G.cells():
        title = "%s %s" % (cid, G.ROW_TITLE[kind].split(" (")[0])
        signs.append("%d|%d|SIGN %s|%s\\n%s\\nWind: steady, toward the east (+x, to the right), strength 3.\\n"
                     "The plume should leave the fire to the right and thin out." % (
                         x0 + 1, z0 + 41, title, G.ROW_TITLE[kind], G.COL_TITLE[col]))
        labels.append("%d|%d|%s|%s|#ffffff|medium|second_look" % (x0 + 30, z0 + 41, title, G.COL_TITLE[col]))
        for zz in (z0 + 4, z0 + 37):
            labels.append("%d|%d|WIND  --->  east|steady, strength 3|#9fd3ff|small|second_look" % (x0 + 40, zz))
    return "\n".join(signs), "\n".join(labels)


def main():
    import scene
    game = scene.LAUNCH.get("game") or "ArchSmall"
    # the contract needs one staged anchor: a granite wall cell in the map corner, outside every station
    con = K.standard_contract("Ignition second-look grid: load, mark and capture (a look save, no bar)", ["corner_chunk"], ticks=1)
    log = {}
    with scene.open(game, contract=con, needs={"mods": [K.S.MOD], "map": SAVE, "calm": "standard"}) as s:
        log["at_load"] = fields(s)
        s.stage(station=(0, 0, 3, 3), things={"corner_chunk": dict(thing="Wall", at=(1, 2), stuff="BlocksGranite", faction="none")})
        print("AT_LOAD %s" % json.dumps({k: (v["head"][:3] if isinstance(v, dict) else v) for k, v in log["at_load"].items()}), flush=True)
        log["shot_at_load"] = str(getattr(s.shot(rect=(4, 100, 60, 44), name="A2_at_load_before_any_tick", zoom=ZOOM), "path", ""))
        log["kill"] = str(s.raw("jawa/kill_hostiles"))[:300]
        sign_ops, label_ops = marks()
        # again-safe: a second run on a save that already holds the marks replaces them
        log["signs_cleared"] = str(s.raw("jawa/review_sign", action="clear", prefix="SIGN "))[:300]
        log["labels_cleared"] = str(s.raw("jawa/review_label", action="clear", tag="second_look"))[:300]
        log["signs"] = str(s.raw("jawa/review_sign", action="place", ops=sign_ops))[:600]
        log["labels"] = str(s.raw("jawa/review_label", action="add", ops=label_ops, tag="second_look"))[:600]
        log["clock_saved"] = str(s.raw("jawa/time_clock"))[:300]
        s.raw("rimworld/save_game", saveName=SAVE)
        log["sidecar"] = str(s.raw("jawa/review_label", action="save_sidecar", saveName=SAVE))[:400]
        print("SAVED %s (the loaded state, no tick played, signs and labels added)" % SAVE, flush=True)
        log["after_save"] = fields(s)
        print("AFTER_SAVE %s" % json.dumps({k: (v["head"][:3] if isinstance(v, dict) else v) for k, v in log["after_save"].items()}), flush=True)
        log["shots"] = {}
        for cid, _c, _k, rect in G.cells():
            sh = s.shot(rect=rect, name=cid, zoom=ZOOM)
            log["shots"][cid] = str(getattr(sh, "path", sh))
            print("SHOT %s %s" % (cid, log["shots"][cid]), flush=True)
        sh = s.shot(rect=(0, 0, G.MAP_SIZE, G.MAP_SIZE), name="overview", zoom=8)
        log["shots"]["overview"] = str(getattr(sh, "path", sh))
        log["weather"] = str(s.raw("jawa/weather_get"))[:300]
        log["clock_shot"] = str(s.raw("jawa/time_clock"))[:300]
        folder = s.run_dir
    with open(os.path.join(folder, "second_look_capture.json"), "w", encoding="utf-8") as f:
        json.dump(log, f, indent=1, default=str)
    print("LOG %s" % os.path.join(folder, "second_look_capture.json"))


if __name__ == "__main__":
    main()
