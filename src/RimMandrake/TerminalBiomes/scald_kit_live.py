#!/usr/bin/env python3
"""Live scene of SCALD_MECHANICS_1 (the Scald C# kit), criteria A1-A5, and the check that reads its committed record.

Drives the bridge, so `setup` and `run` go under Windows python from the repo root, on a scratch quicktest colony
(never a campaign save) with mandrake.rm.biomes loaded (it composes TerminalBiomes, DivingInteraction and Wreckage):

    python.exe src/RimMandrake/TerminalBiomes/scald_kit_live.py setup <out.json>   the two maps, cast read at tick 0
    python.exe src/RimMandrake/TerminalBiomes/scald_kit_live.py run <out.json>     stage A2-A5, advance, read; resumes
    python3    src/RimMandrake/TerminalBiomes/scald_kit_live.py record <out.json>  judge every row, write the evidence
    python3    src/RimMandrake/TerminalBiomes/scald_kit_live.py check A1           exit 0 met, 1 unmet, 2 could not look

The two maps: the SURFACE RM_TheScald map (owner by card 2026-10-23, "Surface map only": the steam lock and Scald
weather live there) and the sea-floor map RM_SeabedFloor_TheScald on RM_SeabedLayer (vents, margin, floor wrecks and
sails are generated there by RM_SeabedGenerator_TheScald). The floor tile's biome is set to RM_SeabedFloor_TheScald
by world_tile_map_generate's fixture override, and the surface tile above it to RM_TheScald (RM_SeaFloorIdentity).

What each criterion reads (the judge below is the one source; `check` re-judges the committed readings, so a row
hand-marked PASS with readings that do not hold reads unmet):
  A1  surface: RM_ScaldSteamLock active, weather RM_ScaldSteam seen, then Clear while the lock is active (the
      condition's own MTB roll: nothing in this script starts a burst), then RM_ScaldSteam again. Floor: no
      RM_ScaldSteamLock, weather never RM_ScaldSteam. Random by design (MTB 96 h): the run waits up to MAX_A1_DAYS.
  A2  floor: blueprint_place of RM_SteamCatch on a vent is accepted, off a vent refused by the place worker; a
      condenser spawned on a vent drops RM_DistilledWater after one cycle (60000 ticks); a control one off a vent
      drops none.
  A3  floor: maxFishPopulation 40 read off the tile; a fishing zone on a fish-bearing RM_ScaldMargin body; a real
      Fish job yields a Scald catch (a def in RM_TheScald.fishTypes); every boil (Saltwater) body reads no fish.
  A4  floor: a generated RM_ScaldFloorWreckHull is deconstructed by a colonist for its yield, and the colonist takes
      Burn wading boil to reach it (X in Y crossings, needed >= 1 of CROSSINGS). Pawns path around boil by
      themselves, so a 5-wide boil ring is painted round the wreck: SITE staging, recorded on the row.
  A5  floor: at the last read inside a warning every sail is within GatherFar (6, +1 cell in transit) of the warned
      vent or nearer than it began, one at least moved in; a sail spawned 14+ cells from every vent is back within
      TetherRadius (10) inside TETHER_WAIT ticks.
A3's boil half meets SeaShores' RM_Patch_SetFishTypes, which on purpose gives a Saltwater body of a sea the sea's
freshwater bands (MEASURED 2026-12-09: an 88-cell boil body on the floor rolled RM_EeshCatch). Which rule stands is
routed to the Conductor on the item; this script reads what the game does and changes neither mod.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
EVIDENCE = os.path.join(HERE, "evidence", "scald_kit_live.json")
SURFACE_TILE, FLOOR_TILE = 114600, 114490
MAX_A1_DAYS = 20          # P(no natural burst in 20 days | MTB 4 days) = e^-5 = 0.7%
CROSSINGS = 10            # x_of_y_mark needed: P(no Burn in 10 crossings of 5 boil cells) is about 1% at MTB 300 ticks
TETHER_WAIT = 12000       # MEASURED 2026-12-09: a sail crossed 61 cells in 3000 ticks; 14-20 cells needs far less
EXTRA_SURFACE = 4      # extra 60x60 surface RM_TheScald maps for A1's natural spell (independent rolls)
SCALD_CATCHES = {"RM_EeshCatch", "RM_MuddalCatch", "RM_DossCatch", "RM_ThuumCatch", "RM_ShullaCatch",
                 "RM_KarrashCatch", "RM_Saal", "RM_BladderboilCatch", "RM_EkkelCatch"}   # RM_TheScald.xml fishTypes


# --------------------------------------------------------------------------------------------- the judge (no game)
def judge(crit, r):
    """(verdict, why) for one criterion's readings. PASS only when every reading the bar needs is present and holds."""
    r = r or {}
    def need(cond, why):
        if not cond:
            raise ValueError(why)
    try:
        if crit == "A1":
            need(r.get("surface_biome") == "RM_TheScald", "surface map biome is %r" % r.get("surface_biome"))
            need(r.get("lock_on_surface") is True, "RM_ScaldSteamLock not active on the surface")
            sw = r.get("surface_weather") or {}
            seqs = [[w for _, w in v] for v in (sw.values() if isinstance(sw, dict) else [sw])]
            need(any("RM_ScaldSteam" in q for q in seqs), "RM_ScaldSteam never seen on a surface map")
            def spell(q):
                if "RM_ScaldSteam" not in q:
                    return False
                i = q.index("RM_ScaldSteam")
                if "Clear" not in q[i:]:
                    return False
                return "RM_ScaldSteam" in q[i + q[i:].index("Clear"):]
            need(any(spell(q) for q in seqs), "no steam -> Clear -> steam on any of %d surface maps in %s map-days"
                 % (len(seqs), r.get("map_days_watched")))
            need(r.get("burst_forced") is False, "a burst was forced; the spell must come from the condition's roll")
            need(r.get("floor_biome") == "RM_SeabedFloor_TheScald", "floor map biome is %r" % r.get("floor_biome"))
            need(r.get("floor_lock_seen") is False, "RM_ScaldSteamLock seen on the floor map")
            need("RM_ScaldSteam" not in [w for _, w in r.get("floor_weather") or []], "steam weather on the floor")
            need(len(r.get("floor_weather") or []) >= 2, "the floor weather was read fewer than two times")
        elif crit == "A2":
            need(r.get("on_vent_accept") is True, "blueprint on a vent was not accepted: %r" % r.get("on_vent_reason"))
            need(r.get("off_vent_accept") is False, "blueprint off a vent was accepted")
            need("vent" in str(r.get("off_vent_reason", "")).lower(), "off-vent refusal is not the vent rule: %r"
                 % r.get("off_vent_reason"))
            need(r.get("ticks_run", 0) >= 60000, "ran %s ticks, a cycle is 60000" % r.get("ticks_run"))
            need((r.get("water_near_on_vent") or 0) >= 25, "on-vent condenser dropped %r RM_DistilledWater"
                 % r.get("water_near_on_vent"))
            need(r.get("water_near_off_vent") == 0, "off-vent control dropped %r" % r.get("water_near_off_vent"))
        elif crit == "A3":
            need(r.get("boil_bodies_read", 0) > 0, "no boil body was read")
            need(r.get("boil_bodies_with_fish") == 0, "%r boil (Saltwater) bodies carry fish" % r.get("boil_bodies_with_fish"))
            need(r.get("tile_max_fish") == 40, "tile max fish population %r, not 40" % r.get("tile_max_fish"))
            need(r.get("zone_cells", 0) > 0, "no fishing zone cells on the margin body")
            need(r.get("zone_terrain") == "RM_ScaldMargin", "zone terrain %r" % r.get("zone_terrain"))
            caught = set(r.get("caught") or [])
            need(caught and caught <= SCALD_CATCHES, "catch %r is not a Scald catch" % sorted(caught))
            need(r.get("boil_bodies_read", 0) > 0, "no boil body was read")
            need(r.get("boil_bodies_with_fish") == 0, "%r boil bodies carry fish" % r.get("boil_bodies_with_fish"))
        elif crit == "A4":
            need(r.get("wreck_generated") is True, "the wreck was not placed by map generation")
            need(r.get("wreck_gone") is True, "the wreck still stands after the deconstruct job")
            need(sum((r.get("yield") or {}).values()) > 0, "the deconstruct left no yield")
            need(r.get("crossings", 0) >= 1, "no boil crossing was walked")
            need(r.get("burns", 0) >= 1, "no Burn in %r crossings of boil" % r.get("crossings"))
        elif crit == "A5":
            g = r.get("gather") or []
            need(g, "no warning phase was read")
            far = 6.0
            for row in g:   # "after" is the last read inside the warning, before the discharge
                need(row["after"] <= max(row["before"], far) + 1.0, "sail %s ended the warning %.1f from the vent, began %.1f"
                     % (row["id"], row["after"], row["before"]))
            need(any(row["after"] < row["before"] - 1 for row in g), "no sail moved toward the warned vent")
            t = r.get("tether") or {}
            need(t.get("start", 0) > 10, "the tether sail did not start past radius 10 (%r)" % t.get("start"))
            need(t.get("end", 99) <= 10, "the tether sail ended %r from the nearest vent" % t.get("end"))
        else:
            return "UNMEASURED", "unknown criterion %s" % crit
    except ValueError as e:
        return "FAIL", str(e)
    except (KeyError, TypeError) as e:
        return "UNMEASURED", "reading missing: %s" % e
    return "PASS", "all readings hold"


