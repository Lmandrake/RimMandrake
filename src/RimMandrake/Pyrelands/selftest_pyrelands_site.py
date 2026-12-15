#!/usr/bin/env python3
"""Offline selftest for the Pyrelands north-star site preparation (PYRELANDS_GREEN_MINIMAL_1).

No game, no bridge, no ModsConfig.xml, no Saves/ folder: every bridge answer comes from FakeGame
below and every machine read from a temp-dir Env. Proves each pre-flight row REFUSES the dirty
case it exists for (and names its row id), that "could not ask" is UNMEASURED and refuses, that
the manifests/defaults cannot drift from validation.py and the C# source, and that the site recipe
runs end to end, restores its toggles on failure and never overwrites a save.
Run: python3 src/RimMandrake/Pyrelands/selftest_pyrelands_site.py
"""
# selftest temp containment (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit — this
# test used to leave its temp dirs behind in the seat TMPDIR on every run.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_pyrelands_site_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import contextlib
import csv
import glob
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(ROOT, "src", "RimMandrake", "Utils")
for p in (HERE, UTILS):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ.pop("RIMFLOW_BRIDGE_SEAT", None)   # its fixtures hold as BENCH; a Relentless worker running this suite inherits the name
import preflight_pyrelands as P          # noqa: E402
import northstar_site as S               # noqa: E402
import modset_builder as mb              # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, ("" if cond else detail)))
    if not cond:
        FAILS.append(name)


def rows_by_id(rows):
    return {r.id: r for r in rows}


# ------------------------------------------------------------------ fake world + game

W, H = 40, 30                                        # synthetic hex lattice, 1200 tiles


def tid(c, r):
    return r * W + c


def hex_nbrs(t):
    c, r = t % W, t // W
    d = [(1, 0), (-1, 0), (0, 1), (0, -1)] + ([(-1, 1), (-1, -1)] if r % 2 == 0 else [(1, 1), (1, -1)])
    out = [tid(c + dc, r + dr) for dc, dr in d if 0 <= c + dc < W and 0 <= r + dr < H]
    return out


