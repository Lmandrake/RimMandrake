"""Stage Ignition's smoke-drift look save (item RIMMANDRAKE_MAKE_IGNITION_SMOKE_DRIFT_AND_SIGN_THE_SKY_PALL): one column
on the dense stage map at midday, the smoke as the mod now ships it (grass and ordinary fire smoke 0.47 grey, tar smoke
near-black at every density), a broad grass fire row and a tar smoke row side by side (one above the other), a steady
wind toward +x. Not a test of any bar: its raw calls stamp the run EXPLORED.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\northstar\\drift_look.py --game ArchBig

Prints READING lines (plume reach), SKY (palDensity, skyRedness, the active conditions: RM_SmokySky is the sign), COST
(the paint's rebuild cost fields), MOTION lines (picture pairs: two at one paused tick, two GAP ticks apart, with the paint
rebuild count on each side, for drift_look_diff.py), SAVED and LOG.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
sys.path.insert(0, HERE)
import common as K  # noqa: E402
import dense  # noqa: E402
import second_look_grid as G  # noqa: E402  (the station layouts of the second look; one column of them here)
import second_look_stage as ST  # noqa: E402

SAVE = "IGNITION_SMOKE_DRIFT_LOOK"
X0 = 70                                               # the middle column of the second look (B): away from the map edge
ROWS = (("grass", "broad", 100), ("tar", "tar", 52))  # row id, second-look kind, station z
W, H = G.WIDTH, G.HEIGHT
TITLE = {"grass": "Grass fire smoke (broad grass fire, lit on its west edge): mid grey, as shipped",
         "tar": "Tar smoke (RM_IgnitionFixture_TarSmoke): near-black at every density, as shipped"}
SAMPLES = (700, 1000, 1300, 1600, 1900)
LONG_ENOUGH = 20                                      # as second_look_stage.py: a broad plume this long is long
GAP = 30                                              # ticks between the two moving pictures: half an air step (60 ticks),
                                                      # so most pairs fall inside one rebuild interval (checked by count)
ZOOM = 24
PAINT = ("paintRebuilds", "paintBlobVerts", "paintFlowVerts", "paintBlobMs", "paintFlowMs")


def _v(x):
    return getattr(x, "v", None) if getattr(x, "state", "") == "ok" else None


def rect(row):
    for rid, _k, z in ROWS:
        if rid == row:
            return (X0, z, W, H)
    raise KeyError(row)


def reach(s):
    out = {}
    for rid, kind, z in ROWS:
        sx, sz = G.SOURCE[kind]
        reads = [("map", K.S.mp("smokeHead", (X0 + sx + d, z + sz))) for d in range(1, G.PLUME_LEN + 1)]
        vals = [_v(r) for r in s.read_many(reads=reads)]
        n = 0
        for v in vals:
            if v is None or float(v) <= ST.VISIBLE:
                break
            n += 1
        out[rid] = {"reach": n, "head": [None if v is None else round(float(v), 3) for v in vals[:12]]}
    return out


def scalars(s, names):
    vals = s.read_many(reads=[("map", K.S.mp(n)) for n in names])
    return {n: _v(v) for n, v in zip(names, vals)}


def sky(s):
    got = scalars(s, ("palDensity", "skyRedness"))
    wg = s.raw("jawa/weather_get")
    conds = ST._find(wg if isinstance(wg, (dict, list)) else getattr(wg, "v", wg), "conditions")
    got["conditions"] = conds if conds is not None else str(wg)[:400]
    return got


def main():
    import scene
    game = scene.LAUNCH.get("game") or "ArchBig"
    con = K.standard_contract("Ignition smoke-drift look: one column, grass and tar smoke as shipped, at midday (a look "
                              "save, no bar)", ["grass_grass"], ticks=1)
    needs = {"mods": [K.S.MOD], "map": dense.dense_save(game), "calm": "standard"}
    log = {"rows": {}, "samples": {}, "motion": []}
    with scene.open(game, contract=con, needs=needs) as s:
        log["kill"] = str(s.raw("jawa/kill_hostiles"))[:300]
        log["weather"] = str(s.raw("jawa/weather_set", weather="Clear", lockWeather=True))[:300]
        log["midday"] = ST._set_midday(s)
        for rid, kind, z in ROWS:
            th = ST._things(rid, kind, rid == "grass")
            got = s.stage(station=rect(rid), things=th, terrain=ST._terrain(rid, kind))
            log["rows"][rid] = {"rect": rect(rid), "kind": kind, "made": len(dict(got or {}))}
            print("STAGED %s %s" % (rid, rect(rid)), flush=True)
        lx, lz, lw, lh = G.BROAD_LIGHT
        _x, gz, _w, _h = rect("grass")
        log["lit"] = str(s.raw("jawa/map_fire", action="start", rect="%d,%d,%d,%d" % (X0 + lx, gz + lz, lw, lh),
                               fireSize=1.0))[:300]
        done = 0
        for t in SAMPLES:
            K.play(s, t - done)
            done = t
            got = reach(s)
            log["samples"][t] = got
            print("READING +%d %s" % (t, json.dumps({k: v["reach"] for k, v in got.items()})), flush=True)
            if got["grass"]["reach"] >= LONG_ENOUGH:
                break
        log["sky"] = sky(s)
        print("SKY %s" % json.dumps(log["sky"], default=str)[:600], flush=True)
        log["cost_before"] = scalars(s, PAINT)
        # the motion pairs: a still pair (no tick between) and a moving pair (GAP ticks), each row, three tries
        for i in range(3):
            r0 = scalars(s, ("paintRebuilds",))["paintRebuilds"]
            a = {row: str(getattr(s.shot(rect=rect(row), name="m%d_%s_a" % (i, row), zoom=ZOOM), "path", "")) for row in ("grass", "tar")}
            b = {row: str(getattr(s.shot(rect=rect(row), name="m%d_%s_b" % (i, row), zoom=ZOOM), "path", "")) for row in ("grass", "tar")}
            K.play(s, GAP)
            r1 = scalars(s, ("paintRebuilds",))["paintRebuilds"]
            c = {row: str(getattr(s.shot(rect=rect(row), name="m%d_%s_c" % (i, row), zoom=ZOOM), "path", "")) for row in ("grass", "tar")}
            m = {"try": i, "rebuilds_before": r0, "rebuilds_after": r1, "gap": GAP, "still": [a, b], "moving": [b, c]}
            log["motion"].append(m)
            print("MOTION %s" % json.dumps(m), flush=True)
        log["cost_after"] = scalars(s, PAINT)
        print("COST %s -> %s" % (json.dumps(log["cost_before"]), json.dumps(log["cost_after"])), flush=True)
        signs, labels = [], []
        for rid, _k, z in ROWS:
            signs.append("%d|%d|SIGN %s|%s\\nWind: steady, toward the east (+x, to the right), strength 3.\\n"
                         "Unpause and watch: the smoke should drift right and slowly change shape." % (
                             X0 + 1, z + 41, rid, TITLE[rid]))
            labels.append("%d|%d|%s|%s|#ffffff|medium|drift_look" % (X0 + 30, z + 41, rid.upper() + " SMOKE",
                                                                     TITLE[rid].split(": ")[1]))
            for zz in (z + 4, z + 37):
                labels.append("%d|%d|WIND  --->  east|steady, strength 3|#9fd3ff|small|drift_look" % (X0 + 40, zz))
        log["signs_cleared"] = str(s.raw("jawa/review_sign", action="clear", prefix="SIGN "))[:200]
        log["labels_cleared"] = str(s.raw("jawa/review_label", action="clear", tag="drift_look"))[:200]
        log["signs"] = str(s.raw("jawa/review_sign", action="place", ops="\n".join(signs)))[:400]
        log["labels"] = str(s.raw("jawa/review_label", action="add", ops="\n".join(labels), tag="drift_look"))[:400]
        log["sky_at_save"] = sky(s)
        log["clock_saved"] = str(s.raw("jawa/time_clock"))[:300]
        s.raw("rimworld/save_game", saveName=SAVE)
        log["sidecar"] = str(s.raw("jawa/review_label", action="save_sidecar", saveName=SAVE))[:300]
        print("SAVED %s (paused) sky %s" % (SAVE, json.dumps(log["sky_at_save"], default=str)[:400]), flush=True)
        log["shots"] = {}
        for rid, _k, _z in ROWS:
            log["shots"][rid] = str(getattr(s.shot(rect=rect(rid), name="saved_%s" % rid, zoom=ZOOM), "path", ""))
            print("SHOT %s %s" % (rid, log["shots"][rid]), flush=True)
        log["shots"]["column"] = str(getattr(s.shot(rect=(X0 - 4, 48, W + 8, 100), name="saved_column", zoom=12), "path", ""))
        folder = s.run_dir
    with open(os.path.join(folder, "drift_look.json"), "w", encoding="utf-8") as f:
        json.dump(log, f, indent=1, default=str)
    print("LOG %s" % os.path.join(folder, "drift_look.json"))


if __name__ == "__main__":
    main()
