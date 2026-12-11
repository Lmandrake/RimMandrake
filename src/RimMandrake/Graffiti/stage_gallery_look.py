"""Stage sc_gallery's judge look (version/judge_look_scenes.json, scene sc_gallery) on the current map of the held game.

Why (visit 2 on ArchBig, 2026-12-06): the look on the walk save's gallery showed one copy of each def at about 38 px per cell, and
the fresh judge refused reads_at_play_zoom, no_english and not_dirt for missing evidence: every variant, at 64 px, with vanilla dirt
beside each mark. This lays every shipped mark def face-on, one copy per texture of its folder, on lit wall rows of steel, granite and
wood, with a Filth_Dirt on the floor beside each copy and a row of vanilla filth (dirt, trash, blood, rubble, vomit, slime) in front.

Variant cover without a new tool: a mark spawned by jawa/spawn_batch has no chosen variant and draws Graphic_Random's sub-graphic
for its thingIDNumber modulo the count (Filth_Mark.ArtMat: `random.SubGraphicFor(this)`), and the copies of one def are spawned
consecutively in one call, so their ids cover every residue. The read-back names each def's ids and refuses a def whose copies do
not cover every residue.
The three tier-A sigils instead go through GallerySigils and MakeMark with a colony believer, so their maker's faith supplies
the painted icon. Their maker and ideoligion are read back before the look is accepted.

Run under Windows Python on a fresh quicktest map (src/RimMandrake/bridgetools/prove_quicktest_world.py), from the repo root:
    python.exe src/RimMandrake/Graffiti/stage_gallery_look.py
Last line: 'STAGED <n> copies of <d> defs; pages <rects>' (exit 0), 'REFUSED <why>' (exit 1) or 'COULD NOT LOOK <why>' (exit 2).
The page rects are fixed by the map's size (ORIGIN below); judge_look_scenes.json names them.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils", "modcheck"))
sys.path.insert(0, HERE)

PER_ROW, STEP, ROW_DZ = 10, 4, 4          # copies per wall row, cells between copies, cells between wall rows
STUFFS = ("Steel", "BlocksGranite", "WoodLog")
FILTH = ("Filth_Dirt", "Filth_Trash", "Filth_Blood", "Filth_RubbleRock", "Filth_Vomit", "Filth_Slime")
PAGE_ROWS = 2
SIGIL_DEFS = ("RM_Graffiti_IdeoSigil", "RM_Graffiti_IdeoSigil_DripFrame", "RM_Graffiti_IdeoSigil_StencilBox")


def texture_counts():
    """{def: texture count}: the deployed copy's art folders (what the game draws; game_paths.LOCAL_MODS), else git's list of
    the repo's (a slim clone holds no PNG on disk; Windows Python on this machine has no git that reads the clone: visit 2, 2026-12-06,
    every def came out at one copy)."""
    import game_paths
    art = os.path.join(game_paths.LOCAL_MODS, "Graffiti", "Textures", "Things", "Filth", "Art")
    counts = {}
    if os.path.isdir(art):
        for d in os.listdir(art):
            n = len([f for f in os.listdir(os.path.join(art, d)) if f.endswith(".png")])
            if n:
                counts[d] = n
        return counts
    out = subprocess.run(["git", "ls-files", "src/RimMandrake/Graffiti/Textures/Things/Filth/Art"], cwd=REPO,
                         capture_output=True, text=True).stdout.split()
    for p in out:
        if p.endswith(".png"):
            d = p.split("/")[-2]
            counts[d] = counts.get(d, 0) + 1
    return counts


def layout(defs, counts, x0, z0):
    """-> ([(def, (x, z))] copies in spawn order, [wall rows (z, stuff)], [page rects]). Each def gets one copy per texture (at least
    one); copy i stands on the floor cell south of wall row i // PER_ROW."""
    copies = []
    for d in defs:
        copies += [d] * max(1, counts.get(d, 1))
    rows = (len(copies) + PER_ROW - 1) // PER_ROW
    walls = [(z0 + 1 + ROW_DZ * r, STUFFS[r % len(STUFFS)]) for r in range(rows)]
    cells = [(d, (x0 + 1 + STEP * (i % PER_ROW), walls[i // PER_ROW][0] - 1)) for i, d in enumerate(copies)]
    width = PER_ROW * STEP + 1
    pages = []
    for p in range(0, rows, PAGE_ROWS):
        z_lo = z0 - 2 if p == 0 else walls[p][0] - 2
        z_hi = walls[min(p + PAGE_ROWS, rows) - 1][0] + 1
        pages.append([x0, z_lo, width, z_hi - z_lo])
    return cells, walls, pages


def covers(ids_by_def, counts):
    """Defs whose copies' id residues miss a texture: {def: (ids, count)}."""
    bad = {}
    for d, ids in ids_by_def.items():
        n = max(1, counts.get(d, 1))
        if n > 1 and {i % n for i in ids} != set(range(n)):
            bad[d] = (ids, n)
    return bad


def main():
    import validation as V
    from reviewmap import LiveBridge
    try:
        B = LiveBridge()
    except Exception as e:  # noqa: BLE001
        print("COULD NOT LOOK no bridge: %s" % e)
        return 2
    mi = B.call("jawa/map_info")
    if not mi.get("sizeX"):
        print("COULD NOT LOOK no map: %r" % (mi,))
        return 2
    counts = texture_counts()
    if not counts:
        print("COULD NOT LOOK no texture folder read (deployed copy or git)")
        return 2
    x0, z0 = mi["sizeX"] // 2 - 21, 20
    cells, walls, pages = layout(V.MARK_DEFS, counts, x0, z0)
    area = "%d,%d,%d,%d" % (x0 - 3, z0 - 4, PER_ROW * STEP + 7, walls[-1][0] - z0 + 8)
    for p in (B.call("jawa/list_pawns", limit=500) or {}).get("pawns") or []:
        if p.get("isPlayer") and p.get("intelligence") == "Humanlike" and p.get("spawned") and not p.get("dead"):
            B.call("jawa/set_draft", pawnId=p["id"], drafted=True)        # no colonist joy-paints or cleans the gallery
    B.call("jawa/destroy_batch", rects=area, categories="All")
    a = [int(v) for v in area.split(",")]
    B.call("jawa/set_terrain_batch", ops="Concrete:%s" % area)
    B.call("jawa/set_fog", action="unfog", rect=area)
    B.call("jawa/weather_set", weather="Clear", lockWeather=True)
    for wz, stuff in walls:
        B.call("jawa/spawn_batch", ops=";".join("Wall:%d,%d" % (x0 + i, wz) for i in range(PER_ROW * STEP + 1)), stuff=stuff)
    B.call("jawa/map_commit")
    r = B.call("jawa/spawn_batch", ops=";".join("%s:%d,%d" % (d, c[0], c[1]) for d, c in cells if d not in SIGIL_DEFS))
    if not r.get("success") or r.get("failed"):
        print("REFUSED the marks did not all spawn: %r" % ({k: r.get(k) for k in ("success", "failed", "errors", "message")},))
        return 1
    sigils = [(d, c) for d, c in cells if d in SIGIL_DEFS]
    r = B.call("jawa/static_call", type="RimMandrake.Graffiti.RM_GraffitiStage", method="GallerySigils",
               args=";".join("%s:%d,%d" % (d, c[0], c[1]) for d, c in sigils))
    if not r.get("success") or not str(r.get("result", "")).startswith("SIGILS made %d |" % len(sigils)):
        print("REFUSED the sigils were not painted by a colony believer: %r" % (r,))
        return 1
    read = B.call("jawa/thing_read", defName=",".join(SIGIL_DEFS), rect=area,
                  members="maker,makerIdeo", limit=len(sigils) + 1) or {}
    rows = read.get("rows") or []
    if (not read.get("success") or read.get("truncated") or len(rows) != len(sigils)
            or sorted(str(t.get("defName") or "") for t in rows) != sorted(d for d, _ in sigils)
            or any(str(t.get("values", {}).get(field) or "null") == "null"
                   for t in rows for field in ("maker", "makerIdeo"))):
        print("REFUSED sigil maker read back: %r" % (read,))
        return 1
    dirt_ops = ";".join("Filth_Dirt:%d,%d" % (c[0] + 2, c[1]) for _, c in cells)
    front_ops = ";".join("%s:%d,%d" % (f, x0 + 2 + 5 * i, z0 - 1) for i, f in enumerate(FILTH))
    for label, ops in (("dirt beside the marks", dirt_ops), ("front filth row", front_ops)):
        result = B.call("jawa/spawn_batch", ops=ops) or {}
        if not result.get("success") or result.get("failed"):
            print("REFUSED could not place %s: %r" % (label, result))
            return 1
    got = B.call("jawa/list_things", rect=area, limit=2000) or {}
    ids = {}
    for t in got.get("things") or []:
        d = t.get("defName") or t.get("def")
        if d in counts or d in V.MARK_DEFS:
            m = re.search(r"(\d+)$", str(t.get("id") or ""))
            if m:
                ids.setdefault(d, []).append(int(m.group(1)))
    missing = [d for d in V.MARK_DEFS if d not in ids]
    bad = covers(ids, counts)
    if missing or bad:
        print("REFUSED read back: missing defs %s; variants not covered %s" % (missing, bad))
        return 1
    B.call("jawa/static_call", type="RimMandrake.Graffiti.RM_GraffitiStage", method="Look", args="p17")    # RegenerateEverythingNow
    B.call("rimworld/set_time_speed", speed=0)
    print("STAGED %d copies of %d defs; pages %s" % (len(cells), len(ids), pages))
    return 0


if __name__ == "__main__":
    sys.exit(main())
