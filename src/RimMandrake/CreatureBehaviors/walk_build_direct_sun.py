"""Build DirectSun's walk map: one fresh fixed-sun Desert map with every station the owner walks, each with a sign book.

Run under Windows python.exe from the repo root, game up on the mod's small list (design/concepts/DirectSun/version/small_list.json),
bridge held. walk_stage.py runs it as the rebuild step of design/concepts/DirectSun/version/walk_stage.json:

    python.exe src/RimMandrake/CreatureBehaviors/walk_build_direct_sun.py <out folder> [--save NAME] [--record-as NAME]

It writes <out>/walk_build.json (each station's rect as built and what it read) and saves NAME (default DIRECTSUN_0.1.0_WALK)
once the stations stand; walk_stage then loads that save. Exit 0 built; 1 a station was refused (the line names it);
2 could not look (no bridge, no fresh map, no fixed sun).

The world's sun stands still, so one map has one sun: a mid-sun Desert tile (E 25 to 45, the settings camp's band), every
station on it, far enough apart that no station's shade reaches another (each station's open ground is asserted before
its casters stand, the way the stage-6 scenes assert their sites). The stations are staged with the stage-6 scenes' own
helpers (live_direct_sun_scenes.py: fresh_map_at, at_local_day, hold, adult, sun) through a small stand-in for the session:
  D1 the casters and their lees: a wall, a rock, the long-shade mast, the lure awning, a shade tent and a colonist
     wearing a parasol, a colonist in the wall's lee and one past it (the drawn shade is the real shade);
  D2 a mountain massif and a ridge, each with its band of shade behind it (the drawn band follows the grid);
  D3 across the band's edge: rice and a solar panel in the band and in the open beside it, a colonist on each side;
  D4 natural sand beside paved sand, bare colonists, one in goggles (the sand's glare);
  D5 a grown tree's crown on the ground, as it stands (START) and after the tree was felled (AFTER);
  D6 a sign at the colony for what the map cannot hold: the Mod Settings screen.
Each station reads open sun before its casters stand and a lee after (asserted). Raids are paused (raid_pause.py), so no
station shows a raid.
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS, os.path.join(UTILS, "modcheck")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

MOD = "DirectSun"
SAVE = "DIRECTSUN_0.1.0_WALK"
SRC = "src/RimMandrake/CreatureBehaviors/"
MAP = 200                # cells a side: the stations stand 50 and more cells apart
TREE = "Plant_TreePine"
FELL_WAIT = 60           # ticks the grid takes to drop a felled tree's crown (live_tree_crowns.FELL_WAIT)


class Refused(Exception):
    pass


class Session(object):
    """The surface the scenes' helpers use: call(tool, **kw) over the bridge."""

    def __init__(self, bridge):
        self.B = bridge

    def call(self, tool, **kw):
        return self.B.call(tool, **kw)


