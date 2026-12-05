"""The layout of Ignition's second-look save (item RIMMANDRAKE_STAGE_IGNITION_MIDDAY_SAVE_FOR_HIS_SECOND_LOOK): one map, a
grid of 4 rows (fires) x 3 columns (smoke renderings), each cell its own rectangle station, the wind steady toward +x.

Shared by second_look_stage.py (the live staging, scene.py accept), second_look_recolor.py (the offline save edit that
makes columns B and C) and second_look_capture.py (the load, the captures and the grid key). No game, no bridge here.

Columns (the owner's question of 2026-12-04: does full-strength grass smoke read as smoke, or as glow):
  A  the smoke as the mod ships it
  B  the same smoke drawn greyer: every saved puff in the column gets the paint of ordinary fire smoke (0.48 0.47 0.46)
  C  the same smoke drawn darker and greyer: every saved puff gets the paint of blast smoke (0.30 0.28 0.26)
B and C change only the saved puffs' material (RM_SmokePaint.ColorOf reads it; no physics reads it beyond the paint), in
this save alone: no shipped colour and no check changes.
"""

MAP_SIZE = 200
WIDTH, HEIGHT = 60, 44            # one cell's station
COLS = (("A", 4), ("B", 70), ("C", 136))          # column letter, station x
ROWS = (("1", "small", 148), ("2", "broad", 100), ("3", "tar", 52), ("4", "camp", 4))   # row, kind, station z (row 1 on top)
ROW_TITLE = {"small": "small grass fire (3 x 3 cells)", "broad": "broad grass fire (14 x 20 cells, lit on its west edge)",
             "tar": "tar smoke source (RM_IgnitionFixture_TarSmoke: 0.1.0 has no tar fuel)",
             "camp": "campfire in a roofed granite room with a shut steel door (east wall)"}
COL_TITLE = {"A": "A: smoke as the mod ships it",
             "B": "B: the same smoke drawn greyer (ordinary fire smoke paint)",
             "C": "C: the same smoke drawn darker and greyer (blast smoke paint)"}
# the saved puff material (the kernel enum SmokeMaterialKind: OrdinaryFire 0, Grass 1, Tar 2, Blast 3, Weather 4) that a
# column's puffs are given; None: as shipped
COL_MATERIAL = {"A": None, "B": 0, "C": 3}

# station-local layout (x, z) of each row kind
SMALL_GRASS = [(x, z) for x in range(8, 11) for z in range(20, 23)]
SMALL_SOIL = (6, 18, 7, 7)
BROAD_GRASS = [(x, z) for x in range(4, 18) for z in range(12, 32)]
BROAD_SOIL = (3, 11, 16, 22)
BROAD_LIGHT = (4, 12, 1, 20)        # the west edge that is lit: the front burns east, with the wind
TAR = (10, 21)
CAMP = (9, 21)
ROOM = (6, 18, 7, 7)                # granite walls x 6..12, z 18..24; inside 5 x 5 (7..11, 19..23)
DOOR = (12, 21)
ROOF_AT = (7, 19)                   # RM_IgnitionFixture_RoofFiveSquare's corner (as sc_plumes: walls x28.., roof at x29..)
WIND_FIXTURE = (58, 1)              # in cell A1 only: the steady wind is the map's weather forcing
SOURCE = {"small": (10, 21), "broad": (17, 21), "tar": TAR, "camp": DOOR}   # where the plume line starts (local)
PLUME_LEN = 40                      # cells east of the source read for the plume's reach


def cells():
    """-> [(cell id, column, row kind, (x, z, w, h) map rect)] in reading order (row 1 first, A to C)."""
    out = []
    for r, kind, z in ROWS:
        for c, x in COLS:
            out.append(("%s%s" % (c, r), c, kind, (x, z, WIDTH, HEIGHT)))
    return out


def column_of(x, z):
    """-> the column letter whose station holds map point (x, z), else None (the gaps between stations)."""
    for c, x0 in COLS:
        if x0 <= x < x0 + WIDTH:
            for _r, _k, z0 in ROWS:
                if z0 <= z < z0 + HEIGHT:
                    return c
    return None


def check_layout():
    """-> [problems]: stations inside the map and apart (each gap at least 6 cells)."""
    bad = []
    rects = [r for _i, _c, _k, r in cells()]
    for i, (x, z, w, h) in enumerate(rects):
        if x < 0 or z < 0 or x + w > MAP_SIZE or z + h > MAP_SIZE:
            bad.append("station %d off the map" % i)
        for j, (x2, z2, w2, h2) in enumerate(rects):
            if j > i and not (x + w + 6 <= x2 or x2 + w2 + 6 <= x or z + h + 4 <= z2 or z2 + h2 + 4 <= z):
                bad.append("stations %d and %d too close" % (i, j))
    return bad
