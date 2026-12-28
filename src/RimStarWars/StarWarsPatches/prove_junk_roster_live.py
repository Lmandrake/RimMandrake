"""prove_junk_roster_live.py -- FASCINATING_WORLD_JUNK_1 clauses A1 and A2, read-only against the running game.

A1, the map: on the current map (made fresh on this build by the lane's quicktest), `jawa/list_things` over the whole
map for every def that junk_roster.json names (kept, cut or re-texted). The clause holds when
  * no def that the roster cuts stands on the map,
  * every junk def found is in a kept kind (and no Ancient* building of a def that the roster does not name stands), and
  * no found junk thing's in-game label says car, truck, tank, jeep or APC (the player's screen).
A map with fewer than MIN_JUNK junk things decides nothing: that is UNMEASURED, never a PASS (the sanity floor).

A2, the Fall Line: `jawa/static_call` FallLineOldJunk.Report must read junkDensityFactor=0, preventStepListed=True and
noOldJunk=True. Also: no Player.log line names an AncientJunk_Roster patch failure.

S1, the look (decides nothing; a judge looks): up to SHOTS captures at play zoom (about 32 px per cell, art_judge_brief.md
B2), each of the SHOT_W x SHOT_H cell window that holds the most wrecks no earlier window holds, with the measured px per
cell and the defs in view. S1 clears the plants of each window and CANOPY_MARGIN around it first, so no canopy hides a
wreck (it changes the lane's throwaway map; run it after A1).
A1's reading also carries the game version (jawa/running_mods) and the junk defs the map showed, for junk_live_seen.json.

    python.exe src/RimStarWars/StarWarsPatches/prove_junk_roster_live.py [A1|A2|S1]   (no argument: A1 and A2)
    python3 src/RimStarWars/StarWarsPatches/prove_junk_roster_live.py --selftest   (offline: judge() on planted maps)

Exit 0 = the clause holds, 1 = it does not, 2 = UNMEASURED (no bridge, no game, mod not loaded, too little junk).
It writes Transient/junk_roster_live_<clause>.json, the reading, after the verdict is known; S1 also writes
Transient/junk_roster_live_S1_<n>.png. S1 exits 0 when the capture is written, 2 when it could not be made.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ROSTER = os.path.join(REPO, "design", "Jawa", "worldbuilding", "junk", "junk_roster.json")
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))

FALL_TYPE = "RimMandrake.Utinni.FallLineArrivals.FallLineOldJunk"
EARTH = re.compile(r"\b(car|cars|truck|trucks|tank|tanks|jeep|apc)\b", re.I)
PATCH_ERR = re.compile(r"AncientJunk_Roster(Cut|Text|Reskin)", re.I)
# The sanity floor: a vanilla quicktest map with Ideology carries dozens of AncientJunkClusters things; under 5 the
# map (or the instrument) saw too little to decide anything.
MIN_JUNK = 5
# S1: a 30 x 18 cell window is about what a 1920 x 1080 screen shows at 32 px per cell (60 x 34 cells at full screen is
# more than one cluster; the judge reads the wrecks, not the map).
SHOT_W, SHOT_H, PLAY_PX = 30, 18, 32
SHOTS = 3     # the three densest wreck windows that frame no thing twice
# Plants go from each window and this margin before its capture: on a fungal quicktest map (2026-12-09,
# J20261210T061314Z-f72a38) giant mushroom caps hid the Exostrider remains and the car frame, and the judge could not
# decide them. A giant's cap draws a few cells past its trunk, so the margin reaches trunks just outside the window.
# The map is the lane's throwaway quicktest map, and A1 has read it first.
CANOPY_MARGIN = 8
EXTRA = {}    # clause -> extra fields of its reading


def roster():
    with open(ROSTER, encoding="utf-8") as f:
        d = json.load(f)
    kept = {x for k in d["kinds"] for x in k["defs"]}
    cut = {c["def"] for c in d["cut"]}
    return kept, cut, kept | cut | set(d.get("text") or {})


def judge(things, kept, cut):
    """things: list_things rows ({def, label}). -> (verdict, lines). Pure."""
    lines, bad = [], []
    n = len(things)
    if n < MIN_JUNK:
        return "UNMEASURED", ["only %d junk things on the map (floor %d): this map decides nothing" % (n, MIN_JUNK)]
    by = {}
    for t in things:
        by.setdefault(t.get("def"), []).append(t)
    for d, rows in sorted(by.items()):
        if d in cut:
            bad.append("CUT def on the map: %s x%d" % (d, len(rows)))
        elif d not in kept:
            bad.append("junk def in no kept kind: %s x%d" % (d, len(rows)))
        labels = sorted({str(r.get("label") or "") for r in rows if EARTH.search(str(r.get("label") or ""))})
        if labels:
            bad.append("earth noun on screen: %s labels %s" % (d, labels[:3]))
    lines.append("junk things %d, defs %d: %s" % (n, len(by), ", ".join("%s=%d" % (d, len(r)) for d, r in sorted(by.items()))))
    return ("FAIL" if bad else "PASS"), lines + bad


def densest_window(points, w, h):
    """points [(x, z)] -> (x0, z0): the corner of the w x h cell window that holds the most points (ties: the first
    found). Each window is tried with a point on its south-west corner, which is enough: shifting a best window until a
    point sits on its west edge and one on its south edge loses none. Pure."""
    best, corner = -1, (0, 0)
    xs = sorted({x for x, _ in points})
    zs = sorted({z for _, z in points})
    for x0 in xs:
        for z0 in zs:
            n = sum(1 for x, z in points if x0 <= x < x0 + w and z0 <= z < z0 + h)
            if n > best:
                best, corner = n, (x0, z0)
    return corner


def look_windows(points, w, h, n):
    """points [(x, z, def)] -> up to n window corners, densest first: each window is the densest of the points that no
    earlier window holds, so no thing is framed twice. Pure."""
    left, out = list(points), []
    while left and len(out) < n:
        x0, z0 = densest_window([(x, z) for x, z, _ in left], w, h)
        out.append((x0, z0))
        left = [p for p in left if not (x0 <= p[0] < x0 + w and z0 <= p[1] < z0 + h)]
    return out


def canopy_rect(x0, z0):
    """The plant clear of one S1 window: 'x,z,w,h' of the window grown by CANOPY_MARGIN. Pure."""
    return "%d,%d,%d,%d" % (x0 - CANOPY_MARGIN, z0 - CANOPY_MARGIN, SHOT_W + 2 * CANOPY_MARGIN, SHOT_H + 2 * CANOPY_MARGIN)


def game_version(b):
    r = b.call("jawa/running_mods", details=False, assembly="", loadedOf="ours") or {}
    ld = r.get("loaded") if isinstance(r, dict) else None
    return (ld or {}).get("gameVersion") if isinstance(ld, dict) else None


def write(clause, verdict, lines):
    out = os.path.join(REPO, "Transient", "junk_roster_live_%s.json" % clause)
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(dict({"clause": clause, "verdict": verdict, "lines": lines}, **EXTRA.get(clause, {})), f, indent=1)
    except OSError as e:
        print("note: reading not written (%s)" % e)


def wait_map(b, limit_s=120):
    """Poll jawa/map_info until a current map answers. On Steve 2026-11-26 the site printed READY and the next call still
    read 'No current map' (J20261126T181800Z-e28f66). limit_s is a hang guard far past the wait seen there."""
    import time
    t = time.time()
    while time.time() - t < limit_s:
        r = b.call("jawa/map_info") or {}
        if isinstance(r, dict) and r.get("success") is not False and r.get("sizeX"):
            return True
        time.sleep(2)
    return False


def a1(b):
    kept, cut, family = roster()
    if not wait_map(b):
        return "UNMEASURED", ["no current map answered within 120 s"]
    r = b.call("jawa/list_things", defName=",".join(sorted(family)), limit=20000) or {}
    if not isinstance(r, dict) or "scanned" not in r:
        return "UNMEASURED", ["list_things gave no reading: %r" % (r,)][:1]
    if not r.get("scanned"):
        return "UNMEASURED", ["list_things scanned 0 things: no map is up"]
    if r.get("isCompleteList") is False:
        return "UNMEASURED", ["list_things returned a cut list (%s of %s)" % (r.get("countReturned"), r.get("countMatched"))]
    things = list(r.get("things") or [])
    # Junk the roster does not name at all: any artificial building whose def starts with Ancient and is in no kind.
    g = b.call("jawa/list_things", group="BuildingArtificial", limit=20000) or {}
    if (not isinstance(g, dict) or g.get("success") is False or "scanned" not in g
            or "things" not in g or g.get("isCompleteList") is False):
        return "UNMEASURED", ["the BuildingArtificial sweep gave no complete reading: %r" % (str(g)[:200],)]
    things += [t for t in g.get("things") or [] if str(t.get("def") or "").startswith("Ancient") and t.get("def") not in family]
    v, lines = judge(things, kept, cut)
    gv = game_version(b)
    EXTRA["A1"] = {"game_version": gv, "defs": sorted({str(t.get("def")) for t in things})}
    return v, ["scanned %s" % r.get("scanned"), "game version %s" % gv] + lines


# S1 looks at the wrecks: the roster kinds that are vehicles, walkers, ships and scrap, not ruin walls, cargo or fences
# (a 1.7 quicktest map on 2026-12-09 held 406 Wall of 572 junk things, J20261210T054201Z-62508f).
WRECK_KINDS = ("speeder_hulk", "military_hulk", "walker_and_war_droid", "fallen_assault_walker", "ship_wreck", "machine_scrap",
               "fresh_ship_chunk", "fresh_fall", "biome_wrecks", "injection_wrecks")


def wreck_defs():
    with open(ROSTER, encoding="utf-8") as f:
        return {x for k in json.load(f)["kinds"] if k["id"] in WRECK_KINDS for x in k["defs"]}


def look_points(rows):
    """list_things rows -> [(x, z, def)] of the wrecks among them, or of every row when no wreck stands. A row carries
    its cell as top-level x and z (JawaBenchTerrainTools.ThingListRow). Pure."""
    pts = [(int(t["x"]), int(t["z"]), str(t.get("def"))) for t in rows
           if isinstance(t, dict) and t.get("x") is not None and t.get("z") is not None]
    wd = wreck_defs()
    return [p for p in pts if p[2] in wd] or pts


def junk_points(b):
    _, _, family = roster()
    r = b.call("jawa/list_things", defName=",".join(sorted(family)), limit=20000) or {}
    return look_points((r.get("things") or []) if isinstance(r, dict) else [])


def shot(b, x0, z0, root, name):
    """One screenshot_cell_rect of the S1 window at rootSize root -> (path, px per cell) or (None, why)."""
    import shutil
    import time
    b.call("jawa/clear_ui", all=True)
    b.call("rimworld/jump_camera_to_cell", x=x0 + SHOT_W // 2, z=z0 + SHOT_H // 2)
    b.call("rimworld/set_camera_zoom", rootSize=root)
    time.sleep(2.0)       # a capture right after a camera move can miss realtime draws (rimworld-live-review traps)
    r = b.call("rimworld/screenshot_cell_rect", x=x0, z=z0, width=SHOT_W, height=SHOT_H, paddingCells=0,
               fileName="%s_%d" % (name, int(time.time())), rootSize=root) or {}
    src = r.get("path") or r.get("filePath")
    for _ in range(20):
        if src and os.path.exists(src):
            break
        time.sleep(0.5)
    if not src or not os.path.exists(src):
        return None, "no capture file: %s" % str(r)[:200]
    dst = os.path.join(REPO, "Transient", name + ".png")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    time.sleep(1.0)       # take_screenshot names files by the second
    try:
        from PIL import Image
        with Image.open(dst) as im:
            return dst, im.size[0] / float(SHOT_W)
    except Exception as e:  # noqa: BLE001 - an unreadable capture is no look
        return None, "capture unreadable: %s" % e


def s1(b):
    if not wait_map(b):
        return "UNMEASURED", ["no current map answered within 120 s"]
    pts = junk_points(b)
    if not pts:
        return "UNMEASURED", ["no junk thing with a cell: nothing to look at"]
    wins = look_windows(pts, SHOT_W, SHOT_H, SHOTS)
    cleared = []
    for x0, z0 in wins:
        r = b.call("jawa/destroy_batch", rects=canopy_rect(x0, z0), categories="Plant") or {}
        cleared.append(r.get("destroyed", r.get("count")) if isinstance(r, dict) else None)
    b.call("rimworld/set_time_speed", speed=1)
    import time
    time.sleep(1.0)          # let the cleared cells redraw before the time stops
    b.call("rimworld/set_time_speed", speed=0)
    # Calibrate: rootSize is half the visible height in cells, so px per cell scales as 1 / rootSize. One trial capture
    # measures this screen; the looks are taken at the rootSize that gives PLAY_PX.
    root = 17.0
    path, ppc = shot(b, wins[0][0], wins[0][1], root, "junk_roster_live_S1_trial")
    if not path:
        return "UNMEASURED", ["trial capture: %s" % ppc]
    root = round(root * ppc / PLAY_PX, 2)
    looks, lines = [], []
    for i, (x0, z0) in enumerate(wins, 1):
        inside = sorted(d for x, z, d in pts if x0 <= x < x0 + SHOT_W and z0 <= z < z0 + SHOT_H)
        path, ppc = shot(b, x0, z0, root, "junk_roster_live_S1_%d" % i)
        if not path:
            return "UNMEASURED", lines + ["capture %d: %s" % (i, ppc)]
        looks.append({"picture": os.path.relpath(path, REPO), "window": [x0, z0, SHOT_W, SHOT_H], "px_per_cell": round(ppc, 1),
                      "junk_in_view": inside})
        lines.append("look %d: window x %d z %d, %d x %d cells, %.1f px per cell, junk in view %d: %s"
                     % (i, x0, z0, SHOT_W, SHOT_H, ppc, len(inside), ", ".join(sorted(set(inside)))))
    EXTRA["S1"] = {"game_version": game_version(b), "root_size": root, "plants_cleared": cleared, "looks": looks}
    return "CAPTURED", ["rootSize %s; plants cleared per window (window + %d cells): %s" % (root, CANOPY_MARGIN, cleared)] + lines


def a2(b):
    r = b.call("jawa/static_call", type=FALL_TYPE, method="Report", args="x")
    text = str((r or {}).get("result") or "") if isinstance(r, dict) else ""
    if not text:
        return "UNMEASURED", ["no Report result (is FallLineArrivals loaded with its DLL?): %r" % (r,)]
    lines = [text]
    ok = ("junkDensityFactor=0 " in text + " " and "preventStepListed=True" in text and "noOldJunk=True" in text)
    try:
        import game_paths
        with open(game_paths.PLAYER_LOG, encoding="utf-8", errors="replace") as fh:
            errs = [ln.strip()[:300] for ln in fh if PATCH_ERR.search(ln)]
    except Exception as e:  # noqa: BLE001 - an unreadable log is no verdict
        return "UNMEASURED", lines + ["Player.log unreadable: %s" % e]
    lines += ["LOG  " + e for e in errs[:10]]
    return ("PASS" if ok and not errs else "FAIL"), lines


def selftest():
    kept, cut, _ = roster()
    k = sorted(kept)
    c = sorted(cut)
    ok = lambda n: [{"def": k[i % len(k)], "label": "rusted hulk"} for i in range(n)]
    cases = [
        ("a clean map passes", ok(8), "PASS"),
        ("too little junk is UNMEASURED", ok(MIN_JUNK - 1), "UNMEASURED"),
        ("a cut def fails", ok(8) + [{"def": c[0], "label": "x"}], "FAIL"),
        ("an unknown junk def fails", ok(8) + [{"def": "AncientMysteryThing", "label": "x"}], "FAIL"),
        ("a car label fails", ok(8) + [{"def": k[0], "label": "rusted car"}], "FAIL"),
        ("a 'tank' label fails", ok(8) + [{"def": k[1], "label": "Ancient Tank"}], "FAIL"),
        ("'tankard' is not an earth noun", ok(8) + [{"def": k[2], "label": "old tankard"}], "PASS"),
    ]
    bad = 0
    pts = [(10, 10), (12, 11), (14, 13), (100, 100), (101, 102), (103, 101), (104, 104), (102, 99)]
    win = densest_window(pts, 12, 8)
    got_n = sum(1 for x, z in pts if win[0] <= x < win[0] + 12 and win[1] <= z < win[1] + 8)
    print("%s  the play-zoom window holds the densest cluster (got %s, %d things)" % ("ok  " if got_n == 5 else "FAIL", win, got_n))
    bad += got_n != 5
    pts3 = [(10, 10, "a")] * 4 + [(100, 100, "b")] * 3 + [(200, 10, "c")] * 2 + [(300, 300, "d")]
    wins = look_windows(pts3, 12, 8, 3)
    got3 = [sorted({d for x, z, d in pts3 if w[0] <= x < w[0] + 12 and w[1] <= z < w[1] + 8}) for w in wins]
    print("%s  three windows, densest first, none twice (got %s)" % ("ok  " if got3 == [["a"], ["b"], ["c"]] else "FAIL", got3))
    bad += got3 != [["a"], ["b"], ["c"]]
    want_rect = "%d,%d,%d,%d" % (100 - CANOPY_MARGIN, 50 - CANOPY_MARGIN, SHOT_W + 2 * CANOPY_MARGIN, SHOT_H + 2 * CANOPY_MARGIN)
    print("%s  the canopy clear covers the window and its margin (got %s)" % ("ok  " if canopy_rect(100, 50) == want_rect else "FAIL",
                                                                              canopy_rect(100, 50)))
    bad += canopy_rect(100, 50) != want_rect
    wd = sorted(wreck_defs())
    rows = [{"def": "Wall", "x": 10 + i, "z": 10} for i in range(12)] + [{"def": wd[0], "x": 100 + i, "z": 100} for i in range(3)]
    pts = look_points(rows)
    print("%s  rows give their top-level x, z and the look follows the wrecks, not the walls (got %s)"
          % ("ok  " if pts and all(d == wd[0] for _, _, d in pts) and pts[0][:2] == (100, 100) else "FAIL", pts[:1]))
    bad += not (pts and all(d == wd[0] for _, _, d in pts) and pts[0][:2] == (100, 100))
    for name, things, want in cases:
        got = judge(things, kept, cut)[0]
        print("%s  %s (got %s)" % ("ok  " if got == want else "FAIL", name, got))
        bad += got != want
    import tempfile
    import time as _time

    class _FakeBridge:
        def __init__(self, responses):
            self._responses = responses

        def call(self, method, **kw):
            fn = self._responses.get(method)
            return fn(**kw) if callable(fn) else fn

    for label, g_resp, want in [
        ("a1() refuses None BuildingArtificial response", None, "UNMEASURED"),
        ("a1() refuses empty BuildingArtificial response", {}, "UNMEASURED"),
        ("a1() refuses error BuildingArtificial response", {"success": False, "error": "No current map"}, "UNMEASURED"),
        ("a1() refuses truncated BuildingArtificial response", {"success": True, "scanned": 50, "things": [], "isCompleteList": False}, "UNMEASURED"),
        ("a1() accepts empty valid BuildingArtificial response", {"success": True, "scanned": 0, "things": [], "isCompleteList": True}, "PASS"),
    ]:
        def _list_things(g_resp=g_resp, **kw):
            if kw.get("group") == "BuildingArtificial":
                return g_resp
            return {"success": True, "scanned": 100, "things": ok(8), "isCompleteList": True}

        fb = _FakeBridge({
            "jawa/map_info": {"success": True, "sizeX": 250},
            "jawa/list_things": _list_things,
            "jawa/running_mods": {"loaded": {"gameVersion": "1.7.0"}},
        })
        saved_extra = dict(EXTRA)
        try:
            got = a1(fb)[0]
        finally:
            EXTRA.clear()
            EXTRA.update(saved_extra)
        print("%s  %s (got %s)" % ("ok  " if got == want else "FAIL", label, got))
        bad += got != want

    global REPO
    saved_repo, saved_sleep = REPO, _time.sleep
    shot_ok, shot_detail = False, ""
    try:
        from PIL import Image
        with tempfile.TemporaryDirectory(prefix="junk_shot_test_") as td:
            src_png = os.path.join(td, "capture.png")
            Image.new("RGB", (SHOT_W * PLAY_PX, SHOT_H * PLAY_PX)).save(src_png)
            REPO = os.path.join(td, "fresh_repo")
            _time.sleep = lambda _s: None
            fb = _FakeBridge({"rimworld/screenshot_cell_rect": {"path": src_png}})
            try:
                got_path, got_ppc = shot(fb, 10, 10, 17.0, "junk_roster_live_S1")
                want_path = os.path.join(REPO, "Transient", "junk_roster_live_S1.png")
                shot_ok = got_path == want_path and os.path.isfile(want_path) and got_ppc == float(PLAY_PX)
                shot_detail = "got %r, %r" % (got_path, got_ppc)
            except Exception as e:  # noqa: BLE001 - regression check captures FileNotFoundError as FAIL
                shot_detail = "%s: %s" % (type(e).__name__, e)
    finally:
        REPO = saved_repo
        _time.sleep = saved_sleep
    print("%s  shot() creates missing Transient/ before copying capture (%s)" % ("ok  " if shot_ok else "FAIL", shot_detail))
    bad += not shot_ok
    print("selftest %s" % ("passed" if not bad else "FAILED"))
    return 1 if bad else 0


def main(argv):
    if "--selftest" in argv:
        return selftest()
    want = [a for a in argv if a in ("A1", "A2", "S1")] or ["A1", "A2"]
    try:
        import validation_core as vc
        b = vc.Bridge()
    except Exception as e:  # noqa: BLE001 - no bridge is no verdict
        print("UNMEASURED: no bridge: %s" % str(e)[:300])
        return 2
    codes = []
    for cl in want:
        try:
            v, lines = {"A1": a1, "A2": a2, "S1": s1}[cl](b)
        except Exception as e:  # noqa: BLE001 - a failed call is no verdict
            v, lines = "UNMEASURED", ["bridge call failed: %s" % str(e)[:300]]
        for ln in lines:
            print("%s  %s" % (cl, ln))
        print("%s %s" % (cl, v))
        write(cl, v, lines)
        codes.append({"PASS": 0, "CAPTURED": 0, "FAIL": 1}.get(v, 2))
    return 1 if 1 in codes else (2 if 2 in codes else 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
