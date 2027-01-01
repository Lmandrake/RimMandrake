#!/usr/bin/env python3
"""Live proof of the landing rule: one real flight to a Greentide jungle map, then every case of the rule asked of the player's own move
tool, then one real touchdown on plants, machines and boulders with a strip of the hull over deep water.

    python3 src/RimMandrake/GravshipLanding/prove_landing_crush.py --offline
    python3 src/RimMandrake/rimflow/game_lock.py run <Game> --for "landing rule" -- \\
        python.exe "$(wslpath -w src/RimMandrake/GravshipLanding/prove_landing_crush.py)" --live < /dev/null

--cutscene comes down by the player's own confirm, with its picture, instead of the bridge's direct placement.

Needs a list with this mod and Baroque Biomes (tier mods__mandrake_rm_biomes__mandrake_rm_gravshiplanding), game at the main menu.
SCRATCH QUICKTEST ONLY: the launch destroys the map it leaves. Exit 0 = every row passed, 1 = a row failed or the mod logged an error, 2 = the scene could not stage or a row was not read.
The ship, the flight and the staging helpers are prove_arrival_letter.py's (src/RimMandrake/EnvironmentalHazards).
"""
import collections
import contextlib
import io
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "EnvironmentalHazards"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
SETTINGS = "RimMandrake.GravshipLanding.GravshipLandingSettings"
PROOF = "RimMandrake.GravshipLanding.GravshipLandingProof"
GUIDE = "RimMandrake.GravshipLanding.RM_LandingGuide"
BIOME = "RM_Greentide"
BIG_TREE = "RM_Greatbole"                # drawn 14 cells and more
MIDDLE_TREE = "RM_Veluthar"              # drawn 8.6 to 11.5 cells: crushed
OLD_MAP_QUESTION = ("Verse.Dialog_MessageBox", "Dialog_MessageBox")
WANT = (
    ("arrival_place_accepted", "the ship waits over a place of the jungle as it grew, and may land there"),
    ("no_clearing", "the ground under the waiting ship is jungle, not a clearing in the shape of the ship"),
    ("green_is_a_promise", "every sampled place of the green ground lets the ship down by the base game's own gate, and every other sampled place refuses"),
    ("crush_accepted", "machines, walls, chunks, two trees and a boulder under the hull: the ship may land"),
    ("own_battery_named", "the player's own battery is named before the confirm"),
    ("big_tree_refused", "a tree drawn 12 cells or more refuses, and the message names it"),
    ("mountain_refused", "a rock mass of 8 by 8 cells refuses, and the message names it"),
    ("lava_refused", "shallow lava refuses, and the message names it"),
    ("bole_refused", "the core of a great bole refuses, and the message names it"),
    ("natural_boles_refused", "every great bole that grew on the map refuses"),
    ("half_water_refused", "half the hull over deep water refuses"),
    ("small_overhang_accepted", "a twentieth of the hull over deep water: the ship may land"),
    ("refused_confirm_keeps_ship", "a confirm on refused ground is turned down and the ship still waits"),
    ("person_accepted", "a person under the hull does not refuse: the landing moves them aside"),
    ("landed", "the ship came down there"),
    ("all_crushed", "nothing that stood under the hull is left"),
    ("hull_whole", "every hull cell has its foundation, the cells over water too"),
    ("people_moved_aside", "the colonist and the dog under the hull live, outside it"),
    ("tree_beside_stands", "the great tree beside the hull still stands"),
    ("nothing_falls_after", "600 ticks later the ship has lost nothing"),
    ("thruster_open", "a wall in the exhaust does not block the thruster, and does with the setting off"),
)


def judge(rows):
    """(failed names, names with no reading) of {name: (ok, detail)}."""
    return [n for n, _ in WANT if n in rows and not rows[n][0]], [n for n, _ in WANT if n not in rows]