def main(argv):
    out = argv[0] if argv and not argv[0].startswith("--") else os.path.join(REPO, "Transient", "directsun_walk")
    save = argv[argv.index("--save") + 1] if "--save" in argv else SAVE
    record_as = argv[argv.index("--record-as") + 1] if "--record-as" in argv else save
    os.makedirs(out, exist_ok=True)
    import reviewmap
    import look_changed_labels as LC
    rec = {"save": save, "steps": []}

    def note(k, v):
        rec["steps"].append({k: v})
        print(k, str(v)[:300], flush=True)

    def write_rec():
        with open(os.path.join(out, "walk_build.json"), "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=1, default=str)

    try:
        B = reviewmap.LiveBridge()
    except Exception as e:  # noqa: BLE001
        print("COULD NOT LOOK: no bridge: %s" % e)
        return 2
    import subprocess
    try:
        p = subprocess.run([sys.executable, os.path.join(REPO, "src", "RimMandrake", "bridgetools", "prove_quicktest_world.py")],
                           cwd=REPO, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired as ex:
        print("COULD NOT LOOK: fresh quicktest map timed out after %s seconds" % ex.timeout)
        return 2
    note("quicktest", (p.stdout or "").strip().splitlines()[-1:] + ["rc=%d" % p.returncode])
    if p.returncode != 0:
        print("COULD NOT LOOK: no fresh quicktest map")
        return 2
    import live_direct_sun_angle as A
    import live_direct_sun_scenes as S
    s = Session(B)
    S.MAP_SIZE = MAP
    EF = S.ExpectationFailed
    stations = {}
    seen = {}
    try:
        try:
            S.assert_small_list(s)
            # The shadow direction decides where the stations' shade lies, and every station's rect is fixed in
            # walk_stage.json; each run makes a new world with new tiles, so the walk asks for the tiles whose shadow
            # falls to +x and +z with z the longer (the layout below is made for that class; no tile is better than another
            # for the mod, the sun being a pure function of the tile's place).
            avoid, tried = [], []
            for _try in range(60):
                mi = S.fresh_map_at(s, S.E_MID, "Desert", hilliness="Flat", avoid=tuple(avoid))
                e, sdir = S.assert_fixed_sun(s, S.E_MID)
                tried.append((mi.get("tile"), round(e, 1), (round(sdir[0], 2), round(sdir[1], 2))))
                if sdir[1] > 0.3 and sdir[0] > 0.05 and sdir[1] >= sdir[0] * 1.15:
                    break
                avoid.append(mi.get("tile"))
                S.drop_maps(s)
            else:
                raise Refused("no tile of E %s has a shadow to +x and +z (z the longer) in 60 tries: %s" % (S.E_MID, tried[-6:]))
            S.looked(A.hold_sky_clear, s, "walk")
            # the storyteller's incidents stay off while the stations are built: the first builds ran 20,000 ticks and
            # clock jumps with the storyteller on, and insects came and broke the mast, the awning and the tent to
            # rubble before the save (walk build 11, 2026-12-15). The calm is released before the save.
            S.hold_calm(s, "calm", clear=True)
            S.at_local_day(s)
            e, sdir = S.assert_fixed_sun(s, S.E_MID)
        except Refused as ex:
            print("REFUSED %s" % ex)
            return 1
        except (EF, A.CouldNotLook) as ex:
            print("COULD NOT LOOK: %s" % ex)
            return 2
        note("map", "tile %s E %.1f shadow dir (%.2f, %.2f), %sx%s; tiles tried %s" % (
            mi.get("tile"), e, sdir[0], sdir[1], mi.get("sizeX"), mi.get("sizeZ"), tried))
        size = (int(mi.get("sizeX") or MAP), int(mi.get("sizeZ") or MAP))
        whole = "0,0,%d,%d" % size
        # the whole map loses its own rock, roof, buildings and plants, and lies on one soil: a natural mountain beside a
        # station cast its band into it, and sand raises a shade's exposure (a property of the ground), so the sand is D4's alone
        S.call(s, "jawa/set_roof_batch", ops="None:" + whole, roofDef="None")
        d = S.call(s, "jawa/destroy_batch", rects=whole, categories="Building,Item,Filth")
        if d.get("success") is False:
            raise Refused("the map's rock could not be cleared: %s" % json.dumps(d)[:200])
        S.call(s, "jawa/set_plants", ops="CLEAR:" + whole)
        S.call(s, "jawa/set_terrain_batch", ops="Soil:" + whole)
        # destroy_batch skips what is not destroyable (a natural steam geyser stood in the camp's ground as a black pit)
        note("undestroyables despawned", S.looked(A.static, s, "JawaBench.BridgeTools.JawaBenchStageUndestroyables",
                                                  "DespawnUndestroyables", "current"))
        S.looked(A.advance, s, 60)

        dx, dz = sdir
        along_x = abs(dx) >= abs(dz)
        side = (0, 1) if along_x else (1, 0)         # across the sun: the casters stand in a row along this
        across = (side[1], side[0])                  # the other axis

        def ray(origin, d, count):
            """`count` distinct cells stepping from origin along d (excluding origin)."""
            m = max(abs(d[0]), abs(d[1]), 1e-6)
            ux, uz = d[0] / m, d[1] / m
            cells = []
            for k in range(1, count + 1):
                c = (int(round(origin[0] + ux * k)), int(round(origin[1] + uz * k)))
                if not cells or cells[-1] != c:
                    cells.append(c)
            return cells

        def lee_len(origin, limit=30, cause=None):
            pts = ray(origin, sdir, limit)
            _, rows = S.sun(s, pts)
            n = 0
            for c in pts:
                r = rows.get(c) or {}
                ok = (r.get("shade") or 0) > 0 and (cause is None or cause in str(r.get("cause") or "").lower())
                if not ok:
                    break
                n += 1
            return n, pts, rows

        def need_open(cells, what):
            _, rows = S.sun(s, list(cells))
            bad = [(c, (rows.get(c) or {}).get("cause")) for c in cells
                   if c not in rows or (rows[c].get("shade") or rows[c].get("cause"))]
            if bad:
                raise Refused("%s: staged cells not in open sun before staging: %s" % (what, bad[:6]))

        def build(ops, stuff="Steel"):
            r = S.call(s, "jawa/build_batch", ops=ops, stuff=stuff, faction="player")
            if not r.get("success"):
                raise Refused("build %s: %s" % (ops[:80], json.dumps(r)[:200]))

        def colonist(c, open_sun=False):
            """A stripped, healthy adult colonist at c; open_sun: c must read open sun (a lee, band or tent cell does not)."""
            if open_sun and not S.open_cells(s, [c]):
                raise Refused("the colonist's cell %s is not open sun" % (c,))
            pid = S.adult(s, c)
            # Clear pre-existing hediffs (cataracts / eye scars on random old pawns draw as grey X eyes on the walk).
            S.call(s, "jawa/pawn_health", pawn=pid, action="healAll", confirmDestructive=True)
            return pid

        # Colonists are placed last: the game undrafts a drafted colonist that has only waited 10,000 ticks, and a declared
        # clock jump (at_local_day) passes that at once; freed, the first build's colonists wandered off their cells and
        # built a snowman. Each is (label, cell, must read open sun, gear def or None).
        pending = []

        def later(label, cell, open_sun=False, gear=None):
            pending.append((label, tuple(cell), open_sun, gear))

        # ---- D1: the casters and their lees -----------------------------------------------------------------------
        cx, cz = 45, 45
        pos = {"wall": (cx - 6 * side[0], cz - 6 * side[1]), "rock": (cx - 2 * side[0], cz - 2 * side[1]),
               "mast": (cx + 2 * side[0], cz + 2 * side[1]), "awning": (cx + 6 * side[0], cz + 6 * side[1])}
        tent = (cx - 6 * across[0] + 7 * side[0], cz - 6 * across[1] + 7 * side[1])
        parasol_c = (cx - 8 * across[0] - 4 * side[0], cz - 8 * across[1] - 4 * side[1])
        probe = [c for pc in pos.values() for c in [pc] + ray(pc, sdir, 24)] + [(tent[0] + i, tent[1] + j) for i in (-1, 0, 1)
                                                                                   for j in (-1, 0, 1)] + [parasol_c]
        need_open(probe, "D1")
        build("Wall:%d,%d;Sandstone:%d,%d;RM_LongShadeMast:%d,%d" % (pos["wall"] + pos["rock"] + pos["mast"]))
        build("RM_LureAwning:%d,%d;RM_ShadeTent:%d,%d" % (pos["awning"] + tent), stuff="Cloth")
        S.looked(A.advance, s, S.RECOMPUTE)
        got = {k: lee_len(c)[0] for k, c in pos.items()}
        note("D1 lees", got)
        if got["wall"] <= 0 or got["mast"] <= got["wall"] or got["rock"] != got["wall"] or got["awning"] <= 0:
            raise Refused("D1: lees unexpected (want mast > wall == rock > 0, awning > 0): %s" % got)
        wall_lee = ray(pos["wall"], sdir, got["wall"] + 2)
        in_c, out_c = wall_lee[0], wall_lee[got["wall"]]
        later("D1 in the wall's lee", in_c)
        later("D1 past the wall's lee", out_c, True)
        later("D1 parasol", parasol_c, True, "RM_Parasol")
        later("D1 under the tent", tent)
        stations["D1 The casters and their lees"] = [cx - 14, cz - 14, 29, 29]
        seen["D1"] = {"lees": got, "pos": pos, "tent": tent, "parasol": parasol_c}

        # ---- D2 and D3: a mountain, its band, and the half-and-half camp across the band's edge -------------------
        ax, az = 115, 20                                           # the 70 x 70 arena (the scenes' layout)
        mx = ax + (6 if dx >= 0 else 48)
        mz = az + (8 if dz >= 0 else 44)
        massif = (mx, mz, 16, 16)
        if along_x:
            ridge = (ax + (6 if dx >= 0 else 56), az + (46 if dz >= 0 else 10), 3, 12)
        else:
            ridge = (ax + (46 if dx >= 0 else 10), az + (8 if dz >= 0 else 56), 12, 3)
        rock = ["Sandstone:%d,%d" % (x, z) for x in range(massif[0], massif[0] + 16) for z in range(massif[1], massif[1] + 16)]
        rock += ["Sandstone:%d,%d" % (x, z) for x in range(ridge[0], ridge[0] + ridge[2]) for z in range(ridge[1], ridge[1] + ridge[3])]
        b0 = S.call(s, "jawa/build_batch", ops=";".join(rock))
        r1 = S.call(s, "jawa/set_roof_batch", ops="RoofRockThick:%d,%d,16,16;RoofRockThin:%d,%d,%d,%d" % (massif[:2] + ridge))
        if not (b0.get("success") and r1.get("success")):
            raise Refused("D2: mountain staging failed: rock %s roof %s" % (b0.get("success"), r1.get("success")))
        S.looked(A.advance, s, S.RECOMPUTE)

        def exit_cell(rect):
            x, z, w_, h_ = rect
            c = (x + w_ // 2, z + h_ // 2)
            last = c
            for cell in ray(c, sdir, w_ + h_ + 2):
                if not (x <= cell[0] < x + w_ and z <= cell[1] < z + h_):
                    return last
                last = cell
            return last

        m_edge, r_edge = exit_cell(massif), exit_cell(ridge)
        m_len, m_pts, _ = lee_len(m_edge, limit=45, cause="mountain")
        r_len, r_pts, _ = lee_len(r_edge, limit=45, cause="mountain")
        note("D2 bands", {"massif": m_len, "ridge": r_len})
        if m_len < 8 or len(m_pts) <= m_len + 5:
            raise Refused("D2: the massif's band is %d cells (want 8 or more, cut by open sun inside %d)" % (m_len, len(m_pts)))
        if r_len <= 0 or r_len >= m_len:
            raise Refused("D2: the ridge's band %d cells against the massif's %d (want 0 < ridge < massif)" % (r_len, m_len))
        # every station's rect is fixed (walk_stage.json): what a station stages must lie inside its rect
        D2, D2B = [119, 26, 36, 46], [159, 26, 16, 16]
        inside = lambda r, c, pad=0: r[0] - pad <= c[0] < r[0] + r[2] + pad and r[1] - pad <= c[1] < r[1] + r[3] + pad   # noqa: E731
        out_d2 = [c for c in m_pts[:m_len + 5] + [(massif[0], massif[1]), (massif[0] + 15, massif[1] + 15)] if not inside(D2, c)]
        out_rd = [c for c in r_pts[:r_len + 2] + [(ridge[0], ridge[1]), (ridge[0] + ridge[2] - 1, ridge[1] + ridge[3] - 1)]
                  if not inside(D2B, c)]
        if out_d2 or out_rd:
            raise Refused("D2: the mountain's cells %s or the ridge's cells %s lie outside the fixed rects %s, %s (E %.1f, "
                          "dir %s)" % (out_d2[:4], out_rd[:4], D2, D2B, e, sdir))
        stations["D2 A mountain, its band of shade and a camp across the band's edge"] = D2
        stations["D3 A ridge and its shorter band"] = D2B
        # The camp (scene_band_takes_heat_and_light): a 4 x 4 solar panel and a 2 x 2 patch of rice in the band, the same
        # past the band's end in open sun, a colonist beside each pair. The cells are read from the shade grid, never
        # assumed: the band tapers, and its edge ran through the first build's panel.
        def region(x0, x1, z0, z1):
            cells = [(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)]
            return cells, S.sun(s, cells)[1]

        def shaded_in_band(rows, c, at_least=0.5):
            r = rows.get(c) or {}
            return (r.get("shade") or 0) >= at_least and "mountain" in str(r.get("cause") or "").lower()

        def open_in(rows, c):
            r = rows.get(c) or {}
            return c in rows and not (r.get("shade") or r.get("cause"))

        zb = m_pts[2][1]                                          # the band's rows: the panel's four, then past them
        ze = m_pts[m_len][1]                                      # the first open row past the band's end
        xs0 = m_edge[0] - 10
        cells_b, rows_b = region(xs0, xs0 + 22, zb, zb + 5)
        cells_o, rows_o = region(xs0, xs0 + 22, ze + 2, ze + 7)
        candidates, fallback = [], []
        for x0 in range(xs0 + 1, xs0 + 17):
            pan_b = [(x, z) for x in range(x0, x0 + 4) for z in range(zb, zb + 4)]
            ric_b = [(x, z) for x in range(x0 + 5, x0 + 7) for z in range(zb, zb + 2)]
            col_b = (x0 - 2, zb + 1)
            pan_o = [(x, z) for x in range(x0, x0 + 4) for z in range(ze + 2, ze + 6)]
            ric_o = [(x, z) for x in range(x0 + 5, x0 + 7) for z in range(ze + 2, ze + 4)]
            col_o = (x0 - 2, ze + 3)
            if not (shaded_in_band(rows_b, col_b, 0.99) and all(shaded_in_band(rows_b, c) for c in pan_b + ric_b) and all(
                    open_in(rows_o, c) for c in pan_o + ric_o + [col_o])):
                continue
            entry = (x0, pan_b, ric_b, col_b, pan_o, ric_o, col_o)
            fallback.append(entry)
            # Keep the in-band colonist and solar panel clear of the band's soft western and northern edges.
            margin_b = [(col_b[0] - 1, col_b[1]), (col_b[0], col_b[1] + 1), (x0 - 1, zb + 3)] + [
                (x, zb + 4) for x in range(x0, x0 + 4)]
            if all(shaded_in_band(rows_b, c, 0.99) for c in pan_b + ric_b + margin_b):
                candidates.append(entry)
        pool = candidates or fallback
        camp = pool[len(pool) // 2] if pool else None
        widths = {k: sum(1 for c in cells_b if c[1] == zb + k and shaded_in_band(rows_b, c)) for k in range(0, 6)}
        note("D2 band widths by row", widths)
        if camp is None:
            raise Refused("D2: no place for the camp: the band's cells at rows %d to %d are %s wide, its end is at row %d" % (
                zb, zb + 3, widths, ze))
        x0 = camp[0]
        pb = (x0 + 2, zb + 2)               # a 4 x 4 thing spawns at the cell two in from its south-west corner
        po = (x0 + 2, ze + 4)
        S.call(s, "jawa/set_plants", ops="Plant_Rice:%d,%d,2,2;Plant_Rice:%d,%d,2,2" % (
            x0 + 5, zb, x0 + 5, ze + 2), growth=0.9, clearFirst=False)
        build("SolarGenerator:%d,%d;SolarGenerator:%d,%d" % (pb + po))
        S.looked(A.advance, s, S.RECOMPUTE)
        S.at_local_day(s)           # the advances carried the clock past noon
        later("D2 in the band", camp[3])
        later("D2 in the open", camp[6], True)
        if any(not inside(D2, c, -1) for c in camp[1] + camp[4]):
            raise Refused("D2: the camp's cells lie outside the fixed rect %s" % D2)
        seen["D2 camp"] = {"panel_in_band": pb, "panel_in_open": po, "rice": [(x0 + 5, zb), (x0 + 5, ze + 2)],
                           "colonists": [camp[3], camp[6]]}

        # ---- D4: the sand's glare -----------------------------------------------------------------------------------
        gx, gz = 45, 140
        need_open([(gx + i, gz + j) for i in range(-6, 7, 2) for j in range(-6, 7, 2)], "D4")
        S.call(s, "jawa/set_terrain_batch", ops="Sand:%d,%d,10,10;PavedTile:%d,%d,4,4" % (gx - 5, gz - 5, gx + 1, gz - 5))
        # a wall stands up-sun of each lee cell; the colonists stand clear of both lees (a wall's lee is one cell long at this sun)
        lee_sand, lee_pave = (gx - 3, gz + 2), (gx + 3, gz - 3)
        w_sand, w_pave = ray(lee_sand, (-dx, -dz), 1)[0], ray(lee_pave, (-dx, -dz), 1)[0]
        build("Wall:%d,%d;Wall:%d,%d" % (w_sand + w_pave))
        S.looked(A.advance, s, S.RECOMPUTE)
        later("D4 bare on the sand", (gx - 3, gz - 3), True)
        # Interior PavedTile cell (patch is gx+1..gx+4, gz-5..gz-2): clear of Sand edge bleed and of w_pave's lee.
        later("D4 bare on the paving", (gx + 2, gz - 3), True)
        later("D4 goggled on the sand", (gx - 1, gz - 3), True, "RM_SunGogglesGlass")
        stations["D4 Sand beside paving, bare and goggled"] = [gx - 8, gz - 8, 17, 15]

        # ---- D5: a crown, standing (START) and felled (AFTER) -------------------------------------------------------
        tx = {"START": 110, "AFTER": 145}
        tz = 150
        for tag, x in tx.items():
            S.call(s, "jawa/set_plants", ops="CLEAR:%d,%d,21,21" % (x - 10, tz - 10))
        S.looked(A.advance, s, FELL_WAIT)
        for tag, x in tx.items():
            need_open([(x + i, tz + j) for i in (-4, 0, 4) for j in (-4, 0, 4)], "D5 " + tag)
            r = S.call(s, "jawa/set_plants", ops="%s:%d,%d,1,1" % (TREE, x, tz), growth=1.0)
            if not r.get("planted"):
                raise Refused("D5 %s: the tree was not planted: %s" % (tag, json.dumps(r)[:200]))
        S.looked(A.advance, s, 2070)                    # the crown grid rebuilds in 2064 ticks
        S.call(s, "jawa/set_plants", ops="CLEAR:%d,%d,1,1" % (tx["AFTER"], tz))
        S.looked(A.advance, s, FELL_WAIT)
        crown = lambda x: [(x + i, tz + j) for i in range(-3, 4) for j in range(-3, 4)]   # noqa: E731
        _, rs = S.sun(s, crown(tx["START"]) + crown(tx["AFTER"]))
        shaded = {k: sum(1 for c in crown(x) if (rs.get(c) or {}).get("shade")) for k, x in tx.items()}
        note("D5 shaded cells in 7 x 7", shaded)
        if shaded["START"] <= 0 or shaded["AFTER"] != 0:
            raise Refused("D5: the standing tree shades %d cells and the felled one's ground %d (want > 0 and 0)" % (
                shaded["START"], shaded["AFTER"]))
        stations["D5 A tree's crown on the ground START"] = [tx["START"] - 9, tz - 9, 19, 19]
        stations["D5 A tree's crown on the ground AFTER"] = [tx["AFTER"] - 9, tz - 9, 19, 19]

        # ---- D6: the settings sign's ground ---------------------------------------------------------------------------
        stations["D6 Settings and what the map cannot show"] = [8, 8, 14, 8]
        S.looked(A.advance, s, S.RECOMPUTE)
        note("stations", stations)

        # ---- the colonists, last, then held: nothing after this moves the clock -------------------------------------------
        pids = {}
        for label, c, osun, gear in pending:
            pid = colonist(c, osun)
            if gear:
                w = S.call(s, "jawa/pawn_gear", **{"pawn": pid, "action": "wear", "def": gear, "stuff": "Cloth"} if gear == "RM_Parasol"
                           else {"pawn": pid, "action": "wear", "def": gear})
                if not w.get("success"):
                    raise Refused("%s: %s could not be worn: %s" % (label, gear, w.get("message")))
            pids[label] = pid
        S.hold(s, *pids.values())
        S.looked(A.advance, s, 60)
        moved = {label: (c, S.where(s, pids[label])) for label, c, _o, _g in pending if S.where(s, pids[label]) != c}
        if moved:
            raise Refused("colonists stand off their cells (cell, where): %s" % moved)
        off_in, off_out = S.offset(s, pids["D1 in the wall's lee"]), S.offset(s, pids["D1 past the wall's lee"])
        off_b, off_o = S.offset(s, pids["D2 in the band"]), S.offset(s, pids["D2 in the open"])
        note("colonist sun offsets", {"lee": off_in, "past lee": off_out, "band": off_b, "open": off_o})
        if None in (off_in, off_out, off_b, off_o) or not (off_in <= 0.5 < off_out and off_b <= 0.5 < off_o):
            raise Refused("colonists read the wrong sun: lee %s past lee %s band %s open %s" % (off_in, off_out, off_b, off_o))
        seen["colonists"] = pids

        # ---- a quiet site for the save (walk_look.site_check: no hostile, lord, fire or foreign game condition) -------
        # what map generation sealed away (ancient soldiers asleep in caskets, a fleshbeast pack in the fog) lies on the
        # quicktest home map; it vanishes with no death, and every map's awake hostiles go with it. The weather lock this
        # build set is a game condition the census does not own (forcedWeather is the calm's alone), so it is ended: the
        # sky reads Clear now and the saved game rolls its own weather once it runs.
        for _tile, uid in S.map_ids(s):                      # the calm's clear puts out fires and removes arrivals on each map
            S.hold_calm(s, "calm", clear=True, map_id=uid)
        S.call(s, "jawa/quiet_site", action="release")      # the saved game plays with its own storyteller
        killed = []
        for _tile, uid in S.map_ids(s):
            for hidden in (True, False):
                k = S.call(s, "jawa/kill_hostiles", mapId=uid, hiddenOnly=hidden, destroyCorpses=True)
                if k.get("success") is False:
                    raise Refused("map %s: kill_hostiles (hiddenOnly %s) refused: %s" % (uid, hidden, json.dumps(k)[:200]))
                killed.append((uid, hidden, k.get("killed")))
        note("quiet: hostiles vanished", killed)
        # every map's game conditions end (the home map carries the biome mods' air-heat and lock conditions; the census
        # reads each as a breach), the walk map's weather lock with them; the walk map is made current again after
        here = S.call(s, "jawa/map_info").get("mapId")
        ended = []
        for _tile, uid in S.map_ids(s):
            S.call(s, "jawa/set_current_map", mapId=uid)
            for c in S.call(s, "jawa/weather_get").get("conditions") or []:
                if c.get("def"):
                    S.call(s, "jawa/game_condition", action="end", condition=c.get("def"))
                    ended.append((uid, c.get("def")))
        S.call(s, "jawa/set_current_map", mapId=here)
        note("quiet: conditions ended", ended)
        S.looked(A.advance, s, 60)
        census = S.call(s, "jawa/site_census")
        left = [(m.get("id"), [h.get("id") for h in m.get("hostiles") or []], len(m.get("lords") or []) + len(m.get("threats") or []),
                 [c.get("def") for c in m.get("conditions") or [] if not c.get("forcedWeather")] + [
                     "colonist %s" % c.get("id") for c in m.get("colonists") or [] if c.get("downed") or c.get("mental")],
                 m.get("fires")) for m in census.get("maps") or []]
        note("quiet: census", left)
        if census.get("success") is False or not isinstance(census.get("maps"), list) or any(
                h or lords or conds or fires for _m, h, lords, conds, fires in left):
            raise Refused("the site is not quiet before the save: %s" % left)
    except (Refused, EF, A.CouldNotLook) as ex:
        print("REFUSED %s" % ex)
        rec["stations"] = stations
        rec["refused"] = str(ex)
        write_rec()
        return 1

    # ---- signs ------------------------------------------------------------------------------------------------------
    files = {
        "D1": [SRC + "Source/RM_MapComponent_ShadeGrid.cs", SRC + "Source/RM_ShadeGear.cs", SRC + "Source/RM_Comp_ShadowCaster.cs",
               SRC + "Source/RM_ShadeOverlay.cs", SRC + "Source/RM_SunHeatPatches.cs"],
        "D2": [SRC + "Source/RM_MountainShadeMath.cs", SRC + "Source/RM_ShadeOverlay.cs", SRC + "Source/RM_LightSharePatches.cs"],
        "D3": [SRC + "Source/RM_MountainShadeMath.cs"],
        "D4": [SRC + "Source/RM_GlareBlind.cs", SRC + "Source/RM_SunHeatMath.cs"],
        "D5": [SRC + "Source/RM_TreeCrownPatches.cs", SRC + "Source/RM_TreeCrownExtension.cs", SRC + "Source/RM_ShadeOverlay.cs"],
        "D6": [SRC + "Source/RM_CreatureBehaviorsMod.cs"],
    }
    looks = {
        "D1": "A wall, a sandstone rock, the long-shade mast, the lure awning, a shade tent and a colonist under a parasol on "
              "open soil. The wall, the rock and the mast each throw one soft shadow along the fixed sun (the mast's is the "
              "longest); the awning and the tent shade the ground under them; the base game's own clock shadows are gone. One "
              "colonist stands in the wall's lee, one just past it and one under the tent: select each and read Direct Sun's "
              "lines in the inspect pane (the ones in shade read far less sun heat).",
        "D2": "A 16 x 16 sandstone massif under a thick rock roof, with its band of shade behind it, drawn dark, and the "
              "cells inside the band read as shade (hover a cell: its cause names the mountain). The band ends in open sun. "
              "Across the band's edge: rice and a solar panel in the band and the same beside them in open sun, a colonist "
              "on each side. Select the rice and the panel in the band and in the open: the band's grow slower and give "
              "less power, and their inspect text names the mountain's shade and its share. The colonist in the band feels "
              "no sun heat.",
        "D3": "A thin three-cell ridge on the same sun as the massif: its band is far shorter than the massif's.",
        "D4": "Natural sand on the left and paved sand on the right, each with a wall's lee beside it. Bare colonists on the "
              "sand gather glare (hediff Glare blind); the colonist on the paving and the one in goggles do not.",
        "D5": "The same grown tree twice: the one standing (START) shows its crown's shade on the ground, moved down-sun from "
              "the trunk; the one felled (AFTER) shows bare ground.",
        "D6": "Not on this map: Options, Mod settings, Direct Sun holds one switch for each part (sun heat, cover, solid shade, "
              "tree crowns, mountain shade, light share, sand glare, the drawn shade and the rest). Switch a part off and the "
              "parts that do not own it keep working; the sign names none of the held parts.",
    }
    order = list(stations)
    cells = []
    for i, n in enumerate(order):
        k = n.split()[0]
        cells.append({"key": "%s_%d" % (k, i), "name": n, "inputs": files[k] + [SRC + "walk_build_direct_sun.py"],
                      "params": stations[n]})
    lab = LC.label_cells(MOD, cells, root=REPO)
    note("labels", lab.get("labels") or lab.get("why"))
    ops = []
    for i, n in enumerate(order):
        k = n.split()[0]
        x, z, _w, _h = stations[n]
        name = " ".join(n.split()[1:])      # a START or AFTER tag stays last: walk_twins reads it there
        label = (lab.get("labels") or {}).get("%s_%d" % (k, i))
        shown = LC.sign_name(name, label)
        at = (x + 1, z + 1) if k == "D6" else (max(0, x - 1), max(0, z - 1))     # D6's ground is bare: its sign stands in it
        ops.append(reviewmap.sign_book(at[0], at[1], k, shown, look=looks[k]))
    if lab.get("notes"):
        ops.append(reviewmap.sign_book(1, 1, "D0", "Notes", more=" ".join(lab["notes"])))
    placed = reviewmap.place_signs(B, ops)
    note("signs", {k: placed.get(k) for k in ("count", "refused")})
    if placed.get("success") is not True or placed.get("refused") or placed.get("count") != len(ops):
        print("REFUSED signs: expected %d sign books, placement returned %s" % (len(ops), placed))
        rec["stations"] = stations
        write_rec()
        return 1
    B.call("rimworld/pause_game", pause=True)
    r = B.call("rimworld/save_game", saveName=save)
    note("save", r.get("success", r))
    if r.get("success") is False:
        print("REFUSED save %s: %s" % (save, r))
        return 1
    note("recorded", LC.record(MOD, record_as, cells, root=REPO))
    rec["stations"] = stations
    rec["seen"] = seen
    rec["at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    write_rec()
    print("BUILT %s: %d stations" % (save, len(stations)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
