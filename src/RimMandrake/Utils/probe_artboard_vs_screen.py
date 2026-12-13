"""Live probe (acceptance test of RIMMANDRAKE_MATCH_ARTBOARD_CAPTURE_GAME_FRAME_DRAW_ORDER): does the off-screen capture
(jawa/artboard_capture) show what the game's own frame shows, over a glowing blast on shaded ground?

The fault (in-game visit 2 of ExplosiveKnockback 0.3.0, design/concepts/ExplosiveKnockback/version/in_game/visit_2/evidence/
canopy_*.png): Creature Behaviors (in Baroque Biomes) darkens each cell under a tree crown with a flat quad (SimpleSolidColor,
queue 2901; colour 0, 0.03, 0.02 at alpha 0.16) and keeps it up to 2000 ticks after the trees go. The game's frame draws that
tint under an additive glow (MoteGlow, queue 3151), but the capture drew it over the glow as hard grey cell squares: one IED
blast read 0.0% flat grey in the game's frame and 10.8% in the capture. The same capture drew a screen-distortion fleck
(MoteLargeDistortionWave) with the main screen's image, drew dirt flecks (Mote, queue 3000, altitude MoteOverhead) over the
glow where the game draws them under it, and drew no wall sun shadow: it seems to order by altitude, not render queue.

The scene: on the loaded map (paused), N sites in a row at z. Each is 13 x 13 cells cleared and laid with Soil, with a 3 x 3
grove of grown trees. After 2001 ticks (one shade recompute) each grove is cleared, an IED (TrapIED_HighExplosive) is set off
at the centre (jawa/damage, Crush 200), and its 9 x 9 cells are read twice on the same paused tick: cut from the game's own
screenshot (jawa/take_screenshot, the camera on the site) and captured (jawa/artboard_capture, 64 px a cell).
Reading, per site: the share of flat light-grey pixels in each picture (each channel 195 to 225, within 6 of each other).
A site where either picture shows under 20% near-white pixels showed no flash: could not look.
Exit 0 when every site's capture is within 0.3 points of its game frame (the capture shows what a player sees); 1 when a
capture reads 2% or more while its game frame reads under 0.3% (the fault); 2 could not look, or between.
Readings on 2026-12-13 (Steve2): target texture, game frame 0.02, 0.04, 0.04% and capture 10.84, 10.89, 10.85% (exit 1);
target frame (the camera moved onto the rect, the game's own end-of-frame render read): game frame 0.01-0.03%, capture
0.00-0.01% (exit 0). So the fault is the off-screen cam.Render() into a RenderTexture; an HDR target did not change it
(the camera is not HDR) and a mid-frame backbuffer read is unreadable (all 0).

Run from the repo root with python.exe, game paused on a map:
    python.exe src\\RimMandrake\\Utils\\probe_artboard_vs_screen.py --out D:\\RimTest\\data\\scratch\\artboard_vs_screen --z 140
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SAME, FAULT, CLEAN, WHITE_MIN = 0.003, 0.02, 0.003, 0.20
SCREEN_WAIT = 10.0      # seconds for the engine's screenshot to reach the disk (it lands a frame or two after the call)


def shares(img):
    """-> (flat light-grey share, near-white share) of an image's pixels."""
    import numpy as np
    a = np.asarray(img.convert("RGB"), dtype=np.int16)
    lo, hi = a.min(axis=2), a.max(axis=2)
    return float(((lo >= 195) & (hi <= 225) & (hi - lo <= 6)).mean()), float((lo > 240).mean())


def local(path):
    """-> a Windows path as this Python can open it (a WSL Python reads D:\\x as /mnt/d/x; Windows Python as it is)."""
    if path and os.name != "nt" and len(path) > 2 and path[1] == ":":
        return "/mnt/%s/%s" % (path[0].lower(), path[3:].replace("\\", "/"))
    return path