def check(crit):
    try:
        ev = json.load(open(EVIDENCE))
    except (OSError, ValueError) as e:
        print("UNMET %s: no readable evidence (%s)" % (crit, e))
        return 1
    row = (ev.get("criteria") or {}).get(crit)
    if not row:
        print("UNMET %s: no row" % crit)
        return 1
    v, why = judge(crit, row.get("readings"))
    print("%s %s: %s (sha %s, %s)" % ("MET" if v == "PASS" else "UNMET", crit, why, row.get("sha"), row.get("at")))
    return 0 if v == "PASS" else 1


def record(out, picks=()):
    """picks: 'A3=<other out.json>' takes that criterion's row from another run of this script."""
    d = json.load(open(out))
    other = {}
    for pk in picks:
        c, f = pk.split("=", 1)
        other[c] = json.load(open(f))
    sha = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    ev = {"what": "SCALD_MECHANICS_1 A1-A5 live readings, judged by scald_kit_live.judge", "source_run": os.path.basename(out),
          "game": d.get("game"), "build": d.get("build"), "criteria": {}}
    for c in ("A1", "A2", "A3", "A4", "A5"):
        src = other.get(c, d)
        r = (src.get("readings") or {}).get(c)
        v, why = judge(c, r)
        ev["criteria"][c] = {"verdict": v, "why": why, "sha": sha, "at": src.get("at"), "readings": r,
                             "run": os.path.basename([f for k, f in (p.split("=", 1) for p in picks) if k == c][0])
                             if c in other else os.path.basename(out)}
        print(c, v, why)
    os.makedirs(os.path.dirname(EVIDENCE), exist_ok=True)
    json.dump(ev, open(EVIDENCE, "w"), indent=1, default=str)
    print("wrote", EVIDENCE)