def offline():
    good = {n: (True, "") for n, _ in WANT}
    bad = [n for n, _ in WANT if judge(dict(good, **{n: (False, "")}))[0] != [n]]
    lost = [n for n, _ in WANT if judge({k: v for k, v in good.items() if k != n})[1] != [n]]
    # the exit code of a whole run: 0 only when every row was read and passed
    global live
    real, codes = live, []
    try:
        for rows, errors, argv_want in ((good, [], 0), ({k: v for k, v in good.items() if k != WANT[0][0]}, [], 2),
                                        (dict(good, landed=(False, "")), [], 1), (good, ["an error of the mod"], 1),
                                        ({"landed": (False, "")}, [], 1)):
            live = lambda cutscene=False: (rows, errors)
            with contextlib.redirect_stdout(io.StringIO()):
                got = main(["--live"])
            if got != argv_want:
                codes.append("exit %d, want %d (%d rows read, errors %s)" % (got, argv_want, len(rows), errors))
    finally:
        live = real
    ok = judge(good) == ([], []) and not bad and not lost and not codes
    print("RESULT %s" % ("PASS" if ok else "FAIL: %s %s %s" % (bad, lost, codes)))
    return 0 if ok else 1


def live(cutscene=False):
    import prove_arrival_letter as PA
    PA.BIOME = BIOME
    rows = {}

    def row(name, ok, detail):
        rows[name] = (bool(ok), detail)
        print("%s %s: %s | %s" % ("PASS" if ok else "FAIL", name, dict(WANT)[name], detail), flush=True)

    call = PA._bridge()
    need = PA.need

    def setting(field, value):
        need((call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=field, value=str(value)) or {}).get("success"), "%s=%s" % (field, value))
        time.sleep(0.6)     # RM_LandingJudge keeps an answer for half a second

    def held_at(field, value, read):
        """read() with one setting changed; the value that stood before is written back on every way out."""
        was = (call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field=field) or {}).get("value")
        need(was is not None, "setting %s reads" % field)
        try:
            setting(field, value)
            return read()
        finally:
            setting(field, was)

    PA.fresh_quicktest(call)
    call("jawa/quiet_site", action="calm", clear=True, minutes=60)
    PA.build_ship(call)
    PA.ready_to_fly(call)
    target = PA.pick_target(call, set())
    # a jungle only grows on a warm tile: a cold one gives a bare map and a wrong count of places
    call("jawa/world_tile_set", tiles=str(target), biome=BIOME, temperature=26, rainfall=2200, hilliness="SmallHills")
    call("jawa/world_commit")
    need(call("jawa/gravship_launch", targetTile=target, dryRun=False).get("launched") is True, "launched to tile %s" % target)
    need(PA.wait_for_arrival(call), "the ship waits over the new map")
    gravship_expanded = "GetBlockingThingsInCell" in str(call("jawa/harmony_patches", typeName="VanillaGravshipExpanded.GravshipMapGenUtility", methodName="GetBlockingThingsInCell").get("methods") or "")
    if gravship_expanded:       # its question about the map that was left stands over everything
        for w in OLD_MAP_QUESTION:
            call("rimworld/close_window", windowType=w)
    info = call("jawa/map_info")
    need(info.get("mapBiome") == BIOME, "the new map is %s" % info.get("mapBiome"))
    size = info["sizeX"]
    call("jawa/quiet_site", action="calm", clear=True, minutes=60)

    def ask(x, z, changed=False):
        if changed:
            time.sleep(0.6)     # the ground was just changed: RM_LandingJudge keeps an answer for half a second
        v = (call("jawa/gravship_landing_check", x=x, z=z, maxCells=3) or {}).get("verdict") or {}
        need("accepted" in v, "the move tool answered at %d,%d (%s)" % (x, z, str(v)[:120])) if "accepted" not in v else None
        return v

    # The jungle as it grew: the same 100 places with the rule and with the base game's rule.
    grid = [(x, z) for x in range(30, size - 29, (size - 60) // 9) for z in range(30, size - 29, (size - 60) // 9)]
    on = {p: ask(*p) for p in grid}
    off = held_at("crushOnLanding", "False", lambda: {p: ask(*p) for p in grid})
    count = lambda d: sum(1 for v in d.values() if v["accepted"])
    wider = {6: held_at("trunkRefusalSize", 6, lambda: count({p: ask(*p) for p in grid}))}
    why = collections.Counter(r for v in on.values() if not v["accepted"] for r in str(v.get("reason")).split("\n"))
    print("places of the jungle that let the ship down, of %d: rule %d; base game %d; trunk limit lowered %s; refusals %s" % (len(grid), count(on), count(off), wider, why.most_common(8)), flush=True)
    mark = PA.thing_cells(call, "GravshipLandingMarker")
    need(bool(mark), "the ship's marker stands on the map")
    px, pz = mark[0]
    first = ask(px, pz)
    row("arrival_place_accepted", first["accepted"], "engine at %d,%d: %s" % (px, pz, first.get("reason") or "accepted"))

    end = time.time() + 60          # the guide reads the map a slice a frame
    while time.time() < end and not str((call("jawa/static_call", type=GUIDE, method="Sample", args="40") or {}).get("result")).startswith("turn"):
        time.sleep(0.5)
    said = str((call("jawa/static_call", type=GUIDE, method="Sample", args="40") or {}).get("result"))
    need(said.startswith("turn"), "the guide answers (%s)" % said[:120])
    yes, no = ([tuple(map(int, p.split(","))) for p in part.split(";") if p] for part in said.split("|")[1:3])
    wrong = [p for p in yes if not ask(*p)["accepted"]] + [p for p in no if ask(*p)["accepted"]]
    row("green_is_a_promise", len(yes) >= 5 and len(no) >= 5 and not wrong, "%d green places and %d others asked, %d answered otherwise %s; %s" % (len(yes), len(no), len(wrong), wrong[:4], said.split("|")[0]))

    cores = PA.thing_cells(call, "RM_GreatboleCore")
    seen = [((x, z), ask(x, z)) for x, z in cores if 20 < x < size - 20 and 20 < z < size - 20]
    if seen:
        row("natural_boles_refused", all(not v["accepted"] for _, v in seen), "%d boles; %s" % (len(seen), [v.get("reason") for _, v in seen][:2]))

    # The place: the clearing where the ship waits.
    def box(v):
        return v["minX"], v["minZ"], v["maxX"] - v["minX"] + 1, v["maxZ"] - v["minZ"] + 1
    rect = lambda b: "%d,%d,%d,%d" % b
    things = lambda b: [t for t in call("jawa/list_things", rect=rect(b), limit=3000).get("things") or [] if t["def"] != "GravshipLandingMarker"]
    B = X, Z, W, H = box(first)
    grew = [t for t in things(B) if str(t["def"]).startswith("RM_")]
    beside = [t for t in things((max(0, X - W // 2), Z, W // 2, H)) if str(t["def"]).startswith("RM_")]
    row("no_clearing", len(grew) >= len(beside) / 2.0 and len(grew) > 50, "%d things of the jungle in the ship's box %s, %d in the half box beside it" % (len(grew), B, len(beside)))
    soil = lambda r: call("jawa/set_terrain_batch", ops="Soil:" + r)
    clear = lambda r: call("jawa/destroy_batch", rects=r, categories="All")

    # Ordinary things, below the marker: a clear of the marker's own cell would destroy the marker, and the landing with it.
    # Every staged thing stands within nine cells of the engine: another mod's ship can be a disc, not the whole box.
    work = "%d,%d,12,6" % (px - 6, pz - 7)
    clear(work), soil(work)
    walls = "Wall:%d,%d;Wall:%d,%d" % (px - 3, pz - 7, px - 2, pz - 7)
    call("jawa/build_batch", ops=walls, stuff="Steel")
    call("jawa/build_batch", ops="Turret_MiniTurret:%d,%d" % (px + 1, pz - 4), stuff="Steel", faction="hostile")
    call("jawa/spawn_batch", ops="ShipChunk:%d,%d;ChunkGranite:%d,%d" % (px + 1, pz - 7, px + 4, pz - 7))
    call("jawa/spawn_batch", ops=";".join("Granite:%d,%d" % (px - 5 + i % 3, pz - 4 + i // 3) for i in range(9)))
    print("oak: %s" % str(call("jawa/set_plants", ops="Plant_TreeOak:%d,%d,1,1" % (px - 1, pz - 4), growth=1.0, clearFirst=False))[:200], flush=True)
    call("jawa/set_plants", ops="%s:%d,%d,1,1" % (MIDDLE_TREE, px + 5, pz - 3), growth=1.0, clearFirst=False)
    call("jawa/build_batch", ops="Battery:%d,%d" % (px + 3, pz - 4), faction="player")
    there = collections.Counter(t["def"] for t in things(B))
    staged = {k: there.get(k, 0) for k in ("Wall", "Turret_MiniTurret", "ShipChunk", "ChunkGranite", "Plant_TreeOak", MIDDLE_TREE, "Granite", "Battery")}
    need(all(staged.values()) and staged["Granite"] >= 9, "staged %s" % staged)
    v = ask(px, pz, True)
    base = held_at("crushOnLanding", "False", lambda: ask(px, pz))
    row("crush_accepted", v["accepted"] and (gravship_expanded or not base["accepted"]), "%s and %d kinds in all; the base game's rule: %s" % (staged, len(there), base.get("reason")))

    # What refuses: staged one at a time on one spot, then taken away.
    sx, sz = px + 4, pz + 4
    spot = "%d,%d,8,8" % (sx - 2, sz - 2)

    def refuses(name, stage, word):
        clear(spot), soil(spot)
        said = stage()
        got = ask(px, pz, True)
        row(name, not got["accepted"] and word.lower() in str(got.get("reason")).lower(), str(got.get("reason") or "accepted; staged: %s; on the spot: %s" % (str(said)[:300], sorted({t["def"] for t in things((sx - 2, sz - 2, 8, 8))}))))
        return got
    refuses("mountain_refused", lambda: call("jawa/spawn_batch", ops=";".join("Granite:%d,%d" % (sx - 2 + i % 8, sz - 2 + i // 8) for i in range(64))), "granite")
    refuses("lava_refused", lambda: call("jawa/set_terrain_batch", ops="LavaShallow:%d,%d,1,1" % (sx, sz)), "lava")
    call("jawa/set_terrain_batch", ops="Soil:" + spot, clearOverlays=True)
    refuses("bole_refused", lambda: call("jawa/spawn_batch", ops="RM_GreatboleCore:%d,%d" % (sx, sz)), "greatbole core")
    refuses("big_tree_refused", lambda: call("jawa/spawn_batch", ops="%s:%d,%d" % (BIG_TREE, sx, sz)), "trunk")     # spawned: a neighbour's trunk can hold the ground against planting
    turned = str((call("jawa/static_call", type=PROOF, method="PressConfirm", args="go") or {}).get("result"))
    time.sleep(3)
    st = call("jawa/gravship_status")
    row("refused_confirm_keeps_ship", turned.startswith("pressed") and st.get("landingConfirmationPending") and not call("jawa/list_things", defName="GravEngine", limit=2).get("things"),
        "%s; pending=%s, report: %s" % (turned, st.get("landingConfirmationPending"), (call("jawa/static_call", type=PROOF, method="PendingReport", args="go") or {}).get("result")))
    pictures(call, px, pz, "refused")
    clear(spot)

    # Water.
    call("jawa/set_terrain_batch", ops="WaterDeep:%d,%d,%d,%d" % (X, Z, W // 2, H))
    half = ask(px, pz, True)
    row("half_water_refused", not half["accepted"] and "water" in str(half.get("reason")).lower(), str(half.get("reason")))
    soil("%d,%d,%d,%d" % (X, Z, W // 2, H))
    # the things on the half that became water are checked again below: a building does not float
    call("jawa/set_terrain_batch", ops="WaterDeep:%d,%d,%d,1" % (X, Z + H - 1, W))
    call("jawa/build_batch", ops=walls, stuff="Steel")
    few = ask(px, pz, True)
    row("small_overhang_accepted", few["accepted"], "a strip of %d cells, the ship has %d; %s" % (W, few.get("cells", 0), few.get("reason")))

    # The tree beside the hull, and who stands under it.
    tree = (X - 2, pz)
    clear("%d,%d,1,1" % tree), soil("%d,%d,1,1" % tree)
    call("jawa/spawn_batch", ops="%s:%d,%d" % (BIG_TREE, tree[0], tree[1]))
    tree_id = [t["id"] for t in things((tree[0], tree[1], 1, 1)) if t["def"] == BIG_TREE]
    need(bool(tree_id), "a great tree stands two cells from the hull")
    report = str((call("jawa/static_call", type=PROOF, method="PendingReport", args="go") or {}).get("result"))
    row("own_battery_named", report.startswith("ACCEPTED") and "battery" in report, report)
    pictures(call, px, pz, "accepted")
    call("jawa/spawn_pawn", kindDef="LabradorRetriever", x=px - 2, z=pz + 3, faction="player")
    call("jawa/spawn_pawn", kindDef="Colonist", x=px - 1, z=pz + 4, faction="player")
    mine = [p for p in call("jawa/list_pawns", rect=rect(B), faction="player").get("pawns") or []]
    need(len(mine) >= 2, "a colonist and a dog stand under the hull (%d)" % len(mine))
    person = ask(px, pz, True)
    row("person_accepted", person["accepted"], str(person.get("reason") or "accepted"))

    before = things(B)
    if not cutscene:
        land = call("jawa/gravship_land", x=px, z=pz)
        people = call("jawa/list_pawns").get("pawns") or []
    else:      # the player's own path: the confirm, the picture of the ship coming down, the touchdown
        land = {"success": True, "confirm": (call("jawa/static_call", type=PROOF, method="PressConfirm", args="go") or {}).get("result")}
        end = time.time() + 120
        while time.time() < end and not PA.thing_cells(call, "GravEngine"):
            time.sleep(0.2)
        call("rimworld/pause_game", pause=True)     # read them now: a moment later they walk aboard
        people = call("jawa/list_pawns").get("pawns") or []
        land["placed"] = bool(PA.thing_cells(call, "GravEngine"))
        call("rimworld/set_time_speed", speed="Normal")
        time.sleep(8)
        pictures(call, px, pz, "after_confirm")     # a dialog of another mod would stand here
    call("rimworld/step_game_ticks", ticks=10)
    st = call("jawa/gravship_status")
    row("landed", land.get("success") and land.get("placed") and not st.get("landingConfirmationPending"), "%s things under it before; %s" % (len(before), {k: land.get(k) for k in ("success", "placed", "landedAt", "confirm", "error")}))
    after = things(B)
    hull = set()
    for op in str(call("jawa/get_terrain_batch", rects=rect(B), layer="foundation").get("ops") or "").replace("\n", ";").split(";"):
        name, _, nums = op.partition(":")
        if name.strip() == "Substructure":
            x0, z0, w, h = ([int(n) for n in nums.split(",")] + [1, 1])[:4]
            hull |= {(x, z) for x in range(x0, x0 + w) for z in range(z0, z0 + h)}
    row("hull_whole", len(hull) == few["cells"] and any(z == Z + H - 1 for _, z in hull), "%d foundation cells, the ship has %d; %d of them stand over the deep water" % (len(hull), few["cells"], sum(1 for _, z in hull if z == Z + H - 1)))
    under = [t for t in before if (t["x"], t["z"]) in hull]
    left = set(t["id"] for t in after) & set(t["id"] for t in under)
    row("all_crushed", land.get("placed") and len(under) > 20 and not left, "%d things stood under the hull, %d are left %s" % (len(under), len(left), [t["def"] for t in under if t["id"] in left]))
    inside = lambda p: (p["x"], p["z"]) in hull
    ids = set(p["id"] for p in mine)
    now = [p for p in people if p.get("id") in ids]
    row("people_moved_aside", len(now) == len(ids) and not any(inside(p) for p in now) and not any(p.get("dead") for p in now), "%s" % [(p.get("kindDef") or p.get("name"), p["x"], p["z"]) for p in now])
    row("tree_beside_stands", bool([t for t in things((tree[0], tree[1], 1, 1)) if t["id"] in tree_id]), "tree at %d,%d, hull from %d" % (tree[0], tree[1], X))
    ship = collections.Counter(t["def"] for t in after)
    call("rimworld/step_game_ticks", ticks=600)
    later = collections.Counter(t["def"] for t in things(B))
    row("nothing_falls_after", all(later.get(k) for k in ("GravEngine", "PilotConsole", "ChemfuelTank", "SmallThruster")), "%d kinds at touchdown, %d later" % (len(ship), len(later)))
    pictures(call, px, pz, "landed")

    thr = PA.thing_cells(call, "SmallThruster")[0]
    wall = "Wall:%d,%d" % (thr[0], thr[1] - 3)
    call("jawa/build_batch", ops=wall, stuff="Steel", faction="player")
    lines = lambda: " / ".join(ln for t in (call("jawa/inspect_string", defName="SmallThruster").get("things") or []) for ln in (t.get("inspect") or []))
    call("rimworld/step_game_ticks", ticks=600)
    opened = lines()
    shut = held_at("thrustersNeverBlocked", "False", lambda: (call("rimworld/step_game_ticks", ticks=600), lines())[1])
    row("thruster_open", bool(opened) and "Blocked" not in opened and "Blocked" in shut, "on: %s | off: %s" % (opened, shut))

    errors = [str(m.get("text"))[:200] for m in call("jawa/drain_log", limit=200, errorsOnly=True, contains="GravshipLanding").get("messages") or []]
    for typ, method in (("VanillaGravshipExpanded.GravshipMapGenUtility", "GetBlockingThingsInCell"), ("VanillaGravshipExpanded.Designator_MoveGravship_IsValidCell_Patch", "HasIndestructibleBuilding")):
        got = call("jawa/harmony_patches", typeName=typ, methodName=method)
        print("Vanilla Gravship Expanded %s: %s" % (method, "our answer is attached" if "mandrake.rm.gravshiplanding" in str(got) else str(got)[:160]))
    print("errors of the mod in the log: %s" % (errors or "none"))
    return rows, errors


def pictures(call, x, z, name):
    """A picture with the game's own screen on it, for a person to read; never a row."""
    call("rimworld/jump_camera_to_cell", x=x, z=z)
    call("rimworld/set_camera_zoom", rootSize=24)
    time.sleep(2)
    try:
        print("picture: %s" % (call("jawa/take_screenshot", fileName="landing_" + name) or {}).get("filePath"), flush=True)
    except Exception as ex:
        if type(ex).__name__ != "HeadlessGameError":
            raise
        print("picture %s: none, a game with no window" % name, flush=True)
    time.sleep(1)


def main(argv):
    if "--offline" in argv:
        return offline()
    if "--live" not in argv:
        print(__doc__)
        return 2
    try:
        rows, errors = live("--cutscene" in argv)
    except Exception as ex:   # no game, no bridge, or a stage that did not stand
        print("UNMEASURED: %s: %s" % (type(ex).__name__, ex))
        return 2
    failed, unread = judge(rows)
    print("record: %s" % json.dumps(rows))
    print("RESULT %d pass, %d fail %s, %d not read %s" % (len(rows) - len(failed), len(failed), failed, len(unread), unread))
    return 1 if failed or errors else 2 if unread else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