def screen_cut(rb, cx, cz, name, Image):
    """-> the 9 x 9 cells round (cx, cz) cut from the game's own frame (the camera is on the cell), or a could-not-look str."""
    cam = rb.call("rimworld/get_camera_state", {}) or {}
    r = rb.call("jawa/take_screenshot", {"fileName": name}) or {}
    path, root = local(r.get("filePath")), cam.get("rootSize")
    if not path or not root or not cam.get("mapPosition"):
        return "no screenshot path or camera"
    end = time.time() + SCREEN_WAIT
    while time.time() < end and not os.path.isfile(path):
        time.sleep(0.25)
    time.sleep(0.5)             # the engine may still be writing the file
    if not os.path.isfile(path):
        return "the screenshot did not land in %.0f s" % SCREEN_WAIT
    im = Image.open(path)
    W, H = im.size
    ppc = H / (2.0 * float(root))                       # the camera's rootSize is half the view's height in cells
    mx, mz = cam["mapPosition"]["x"] + 0.5, cam["mapPosition"]["z"] + 0.5
    left, top = W / 2.0 + (cx - 4 - mx) * ppc, H / 2.0 - (cz + 5 - mz) * ppc
    cut = im.crop((round(left), round(top), round(left + 9 * ppc), round(top + 9 * ppc)))
    cut.load()
    im.close()
    os.remove(path)
    return cut


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="picture path prefix (Windows path)")
    ap.add_argument("--z", type=int, default=140)
    ap.add_argument("--x", type=int, default=30)
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--target", choices=("texture", "frame"), default="texture",
                    help="the capture's target: texture (its off-screen render, the fault) or frame (the game's own render)")
    a = ap.parse_args(argv)
    from PIL import Image
    from rimbridge_client import RimBridge, resolve_endpoint
    host, port, token = resolve_endpoint()
    sites, results = [(a.x + 14 * i, a.z) for i in range(a.n)], []
    with RimBridge(host, port, token) as rb:
        grown = []
        for cx, cz in sites:
            rb.call("jawa/destroy_batch", {"rects": "%d,%d,13,13" % (cx - 6, cz - 6), "categories": "Plant,Filth,Item"})
            rb.call("jawa/set_terrain_batch", {"ops": "Soil:%d,%d,13,13" % (cx - 6, cz - 6), "refresh": True})
            pl = rb.call("jawa/set_plants", {"ops": "Plant_TreeOak:%d,%d,3,3" % (cx - 1, cz - 1), "growth": 1.0}) or {}
            grown.append((pl.get("planted") or 0) >= 5)
        rb.call("jawa/safe_advance", {"ticks": 2001})
        for (cx, cz), ok in zip(sites, grown):
            if not ok:
                print("COULD NOT LOOK site %d,%d: the grove was not planted" % (cx, cz))
                continue
            rb.call("jawa/set_plants", {"ops": "CLEAR:%d,%d,13,13" % (cx - 6, cz - 6)})
            rb.call("rimworld/jump_camera_to_cell", {"x": cx, "z": cz})
            sp = rb.call("rimworld/spawn_thing", {"defName": "TrapIED_HighExplosive", "x": cx, "z": cz}) or {}
            tid = (sp.get("thingId") or "").replace("Thing_", "")
            if tid:
                rb.call("jawa/damage", {"thingId": tid, "damageDef": "Crush", "amount": 200.0})
            screen = screen_cut(rb, cx, cz, "probe_artboard_vs_screen_%d" % cx, Image)
            away_x = cx + 15 if cx < 100 else cx - 15
            rb.call("rimworld/jump_camera_to_cell", {"x": away_x, "z": cz})
            before = rb.call("rimworld/get_camera_state", {}) or {}
            path = "%s_%d.png" % (a.out, cx)
            shot = rb.call("jawa/artboard_capture", {"x": cx - 4, "z": cz - 4, "w": 9, "h": 9, "ppc": 64, "frames": 4,
                                                      "path": path, "timeoutMs": 60000, "target": a.target}) or {}
            after = rb.call("rimworld/get_camera_state", {}) or {}
            rb.call("jawa/safe_advance", {"ticks": 300})
            if isinstance(screen, str) or not shot.get("success") or not os.path.exists(local(path)):
                print("COULD NOT LOOK site %d,%d: %s" % (cx, cz, screen if isinstance(screen, str) else "capture refused"))
                continue
            bpos, apos = before.get("mapPosition") or {}, after.get("mapPosition") or {}
            broot, aroot = before.get("rootSize"), after.get("rootSize")
            if (bpos.get("x") != apos.get("x") or bpos.get("z") != apos.get("z")
                    or broot is None or aroot is None or abs(float(broot) - float(aroot)) > 1e-3):
                print("MISMATCH site %d,%d: camera not restored (before=%r root=%r, after=%r root=%r)"
                      % (cx, cz, bpos, broot, apos, aroot))
                return 1
            screen.save(local("%s_%d_screen.png" % (a.out, cx)))
            sg, sw = shares(screen)
            with Image.open(local(path)) as cap_img:
                cg, cw = shares(cap_img)
            if sw < WHITE_MIN:
                print("COULD NOT LOOK site %d,%d: the game's frame shows no flash (near-white %.0f%%)" % (cx, cz, 100 * sw))
                continue
            if cw < WHITE_MIN:
                print("COULD NOT LOOK site %d,%d: the capture shows no flash (near-white %.0f%%)" % (cx, cz, 100 * cw))
                continue
            results.append((sg, cg))
            print("site %d,%d: flat grey in the game's frame %.2f%%, in the capture %.2f%%" % (cx, cz, 100 * sg, 100 * cg))
    if not results:
        print("COULD NOT LOOK: no site read")
        return 2
    if any(cg >= FAULT and sg < CLEAN for sg, cg in results):
        print("MISMATCH: the capture shows grey over the blast that the game's frame does not")
        return 1
    if len(results) < len(sites):
        print("COULD NOT LOOK: only %d/%d sites read" % (len(results), len(sites)))
        return 2
    if all(abs(cg - sg) <= SAME for sg, cg in results):
        print("MATCH: the capture shows what the game's frame shows")
        return 0
    print("UNDECIDED: the two pictures differ by less than the fault and more than the match band")
    return 2


if __name__ == "__main__":
    sys.exit(main())