# --------------------------------------------------------------------------------------------- the scene (game)
def _S():
    sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
    from scenes import scenelib as S
    return S


def _save(out, d):
    json.dump(d, open(out, "w"), indent=1, default=str)


def _terrain(S, mid):
    S.need(S.call("jawa/set_current_map", mapId=mid), "set_current_map")
    r = S.need(S.call("jawa/get_terrain_batch", rects="0,0,100,100"), "terrain")
    cells = {}
    for op in r["ops"].split(";"):
        n, q = op.split(":")
        x, z, w, h = map(int, q.split(","))
        for i in range(w):
            for k in range(h):
                cells[(x + i, z + k)] = n
    return cells


def _comps(cells, name):
    seen, out = set(), []
    for c, n in cells.items():
        if n != name or c in seen:
            continue
        st, comp = [c], []
        seen.add(c)
        while st:
            a = st.pop()
            comp.append(a)
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                b = (a[0] + dx, a[1] + dz)
                if b not in seen and cells.get(b) == name:
                    seen.add(b)
                    st.append(b)
        out.append(comp)
    return sorted(out, key=len, reverse=True)


def _things(S, d, mid):
    S.call("jawa/set_current_map", mapId=mid)
    return S.call("jawa/list_things", defName=d, limit=200, includePawns=True).get("things") or []


