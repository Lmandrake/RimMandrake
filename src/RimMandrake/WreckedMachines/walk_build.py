"""Build WreckedMachines' walk map: one fresh quicktest map with every station the owner walks, each with a sign book.

Run under Windows python.exe from the repo root, game up on the mod's small list (wreckedmachines_solo), bridge held.
walk_stage.py runs it as the rebuild step of design/concepts/WreckedMachines/version/walk_stage.json:

    python.exe src/RimMandrake/WreckedMachines/walk_build.py <out folder> [--save NAME] [--record-as NAME]

It writes <out>/walk_build.json (each station's rect as built, what each step read) and saves NAME (default
WRECKEDMACHINES_0.1.0_WALK) once the stations stand; walk_stage then loads that save. Exit 0 built; 1 a station was refused
(the line names it); 2 could not look (no bridge, no fresh map).

The stations are staged with the stage-6 scenes' own helpers (validation.py: _start, _build, _ground_wreck,
_give_repair, _study_on), through a small stand-in for the modcheck test object, so the map shows what the checks staged:
  W1-W4 every machine line in a row of four: Wrecked, Kludged, Refurbished and the original machine, five lines a station,
     the first beside the base game's slag and rubble (levels_told_apart, the machine lines);
  W5 a wrecked smelter on factory floor with its repair to Kludged ordered and a colonist at work on it, stopped at the
     first read that says "working" (repair_on_the_machine); the work is done by the quicktest's own colonists (crew());
  W6 a wrecked power cell with its study on and a researcher, stopped after the first study session (study_opens_research);
  W7 a Kludged smelter with its last project finished and an Ancient Component lying beside it (last_repair_needs_component);
  W8 a sign at the colony for what the map cannot hold: the Mod Settings screen and where wrecks are found.
No station shows a finished event (no blast, no collapse), so no START twin is owed (walk_twins.py).
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (UTILS, os.path.join(UTILS, "modcheck"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

MOD = "WreckedMachines"
SAVE = "WRECKEDMACHINES_0.1.0_WALK"
LEVELS = ("wrecked", "kludged", "refurbished", "original")
ROWS = 5                 # machine lines in one block of the level rows


def block_name(lines, b):
    """The level rows' station name for the block that starts at line index b."""
    part = lines[b:b + ROWS]
    return "Machine levels: %s to %s" % (part[0], part[-1])
# budget: danger=a repair or a study that never starts holds the walk build (and the game's lock) for ever; measured need: the
# Kludged smelter repair read "working" 2500 to 5000 ticks after its order on fresh maps (sc_repair_on_machine, visit 1,
# 2026-12-13) and a first study session came within 80000 ticks (journey runs 13 and 14); the limit is about 10 x the repair
# and 1.5 x the slowest study, and a station that does not reach its state is refused by name (exit 1), never kept silently
REPAIR_MAX_TICKS = 50000
STUDY_MAX_TICKS = 120000
STEP = 1000


class Refused(Exception):
    pass


class _Stage(object):
    """The modcheck test object's surface that validation.py's staging helpers use: bridge_call, _guard, session, anchor,
    and attribute storage (t._wm_ms, t._wm_built)."""

    def __init__(self, bridge, anchor):
        self.B = bridge
        self.session = bridge
        self.anchor = anchor

    def bridge_call(self, tool, **kw):
        return self.B.call(tool, **kw)

    def _guard(self):
        return True

    def get(self, k, default=None):
        return self.__dict__.get(k, default)


