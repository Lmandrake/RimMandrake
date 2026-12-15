#!/usr/bin/env python3
"""bridge_grid.py -- the FlowWorks bridge and jetty GRID: one standing save that shows every bridge and jetty the mod ships
in every look, as a labelled grid, kept for every later look at railings, ends, corners and draw order.

His order (said.py S20261215T174619Z-9946, 2026-12-15): "Just set up a reusable savegame that shows all of that easily In a
grid so we can reuse It forever after to check things."

  python3 src/RimMandrake/FlowWorks/northstar/bridge_grid.py plan                 offline: rows, columns, cells, coverage of
                                                                                  the Defs; refuses an overlap or a def no row shows
  python3 src/RimMandrake/FlowWorks/northstar/bridge_grid.py build [--fresh-map] [--save NAME]
                                                                                  LIVE: stage the grid on the current map,
                                                                                  label it, save the keeper
  python3 src/RimMandrake/FlowWorks/northstar/bridge_grid.py capture [--load NAME] [--out DIR] [--only ROW,..] [--ppc N]
                                                                                  LIVE: (load the save, then) one picture per
                                                                                  cell into a dated folder, captioned

The game must run FlowWorks' small list (design/concepts/FlowWorks/version/small_list.json) with the driver lock held
(src/RimMandrake/rimflow/game_lock.py). The bridge endpoint comes from rimbridge_client.resolve_endpoint (RM_GAME_INSTANCE
names the game). From WSL the two LIVE verbs run under Windows Python, because the bridge listens on Windows loopback:
python.exe "$(wslpath -w src/RimMandrake/FlowWorks/northstar/bridge_grid.py)" capture --load FLOWWORKS_BRIDGE_GRID.
`build` clears the grid's ground, every undestroyable thing (steam geysers), the plants of a 12-square band (a big
tree draws into a cell), wild animals, hostiles, lords and the map's game conditions, so the save holds nothing that
moves (range_saves scan: 0 interferers). The save's name and the reload-and-capture command are kept in design/concepts/FlowWorks/version/
bridge_grid.md.

The grid. Columns: the four looks (Scrapper, Industrial, Modern, Futuristic). Rows: every bridge kind (rope, timber, steel,
steel grated, heavy, heavy grated), the two jetties, the two drawbridges lowered and raised, and two corner rows (a bridge
with a jetty off each anchor, so two decks meet at a corner). Each cell holds its thing running east-west (left) and
north-south (right), over deep water, each end on ground; a jetty cell holds four jetties, one reaching each way. One
colonist stands on the east-west steel deck of each column, so the south rail is seen against legs.

Staging uses the mod's own routes (RM_SuspensionProofs.ProofBuild / ProofJetty / ProofBridgeLook / ProofRails and
RM_DrawbridgeProofs.ProofMakeDrawbridge / ProofDevSet): the designators' TryDesignate in god mode, the Choose style pick, the
railing switch, the drawbridge's own Tip and Apply. Minimum Force: step 1 (god-mode build); the grid is a picture, it
claims nothing about construction.

Offline simulation: no. The faults it exists to show are in the drawn picture (railing pieces, deck art, draw order);
the Verse-free geometry of the railing pieces has its own offline sweep (Source/SelfTest/RailingLayerChecks.cs).

Exit: 0 done; 1 done with notes that say a part was not staged or not captured (each printed); 2 could not reach the game;
4 the plan breaks a rule (overlap, off the map, a def no row shows).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.abspath(os.path.join(HERE, ".."))
REPO = os.path.abspath(os.path.join(FW, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (UTILS, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

SAVE_NAME = "FLOWWORKS_BRIDGE_GRID"
LOOKS = ("Scrapper", "Industrial", "Modern", "Futuristic")
SUSP = "RimMandrake.FlowWorks.Pits.RM_SuspensionProofs"
DRAW = "RimMandrake.FlowWorks.Pits.RM_DrawbridgeProofs"
LABEL_TAG = "fw_bridge_grid"
WATER = "WaterDeep"
GROUND = "Soil"

# One cell: CELL_W x CELL_H squares. The east-west thing runs along z = cz + 4 from x = cx + 2 to cx + 7 (anchors at both
# ends, four squares of water between); the north-south thing runs along x = cx + 13 from z = cz + 2 to cz + 7. A square
# of ground stays free beyond each end (a drawbridge's winch stands there).
CELL_W, CELL_H = 18, 10
EW_Z, EW_X0, EW_X1 = 4, 2, 7
NS_X, NS_Z0, NS_Z1 = 13, 2, 7
ORIGIN = (24, 22)             # the grid's south-west corner on a 250 x 250 map: clear of the 10-square no-build edge
LABEL_COL_W = 0               # row labels stand in the cell's own west margin (x = cx + 0)
MAP = (250, 250)
NO_BUILD_EDGE = 10
CLEAR_MARGIN = 3              # squares cleared round the grid before the cells are staged
PLANT_MARGIN = 12            # a big tree or giant fungus draws up to a few squares past its own; 12 is clear of the largest seen (3)

# Rows, south to north. kind: bridge | jetty | draw | corner. tier: the proof's tier word. raised: a drawbridge's leaf up.
ROWS = (
    dict(key="rope", label="rope bridge", kind="bridge", tier="rope", note="one look only (no styles)"),
    dict(key="timber", label="timber bridge", kind="bridge", tier="timber"),
    dict(key="steel", label="steel bridge", kind="bridge", tier="steel", colonist=True),
    dict(key="steelgrated", label="steel grated bridge", kind="bridge", tier="steelgrated"),
    dict(key="heavy", label="heavy bridge", kind="bridge", tier="heavy"),
    dict(key="heavygrated", label="heavy grated bridge", kind="bridge", tier="heavygrated"),
    dict(key="jetty_steel", label="steel jetty", kind="jetty", tier="steel"),
    dict(key="jetty_heavy", label="heavy jetty", kind="jetty", tier="heavy"),
    dict(key="draw_timber_down", label="timber drawbridge, lowered", kind="draw", tier="timber", raised=False),
    dict(key="draw_timber_up", label="timber drawbridge, raised", kind="draw", tier="timber", raised=True),
    dict(key="draw_steel_down", label="steel drawbridge, lowered", kind="draw", tier="steel", raised=False),
    dict(key="draw_steel_up", label="steel drawbridge, raised", kind="draw", tier="steel", raised=True),
    dict(key="corner_steel", label="corners: steel bridge + steel jetties", kind="corner", tier="steel", jetty="steel"),
    dict(key="corner_heavy", label="corners: heavy bridge + heavy jetties", kind="corner", tier="heavy", jetty="heavy"),
)

# The deck and jetty defs each row shows (coverage: a deck or jetty def in the Defs that no row names is a gap).
ROW_DEFS = {
    "rope": ("RM_SuspensionDeck_Rope",), "timber": ("RM_SuspensionDeck_Timber",), "steel": ("RM_SuspensionDeck_Steel",),
    "steelgrated": ("RM_SuspensionDeck_SteelGrated",), "heavy": ("RM_SuspensionDeck_Heavy",),
    "heavygrated": ("RM_SuspensionDeck_HeavyGrated",), "jetty_steel": ("RM_SuspensionJetty_Steel",),
    "jetty_heavy": ("RM_SuspensionJetty_Heavy",), "draw_timber_down": ("RM_DrawbridgeWinch_Timber",),
    "draw_steel_down": ("RM_DrawbridgeWinch_Steel",),
}
# Defs that are parts of the rows above or not a deck a player builds, each with its reason.
NOT_A_ROW = {
    "RM_SuspensionAnchor_Rope": "the anchors of every bridge row", "RM_SuspensionAnchor_Timber": "the anchors of every bridge row",
    "RM_SuspensionAnchor_Steel": "the anchors of every bridge row", "RM_SuspensionAnchor_Heavy": "the anchors of every bridge row",
    "RM_SuspensionRailing": "the railings of every row (switched on)",
    "RM_SuspensionTower": "stands only on a long bridge over restored-ground islands; not a railing or deck end",
    "RM_SuspensionWreck": "what a fallen deck leaves; not built",
    "RM_DrawbridgeGate": "a drawbridge's gate door (the drawbridge rows)",
    "RM_RaidPlank_Laid": "a raider's plank laid over a gap; no railing and no looks",
    "RM_RaidPlank": "the raider's plank as an item, before it is laid",
}


def cell_origin(r, c):
    return ORIGIN[0] + c * CELL_W, ORIGIN[1] + r * CELL_H


def cell_rect(r, c):
    x, z = cell_origin(r, c)
    return (x, z, CELL_W, CELL_H)


def defs_in_mod():
    """-> the defNames of every ThingDef in the mod's Pits ThingDefs that is a bridge, jetty, drawbridge or plank part."""
    out = []
    d = os.path.join(FW, "Defs", "Pits", "ThingDefs")
    for f in sorted(os.listdir(d)):
        if f.endswith(".xml") and ("Suspension" in f or "Drawbridge" in f) and "Styles" not in f:
            txt = open(os.path.join(d, f), encoding="utf-8").read()
            for m in re.finditer(r"<ThingDef\b[^>]*>\s*<defName>([^<]+)</defName>", txt):
                out.append(m.group(1))
    return out