def _dist(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def _weather(S, mid):
    S.call("jawa/set_current_map", mapId=mid)
    w = S.call("jawa/weather_get")
    return (w.get("weather") or {}).get("current"), [c.get("def") for c in w.get("conditions") or []]


def setup(out):
    S = _S()
    S.quiet()
    sm = S.biome_map(SURFACE_TILE, "RM_TheScald")
    S.call("jawa/world_tile_set", tiles=str(FLOOR_TILE), biome="RM_TheScald")
    S.call("jawa/world_commit")
    g = S.need(S.call("jawa/world_tile_map_generate", tile=FLOOR_TILE, layer="RM_SeabedLayer",
                      suggestedMapParent="RM_SeabedSite", biome="RM_SeabedFloor_TheScald", sizeX=100, sizeZ=100), "floor")
    fm = g.get("mapIndex", g.get("mapId"))
    infos = S.call("jawa/set_current_map", mapId=fm)
    S.call("jawa/kill_hostiles", mapId=fm)
    info = S.call("jawa/map_info")
    fm = info.get("mapId", fm)
    d = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "game": os.environ.get("RM_GAME_NAME", "ArchBig"),
         "maps": {"surface": sm, "floor": fm}, "readings": {},
         "floor_info": {"biome": info.get("mapBiome"), "tile": info.get("tile")}, "set_current": str(infos)[:200]}
    _save(out, d)
    print("surface map", sm, "floor map", fm, info.get("mapBiome"))


