#!/usr/bin/env python
"""Live proof of BIOME_ARRIVAL_LETTERS_ALL_1 criterion A2: a real gravship landing on a map of a biome that carries an
arrival letter raises that letter once; a second landing in the same biome raises none.

    python3 src/RimMandrake/EnvironmentalHazards/prove_arrival_letter.py --offline
    python3 src/RimMandrake/rimflow/game_lock.py run ArchSmall --for "A2 arrival letter" -- \
        python.exe "$(wslpath -w src/RimMandrake/EnvironmentalHazards/prove_arrival_letter.py)" --clause A2 < /dev/null

Exit 0 = PASS, 1 = FAIL, 2 = UNMEASURED (no game or bridge, or the ship could not be made to fly).

Scene contract (kind A, deterministic; SCRATCH QUICKTEST ONLY, each launch destroys the map it leaves):
  claim        the first gravship landing on a BIOME map raises the letter labelled LABEL once; the next landing on a
               BIOME map raises none (RM_GameComponent_BiomeArrivalLetters via RM_Patch_GravshipArrivalLetter).
  entry point  a real flight: jawa/gravship_launch dryRun=false, then jawa/gravship_land; the landing map is generated,
               so vanilla GenStep_GravshipMarker runs and the mod's own postfix decides.
  staging      prove_gravship.py's minimal ship on a fresh quicktest; each target is a launchable neighbour tile whose
               biome is set to BIOME (jawa/world_tile_set), because our biomes hold 0 tiles until the planet is painted.
  flights      F1 with biomeArrivalLettersEnabled=false (the planted fault: the letter must be absent, and the check
               "raised once" must read red on it); F2 and F3 with the setting on (the real build).
  success      F1 raises 0 LABEL letters, F2 raises exactly 1, F3 raises 0.
  forbidden    an exception logged by the mod (`biome-arrival-letter` in a warning or error), or a LABEL letter on F3.
  end          the setting put back to what it was.
F2 after F1 also shows the off setting marks nothing seen (the component returns before it records the biome).
--offline: judge() passes a good record and fails each broken one; the postfix and component still have the shape the
scene drives.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BIOME, LABEL = "RM_WeepingStones", "The Weeping Stones"
SETTINGS = "RimMandrake.EnvironmentalHazards.RM_EnvironmentalHazardsSettings"
FIELD = "biomeArrivalLettersEnabled"
FLIGHTS = (("F1", False), ("F2", True), ("F3", True))
WANT = {"F1": 0, "F2": 1, "F3": 0}


def judge(rec):
    """(ok, why) of a run record {flights: {F1: {landed, biome, letters}, ...}, modErrors: [...]}."""
    fl = rec.get("flights") or {}
    if rec.get("modErrors"):
        return False, "the mod logged: %s" % rec["modErrors"][:3]
    for name, _on in FLIGHTS:
        f = fl.get(name) or {}
        if not f.get("landed"):
            return False, "%s did not land: %s" % (name, f.get("why"))
        if f.get("biome") != BIOME:
            return False, "%s landed on %s, not %s" % (name, f.get("biome"), BIOME)
    got = {n: fl[n].get("letters") for n, _ in FLIGHTS}
    why = "letters %s raised per flight (want %s)" % (got, WANT)
    for n, want in WANT.items():
        if got[n] != want:
            return False, "%s raised %s, want %s; %s" % (n, got[n], want, why)
    return True, why


def offline():
    fails = []
    src = os.path.join(HERE, "Source")
    comp = open(os.path.join(src, "RM_GameComponent_BiomeArrivalLetters.cs"), encoding="utf-8").read()
    patch = open(os.path.join(src, "RM_Patch_GravshipArrivalLetter.cs"), encoding="utf-8").read()
    if "typeof(GenStep_GravshipMarker), nameof(GenStep_GravshipMarker.Generate)" not in patch:
        fails.append("the postfix no longer targets GenStep_GravshipMarker.Generate")
    if "Notify_GravshipLanded(map)" not in patch:
        fails.append("the postfix no longer calls Notify_GravshipLanded")
    if "firedBiomeDefNames.Add(map.Biome.defName)" not in comp:
        fails.append("the component no longer keys its once-per-save memory on the biome defName")
    if comp.find("biomeArrivalLettersEnabled") > comp.find("firedBiomeDefNames.Add"):
        fails.append("the setting is read after the biome is marked seen (F1 would spend F2's letter)")
    xml = os.path.join(REPO, "src", "RimMandrake", "WeepingStones", "Defs", "BiomeDefs", "RM_WeepingStones_Biome.xml")
    if "<letterLabel>%s</letterLabel>" % LABEL not in open(xml, encoding="utf-8").read():
        fails.append("%s no longer carries the letter label %r" % (BIOME, LABEL))
    good = {"flights": {n: {"landed": True, "biome": BIOME, "letters": WANT[n]} for n, _ in FLIGHTS}, "modErrors": []}
    if not judge(good)[0]:
        fails.append("judge fails a good record")
    for n, bad_count in (("F1", 1), ("F2", 0), ("F2", 2), ("F3", 1)):
        bad = json.loads(json.dumps(good))
        bad["flights"][n]["letters"] = bad_count
        if judge(bad)[0]:
            fails.append("judge passes %s with %d letters" % (n, bad_count))
    for k, v in (("landed", False), ("biome", "TemperateForest")):
        bad = json.loads(json.dumps(good))
        bad["flights"]["F2"][k] = v
        if judge(bad)[0]:
            fails.append("judge passes F2 with %s=%s" % (k, v))
    if judge(dict(good, modErrors=["[RM EnvironmentalHazards] biome-arrival-letter: boom"]))[0]:
        fails.append("judge passes a run where the mod logged an exception")
    rows = [{"label": LABEL, "arrivalTick": 9}, {"label": {"RawText": LABEL, "Length": 18}, "arrivalTick": 9}, {"label": "Raid", "arrivalTick": 9},
            {"label": LABEL, "arrivalTick": 2}]
    if letters_since(lambda _tool: {"letters": rows}, 5) != 2:
        fails.append("a letter's label is not read in both of its forms, plain and tagged")
    for f in fails:
        print("FAIL " + f)
    print("RESULT %s" % ("PASS" if not fails else "FAIL"))
    return 1 if fails else 0


# ---------------------------------------------------------------------------------------------------------------- live
def _bridge():
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "bridgetools"))
    import rimbridge_client as rb  # noqa: E402
    host, port, token = rb.resolve_endpoint()
    s = rb.RimBridge(host=host, port=port, token=token, timeout=600.0)
    s.connect()

    def call(t, **p):
        r = s.call(t, p) or {}
        if isinstance(r, dict) and r.get("content"):
            try:
                r = json.loads(r["content"][0]["text"])
            except Exception:
                pass
        return r
    return call


class Unmeasured(Exception):
    pass


def need(cond, msg):
    print(("ok: " if cond else "STAGING FAILED: ") + msg, flush=True)
    if not cond:
        raise Unmeasured(msg)


def fresh_quicktest(call):
    from await_lifecycle import await_lifecycle  # noqa: E402
    if call("rimworld/get_game_info").get("status") == "game_loaded":
        call("rimworld/go_to_main_menu")
        time.sleep(5)
    call("rimworld/start_debug_game_ready", timeoutMs=280000, readiness="mapData", pauseIfNeeded=True)
    lc = await_lifecycle(call, "map_ready", 120)
    need(lc.ok, "a fresh quicktest map (%s)" % getattr(lc, "reason", ""))


def roof_free(call, X, Z):
    rect = f"{X-1},{Z-8},22,29"
    roofs = call("jawa/get_roof_batch", rects=rect)
    if not roofs.get("success") or any(r != "None" for r in roofs.get("roofs", [])):
        return False
    terr = call("jawa/get_terrain_batch", rects=rect)
    return bool(terr.get("success")) and not any(w in t.lower() for t in terr.get("terrains", [])
                                                for w in ("water", "marsh", "lava", "mud", "bridge"))


def cells_of(call, defname, x0, z0, r=3):
    out = []
    for cx in range(x0 - r, x0 + r + 1):
        for cz in range(z0 - r, z0 + r + 1):
            things = (call("rimworld/get_cell_info", x=cx, z=cz).get("cell") or {}).get("things", [])
            if any(t.get("defName") == defname for t in things):
                out.append((cx, cz))
    return out


def build_ship(call):
    """prove_gravship.py's ship (its recipe knows each engine gate). Returns the pad's corner (X, Z)."""
    sites = [(X, Z) for Z in range(40, 211, 24) for X in range(30, 211, 24) if roof_free(call, X, Z)]
    need(bool(sites), "a roof-free, dry 20x20 site")
    deck = lambda: [bool(c.get("isSubstructure")) for c in call("jawa/get_terrain_layers", rect=f"{X},{Z},20,20", limit=400).get("cells", [])]
    for X, Z in sites:
        if any(deck()):          # another ship stands here
            continue
        call("jawa/destroy_batch", rects=f"{X-1},{Z-8},22,29", categories="Plant,Item,Filth,Building")
        call("jawa/set_substructure_batch", action="set", rect=f"{X},{Z},20,20", doLeavings=False)
        if sum(deck()) < 400:    # soil where the ground refused; a floor laid on the ground refuses still, and the next site is tried
            tl = call("jawa/get_terrain_layers", rect=f"{X},{Z},20,20", limit=400)
            call("jawa/set_terrain_batch", ops=";".join(f"Soil:{c['x']},{c['z']},1,1" for c in tl.get("cells", []) if not c.get("isSubstructure")))
            call("jawa/set_substructure_batch", action="set", rect=f"{X},{Z},20,20", doLeavings=False)
        if sum(deck()) == 400:
            break
        call("jawa/set_substructure_batch", action="remove", rect=f"{X},{Z},20,20", doLeavings=False)
    else:
        need(False, "substructure covers the pad on one of %d sites" % len(sites))
    for op in (f"GravEngine:{X+10},{Z+10}", f"PilotConsole:{X+5},{Z+10}", f"ChemfuelTank:{X+14},{Z+10}",
               f"SmallThruster:{X+10},{Z+1},0"):
        r = call("jawa/build_batch", ops=op, faction="PlayerColony")
        need(r.get("success") and not r.get("failed"), "built " + op.split(":")[0])
    call("jawa/map_commit", full=True)
    from gravship_fuel import PIPE_DEF, fuel_mode, pipe_run  # noqa: E402
    mode = fuel_mode(call("jawa/get_def", defName=PIPE_DEF, defType="ThingDef"))
    need(mode is not None, "the fuel model of this mod list is known")
    if mode == "pipe":
        tank = set(cells_of(call, "ChemfuelTank", X + 14, Z + 10))
        thr = set(cells_of(call, "SmallThruster", X + 10, Z + 1))
        ops = ";".join(f"{PIPE_DEF}:{cx},{cz}" for cx, cz in pipe_run(X, Z, X + 10, tank, thr))
        r = call("jawa/build_batch", ops=ops, faction="PlayerColony")
        need(r.get("success") and not r.get("failed"), "astrofuel pipe run built")
        call("jawa/map_commit", full=True)
    return X, Z


def thing_cells(call, defname):
    rows = call("jawa/list_things", defName=defname, limit=20).get("things") or []
    return [(t["x"], t["z"]) for t in rows if "x" in t and "z" in t]


def ready_to_fly(call):
    """On the map the ship stands on: clear the thruster exhaust, fill the tank, wait out the cooldown, every colonist
    aboard, and the thruster with no failing gate."""
    from gravship_fuel import is_fill_label  # noqa: E402
    thr = thing_cells(call, "SmallThruster")
    need(bool(thr), "the thruster is on this map")
    for tx, tz in thr:   # rot 0 thruster: the 1x5 exhaust zone is south of it (prove_gravship.py, measured)
        occ = [z for z in range(tz - 2, tz + 3) if any(t.get("defName") == "SmallThruster" for t in (
            call("rimworld/get_cell_info", x=tx, z=z).get("cell") or {}).get("things", []))]
        zone = f"{tx},{min(occ or [tz])-5},1,5"
        call("jawa/set_substructure_batch", action="remove", rect=zone, doLeavings=False)
        call("jawa/destroy_batch", rects=zone, categories="All")
    call("jawa/map_commit", full=True)
    tank = thing_cells(call, "ChemfuelTank")
    need(bool(tank), "the tank is on this map")
    rows = call("jawa/list_things", defName="ChemfuelTank", limit=20).get("things") or []
    filled = bool(rows) and bool(call("jawa/thing_refuel", thingId=str(rows[0]["id"]), amount=9999).get("hasFuel"))
    if not filled:   # a tank of the gravship mod has no fuel comp of the game: its own dev button fills it, on a game with a window
        call("rimworld/set_god_mode", enabled=True)
        call("rimworld/click_cell", x=tank[0][0], z=tank[0][1])
        for g in call("rimworld/list_selected_gizmos").get("gizmos", []):
            if is_fill_label(g.get("label")):
                filled = bool(call("rimworld/execute_gizmo", gizmoId=g.get("gizmoId") or g.get("id")).get("success"))
                break
        call("rimworld/set_god_mode", enabled=False)
        call("rimworld/clear_selection")
    need(filled, "tank filled")
    for _ in range(40):
        st = call("jawa/gravship_status")
        left = ((st.get("engines") or [{}])[0]).get("cooldownTicksLeft", 0) or 0
        if left <= 0:
            break
        call("rimworld/step_game_ticks", ticks=min(left + 60, 15000))
    eng = thing_cells(call, "GravEngine")
    need(bool(eng), "the engine is on this map")
    ex, ez = eng[0]
    call("jawa/order_pawn", pawnId="colonists", x=ex - 2, z=ez - 2, waitTicks=5000, timeoutSeconds=180, unpause=True)
    call("rimworld/step_game_ticks", ticks=600)
    for _ in range(6):
        ins = call("jawa/inspect_string", defName="SmallThruster")
        lines = [ln for th in (ins.get("things") or ins.get("results") or []) for ln in (th.get("inspect") or [])]
        bad = [ln for ln in lines if any(k in ln for k in ("Not functional", "Not connected", "Blocked", "must be outside"))]
        if lines and not bad:
            return
        call("rimworld/step_game_ticks", ticks=300)
    need(False, "thruster reports no failing gate")


def near_tiles(call, origin):
    """Tiles to ask about, the nearest first: the two rings of neighbours; for a game on another machine, whose file is not read here, any tiles."""
    csv_path = os.path.join(os.environ.get("TEMP", r"C:\Windows\Temp"), "arrival_letter_neighbors.csv")
    call("jawa/world_neighbors", path=csv_path)
    nbr = {}
    try:
        with open(csv_path) as fh:
            for line in fh:
                parts = line.strip().split(",")
                if parts and parts[0].isdigit():
                    nbr[int(parts[0])] = [int(p) for p in parts[1:] if p.strip().lstrip("-").isdigit()]
    except FileNotFoundError:
        import random
        taken = {o.get("tile") for o in call("jawa/world_objects_get", limit=100000).get("objects") or []}
        n = call("jawa/world_info_get")["tilesCount"]
        return [t for t in random.Random(origin).sample(range(n), min(n, 6000)) if t not in taken]
    ring = list(nbr.get(origin, []))
    return ring + [t2 for t in ring for t2 in nbr.get(t, [])]


def pick_target(call, used):
    """A launchable tile on dry ground, not used before, set to BIOME. Returns the tile id."""
    origin = call("jawa/gravship_status")["engines"][0]["tile"]
    for t in dict.fromkeys(near_tiles(call, origin)):
        if t == origin or t < 0 or t in used:
            continue
        chk = call("jawa/gravship_launch_check", targetTile=t)
        if not chk.get("wouldLaunch") or (chk.get("targetElevation") or 1) <= 0:
            continue
        call("jawa/world_tile_set", tiles=str(t), biome=BIOME)
        call("jawa/world_commit")
        chk = call("jawa/gravship_launch_check", targetTile=t)
        if chk.get("wouldLaunch") and chk.get("targetBiome") == BIOME:
            return t
    need(False, "a launchable tile that takes biome %s" % BIOME)


def labelled(row):
    """A letter's label as text: the bridge gives a tagged string as {RawText, Length, StrippedLength} on the game's 1.7."""
    label = row.get("label")
    return str(label.get("RawText")) if isinstance(label, dict) else str(label)


def letters_since(call, tick):
    rows = call("jawa/letter_list").get("letters") or []
    return sum(1 for r in rows if labelled(r) == LABEL and (r.get("arrivalTick") or 0) >= tick)


def wait_for_arrival(call, seconds=300):
    """Run the flight until the ship waits over the new map -> True, or False at the end of the time. A step that is under way when the old
    map goes away is aborted and leaves the game paused, and with no map every later step is refused: the clock must run by itself then."""
    end = time.time() + seconds
    while time.time() < end:
        step = call("rimworld/step_game_ticks", ticks=250) or {}
        if call("jawa/gravship_status").get("landingConfirmationPending"):
            return True
        if not step.get("success"):
            call("rimworld/set_time_speed", speed="Normal")
        time.sleep(1)
    return False


def fly(call, target):
    t0 = call("rimworld/get_game_info").get("ticksGame") or 0
    go = call("jawa/gravship_launch", targetTile=target, dryRun=False)
    need(go.get("launched") is True, "launched to tile %s" % target)
    wait_for_arrival(call)
    land = call("jawa/gravship_land")
    if not land.get("success"):
        return {"landed": False, "why": land.get("error") or land}
    time.sleep(3)
    call("rimworld/step_game_ticks", ticks=250)
    st = call("jawa/gravship_status")
    tile = ((st.get("engines") or [{}])[0]).get("tile")
    info = call("jawa/map_info") or {}
    return {"landed": tile == target, "why": "engine tile %s, target %s" % (tile, target), "tile": tile,
            "biome": info.get("mapBiome"), "letters": letters_since(call, t0), "t0": t0}


def mod_errors(call):
    r = call("jawa/drain_log", limit=200, errorsOnly=True, contains="biome-arrival-letter") or {}
    return [str(m.get("text"))[:300] for m in r.get("messages") or []]


def scene():
    call = _bridge()
    fresh_quicktest(call)
    get = lambda: str((call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field=FIELD) or {}).get("value"))
    was = get()
    need(was in ("True", "False", "true", "false"), "setting %s reads (%s)" % (FIELD, was))
    patched = call("jawa/harmony_patches", typeName="GenStep_GravshipMarker", methodName="Generate")
    rec = {"started": time.time(), "settingWas": was, "patches": str(patched)[:600], "flights": {}}
    build_ship(call)
    used = set()
    try:
        for name, on in FLIGHTS:
            call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=FIELD, value=str(on).lower())
            need(get().lower() == str(on).lower(), "%s: setting %s=%s" % (name, FIELD, on))
            ready_to_fly(call)
            target = pick_target(call, used)
            used.add(target)
            rec["flights"][name] = dict(fly(call, target), settingOn=on)
            print("%s: %r" % (name, rec["flights"][name]), flush=True)
            need(rec["flights"][name]["landed"], "%s landed" % name)
    finally:
        call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=FIELD, value=was.lower())
    rec["modErrors"] = mod_errors(call)
    return rec


def live(clause):
    try:
        rec = scene()
    except Unmeasured as ex:
        print("UNMEASURED: the scene could not stage: %s" % ex)
        return 2
    except Exception as ex:   # no bridge, no game
        print("UNMEASURED: %r" % (ex,))
        return 2
    print("record: %s" % json.dumps(rec))
    ok, why = judge(rec)
    plant = judge({"flights": dict(rec["flights"], F2=rec["flights"]["F1"]), "modErrors": []})
    print("planted fault (F1, setting off, read as the first landing): %s %s" % ("PASS" if plant[0] else "FAIL", plant[1]))
    print("%s %s: %s" % ("PASS" if ok else "FAIL", clause, why))
    return 0 if ok else 1


def main(argv):
    if "--offline" in argv:
        return offline()
    if "--clause" in argv and argv[argv.index("--clause") + 1:argv.index("--clause") + 2] == ["A2"]:
        return live("A2")
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
