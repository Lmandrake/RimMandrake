"""The live check of Ignition's painted smoke on the second-look grid (item
RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK). It loads a second-look save, reads the painted-smoke
fields before any tick, and captures each grid cell three times with no tick between: smoke on, smoke off (the
Mod Settings switch), smoke on again. smoke_paint_metrics.py then reads the pictures offline: the smoke's own share of each
pixel is the on picture against the off picture of the same frame and light.

    python.exe src\\RimMandrake\\Ignition\\northstar\\smoke_paint_check.py [--save NAME] [--cells A1,A2,...] [--play TICKS] [--real]

--play TICKS plays that many ticks after the at-load read and before the pictures (60 = one air step: what a build that
paints nothing at load shows once the air has stepped).

Seams are read on REAL frames too (--real): jawa/artboard_capture draws a false straight line on some 17-cell section
borders that the game's own frame does not show, and it ignores runtime render-queue changes (measured 2026-12-05 on
ArchSmall: a step of 11.5 at map x 17 in the capture, 2.2 in the real frame at the same zoom). With --real the camera is
centred on each border cell in REAL_BORDERS and jawa/take_screenshot saves the game's frame (Screenshots folder).

Prints AT_LOAD (smokeHead and smokeMaterial 1, 3 and 6 cells downwind of each source, read right after the load),
QUEUE (the smoke materials' shader and render queue), one SHOT line per picture and RUN <folder>. Not a scene of any bar:
the bars are decided by the mod's test table; this is the debugging script of the six second-look staging faults.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "Utils"))
import common as K  # noqa: E402
import second_look_grid as G  # noqa: E402

SETTINGS = "RimMandrake.Ignition.RM_IgnitionSettings"
SWITCH = "smokeAndVentilationEnabled"
ZOOM = 24
REAL_BORDERS = ((17, 121), (34, 121), (17, 168))   # map x on a section border, z in a plume (A2 twice, A1)
REAL_ROOT_SIZE = 27                                 # about 24 pixels per cell on a 1310-pixel-high frame


def _v(x):
    return getattr(x, "v", None) if getattr(x, "state", "") == "ok" else None


def fields(s, cells):
    out = {}
    for cid, _c, kind, (x0, z0, _w, _h) in G.cells():
        if cid not in cells:
            continue
        sx, sz = G.SOURCE[kind]
        pts = [(x0 + sx + d, z0 + sz) for d in (1, 3, 6)]
        hv = s.read_many(reads=[("map", K.S.mp("smokeHead", p)) for p in pts])
        mv = s.read_many(reads=[("map", K.S.mp("smokeMaterial", p)) for p in pts])
        out[cid] = {"head": [None if _v(x) is None else round(float(_v(x)), 3) for x in hv], "mat": [_v(x) for x in mv]}
    return out


def main():
    import scene
    args = sys.argv[1:]
    save = "IGNITION_0.1.0_SECOND_LOOK"
    cells = [c[0] for c in G.cells()]
    if "--save" in args:
        save = args[args.index("--save") + 1]
    if "--cells" in args:
        cells = args[args.index("--cells") + 1].split(",")
    con = K.standard_contract("Ignition painted smoke: at-load fields and on/off captures (debugging script, no bar)", ["corner_chunk"], ticks=1)
    log = {"save": save}
    with scene.open("ArchSmall" if not scene.LAUNCH.get("game") else scene.LAUNCH["game"], contract=con,
                    needs={"mods": [K.S.MOD], "map": save, "calm": "standard"}) as s:
        log["at_load"] = fields(s, cells)
        print("AT_LOAD %s" % json.dumps(log["at_load"]), flush=True)
        if "--play" in args:
            K.play(s, int(args[args.index("--play") + 1]))
            log["played"] = int(args[args.index("--play") + 1])
        s.stage(station=(0, 0, 3, 3), things={"corner_chunk": dict(thing="Wall", at=(1, 2), stuff="BlocksGranite", faction="none")})
        log["queue"] = str(s.raw("jawa/material_queue", nameContains="RM_IgnitionSmoke"))[:1500]
        print("QUEUE %s" % log["queue"][:600], flush=True)
        log["shots"] = {}
        rects = {cid: rect for cid, _c, _k, rect in G.cells() if cid in cells}
        got = s.raw("jawa/mod_settings_field", typeName=SETTINGS, action="get", field=SWITCH)
        got = getattr(got, "v", got)
        prior = str(got.get("value", "True")) if isinstance(got, dict) else "True"
        try:
            for phase, on in (("on", True), ("off", False), ("on2", True)):
                s.raw("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=SWITCH, value="true" if on else "false", driver=s.id)
                for cid, rect in rects.items():
                    sh = s.shot(rect=rect, name="%s_%s" % (cid, phase), zoom=ZOOM)
                    log["shots"]["%s_%s" % (cid, phase)] = str(getattr(sh, "path", sh))
                    print("SHOT %s_%s %s" % (cid, phase, log["shots"]["%s_%s" % (cid, phase)]), flush=True)
        finally:
            # the switch goes back to the value it had before this script, on every exit path
            s.raw("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=SWITCH, value=prior.lower(), driver=s.id)
        if "--real" in args:
            import time
            log["real"] = {}
            s.raw("rimworld/set_camera_zoom", rootSize=REAL_ROOT_SIZE)
            for x, z in REAL_BORDERS:
                s.raw("rimworld/jump_camera_to_cell", x=x, z=z)
                time.sleep(1.5)
                name = "smoke_real_%d_%d" % (x, z)
                r = s.raw("jawa/take_screenshot", fileName=name)
                log["real"]["%d_%d" % (x, z)] = str(getattr(r, "v", r))[:300]
                print("REAL %d %d %s" % (x, z, name), flush=True)
                time.sleep(2.0)
        log["clock"] = str(s.raw("jawa/time_clock"))[:300]
        folder = s.run_dir
    with open(os.path.join(folder, "smoke_paint_check.json"), "w", encoding="utf-8") as f:
        json.dump(log, f, indent=1, default=str)
    print("RUN %s" % folder)


if __name__ == "__main__":
    main()