def run(out):
    S = _S()
    d = json.load(open(out))
    sm, fm = d["maps"]["surface"], d["maps"]["floor"]
    R = d.setdefault("readings", {})
    S.quiet()
    t0 = S.ticks()
    d.setdefault("t0", t0)
    cells = _terrain(S, fm)
    vents = [(t["x"], t["z"], t["id"]) for t in _things(S, "RM_ScaldVent", fm)]
    print("vents", len(vents))

    # ---- A2 placement and staging -------------------------------------------------------------------------
    if "A2" not in R:
        a2 = R["A2"] = {}
        # the place check runs on one vent and the condenser stands on another: a blueprint cannot be removed by the
        # bridge (destroy_batch's Building category would take the vent too), so the two never share a vent
        inner = [w for w in vents if 10 <= w[0] <= 88 and 10 <= w[1] <= 88] or vents
        v, cv = inner[0], inner[1 % len(inner)]
        S.call("jawa/set_current_map", mapId=fm)
        on = S.call("jawa/blueprint_place", **{"def": "RM_SteamCatch", "x": v[0], "z": v[1]})
        a2["on_vent_accept"] = bool(on.get("success"))
        a2["on_vent_reason"] = (on.get("details") or {}).get("placementCheck") or on.get("placementCheck")
        def ground_ok(c):
            return all(cells.get((c[0] + dx, c[1] + dz)) == "RM_SeaFloorGround" for dx in range(-2, 4) for dz in range(-2, 4))
        off = next(c for c in sorted(cells) if 15 <= c[0] <= 85 and 15 <= c[1] <= 85 and ground_ok(c)
                   and min(_dist(c, w) for w in vents) > 8)
        offr = S.call("jawa/blueprint_place", **{"def": "RM_SteamCatch", "x": off[0], "z": off[1]})
        a2["off_vent_cell"] = off
        a2["off_vent_accept"] = bool(offr.get("success"))
        a2["off_vent_reason"] = ((offr.get("details") or {}).get("placementCheck") or {}).get("reason", offr.get("message"))
        S.call("jawa/spawn_batch", ops="RM_SteamCatch:%d,%d" % (cv[0], cv[1]))
        S.call("jawa/spawn_batch", ops="RM_SteamCatch:%d,%d" % off)
        a2["blueprint_vent"] = v[:2]
        a2["on_vent_cell"] = cv[:2]
        a2["t_start"] = S.ticks()
        cs = _things(S, "RM_SteamCatch", fm)
        a2["condensers"] = [(t["x"], t["z"]) for t in cs]
        _save(out, d)
        print("A2 staged", a2)

    # ---- A3 fishing ----------------------------------------------------------------------------------------
    if "A3" not in R:
        a3 = R["A3"] = {}
        S.call("jawa/set_current_map", mapId=fm)
        bodies = {}
        for name in ("RM_ScaldMargin", "RM_ScaldWaterOceanShallow"):
            for comp in _comps(cells, name):
                b = (S.call("jawa/fishing", action="read", x=comp[0][0], z=comp[0][1]).get("body") or {})
                key = (json.dumps(b.get("rootCell")), b.get("type"))
                if key not in bodies:
                    bodies[key] = dict(terrain=name, cell=comp[0], comp=comp, **{k: b.get(k) for k in
                                       ("type", "size", "hasFish", "commonFish", "uncommonFish", "population")})
        a3["bodies"] = [{k: v for k, v in b.items() if k != "comp"} for b in bodies.values()]
        boil = [b for b in bodies.values() if b["terrain"] != "RM_ScaldMargin"]
        a3["boil_bodies_read"] = len(boil)
        a3["boil_bodies_with_fish"] = sum(1 for b in boil if b["hasFish"])
        fishy = sorted([b for b in bodies.values() if b["terrain"] == "RM_ScaldMargin" and b["hasFish"]],
                       key=lambda b: -(b["size"] or 0))
        a3["margin_bodies"] = sum(1 for b in bodies.values() if b["terrain"] == "RM_ScaldMargin")
        a3["margin_bodies_with_fish"] = len(fishy)
        tr = S.call("jawa/fishing", action="read", x=bodies[next(iter(bodies))]["cell"][0], z=bodies[next(iter(bodies))]["cell"][1])
        a3["tile_max_fish"] = tr.get("tileMaxFishPopulation")
        if fishy:
            b = fishy[0]
            runs_, comp = [], set(b["comp"])
            for (x, z) in sorted(comp, key=lambda c: (c[1], c[0])):
                if (x - 1, z) not in comp:
                    L = 0
                    while (x + L, z) in comp:
                        L += 1
                    runs_.append((x, z, L))
            cz = S.call("jawa/map_zones", action="createZone", zoneType="fishing", rect="%d,%d,%d,1" % runs_[0])
            a3["create_zone"] = str(cz)[:300]
            label = ((cz.get("zone") or {}).get("label") if isinstance(cz.get("zone"), dict) else None) or cz.get("label")
            if not label:
                zl = [zz for zz in S.call("jawa/map_zones", action="listZones").get("zones") or [] if "fish" in str(zz).lower()]
                label = zl[-1].get("label") if zl else None
            a3["zone_label"] = label
            for r_ in runs_[1:]:
                S.call("jawa/map_zones", action="paintZone", zone=label, rect="%d,%d,%d,1" % r_, value=True)
            c0 = b["cell"]
            z = S.call("jawa/fishing", action="read", x=c0[0], z=c0[1])
            a3["zone"] = {k: (z.get("zone") or {}).get(k) for k in ("label", "cells", "fishableCells", "shouldFishNow", "whyNot")}
            a3["zone_cells"] = (z.get("zone") or {}).get("cells") or 0
            a3["zone_terrain"] = "RM_ScaldMargin"
            # a colonist on ground beside the body fishes it for real
            stand = next((c for c in sorted(cells) if cells[c] == "RM_SeaFloorGround" and min(_dist(c, q) for q in b["comp"]) < 2), None)
            pid = (S.call("jawa/spawn_pawn", kindDef="Colonist", x=stand[0], z=stand[1], faction="player").get("pawns") or [{}])[0].get("id")
            for n in ("Food", "Rest"):
                S.call("jawa/pawn_need", pawn=pid, action="need", need=n, level=1.0)
            a3["fisher"] = pid
            fr = S.call("jawa/fishing", action="read", x=c0[0], z=c0[1], pawn=pid)
            before = {f["def"]: f["count"] for f in fr.get("fishOnMap") or []}
            fc, ss = fr.get("fishCell") or {}, fr.get("standSpot") or {}
            a3["job"] = str(S.call("jawa/ordered_job", pawnId=pid, jobDef="Fish", targetAX=fc.get("x", -1),
                                   targetAZ=fc.get("z", -1), targetBX=ss.get("x", -1), targetBZ=ss.get("z", -1)))[:300]
            S.run(int(fr.get("jobTicks") or 7500) + 1500)
            after = S.call("jawa/fishing", action="read", x=c0[0], z=c0[1])
            aft = {f["def"]: f["count"] for f in after.get("fishOnMap") or []}
            a3["caught"] = sorted(k for k in aft if aft[k] > before.get(k, 0))
            a3["fish_before"], a3["fish_after"] = before, aft
        _save(out, d)
        print("A3", {k: v for k, v in a3.items() if k != "bodies"})

    # ---- A4 wreck salvage and the boil crossing ------------------------------------------------------------
    # Pawns path AROUND boil by themselves (MEASURED 2026-12-09: a Goto across a 14-cell boil run took a ~30-cell
    # detour on ground), so the price is only paid where boil must be crossed. SITE staging, declared: a 3-wide boil
    # ring (RM_ScaldWaterOceanShallow, the floor's own boil terrain) is painted round one generated wreck, and the
    # salvager starts outside it. The free detour is recorded beside it as the avoidance reading.
    if "A4" not in R:
        a4 = R["A4"] = {}
        S.call("jawa/set_current_map", mapId=fm)
        wrecks = _things(S, "RM_ScaldFloorWreckHull", fm)
        a4["wrecks_generated"] = len(wrecks)
        a4["wreck_generated"] = bool(wrecks)
        inner_w = [w for w in wrecks if 11 <= w["x"] <= 88 and 11 <= w["z"] <= 88]
        w = max(inner_w, key=lambda w: min(_dist((w["x"], w["z"]), v[:2]) for v in vents), default=None)
        if w:
            wx, wz = w["x"], w["z"]
            under = cells.get((wx, wz))
            S.call("jawa/set_terrain_batch", ops="RM_ScaldWaterOceanShallow:%d,%d,15,15" % (wx - 7, wz - 7))
            S.call("jawa/set_terrain_batch", ops="%s:%d,%d,5,5" % (under, wx - 2, wz - 2))
            S.call("jawa/map_commit", regions=True)
            cells = _terrain(S, fm)   # read back: the path below is judged on the painted terrain, not on a model of it
            a4["wreck"] = {"id": w["id"], "cell": (wx, wz), "terrain": under, "staging": "boil ring r3..7 painted"}
            pid = (S.call("jawa/spawn_pawn", kindDef="Colonist", x=wx - 10, z=wz, faction="player").get("pawns") or [{}])[0].get("id")
            for n in ("Food", "Rest"):
                S.call("jawa/pawn_need", pawn=pid, action="need", need=n, level=1.0)
            a4["salvager"] = pid
            def stock():
                out = {}
                for t in S.call("jawa/list_things", rect="%d,%d,11,11" % (wx - 5, wz - 5), limit=100).get("things") or []:
                    if t["def"] != w["def"] and not t["def"].startswith("Chunk"):
                        out[t["def"]] = out.get(t["def"], 0) + t.get("stackCount", 1)
                return out
            def burns():
                pg = (S.call("jawa/pawn_get", pawn=pid).get("pawns") or [{}])[0]
                return sum(1 for h in pg.get("hediffs") or [] if h.get("def") == "Burn"), pg.get("position") or {}
            before = stock()
            a4["burns_before"], _ = burns()
            S.call("jawa/designate_batch", action="add", designation="Deconstruct", rect="%d,%d,1,1" % (wx, wz))
            a4["job"] = str(S.call("jawa/ordered_job", pawnId=pid, jobDef="Deconstruct", targetAId=w["id"]))[:200]
            path, gone = [], False
            for _ in range(120):
                S.run(100)
                b_, p = burns()
                c = (p.get("x"), p.get("z"))
                path.append((c, cells.get(c), b_))
                gone = not any(t["id"] == w["id"] for t in _things(S, "RM_ScaldFloorWreckHull", fm))
                if gone:
                    break
            a4["path"] = path
            a4["wreck_gone"] = gone
            aft = stock()
            a4["yield"] = {k: aft[k] - before.get(k, 0) for k in aft if aft[k] > before.get(k, 0)}
            # back out and in across the ring until a Burn or CROSSINGS crossings; each crossing is one opportunity
            n = 1 if any(q[1] == "RM_ScaldWaterOceanShallow" for q in path) else 0
            ends = [(wx - 10, wz), (wx, wz - 1)]
            while burns()[0] - a4["burns_before"] == 0 and n < CROSSINGS:
                tgt = ends[n % 2]
                S.call("jawa/ordered_job", pawnId=pid, jobDef="Goto", targetAX=tgt[0], targetAZ=tgt[1])
                wet = False
                for _ in range(20):
                    S.run(50)
                    b_, p = burns()
                    c = (p.get("x"), p.get("z"))
                    wet = wet or cells.get(c) == "RM_ScaldWaterOceanShallow"
                    if c == tgt:
                        break
                n += 1 if wet else 0
                path.append(("crossing", n, wet, b_))
            a4["path"] = path
            a4["crossings"] = n
            a4["burns"] = burns()[0] - a4["burns_before"]
        _save(out, d)
        print("A4", {k: v for k, v in a4.items() if k != "path"})

    # ---- the long loop: A2 cycle, A5 sails, A1 surface weather -------------------------------------------
    # A1 is random by design (MTB 96 h per map). More surface RM_TheScald maps each roll their own condition, so the
    # wait shortens without forcing anything; every one is read, and one natural steam -> Clear -> steam decides.
    # x_of_y_mark: needed (one natural spell in the maps x days watched; the count of map-days is recorded).
    a1 = R.setdefault("A1", {"surface_weather": {}, "floor_weather": [], "burst_forced": False, "floor_lock_seen": False})
    a5 = R.setdefault("A5", {"gather": [], "phases": []})
    extra = d.setdefault("extra_surface", [])
    while len(extra) < EXTRA_SURFACE:
        extra.append(S.biome_map(SURFACE_TILE + 7 * (len(extra) + 1), "RM_TheScald", size=60, keeper=(30, 30)))
        _save(out, d)
    surfaces = [sm] + extra
    S.call("jawa/set_current_map", mapId=sm)
    a1["surface_biome"] = S.call("jawa/map_info").get("mapBiome")
    S.call("jawa/set_current_map", mapId=fm)
    a1["floor_biome"] = S.call("jawa/map_info").get("mapBiome")
    vpos = {int(v[2].replace("RM_ScaldVent", "")): v[:2] for v in vents}
    def sails():
        return {t["id"]: (t["x"], t["z"]) for t in _things(S, "RM_Noohm", fm)}
    warn = None
    end = S.ticks() + MAX_A1_DAYS * 60000 // (1 + EXTRA_SURFACE)
    while S.ticks() < end:
        now = S.ticks()
        lock = True
        for m in surfaces:
            w, conds = _weather(S, m)
            lock = lock and "RM_ScaldSteamLock" in conds
            seq = a1["surface_weather"].setdefault(str(m), [])
            if not seq or seq[-1][1] != w:
                seq.append((now, w))
        a1["lock_on_surface"] = lock
        a1["map_days_watched"] = round(sum((now - v[0][0]) / 60000.0 for v in a1["surface_weather"].values() if v), 2)
        fw, fconds = _weather(S, fm)
        a1["floor_lock_seen"] = a1["floor_lock_seen"] or ("RM_ScaldSteamLock" in fconds)
        if not a1["floor_weather"] or a1["floor_weather"][-1][1] != fw or len(a1["floor_weather"]) < 2:
            a1["floor_weather"].append((now, fw))
        # a keeper on the floor: the clock guard stops at colony loss, and unprotected colonists die of the heat
        hum = [p for p in S.call("jawa/list_pawns", limit=300).get("pawns", []) if p.get("def") == "Human"
               and p.get("faction") == "PlayerColony" and not p.get("dead")]
        if not hum:
            S.call("jawa/spawn_pawn", kindDef="Colonist", x=50, z=50, faction="player")
        fc = S.call("jawa/map_comp_read", comp="ScaldVentForecast", members="phase,phaseEnd,ventId").get("values") or {}
        ph = int(fc.get("phase", -1))
        if not a5["phases"] or a5["phases"][-1][1] != ph:
            a5["phases"].append((now, ph, fc.get("ventId")))
        if ph == 1 and not a5["gather"]:
            vid = int(fc.get("ventId"))
            dists = {k: _dist(p, vpos[vid]) for k, p in sails().items()}
            if warn is None:
                warn = {"vent": vid, "start": dists, "t": now}
            warn["last"], warn["t_last"] = dists, now
        if ph != 1 and warn is not None:
            a5["gather"] = [{"id": k, "before": round(b_, 1), "after": round(warn["last"][k], 1)}
                            for k, b_ in warn["start"].items() if k in warn["last"]]
            a5["warned_vent"] = vpos[warn["vent"]]
            a5["warning_read_span"] = (warn["t"], warn["t_last"])
            warn = None
            if "tether" not in a5:   # a fresh sail past radius 10 of every vent, in the quiet phase that follows
                far = min((c for c in cells if cells[c] in ("RM_ScaldMargin", "RM_SeaFloorGround")
                           and 8 < c[0] < 92 and 8 < c[1] < 92 and min(_dist(c, p) for p in vpos.values()) >= 14),
                          key=lambda c: min(_dist(c, p) for p in vpos.values()))
                pr = S.call("jawa/spawn_pawn", kindDef="RM_Noohm", x=far[0], z=far[1], faction="none")
                sid = (pr.get("pawns") or [{}])[0].get("id")
                a5["tether"] = {"id": sid, "cell": far, "start": round(min(_dist(far, p) for p in vpos.values()), 1),
                                "t": S.ticks()}
        tt = a5.get("tether")
        if tt and "end" not in tt:
            p = sails().get(tt["id"])
            dd = round(min(_dist(p, q) for q in vpos.values()), 1) if p else None
            tt.setdefault("track", []).append((S.ticks() - tt["t"], dd))
            if dd is None or dd <= 10 or S.ticks() - tt["t"] >= TETHER_WAIT:
                tt["end"] = dd
        a2 = R["A2"]
        if "water_near_on_vent" not in a2 and S.ticks() - a2["t_start"] >= 61000:
            wt = _things(S, "RM_DistilledWater", fm)
            def near(c):
                return sum(t.get("stackCount", 1) for t in wt if _dist((t["x"], t["z"]), c) <= 4)
            a2["water_near_on_vent"] = near(tuple(a2["on_vent_cell"]))
            a2["water_near_off_vent"] = near(tuple(a2["off_vent_cell"]))
            a2["ticks_run"] = S.ticks() - a2["t_start"]
        _save(out, d)
        done1 = judge("A1", a1)[0] == "PASS"
        done = done1 and "water_near_on_vent" in a2 and "end" in (a5.get("tether") or {})
        if done:
            break
        S.run(300 if warn is not None or ph == 1 or (tt and "end" not in tt) else 2500)
    d["ticks_end"] = S.ticks()
    _save(out, d)
    for c in ("A1", "A2", "A3", "A4", "A5"):
        print(c, *judge(c, R.get(c)))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd == "check":
        sys.exit(check(sys.argv[2]))
    elif cmd == "record":
        record(sys.argv[2], sys.argv[3:])
    elif cmd == "setup":
        setup(sys.argv[2])
    elif cmd == "run":
        run(sys.argv[2])
    else:
        print(__doc__)
        sys.exit(2)
