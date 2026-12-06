"""Build Graffiti's walk map: one fresh quicktest map with every station the owner walks, each with a sign book.

Run under Windows python.exe from the repo root, game up on the mod's small list, bridge held. walk_stage.py runs it as the
rebuild step of design/concepts/Graffiti/version/walk_stage.json:

    python.exe src/RimMandrake/Graffiti/walk_build.py <out folder> [--save NAME] [--record-as NAME]

It writes <out>/walk_build.json (each station's rect as built, the probes' answers, mark counts) and saves NAME
(default GRAFFITI_0.1.0_WALK) once the stations stand; walk_stage then loads that save. Exit 0 built; 1 a station was
refused (the line names it); 2 could not look (no bridge, no fresh map).

The stations come from the mod's own staging probes (RM_GraffitiStage, RM_GraffitiSocialProof): the lived-in base with a
real painting spree in its corridor, the social wall painted by the player's orders (mockery, tribute, the faith's two
sigils), the outside wall (warning glyph, faction insult), the gallery of every mark beside vanilla filth, one room with a
tag on each face, the craft ladder from awful to legendary, the beauty ladder, the same hand's scrawl and tally, and the
ugliest hands beside dirt. No station shows a finished event (no raid, no blast), so no START twin is owed
(walk_twins.py). Raids are paused (raid_pause.py): the raid marks are decided by the stage-6 checks, not shown here.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (UTILS, os.path.join(UTILS, "modcheck")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

STAGE = "RimMandrake.Graffiti.RM_GraffitiStage"
SOCIAL = "RimMandrake.Graffiti.RM_GraffitiSocialProof"
MOD = "Graffiti"
SAVE = "GRAFFITI_0.1.0_WALK"
CAST = [("GrfWkMock", "", "14"), ("GrfWkSubj", "", "6"), ("GrfWkLove", "", "12"), ("GrfWkFaith", "", "10"),
        ("GrfWkOut", "", "8")]
ORDER_TICKS = 2500      # measured: an ordered mark is painted within about 1500 ticks of the order (sc_player_orders)
SPREE_TICKS = 5000      # longer than the spree scene's 3000, so two painters leave a corridor of marks on the walk


class Refused(Exception):
    pass


def rect_of(answer, word):
    """'WORD x,z,w,h | ...' -> [x, z, w, h]."""
    head = str(answer).split("|")[0].split()
    if len(head) < 2 or head[0] != word:
        raise Refused("%s answered %r" % (word, str(answer)[:200]))
    return [int(v) for v in head[1].split(",")]


def main(argv):
    out = argv[0] if argv and not argv[0].startswith("--") else os.path.join(REPO, "Transient", "graffiti_walk")
    save = argv[argv.index("--save") + 1] if "--save" in argv else SAVE
    # the save he loads: walk_stage re-saves this map under its rebuild's save_as, so the look record names that one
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

    def static(t, m, a="x"):
        r = B.call("jawa/static_call", type=t, method=m, args=a)
        return r.get("result") if isinstance(r, dict) and "result" in r else r

    def advance(n):
        done = 0
        while done < n:
            k = min(500, n - done)
            # step_game_ticks, not jawa/safe_advance: safe_advance stops at the first hurt pawn, and the mocked colonist's
            # confrontation of the painter (the mod working) hurts one within the first orders (2026-12-06, tick 1878)
            B.ticks(k)
            done += k
        return static(STAGE, "Count")

    import subprocess
    p = subprocess.run([sys.executable, os.path.join(REPO, "src", "RimMandrake", "bridgetools", "prove_quicktest_world.py")],
                       cwd=REPO, capture_output=True, text=True, timeout=900)
    note("quicktest", (p.stdout or "").strip().splitlines()[-1:] + ["rc=%d" % p.returncode])
    if p.returncode != 0:
        print("COULD NOT LOOK: no fresh quicktest map")
        return 2
    mi = B.call("jawa/map_info")
    sx, sz = mi.get("sizeX"), mi.get("sizeZ")
    note("map", "%sx%s" % (sx, sz))
    try:
        note("name", static(STAGE, "Name", "Scrawlers/Wallhome"))
        B.call("jawa/weather_set", weather="Clear", lockWeather=True)
        col = static(STAGE, "Colony")
        note("colony", col)
        ox, oz = (int(v) for v in str(col).split("|")[0].split()[2].split(","))
        for nick, traits, art in CAST:
            note("recruit " + nick, static(SOCIAL, "Recruit", "%s/%s/%s" % (nick, traits, art)))
        note("feud", static(SOCIAL, "Feud", "GrfWkMock/GrfWkSubj"))
        note("lovers", static(SOCIAL, "Lovers", "GrfWkLove/GrfWkSubj"))
        hall = oz + 24                   # the floor row under the hall's north wall: its front face
        enemy = None
        fl = B.call("jawa/list_factions")
        for f in (fl.get("factions") or []) if isinstance(fl, dict) else []:
            if f.get("hostile") and f.get("humanlike", True) and not f.get("hidden"):
                enemy = f.get("name")
                break
        orders = [("GrfWkMock", "RM_Graffiti_Mockery", "GrfWkSubj", (ox + 9, hall)),
                  ("GrfWkLove", "RM_Graffiti_Tribute", "GrfWkSubj", (ox + 12, hall)),
                  ("GrfWkFaith", "RM_Graffiti_IdeoSigil", "", (ox + 15, hall)),
                  ("GrfWkFaith", "RM_Graffiti_IdeoSigil_DripFrame", "", (ox + 17, hall)),
                  ("GrfWkOut", "RM_Graffiti_WarningGlyph", "", (ox + 28, oz + 3))]
        if enemy:
            orders.append(("GrfWkOut", "RM_Graffiti_FactionInsult", enemy, (ox + 33, oz + 3)))
        note("enemy", enemy)
        by = {}
        for who, d, about, cell in orders:
            by.setdefault(who, []).append((d, about, cell))
        # one painter paints one order at a time: give each its first, advance, then each its next
        for rnd in range(max(len(v) for v in by.values())):
            for who, todo in by.items():
                if rnd < len(todo):
                    d, about, cell = todo[rnd]
                    note("order %s %s" % (who, d), static(SOCIAL, "Order", "%s/%s/%s/%d,%d" % (who, d, about, cell[0], cell[1])))
            note("after orders %d" % rnd, advance(ORDER_TICKS))
        note("marks after orders", static(SOCIAL, "Marks"))
        note("spree", static(STAGE, "Spree", "2"))
        note("after spree", advance(SPREE_TICKS))
        stations = {"Colony and spree corridor": [ox, oz, 44, 30]}
        gal = str(static(STAGE, "Gallery"))
        rows = int(gal.split("| rows ")[1].split()[0]) if "| rows " in gal else 0
        if not rows:
            raise Refused("Gallery answered %r" % gal[:200])
        # its rows of wall stand every 4 cells above the filth row; the rect ends one cell above the last wall (a 28 x 60 rect
        # did not fit the capture viewport, walk_stage 2026-12-06)
        stations["Gallery"] = rect_of(gal.replace("GALLERY origin", "GALLERY"), "GALLERY")[:2] + [28, 4 * rows + 2]
        stations["Faces room"] = rect_of(static(STAGE, "Faces"), "FACES")
        stations["Same hand pair"] = rect_of(static(STAGE, "Pair"), "PAIR")
        stations["Craft ladder"] = rect_of(static(STAGE, "Crafts"), "CRAFTS")
        stations["Beauty ladder"] = rect_of(static(STAGE, "Ladder"), "LADDER")
        stations["Ugliest hands beside dirt"] = rect_of(static(STAGE, "Dirt"), "DIRT")
        stations["Social wall"] = [ox + 4, oz + 16, 22, 10]
        stations["Outside wall"] = [ox + 24, oz, 16, 5]
        note("stations", stations)
        note("count", static(STAGE, "Count"))
    except Refused as e:
        print("REFUSED %s" % e)
        json.dump(rec, open(os.path.join(out, "walk_build.json"), "w"), indent=1)
        return 1
    files = {
        "Colony and spree corridor": ["src/RimMandrake/Graffiti/Source/JobGiver_GraffitiPaintingSpree.cs",
                                      "src/RimMandrake/Graffiti/Source/MentalState_GraffitiSpree.cs"],
        "Social wall": ["src/RimMandrake/Graffiti/Source/GraffitiSocial.cs", "src/RimMandrake/Graffiti/Source/WallPlane.cs"],
        "Outside wall": ["src/RimMandrake/Graffiti/Source/GraffitiSocial.cs"],
        "Gallery": ["src/RimMandrake/Graffiti/Textures", "src/RimMandrake/Graffiti/Defs"],
        "Faces room": ["src/RimMandrake/Graffiti/Source/WallPlane.cs", "src/RimMandrake/Graffiti/Source/Filth_Mark.cs"],
        "Same hand pair": ["src/RimMandrake/Graffiti/Source/StatPart_GraffitiCraft.cs"],
        "Craft ladder": ["src/RimMandrake/Graffiti/Source/StatPart_GraffitiCraft.cs"],
        "Beauty ladder": ["src/RimMandrake/Graffiti/Source/StatPart_GraffitiCraft.cs"],
        "Ugliest hands beside dirt": ["src/RimMandrake/Graffiti/Source/Filth_Mark.cs"],
    }
    cells = [{"key": "G%d" % i, "name": n, "inputs": files[n] + ["src/RimMandrake/Graffiti/walk_build.py"], "params": r}
             for i, (n, r) in enumerate(stations.items(), 1)]
    lab = LC.label_cells(MOD, cells, root=REPO)
    note("labels", lab.get("labels") or lab.get("why"))
    ops = []
    for c in cells:
        x, z, w, h = c["params"]
        name = LC.sign_name(c["name"], (lab.get("labels") or {}).get(c["key"]))
        ops.append(reviewmap.sign_book(max(0, x - 1), max(0, z - 1), c["key"], name,
                                       look="Graffiti station %s: cells x %d..%d, z %d..%d" % (c["name"], x, x + w - 1, z, z + h - 1)))
    if lab.get("notes"):
        ops.append(reviewmap.sign_book(1, 1, "G0", "Notes", more=" ".join(lab["notes"])))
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