def world_rows():
    rows = {}
    for t in range(W * H):
        c, r = t % W, t // W
        lat = (r - H // 2) * 3.0                      # rows 7..22 are |lat| <= 25
        water = c < 3 or (c in (20, 21) and r < 18)   # an ocean edge + an inlet
        rows[t] = {"tile": t, "lat": lat, "long": c * 9.0 - 180, "biome": "Ocean" if water else "AridShrubland",
                   "elevation": 100, "temperature": 25.0, "rainfall": 300, "hilliness": "Flat",
                   "swampiness": 0, "pollution": 0, "waterCovered": water,
                   "riverCount": 1 if (c == 10 and 10 <= r <= 20) else 0,
                   "roadCount": 0, "mutatorCount": 0, "mutators": [], "landmark": None}
    rows[tid(30, 15)]["landmark"] = "Some Landmark"
    return rows


class FakeGame(object):
    TOOLS = {"jawa/mod_inventory", "jawa/running_mods", "jawa/get_defs", "jawa/mod_settings_field",
             "jawa/window_list_close", "rimworld/step_game_ticks", "rimworld/take_screenshot", "jawa/weather_get", "jawa/weather_set",
             "jawa/map_info", "jawa/world_mutators_get", "jawa/world_mutators_set", "jawa/list_things",
             "jawa/get_roof_batch", "jawa/cell_temperature", "rimworld/get_cell_info", "jawa/world_tile_get",
             "jawa/time_clock", "jawa/incident_queue_clear", "jawa/list_pawns", "jawa/storyteller_swap",
             "rimworld/get_ui_state", "rimworld/go_to_main_menu", "rimworld/start_debug_game_ready",
             "rimworld/get_game_info", "jawa/world_info_get", "jawa/world_tile_export", "jawa/world_neighbors",
             "jawa/world_tile_set", "jawa/world_commit", "jawa/world_tile_map_generate", "jawa/colony_found", "jawa/set_current_map",
             "jawa/spawn_pawn", "jawa/set_fog", "jawa/time_date_at", "jawa/time_set_ticks",
             "rimworld/save_game", "rimworld/load_game", "jawa/name_colony", "jawa/spawn_batch", "jawa/pawn_need",
             "jawa/world_objects_get", "jawa/settlement_remove", "rimworld/list_colonists", "jawa/colonists_every_map"}

    def __init__(self, manifest, dll_shas, faults=(), saves_dir=None):
        self.faults = set(faults)
        self.tools = set(self.TOOLS)
        self.manifest = list(manifest)
        self.dll_shas = dll_shas
        self.settings = {k: str(v) for k, v in P.DEFAULTS.items()}
        self.windows = []
        self.weather, self.storyteller, self.queue = "Clear", "Tutor", []
        self.ticks, self.abs_off, self.paused = 5000, 3600000 * 5500 // 1000, True
        self.state = "Entry"
        self.world = world_rows()
        self.maps = {1: {"tile": tid(35, 15), "biome": "AridShrubland"}}
        self.current = 1
        self.colonists = {1: ["Q0", "Q1", "Q2"]}    # map id -> colonist ids; map 1 = the quicktest colony
        self.food = []          # [(x, z, stackCount)] spawned through spawn_batch
        self.needs = {}         # pawn id -> {"Food": level}
        self.pawns = [{"id": "C%d" % i, "faction": "PlayerColony", "dead": False, "downed": False} for i in range(3)]
        self.saves_dir = saves_dir
        self.calls = []
        self.site = None
        self.settings_at_mapgen = None
        self.named = False        # unnamed colony: ticks raise the naming dialog and hop to map 1 (live 2026-10-11)
        self.saved_named = None
        self.queue_clears = 0
        if "modal" in self.faults:
            self.windows.append({"type": "Dialog_NodeTree", "optionalTitle": "a letter"})
        if "logwin" in self.faults:
            self.windows.append({"type": "EditWindow_Log", "optionalTitle": None})
        if "minimap" in self.faults:   # his full list: Dubs Mint Minimap's tab reopens itself, cannot be cleared
            self.windows.append({"type": "DubsMintMinimap.MainTabWindow_MiniMap", "optionalTitle": None})

    # --- helpers
    def _map(self):
        return self.maps[self.current]

    def call(self, tool, **p):
        self.calls.append((tool, p))
        f = self.faults
        if tool == "jawa/mod_inventory":
            ids = list(self.manifest)
            if "extra_mod" in f:
                ids.append("zylle.mapdesigner")
            if "no_odyssey" in f:
                ids.remove("ludeon.rimworld.odyssey")
            if "reorder" in f:
                ids[-1], ids[-2] = ids[-2], ids[-1]
            return {"success": True, "mods": [{"loadOrder": i, "packageId": x} for i, x in enumerate(ids)]}
        if tool == "jawa/running_mods":
            asm = p["assembly"]
            sha = self.dll_shas[asm]
            if "dll_drift" in f and asm == "FireEcologyHook":
                sha = "0" * 64
            pid = {"FireEcologyHook": "mandrake.rm.biomes", "RimMandrake.Biomes": "mandrake.rm.biomes",
                   "RimMandrake.Utinni.PyrelandsMechanics": "mandrake.rut.pyrelandsmechanics",
                   "RimMandrake.Utinni.UtinniPatches": "mandrake.rut.patches"}[asm]
            m = [{"location": "x", "mvid": "mv-" + asm, "sha256": sha, "claimedBy": [pid]}]
            if "dll_twice" in f and asm == "RimMandrake.Biomes":
                m = m * 2
            return {"success": True, "assembly": {"name": asm, "matchCount": len(m), "matches": m}}
        if tool == "jawa/get_defs":
            if "defs_fail" in f:
                return {"success": False, "message": "InvalidCastException"}
            specs = p["defs"].split(";")
            nf = ["ThingDef/RM_FE_Plant_ScorchFruit"] if "defs_missing" in f else []
            rows = [{"requested": x, "found": x not in nf, "defType": x.split("/")[0], "defName": x.split("/")[1],
                     "packageId": "mandrake.rm.biomes"} for x in specs]
            return {"success": True, "foundCount": len(specs) - len(nf), "notFound": nf, "defs": rows}
        if tool == "jawa/mod_settings_field":
            fld = p["field"]
            if p["action"] == "set":
                self.settings[fld] = p["value"]
                return {"success": True, "valueAfter": p["value"]}
            v = self.settings[fld]
            if "setting_off" in f and fld == "scorchFruitEnabled":
                v = "False"
            return {"success": True, "field": fld, "value": v}
        if tool == "rimworld/step_game_ticks":
            if "settle_refused" in f:
                return {"success": False, "message": "planted settle refusal"}
            n = int(p.get("ticks") or 0)
            first = self.ticks - self.ticks % 1000 + 200
            if first <= self.ticks:
                first += 1000
            crosses = first <= self.ticks + n
            self.ticks += n
            if not self.named and crosses and len(self.maps) > 1:
                # Faction.FactionTick: TicksGame % 1000 == 200 -> Dialog_NamePlayerFactionAndSettlement, which
                # force-pauses and makes the quicktest colony (map 1) current.
                self.windows.append({"type": "Dialog_NamePlayerFactionAndSettlement", "forcePause": True})
                self.current = 1
            return {"success": True, "status": "completed", "completedTicks": n}
        if tool == "jawa/name_colony":
            if "name_refused" in f:
                return {"success": True, "factionName": p.get("factionName"), "settlements": []}
            self.named = True
            return {"success": True, "factionName": p.get("factionName"),
                    "settlements": [{"tile": m["tile"], "name": p.get("settlementName"), "namedByPlayer": True}
                                    for m in self.maps.values()]}
        if tool == "jawa/window_list_close":
            if p.get("action") == "close":
                self.windows = [w for w in self.windows if w["type"] != p.get("typeName")
                                and not (p.get("closeAll") and p.get("typeName", "") in w["type"])]
                return {"success": True, "closedCount": 1}
            return {"success": True, "count": len(self.windows), "windows": list(self.windows)}
        if tool == "rimworld/take_screenshot":
            return {"success": True, "path": "C:/shots/x.png"}
        if tool == "jawa/weather_get":
            return {"success": True, "weather": "Rain" if "rain" in f else self.weather,
                    "storyteller": "Cassandra" if "loud" in f else self.storyteller}
        if tool == "jawa/weather_set":
            if p.get("weather"):
                self.weather = p["weather"]
            return {"success": True, "before": "x", "after": self.weather}
        if tool == "jawa/storyteller_swap":
            before = self.storyteller
            self.storyteller = p["storytellerDef"]
            return {"success": True, "before": before, "after": self.storyteller}
        if tool == "jawa/incident_queue_clear":
            self.queue_clears += 1
            n = 2 if "queue" in f else 0
            return {"success": True, "clearedCount": n, "cleared": [{"defName": "RaidEnemy"}] * n}
        if tool == "jawa/map_info":
            m = self._map()
            t = self.world[m["tile"]]
            return {"success": True, "mapId": self.current, "tile": m["tile"], "sizeX": m.get("size", 250),
                    "sizeZ": m.get("size", 250), "mapBiome": "RM_Grass" if "wrong_biome" in f else m["biome"],
                    "latitude": 40.0 if "high_lat" in f else t["lat"], "longitude": t["long"],
                    "outdoorTempNow": 52.0, "season": "Summer"}
        if tool == "jawa/world_mutators_get":
            ids = [int(x) for x in str(p["tiles"]).split(",")]
            return {"success": True, "count": len(ids), "tiles": [
                {"tile": i, "mutators": (["Caves"] if "mutators" in f else []) + self.world[i]["mutators"],
                 "landmark": self.world[i]["landmark"]} for i in ids]}
        if tool == "jawa/world_mutators_set":
            for i in str(p["tiles"]).split(","):
                self.world[int(i)]["mutators"] = []
            return {"success": True}
        if tool == "jawa/spawn_batch":
            for op in str(p["ops"]).split(";"):
                d, rest = op.split(":")
                x, z, n = [int(v) for v in rest.split(",")]
                if "no_food_land" not in f:
                    self.food.append((x, z, n))
            return {"success": True}
        if tool == "jawa/pawn_need":
            if p["action"] == "need":
                self.needs.setdefault(p["pawn"], {})[p["need"]] = p["level"]
                return {"success": True}
            return {"success": True, "needs": [{"need": k, "level": v} for k, v in self.needs.get(p["pawn"], {}).items()]}
        if tool == "jawa/list_things" and p.get("defName") == "MealSurvivalPack":
            return {"success": True, "isCompleteList": True,
                    "things": [{"def": "MealSurvivalPack", "x": x, "z": z, "stackCount": n} for x, z, n in self.food]}
        if tool == "jawa/list_things":
            return {"success": True, "things": [{"def": "Fire", "x": 10, "z": 10}], "isCompleteList": True}
        if tool == "jawa/get_roof_batch":
            x, z = [int(v) for v in p["rects"].split(",")[:2]]
            return {"success": True, "cellsRead": 1, "roofs": ["RoofRockThin" if (x + z) % 7 == 0 else "None"]}
        if tool == "jawa/cell_temperature":
            x = int(p["cell"].split(",")[0])
            t = 52.0 + (0.5 if x % 2 else -0.5)
            if "hot_spot" in f and x % 5 == 0:
                t = 70.0
            if (x * 3 + int(p["cell"].split(",")[1])) % 11 == 0:      # solid rock: no air, no temperature
                return {"success": True, "ok": False}
            return {"success": True, "ok": True, "temperature": t}
        if tool == "rimworld/get_cell_info":
            return {"success": True, "cell": {"fogged": "fog" in f, "walkable": (p["x"] * 3 + p["z"]) % 11 != 0}}
        if tool == "jawa/world_tile_get":
            ids = [int(x) for x in str(p["tiles"]).split(",")]
            return {"success": True, "tiles": [dict(self.world[i], temperature=(40.0 if "raw_temp" in f else self.world[i]["temperature"])) for i in ids]}
        if tool == "jawa/time_clock":
            return {"success": True, "ticksGame": self.ticks, "ticksAbs": self.ticks + self.abs_off,
                    "paused": "running" not in f and self.paused}
        if tool == "jawa/list_pawns":
            pw = [dict(x) for x in self.pawns]
            if "few" in f:
                pw = pw[:2]
            if "downed" in f:
                pw[0]["downed"] = True
            return {"success": True, "pawns": pw}
        # ---- site recipe
        if tool == "rimworld/get_ui_state":
            return {"success": True, "programState": self.state}
        if tool == "rimworld/go_to_main_menu":
            self.state = "Entry"
            return {"success": True}
        if tool == "rimworld/start_debug_game_ready":
            self.state = "Playing"
            if "start_timeout" in f:
                raise IOError("socket timed out")
            return {"success": True}
        if tool == "rimworld/get_game_info":
            return {"success": True, "ticksGame": self.ticks}
        if tool == "jawa/world_info_get":
            return {"success": True, "info": {"seedString": "fake-seed", "planetCoverage": 0.3}}
        if tool == "jawa/world_tile_export":
            cols = ["tile", "lat", "long", "biome", "elevation", "temperature", "rainfall", "hilliness",
                    "swampiness", "pollution", "tempMin", "tempMax", "seasonalShift", "riverDist", "feature",
                    "featureId", "waterCovered", "roadCount", "riverCount", "mutatorCount"]
            with open(p["path"], "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(cols)
                for t, r in sorted(self.world.items()):
                    w.writerow([t, r["lat"], r["long"], r["biome"], r["elevation"], r["temperature"],
                                r["rainfall"], r["hilliness"], 0, 0, 0, 0, 0, 0, "", -1,
                                1 if r["waterCovered"] else 0, r["roadCount"], r["riverCount"],   # the live export's 1/0
                                len(r["mutators"])])
            return {"success": True, "path": p["path"], "tilesTotal": len(self.world)}
        if tool == "jawa/world_neighbors":
            with open(p["path"], "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["tile", "n0", "n1", "n2", "n3", "n4", "n5"])
                for t in sorted(self.world):
                    nb = hex_nbrs(t)
                    w.writerow([t] + nb + [-1] * (6 - len(nb)))
            return {"success": True, "path": p["path"]}
        if tool == "jawa/world_tile_set":
            ids = [int(x) for x in str(p["tiles"]).split(",")]
            for i in ids:
                r = self.world[i]
                r.update(biome=p["biome"], temperature=float(p["temperature"]), rainfall=p["rainfall"],
                         elevation=p["elevation"], hilliness=p["hilliness"])
            return {"success": True, "written": len(ids), "tiles": [dict(self.world[i]) for i in ids]}
        if tool == "jawa/world_commit":
            return {"success": True, "steps": [{"step": "redraw", "status": "ok"}]}
        if tool == "jawa/colony_found":
            return {"success": True, "tile": p.get("tile")}
        if tool == "jawa/world_tile_map_generate":
            self.settings_at_mapgen = self.settings.copy()
            if "mapgen_fail" in f:
                return {"success": True, "wasAlreadyGenerated": False, "mapSize": {"x": 250, "z": 250},
                        "mapFinalize": {"failedSteps": ["GenStep_Animals"]}, "mapId": 9}
            mid = 1 + max(self.maps)
            self.maps[mid] = {"tile": p["tile"], "biome": self.world[p["tile"]]["biome"], "size": p["sizeX"]}
            self.site = p["tile"]
            return {"success": True, "wasAlreadyGenerated": False, "mapSize": {"x": p["sizeX"], "z": p["sizeZ"]},
                    "mapFinalize": {"failedSteps": [], "steps": []}, "mapId": mid, "mapIndex": 1,
                    "pawnCount": 40, "thingCount": 9000}
        if tool == "jawa/set_current_map":
            if p["mapId"] not in self.maps:
                return {"success": False, "message": "no map %s" % p["mapId"]}
            prev, self.current = self.current, p["mapId"]
            return {"success": True, "mapId": self.current, "previousMapId": prev}
        if tool == "jawa/world_objects_get":
            rows = [{"id": 100 + m, "isSettlement": True, "tile": v["tile"], "faction": "PlayerColony", "label": "map%d" % m}
                    for m, v in sorted(self.maps.items())]
            if p.get("tiles"):
                rows = [r for r in rows if str(r["tile"]) in p["tiles"].split(",")]
            if p.get("faction"):
                rows = [r for r in rows if r["faction"] == p["faction"]]
            return {"success": True, "count": len(rows), "objects": rows}
        if tool == "jawa/settlement_remove":
            m = int(p["settlementId"]) - 100
            if "abandon_fails" in f or m not in self.maps:
                return {"success": False, "message": "no settlement %s" % p["settlementId"]}
            del self.maps[m]
            self.colonists.pop(m, None)
            if self.current == m:
                self.current = max(self.maps)
            return {"success": True, "destroyed": True, "hasMap": True}
        if tool == "jawa/colonists_every_map":
            # the companion's main-thread roster of every map (JawaBenchColonistRosterTools.cs); fault
            # "no_roster_tool" is a companion built before the tool
            if "no_roster_tool" in f:
                return {"success": False, "message": "Unknown tool jawa/colonists_every_map"}
            rows = [{"pawnId": i, "mapIndex": m, "spawned": True} for m, v in sorted(self.colonists.items()) for i in v]
            rows += [{"pawnId": "GHOST", "mapIndex": 99, "spawned": True}] if "offsite_ghost" in f else []
            # fault "carried": a pawn on the CURRENT map that another pawn carries (unspawned); the current-map
            # list_colonists leaves it out, the main-thread roster lists it on its own map
            rows += [{"pawnId": "CARRIED", "mapIndex": self.current, "spawned": False}] if "carried" in f else []
            # fault "corpse_on_site": a colonist that died on the CURRENT map (the companion lists dead pawns whose
            # corpses lie on a map; the current-map list_colonists does not). Steve1 2026-12-15: a flamefang bite killed
            # the venom subject and its corpse read as "1 colonist(s) live OFF the site map" -> four rows RESTART.
            rows += [{"pawnId": "CORPSE", "mapIndex": self.current, "spawned": False, "dead": True}] \
                if "corpse_on_site" in f else []
            return {"success": True, "colonists": rows, "readErrors": []}
        if tool == "rimworld/list_colonists":
            if "off_thread" in f and not p.get("currentMapOnly"):
                # RimWorld 1.7 MapPawns.AssertMainThread (Steve1 2026-12-05)
                return {"success": False, "message": "Accessing map pawns off main thread - this is never allowed"}
            if p.get("currentMapOnly"):
                ids = list(self.colonists.get(self.current, []))
            else:
                ids = [i for v in self.colonists.values() for i in v]
            if "offsite_ghost" in f and not p.get("currentMapOnly"):
                ids.append("GHOST")
            return {"success": True, "colonists": [{"id": i} for i in ids]}
        if tool == "jawa/spawn_pawn":
            ids = ["S%d" % i for i in range(p["count"])]
            self.colonists.setdefault(self.current, []).extend(ids)
            return {"success": True, "pawns": [{"id": i} for i in ids]}
        if tool == "jawa/set_fog":
            return {"success": True, "foggedCellsBefore": 9000, "foggedCellsNow": 0}
        if tool == "jawa/time_date_at":
            # Summer = quadrum index 1 of each year (quadrum = 900000 ticks) for the north.
            q = (int(p["ticksAbs"]) // 900000) % 4
            return {"success": True, "season": "Summer" if q == 1 else "Spring"}
        if tool == "jawa/time_set_ticks":
            self.ticks = int(p["ticks"])
            return {"success": True, "ticksGameAfter": self.ticks}
        if tool == "rimworld/save_game":
            if "save_wrong_slot" in f:
                victim = sorted(x for x in os.listdir(self.saves_dir) if x.endswith(".rws"))[0]
                with open(os.path.join(self.saves_dir, victim), "ab") as fh:
                    fh.write(b"clobbered")
            with open(os.path.join(self.saves_dir, p["saveName"] + ".rws"), "wb") as fh:
                fh.write(b"<savegame/>")
            self.saved_named = self.named
            return {"success": True}
        if tool == "rimworld/load_game":
            if "missing_mods" in f and not p.get("ignoreModCompatibility"):
                # the bridge's pre-check: the save records a mod the running load lacks; nothing loads, no dialog
                self.missing_refusals = getattr(self, "missing_refusals", 0) + 1
                return {"success": False, "code": "save.missing_mods", "message": "1 mod(s) not active: owlchemist.cherrypicker"}
            self.state = "Playing"
            # MEASURED 2026-10-11: the reloaded pilot fixture came up on the quicktest colony (tile 52347)
            self.current = 1 if "load_on_colony" in f and 1 in self.maps else max(self.maps)
            if self.saved_named is not None:
                self.named = self.saved_named
            return {"success": True}
        raise RuntimeError("fake: unknown tool %s" % tool)


# ------------------------------------------------------------------ fake environment

class FakeEnv(P.Env):
    def __init__(self, tmp, manifest, faults=()):
        self.faults = set(faults)
        self.root = os.path.join(tmp, "repo")
        self.mods_dir = os.path.join(tmp, "Mods")
        self.config_dir = os.path.join(tmp, "Config")
        self.player_log = os.path.join(tmp, "Player.log")
        self.saves_dir = os.path.join(tmp, "Saves")
        self.python = sys.executable
        self._manifest = manifest
        self.dll_shas = {}
        for d in (self.config_dir, self.saves_dir):
            os.makedirs(d, exist_ok=True)
        for repo_dll, dep_rel, _pid in P.DLLS:
            body = ("dll:" + repo_dll).encode()
            stamp = b"# project: x.csproj\n# dll: abc\n"
            for base, rel in ((self.root, repo_dll), (self.mods_dir, dep_rel)):
                path = os.path.join(base, rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as fh:
                    fh.write(body)
                with open(path + ".srchash", "wb") as fh:
                    fh.write(stamp + (b"drift" if ("stamp_drift" in self.faults and base == self.mods_dir) else b""))
            self.dll_shas[os.path.basename(repo_dll)[:-4]] = hashlib.sha256(body).hexdigest()
        for d in P.DEPLOYED_DIRS:
            os.makedirs(os.path.join(self.mods_dir, d), exist_ok=True)
            with open(os.path.join(self.mods_dir, d, "About.xml"), "w") as fh:
                fh.write("<x/>")
        log = ["RimWorld 1.6"]
        log += ["Config error in RM_FE_Ground_Sand: burnedDef is flammable"] * (1 if "log_burn5" in self.faults else 0)
        if "log_nre" in self.faults:
            log.append("Exception in GenStep_Animals: NullReferenceException at CommonalityOfAnimal")
        if "log_xref" in self.faults:
            log.append("Could not resolve cross-reference to Verse.PawnKindDef named RSW_Gizka")
        with open(self.player_log, "w") as fh:
            fh.write("\n".join(log) + "\n")
        with open(os.path.join(self.config_dir, "Mod_123_RM_PyrelandsMod.xml"), "w") as fh:
            fh.write("<SettingsBlock><ModSettings><scorchFruitEnabled>True</scorchFruitEnabled></ModSettings></SettingsBlock>")
        # The shape Scribe_Collections really writes for a Dictionary: parallel <keys>/<values> lists (measured on a
        # live Config/Mod_*.xml 2026-10-22). The old <li><key>..</key><value>..</value></li> fixture matched the old
        # wrong regex, so the test passed while a real OFF toggle read "absent (ON)".
        pyre = "False" if "biome_off" in self.faults else "True"
        with open(os.path.join(self.config_dir, "Mod_456_RM_BiomesMod.xml"), "w") as fh:
            fh.write("<SettingsBlock><ModSettings><enabled><keys><li>Warscar</li><li>Pyrelands</li></keys>"
                     "<values><li>True</li><li>%s</li></values></enabled></ModSettings></SettingsBlock>" % pyre)
        self._born = 2000.0 if "deploy_after_launch" not in self.faults else 500.0
        for dp, _dn, fn in os.walk(self.mods_dir):
            for x in fn:
                os.utime(os.path.join(dp, x), (1000.0, 1000.0))

    def run(self, argv, timeout=600):
        a = " ".join(str(x) for x in argv)
        if "bridge who" in a:
            if getattr(self, "released", False):
                return 0, "bridge is free"
            other = "FOUNDRY" if P.SEAT == "BENCH" else "BENCH"
            return 0, "bridge held by %s since 2026-10-01T15:26:45Z" % (other if "other_seat" in self.faults else P.SEAT)
        if "bridge release" in a:
            self.released = True
            return 0, "released"
        if "deploy_custom_mods.py" in a:
            if "deploy_drift" in self.faults and "biomes" in a:
                return 1, "RimMandrake.Biomes mandrake.rm.biomes\n    ~  Biomes/Pyrelands/Defs/x.xml\n"
            return 0, "UtinniPatches mandrake.rut.patches\n    in sync (40 files)\n"
        if "modset_builder.py" in a:
            return 0, "restored"
        raise RuntimeError("fake env: unexpected command %s" % a)

    def manifest(self):
        return list(self._manifest), [], []

    def stamp_status(self, repo_dll):
        if "src_drift" in self.faults and "UtinniPatches" in repo_dll:
            return "MISMATCH", ["Foo.cs: hash in stamp does not match committed source"]
        return "MATCH", []

    def loadavg(self):
        return {"load_high": 12.0, "load_unknown": None}.get(
            next((x for x in self.faults if x.startswith("load_")), ""), 1.5)

    def run_wsl(self, argv, timeout=600):
        self.wsl_calls = getattr(self, "wsl_calls", []) + [list(argv)]
        argv = [a for a in argv if a != "env" and not a.startswith("AGENT_SEAT=")]
        return self.run(["py" if a == "python3" else a for a in argv], timeout)

    def log_birth(self):
        return self._born


MANIFEST = (["brrainz.harmony", "ludeon.rimworld"] + list(P.DLCS) +
            ["brrainz.rimbridgeserver", "mandrake.rm.biomes", "mandrake.rut.patches",
             "mandrake.rsw.swbestiary"])


@contextlib.contextmanager
def quiet():
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        yield buf
    finally:
        sys.stdout = old


def run_gate(gate, faults=(), **kw):
    tmp = tempfile.mkdtemp(prefix="pyre_site_")
    try:
        env = FakeEnv(tmp, MANIFEST, faults)
        g = FakeGame(MANIFEST, env.dll_shas, faults, saves_dir=env.saves_dir)
        g.state, g.current = "Playing", 1
        if gate == "A":
            rows, out = P.gate_a(g, env, os.path.join(tmp, "snap"))
        elif gate == "B":
            g.maps[2] = {"tile": tid(15, 15), "biome": P.BIOME, "size": 250}
            g.current = 2
            g.world[tid(15, 15)]["temperature"] = 50.0
            rows, out = P.gate_b(g, env, tile=tid(15, 15), expect_temp=50.0)
        else:
            snap = os.path.join(tmp, "snap")
            P.snapshot_settings(env, snap)
            with open(os.path.join(env.config_dir, "Mod_123_RM_PyrelandsMod.xml"), "a") as fh:
                fh.write("<!-- edited by a toggle -->")
            g.settings["burnLineEnabled"] = "False"
            rows, out = P.gate_c(g, env, snap, "Cassandra", restore_tier=kw.get("restore_tier", False))
        return rows_by_id(rows), rows, out, g, env
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------------------------------ tests

def test_tier():
    t = mb.TIERS.get("pyrelands")
    check("tier pyrelands exists", t is not None)
    if not t:
        return
    check("tier dlc True (owner 2026-09-19)", t["dlc"] is True)
    check("tier want = plan 3.1 + mandrake.rm.patches (285a403024) + Character Editor (owner 2026-11-25), no Tribes mod",
          set(t["want"]) == {mb.BRIDGE, mb.CHARACTER_EDITOR, "mandrake.rm.biomes", "mandrake.rut.patches", "mandrake.rm.patches",
                                                    "mandrake.rsw.swbestiary"})
    ex = set(t["forbid"])
    # RIMMANDRAKE_TRACE_PYRE_FIREHAWK_TURNS_MANHUNTER_IN_BURN_WALK: Pyrelands 0.1.0 is the biome alone and the Tribes mod stays
    # out of its test lists (VERSION.json scope, by card 2026-11-13). Visit 2 loaded it: its fire rite answered the fire clock,
    # lit the front in the tribal leader's name, and a wild fire-hawk burned in that fire rolled vanilla revenge ("Fire-hawk
    # revenge", tick 845150) and stopped burn_line_burned_share. Every tier that tests Pyrelands forbids it.
    tribes = "mandrake.rut.pyrelandsmechanics"
    for name in ("pyrelands", "pyrelands_rite", "ratchet_pilot", "biomes_sprint"):
        tt = mb.TIERS.get(name) or {}
        check("tier %s neither wants nor allows the Tribes mod" % name,
              tribes not in tt.get("want", ()) and tribes in tt.get("forbid", ()), (tt.get("want"), tt.get("forbid")))
    check("preflight deploys and checks no Tribes DLL",
          all(pid != tribes for _r, _d, pid in P.DLLS) and "PyrelandsMechanics" not in P.DEPLOYED_DIRS
          and not any("PyrelandsMechanics" in a for plan in P.DEPLOY_PLANS for a in plan), (P.DLLS, P.DEPLOYED_DIRS, P.DEPLOY_PLANS))
    check("tier excludes transitions/mapdesigner/BCP", {"m00nl1ght.geologicallandforms",
          "m00nl1ght.geologicallandforms.biometransitions", "zylle.mapdesigner",
          "kopp.biomecompatibilityproject"} <= ex)
    # Alpha Biomes was retired 2026-10-18 (infrastructure/state/facts/retired_mods.json) and no composed
    # entry of mandrake.rm.biomes depends on it any more, so the fake install below carries it nowhere.
    check("alphabiomes is a retired donor (retired_mods.json, 2026-10-18)", mb._is_retired_donor("sarg.alphabiomes"))

    def rec(pid, deps=()):
        return {"packageId": pid, "name": pid, "deps": list(deps), "after": [], "before": []}
    inst = {p: rec(p) for p in ["ludeon.rimworld", "brrainz.harmony", mb.BRIDGE, mb.CHARACTER_EDITOR, "mandrake.rut.patches",
                                "mandrake.rm.patches",
                                "mandrake.rsw.swbestiary", "mandrake.rut.pyrelandsmechanics"]
            + list(P.DLCS)}
    inst["mandrake.rm.biomes"] = rec("mandrake.rm.biomes")
    ordered, missing, banned = mb.resolve_tier("pyrelands", inst)
    check("resolve_tier clean: nothing missing/banned", not missing and not banned, (missing, banned))
    inst["sarg.alphabiomes"] = rec("sarg.alphabiomes")
    inst["mandrake.rm.biomes"] = rec("mandrake.rm.biomes", ["sarg.alphabiomes"])
    _o, _m, banned_r = mb.resolve_tier("pyrelands", inst)
    check("resolve_tier refuses the retired alphabiomes if a dep pulls it back", any("sarg.alphabiomes" in r for r in banned_r), banned_r)
    inst["mandrake.rm.biomes"] = rec("mandrake.rm.biomes")
    del inst["sarg.alphabiomes"]
    check("resolve_tier carries all 5 DLCs", all(d in ordered for d in P.DLCS))
    inst["zylle.mapdesigner"] = rec("zylle.mapdesigner")
    inst["mandrake.rut.patches"] = rec("mandrake.rut.patches", ["zylle.mapdesigner"])
    _o, _m, banned = mb.resolve_tier("pyrelands", inst)
    check("resolve_tier refuses a forbidden mod pulled in by closure", any("zylle.mapdesigner" in r for r in banned), banned)
    inst["mandrake.rut.patches"] = rec("mandrake.rut.patches", [tribes])
    _o, _m, banned_t = mb.resolve_tier("pyrelands", inst)
    check("resolve_tier refuses the Tribes mod pulled in by closure", any(tribes in r for r in banned_t), banned_t)
    inst["mandrake.rut.patches"] = rec("mandrake.rut.patches", ["zylle.mapdesigner"])
    # main() must refuse too (plan-only, no ModsConfig write): patch scan + --tier
    old_scan = mb.scan
    mb.scan = lambda: inst
    try:
        with quiet() as buf:
            old_argv = sys.argv
            sys.argv = ["modset_builder.py", "--tier", "pyrelands"]
            try:
                rc = mb.main()
            finally:
                sys.argv = old_argv
        check("modset_builder --tier pyrelands (plan) refuses a banned closure", rc == 1 and "REFUSING" in buf.getvalue(),
              buf.getvalue()[-300:])
    finally:
        mb.scan = old_scan


def test_manifests_match_suite():
    sys.path.insert(0, UTILS)
    spec = importlib.util.spec_from_file_location("pyre_validation", os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    check("PLANTS == validation.PLANT_MANIFEST", set(P.PLANTS) == set(v.PLANT_MANIFEST))
    check("ANIMALS == validation.ANIMAL_MANIFEST (16)", set(P.ANIMALS) == set(v.ANIMAL_MANIFEST) and len(P.ANIMALS) == 16)
    check("site isolation == validation ISOLATION_OFF", set(v.ISOLATION_OFF) <= set(S.ISOLATION_OFF),
          (sorted(v.ISOLATION_OFF), sorted(S.ISOLATION_OFF)))
    check("SETTINGS type == validation SETTINGS", P.SETTINGS == v.SETTINGS)
    cs = open(os.path.join(HERE, "Source", "PyrelandsTuning.cs"), encoding="utf-8").read()
    q = re.search(r"StandingBurnQuietTicks\s*=\s*([\d_]+)", cs)
    w = re.search(r"BurnWatchIntervalTicks\s*=\s*([\d_]+)", cs)
    check("burn_line arm constants == PyrelandsTuning (quiet/watch)",
          bool(q and w) and int(q.group(1).replace("_", "")) == v.BURN_QUIET_TICKS
          and int(w.group(1).replace("_", "")) == v.BURN_WATCH_TICKS and v.BURN_STAGED_WAIT_TICKS > 4 * v.BURN_RETRY_TICKS)
    ow = re.search(r"OpeningFrontWindowTicks\s*=\s*([\d_]+)", cs)
    check("opening_front old-save window == PyrelandsTuning.OpeningFrontWindowTicks",
          bool(ow) and int(ow.group(1).replace("_", "")) == v.OPENING_WINDOW)
    check("burn_line chain is registered and skipped in the main split",
          any(c[0] == "burn_line" for c in v.suite.chains), [c[0] for c in v.suite.chains])
    check("northstar_plan main split skips burn_line",
          "--skip-chains embergrass_regrow,burn_line" in open(os.path.join(HERE, "northstar_plan.py"), encoding="utf-8").read())


def test_defaults_match_source():
    src = open(os.path.join(HERE, "Source", "RM_PyrelandsMod.cs"), encoding="utf-8").read()
    tun = open(os.path.join(HERE, "Source", "PyrelandsTuning.cs"), encoding="utf-8").read()
    block = src[src.index("class RM_PyrelandsSettings"):src.index("public override void ExposeData")]
    found = {}
    for m in re.finditer(r"public static (bool|int|float|string) (\w+) = ([^;]+);", block):
        typ, name, val = m.groups()
        val = val.strip()
        cm = re.match(r"PyrelandsTuning\.(\w+)", val)
        if cm:
            val = re.search(r"const \w+ %s = ([^;]+);" % cm.group(1), tun).group(1)
        elif re.fullmatch(r"[A-Z]\w*", val):   # a const of the settings class itself (AshDustingDefault)
            val = re.search(r"const \w+ %s = ([^;]+);" % val, src).group(1)
        val = val.rstrip("f").strip('"')
        found[name] = (val == "true") if typ == "bool" else (val if typ == "string" else float(val))
    check("DEFAULTS covers every static settings field", set(found) == set(P.DEFAULTS),
          sorted(set(found) ^ set(P.DEFAULTS)))
    diff = {k: (found[k], P.DEFAULTS[k]) for k in found if k in P.DEFAULTS
            and P._norm_val(found[k]) != P._norm_val(P.DEFAULTS[k])}
    check("DEFAULTS values == C# initialisers", not diff, diff)
    # Owner card 2026-11-13: biomeGenerationEnabled ships OFF, labelled unsupported.
    check("biomeGenerationEnabled ships off", found.get("biomeGenerationEnabled") is False,
          found.get("biomeGenerationEnabled"))
    check("biomeGenerationEnabled scribe default is off",
          'Look(ref biomeGenerationEnabled, "biomeGenerationEnabled", false)' in src)
    lab = re.search(r'CheckboxLabeled\("([^"]*)", ref biomeGenerationEnabled,\s*"([^"]*)"', src)
    check("biomeGenerationEnabled label says unsupported",
          bool(lab) and "unsupported" in lab.group(1).lower() and "unsupported" in lab.group(2).lower(),
          lab and lab.groups())


def test_gate_a():
    by, rows, out, g, _env = run_gate("A")
    check("gate A clean: every row PASS", all(r.status == P.PASS for r in rows), [(r.id, r.status, r.observed) for r in rows if r.status != P.PASS])
    check("gate A clean: verdict ok", P.verdict(rows)[0])
    check("gate A records a def fingerprint", bool(out.get("def_fingerprint")))
    check("gate A records storyteller for gate C", out.get("storyteller_before") == "Tutor")
    for fault, rid, want in (("other_seat", "3.8.1", P.FAIL), ("deploy_after_launch", "3.8.2", P.FAIL),
                             ("extra_mod", "3.8.3", P.FAIL), ("no_odyssey", "3.8.3", P.FAIL),
                             ("reorder", "3.8.3", P.FAIL), ("deploy_drift", "3.2.1", P.FAIL),
                             ("stamp_drift", "3.8.4", P.FAIL), ("src_drift", "3.8.4", P.FAIL),
                             ("dll_twice", "3.2.3", P.FAIL), ("dll_drift", "3.2.3", P.FAIL),
                             ("defs_missing", "3.8.5", P.FAIL), ("defs_fail", "3.8.5", P.UNMEASURED),
                             ("setting_off", "3.3", P.FAIL), ("biome_off", "3.3", P.FAIL),
                             ("log_nre", "3.8.7", P.FAIL), ("log_xref", "3.8.7", P.FAIL),
                             ("log_burn5", "3.8.7", P.FAIL), ("load_high", "3.8.12", P.FAIL),
                             ("load_unknown", "3.8.12", P.UNMEASURED), ("modal", "3.8.dialogs", P.FAIL)):
        by, rows, _o, _g, _e = run_gate("A", [fault])
        ok, bad = P.verdict(rows)
        check("gate A %-19s -> %s %s, run refused" % (fault, rid, want),
              by[rid].status == want and not ok and rid in [r.id for r in bad], (by[rid].status, by[rid].observed))
        others = [r.id for r in rows if r.status != P.PASS and r.id != rid]
        check("gate A %-19s -> no collateral rows" % fault, not others, others)
    by, rows, _o, g, _e = run_gate("A", ["logwin"])
    check("benign log window is closed, not refused", by["3.8.dialogs"].status == P.PASS and not g.windows)
    by, rows, _o, _g, _e = run_gate("A", ["extra_mod", "log_nre", "other_seat"])
    bad_ids = sorted(r.id for r in P.verdict(rows)[1])
    check("gate A reports ALL failures together (GPT #20)", bad_ids == ["3.8.1", "3.8.3", "3.8.7"], bad_ids)
    g2 = FakeGame(MANIFEST, {}, ())
    g2.tools.discard("jawa/running_mods")
    tmp = tempfile.mkdtemp()
    try:
        env = FakeEnv(tmp, MANIFEST)
        r = P.a_loaded_assemblies(g2, env)
        check("missing bridge tool -> UNMEASURED, never PASS", r.status == P.UNMEASURED, r.observed)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_gate_b():
    by, rows, out, g, _e = run_gate("B")
    check("gate B clean: every row PASS", all(r.status == P.PASS for r in rows), [(r.id, r.status, r.observed) for r in rows if r.status != P.PASS])
    check("gate B sampled >= 20 unroofed cells", len(out["site"]["temps"]) >= 20)
    temp_cells = [c[1]["cell"] for c in g.calls if c[0] == "jawa/cell_temperature"]
    roofed = [c for c in temp_cells if sum(int(v) for v in c.split(",")) % 7 == 0]
    check("gate B never samples a roofed cell", temp_cells and not roofed, roofed)
    burn = P.sample_cells((250, 250), 60, out["site"]["tile"], avoid={(10, 10)})
    check("gate B cell sampler honours the burning-cell avoid set", (10, 10) not in burn)
    for fault, rid in (("wrong_biome", "3.8.8"), ("mutators", "3.8.8"), ("high_lat", "3.8.8"),
                       ("raw_temp", "3.8.8"), ("hot_spot", "3.8.8"), ("fog", "3.8.8"),
                       ("rain", "3.8.9"), ("running", "3.8.9"), ("loud", "3.8.10"), ("queue", "3.8.10"),
                       ("few", "3.8.11"), ("downed", "3.8.11"), ("modal", "3.8.dialogs-B")):
        by, rows, _o, _g, _e = run_gate("B", [fault])
        check("gate B %-12s -> %s FAIL, run refused" % (fault, rid),
              by[rid].status == P.FAIL and not P.verdict(rows)[0], (by[rid].status, by[rid].observed))
    # visit 2 (2026-11-21): gate B refused the full-list walk site on the minimap tab alone
    by, rows, _o, _g, _e = run_gate("B", ["minimap"])
    check("gate B passes with only the full list's minimap tab open", by["3.8.dialogs-B"].status == P.PASS,
          (by["3.8.dialogs-B"].status, by["3.8.dialogs-B"].observed))
    by, rows, _o, _g, _e = run_gate("B", ["minimap", "modal"])
    check("gate B still refuses a modal beside the minimap tab", by["3.8.dialogs-B"].status == P.FAIL,
          (by["3.8.dialogs-B"].status, by["3.8.dialogs-B"].observed))


def test_gate_c():
    by, rows, _o, g, _e = run_gate("C")
    check("gate C settings files restored byte-exact", by["C.settings_files"].status == P.PASS, by["C.settings_files"].observed)
    check("gate C in-memory toggle drift is set back", by["C.settings_defaults"].status == P.PASS
          and g.settings["burnLineEnabled"] == "true", g.settings["burnLineEnabled"])
    check("gate C storyteller restored", by["C.storyteller_restored"].status == P.PASS and g.storyteller == "Cassandra")
    rel = [c for c in getattr(_e, "wsl_calls", []) if "release" in c]
    check("gate C releases the bridge under WSL as this seat, then reads it free",
          by["C.bridge_released"].status == P.PASS and rel and "AGENT_SEAT=" + P.SEAT in rel[0],
          (by["C.bridge_released"].status, by["C.bridge_released"].observed, rel))
    check("gate C without --restore-tier is UNMEASURED (refuses)", by["C.tier_restored"].status == P.UNMEASURED)


def test_bridge_release_readback():
    class FakeBridgeEnv:
        def run_wsl(self, argv, timeout):
            if argv[-1] == "release":
                return 1, "release refused"
            return self.who

    env = FakeBridgeEnv()
    for rc, output in ((1, "Traceback: lock unreadable"), (0, "unexpected output"),
                       (0, "(no driver lock is readable here: the ledger's history follows, not a reading of the game)\n"
                           "bridge FREE — take it")):
        env.who = (rc, output)
        row = P.c_bridge_released(env)
        check("gate C unreadable ownership (rc %s) is UNMEASURED" % rc,
              row.status == P.UNMEASURED, row.observed)
    for holder, want in ((P.bridge_holder.identity(P.SEAT), P.FAIL), ("OTHER_SEAT", P.PASS)):
        env.who = (0, "bridge held by %s since now" % holder)
        row = P.c_bridge_released(env)
        check("gate C ownership verified for holder %s" % holder, row.status == want, row.observed)


def test_site_pure():
    rows = world_rows()
    nbrs = {t: hex_nbrs(t) for t in rows}
    tmp = tempfile.mkdtemp()
    try:
        p = os.path.join(tmp, "n.csv")
        with open(p, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["tile", "n0", "n1", "n2", "n3", "n4", "n5"])
            w.writerow([0, 1, 40, -1, -1, -1, -1])
        check("neighbour csv drops -1 padding", S.read_neighbor_csv(p) == {0: [1, 40]})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    colony = tid(35, 15)
    cands = list(S.site_candidates(rows, nbrs, colony))
    check("site candidates exist", bool(cands))
    first, patch = cands[0]
    d = S.distances_from(nbrs, colony, 50)
    check("candidate centre |lat| <= 25", all(abs(rows[c]["lat"]) <= 25 for c, _ in cands))
    check("candidate >= 10 steps from colony", all(d.get(c, 99) >= 10 for c, _ in cands))
    check("candidate patch: no water/river/road", all(not rows[t]["waterCovered"] and rows[t]["riverCount"] == 0
                                                      for _c, pt in cands for t in pt))
    check("candidate patch is 2 rings (19 interior)", len(patch) == 19, len(patch))
    check("candidate order is deterministic (|lat|, id)", cands[0][0] == sorted(
        (c for c, _ in cands), key=lambda c: (abs(rows[c]["lat"]), c))[0])
    # midsummer noon: forward, Summer, local noon
    clk = {"ticksGame": 5000, "ticksAbs": 5000 + 10 * 900000}
    tgt = S.midsummer_noon_ticks(clk, 0.0, 45.0,
                                 lambda ta: "Summer" if (ta // 900000) % 4 == 1 else "Spring")
    ta = tgt + 10 * 900000
    check("midsummer: forward in time", tgt > 5000)
    check("midsummer: lands in a Summer quadrum", (ta // 900000) % 4 == 1)
    check("midsummer: local noon at lon 45 (tz +3h)", ((ta + 3 * 2500) % 60000) == 12 * 2500)


def run_site(faults=(), pre_saves=("CANONICAL_ASHKARR_START_2026-09-12.rws",)):
    tmp = tempfile.mkdtemp(prefix="pyre_build_")
    env = FakeEnv(tmp, MANIFEST)
    for n in pre_saves:
        with open(os.path.join(env.saves_dir, n), "wb") as fh:
            fh.write(b"keep me")
    g = FakeGame(MANIFEST, env.dll_shas, faults, saves_dir=env.saves_dir)
    g.state = "Playing"
    err, rec = None, None
    censused = []
    try:
        with quiet():
            rec = S.build_site(g, 1, "abcdef1234567890", env.saves_dir, os.path.join(tmp, "work"),
                               census=lambda s, r: censused.append(s.call("jawa/time_clock")["ticksGame"]) or {"n": 1},
                               sleep=lambda _s: None)
    except Exception as ex:
        err = ex
    return rec, err, g, env, tmp, censused


def test_site_offsite_refused():
    for fault, want in (("offsite_ghost", "on the site map"), ("abandon_fails", "settlement_remove")):
        rec, err, g, env, tmp, censused = run_site(faults=(fault,))
        try:
            check("retire: %s refuses the fixture" % fault, err is not None and want in str(err), repr(err))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def test_site_roster_on_main_thread():
    """RIMMANDRAKE_READ_COLONISTS_ON_MAIN_THREAD_SITE_HOLD_VOIDS: RimWorld 1.7 refuses the all-maps
    rimworld/list_colonists off the main thread; the site's colony read-back uses jawa/colonists_every_map, and falls
    back to list_colonists on a companion built before that tool."""
    for faults, name in ((("off_thread",), "1.7 off-thread refusal"), (("no_roster_tool",), "companion without the tool")):
        rec, err, g, env, tmp, censused = run_site(faults=faults)
        try:
            check("retire reads every map's colonists: %s" % name, err is None, repr(err))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    rec, err, g, env, tmp, censused = run_site(faults=("off_thread", "no_roster_tool"))
    try:
        check("foil: no main-thread tool and a 1.7 refusal refuses the fixture, naming both answers",
              err is not None and "colonists_every_map" in str(err) and "off main thread" in str(err), repr(err))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for fault, want in (("offsite_ghost", "on the site map"),):
        rec, err, g, env, tmp, censused = run_site(faults=(fault, "off_thread"))
        try:
            check("foil: an off-site colonist read by the main-thread tool still refuses", err is not None and want in str(err),
                  repr(err))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def test_offsite_note_on_main_thread():
    """validation._offsite on RimWorld 1.7: the all-maps list_colonists failed and its empty roster read as a
    NEGATIVE off-site count, which the vitals note printed as damage. It reads every map on the main thread now."""
    sys.path.insert(0, UTILS)
    spec = importlib.util.spec_from_file_location("pyre_validation_off", os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)

    class _T(object):
        pass
    for faults, want, name in ((("off_thread",), 2, "1.7 off-thread refusal"), ((), 2, "a 1.6 bridge"),
                               (("off_thread", "corpse_on_site"), 2, "a colonist's corpse on the site map is not off-site"),
                               (("off_thread", "no_roster_tool"), None, "foil: both reads fail -> unread (None)")):
        g = FakeGame(MANIFEST, {}, faults)
        g.colonists = {0: ["A", "B"], 1: ["C"]}
        g.current = 1
        t = _T()
        t.session = g
        got = v._offsite(t)
        check("_offsite: %s reads %r" % (name, want), got == want, repr(got))



def test_burn_line_shelter_sealed_2026_12_10():
    """SITE (Pyrelands 0.3.0 visit 1, burn_line_1): the four-day front downed a site colonist. The colony waits it out in
    R6_SHELTER: every edge cell walled (no door), the floor inside, the room on a fire pad so the share's ground keeps
    out of it."""
    sys.path.insert(0, UTILS)
    spec = importlib.util.spec_from_file_location("pyre_validation_shelter", os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    x, z, w, h = v.R6_SHELTER
    walls = v.shelter_walls(v.R6_SHELTER)
    interior = {(cx, cz) for cx in range(x + 1, x + w - 1) for cz in range(z + 1, z + h - 1)}
    perimeter = {(cx, cz) for cx in range(x, x + w) for cz in range(z, z + h)} - interior
    actual = set(walls)
    check("shelter: every edge cell walled once", actual == perimeter and len(walls) == len(actual),
          {"missing": sorted(perimeter - actual), "extra": sorted(actual - perimeter),
           "duplicates": len(walls) - len(actual)})
    check("shelter: the room and its 4-cell break stand inside the pad the share leaves out",
          all(abs(cx - v.PAD_SLEEP[0]) <= v.R6_SHARE_PAD_RADIUS and abs(cz - v.PAD_SLEEP[1]) <= v.R6_SHARE_PAD_RADIUS
              for cx in (x - 4, x + w + 3) for cz in (z - 4, z + h + 3)) and v.PAD_SLEEP in v.FIRE_PADS)
    src = open(os.path.join(HERE, "validation.py")).read()
    body = src[src.index("def _r6_burn_line("):src.index("def _r6_burn_rain_ends(")]
    check("burn_line shelters the colony before the Burn is lit",
          body.index("_r6_shelter(t)") < body.index("_r6_light_burn(t)"))
    rain = src[src.index("def _r6_burn_rain_ends("):src.index("PLANT_FRONT_OUT_ENV = ")]
    check("burn_rain_ends: the colony sheltered, then the sky handed back to the biome, then the Burn lit",
          rain.index("_r6_shelter(t)") < rain.index("_r6_natural_weather(t)") < rain.index("_r6_light_burn(t)"))
    check("burn_rain_ends: the planted state turns the Burn's rain off, nothing else",
          "_set(t, {R6_BURN_RAIN_SWITCH: not planted})" in rain and "lockWeather" not in rain)
    calls = []

    class _T(object):
        session = object()
        upstream_failed = False
        locked_to = "Clear"

        unlocking = False

        def _record(self, *args):
            pass

        def wait_ticks(self, n):
            # the WeatherController lock ends by its Duration on the next tick, not at the unlock call (05fb42bcc2)
            calls.append(("wait", {"ticks": n}))
            if self.unlocking and n >= 1:
                self.locked_to, self.unlocking = None, False
            return {"success": True}

        def bridge_call(self, tool, **kw):
            calls.append((tool, kw))
            if tool == "jawa/storyteller_swap":
                return {"after": {"storytellerDef": kw["storytellerDef"]}}
            if tool == "jawa/weather_set":
                if kw.get("unlock") is True:
                    self.unlocking = True
                if kw.get("lockWeather") and kw.get("weather"):
                    self.locked_to = kw["weather"]
            if tool == "jawa/weather_roll_next":
                return {"after": {"weather": self.locked_to or "RM_FE_Weather_AshDrift"}, "lockedTo": self.locked_to}
            return {"success": True}
    keep = v._live, v._note, v._on_site
    v._live, v._note, v._on_site = (lambda t: True), (lambda t, a, b: None), (lambda t: None)
    try:
        got = v._r6_natural_weather(_T())
    except v._Unmeasured:
        got = None
    finally:
        v._live, v._note, v._on_site = keep
    check("handback: storyteller swapped, Clear unlocked, a tick past the lock, the decider rolls, in that order",
          [tool for tool, _ in calls] == ["jawa/storyteller_swap", "jawa/weather_set", "wait", "jawa/weather_roll_next"]
          and calls[1][1].get("unlock") is True and got is not None
          and got["lockedTo"] is None and got["roll"]["weather"] == "RM_FE_Weather_AshDrift", (calls, got))


def test_r6_shelter_walk_fits_client_timeout_2026_12_10():
    """HARNESS (HARNESS_REPAIR_CAUSE_DE655A6A, testq J20261210T214537Z-095b45.a1, Pyrelands burn_line): _r6_shelter
    called jawa/order_pawn with waitTicks=2500, timeoutSeconds=50 while rimbridge_client.RimBridge defaults to a 30.0 s
    read limit. When the walk ran past 30 s the client cut the socket, marking jawa/order_pawn INDETERMINATE so every
    later mutating call raised IndeterminateError and modcheck exited 1 with no sheet. Every jawa/order_pawn call must
    stay under the bridge client's default timeout and walk cross-map pawns in bounded rounds."""
    sys.path.insert(0, UTILS)
    import rimbridge_client as rb
    rb_timeout = rb.RimBridge("127.0.0.1", 5175, "").timeout
    spec = importlib.util.spec_from_file_location("pyre_validation_shelter_walk", os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)

    def run_shelter(start_pos, step_per_call):
        pos = dict(start_pos)
        calls = []

        class _T(object):
            upstream_failed = False
            _why = None

            def __init__(self):
                outer = self

                class _Sess(object):
                    def call(self, tool, **kw):
                        if tool == "jawa/safe_advance":
                            return {"success": False}
                        return outer.bridge_call(tool, **kw)

                self.session = _Sess()

            def wait_ticks(self, n):
                calls.append(("wait_ticks", {"ticks": n}))
                return {"success": True}

            def _record(self, *a):
                pass

            def bridge_call(self, tool, **kw):
                calls.append((tool, dict(kw)))
                if tool == "jawa/list_pawns":
                    rect = kw.get("rect")
                    if rect:
                        rx, rz, rw, rh = [int(a) for a in rect.split(",")]
                        rows = [{"id": pid, "intelligence": "Humanlike", "dead": False, "x": px, "z": pz}
                                for pid, (px, pz) in sorted(pos.items())
                                if rx <= px < rx + rw and rz <= pz < rz + rh]
                    else:
                        rows = [{"id": pid, "intelligence": "Humanlike", "dead": False, "x": px, "z": pz}
                                for pid, (px, pz) in sorted(pos.items())]
                    return {"success": True, "pawns": rows}
                if tool == "jawa/order_pawn":
                    t_s = kw.get("timeoutSeconds", 30)
                    if t_s >= rb_timeout:
                        raise RuntimeError("RimBridgeTransportError: timed out: deadline exceeded: bridge request "
                                           "after %.1f s (server timeoutSeconds=%r)" % (rb_timeout, t_s))
                    # A zero-tick order queues movement without advancing the fake world.
                    if kw.get("waitTicks", 0) <= 0:
                        return {"success": True}
                    tx, tz = kw["x"], kw["z"]
                    for pid in [p.strip() for p in str(kw["pawnId"]).split(",") if p.strip()]:
                        px, pz = pos[pid]
                        px += max(-step_per_call, min(step_per_call, tx - px))
                        pz += max(-step_per_call, min(step_per_call, tz - pz))
                        pos[pid] = (px, pz)
                    return {"success": True}
                if tool == "jawa/map_info":
                    return {"success": True, "mapBiome": P.BIOME, "mapId": 1, "sizeX": 250, "sizeZ": 250}
                if tool == "jawa/export_things":
                    return {"success": True, "things": []}
                if tool == "jawa/get_terrain_batch":
                    rx, rz, rw, rh = [int(a) for a in kw["rects"].split(",")]
                    return {"success": True, "cellsRead": rw * rh, "cellsRequested": rw * rh,
                            "ops": "%s:%s" % (v.SOIL, kw["rects"])}
                if tool == "rimworld/get_cells_info":
                    return {"success": True, "cells": []}
                if tool == "jawa/build_batch":
                    return {"success": True, "survived": len(kw["ops"].split(";"))}
                return {"success": True}

        t = _T()
        err = None
        rec = None
        try:
            rec = v._r6_shelter(t)
        except Exception as ex:  # noqa: BLE001
            err = ex
        return rec, err, calls

    # Cross-map multi-round walk: 3 colonists ~200 cells west of R6_SHELTER, 55 cells/round -> 4 rounds.
    far = {"Human1": (20, 160), "Human2": (30, 140), "Human3": (10, 180)}
    rec, err, calls = run_shelter(far, step_per_call=55)
    order_calls = [kw for tool, kw in calls if tool == "jawa/order_pawn"]
    check("shelter walk: cross-map walk finishes without hitting the %.0f s client limit" % rb_timeout,
          err is None and rec is not None and rec["inside"] == sorted(far), (repr(err), rec))
    check("shelter walk: every order_pawn call fits strictly under rimbridge_client %.0f s timeout" % rb_timeout,
          bool(order_calls) and all(kw.get("timeoutSeconds", 30) < rb_timeout for kw in order_calls),
          order_calls)
    check("shelter walk: every order_pawn call passes unpause=True and stopOnArrival=True",
          bool(order_calls) and all(kw.get("unpause") is True and kw.get("stopOnArrival") is True for kw in order_calls),
          order_calls)

    # Fast arrival: already nearby pawns finish on the first order_pawn call (no wasted rounds).
    near = {"Human1": (v.PAD_SLEEP[0] - 8, v.PAD_SLEEP[1])}
    rec_n, err_n, calls_n = run_shelter(near, step_per_call=55)
    near_orders = [kw for tool, kw in calls_n if tool == "jawa/order_pawn"]
    check("shelter walk: nearby pawn stops after 1 order_pawn call",
          err_n is None and len(near_orders) == 1 and rec_n and rec_n["inside"] == ["Human1"],
          (repr(err_n), len(near_orders), rec_n))

    # Stays green (negative case): a stuck pawn still raises UNMEASURED after bounded retries.
    rec_s, err_s, calls_s = run_shelter({"Human1": (10, 10)}, step_per_call=0)
    stuck_orders = [kw for tool, kw in calls_s if tool == "jawa/order_pawn"]
    check("shelter walk: a pawn that never enters still marks UNMEASURED after bounded tries",
          isinstance(err_s, v._Unmeasured) and "not inside the shelter" in str(err_s)
          and len(stuck_orders) == v.R6_SHELTER_WALK_TRIES,
          (repr(err_s), len(stuck_orders)))


def test_site_build():
    rec, err, g, env, tmp, censused = run_site()
    try:
        check("build_site runs end to end on the fake", err is None, repr(err))
        if err:
            return
        tile = rec["pick"]["centre"]
        check("fresh world: went to menu then quicktest", [c[0] for c in g.calls[:3]] ==
              ["rimworld/get_ui_state", "rimworld/go_to_main_menu", "rimworld/get_ui_state"])
        check("seedString recorded, never chosen", rec["world"]["seedString"] == "fake-seed" and
              not any("seed" in json.dumps(c[1]).lower() for c in g.calls if c[0] == "rimworld/start_debug_game_ready"))
        check("patch re-tiled to RM_Pyrelands at 50", all(g.world[t]["biome"] == P.BIOME and g.world[t]["temperature"] == 50.0
                                                         for t in rec["pick"]["patch"]))
        check("only the patch was re-tiled (19 tiles)", sum(1 for r in g.world.values() if r["biome"] == P.BIOME) == 19)
        tset = [i for i, c in enumerate(g.calls) if c[0] == "jawa/world_tile_set"][0]
        reads = [i for i, c in enumerate(g.calls) if c[0] in ("jawa/map_info", "jawa/cell_temperature", "jawa/world_tile_get")
                 and i < tset and str(tile) in json.dumps(c[1])]
        check("temperature written before anything reads the site tile", not reads, reads)
        gen = [i for i, c in enumerate(g.calls) if c[0] == "jawa/world_tile_map_generate"][0]
        still_on = {f: (g.settings_at_mapgen or {}).get(f) for f in S.ISOLATION_OFF
                    if P._norm_val((g.settings_at_mapgen or {}).get(f)) is not False}
        check("all fire/migration toggles OFF at mapgen", not still_on, still_on)
        clr = [i for i, c in enumerate(g.calls) if c[0] == "jawa/world_mutators_set" and c[1]["action"] == "clear"]
        check("mutators cleared before mapgen", clr and clr[0] < gen)
        check("census ran at the gen tick (before time moved)", censused == [rec["tickAtGen"]], (censused, rec["tickAtGen"]))
        check("toggles restored to shipped defaults", all(P._norm_val(g.settings[f]) is True for f in S.ISOLATION_OFF))
        # PYRE_SITE_VITALS_REPAIR_HALF_THE_COLONY: the quicktest colony (map 1, 3 colonists) is abandoned, read back
        check("quicktest colony retired: map 1 gone, every colonist on the site",
              1 not in g.maps and rec["retired"]["retired"] and rec["retired"]["colonists"] == 3
              and [i for v in g.colonists.values() for i in v] == g.colonists[g.current], (rec.get("retired"), g.colonists))
        ab = [i for i, c in enumerate(g.calls) if c[0] == "jawa/settlement_remove"]
        food = [i for i, c in enumerate(g.calls) if c[0] == "jawa/spawn_batch"]
        check("retired before the food top-up", ab and food and ab[0] < food[0], (ab, food))
        names = sorted(os.listdir(env.saves_dir))
        check("fixture saved under NS_Pyrelands_site_1_<fp12>", "NS_Pyrelands_site_1_abcdef123456.rws" in names, names)
        check("existing save untouched", open(os.path.join(env.saves_dir, "CANONICAL_ASHKARR_START_2026-09-12.rws"), "rb").read() == b"keep me")
        check("Saves backed up before saving", os.path.isfile(os.path.join(tmp, "work", "saves_backup_1",
                                                                      "CANONICAL_ASHKARR_START_2026-09-12.rws")))
        check("reloaded via load_game, current map is the site", rec["reload"]["tile"] == tile
              and any(c[0] == "rimworld/load_game" for c in g.calls))
        check("no load_game_ready used as a load", not any(c[0] == "rimworld/load_game_ready" for c in g.calls))
        check("never unfogAll", not any(c[0] == "jawa/set_fog" and c[1].get("action") == "unfogAll" for c in g.calls))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    rec, err, g, env, tmp, _c = run_site(["mapgen_fail"])
    try:
        check("mapgen failed step -> SiteError", isinstance(err, S.SiteError), repr(err))
        check("toggles restored even when mapgen fails (finally)",
              all(P._norm_val(g.settings[f]) is True for f in S.ISOLATION_OFF))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    rec, err, g, env, tmp, _c = run_site(["save_wrong_slot"])
    try:
        check("save touching another slot -> SiteError", isinstance(err, S.SiteError) and "touched" in str(err), repr(err))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    rec, err, g, env, tmp, _c = run_site(pre_saves=("CANONICAL_ASHKARR_START_2026-09-12.rws",
                                                    "NS_Pyrelands_site_1_abcdef123456.rws"))
    try:
        check("existing fixture name is never overwritten", isinstance(err, S.SiteError) and "never overwritten" in str(err), repr(err))
        with open(os.path.join(env.saves_dir, "NS_Pyrelands_site_1_abcdef123456.rws"), "rb") as fixture:
            check("existing fixture contents survive the refusal", fixture.read() == b"keep me")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    rec, err, g, env, tmp, _c = run_site(["start_timeout"])
    try:
        n = sum(1 for c in g.calls if c[0] == "rimworld/start_debug_game_ready")
        check("quicktest timeout: polled, never resent", err is None and n == 1, (repr(err), n))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _fixture_game(faults=()):
    """A fake mid-reload: quicktest colony map 1 + the Pyrelands site map 2, saved UNNAMED (the 2026-10-11 pilot
    fixture), game Playing on the colony map."""
    tmp = tempfile.mkdtemp(prefix="pyre_reload_")
    env = FakeEnv(tmp, MANIFEST)
    g = FakeGame(MANIFEST, env.dll_shas, faults, saves_dir=env.saves_dir)
    site = tid(15, 15)
    g.world[site]["biome"] = P.BIOME
    g.maps[2] = {"tile": site, "biome": P.BIOME, "size": 250}
    g.state, g.current, g.saved_named, g.ticks = "Playing", 1, False, 424800
    return g, site, tmp


def test_naming_dialog_lesson():
    """2026-10-11 pilot: an unnamed colony raised the naming dialog at TicksGame % 1000 == 200, which hopped the
    current map to the quicktest colony; the reload crashed before its settle step and gate B refused."""
    g, site, tmp = _fixture_game()
    try:
        g.current = 2
        g.call("rimworld/step_game_ticks", ticks=600)
        check("fake models the hop: unnamed + crossing NNN200 -> colony map current",
              g.current == 1 and any("NamePlayer" in w["type"] for w in g.windows), (g.current, g.windows))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    for faults in ((), ("load_on_colony",)):
        g, site, tmp = _fixture_game(faults)
        try:
            with quiet():
                mi = S.reload_fixture(g, "NS_Pyrelands_site_1_abcdef123456", site, sleep=lambda _s: None, map_id=None)
            names = [i for i, c in enumerate(g.calls) if c[0] == "jawa/name_colony"]
            steps = [i for i, c in enumerate(g.calls) if c[0] == "rimworld/step_game_ticks"]
            check("reload %s: lands on the site after the settle ticks" % (faults or "plain",),
                  mi.get("tile") == site and mi.get("mapBiome") == P.BIOME, mi)
            check("reload %s: name_colony runs before any tick" % (faults or "plain",),
                  names and steps and names[0] < steps[0], (names, steps))
            check("reload %s: settle runs %d ticks, queue cleared before AND after" % (faults or "plain", S.SETTLE_TICKS),
                  sum(c[1]["ticks"] for c in g.calls if c[0] == "rimworld/step_game_ticks") == S.SETTLE_TICKS
                  and g.queue_clears >= 2, g.queue_clears)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    g, site, tmp = _fixture_game(("name_refused",))
    try:
        err = None
        try:
            with quiet():
                S.reload_fixture(g, "x", site, sleep=lambda _s: None, map_id=2)
        except Exception as ex:
            err = ex
        check("name_colony that names no site settlement -> SiteError (never ticks unnamed)",
              isinstance(err, S.SiteError) and not any(c[0] == "rimworld/step_game_ticks" for c in g.calls), repr(err))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    rec, err, g, env, tmp, _c = run_site()
    try:
        nm = [i for i, c in enumerate(g.calls) if c[0] == "jawa/name_colony"]
        sv = [i for i, c in enumerate(g.calls) if c[0] == "rimworld/save_game"]
        check("build_site names the colony before saving the fixture", err is None and nm and sv and nm[0] < sv[0],
              (repr(err), nm, sv))
        check("the saved fixture is named (a reload raises no dialog)", g.saved_named is True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_plan_refuses_on_gate_b():
    """The suite must never run on a site gate B refused (2026-10-11 pilot ran NOT GREEN on one)."""
    spec = importlib.util.spec_from_file_location("pyre_plan", os.path.join(HERE, "northstar_plan.py"))
    plan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(plan)
    check("plan exposes preflight(s) for cli.py's site hook", callable(getattr(plan, "preflight", None)))
    for faults, rid in (((), None), (("hot_spot",), "3.8.8"), (("queue",), "3.8.10"), (("modal",), "3.8.dialogs-B")):
        tmp = tempfile.mkdtemp(prefix="pyre_plan_")
        try:
            env = FakeEnv(tmp, MANIFEST)
            g = FakeGame(MANIFEST, env.dll_shas, faults, saves_dir=env.saves_dir)
            g.maps[2] = {"tile": tid(15, 15), "biome": P.BIOME, "size": 250}
            g.world[tid(15, 15)]["temperature"] = 50.0
            g.state, g.current = "Playing", 2
            msgs = plan.preflight(g)
            if rid is None:
                check("plan preflight: clean site -> no refusal", msgs == [], msgs)
            else:
                check("plan preflight: %s -> refusal naming %s" % (faults[0], rid),
                      any(m.startswith("gateB %s:" % rid) for m in msgs), msgs)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def test_suite_reads_no_genstep_as_a_thing():
    """A GenStepDef defName passed to list_things matches nothing, forever: ruins_scorched read UNMEASURED on every
    site by construction (2026-10-11) because it listed things named RM_FE_ScorchRuins, a GenStepDef."""
    gensteps = set()
    for f in glob.glob(os.path.join(HERE, "Defs", "GenStepDefs", "*.xml")):
        gensteps |= set(re.findall(r"<defName>([^<]+)</defName>", open(f, encoding="utf-8").read()))
    check("Pyrelands GenStepDefs found (the instrument can see)", "RM_FE_ScorchRuins" in gensteps, gensteps)
    src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    used = set(re.findall(r'(?:_things|_count|_ids_on_map)\(t, "([^"]+)"', src))
    used |= set(re.findall(r'list_things", defName="([^"]+)"', src))
    check("validation.py thing reads were found (the instrument can see)", "RM_FE_Plant_ScorchFruit" in used, used)
    check("no thing read names a GenStepDef", not (used & gensteps), used & gensteps)


def test_suite_wait_names_colony_and_reasserts_site():
    """validation._wait: names the colony once, and re-asserts the site after a SHORT wait too."""
    sys.path.insert(0, UTILS)
    spec = importlib.util.spec_from_file_location("pyre_validation_w", os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    v._GEN.clear()

    class _S(object):
        def __init__(self):
            self.calls, self.cur = [], 1

        def call(self, tool, **p):
            self.calls.append(tool)
            if tool == "jawa/map_info":
                return {"mapId": self.cur, "mapBiome": "RM_Pyrelands" if self.cur == 2 else "RM_TheRot"}
            if tool == "jawa/set_current_map":
                self.cur = p["mapId"]
            if tool == "jawa/name_colony":
                return {"success": True, "settlements": [{"tile": 5}]}
            return {"success": True}

    class _T(object):
        upstream_failed, watch = False, None

        def __init__(self):
            self.session, self.rec = _S(), []

        def wait_ticks(self, n):
            self.session.cur = 1          # the hop the naming dialog made mid-wait
            return n

        def _record(self, *a):
            self.rec.append(a)

    t = _T()
    v._GEN["site_map"] = 2
    t.session.cur = 2
    v._wait(t, 100)
    v._wait(t, 100)
    check("short _wait re-asserts the site after the ticks", t.session.cur == 2, t.session.calls)
    check("name_colony called exactly once per run", t.session.calls.count("jawa/name_colony") == 1, t.session.calls)


def _load_validation(name):
    sys.path.insert(0, UTILS)
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    return v


def test_harness_fixes_2026_10_12():
    """The 2026-10-12 triage: animal manifest via biome_probe, a refused ignition names its fuel, the spoil wait
    stops once the stack is gone, and both sealed-room rows build rooms with no door."""
    v = _load_validation("pyre_validation_h")
    man = sorted(v.ANIMAL_MANIFEST)
    ok = {"success": True, "biomes": [{"defName": "RM_Pyrelands", "wildAnimalCount": len(man),
                                       "animals": [{"defName": a, "commonality": 0.1} for a in man]}]}
    got, why = v.biome_probe_animals(ok, "RM_Pyrelands")
    check("biome_probe_animals reads the resolved roster", got is not None and set(got) == set(man), why)
    capped = {"success": True, "biomes": [dict(ok["biomes"][0], wildAnimalCount=len(man) + 3)]}
    check("a capped biome_probe list is UNREADABLE, never a short roster",
          v.biome_probe_animals(capped, "RM_Pyrelands")[0] is None)
    check("a refused biome_probe is unreadable", v.biome_probe_animals({"success": False}, "RM_Pyrelands")[0] is None)
    check("a missing biome row is unreadable", v.biome_probe_animals({"success": True, "biomes": []}, "RM_Pyrelands")[0] is None)

    lp = {"rect": "50,180,20,20", "reply": {"planted": 0, "rejected": 400, "rejectionReasons": {"impassable": 400}}}
    msg = v.fire_refusal("50,180,20,20", {"firesStarted": 0}, lp, {"Plant": {}})
    check("a refused ignition quotes this rect's planting", "rejected" in msg and "impassable" in msg, msg)
    msg2 = v.fire_refusal("1,1,2,2", {"firesStarted": 0}, lp, {})
    check("another rect's planting is never quoted as this one's", "none recorded for this rect" in msg2, msg2)

    # 2026-10-12 fixes: probe species, per-attempt ignition log, regrow burn precondition
    check("probe plant is a roster plant, never Plant_Grass",
          v.probe_plant(["RM_FE_Plant_Quickgrass", "RM_FE_Plant_EmberGrass", "Plant_Grass"]) == "RM_FE_Plant_EmberGrass")
    check("probe plant ignores keys outside the allowlist", v.probe_plant(["Plant_Grass"]) is None)
    check("probe plant with no live keys is None", v.probe_plant(None) is None)
    check("probe host is another standing roster def",
          v.probe_host("RM_FE_Plant_EmberGrass", {"RM_FE_Plant_EmberGrass": 5, "RM_FE_Plant_Quickgrass": 3,
                                                  "Plant_Grass": 9}) == "RM_FE_Plant_Quickgrass")
    check("regrow burn outlasts EmberGrass (~4500) and stops before the 7500-tick floor burn",
          4500 <= v.REGROW_BURN_TICKS < 7500)
    check("probe host is None when only the probe's own def stands",
          v.probe_host("RM_FE_Plant_EmberGrass", {"RM_FE_Plant_EmberGrass": 5}) is None)
    h = [v.ignition_record("1,1,2,2", {"firesStarted": 4, "success": True}, None),
         v.ignition_record("1,1,2,2", {"firesStarted": 0, "message": "no fuel"}, lp)]
    check("ignition_record keeps the fire reply per attempt", h[0]["fire"]["firesStarted"] == 4 and
          h[1]["fire"]["message"] == "no fuel", str(h))
    msg3 = v.fire_refusal("1,1,2,2", {"firesStarted": 0}, None, {}, history=h)
    check("a refusal quotes every earlier attempt in full", "attempts so far (2)" in msg3 and "no fuel" in msg3, msg3)
    ok, txt = v.burn_cleared(256, 256)
    check("burn that left all 256 originals standing is not cleared and says 256", not ok and "256 of 256" in txt, txt)
    check("burn that left 10 of 256 is cleared", v.burn_cleared(256, 10)[0])
    check("burn_cleared with no pre-burn plants is not cleared", not v.burn_cleared(0, 0)[0])
    src_ = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    check("regrow row stops UNMEASURED before waiting when the burn did not clear",
          src_.index("burn_cleared(len(pre_ids)") < src_.index("d0 = new_count()"))

    check("spoil sampling continues while the stack is present",
          not v.spoil_sampling_done([{"day": 0.5, "present": True}, {"day": 1.0, "present": True}]))
    check("spoil sampling stops once the stack vanished before day 3",
          v.spoil_sampling_done([{"day": 0.5, "present": False}]))
    check("a stack gone at day 3+ is the rot verdict's, not an early stop",
          not v.spoil_sampling_done([{"day": 3.0, "present": False}]))

    src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    rooms = [ln for ln in src.splitlines() if '"jawa/make_empty_room"' in ln]
    sealed = [ln for ln in src.splitlines() if 'doorDef="Wall"' in ln]
    check("spoil room and both furnace rooms are built without a door", len(sealed) >= 2 and
          'stuffDef="Steel", doorDef="Wall")' in src.split("def scorchfruit_spoils")[1].split("def ")[0] and
          'doorDef="Wall"' in src.split("def furnace_room")[1].split("def ")[0], (len(rooms), len(sealed)))
    check("the animal manifest is no longer read through get_defs wildAnimals",
          '"BiomeDef/RM_Pyrelands", "wildAnimals"' not in src)


def test_fixture_tag():
    """A rebuild whose Pyrelands defs did not change needs its own fixture name (save_fixture never overwrites)."""
    a = S.fixture_name(1, "a32c5db7c6f1abcdef", S.TARGET_TEMP)
    b = S.fixture_name(1, "a32c5db7c6f1abcdef", S.TARGET_TEMP, "anima0")
    check("untagged name is unchanged", a == "NS_Pyrelands_site_1_a32c5db7c6f1", a)
    check("tagged name appends the tag", b == "NS_Pyrelands_site_1_a32c5db7c6f1_anima0", b)
    check("control-temp tag order", S.fixture_name(2, "ff" * 8, 30.0, "x1") == "NS_Pyrelands_site_2_t30_ffffffffffff_x1")
    for bad in ("", "a b", "x/y", "..", "anima_0"):
        try:
            S.fixture_name(1, "a32c5db7c6f1", S.TARGET_TEMP, bad)
            check("bad tag %r refused" % bad, False)
        except S.SiteError:
            check("bad tag %r refused" % bad, True)


def test_tick_rate_probe_math():
    sys.path.insert(0, HERE)
    import tick_rate_probe as R
    check("rate: 2000 ticks in 10 s = 200 tps", R.rate(0, 2000, 0.0, 10.0) == 200.0)
    check("rate: a clock that did not move is None, never 0", R.rate(5, 5, 0.0, 10.0) is None)
    check("rate: an unreadable clock is None", R.rate(None, 5, 0.0, 1.0) is None)


def test_probe_skips_rock_and_food_and_clock():
    """PYRE_SITE_TEMP_REPAIR_PROBE_HIT_ROCK, PYRE_SITE_FOOD_REPAIR_COLONY_STARVES, PYRE_SITE_CLOCK_REPAIR_ASH_EXPIRES_FIRST."""
    by, rows, out, g, _e = run_gate("B")
    walk_asked = [c[1] for c in g.calls if c[0] == "rimworld/get_cell_info"]
    rock = [q for q in walk_asked if (q["x"] * 3 + q["z"]) % 11 == 0]
    temp_cells = [tuple(int(v) for v in c[1]["cell"].split(",")) for c in g.calls if c[0] == "jawa/cell_temperature"]
    check("fake world has rock cells the sampler meets (the instrument can see)", rock, len(walk_asked))
    check("temperature is never read on a solid-rock cell", not [c for c in temp_cells if (c[0] * 3 + c[1]) % 11 == 0], temp_cells)
    check("gate B still PASSes with rock in the sample", by["3.8.8"].status == P.PASS, by["3.8.8"].observed)

    # food: pure sizing, covers the longest declared wait, spawn ops well formed
    v = _load_validation("pyre_validation_food")
    src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    waits = [int(n) for n in re.findall(r"_wait\(t, (\d+)\)", src)]
    chain_regrow = v.REGROW_BURN_TICKS + 7 * S.TICKS_PER_DAY      # embergrass_regrow: 5000 + 3 d + 4 d
    longest = max(waits + [v.BURN_STAGED_WAIT_TICKS, chain_regrow])
    check("FOOD_RUN_TICKS covers the longest declared chain", S.FOOD_RUN_TICKS >= longest, (S.FOOD_RUN_TICKS, longest))
    packs = S.food_packs_needed()
    check("food covers 6 colonists x 2 packs x (8 days + 1 spare)", packs == 6 * 2 * 9, packs)
    ops = S.food_ops(25, 125, 125).split(";")
    check("food_ops makes stacks of 10,10,5 along +x", ops == ["MealSurvivalPack:150,125,10", "MealSurvivalPack:151,125,10",
                                                              "MealSurvivalPack:152,125,5"], ops)
    check("food cache is outside the centre pad's clear_area and the burrow pad",
          125 + S.FOOD_CACHE_DX - 0 >= 125 + 20 and 125 + S.FOOD_CACHE_DX + packs // S.FOOD_STACK + 1 < 170)

    rec, err, g, env, tmp, _c = run_site()
    try:
        check("site build stocks the food cache (read back) and tops needs", err is None and rec["food"]["packs"] >= packs
              and rec["food"]["colonists"], (repr(err), rec.get("food")))
        check("colonists' Food need set to 1.0", all(g.needs.get(c, {}).get("Food") == 1.0 for c in rec["food"]["colonists"]))
        calls = [c[0] for c in g.calls]
        check("clock jumps BEFORE mapgen and never after the colonists exist",
              calls.index("jawa/time_set_ticks") < calls.index("jawa/world_tile_map_generate") < calls.index("jawa/spawn_pawn")
              and calls.count("jawa/time_set_ticks") == 1, calls.count("jawa/time_set_ticks"))
        check("the clock set passes timeException=true (safe-advance gate)",
              all(c[1].get("timeException") is True for c in g.calls if c[0] == "jawa/time_set_ticks"))
        check("tickAtGen is the mid-Summer noon tick", rec["tickAtGen"] == rec["ticksGameNoon"], (rec["tickAtGen"], rec["ticksGameNoon"]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    rec, err, g, env, tmp, _c = run_site(["no_food_land"])
    try:
        check("a cache that reads back short is a SiteError", isinstance(err, S.SiteError) and "food cache" in str(err), repr(err))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # vitals -> RESTART
    ok = {"a": {"dead": False, "downed": False, "food": 0.9}}
    check("intact colony -> no damage", v.vitals_damage(ok, {"a": {"dead": False, "downed": False, "food": 0.5}}) == [])
    check("death -> damage", "died" in " ".join(v.vitals_damage(ok, {"a": {"dead": True}})))
    check("newly downed -> damage", v.vitals_damage(ok, {"a": {"dead": False, "downed": True, "food": 0.5}}) != [])
    check("starving -> damage", v.vitals_damage(ok, {"a": {"dead": False, "downed": False, "food": 0.0}}) != [])
    check("already-dead colonist is not new damage", v.vitals_damage({"a": {"dead": True}}, {"a": {"dead": True}}) == [])
    check("unreadable food is not damage", v.vitals_damage(ok, {"a": {"dead": False, "downed": False, "food": None}}) == [])
    # HARNESS_REPAIR_CAUSE_F6CADE57_2: a fall or a death names what the health read shows did it
    hb = {"a": {"dead": False, "downed": False, "food": 0.9, "hediffs": [{"def": "Heatstroke", "severity": 0.05}]}}
    ha = {"a": {"dead": False, "downed": True, "food": 0.9, "mental": None, "bleed": 0.3,
                "hediffs": [{"def": "Heatstroke", "severity": 0.05},
                            {"def": "Bite", "severity": 9.0, "part": "Torso"},
                            {"def": "Scratch", "severity": 2.0, "part": "LeftLeg"}]}}
    why = " ".join(v.vitals_damage(hb, ha))
    check("downed: the new injuries are named, worst first", "was downed during the row (cause read: new or worse: "
          "Bite 9.00 on Torso, Scratch 2.00 on LeftLeg" in why, why)
    check("downed: an unchanged hediff is not named as the cause", "Heatstroke" not in why, why)
    check("downed: bleeding is named", "bleeding 0.30" in why, why)
    hw = {"a": dict(ha["a"], hediffs=[{"def": "Heatstroke", "severity": 0.71}], bleed=0.0, mental="Berserk")}
    why = " ".join(v.vitals_damage(hb, hw))
    check("downed: a worse hediff and a mental state are named", "Heatstroke 0.71" in why and "mental state: Berserk" in why,
          why)
    why = " ".join(v.vitals_damage(hb, {"a": {"dead": True, "hediffs": [{"def": "MissingBodyPart", "severity": 0,
                                                                         "part": "Neck", "lastInjury": "Burn"}]}}))
    check("death: the corpse's hediffs name the killing damage", "died during the row (cause read: new or worse: "
          "MissingBodyPart 0.00 on Neck (by Burn)" in why, why)
    why = " ".join(v.vitals_damage(hb, {}))
    check("death off every list: the cause is UNREAD, never a guess", "died during the row (cause UNREAD" in why, why)
    why = " ".join(v.vitals_damage(ok, {"a": {"dead": False, "downed": True, "food": 0.5}}))
    check("no health in the read: the cause is UNREAD", "was downed during the row (cause UNREAD" in why, why)
    why = " ".join(v.vitals_damage(hb, {"a": dict(hb["a"], downed=True)}))
    check("downed with nothing new: says none and lists what it has", "new or worse: none; hediffs: Heatstroke" in why, why)

    class _Sess(object):
        def __init__(self, die):
            self.die, self.calls, self.cur = die, [], 2

        def call(self, tool, **q):
            self.calls.append((tool, q))
            if tool == "jawa/map_info":
                return {"mapId": 2, "mapBiome": "RM_Pyrelands"}
            if tool == "jawa/name_colony":
                return {"success": True, "settlements": [{"tile": 5}]}
            if tool == "jawa/list_pawns":
                dead = self.die and any(c[0] == "mark" for c in self.calls)
                return {"success": True, "pawns": [{"id": "a", "dead": bool(dead), "downed": False}]}
            if tool == "jawa/pawn_need" and q["action"] == "list":
                return {"success": True, "needs": [{"need": "Food", "level": 0.1}]}
            return {"success": True}

    class _Comp(object):
        verdict, detail = None, ""

    class _T(object):
        upstream_failed, watch = False, None

        def __init__(self, die):
            self.session, self.components, self.rec, self.die = _Sess(die), [], [], die

        def component(self, name, **kw):
            t = self

            class _Ctx(object):
                def __enter__(s_):
                    return t

                def __exit__(s_, *a):
                    c = _Comp()
                    c.name, c.verdict = name, "PASS"
                    if t.die:
                        t.session.calls.append(("mark", {}))   # the death happens inside the row
                    t.components.append(c)
                    return True
            return _Ctx()

        def _record(self, *a):
            self.rec.append(a)

    v._GEN.clear()
    t = _T(False)
    with v._comp(t, "some_row"):
        pass
    topped = [c for c in t.session.calls if c[0] == "jawa/pawn_need" and c[1].get("action") == "need"]
    check("row start tops a low Food need to 1.0", topped and topped[0][1]["level"] == 1.0, t.session.calls)
    check("intact colony: the row keeps its PASS", t.components[-1].verdict == "PASS", t.components[-1].detail)
    t = _T(False)
    with v._comp(t, "scorchfruit_produces"):
        pass
    check("a needs-measuring row is never topped up", not [c for c in t.session.calls if c[0] == "jawa/pawn_need" and c[1].get("action") == "need"])
    v._GEN.clear()
    t = _T(True)
    with v._comp(t, "some_row"):
        pass
    c = t.components[-1]
    check("a death inside the row -> UNMEASURED RESTART, never FAIL", c.verdict == "UNMEASURED" and "RESTART" in c.detail, (c.verdict, c.detail))
    check("a death ends the chain (reload) and is listed", t.upstream_failed and v._GEN.get("restart") == ["some_row"])
    lp = [c[1] for c in t.session.calls if c[0] == "jawa/list_pawns"]
    check("the vitals read takes health and corpses", any(q.get("faction") == "player" and q.get("includeHealth")
                                                          and q.get("includeCorpses") for q in lp), lp)
    check("a RESTART names the hostiles on the map", "hostiles on the map:" in c.detail
          and any(q.get("faction") == "hostile" for q in lp), c.detail)
    check("the ruins guard on ticksGame is gone", "RUIN_FILTH_MAX_AGE_TICKS" not in src and "site clock vs loose-ash" not in src)


def test_heat_guard_2026_10_15():
    """TESTENV_SITE_HEAT_HARDEN_COOKS_BY_ROW3: a guarded row's long wait runs in HEAT_CHUNK_TICKS steps with Heatstroke
    cleared between them (and at row start); an exempt row (needs / felt temperature) is never guarded; the site's
    temperature is never touched by the guard."""
    v = _load_validation("pyre_validation_heat")
    import testenv_guards as G

    class _Sess(object):
        def __init__(self):
            self.calls, self.sev, self.peaks = [], 0.0, []

        def call(self, tool, **q):
            self.calls.append((tool, q))
            if tool == "jawa/map_info":
                return {"mapId": 2, "mapBiome": "RM_Pyrelands"}
            if tool == "jawa/name_colony":
                return {"success": True, "settlements": [{"tile": 5}]}
            if tool == "jawa/list_pawns":
                hed = [{"def": "Heatstroke", "severity": self.sev}] if self.sev > 0 else []
                return {"success": True, "pawns": [{"id": "a", "dead": False, "downed": False, "intelligence": "Humanlike",
                                                     "health": {"hediffs": hed}}]}
            if tool == "jawa/pawn_need" and q["action"] == "list":
                return {"success": True, "needs": [{"need": "Food", "level": 0.9}]}
            if tool == "jawa/pawn_health" and q.get("action") == "remove":
                self.peaks.append(self.sev)
                self.sev = 0.0
            return {"success": True}

    class _Comp(object):
        verdict, detail = "PASS", ""

    class _T(object):
        upstream_failed, watch = False, None

        def __init__(self):
            self.session, self.components, self.rec, self.waits = _Sess(), [], [], []

        def component(self, name, **kw):
            t = self

            class _Ctx(object):
                def __enter__(s_):
                    return t

                def __exit__(s_, *a):
                    c = _Comp()
                    c.name = name
                    t.components.append(c)
                    return True
            return _Ctx()

        def wait_ticks(self, n):
            self.waits.append(n)
            self.session.sev += G.heatstroke_gain(n, 56.7)   # the r6 site's measured outdoor temperature
            return n

        def _record(self, *a):
            self.rec.append(a)

    orig = v._governed
    v._governed = lambda t: True          # the live path: every wait is governed chunks
    try:
        v._GEN.clear()
        t = _T()
        t.session.sev = 0.3                # carried in from an earlier row
        with v._comp(t, "scorchfruit_spoils_fast"):
            for _ in range(3):
                v._wait(t, 30000)
        peak = t.session.peaks[1:]          # [0] is the row-start pass over the 0.3 carried in
        removes = [c for c in t.session.calls if c[0] == "jawa/pawn_health" and c[1].get("action") == "remove"]
        check("guarded row: 30000-tick waits run as 6000-tick steps", t.waits == [G.HEAT_CHUNK_TICKS] * 15, t.waits)
        check("guarded row: Heatstroke cleared at row start and after every chunk", len(removes) == 16, len(removes))
        check("guarded row: only Heatstroke is removed", all(c[1]["hediff"] == "Heatstroke" for c in removes))
        check("guarded row: no colonist carries moderate Heatstroke between passes", peak and 0 < max(peak) < G.HEATSTROKE_MODERATE, peak)
        check("guard never touches temperature",
              not [c for c in t.session.calls if c[0] in ("jawa/room_heat", "jawa/cell_temperature", "jawa/set_temperature")])
        check("row marker cleared after the row", v._GEN.get("row") is None)
        check("guard passes are recorded with the severity taken off", v._GEN.get("heat_guard")
              and v._GEN["heat_guard"][0]["cleared"] == [("a", 0.3)], v._GEN.get("heat_guard"))

        v._GEN.clear()
        t = _T()
        with v._comp(t, "scorchfruit_produces"):
            v._wait(t, 30000)
        check("exempt row (measures Food): one unsplit wait, no guard", t.waits == [30000]
              and not [c for c in t.session.calls if c[0] == "jawa/pawn_health"], t.waits)
        check("can-fail: unguarded, the same wait downs a colonist (>= 0.62)", t.session.sev >= 0.62, t.session.sev)
        check("furnacebeast_warmth is exempt (it reads felt temperature)", "furnacebeast_warmth" in v.HEAT_GUARD_EXEMPT)
        check("every exempt row is a real component",
              all('_comp(t, "%s"' % r in open(os.path.join(HERE, "validation.py"), encoding="utf-8").read() for r in v.HEAT_GUARD_EXEMPT))

        v._GEN.clear()
        t = _T()
        v._wait(t, 30000)
        check("outside any row the wait is not split", t.waits == [30000], t.waits)
    finally:
        v._governed = orig


def test_plan_offline():
    with quiet() as buf:
        rc = S.main(["--plan"])
    check("northstar_site --plan prints the recipe offline", rc == 0 and "world_tile_map_generate" in buf.getvalue())


def test_main_work_root_deferred():
    """--plan, no-arg, and --reload-only never touch --work and must work without an agent storage root; a site build
    without --work still refuses with RmDataRootUnset before opening FastSession."""
    import rmpaths
    import northstar_driver.session as nds

    old_rm = os.environ.pop(rmpaths.ENV_VAR, None)
    old_ls = os.environ.pop(rmpaths.LODESTAR_ENV, None)
    old_helper = rmpaths.AGENT_STORAGE
    old_fs = nds.FastSession
    old_reload = S.reload_fixture
    rmpaths.AGENT_STORAGE = "/nonexistent/agent_storage.py"
    rmpaths._resolve.cache_clear()
    opened = []
    reloaded = []

    class _FakeSession(object):
        def __init__(self, strict=False):
            opened.append(strict)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def _fake_reload(s, name, tile, map_id=None, **kw):
        reloaded.append((name, tile, map_id))
        return {"mapId": 2, "tile": tile, "mapBiome": P.BIOME, "outdoorTempNow": 50.0}

    try:
        nds.FastSession = _FakeSession
        S.reload_fixture = _fake_reload

        try:
            with quiet() as buf:
                rc = S.main(["--plan"])
            check("--plan works with no agent storage root", rc == 0 and "world_tile_map_generate" in buf.getvalue(), rc)
        except Exception as ex:
            check("--plan works with no agent storage root", False, repr(ex))

        try:
            with quiet() as buf:
                rc = S.main([])
            check("no-arg prints recipe with no agent storage root",
                  rc == 0 and "world_tile_map_generate" in buf.getvalue(), rc)
        except Exception as ex:
            check("no-arg prints recipe with no agent storage root", False, repr(ex))

        try:
            with quiet() as buf:
                rc = S.main(["--site", "1", "--fingerprint", "abcdef123456", "--reload-only", "--tile", "5"])
            check("--reload-only works with no agent storage root",
                  rc == 0 and reloaded == [("NS_Pyrelands_site_1_abcdef123456", 5, None)], (rc, reloaded))
        except Exception as ex:
            check("--reload-only works with no agent storage root", False, repr(ex))

        opened.clear()
        err = None
        try:
            with quiet():
                S.main(["--site", "1", "--fingerprint", "abcdef123456"])
        except Exception as ex:
            err = ex
        check("site build without --work still refuses with RmDataRootUnset before opening FastSession",
              isinstance(err, rmpaths.RmDataRootUnset) and not opened, (repr(err), opened))
    finally:
        nds.FastSession = old_fs
        S.reload_fixture = old_reload
        rmpaths.AGENT_STORAGE = old_helper
        if old_rm is not None:
            os.environ[rmpaths.ENV_VAR] = old_rm
        if old_ls is not None:
            os.environ[rmpaths.LODESTAR_ENV] = old_ls
        rmpaths._resolve.cache_clear()


def test_menu_guard_refuses_foreign_client():
    """MAP_DROP_DIAGNOSE_MENU_MIDRUN_GHOST: no go_to_main_menu while another pid is mid-run."""
    import json as _j, subprocess as _sp, tempfile as _t, time
    d = _t.mkdtemp(); lg = os.path.join(d, "c.jsonl")
    old = os.environ.get("RIMBRIDGE_EVIDENCE_LOG"); os.environ["RIMBRIDGE_EVIDENCE_LOG"] = lg
    allow = os.environ.pop("RM_ALLOW_CONCURRENT_BRIDGE", None)
    # the foreign writer must be a LIVE pid: the guard ignores an unended call whose writer is gone (1e41aa3f91),
    # so a made-up getpid()+1 reads as dead and nothing is refused
    child = _sp.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    try:
        row = {"ev": "start", "cid": "z", "pid": child.pid, "tool": "rimworld/step_game_ticks", "script": "cli.py",
               "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        open(lg, "w").write(_j.dumps(row) + "\n")
        g = FakeGame(MANIFEST, {}, {}); g.state = "Playing"
        for fn, args in ((S.fresh_quicktest_world, ()), (S.reload_fixture, ("x", 1))):
            err = None
            try:
                fn(g, *args, sleep=lambda _s: None)
            except S.SiteError as ex:
                err = ex
            check("%s refuses with a foreign client mid-run" % fn.__name__, err is not None and "another bridge client" in str(err))
        check("no go_to_main_menu was sent", not [c for c in getattr(g, "calls", []) if "go_to_main_menu" in str(c)])
    finally:
        child.kill(); child.wait()
        if allow is not None: os.environ["RM_ALLOW_CONCURRENT_BRIDGE"] = allow
        if old is None: os.environ.pop("RIMBRIDGE_EVIDENCE_LOG", None)
        else: os.environ["RIMBRIDGE_EVIDENCE_LOG"] = old


def test_ash_control_and_herd_drive_2026_10_14():
    """PYRE_ASH_CONTROL_DIAGNOSE_DRY_READS_WET: the strip is placed clear of natural water (site r3's pond sat 2 cells from
    the old fixed far cell). PYRE_HERD_DRIVE_BUILD_TWO_DAYS_LATER: the compressed herd drive's pure parts and wiring.
    PYRE_SCORCHFRUIT_DIAGNOSE_FIRE_BEARS_NOTHING: the roll set is per map, never static (the kernel half is in the fuzz)."""
    v = _load_validation("pyre_validation_ash_herd")
    for name, want in (("WaterShallow", True), ("WaterMovingChestDeep", True), ("Mud", True), ("Riverbank", True),
                       ("Marsh", True), ("RM_FE_Ash_Deep", False), ("RM_FE_Ground_Soil", False), (None, False)):
        check("is_water_family(%s) is %s" % (name, want), v.is_water_family(name) == want)
    # site r3 (2026-10-14, NS_Pyrelands_site_1_417df172fdb5_r3.rws): a pond at x 67-72, z 180-189 with a mud/beach ring
    wet = set((x, z) for x in range(67, 73) for z in range(180, 190))

    def wet_in(rect):
        x, z, w, h = [int(n) for n in rect.split(",")]
        return ["WaterShallow"] if any((cx, cz) in wet for cx in range(x, x + w) for cz in range(z, z + h)) else []
    radius = 2
    old_far = (v.PAD_ASH[0] + 9, v.PAD_ASH[1] + 1)
    check("the r3 pond is within the radius of the old fixed far cell (the measured cause)",
          any(abs(old_far[0] - x) <= radius and abs(old_far[1] - z) <= radius for (x, z) in wet))
    origin, rejected = v.pick_ash_strip(v.PAD_ASH, radius, wet_in)
    check("the anchor strip on r3 is rejected", rejected and rejected[0][0] == v.PAD_ASH, str(rejected[:1]))
    check("a dry strip is found inside the pad", origin is not None, str(rejected[:3]))
    if origin is not None:
        halo = v.ash_halo(origin[0], origin[1], radius)
        check("the chosen strip's halo holds no water", not wet_in(v._rs(halo)), str(halo))
        half = v.TEST_SIZE // 2
        check("the chosen strip lies inside the cleared pad",
              v.PAD_ASH[0] - half <= origin[0] and origin[0] + v.ASH_STRIP_W <= v.PAD_ASH[0] + half
              and v.PAD_ASH[1] - half <= origin[1] and origin[1] + v.ASH_STRIP_H <= v.PAD_ASH[1] + half, str(origin))
    o2, r2 = v.pick_ash_strip(v.PAD_ASH, radius, lambda rect: [])
    check("a dry site keeps the anchor strip", o2 == v.PAD_ASH and r2 == [], str(o2))
    o3, r3 = v.pick_ash_strip(v.PAD_ASH, radius, lambda rect: ["Mud"])
    check("an all-wet pad yields no origin (the row is UNMEASURED, never a pass)", o3 is None and len(r3) > 0)
    src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    body = src.split("def ash_fertility_watered")[1].split("\ndef ")[0]
    check("the ash row places its strip with pick_ash_strip before laying it",
          body.index("pick_ash_strip(") < body.index('terrainDef=DEEP_ASH'))

    # herd drive: pure parts
    check("parse_kv reads the probe shape", v.parse_kv("n=10;cx=125.0;anchor=30,100") == {"n": "10", "cx": "125.0", "anchor": "30,100"})
    check("xz_of reads x,z and refuses 'invalid'", v.xz_of("30,100") == (30.0, 100.0) and v.xz_of("invalid") is None)
    A, B, start = v.PAD_HERD_OLD, v.PAD_HERD_NEW, v.HERD_SPAWN
    check("a herd that walked most of the way to A passes", v.herd_verdict(start, (50, 120), A, B)[0])
    check("a herd that walked to the fresh burn B fails", not v.herd_verdict(start, (200, 110), A, B)[0])
    check("a herd that barely moved fails", not v.herd_verdict(start, (120, 210), A, B)[0])
    check("an unread centroid fails", not v.herd_verdict(start, None, A, B)[0])
    check("the herd starts far beyond the giver's settle+radius (16) from both burns",
          v._dist(start, A) > 50 and v._dist(start, B) > 50)
    check("both herd pads are fire pads (excluded from the fresh-site burn census)", A in v.FIRE_PADS and B in v.FIRE_PADS)
    xml = open(os.path.join(HERE, "Defs", "ThingDefs_Races", "RM_Ullai.xml"), encoding="utf-8").read()
    lag = float(re.search(r"<lagDays>([\d.]+)</lagDays>", xml).group(1))
    check("HERD_LAG_TICKS is RM_Ullai's lagDays", v.HERD_LAG_TICKS == int(lag * 60000), str(lag))
    bl = open(os.path.join(HERE, "Source", "MapComponent_BurnLine.cs"), encoding="utf-8").read()
    iv = int(re.search(r"BurnHistoryIntervalTicks = (\d+);", bl).group(1))
    check("HERD_HISTORY_INTERVAL is the burn line's", v.HERD_HISTORY_INTERVAL == iv, str(iv))
    check("the burn line exposes the history probe and the backdate drive",
          "public static string ProbeBurnHistory(int ticksAgo)" in bl and "public static int BackdateBurnHistory(int byTicks)" in bl)
    giants = open(os.path.join(HERE, "Source", "RM_PyrelandsGiants.cs"), encoding="utf-8").read()
    check("the giver and its probe share one decision (JobFor -> RM_BurnKernel.FollowBurnDecision)",
          "public static string ProbeHerd(string raceDefName, bool issue)" in giants
          and giants.count("JobFor(") >= 3 and "RM_BurnKernel.FollowBurnDecision(" in giants)
    herd = src.split("def herd_follows_drive")[1].split("\ndef ")[0]
    check("the herd row is a drive now, not the UNMEASURED stub", "no drive yet" not in src and "BackdateBurnHistory" in herd)
    check("the herd row steps one short window, never two days", "HERD_LAG_TICKS)" not in
          "".join(ln for ln in herd.splitlines() if "_wait(" in ln) and v.HERD_STEP_MAX_TICKS < v.HERD_LAG_TICKS)
    check("the ullai chain tears down its fires and settings", "@_teardown(fire=True)\ndef ullai_and_giant" in src)

    hook = open(os.path.join(HERE, "Source", "FireEcologyHook.cs"), encoding="utf-8").read()
    check("the scorch-fruit roll set is per map, never a static HashSet (a reload re-issues fire ids)",
          "static readonly HashSet<int> rolledFires" not in hook and "RM_FireEcoKernel.RollSetFor(rolledFiresByMap, map)" in hook)


def test_herd_window_from_measured_pace_2026_11_15():
    """RIMMANDRAKE_PACE_HERD_WINDOW_FROM_MEASURED_SAND_SPEED (Pyrelands visit 1, 2026-11-15): the motion step was a fixed
    2,500 ticks on the premise "Walk urgency covers ~100 cells in it"; measured ~19 cells per 1,000 ticks on deep ash (Odyssey
    sand depth) and the row read UNMEASURED while the herd walked to A. The window now comes from the ullai's own pace,
    measured on the site, and the row still fails on a herd whose giver goes to B."""
    v = _load_validation("pyre_validation_herd_pace")
    A, B, start = v.PAD_HERD_OLD, v.PAD_HERD_NEW, v.HERD_SPAWN
    a0 = v._dist(start, A)
    before = dict(("u%d" % i, (start[0] + i, start[1])) for i in range(10))
    walked = dict(("u%d" % i, (x, z - 19.0)) for i, (x, z) in enumerate(before.values()))
    walked["u0"] = before["u0"]                        # no reachable cell: never moved
    walked["u1"] = (before["u1"][0] + 3, before["u1"][1])   # a short shade dash
    pace, why = v.herd_pace(before, walked, 1000)
    check("herd_pace is the median walker's cells per tick (19 cells / 1000 ticks)", pace is not None and abs(pace - 0.019) < 1e-9, why)
    check("herd_pace refuses a herd that never moved (None, never a guessed pace)", v.herd_pace(before, before, 1000)[0] is None)
    check("herd_pace refuses unread positions", v.herd_pace(before, {}, 1000)[0] is None
          and v.herd_pace({}, {}, 1000)[0] is None)
    check("herd_pace ignores a pawn read at only one end", v.herd_pace(dict(before, gone=(0, 0)), walked, 1000)[0] == pace)
    w, why = v.herd_window(a0, 0.019)
    need = v.HERD_MIN_CLOSE * a0 / 0.019
    check("the measured sand pace gives a window that covers min_close with the margin",
          w is not None and w >= need * v.HERD_PACE_MARGIN and w <= v.HERD_STEP_MAX_TICKS, (w, need, why))
    check("the old 2,500-tick step was too short at the measured pace", w > 2500, w)
    check("a faster pace gives a shorter window", v.herd_window(a0, 0.04)[0] < w)
    check("an unread or zero pace gives no window", v.herd_window(a0, None)[0] is None and v.herd_window(a0, 0.0)[0] is None)
    check("a pace too slow for the cap gives no window (never a clipped one)", v.herd_window(a0, 0.001)[0] is None)
    check("the window is never two days", v.HERD_STEP_MAX_TICKS < v.HERD_LAG_TICKS)

    def walk(target, ticks, pace=0.019, share=0.7):
        """The centroid after `ticks` when `share` of the herd walks at `pace` straight at `target` (the rest held back)."""
        d = v._dist(start, target)
        step = min(d, pace * ticks) * share
        return (start[0] + (target[0] - start[0]) * step / d, start[1] + (target[1] - start[1]) * step / d)
    check("a herd walking to A at the measured pace passes in the paced window (7 of 10 walking)",
          v.herd_verdict(start, walk(A, w), A, B)[0], v.herd_verdict(start, walk(A, w), A, B)[1])
    check("the same herd failed the old 2,500-tick window (the visit-1 misread, reproduced)",
          not v.herd_verdict(start, walk(A, 2500), A, B)[0])
    check("a herd whose giver goes to B fails in the paced window", not v.herd_verdict(start, walk(B, w), A, B)[0],
          v.herd_verdict(start, walk(B, w), A, B)[1])
    check("a herd that stood still through the paced window fails", not v.herd_verdict(start, start, A, B)[0])

    src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    herd = src.split("def herd_follows_drive")[1].split("\ndef ")[0]
    check("the drive measures the pace on the site before it sizes the window",
          "herd_pace(" in herd and "herd_window(" in herd
          and herd.index("_wait(t, HERD_PACE_SAMPLE_TICKS)") < herd.index("herd_pace(") < herd.index("herd_window("))
    check("the motion wait is the paced window, not a constant", "_wait(t, HERD_STEP_TICKS)" not in herd
          and "HERD_STEP_TICKS" not in src)
    check("no pace or no window is a verdict, never a fallback step",
          herd.count("_fail(") + herd.count("_unmeasured(") >= 8 and "the ullai pace" in herd)


def test_furnace_heat_and_sleep_2026_11_08():
    """Owner card 2026-11-08 01:01: the furnace-beast heats a closed room past the weather to a ceiling (room_heat_verdict)
    and lights grass it sleeps in (sleep_ignition_verdict over the furnace_sleep chain's ProbeSleep polls). Pins the
    row constants to PyrelandsTuning, grades both verdicts on synthetic series, and checks the chain's wiring."""
    v = _load_validation("pyre_validation_furnace")
    tun = open(os.path.join(HERE, "Source", "PyrelandsTuning.cs"), encoding="utf-8").read()

    def const(name):
        m = re.search(r"%s\s*=\s*([\d_.]+)f?;" % name, tun)
        return float(m.group(1).replace("_", "")) if m else None
    check("sleep row constants == PyrelandsTuning (grace / mtb / check)",
          (const("FurnaceSleepIgnitionGraceTicks"), const("FurnaceSleepIgnitionMtbTicks"), const("FurnaceSleepIgnitionCheckTicks"))
          == (v.SLEEP_GRACE_TICKS, v.SLEEP_MTB_TICKS, v.SLEEP_POLL_TICKS))
    check("room row ceiling == PyrelandsTuning.FurnaceRoomAboveOutdoorC", const("FurnaceRoomAboveOutdoorC") == v.FURNACE_ROOM_ABOVE_C)
    check("the sleep FAIL span is >= 5 MTB (a working roll fails a run < 1%) and fits the wait",
          v.SLEEP_FAIL_ROLL_TICKS >= 5 * v.SLEEP_MTB_TICKS
          and v.SLEEP_GRACE_TICKS + v.SLEEP_FAIL_ROLL_TICKS < v.SLEEP_WAIT_TICKS)

    check("room +25 C over the control passes", v.room_heat_verdict((75.0, 50.0))[0])
    check("room +5 C over the control fails (not clearly hotter)", v.room_heat_verdict((55.0, 50.0))[0] is False)
    check("room +60 C over the control is UNDECIDED, never a FAIL by itself (two_readings; selftest_pyrelands_two_readings_regreen_furnace)",
          v.room_heat_verdict((110.0, 50.0))[0] == v.UNDECIDED)
    check("an unread room is not judged (the scene records it UNMEASURED)",
          v.room_heat_verdict((None, 50.0))[0] is None and v.room_heat_verdict(None)[0] is None)

    step = v.SLEEP_POLL_TICKS

    def series(n, plant, lit_at=None, fire_at=None, wake_at=None):
        out = []
        for i in range(n):
            awake = wake_at is not None and i >= wake_at
            out.append({"awake": str(awake), "job": "Wait_Wander" if awake else "LayDown", "cell": "3,4",
                        "restingTicks": str(0 if awake else i * step), "plant": plant,
                        "flammablePlant": str(plant != "none"), "litAfterTicks": str(lit_at * step if lit_at is not None
                                                                                     and i >= lit_at else -1),
                        "fire": 1 if fire_at is not None and i >= fire_at else 0, "tick": (i + 1) * step})
        return out
    grass, bare = "RM_FE_Plant_EmberGrass", "none"
    nb = (v.SLEEP_GRACE_TICKS + v.SLEEP_CONTROL_ROLL_TICKS) // step + 1
    verdict = v.sleep_ignition_verdict(series(nb, grass, 16, 16), series(nb, bare))
    check("lit grass with Fire seen, control slept 3 MTB clean -> PASS", verdict[0] == "PASS", verdict)
    verdict = v.sleep_ignition_verdict(series(nb, grass, 16, 17), series(nb - 1, bare))
    check("the control one poll short -> no verdict yet", verdict[0] is None, verdict)
    verdict = v.sleep_ignition_verdict(series(nb, grass, 16, None), series(nb, bare))
    check("the sleep roll lit but no Fire by the next poll -> FAIL", verdict[0] == "FAIL", verdict)
    verdict = v.sleep_ignition_verdict(series(17, grass, 16, None), series(nb, bare))
    check("lit on the last poll, Fire not yet read -> no verdict", verdict[0] is None, verdict)
    verdict = v.sleep_ignition_verdict(series(nb, grass, 16, 16), series(nb, bare, fire_at=20))
    check("fire beside the control asleep on bare ground -> FAIL", verdict[0] == "FAIL", verdict)
    verdict = v.sleep_ignition_verdict(series(nb, grass, 16, 16), series(nb, bare, lit_at=20))
    check("the sleep roll's record on the control -> FAIL", verdict[0] == "FAIL", verdict)
    verdict = v.sleep_ignition_verdict(series(nb, grass), series(nb, grass, fire_at=20))
    check("fire beside a control lying on a plant is not graded", verdict[0] is None, verdict)
    verdict = v.sleep_ignition_verdict(series(nb, grass, 16, 16), series(nb, bare, fire_at=21, wake_at=21))
    check("the wake smoulder beside a woken control is not this row's fire", verdict[0] is None, verdict)
    nf = (v.SLEEP_GRACE_TICKS + v.SLEEP_FAIL_ROLL_TICKS) // step + 1
    verdict = v.sleep_ignition_verdict(series(nf, grass), series(nf, bare))
    check("5 MTB rolling on grass with no light -> FAIL", verdict[0] == "FAIL" and "never lit" in verdict[1], verdict)
    verdict = v.sleep_ignition_verdict(series(nf - 1, grass), series(nf, bare))
    check("one poll short of the FAIL span -> no verdict", verdict[0] is None, verdict)
    verdict = v.sleep_ignition_verdict(series(nf, bare), series(nf, bare))
    check("a beast asleep off the grass is not rolling (no FAIL)", verdict[0] is None and verdict[2]["rollA"] == 0, verdict)

    pads = [(k, getattr(v, k)) for k in dir(v) if k.startswith("PAD_") and isinstance(getattr(v, k), tuple)]
    near = [(a, b) for (a, pa) in pads for (b, pb) in pads if a < b and pa != pb
            and abs(pa[0] - pb[0]) < v.TEST_SIZE and abs(pa[1] - pb[1]) < v.TEST_SIZE]
    check("PAD_SLEEP is a fire pad and overlaps no other pad", v.PAD_SLEEP in v.FIRE_PADS
          and not [p for p in near if "PAD_SLEEP" in p], near)
    check("furnace_sleep is a registered chain", any(c[0] == "furnace_sleep" for c in v.suite.chains),
          [c[0] for c in v.suite.chains])
    src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    body = src.split("def furnace_sleep")[1].split("\ndef ")[0]
    check("furnace_sleep tears down its fires and weather lock", "@_teardown(fire=True, weather=True)\ndef furnace_sleep" in src)
    check("furnace_sleep grades with sleep_ignition_verdict, reads ProbeSleep, controls on bare soil",
          "sleep_ignition_verdict(" in body and '"ProbeSleep"' in body and "_soil(t, r)" in body
          and '_plants(t, "RM_FE_Plant_EmberGrass", plots["A"])' in body)
    room = src.split("def furnace_room")[1].split("\ndef ")[0]
    check("furnace_room grades with room_heat_verdict", "room_heat_verdict(" in room)
    bed = open(os.path.join(HERE, "Source", "CompFurnaceBedIgnition.cs"), encoding="utf-8").read()
    check("ProbeSleep reports the sleep roll's own record (litAfterTicks)",
          "public static string ProbeSleep(Pawn pawn)" in bed and ";litAfterTicks=" in bed and "sleepLitAfterTicks = restingTicks" in bed)
    patch = open(os.path.join(HERE, "Patches", "RM_PyrelandsIgniters_Comps.xml"), encoding="utf-8").read()
    check("the heat pusher's def cap is lifted (the ceiling lives in the postfix)",
          "<heatPushMaxTemperature>1000</heatPushMaxTemperature>" in patch)


def test_on_site_finds_the_site_2026_11_12():
    """PYRELANDS_SITE_DIAGNOSE_WRONG_BIOME_TWICE: with no recorded site and a foreign map 1, _on_site finds the loaded
    RM_Pyrelands map from set_current_map's loadedMaps; with none loaded it raises an UNMEASURED SITE (never a mod FAIL)."""
    v = _load_validation("pyre_validation_onsite")

    class _S(object):
        def __init__(self, maps):
            self.maps, self.cur, self.calls = maps, 1, []

        def call(self, tool, **p):
            self.calls.append(tool)
            if tool == "jawa/map_info":
                return {"mapId": self.cur, "mapBiome": self.maps.get(self.cur)}
            if tool == "jawa/set_current_map":
                if p["mapId"] not in self.maps:
                    # the real refusal (JawaBenchMapInfoTools.cs Fail): the list rides under `details`, not at the top
                    return {"success": False, "message": "No loaded map has uniqueID %s." % p["mapId"],
                            "details": {"loadedMaps": [{"mapId": k, "biome": b} for k, b in self.maps.items()]}}
                self.cur = p["mapId"]
            if tool == "jawa/name_colony":
                return {"success": True, "settlements": [{"tile": 5}]}
            return {"success": True}

    class _T(object):
        upstream_failed, watch = False, None

        def __init__(self, maps):
            self.session, self.rec = _S(maps), []

        def _record(self, *a):
            self.rec.append(a)

    v._GEN.clear()
    t = _T({1: "RM_TheRot", 4: "RM_Pyrelands"})
    v._on_site(t)
    check("foreign map 1, site loaded as map 4 -> map 4 current and recorded",
          t.session.cur == 4 and v._GEN.get("site_map") == 4, (t.session.calls, v._GEN))
    # RIMMANDRAKE_LOAD_PYRELANDS_SITE_IN_TESTQ_CHAINS_RAN_BOREAL: with no Pyrelands map loaded (a testq job on a foreign
    # BorealForest map, 2026-11-13) _on_site loads the REGISTERED site (test_site_saves.json `pyrelands`) once through
    # northstar_site.reload_fixture, and reads UNMEASURED SITE only when that load fails, naming why
    loads = []

    def fake_reload(s, name, tile, map_id=None, **_kw):
        loads.append((name, tile, map_id))
        s.maps[7] = "RM_Pyrelands"
        s.cur = 7
        return {"mapId": 7, "tile": tile, "mapBiome": "RM_Pyrelands"}
    real_ns = v._northstar_site
    reg = {"pyrelands": {"save": "NS_Pyrelands_site_1_417df172fdb5_calm3", "tile": 5, "mapId": 1}}
    real_reg = v._site_registry
    try:
        v._northstar_site = lambda: type("NS", (), {"reload_fixture": staticmethod(fake_reload)})
        v._site_registry = lambda: reg
        v._GEN.clear()
        t = _T({0: "BorealForest"})
        v._on_site(t)
        check("no Pyrelands map loaded -> the registered site is loaded through northstar_site.reload_fixture",
              loads == [("NS_Pyrelands_site_1_417df172fdb5_calm3", 5, 1)] and t.session.cur == 7
              and v._GEN.get("site_map") == 7, (loads, t.session.cur, v._GEN))
        t.session.maps.pop(7)
        t.session.cur = 0
        try:
            v._on_site(t)
            raised = None
        except v.ExpectationFailed as ex:
            raised = str(ex)
        check("the site is loaded once per run: a second loss reads UNMEASURED SITE, no second load",
              len(loads) == 1 and bool(raised) and raised.startswith("UNMEASURED SITE"), (loads, raised))

        def bad_reload(s, name, tile, map_id=None, **_kw):
            raise RuntimeError("no Playing map within 420s of load_game %s" % name)
        v._northstar_site = lambda: type("NS", (), {"reload_fixture": staticmethod(bad_reload)})
        v._GEN.clear()
        t = _T({1: "RM_TheRot", 2: "AridShrubland"})
        try:
            v._on_site(t)
            raised = None
        except v.ExpectationFailed as ex:
            raised = str(ex)
        check("no Pyrelands map loaded and the load fails -> 'UNMEASURED SITE' naming the loaded maps and the load's error",
              bool(raised) and raised.startswith("UNMEASURED") and "AridShrubland" in raised
              and "no Playing map within 420s" in raised, raised)
        bad = []
        v._northstar_site = lambda: type("NS", (), {"reload_fixture": staticmethod(
            lambda s_, name, tile, map_id=None: bad.append(name) or bad_reload(s_, name, tile, map_id))})
        try:
            v._on_site(t)
            raised = None
        except v.ExpectationFailed as ex:
            raised = str(ex)
        check("a later chain after a failed load: no second load, and the same load error is named",
              not bad and bool(raised) and "no Playing map within 420s" in raised, (bad, raised))
        v._site_registry = lambda: {}
        v._GEN.clear()
        t = _T({0: "BorealForest"})
        try:
            v._on_site(t)
            raised = None
        except v.ExpectationFailed as ex:
            raised = str(ex)
        check("no registered pyrelands site -> UNMEASURED SITE saying so, no load", bool(raised)
              and "no registered" in raised and raised.startswith("UNMEASURED"), raised)
    finally:
        v._northstar_site, v._site_registry = real_ns, real_reg
    reg_live = v._site_registry().get("pyrelands") or {}
    check("the committed registry names the site save and tile _on_site loads",
          bool(reg_live.get("save")) and reg_live.get("tile") is not None, reg_live)
    v._GEN.clear()
    t = _T({1: "RM_Pyrelands"})
    v._on_site(t)
    check("already on the site -> no set_current_map", "jawa/set_current_map" not in t.session.calls, t.session.calls)


def offline_acceptance_rows(biome_xml, fauna_xml, capacity_xml, damage_xml, shipped_texts):
    """Pure. Three leaves provable from defs, each failing alone -> {row: (ok, why)}.
    biome_text_says_engineered | flamefang_bite_carries_venom | paved_strip_excised."""
    out = {}
    m = re.search(r"<defName>RM_Pyrelands</defName>.*?<description>(.*?)</description>", biome_xml, re.S)
    desc = m.group(1) if m else ""
    out["biome_text_says_engineered"] = ("genetically engineered" in desc, desc[:120])
    race = re.search(r"<defName>RM_Flamefang</defName>(.*?)</ThingDef>", fauna_xml, re.S)
    hops = {
        "race bite uses RM_FlamefangBite": bool(race) and "<li>RM_FlamefangBite</li>" in race.group(1),
        "maneuver RM_FlamefangBite deals RM_FlamefangVenomBite": bool(re.search(
            r"<requiredCapacity>RM_FlamefangBite</requiredCapacity>.*?<meleeDamageDef>RM_FlamefangVenomBite</meleeDamageDef>",
            capacity_xml, re.S)),
        "RM_FlamefangVenomBite applies hediff RM_FlamefangVenom": bool(re.search(
            r"<defName>RM_FlamefangVenomBite</defName>.*?<hediff>RM_FlamefangVenom</hediff>", damage_xml, re.S)),
    }
    out["flamefang_bite_carries_venom"] = (all(hops.values()), [k for k, ok in hops.items() if not ok])
    hits = [p for p, txt in shipped_texts.items() if re.search(r"firebreak|paved.?strip", txt, re.I)]
    out["paved_strip_excised"] = (not hits, hits)
    return out


def test_offline_acceptance_2026_11_12():
    """Proof plan 2026-11-12 B2: the leaves a def read settles, each with a mutant that must fail it ALONE."""
    rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()
    files = (rd("Defs", "BiomeDefs", "Pyrelands.xml"), rd("Defs", "ThingDefs_Races", "RM_PyrelandsPortedFauna.xml"),
             rd("Defs", "ToolCapacityDefs", "RM_FlamefangBite.xml"), rd("Defs", "DamageDefs", "RM_FlamefangVenomBite.xml"))
    shipped = {}
    for sub in ("Defs", "Patches", "Languages"):
        for root, _d, names in os.walk(os.path.join(HERE, sub)):
            for n in names:
                if n.endswith(".xml"):
                    p = os.path.join(root, n)
                    shipped[os.path.relpath(p, HERE)] = open(p, encoding="utf-8").read()
    check("offline acceptance read %d shipped xml files (instrument sees)" % len(shipped), len(shipped) > 20, len(shipped))
    rows = offline_acceptance_rows(*files, shipped_texts=shipped)
    for row, (ok, why) in sorted(rows.items()):
        check("leaf %s holds on the shipped defs" % row, ok, why)
    mutants = {
        "biome_text_says_engineered": (files[0].replace("genetically engineered", "wild"),) + files[1:],
        "flamefang_bite_carries_venom": files[:3] + (files[3].replace("<hediff>RM_FlamefangVenom</hediff>", "<hediff>Cut</hediff>"),),
    }
    for row, fs in mutants.items():
        got = offline_acceptance_rows(*fs, shipped_texts=shipped)
        others = [r for r in got if r != row and got[r][0] != rows[r][0]]
        check("mutant for %s fails it and only it" % row, not got[row][0] and not others, (got[row], others))
    got = offline_acceptance_rows(*files, shipped_texts=dict(shipped, **{"Defs/X.xml": "<defName>RM_PavedStrip</defName>"}))
    check("mutant: a shipped paved strip def fails paved_strip_excised alone",
          not got["paved_strip_excised"][0] and got["biome_text_says_engineered"][0], got["paved_strip_excised"])


def test_ruins_count_charred_floors_2026_11_15(v=None):
    """RIMMANDRAKE_COUNT_RUIN_CHARRED_FLOORS_AS_SCORCHED_BY_DESIGN: visit 1 read ruins_scorched at 83% twice (75 deep ash, 6
    AncientConcrete, 9 TileLimestone) because the genstep keeps a ruin's floor and paints it RM_FE_Charred (CharFloor) and the
    check counted only deep ash. A charred floor is scorched; an unpainted one (CharFloor off) is not."""
    v = v or _load_validation("pyre_validation_ruins")
    share = v.ruin_scorched_share
    visit = {"RM_FE_Ash_Deep": 75, "AncientConcrete": 6, "TileLimestone": 9}
    check("ruins: visit 1's samples with every floor charred read scorched",
          share(visit, 15) >= v.RUIN_ASH_MIN, share(visit, 15))
    check("ruins: the same samples with CharFloor disabled (0 charred) fail the bar",
          share(visit, 0) < v.RUIN_ASH_MIN, share(visit, 0))
    check("ruins: a third of the floors charred still fails", share(visit, 3) < v.RUIN_ASH_MIN, share(visit, 3))
    check("ruins: no cells -> None, never a pass", share({}, 0) is None)
    check("ruins: water counts, a clean floor does not",
          share({"RM_FE_Ash_Deep": 80, "WaterShallow": 10, "TileLimestone": 10}, 0) == 0.9)
    check("ruins: an over-count never reads above 1", share({"RM_FE_Ash_Deep": 9}, 5) == 1.0)

    class _T(object):
        upstream_failed = False

        def __init__(self, reply):
            self.session, self.reply, self.rec, self.calls = object(), reply, [], []

        def bridge_call(self, tool, **p):
            self.calls.append((tool, p))
            return self.reply

        def _record(self, *a):
            self.rec.append(a)

    t = _T({"success": True, "result": "cells=9;floors=4;charred=3"})
    got = v._charred(t, "10,10,3,3")
    check("ruins: ProbeCharred parsed", got == {"cells": 9, "floors": 4, "charred": 3}, got)
    check("ruins: ProbeCharred called on PyrelandsAsh with the rect",
          t.calls == [("jawa/static_call", {"type": v.ASH_SAND, "method": "ProbeCharred", "args": "10,10,3,3"})], t.calls)
    for bad in ({"success": True, "result": "error=no ColorDef RM_FE_Charred"}, {"success": True, "result": ""}):
        t = _T(bad)
        try:
            v._charred(t, "1,1,3,3")
            check("ruins: unreadable ProbeCharred %r is UNMEASURED" % bad, False, "returned")
        except Exception as ex:
            check("ruins: unreadable ProbeCharred %r is UNMEASURED" % bad,
                  type(ex).__name__ == "_Unmeasured" and t.rec and t.rec[0][0] == "UNMEASURED", repr(ex))
    t = _T(None)
    t.session = None
    check("ruins: offline ProbeCharred is {}", v._charred(t, "1,1,3,3") == {})

    src = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read()
    body = src[src.index("def ruins(t):"):src.index('@suite.chain("burn_line")')]
    check("ruins chain reads charred floors and scores with ruin_scorched_share",
          "_charred(t, " in body and "ruin_scorched_share(got, charred)" in body)
    cs = open(os.path.join(HERE, "Source", "PyrelandsIgnitionBridge.cs"), encoding="utf-8").read()
    hook = open(os.path.join(HERE, "Source", "FireEcologyHook.cs"), encoding="utf-8").read()
    check("PyrelandsIgnitionBridge.ProbeCharred exists in C#", "public static string ProbeCharred(string rect)" in cs
          and "class PyrelandsIgnitionBridge" in cs and v.ASH_SAND.endswith(".PyrelandsIgnitionBridge"))
    check("ProbeCharred reads the ColorDef CharFloor paints", '"RM_FE_Charred"' in cs
          and 'GetNamedSilentFail("RM_FE_Charred")' in hook)


def test_old_save_row_skips_a_fixture_born_lit_2026_11_15():
    """RIMMANDRAKE_SKIP_OLD_SAVE_ROW_ON_FIXTURE_BORN_LIT: opening_front_old_save_inert reads UNMEASURED SITE on a map that
    lit its own front at birth (visit 1: litTick 372539 = birth, lit 5, aged past the window by earlier chains), and still
    fails a save that lights its front late."""
    v = _load_validation("pyre_validation_obl")
    w = v.OPENING_WINDOW
    born, now = 372539, 372539 + 40000

    def kv(done="True", lit="0", lit_tick="-1", age=now - born, at=now):
        return {"done": done, "lit": lit, "litTick": str(lit_tick), "mapAge": str(age), "now": str(at)}

    cases = [
        ("fixture lit at its birth tick", kv(lit="5", lit_tick=born), "UNMEASURED", "SITE"),
        ("fixture lit on its first watch interval", kv(lit="5", lit_tick=born + 250), "UNMEASURED", "SITE"),
        ("fixture lit at the window's last tick", kv(lit="5", lit_tick=born + w), "UNMEASURED", "SITE"),
        ("pre-change save lit late (after load)", kv(lit="27", lit_tick=now - 10), "FAIL", "lit"),
        ("save lit one tick past its window", kv(lit="3", lit_tick=born + w + 1), "FAIL", "lit"),
        ("save still owes its front", kv(done="False"), "FAIL", "owes"),
        ("lit count with no litTick", kv(lit="4"), "FAIL", "lit"),
        ("clean old save", kv(), "PASS", "litTick=-1"),
        ("fresh map inside the window", kv(lit="5", lit_tick=born, age=w, at=born + w), "UNMEASURED", "fresh map"),
        ("unreadable probe", {}, "UNMEASURED", "unreadable"),
        ("probe with no mapAge", {"done": "True", "lit": "0", "litTick": "-1"}, "UNMEASURED", "unreadable"),
    ]
    for name, reply, want, word in cases:
        got, why = v.old_save_opening_verdict(reply, w)
        check("old-save row: %s -> %s" % (name, want), got == want and word in why, (got, why))
    got, why = v.old_save_opening_verdict(kv(), w, rearmed=True)
    check("old-save row: a re-arm this session -> UNMEASURED HARNESS", got == "UNMEASURED" and "HARNESS" in why, (got, why))
    chain = open(os.path.join(HERE, "validation.py"), encoding="utf-8").read().split("def opening_front(t)")[1].split("\ndef ")[0]
    check("opening_front_old_save_inert reads its verdict from old_save_opening_verdict",
          "old_save_opening_verdict(" in chain.split('"opening_front", shows')[0], chain[:200])


def test_sky_clauses_2026_11_15():
    """RIMMANDRAKE_ROW_SKY_CLAUSES_ONCE_READ_BY_HAND: the cinderfall/blackrain chains carry one row per sc_three_skies
    clause, and each row fails on a def with that clause's mechanism removed (and only that row)."""
    v = _load_validation("pyre_validation_sky")
    wd = os.path.join(HERE, "Defs", "WeatherDefs")
    texts = {n: open(os.path.join(wd, n), encoding="utf-8").read() for n in ("Cinderfall.xml", "AshFall.xml", "BlackRain.xml")}
    # three_skies_from_noon and blackrain_wash_vs_clear_patch: the sc_three_skies clauses (each sky from a reload of
    # skies_noon; the clear-sky second patch) RIMMANDRAKE_BUILD_PYRELANDS_GAP_SCENE_PARTS_TEN_SCENES_OWED added.
    # the noon captures run before the lightning windows (selftest_pyrelands_no_trailing_wait ORDER)
    rows = {"cinderfall": ["three_skies_from_noon", "blackrain_wash_vs_clear_patch", "cinderfall_distinct",
                           "cinderfall_lightning"],
            "blackrain": ["blackrain_reads", "blackrain_washes_ash", "blackrain_fires_out"]}
    for name, fn in v.suite.chains:
        if name in rows:
            import modcheck.suite as MS
            probe = MS._DeclarationProbe()
            fn(probe)
            got = [c.name for c in probe.components if c.name != "teardown"]
            check("chain %s carries one row per clause" % name, got == rows[name], got)
    src = open(os.path.join(HERE, "Source", "RM_PyrelandsMod.cs"), encoding="utf-8").read()
    kern = open(os.path.join(HERE, "Source", "Kernel", "RM_FireEcoKernel.cs"), encoding="utf-8").read()

    def shipped_douse(src, kern):
        on = re.search(r"static bool blackRainDousingEnabled\s*=\s*(\w+);", src)
        amt = re.search(r"static float blackRainDousing\s*=\s*(\w+);", src)
        amt = amt and amt.group(1)
        if amt and not re.match(r"[\d.]+f?$", amt):   # a named constant: its literal
            m = re.search(r"const float %s\s*=\s*([\d.]+)f?;" % amt, src)
            amt = m and m.group(1)
        name = re.search(r'const string BlackRainDefName\s*=\s*"(\w+)"', kern)
        return ({"blackRainDousingEnabled": on and on.group(1), "blackRainDousing": amt and amt.rstrip("f")},
                name and name.group(1))

    def clauses(texts=texts, src=src, kern=kern):
        settings, douse_def = shipped_douse(src, kern)
        return v.sky_clause_defs(v.sky_defs_from_xml(texts.values()), settings, douse_def)

    shipped = clauses()
    for clause, (ok, why) in sorted(shipped.items()):
        check("clause %s holds on the shipped defs" % clause, ok is True, why)
    strike = "<eventClass>WeatherEvent_LightningStrike</eventClass>"
    ash_strike = texts["AshFall.xml"].replace("</WeatherDef>", "<eventMakers><li><averageInterval>640</averageInterval>"
                                              "<eventClass>WeatherEvent_LightningStrike</eventClass></li></eventMakers></WeatherDef>", 1)
    mutants = {
        "lightning": {"texts": dict(texts, **{"Cinderfall.xml": texts["Cinderfall.xml"].replace(
            strike, "<eventClass>WeatherEvent_LightningFlash</eventClass>")})},
        "lightning (ash fall strikes too)": {"texts": dict(texts, **{"AshFall.xml": ash_strike})},
        "ash_wash": {"texts": dict(texts, **{"BlackRain.xml": re.sub(r"<rainRate>[^<]*</rainRate>", "<rainRate>0</rainRate>",
                                                                     texts["BlackRain.xml"])})},
        "fires_out (dousing off)": {"src": src.replace("static bool blackRainDousingEnabled = true;",
                                                       "static bool blackRainDousingEnabled = false;")},
        "fires_out (dousing 0)": {"src": re.sub(r"const float BlackRainDousingDefault = [\d.]+f;", "const float BlackRainDousingDefault = 0f;", src)},
        "fires_out (hook keys another def)": {"kern": kern.replace('BlackRainDefName = "RM_FE_BlackRain"', 'BlackRainDefName = "Rain"')},
    }
    for label, kw in mutants.items():
        clause = label.split(" ")[0]
        check("mutant %s is a real edit" % label, any(kw[k] != {"texts": texts, "src": src, "kern": kern}[k] for k in kw))
        changed = sorted(k for k, (ok, _w) in clauses(**kw).items() if ok is not True)
        check("mutant %s fails its clause and only it" % label, changed == [clause], changed)
    live = v.sky_defs_from_live({v.CINDERFALL: {"rainRate": 0, "eventMakers": [{"eventClass": "RimWorld.WeatherEvent_LightningStrike"}]},
                                 v.ASHFALL: {"rainRate": 0, "eventMakers": []}, v.BLACKRAIN: {"rainRate": 1.1, "eventMakers": None}})
    got = v.sky_clause_defs(live, {"blackRainDousingEnabled": "True", "blackRainDousing": "40"})
    check("live def read: a serialised strike counts, rainRate and the dousing settings read",
          got["lightning"][0] is True and got["ash_wash"][0] is True and got["fires_out"][0] is True, got)
    got = v.sky_clause_defs(v.sky_defs_from_live({v.CINDERFALL: {"rainRate": 0}, v.ASHFALL: {"rainRate": 0}, v.BLACKRAIN: {}}),
                            {"blackRainDousingEnabled": None, "blackRainDousing": None})
    check("live def read: unserialised eventMakers, rainRate and unread settings are unread (None), never a fail or a pass",
          got["lightning"][0] is None and got["ash_wash"][0] is None and got["fires_out"][0] is None, got)
    # live verdicts, fed visit 1's hand-read numbers (evidence/three_skies.json, rain_fire.json) and the mechanism removed
    cinder, ash = [0, 0, 12, 0, 0, 3, 4, 17, 0, 4], [0] * 10
    check("lightning passes on visit 1's settled windows", v.lightning_verdict(cinder, ash)[0])
    check("lightning fails with no strike under cinderfall", not v.lightning_verdict([0] * 10, ash)[0])
    check("lightning fails with strikes under ash fall", not v.lightning_verdict(cinder, [3] + [0] * 9)[0])
    check("lightning is unread (None), never a fail or a pass, on an unread window",
          v.lightning_verdict(cinder[:9] + [None], ash)[0] is None)
    check("wash passes on visit 1's black-rain loss over a dry-wear clear", v.wash_verdict((450.0, 449.0), (315.027, 161.088))[0])
    check("wash fails with black rain no wetter than clear", not v.wash_verdict((450.0, 449.0), (450.0, 449.0))[0])
    check("wash fails when black rain takes less than twice clear's loss", not v.wash_verdict((450.0, 380.0), (450.0, 330.0))[0])
    check("wash fails on a bare or unread patch", not v.wash_verdict((450.0, 449.0), (0.0, 0.0))[0]
          and not v.wash_verdict((None, 1.0), (450.0, 100.0))[0])
    rf = [64, 64, 64, 64, 64, 64, 64, 26, 0, 0, 0, 0]
    check("fires_out fails on visit 1's pads (both out at 2,250)", not v.fires_out_verdict(rf, rf)[0])
    check("fires_out passes when black rain is out while clear burns",
          v.fires_out_verdict([64] * 8 + [26, 0, 0, 0], [64, 40, 10, 0] + [0] * 8)[0])
    check("fires_out fails on an unread or short series", not v.fires_out_verdict(rf, rf[:-1])[0]
          and not v.fires_out_verdict(rf, rf[:-1] + [None])[0])
    # the wash row's clock instrument (RIMMANDRAKE_TRACE_PYRE_BLACKRAIN_ASH_PATCH_STALLS_THE_CLOCK)
    stall = [{"executed": 60, "wallS": 7.5, "stepMs": 7400.0, "maxFrameMs": 900.0}]
    frame = [{"executed": 60, "wallS": 7.5, "stepMs": 300.0, "maxFrameMs": 6000.0}]
    prof = {"methods": [{"method": "A:x", "totalMs": 5.0, "calls": 2}, {"method": "B:y", "totalMs": 7000.0, "calls": 120},
                        {"method": "Ns.C:z", "totalMs": None, "calls": 0}]}
    ps = v.wash_probe_summary(stall, prof)
    check("wash probe: 8 ticks/s, the ticks cost (stepShare ~1), the costly method first",
          ps["tps"] == 8.0 and ps["stepShare"] > 0.9 and ps["top"][0][0] == "B:y" and len(ps["top"]) == 2
          and ps["calls"] == {"A:x": 2, "B:y": 120, "C:z": 0}, str(ps))
    check("wash probe: a method keeps its type and name only", v._short_method("Verse.AI.Pathing:Recalc") == "Pathing:Recalc")
    check("wash probe: a frame-bound stall reads stepShare near 0",
          v.wash_probe_summary(frame, None)["stepShare"] < 0.1)
    check("wash probe: nothing read is None, never a rate", v.wash_probe_summary([], None)["tps"] is None)


def test_lightning_row_counts_strikes_2026_11_21():
    """RIMMANDRAKE_TRACE_PYRE_ASHFALL_FIRE_IN_FIRST_LIGHTNING_WINDOW: cinderfall_lightning decides on lightning STRIKES
    (calls of WeatherEvent_LightningStrike.FireEvent, counted by jawa/health_profile), never on new fires. The SHIPPED row
    (_sky_lightning) runs against a fake game; only the game's replies are faked.
    Range: under each sky, the strikes per window and the new fires per window, each one of four shapes (none, one in the
    first window, scattered, every window), set apart, so a fire with no strike and a strike with no fire both occur; the
    profiler runs, is refused, does not resolve, or stops counting before the last window; the planted fault on or off.
    4 x 4 x 4 x 4 x 4 = 1024 cases, plus the plant. Left out: the real strike rate and fire spread (live, Stage 6), and the
    weather blend (vanilla: WeatherManager.TransitionTicks 4000 < SKY_SETTLE_TICKS 4500, read from source)."""
    import itertools
    v = _load_validation("pyre_validation_strikes")
    N = v.SKY_WINDOWS
    shapes = {"none": [0] * N, "first": [1] + [0] * (N - 1), "scattered": [0, 2, 0, 0, 5, 0, 0, 0, 1, 0], "every": [3] * N}

    class Game(object):
        def __init__(self, strikes, fires, profiler="ok"):
            self.strikes, self.fires, self.profiler = strikes, fires, profiler   # {sky: per-window list}
            self.sky, self.window, self.calls, self.reads, self.log = None, 0, 0, 0, []

        def bridge_call(self, tool, **kw):
            self.log.append((tool, kw))
            if tool == "jawa/health_profile":
                a = kw.get("action")
                if a == "start":
                    self.calls, self.reads = 0, 0
                    if self.profiler == "refused":
                        return {"success": False, "error": "refused: the campaign profile does not allow it"}
                    if self.profiler == "unresolved":
                        return {"success": True, "profile": {"status": "running", "methods": [], "refused": [kw.get("methods")]}}
                    return {"success": True, "profile": {"status": "running", "refused": [],
                                                         "methods": [{"method": kw.get("methods"), "calls": 0}]}}
                if a == "status":
                    self.reads += 1
                    expired = self.profiler == "expires" and self.reads >= N
                    return {"success": True, "profile": {"status": "expired" if expired else "running", "refused": [],
                                                         "methods": [{"method": v.STRIKE_METHOD, "calls": self.calls}]}}
                return {"success": True, "profile": {"status": "stopped"}}
            return {"success": True}

        def wait(self, n):
            assert n == v.SKY_WINDOW_TICKS, n
            self.calls += self.strikes.get(self.sky, [0] * N)[self.window]
            self.window += 1

        def count(self):
            return self.fires.get(self.sky, [0] * N)[self.window - 1]

    def run(game, plant=None):
        """-> ("PASS"|"FAIL"|"UNMEASURED", why, notes) of the shipped row against `game`."""
        notes = []
        patched = dict(_live=lambda t: True, _independent=lambda t: None, _sky_def_leg=lambda t, c: None,
                       _isolate=lambda t: None, _extinguish=lambda t: None,
                       _comp=lambda t, *a, **k: __import__("contextlib").nullcontext(),
                       _note=lambda t, label, data: notes.append((label, data)),
                       _wait=lambda t, n, fast=None: game.wait(n), _count=lambda t, d, rect=None: game.count(),
                       _things=lambda t, d, rect=None, limit=500, allow_truncated=False: [{"def": "Fire", "x": 7, "z": 9}] * min(limit, game.count()))

        def sky(t, w):
            game.sky, game.window = w, 0
        patched["_sky"] = sky

        def unmeasured(t, why):
            raise v._Unmeasured(why)
        patched["_unmeasured"] = unmeasured
        saved = dict((k, getattr(v, k)) for k in patched)
        env = os.environ.pop(v.PLANT_ASHFALL_STRIKE_ENV, None) if hasattr(v, "PLANT_ASHFALL_STRIKE_ENV") else None
        try:
            for k, f in patched.items():
                setattr(v, k, f)
            if plant:
                os.environ[v.PLANT_ASHFALL_STRIKE_ENV] = plant
            try:
                v._sky_lightning(game)
                return "PASS", "", notes
            except v.ExpectationFailed as e:
                return "FAIL", str(e), notes
            except v._Unmeasured as e:
                return "UNMEASURED", str(e), notes
        finally:
            for k, f in saved.items():
                setattr(v, k, f)
            os.environ.pop(getattr(v, "PLANT_ASHFALL_STRIKE_ENV", "PYRE_PLANT_ASHFALL_STRIKE"), None)
            if env is not None:
                os.environ[v.PLANT_ASHFALL_STRIKE_ENV] = env

    C, A = v.CINDERFALL, v.ASHFALL
    # visit 2's reading: 91 cinderfall fires, one ash-fall fire in the first window, and (the trace) no strike under ash fall
    visit2 = Game({C: shapes["scattered"], A: shapes["none"]},
                  {C: [1, 12, 0, 9, 0, 0, 31, 13, 1, 24], A: [1, 0, 0, 0, 0, 0, 0, 0, 0, 0]})
    got, why, notes = run(visit2)
    check("visit 2's one ash-fall fire with no strike PASSES the row (it is not lightning)", got == "PASS", (got, why))
    text = json.dumps(notes, default=str)
    check("the row's note names the ash-fall fire as not lightning, with its window and cell",
          "not lightning" in text and '"window": 1' in text and '"x": 7' in text, text[:600])
    starts = [kw for tool, kw in visit2.log if tool == "jawa/health_profile" and kw.get("action") == "start"]
    check("the row counts strikes on %s, once for each sky" % getattr(v, "STRIKE_METHOD", "?"),
          [kw.get("methods") for kw in starts] == [getattr(v, "STRIKE_METHOD", None)] * 2, starts)
    got, why, _ = run(Game({C: shapes["scattered"], A: shapes["first"]}, {C: shapes["scattered"], A: shapes["none"]}))
    check("one strike under ash fall that lit nothing (a fogged cell, bare sand) FAILS the row", got == "FAIL", (got, why))
    # the planted fault: the ash-fall leg under a vanilla strike maker
    plant = Game({C: shapes["scattered"], "DryThunderstorm": shapes["scattered"], A: shapes["none"]},
                 {C: shapes["scattered"], "DryThunderstorm": shapes["scattered"]})
    got, why, notes = run(plant, plant="DryThunderstorm")
    check("PLANTED: the ash-fall leg under DryThunderstorm FAILS the row and says it was planted",
          got == "FAIL" and any("PLANTED" in label for label, _ in notes), (got, why, notes[:1]))
    check("PLANTED: the planted sky is the one locked for the ash-fall leg",
          "DryThunderstorm" in json.dumps([n for n in notes], default=str), notes[:1])
    # the whole range
    wrong, counts = [], {}
    for sc, sa, fc, fa, prof in itertools.product(shapes, shapes, shapes, shapes, ("ok", "refused", "unresolved", "expires")):
        got, why, _ = run(Game({C: shapes[sc], A: shapes[sa]}, {C: shapes[fc], A: shapes[fa]}, profiler=prof))
        want = "UNMEASURED" if prof != "ok" else ("PASS" if sc != "none" and sa == "none" else "FAIL")
        counts[got] = counts.get(got, 0) + 1
        if got != want:
            wrong.append((sc, sa, fc, fa, prof, got, want, why[:120]))
    print("     range: 1024 cases read, verdicts %r, wrong %d (limit 0)" % (sorted(counts.items()), len(wrong)))
    check("every case of the range reads the verdict its strikes support (fires never decide; no read is never a verdict)",
          not wrong and sum(counts.values()) == 1024, wrong[:5])


def test_burn_history_probe_reads_after_prune_2026_11_22():
    """RIMMANDRAKE_FIX_PYRE_BURN_HISTORY_PROBE_COUNTS_BEFORE_IT_PRUNES: ProbeBurnHistory read burnHistTicks.Count, then called
    BurnCenterAgo (which prunes), then indexed [n - 1] with the stale count: ArgumentOutOfRangeException once a history is
    two game weeks old (visit 5, sc_walk walk_master_off_then_on). The probe and BurnCenterAgo now both read through one
    kernel call that prunes first (RM_BurnKernel.IndexAgoPruned / ProbeHistory; the regime sweep is in the fuzz, burn family).
    Red on e63595716c: the probe indexed the lists itself."""
    bl = open(os.path.join(HERE, "Source", "MapComponent_BurnLine.cs"), encoding="utf-8").read()
    probe = bl.split("public static string ProbeBurnHistory(int ticksAgo)")[1].split("\n        }\n")[0]
    ago = bl.split("public IntVec3 BurnCenterAgo(int ticksAgo)")[1].split("\n        }\n")[0]
    check("ProbeBurnHistory summarises through RM_BurnKernel.ProbeHistory (prune, then read)",
          "RM_BurnKernel.ProbeHistory(" in probe, probe[:200])
    raw = re.findall(r"burnHist(?:Ticks|Cells)(?:\.Count|\s*\[)", probe)
    idx = re.findall(r"burnHistCells\s*\[\s*(\w+)", probe)
    check("ProbeBurnHistory reads no history count and no tick by index of its own (a count read before the prune goes stale)",
          not any("Ticks" in r for r in raw), str(raw))
    check("ProbeBurnHistory reads cells only at indices the kernel returned after its prune",
          all(i in ("newestAt", "agoAt") for i in idx), str(idx))
    check("BurnCenterAgo answers through the same kernel call (the probe reports what the play path reads)",
          "RM_BurnKernel.IndexAgoPruned(" in ago, ago[:200])
    k = open(os.path.join(HERE, "Source", "Kernel", "RM_BurnKernel.cs"), encoding="utf-8").read()
    body = k.split("public static int ProbeHistory<T>(")[1].split("\n        }\n")[0] if "public static int ProbeHistory<T>(" in k else ""
    check("the kernel's ProbeHistory prunes before it counts",
          "IndexAgoPruned(" in body and body.find("IndexAgoPruned(") < body.find("ticks.Count"), body[:200])


def test_registered_site_loads_past_a_missing_mod_2026_11_22():
    """RIMMANDRAKE_ROUTE_PYRE_TESTQ_OFF_STEVE_NO_SITE_THERE: on SteveDesktop the registered site save records
    owlchemist.cherrypicker, which that host lacks. The bridge refused load_game with save.missing_mods, reload_fixture
    ignored the reply and polled Entry for 420 s, and every chain read UNMEASURED SITE (J20261123T064115Z-6e8714). A
    registered site is a fixture whose mod list is not the running tier's (test_site_saves.load_site loads it with
    ignoreModCompatibility for the same reason); the settle and the RM_Pyrelands read-back verify it."""
    slept = []
    g, site, tmp = _fixture_game(("missing_mods",))
    try:
        g.state = "Entry"
        with quiet():
            mi = S.reload_fixture(g, "NS_Pyrelands_site_1_abcdef123456", site, sleep=slept.append, map_id=None,
                                  ignore_mods=True)
        check("registered site: a save naming a mod the load lacks loads with ignoreModCompatibility",
              mi.get("mapBiome") == P.BIOME and any(c[0] == "rimworld/load_game" and c[1].get("ignoreModCompatibility")
                                                    for c in g.calls), (mi, [c for c in g.calls if "load" in c[0]]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    g, site, tmp = _fixture_game(("missing_mods",))
    try:
        g.state = "Entry"
        slept.clear()
        err = None
        try:
            with quiet():
                S.reload_fixture(g, "NS_Pyrelands_site_1_abcdef123456", site, sleep=slept.append, map_id=None)
        except Exception as ex:
            err = ex
        check("registered site: a missing-mods refusal without the flag is a SiteError at once, naming the code "
              "(no 420 s poll)", isinstance(err, S.SiteError) and "save.missing_mods" in str(err) and sum(slept) < 5,
              (repr(err), sum(slept)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    v = _load_validation("pyre_validation_regsite")
    seen = []

    def fake_reload(s, name, tile, map_id=None, **kw):
        seen.append(kw)
        return {"mapId": 1, "tile": tile, "mapBiome": "RM_Pyrelands"}
    real_ns, real_reg = v._northstar_site, v._site_registry
    try:
        v._northstar_site = lambda: type("NS", (), {"reload_fixture": staticmethod(fake_reload)})
        v._site_registry = lambda: {"pyrelands": {"save": "X", "tile": 5, "mapId": 1}}
        t = type("T", (), {"session": object(), "_record": lambda self, *a: None})()
        v._load_registered_site(t)
        check("registered site: validation loads it with ignore_mods", seen == [{"ignore_mods": True}], seen)
    finally:
        v._northstar_site, v._site_registry = real_ns, real_reg


def test_gate_a_reads_each_games_own_player_log_2026_12_10():
    """Gate A's log rows (3.8.2, 3.8.7) read the Player.log game_paths resolves for this game (Logs.a for ArchBig once
    two 1.7 games share the user): 2026-12-10 on ArchBig both read UNMEASURED 'no Player.log at LOCALLOW/Player.log'."""
    import game_paths
    check("gate A Env reads game_paths.PLAYER_LOG", P.Env().player_log == game_paths.PLAYER_LOG,
          "%s vs %s" % (P.Env().player_log, game_paths.PLAYER_LOG))


def test_gate_a_dates_this_games_own_start_2026_12_10():
    """Row 3.8.2 dates THIS instance's game from game_instance.procs(): 1.7's process is RimWorld.exe, so the old
    Get-Process RimWorldWin64 query found nothing and the row fell back to Player.log's first-ever creation date (FAIL on
    a game started after the deploy, ArchBig 2026-12-10); and of two games it took the newest, not this one."""
    import game_instance
    old_games = game_instance.games
    old_instance = os.environ.get(game_instance.INSTANCE_ENV)
    try:
        game_instance.games = lambda: [
            {"pid": 7, "start": 1234567.0, "instance": "b"},
            {"pid": 8, "start": 1234999.0, "instance": "a"},
        ]
        for instance, expected in (("b", 1234567.0), ("a", 1234999.0)):
            os.environ[game_instance.INSTANCE_ENV] = instance
            got = P.Env().log_birth()
            check("gate A log_birth reads the start of instance %s" % instance, got == expected, got)
    finally:
        game_instance.games = old_games
        if old_instance is None:
            os.environ.pop(game_instance.INSTANCE_ENV, None)
        else:
            os.environ[game_instance.INSTANCE_ENV] = old_instance


def test_settle_holds_the_opening_front_2026_12_10():
    """A reload's settle ticks run with fireClockEnabled off, then put it back: the fixture is saved at tick 0 with the
    opening front not yet done, so a settle with the clock on lit it on EVERY reload (0.3.0, ArchBig 2026-12-10: 110
    fires at the first chain, 1,497 after 5,000 ticks, colonists killed by smoke, 120 burned cells refusing every
    fresh-map census). The kernel (RM_BurnKernel.OpeningFront) skips the front for good when the clock is off at its
    first watch."""
    field = "fireClockEnabled"
    for initial in ("True", "False"):
        g, site, tmp = _fixture_game()
        g.settings[field] = initial
        label = "settle (clock initially %s): " % initial
        try:
            with quiet():
                S.reload_fixture(g, "NS_Pyrelands_site_1_abcdef123456", site, sleep=lambda _s: None, map_id=None)
            clock = P._norm_val(initial)
            clock_during_steps = []
            for tool, args in g.calls:
                if tool == "jawa/mod_settings_field" and args.get("action") == "set" and args.get("field") == field:
                    clock = P._norm_val(args["value"])
                if tool == "rimworld/step_game_ticks":
                    clock_during_steps.append(clock)
            check(label + "fireClockEnabled off throughout the settle ticks",
                  clock_during_steps and all(value is False for value in clock_during_steps), clock_during_steps)
            check(label + "fireClockEnabled restored to its prior value after settling",
                  P._norm_val(g.settings.get(field)) is P._norm_val(initial), g.settings.get(field))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def test_settle_restores_clock_on_refusal():
    g, site, tmp = _fixture_game(("settle_refused",))
    field = "fireClockEnabled"
    g.settings[field] = "True"
    try:
        error = None
        try:
            with quiet():
                S.reload_fixture(g, "NS_Pyrelands_site_1_abcdef123456", site, sleep=lambda _s: None)
        except P.Unmeasured as ex:
            error = str(ex)
        check("settle reports the refused tick", error and "planted settle refusal" in error, error)
        check("settle restores the clock after a refused tick",
              P._norm_val(g.settings[field]) is True, g.settings[field])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_mapgen_log_reads_this_games_log_2026_12_10():
    """P_mapgen_log scans the Player.log game_paths resolves for this game (Logs.a on ArchBig), never LOCALLOW's: on
    2026-12-10 it read UNMEASURED 'no Player.log at ...LocalLow...\\Player.log' on ArchBig and on both SteveDesktop games."""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "validation.py"), encoding="utf-8").read()
    body = src[src.index("def mapgen_log(t):"):src.index('@suite.chain("plant_census")')]
    check("mapgen_log reads game_paths.PLAYER_LOG", "PLAYER_LOG" in body and 'os.path.join(LOCALLOW, "Player.log")' not in body,
          body[:200])


def test_census_probe_spot_takes_one_of_many_2026_12_10():
    """plant_census's sanity probe asks list_things for ONE standing host plant (limit=1): a listing of one out of
    thousands is the point, so it must not refuse as truncated (ArchBig 2026-12-10: UNMEASURED 'list_things(
    RM_FE_Plant_Quickgrass) truncated (limit=1, countMatched=21092)')."""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "validation.py"), encoding="utf-8").read()
    body = src[src.index('@suite.chain("plant_census")'):src.index('@suite.chain("animal_census")')]
    check("plant_census probe spot allows a truncated list", "_things(t, host, limit=1, allow_truncated=True)" in body,
          [l.strip() for l in body.splitlines() if "limit=1" in l])


def test_scorchfruit_harvester_wastes_no_pod_2026_12_13():
    """sc_scorchfruit's scorchfruit_produces FAILed on visit 2 (sfp_v2, ArchBig, 2026-12-13): three pods were taken and no
    RM_FE_ScorchFruitYield appeared. The chain's own spawned harvester kept its random Plants skill; vanilla's
    PlantHarvestYield is 0.6 at Plants 0, and a harvest roll over it wastes the pod (40% each, three in a row about 6%).
    The harvester's Plants is now pinned (_pin_harvester, level 10: yield 1.01, no waste) before the first harvest order,
    so the row reads the mod's yield, not the colonist's roll. Runs the real chain body on a recording fake."""
    import contextlib
    v = _load_validation("pyre_validation_sfp_pin")
    calls = []
    harvester = "Colonist_1"

    class _S(object):
        pass

    class _T(object):
        session = _S()
        upstream_failed = False
        anchor = (100, 100)

        def clear_area(self, **kw):
            calls.append(("clear_area", kw))

        def spawn_pawn(self, kind, **kw):
            calls.append(("spawn_pawn", kind))
            return harvester

        def bridge_call(self, tool, **kw):
            calls.append((tool, kw))
            if tool == "jawa/set_pawn_skill":
                return {"success": True, "readBackMatches": True, "before": 0}
            return {}

        def screenshot(self, **kw):
            pass

    pods = [{"id": "RM_FE_Plant_ScorchFruit%d" % i} for i in range(3)]
    saved = {k: getattr(v, k) for k in ("_comp", "_pad", "_isolate", "_plants", "_wait", "_note", "_things", "_rect")}
    v._comp = lambda t, name, **kw: contextlib.nullcontext()
    v._pad = v._isolate = v._plants = v._wait = v._note = lambda *a, **kw: None
    v._rect = lambda t, size=6, dx=0, dz=0: (100, 100, size, size)
    v._things = lambda t, d, rect=None, limit=500, **kw: list(pods) if d == "RM_FE_Plant_ScorchFruit" else []
    try:
        try:
            v.scorchfruit_produces.__wrapped__(_T())
        except v.ExpectationFailed:
            pass        # the fake's pods never go: the chain stops at its own FAIL after the harvest orders
    finally:
        for k, f in saved.items():
            setattr(v, k, f)
    pin = [i for i, (tool, args) in enumerate(calls) if tool == "jawa/set_pawn_skill"
           and args.get("pawn") == harvester and args.get("skill") == "Plants" and args.get("level", 0) >= 8]
    order = [i for i, (tool, args) in enumerate(calls) if tool == "jawa/ordered_job"
             and args.get("pawnId") == harvester and args.get("jobDef") == "Harvest"]
    check("scorchfruit_produces: the spawned harvester's Plants is pinned at 8 or more before its first Harvest order",
          pin and order and pin[0] < order[0], {"harvester": harvester, "pin": pin, "order": order})


def main():
    for t in (test_tier, test_manifests_match_suite, test_defaults_match_source, test_gate_a, test_gate_b,
              test_gate_c, test_bridge_release_readback, test_site_pure, test_site_build, test_site_offsite_refused, test_site_roster_on_main_thread, test_offsite_note_on_main_thread, test_burn_line_shelter_sealed_2026_12_10, test_r6_shelter_walk_fits_client_timeout_2026_12_10, test_naming_dialog_lesson, test_plan_refuses_on_gate_b,
              test_suite_reads_no_genstep_as_a_thing, test_suite_wait_names_colony_and_reasserts_site,
              test_harness_fixes_2026_10_12, test_probe_skips_rock_and_food_and_clock, test_fixture_tag, test_tick_rate_probe_math, test_plan_offline, test_main_work_root_deferred, test_menu_guard_refuses_foreign_client,
              test_ash_control_and_herd_drive_2026_10_14, test_herd_window_from_measured_pace_2026_11_15,
              test_heat_guard_2026_10_15,
              test_furnace_heat_and_sleep_2026_11_08, test_on_site_finds_the_site_2026_11_12,
              test_offline_acceptance_2026_11_12, test_ruins_count_charred_floors_2026_11_15,
              test_old_save_row_skips_a_fixture_born_lit_2026_11_15, test_sky_clauses_2026_11_15,
              test_lightning_row_counts_strikes_2026_11_21, test_burn_history_probe_reads_after_prune_2026_11_22,
              test_registered_site_loads_past_a_missing_mod_2026_11_22,
              test_gate_a_reads_each_games_own_player_log_2026_12_10,
              test_gate_a_dates_this_games_own_start_2026_12_10,
              test_settle_holds_the_opening_front_2026_12_10, test_settle_restores_clock_on_refusal,
              test_mapgen_log_reads_this_games_log_2026_12_10,
              test_census_probe_spot_takes_one_of_many_2026_12_10,
              test_scorchfruit_harvester_wastes_no_pod_2026_12_13):
        try:
            t()
        except Exception as ex:
            import traceback
            traceback.print_exc()
            check("%s raised" % t.__name__, False, repr(ex))
    print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
