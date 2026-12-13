"""Live check: the flash of a blast that destroys a building shows as light, never under flat grey dust (bar
blast_show_fire_and_flash).

The fault it reads (in-game visit 2 of 0.3.0, art judge record visit_2/evidence/art_judge_sc_blast_show_2.md): a destroyed
building throws the game's white dust puffs (Building.DoDestroyEffects -> DustPuffThick, alpha-blended, layer MoteOverhead).
With our additive flash and fireball on that same layer, the dust was drawn over the white-hot flash as flat light-grey
sheets (RGB about 214, three channels within a few points). sc_blast_show's ied_soil frame was 43% such grey; every shell
pad (no building destroyed) 0%. An IED trap is a building, so its blast shows the fault whenever the dust lands over the
flash.

The scene: on the loaded map (paused, any map), N IED traps (TrapIED_HighExplosive) in a row at z, each on 13x13 cells
cleared of plants, filth and items; each is set off (jawa/damage, Crush 200) and its 9x9 cells are captured at once
(jawa/artboard_capture, 64 px a cell), then 300 ticks pass.
Reading, per blast: the share of flat light-grey pixels (each channel 195 to 225, channels within 6 of each other).
A blast with less than 20% near-white pixels (each channel above 240) showed no flash: UNMEASURED (could not look).
PASS when every blast's grey share is at most 0.3%; FAIL when any is 2% or more; between, UNDECIDED (a look decides).
Readings on the parent build (dust over the flash), 2026-12-13 on Steve2: 13.9%, 5.2%, 2.5%, 4.9%, 3.7%, 2.0% and 0.1%.
Exit 0 PASS, 1 FAIL, 2 UNMEASURED or UNDECIDED.

Creature Behaviors (in Baroque Biomes) darkens each cell under a tree crown with a flat quad (colour 0, 0.03, 0.02 at alpha
0.16: white reads 214), and its shade grid recomputes only every 2000 ticks, so cells this check clears keep the tint. The
game's own frame draws the tint under the flash, but jawa/artboard_capture draws it over the glow as hard grey cell squares
that this reading counts as dust: visit 2 of 0.3.0 read 0.39 to 0.98% on blasts next to giant plants, and look 10 found only
that tint (visit_2/evidence/art_judge_ied_flash_dust_10.md; game frame against capture: visit_2/evidence/canopy_*.png). The
check holds the tint off for its run and puts it back on every exit, as scene_blast_show.py does.
The red side of the reading is the run on the parent build above (dust over the flash). Turning our fire and flash off is
no plant: the capture then draws no flash at all (near-white 0 to 8% on ten blasts, UNMEASURED; visit_2/evidence/
ied_flash_dust_tinthold_plant.txt).

Run from the repo root with python.exe, game paused on a map:
    python.exe src\\RimMandrake\\ExplosiveKnockback\\proof\\ied_flash_dust.py --out D:\\RimTest\\data\\scratch\\ied_dust --z 110
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Utils"))

PASS_MAX, FAIL_MIN, WHITE_MIN = 0.003, 0.02, 0.20
TINT = ("RimMandrake.CreatureBehaviors.RM_CreatureBehaviorsSettings", "canopyGroundTint")


def shares(img):
    """-> (flat light-grey share, near-white share) of an image's pixels."""
    import numpy as np
    a = np.asarray(img.convert("RGB"), dtype=np.int16)
    lo, hi = a.min(axis=2), a.max(axis=2)
    grey = (lo >= 195) & (hi <= 225) & (hi - lo <= 6)
    white = lo > 240
    return float(grey.mean()), float(white.mean())