def coverage_problems(names=None):
    names = defs_in_mod() if names is None else names
    shown = {d for ds in ROW_DEFS.values() for d in ds}
    return ["%s: a bridge/jetty def no row of the grid shows and NOT_A_ROW does not excuse" % n
            for n in names if n not in shown and n not in NOT_A_ROW]


def plan_problems():
    probs = []
    xmax = ORIGIN[0] + len(LOOKS) * CELL_W
    zmax = ORIGIN[1] + len(ROWS) * CELL_H + 3      # the column labels stand above the top row
    if ORIGIN[0] < NO_BUILD_EDGE or ORIGIN[1] < NO_BUILD_EDGE or xmax > MAP[0] - NO_BUILD_EDGE or zmax > MAP[1] - NO_BUILD_EDGE:
        probs.append("the grid %s..%s does not fit inside the %d-square no-build edge of a %dx%d map" % (ORIGIN, (xmax, zmax), NO_BUILD_EDGE, *MAP))
    keys = [r["key"] for r in ROWS]
    if len(set(keys)) != len(keys):
        probs.append("two rows share a key")
    return probs + coverage_problems()


# ------------------------------------------------------------------ the parts of one cell (pure: cell-relative squares)
def water_rects(row):
    """[(dx, dz, w, h)] of deep water in a cell of this row: under each span, one square wider each side."""
    k = row["kind"]
    if k == "jetty":
        return [(EW_X0 + 1, EW_Z - 1, 5, 3), (NS_X - 1, NS_Z0 + 1, 3, 5)]
    out = [(EW_X0 + 1, EW_Z - 1, 4, 3), (NS_X - 1, NS_Z0 + 1, 3, 4)]
    if k == "corner":
        # a jetty north off the east anchor and south off the west anchor (east-west bridge); east off the north anchor
        # and west off the south anchor (north-south bridge)
        out += [(EW_X1 - 1, EW_Z + 1, 3, 3), (EW_X0 - 1, EW_Z - 3, 3, 3),
                (NS_X + 1, NS_Z1 - 1, 3, 3), (NS_X - 3, NS_Z0 - 1, 3, 3)]
    return out