def main(argv):
    out = argv[0] if argv and not argv[0].startswith("--") else os.path.join(REPO, "Transient", "wreckedmachines_walk")
    save = argv[argv.index("--save") + 1] if "--save" in argv else SAVE
    record_as = argv[argv.index("--record-as") + 1] if "--record-as" in argv else save
    os.makedirs(out, exist_ok=True)
    import reviewmap
    import look_changed_labels as LC
    rec = {"save": save, "steps": []}

    def note(k, v):
        rec["steps"].append({k: v})
        print(k, str(v)[:300], flush=True)

    try:
        B = reviewmap.LiveBridge()
    except Exception as e:  # noqa: BLE001
        print("COULD NOT LOOK: no bridge: %s" % e)
        return 2
    import subprocess
    p = subprocess.run([sys.executable, os.path.join(REPO, "src", "RimMandrake", "bridgetools", "prove_quicktest_world.py")],
                       cwd=REPO, capture_output=True, text=True, timeout=900)
    note("quicktest", (p.stdout or "").strip().splitlines()[-1:] + ["rc=%d" % p.returncode])
    if p.returncode != 0:
        print("COULD NOT LOOK: no fresh quicktest map")
        return 2
    import validation as V
    mi = B.call("jawa/map_info")
    sx, sz = int(mi.get("sizeX") or 250), int(mi.get("sizeZ") or 250)
    x0, z0 = sx // 2, sz // 2
    t = _Stage(B, (x0, z0))
    note("map", "%dx%d, centre %d,%d" % (sx, sz, x0, z0))

    def advance_until(done, limit):
        ticks = 0
        while ticks < limit:
            if done():
                return ticks
            B.ticks(STEP)
            ticks += STEP
        return ticks if done() else None

    def crew(work):
        """The quicktest's own colonists with `work` switched on (priority 1). A colonist spawned by jawa/spawn_pawn lay down
        at once and threw a NullReferenceException in Toils_LayDown.ApplyBedThoughts every tick, and no repair was done in
        50000 ticks (walk build 1, 2026-12-13), so the walk's work is done by the colonists the game started with."""
        cols = (B.call("rimworld/list_colonists", currentMapOnly=True) or {}).get("colonists") or []
        ids = []
        for c in cols:
            pid = str(c.get("pawnId") or "").replace("Thing_", "")
            r = B.call("jawa/set_work_priority", pawnId=pid, workType=work, priority=1) or {}
            if r.get("success") is True:
                ids.append(pid)
        if not ids:
            raise Refused("no colonist of the quicktest can take %s: %s" % (work, [c.get("name") for c in cols]))
        return ids

    stations = {}
    try:
        ms = t._wm_ms = V._start(t, "walk_build")          # every line on, every setting shipped, no project of this mod done
        note("lines", sorted(ms))
        B.call("jawa/weather_set", weather="Clear", lockWeather=True)
        # the stations' ground, open to the sky: the quicktest map put W2's steel inside marble under a thick rock roof, where
        # no colonist could reach it, and the repair got its components and never its steel (walk build 3, 2026-12-13)
        area = "%d,%d,%d,%d" % (x0 - 80, z0 - 40, 120, 90)
        note("cleared", (B.call("jawa/destroy_batch", rects=area, categories="Plant,Item,Filth,Building") or {}).get("perCategory"))
        note("unroofed", (B.call("jawa/set_roof_batch", ops="None:" + area) or {}).get("cellsChanged"))

        # W1: every line, Wrecked | Kludged | Refurbished | the original, ten rows a block, two blocks side by side
        def cell(row, col):
            """Four blocks of ROWS rows, two by two: one block's rect fits one capture (a 76 x 72 rect of all twenty rows
            did not fit the viewport, walk build 6, 2026-12-13)."""
            b = row // ROWS
            return x0 - 70 + (b % 2) * 36 + col * 8, z0 - 30 + (b // 2) * 36 + (row % ROWS) * 6
        refused = []
        for r, k in enumerate(sorted(ms)):
            for c, lvl in enumerate(LEVELS):
                d = ms[k].get(lvl)
                if not d:
                    refused.append((k, lvl, "no def"))
                    continue
                try:
                    V._build(t, d, *cell(r, c))
                except V.ExpectationFailed as e:
                    refused.append((k, lvl, str(e)[:120]))
        V._items(t, V.SLAG, x0 - 42, z0 - 30, 3)     # inside the first block, east of its fourth column
        V._items(t, V.RUBBLE, x0 - 42, z0 - 24, 1)
        note("W1 refused", refused)
        if len(refused) > len(ms):            # an original that needs a mod off this list may refuse; a level never may
            raise Refused("W1: %d builds refused: %s" % (len(refused), refused[:6]))
        if any(lvl != "original" for _, lvl, _ in refused):
            raise Refused("W1: a level of this mod did not stand: %s" % [r for r in refused if r[1] != "original"][:6])
        lines = sorted(ms)
        for b in range(0, len(lines), ROWS):
            stations[block_name(lines, b)] = [x0 - 74 + ((b // ROWS) % 2) * 36, z0 - 34 + ((b // ROWS) // 2) * 36, 36, 32]

        # W3 before W2: a study under way, the researcher at the wreck. W2 comes after it, so no wait runs on after the
        # repair reads working: the 12000 ticks of this wait finished a repair staged before it (walk build 5, 2026-12-13)
        sxw, szw = x0 + 20, z0 + 2
        cid = V._ground_wreck(t, "powercell", sxw, szw)
        note("W3 crew", crew("Research"))
        if not V._study_on(t, cid):
            raise Refused("W3: the wrecked power cell offers no study")
        cell_def = ms["powercell"]["wrecked"]
        took = advance_until(lambda: (V._study(t, cell_def).get("timesDone") or 0) >= 1, STUDY_MAX_TICKS)
        note("W3 first session after", took)
        if took is None:
            raise Refused("W3: no study session of the wrecked power cell in %d ticks: %s" % (
                STUDY_MAX_TICKS, str(V._study(t, cell_def))[:200]))
        note("W3 inspect", V._inspect(t, cid))
        stations["A study under way"] = [sxw - 6, szw - 7, 13, 13]

        # W2: a repair in the middle, ordered on the wreck, a colonist at work
        wx, wz = x0 + 20, z0 - 22
        V._finish_first(t, "smelter")
        wid = V._ground_wreck(t, "smelter", wx, wz)
        V._items(t, "Steel", wx - 3, wz - 6, 200)
        V._items(t, "ComponentIndustrial", wx, wz - 6, 10)
        note("W2 crew", crew("Construction"))
        V._give_repair(t, wid)
        took = advance_until(lambda: ((V._proof(t, "Repair", wid) or [{}])[0].get("_word") == "working"), REPAIR_MAX_TICKS)
        note("W2 repair working after", took)
        if took is None:
            raise Refused("W2: the smelter's repair never read working in %d ticks: %s" % (REPAIR_MAX_TICKS,
                                                                                          V._proof(t, "Repair", wid)))
        note("W2 inspect", V._inspect(t, wid))
        stations["A repair in the middle"] = [wx - 6, wz - 9, 13, 13]

        # W4: the last repair and the Ancient Component
        gx, gz = x0 + 20, z0 + 26
        V._finish_first(t, "smelter", "2")
        V._floor(t, V.FACTORY_FLOOR, gx - 3, gz - 3, 7, 7)
        kid = V._build(t, ms["smelter"]["kludged"], gx, gz)
        V._floor(t, V.FACTORY_FLOOR, gx - 3, gz - 3, 7, 7)
        V._items(t, "Steel", gx - 3, gz - 6, 200)
        V._items(t, "ComponentIndustrial", gx, gz - 6, 10)
        V._items(t, V.COMPONENT, gx + 5, gz, 1)
        present, ok, reason, _ = V._repair_order(t, kid)
        note("W4 order with the component allowed", (present, ok, reason))
        if not (present and ok):
            raise Refused("W4: the Kludged smelter's last order is not available with the component lying allowed: %s" % reason)
        stations["The last repair needs the Ancient Component"] = [gx - 6, gz - 8, 14, 13]
        stations["Settings and where wrecks are found"] = [x0 - 6, z0 + 40, 12, 6]
    except (Refused, V.ExpectationFailed) as e:
        print("REFUSED %s" % e)
        rec["stations"] = stations
        json.dump(rec, open(os.path.join(out, "walk_build.json"), "w"), indent=1)
        return 1
    src = "src/RimMandrake/WreckedMachines/"
    files = {
        "levels": [src + "Textures", src + "Defs/ThingDefs_Buildings", src + "Defs/MachineLines",
                   src + "Source/RM_LevelPictures.cs"],
        "A repair in the middle": [src + "Source/RM_MachineRepair.cs", src + "Source/RM_RepairJobs.cs"],
        "A study under way": [src + "Source/RM_MachineStudy.cs", src + "Defs/ResearchProjectDefs"],
        "The last repair needs the Ancient Component": [src + "Source/RM_MachineRepair.cs", src + "Defs/ThingDefs_Items"],
        "Settings and where wrecks are found": [src + "Source/WreckedMachinesMod.cs", src + "Source/RM_WreckPlacer.cs"],
    }
    looks = {
        "levels": "Each row is one machine: Wrecked, Kludged, Refurbished, then the factory mod's or the base game's own "
        "machine (the first block has the base game's slag and rubble beside it). Name each level by its picture alone; "
        "each wreck should read as a machine, not debris.",
        "A repair in the middle": "A wrecked smelter on factory floor with its repair to Kludged ordered on the machine; the "
        "colonist has brought the materials and is working on it. Select it: the text names the delivered materials and "
        "the work done. Unpause and watch it become Kludged where it stands.",
        "A study under way": "A wrecked vanometric power cell with study on; the researcher has done one session. Select it: "
        "the text shows the study rising. Unpause and watch the researcher come back after the cooldown.",
        "The last repair needs the Ancient Component": "A Kludged smelter, its last project finished, with steel, components "
        "and one Ancient Component lying beside it. Select it: Repair to Refurbished is available. Forbid the Ancient "
        "Component and select it again: the order turns unavailable and names the component.",
        "Settings and where wrecks are found": "Not on this map: Options, Mod settings, Wrecked Machines holds a switch for "
        "each machine line and the level, cost and placement values, each saying when it takes effect. Wrecks are found in "
        "ancient ruins (and rarely one on an ordinary map); a new colony on a ruin tile shows them.",
    }
    # the station numbers of walk_stage.json, whatever order the stations were built in
    blocks = [n for n in stations if n.startswith("Machine levels: ")]
    order = blocks + ["A repair in the middle", "A study under way", "The last repair needs the Ancient Component",
                      "Settings and where wrecks are found"]
    kind = lambda n: "levels" if n in blocks else n  # noqa: E731
    cells = [{"key": "W%d" % i, "name": n, "inputs": files[kind(n)] + [src + "walk_build.py"], "params": stations[n]}
             for i, n in enumerate(order, 1)]
    lab = LC.label_cells(MOD, cells, root=REPO)
    note("labels", lab.get("labels") or lab.get("why"))
    ops = []
    for c in cells:
        x, z, w, h = c["params"]
        name = LC.sign_name(c["name"], (lab.get("labels") or {}).get(c["key"]))
        ops.append(reviewmap.sign_book(max(0, x - 1), max(0, z - 1), c["key"], name, look=looks[kind(c["name"])]))
    if lab.get("notes"):
        ops.append(reviewmap.sign_book(1, 1, "W0", "Notes", more=" ".join(lab["notes"])))
    placed = reviewmap.place_signs(B, ops)
    note("signs", {k: placed.get(k) for k in ("count", "refused")})
    B.call("rimworld/pause_game", pause=True)
    r = B.call("rimworld/save_game", saveName=save)
    note("save", r.get("success", r))
    if r.get("success") is False:
        print("REFUSED save %s: %s" % (save, r))
        return 1
    note("recorded", LC.record(MOD, record_as, cells, root=REPO))
    rec["stations"] = stations
    rec["at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    json.dump(rec, open(os.path.join(out, "walk_build.json"), "w"), indent=1)
    print("BUILT %s: %d stations" % (save, len(stations)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
