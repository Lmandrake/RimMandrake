#!/usr/bin/env python3
"""Live proof of the green and red ground, with the hull of the Utinni: a ship flies to a tile of the campaign's planet, and

    arrives      the ship waits over a place that it may land on
    promise      every sampled place under the green, at each turn of the ship, passes the base game's own gate, and no other sampled place does
    smooth       the guide costs the game less than 12 ms in its worst frame and less than 2 ms in the mean frame
    lands        the ship comes down on a green place at another turn, whole

    game_lock.py run <Game> --for "..." -- python3 src/RimMandrake/GravshipLanding/prove_landing_guide.py --save <planet save> \\
        [--tiles RM_Greentide/1,RM_SleepingIce/1] [--pictures <name>]

--tiles: BIOME/HILLS (1 flat to 4 mountainous); a tile in the ship's reach is given that ground, so the planet of the running game is changed: never
save it. --pictures: also the player's move tool held over the map, far and near (a game with a window). Exit 0 every row passed, 1 one failed, 2 could not look (a game with no window draws no guide, so the smooth row needs one).
--offline: the smooth row on a model game fails a slow guide and reads no window as could not look.
"""
import argparse
import contextlib
import io
import os
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import census_landing as C  # noqa: E402

GUIDE = "RimMandrake.GravshipLanding.RM_LandingGuide"
PROOF = "RimMandrake.GravshipLanding.GravshipLandingProof"
WORST_MS, MEAN_MS = 12.0, 2.0       # danger: a stutter while the player holds the ship; a frame at 60 a second has 16.7 ms
SMOOTH_S = 5                        # the frames that the smooth row counts, the ship in the hand
ARRIVE_S = 900                      # danger: a flight that never arrives holds the game. The longest measured arrival took 60 s.


def hull_text():
    root = ET.parse(C.SHIP).getroot()
    ex, ez = int(root.findtext("gravEngineX")), int(root.findtext("gravEngineZ"))
    rows = {}
    for x, z in C.ship_cells():
        rows.setdefault(z - ez, []).append(x - ex)
    out = []
    for z, xs in sorted(rows.items()):
        xs.sort()
        start = prev = xs[0]
        for x in xs[1:]:
            if x != prev + 1:
                out.append((z, start, prev + 1))
                start = x
            prev = x
        out.append((z, start, prev + 1))
    return ";".join("%d:%d,%d" % r for r in out)


def said(call, kind, method, args="go"):
    r = call("jawa/static_call", type=kind, method=method, args=args)
    C.need(r.get("success"), "%s: %s" % (method, str(r)[:300]))
    return str(r.get("result"))


def sample(call, n, turn):
    end = time.time() + 120
    while True:
        s = said(call, GUIDE, "Sample", "%d,%d" % (n, turn))
        if s.startswith("turn") or time.time() > end:
            break
        time.sleep(0.5)
    C.need(s.startswith("turn"), "the guide has no answer: " + s[:200])
    head, yes, no = s.split("|")
    points = lambda t: [tuple(map(int, p.split(","))) for p in t.split(";") if p]
    return head, points(yes), points(no)


def fly(call, biome, hills, save):
    import prove_arrival_letter as PA
    if call("rimworld/get_game_info").get("status") == "game_loaded":
        call("rimworld/go_to_main_menu")
        time.sleep(5)
    C.load(call, save)
    # The planet's own ship has no fuel tank: a small ship that can fly takes its place, and gets the Utinni's hull on the way.
    for part in ("GravEngine", "PilotConsole", "SmallThruster", "LargeThruster", "ChemfuelTank"):
        for x, z in PA.thing_cells(call, part):
            call("jawa/destroy_batch", rects="%d,%d,1,1" % (x, z), categories="Building")
    PA.build_ship(call)
    PA.ready_to_fly(call)
    PA.BIOME = biome
    target = PA.pick_target(call, set())
    names = {1: "Flat", 2: "SmallHills", 3: "LargeHills", 4: "Mountainous"}
    call("jawa/world_tile_set", tiles=str(target), biome=biome, hilliness=names[hills])
    call("jawa/world_commit")
    go = call("jawa/gravship_launch", targetTile=target, dryRun=False, skipCutscene=True)
    C.need(go.get("launched"), "launch to %s: %s" % (target, str(go)[:600]))
    for _ in range(20):         # a game with a window can take a moment to leave the old map
        hull = said(call, PROOF, "WidenShip", hull_text())
        if not hull.startswith("REFUSED"):
            break
        time.sleep(0.5)
    print("hull: " + hull, flush=True)
    C.need(not hull.startswith("REFUSED"), "the ship in flight has the Utinni's hull: " + hull)
    C.need(PA.wait_for_arrival(call, ARRIVE_S), "the ship arrives in %d s" % ARRIVE_S)
    info = call("jawa/map_info")
    C.need(info.get("mapBiome") == biome, "the map is %s" % info.get("mapBiome"))
    call("rimworld/pause_game", pause=True)
    return call("jawa/gravship_status").get("landingMarker")