def jetties(row):
    """[(root, tip, way)] cell-relative: the jetties of a jetty or corner cell."""
    if row["kind"] == "jetty":
        return [((EW_X0, EW_Z), (EW_X0 + 2, EW_Z), "east"), ((EW_X1 + 1, EW_Z), (EW_X1 - 1, EW_Z), "west"),
                ((NS_X, NS_Z0), (NS_X, NS_Z0 + 2), "north"), ((NS_X, NS_Z1 + 1), (NS_X, NS_Z1 - 1), "south")]
    if row["kind"] == "corner":
        return [((EW_X1, EW_Z), (EW_X1, EW_Z + 2), "north off the east anchor"),
                ((EW_X0, EW_Z), (EW_X0, EW_Z - 2), "south off the west anchor"),
                ((NS_X, NS_Z1), (NS_X + 2, NS_Z1), "east off the north anchor"),
                ((NS_X, NS_Z0), (NS_X - 2, NS_Z0), "west off the south anchor")]
    return []


def spans(row):
    """[(a, b, way)] cell-relative bridges of a bridge, draw or corner cell."""
    if row["kind"] == "jetty":
        return []
    return [((EW_X0, EW_Z), (EW_X1, EW_Z), "east-west"), ((NS_X, NS_Z0), (NS_X, NS_Z1), "north-south")]


def shift(p, o):
    return p[0] + o[0], p[1] + o[1]


def xz(p):
    return "%d,%d" % p