def verdict(readings):
    """readings: [(grey, white)] per blast -> (exit code, text)."""
    if not readings:
        return 2, "no blast read"
    if any(w < WHITE_MIN for _g, w in readings):
        return 2, "a blast showed no flash (near-white %s): could not look" % ["%.0f%%" % (100 * w) for _g, w in readings]
    worst = max(g for g, _w in readings)
    text = "flat-grey share per blast %s, worst %.2f%%" % (["%.2f%%" % (100 * g) for g, _w in readings], 100 * worst)
    if worst <= PASS_MAX:
        return 0, text
    if worst >= FAIL_MIN:
        return 1, text
    return 2, text + " (UNDECIDED: a look decides)"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="picture path prefix (Windows path)")
    ap.add_argument("--z", type=int, default=110, help="the row's cell z")
    ap.add_argument("--x", type=int, default=30, help="the first trap's cell x")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--explosive", default="TrapIED_HighExplosive", help="a probe may set off another explosive")
    a = ap.parse_args(argv)
    from PIL import Image
    from rimbridge_client import RimBridge, resolve_endpoint
    host, port, token = resolve_endpoint()
    readings = []
    with RimBridge(host, port, token) as rb:
        holds = [TINT]
        prior = {}
        try:
            for type_name, field in holds:
                got = rb.call("jawa/mod_settings_field", {"typeName": type_name, "action": "get", "field": field}) or {}
                if not got.get("success"):
                    print("VERDICT UNMEASURED: could not read %s.%s (%s)" % (type_name, field, got.get("message")))
                    return 2
                prior[(type_name, field)] = got.get("value")
                put = rb.call("jawa/mod_settings_field", {"typeName": type_name, "action": "set", "field": field,
                                                          "value": "False"}) or {}
                if not put.get("success"):
                    print("VERDICT UNMEASURED: could not hold %s.%s off (%s)" % (type_name, field, put.get("message")))
                    return 2
                print("INFO held off for the run: %s.%s (was %s)" % (type_name, field, prior[(type_name, field)]))
            blasts(rb, a, readings, Image)
        finally:
            for (type_name, field), value in prior.items():
                rb.call("jawa/mod_settings_field", {"typeName": type_name, "action": "set", "field": field, "value": str(value)})
    rc, text = verdict(readings)
    if len(readings) < a.n and rc != 1:
        rc, text = 2, text + "; %d of %d blasts read" % (len(readings), a.n)
    print("VERDICT %s: %s" % ({0: "PASS", 1: "FAIL", 2: "UNMEASURED"}[rc], text))
    return rc


def blasts(rb, a, readings, Image):
    """Set off a.n traps in a row, capture each at the blast, and append its (grey, white) shares to readings."""
    for i in range(a.n):
        cx, cz = a.x + 14 * i, a.z
        clear = rb.call("jawa/destroy_batch", {"rects": "%d,%d,13,13" % (cx - 6, cz - 6), "categories": "Plant,Filth,Item"})
        if not (clear or {}).get("success"):
            print("UNMEASURED blast %d: the site was not cleared (%s)" % (i, (clear or {}).get("message")))
            continue
        rb.call("jawa/safe_advance", {"ticks": 60})
        rb.call("rimworld/jump_camera_to_cell", {"x": cx, "z": cz})
        sp = rb.call("rimworld/spawn_thing", {"defName": a.explosive, "x": cx, "z": cz}) or {}
        tid = (sp.get("thingId") or "").replace("Thing_", "")
        dm = rb.call("jawa/damage", {"thingId": tid, "damageDef": "Crush", "amount": 200.0}) if tid else {}
        path = "%s_%d.png" % (a.out, i)
        shot = rb.call("jawa/artboard_capture", {"x": cx - 4, "z": cz - 4, "w": 9, "h": 9, "ppc": 64, "frames": 4,
                                                  "path": path, "timeoutMs": 60000}) or {}
        rb.call("jawa/safe_advance", {"ticks": 300})
        if not (tid and (dm or {}).get("targetsHit") and shot.get("success")):
            print("UNMEASURED blast %d: spawn, blast or capture refused (spawn %s, damage %s, shot %s)" % (
                i, sp.get("success"), (dm or {}).get("message"), shot.get("message") or shot.get("success")))
            continue
        local = path
        if not os.path.exists(local) and len(path) > 2 and path[1] == ":":
            local = "/mnt/%s/%s" % (path[0].lower(), path[3:].replace("\\", "/"))
        g, w = shares(Image.open(local))
        readings.append((g, w))
        print("blast %d at %d,%d: flat grey %.2f%%, near white %.0f%%; shot %s" % (i, cx, cz, 100 * g, 100 * w, path))


if __name__ == "__main__":
    sys.exit(main())