def one(call, biome, hills, a):
    rows = []

    def row(name, ok, detail):
        rows.append((name, bool(ok), detail))
        print("%s %s %s: %s" % ("PASS" if ok else "FAIL", biome + "/" + str(hills), name, detail), flush=True)
    m = fly(call, biome, hills, a.save)
    place = [str(x.get("text")) for x in call("jawa/drain_log", limit=200, contains="GravshipLanding] arrival map").get("messages") or []]
    ask = lambda x, z, rot=-1: call("jawa/gravship_landing_check", x=x, z=z, rot=rot, maxCells=2).get("verdict") or {}
    v = ask(m["x"], m["z"])
    row("arrives", v.get("accepted"), "waits at %d,%d turn %d, %s cells: %s | %s" % (m["x"], m["z"], m["rot"], v.get("cells"), v.get("reason") or "accepted", " ".join(place)[-300:]))
    wrong, heads, greens = [], [], {}
    asked = [0, 0]
    for turn in range(4):
        head, yes, no = sample(call, a.sample, turn)
        heads.append(head)
        greens[turn] = yes
        asked[0] += len(yes)
        asked[1] += len(no)
        wrong += [("green", turn, p) for p in yes if not ask(p[0], p[1], turn).get("accepted")] + [("other", turn, p) for p in no if ask(p[0], p[1], turn).get("accepted")]
    row("promise", asked[0] and not wrong, "%d green places and %d others, %d answered otherwise %s; %s" % (asked[0], asked[1], len(wrong), wrong[:4], ", ".join(heads)))
    said(call, GUIDE, "Status", "reset")        # only the frames with the ship in the hand count: a guide that is not held draws nothing
    said(call, PROOF, "HoldShip")
    time.sleep(SMOOTH_S)
    cost = said(call, GUIDE, "Status").split("ms a frame: ")[-1]
    n = [float(x) for x in cost.replace(",", " ").split() if x.replace(".", "", 1).isdigit()]
    measured = len(n) == 6 and n[2] > 0 and n[5] > 0
    if a.pictures:
        pictures(call, "%s_%s_%d" % (a.pictures, biome, hills), m)
    if measured:
        row("smooth", len(n) == 6 and n[0] < WORST_MS and n[3] < WORST_MS and n[1] + n[4] < MEAN_MS, cost)
    turn = next((t for t in range(4) if greens[t] and t != m["rot"]), m["rot"])
    if greens[turn]:
        x, z = greens[turn][len(greens[turn]) // 2]
        land = call("jawa/gravship_land", x=x, z=z, rot=turn)
        call("rimworld/step_game_ticks", ticks=120)
        # The ground itself is read: the game's own count stops at what one engine carries. Strips, since one answer has its limit.
        b = land.get("playerVerdict") or {}
        deck = sum(1 for z0 in range(b["minZ"], b["maxZ"] + 1, 10)
                   for c in call("jawa/get_terrain_layers", rect="%d,%d,%d,%d" % (b["minX"], z0, b["maxX"] - b["minX"] + 1, min(10, b["maxZ"] + 1 - z0)), limit=1200).get("cells", [])
                   if c.get("isSubstructure")) if "minZ" in b else 0
        row("lands", land.get("placed") and land.get("playerWouldAccept") and deck == v.get("cells"), "at %d,%d turn %d; %d deck cells of %s stand; %s" % (x, z, turn, deck, v.get("cells"), str(land.get("error") or land.get("playerVerdict"))[:160]))
    errors = [str(e.get("text"))[:200] for e in call("jawa/drain_log", limit=200, errorsOnly=True, contains="GravshipLanding").get("messages") or []]
    row("no errors", not errors, errors[:3] or "none in the log")
    C.need(measured, "no held frame of the guide was measured (a game with no window draws none): " + cost)     # last: the rows above need no window
    return rows


def pictures(call, name, m):
    """The move tool in the hand, as the player sees it: the whole map, then near."""
    size = call("jawa/map_info")["sizeX"]
    got = call("jawa/static_call", type=PROOF, method="HoldShip", args="go")
    print("hold: %s" % got.get("result"), flush=True)
    for tag, x, z, zoom in (("far", size // 2, size // 2, size // 2), ("mid", m["x"], m["z"], 70), ("near", m["x"], m["z"], 28)):
        call("rimworld/jump_camera_to_cell", x=x, z=z)
        call("rimworld/set_camera_zoom", rootSize=zoom)
        time.sleep(3)
        print("picture %s: %s" % (tag, call("jawa/take_screenshot", fileName="%s_%s" % (name, tag)).get("filePath")), flush=True)
        time.sleep(1)


class _Game:
    """The guide's counters as the game keeps them: a frame passes only while the program waits, a step in each one, a draw in each one
    once the move tool is in the hand. A game with no window has no frame."""

    def __init__(self, window, draw_ms):
        self.window, self.draw_ms, self.held, self.steps, self.draws = window, draw_ms, False, 0, 0

    def sleep(self, _seconds):
        if self.window:
            self.steps += 60
            self.draws += 60 if self.held else 0

    def __call__(self, tool, **p):
        if tool != "jawa/static_call":
            return {"success": True, "verdict": {"accepted": True}}
        if p["method"] == "HoldShip":
            self.held = True
            return {"success": True, "result": "held"}
        cost = "turn0=1 | ms a frame: step max %.1f mean %.2f in %d, draw max %.1f mean %.2f in %d" % (
            3.0 if self.steps else 0, 0.5 if self.steps else 0, self.steps, self.draw_ms if self.draws else 0, 0.5 if self.draws else 0, self.draws)
        if p["args"] == "reset":
            self.steps = self.draws = 0
        return {"success": True, "result": cost}


def smooth_of(window, draw_ms):
    """The smooth row of one run on the model game: PASS, FAIL, or "could not look"."""
    global fly, sample
    real = fly, sample, time.sleep
    game = _Game(window, draw_ms)
    fly = lambda call, biome, hills, save: {"x": 1, "z": 1, "rot": 0}
    sample = lambda call, n, turn: ("turn%d" % turn, [], [])
    time.sleep = game.sleep
    try:
        game.sleep(0)      # the frames of the arrival, before the row
        with contextlib.redirect_stdout(io.StringIO()):
            rows = one(game, "RM_Greentide", 1, argparse.Namespace(save="none", sample=1, pictures=None))
        return "PASS" if [r for r in rows if r[0] == "smooth"][0][1] else "FAIL"
    except SystemExit as ex:
        return "could not look" if ex.code == 2 else "exit %s" % ex.code
    finally:
        fly, sample, time.sleep = real


def offline():
    fails = ["window %s, draw %s ms: %s, want %s" % (w, ms, got, want) for w, ms, want in
             ((True, 1.0, "PASS"), (True, 100.0, "FAIL"), (False, 1.0, "could not look")) for got in [smooth_of(w, ms)] if got != want]
    print("RESULT %s" % ("PASS" if not fails else "FAIL: %s" % fails))
    return 1 if fails else 0


def main(argv):
    if "--offline" in argv:
        return offline()
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--save", required=True)
    p.add_argument("--tiles", default="RM_Greentide/1,RM_SleepingIce/1,RM_FloodedCanyon/4")
    p.add_argument("--sample", type=int, default=25)
    p.add_argument("--pictures")
    a = p.parse_args(argv)
    for d in ("EnvironmentalHazards", "bridgetools"):
        sys.path.insert(0, os.path.join(C.REPO, "src", "RimMandrake", d))
    call = C.bridge()
    rows = []
    for t in a.tiles.split(","):
        biome, hills = t.split("/")
        rows += one(call, biome, int(hills), a)
    bad = [r for r in rows if not r[1]]
    print("RESULT %d pass, %d fail" % (len(rows) - len(bad), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