def plan_lines():
    out = ["FLOWWORKS BRIDGE GRID  save %s  origin %s  cell %dx%d  %d rows x %d looks" % (
        SAVE_NAME, ORIGIN, CELL_W, CELL_H, len(ROWS), len(LOOKS))]
    out.append("columns: " + "  ".join("%d %s (x %d..%d)" % (c + 1, L, cell_origin(0, c)[0], cell_origin(0, c)[0] + CELL_W - 1)
                                       for c, L in enumerate(LOOKS)))
    for r, row in enumerate(ROWS):
        z = cell_origin(r, 0)[1]
        out.append("row %2d  z %3d..%3d  %-40s %s" % (r + 1, z, z + CELL_H - 1, row["label"], row.get("note", "")))
    return out


# ------------------------------------------------------------------ live
class Grid(object):
    def __init__(self, B):
        self.B = B
        self.notes = []

    def call(self, tool, **kw):
        try:
            r = self.B.call(tool, kw) or {}
        except Exception as ex:  # noqa: BLE001 - every failed call is a named note; the grid goes on
            self.notes.append("%s FAILED: %s" % (tool, str(ex)[:300]))
            return {"success": False, "error": str(ex)}
        if isinstance(r, dict) and r.get("success") is False:
            self.notes.append("%s FAILED: %s" % (tool, str(r)[:300]))
        return r

    def sc(self, typ, method, arg):
        r = self.call("jawa/static_call", type=typ, method=method, args=arg)
        txt = str(r.get("result") or r.get("message") or r.get("error") or "")
        bad = (r.get("success") is not True or txt.startswith("REFUSED") or "ok=False" in txt or txt.startswith("RAILS none"))
        if bad:
            self.notes.append("%s(%s) NOT done: %s" % (method, arg, txt[:240]))
        return txt, not bad

    # the calm map
    def calm(self):
        self.call("rimworld/pause_game", pause=True)
        self.call("rimworld/set_god_mode", enabled=True)
        self.call("jawa/kill_hostiles")
        # a wild predator or grazer walks into a cell and onto a deck; range_saves scan of the third build found 8
        self.call("jawa/destroy_bulk", filter="factionlessAnimals", dryRun=False)
        self.call("jawa/weather_set", weather="Clear", lockWeather=True)
        self.call("jawa/incident_queue_clear")

    def drop_lords(self):
        """The seventh build's save held a LordJob_FleshbeastAssault lord with 12 fleshbeasts not yet emerged (none on the
        map for kill_hostiles to reach; range_saves scan named the lord). Every lord goes, from the highest index down (an
        index shifts when a lower one goes): jawa/lord_destroy kills no pawn, and a still review map needs no group AI."""
        r = self.call("jawa/lord_pawn_move", action="list") or {}
        lords = r.get("lords")
        if not isinstance(lords, list):
            self.notes.append("the map's lords NOT read: %s" % str(r)[:200])
            return
        for lord in sorted(lords, key=lambda x: -int(x.get("index", -1))):
            self.call("jawa/lord_destroy", lordIndex=int(lord["index"]))
            print("lord dropped: %s of %s (%s pawns)" % (lord.get("job"), lord.get("faction"), lord.get("pawnCount")), flush=True)

    def biome_conditions(self):
        """-> the defs of the map's game conditions other than the forced weather; an unread list is a note."""
        w = self.call("jawa/weather_get") or {}
        conds = w.get("conditions")
        if not isinstance(conds, list):
            self.notes.append("the map's game conditions NOT read: %s" % str(w)[:200])
            return []
        return sorted({str(x.get("def")) for x in conds if isinstance(x, dict) and x.get("def")
                       and x.get("def") != "WeatherController" and x.get("affectsThisMap") is not False})

    def noon(self):
        """The clock to 12 h of the current day (jawa/time_set_ticks simulates nothing; the colonists ask timeException)."""
        t = self.call("jawa/time_clock") or {}
        ticks = t.get("ticksGame")
        abs_ = t.get("ticksAbs")
        if not isinstance(ticks, int) or not isinstance(abs_, int):
            self.notes.append("clock NOT read: %s" % str(t)[:200])
            return
        day_tick = abs_ % 60000
        want = 30000
        delta = (want - day_tick) % 60000
        self.call("jawa/time_set_ticks", ticks=ticks + delta, timeException=True,
                  why="bridge grid: daylight for the pictures (a still review map, nothing timed on it)")

    def stage_cell(self, r, c, row, look):
        o = cell_origin(r, c)
        rect = cell_rect(r, c)
        ops = ["id=w%d|kind=terrain|x=%d|z=%d|w=%d|h=%d|def=%s" % (i, o[0] + dx, o[1] + dz, w, h, WATER)
               for i, (dx, dz, w, h) in enumerate(water_rects(row))]
        self.call("jawa/artboard_stage", phase="all", clearRect=",".join(map(str, rect)), ground=GROUND,
                  ops="\n".join(ops), killHostiles=False, pause=True)
        built = []
        for a, b, way in spans(row):
            A, Bc = shift(a, o), shift(b, o)
            if row["kind"] == "draw":
                txt, ok = self.sc(DRAW, "ProofMakeDrawbridge", "%s;%s;%s;A;winch" % (xz(A), xz(Bc), row["tier"]))
            else:
                txt, ok = self.sc(SUSP, "ProofBuild", "%s;%s;%s;god" % (xz(A), xz(Bc), row["tier"]))
            if not ok:
                continue
            mid = ((A[0] + Bc[0]) // 2, (A[1] + Bc[1]) // 2)
            self.sc(SUSP, "ProofBridgeLook", "%s;%s" % (xz(mid), look))
            if row["tier"] != "rope":
                self.sc(SUSP, "ProofRails", "%s;on" % xz(mid))
            if row["kind"] == "draw" and row.get("raised"):
                self.sc(DRAW, "ProofDevSet", "%s;raise;instant" % xz(mid))
            built.append((way, mid))
        for root, tip, way in jetties(row):
            R_, T_ = shift(root, o), shift(tip, o)
            tier = row.get("jetty") or row["tier"]
            txt, ok = self.sc(SUSP, "ProofJetty", "%s;%s;%s;god;%s" % (xz(R_), xz(T_), tier, look))
            if ok:
                self.sc(SUSP, "ProofRails", "%s;on" % xz(T_))
                built.append(("jetty " + way, T_))
        if row.get("colonist"):
            at = shift((EW_X0 + 2, EW_Z), o)
            p = self.call("jawa/spawn_pawn", kindDef="Colonist", x=at[0], z=at[1], faction="player", count=1) or {}
            pid = ((p.get("pawns") or [{}])[0]).get("id")
            if pid is None:
                self.notes.append("colonist on %s %s NOT spawned: %s" % (row["key"], look, str(p)[:160]))
            else:
                self.call("jawa/set_pawn_rotation", pawnId=pid, dir="south", lockRotation=True)
        return built

    def labels(self):
        ops = []
        for r, row in enumerate(ROWS):
            for c, look in enumerate(LOOKS):
                x, z = cell_origin(r, c)
                ops.append("%d|%d|%s|%s|#ffd27f|tiny|%s" % (x + CELL_W // 2, z + CELL_H - 1, "%s  /  %s" % (row["label"], look),
                                                         row.get("note", ""), LABEL_TAG))
        for c, look in enumerate(LOOKS):
            x, z = cell_origin(len(ROWS), c)
            ops.append("%d|%d|%s|%s|#ffd27f|medium|%s" % (x + CELL_W // 2, z + 1, look.upper(), "column %d" % (c + 1), LABEL_TAG))
        self.call("jawa/review_label", action="clear", tag=LABEL_TAG)
        r = self.call("jawa/review_label", action="add", ops="\n".join(ops), tag=LABEL_TAG) or {}
        if r.get("refused"):
            self.notes.append("labels refused: %s" % str(r.get("refused"))[:200])
        return len(ops)


def connect():
    from rimbridge_client import RimBridge, resolve_endpoint
    return RimBridge(*resolve_endpoint(), timeout=300)


def winpath(p):
    if sys.platform == "win32":
        return p
    return subprocess.check_output(["wslpath", "-w", p], text=True).strip()


def caption(png, text):
    """Write a caption band over the top of the picture (PIL; the picture's pixels below the band are untouched)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return False
    im = Image.open(png).convert("RGB")
    band = 40
    out = Image.new("RGB", (im.width, im.height + band), (20, 20, 20))
    out.paste(im, (0, band))
    d = ImageDraw.Draw(out)
    font = None
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", r"C:\Windows\Fonts\arialbd.ttf"):
        if os.path.exists(f):
            font = ImageFont.truetype(f, 24)
            break
    d.text((10, 7), text, fill=(255, 210, 127), font=font)
    out.save(png)
    return True


def build(a):
    with connect() as B:
        g = Grid(B)
        if a.fresh_map:
            g.call("rimworld/go_to_main_menu")
            g.call("rimworld/start_debug_game_ready", readiness="playable", pauseIfNeeded=True, timeoutMs=280000)
        mi = g.call("jawa/map_info") or {}
        size = (mi.get("size") or {})
        sx, sz = size.get("x") or mi.get("sizeX"), size.get("z") or mi.get("sizeZ")
        if (sx, sz) != MAP and sx is not None:
            print("REFUSED: the grid is laid out for a %dx%d map; this map is %sx%s" % (MAP + (sx, sz)))
            return 4
        g.calm()
        g.noon()
        # one clear over the whole grid and a margin first: a thing standing across two cells' rects (a big boulder) is not
        # inside either one, and stayed in the first build's frames
        x0, z0 = ORIGIN
        whole = (x0 - CLEAR_MARGIN, z0 - CLEAR_MARGIN, len(LOOKS) * CELL_W + 2 * CLEAR_MARGIN, len(ROWS) * CELL_H + 2 * CLEAR_MARGIN)
        g.call("jawa/artboard_stage", phase="ground", clearRect=",".join(map(str, whole)), ground=GROUND, killHostiles=False, pause=True)
        # the clear skips an undestroyable thing: a steam geyser stood as a dark hole in the steel row's Scrapper cell of the
        # second build. The grid's map is a test map, so every undestroyable on it goes.
        gone = g.call("jawa/static_call", type="JawaBench.BridgeTools.JawaBenchStageUndestroyables",
                      method="DespawnUndestroyables", args="current")
        print("undestroyables despawned: %s" % gone.get("result"), flush=True)
        # a big plant outside the clear draws into a cell: on a TheRot tile giant fungus trees 1-3 squares outside the
        # 3-square margin hung into six cells of the sixth build. Plants go from a wider band, in strips of 20 rows so
        # one call stays short on the main thread.
        px0, pz0 = max(0, x0 - PLANT_MARGIN), max(0, z0 - PLANT_MARGIN)
        px1 = min(MAP[0], x0 + len(LOOKS) * CELL_W + PLANT_MARGIN)
        pz1 = min(MAP[1], z0 + len(ROWS) * CELL_H + PLANT_MARGIN)
        for sz in range(pz0, pz1, 20):
            g.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % (px0, sz, px1 - px0, min(20, pz1 - sz)), categories="Plant")
        total = 0
        for r, row in enumerate(ROWS):
            for c, look in enumerate(LOOKS):
                got = g.stage_cell(r, c, row, look)
                total += len(got)
                print("cell %-18s %-10s %d part(s): %s" % (row["key"], look, len(got), ", ".join(w for w, _ in got)), flush=True)
        g.call("jawa/set_fog", action="unfogAll")
        g.call("jawa/map_commit")
        n = g.labels()
        g.call("rimworld/pause_game", pause=True)
        g.call("jawa/clear_ui", all=True)
        x0, z0 = ORIGIN
        g.call("rimworld/frame_cell_rect", x=x0, z=z0, width=len(LOOKS) * CELL_W, height=len(ROWS) * CELL_H, paddingCells=2)
        print("staged %d spans/jetties, %d labels" % (total, n))
        if not a.no_save:
            import game_paths
            import keeper_check
            path = os.path.join(game_paths.SAVES, a.save + ".rws")
            # the fresh debug map's biome brings its own conditions (a TheRot tile: RM_MoldyEnvironment and
            # RM_SheenExposureLock, read by range_saves scan of the fourth build), and the fifth build's save held 12
            # fleshbeasts that came after calm(). The conditions are ended (set_aside holds one def at a time, and
            # save_keeper needs it for the forced WeatherController), the hostiles and wild animals swept again, and two
            # ticks run so the ended conditions expire, all just before the save.
            ended = g.biome_conditions()
            for d in ended:
                g.call("jawa/game_condition", action="end", condition=d)
            g.call("jawa/kill_hostiles")
            g.call("jawa/destroy_bulk", filter="factionlessAnimals", dryRun=False)
            g.call("rimworld/step_game_ticks", ticks=2, pauseFirst=True, timeoutMs=60000)
            g.drop_lords()
            left = g.biome_conditions()
            if left:
                g.notes.append("the map's conditions %s did NOT end before the save" % ", ".join(left))
            out = keeper_check.save_keeper(lambda tool, **kw: g.call(tool, **kw), a.save, path, check=False)
            print("SAVE %s -> %s (conditions ended: %s): %s" % (a.save, path, ", ".join(ended) or "none",
                                                                json.dumps(out, default=str)[:400]))
            if not out.get("written"):
                g.notes.append("the save %s was NOT written at %s" % (a.save, path))
            sc = g.call("jawa/review_label", action="save_sidecar", saveName=a.save) or {}
            if not isinstance(sc.get("added"), int) or sc.get("added") < n:
                g.notes.append("the label sidecar of %s holds %s label(s), not %d" % (a.save, sc.get("added"), n))
        for n_ in g.notes:
            print("NOTE:", n_)
        return 1 if g.notes else 0


def capture(a):
    stamp = time.strftime("%Y%m%d_%H%M")
    out = a.out or os.path.join(REPO, "Transient", "flowworks_bridge_grid", stamp)
    os.makedirs(out, exist_ok=True)
    with connect() as B:
        g = Grid(B)
        if a.load:
            g.call("rimworld/load_game", saveName=a.load, ignoreModCompatibility=True)
            from await_lifecycle import await_lifecycle
            # the poll reads the game while it loads: a read that fails mid-load is the poll's to retry, not a note
            lc = await_lifecycle(lambda tool, **kw: B.call(tool, kw), "map_ready", 420, poll_s=1.0)
            if not lc.ok:
                print("COULD NOT LOOK: the save %s did not load: %s" % (a.load, lc.reason))
                return 2
            g.call("rimworld/pause_game", pause=True)
            g.call("jawa/review_label", action="show", tag=LABEL_TAG)
        g.call("jawa/map_commit")
        files = []
        for r, row in enumerate(ROWS):
            if a.only and row["key"] not in a.only:
                continue
            for c, look in enumerate(LOOKS):
                name = "r%02d_%s__c%d_%s.png" % (r + 1, row["key"], c + 1, look)
                p = os.path.join(out, name)
                x, z, w, h = cell_rect(r, c)
                res = g.call("jawa/artboard_capture", x=x, z=z, w=w, h=h, ppc=a.ppc, path=winpath(p), frames=4)
                if not os.path.isfile(p) or not res.get("fileSizeBytes"):
                    g.notes.append("capture of %s NOT written" % name)
                    continue
                caption(p, "row %d %s   |   column %d %s   |   cells %d,%d %dx%d" % (r + 1, row["label"], c + 1, look, x, z, w, h))
                files.append(p)
                print("CAPTURE", p, flush=True)
        with open(os.path.join(out, "index.json"), "w", encoding="utf-8") as f:
            json.dump({"save": a.load or "(the map staged now)", "taken": stamp, "files": files, "notes": g.notes}, f, indent=1)
        print("%d captures in %s" % (len(files), winpath(out)))
        for n_ in g.notes:
            print("NOTE:", n_)
        return 1 if g.notes else 0


def capture_rows(value):
    keys = [key.strip() for key in value.split(",")]
    unknown = set(keys) - {row["key"] for row in ROWS}
    if unknown:
        raise argparse.ArgumentTypeError("unknown row keys: " + ", ".join(map(repr, sorted(unknown))))
    return keys


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan")
    b = sub.add_parser("build")
    b.add_argument("--fresh-map", action="store_true", help="start a debug quicktest map first")
    b.add_argument("--save", default=SAVE_NAME)
    b.add_argument("--no-save", action="store_true")
    c = sub.add_parser("capture")
    c.add_argument("--load", default="", help="load this save first (the grid save: %s)" % SAVE_NAME)
    c.add_argument("--out", default="", help="folder (default Transient/flowworks_bridge_grid/<date_time>)")
    c.add_argument("--only", type=capture_rows, help="row keys, comma-separated")
    c.add_argument("--ppc", type=int, default=96, help="pixels per cell (96: a railing post reads)")
    a = ap.parse_args(argv)
    probs = plan_problems()
    if a.cmd == "plan":
        for ln in plan_lines():
            print(ln)
        for p in probs:
            print("PROBLEM:", p)
        return 4 if probs else 0
    if probs:
        print("REFUSED: the plan breaks %d rule(s): %s" % (len(probs), "; ".join(probs)))
        return 4
    return build(a) if a.cmd == "build" else capture(a)


if __name__ == "__main__":
    sys.exit(main())
