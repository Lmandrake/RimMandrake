"""scene_junk_reskin_look.py - every reskinned junk object of junk_roster.json in the game: what the game draws for it, and
pictures at play zoom for a judge. Also what the game's own map makers lay on the same map.

Rows (each PASS or FAIL):
  * each reskinned object that this game's mod list holds draws a picture out of our folder (path `drawn.path`), at each
    way it can stand, and carries the roster's label;
  * the fresh map, a run of the wreck and ruin steps, and (when it can be made) an ancient complex site hold no object that
    the roster says RESKIN and that still draws another picture.
Pictures: `rows_<n>` (the staged objects, 32 pixels per cell), `map_<n>`, `steps_<n>`, `complex_<n>` (where the junk stands thickest).

    python.exe src\\RimStarWars\\StarWarsPatches\\scene_junk_reskin_look.py [<Game>]      default ArchBig; a fresh quicktest map; a headless game gives the rows alone
Exit 0 all rows PASS, 1 a FAIL, 2 could not look."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import scene  # noqa: E402

GAME = sys.argv[1] if len(sys.argv) > 1 else "ArchBig"
HEADLESS = "H" in GAME[1:]                       # NomadH4, SteveH1: the rows, and no picture
# AncientRuins_Scarlands is left out: outside map making it throws on some maps (3 of 6 runs, 2026-12-27); the complex has such rooms
STEPS = ["AncientJunkClusters", "ScarlandsJunkClusters", "ScarlandsJunkPrefabs", "AncientUtilityBuilding",
         "AncientStockpile", "AncientPollutionJunk", "ScatterRuinsSimple"]
W, H = 58, 30                                   # one staged field: about one screen at 32 pixels per cell
BAD = []
ANCIENT_COMPLEX_QUEST = "OpportunitySite_AncientComplex"

with open(os.path.join(REPO, "design", "Jawa", "worldbuilding", "junk", "junk_roster.json"), encoding="utf-8") as fh:
    ROSTER = json.load(fh)
SKINS, TEXT = ROSTER["reskins"], ROSTER["text"]


def row(name, ok, detail=""):
    if not ok:
        BAD.append(name)
    print("%s  %s  %s" % ("PASS" if ok else "FAIL", name, str(detail)[:900]), flush=True)


def look(s, rect, name):
    if not HEADLESS:
        print(s.shot(rect=rect, name=name, zoom=32).path, flush=True)


def ours(path):
    return bool(path) and ("RSW_Junk" in path or "AncientFence" in path)


def fields(items):
    """Shelf-pack (def, rot, w, h) into fields of W x H cells -> [{alias: (def, rot, x, z, w, h)}]."""
    out, x, z, tall = [{}], 1, 1, 0
    for d, rot, w, h in items:
        w2, h2 = max(w, 2) + 1, max(h, 2) + 1       # the picture may be wider than the footprint
        if x + w2 > W:
            x, z, tall = 1, z + tall, 0
        if z + h2 > H:
            out.append({})
            x, z, tall = 1, 1, 0
        out[-1]["%s_%d" % (d, rot)] = (d, rot, x, z, w, h)
        x, tall = x + w2, max(tall, h2)
    return out


def at(rot, x, z, w, h):
    """The game's position cell of a thing whose lower left cell is (x, z), as it stands (GenAdj.AdjustForRotation)."""
    if rot in (0, 1):
        cx, cz = (w - 1) // 2, (h - 1) // 2
        return (x + cx, z + (cz if rot == 0 else h // 2))
    return (x + w // 2, z + h // 2)


def drawn(s, target, d):
    """The picture the thing draws. A joined fence draws through Graphic_Linked, which keeps no path: its def's path is read."""
    v = s.read(target, "drawn.path")
    if v.state == "ok" and v.v is None:
        v = s.read("def:ThingDef/" + d, "graphicData.texPath")
    return v


def checked_raw(s, tool, **args):
    result = s.raw(tool, **args)
    if result.get("success") is not True:
        raise RuntimeError("%s: %s" % (tool, dict(result)))
    return result


def junk_on_map(s, note):
    r = checked_raw(s, "jawa/list_things", defName=",".join(sorted(SKINS)), limit=3000)
    things = r.get("things") or []
    wrong = {}
    for t in things:
        v = drawn(s, "thing:" + t["id"], t["def"])
        if v.state != "ok" or not ours(v.v):
            wrong[t.get("def")] = v
    row("%s: every reskinned object on it draws our picture" % note, not wrong, "%d objects of %d kinds; wrong %s" % (
        len(things), len({t.get("def") for t in things}), wrong))
    return things


def ancient_complex(s):
    """Generate the Ideology loot quest and look on the new site's map."""
    before = checked_raw(s, "jawa/world_objects_get", **{"def": "Site"})
    quest = s.raw("jawa/fire_quest", questDef=ANCIENT_COMPLEX_QUEST, accept=True)
    if quest.get("success") is False and quest.get("message") == (
            "No QuestScriptDef named '%s'." % ANCIENT_COMPLEX_QUEST):
        print("SKIP ancient complex: this game has no %s quest" % ANCIENT_COMPLEX_QUEST, flush=True)
        return
    if quest.get("success") is not True or quest.get("accepted") is not True:
        raise RuntimeError("ancient complex quest could not be accepted: %s" % dict(quest))
    after = checked_raw(s, "jawa/world_objects_get", **{"def": "Site"})
    if any(len(reply["objects"]) != reply["count"] for reply in (before, after)):
        raise RuntimeError("the site list was truncated")
    old_ids = {site["id"] for site in before["objects"]}
    new_sites = [site for site in after["objects"] if site["id"] not in old_ids]
    if len(new_sites) != 1:
        raise RuntimeError("expected one new ancient complex site, found %d" % len(new_sites))
    site = new_sites[0]
    generated = checked_raw(s, "jawa/world_tile_map_generate", tile=site["tile"],
                            layer=site["layer"] or "", suggestedMapParent="Site")
    if generated["parentCreated"] or generated["mapParentDef"] != "Site":
        raise RuntimeError("map generation did not use the ancient complex site")
    map_id = generated["mapId"]
    checked_raw(s, "jawa/set_current_map", mapId=map_id)
    if checked_raw(s, "jawa/map_info").get("mapId") != map_id:
        raise RuntimeError("ancient complex map %s is not the current map" % map_id)
    for i, rect in enumerate(thickest(junk_on_map(s, "the ancient complex"), 3)):
        look(s, rect, "complex_%d" % i)


def thickest(things, n):
    """The n windows of 40 x 24 cells that hold the most of the things, no two overlapping."""
    cells = [(t["x"], t["z"]) for t in things if "x" in t]
    got = []
    for _ in range(n):
        best = max(((sum(1 for a, b in cells if x <= a < x + 40 and z <= b < z + 24), x, z) for x, z in
                    ((max(0, a - 20), max(0, b - 12)) for a, b in cells)), default=(0, 0, 0))
        if best[0] < 3:
            break
        got.append((best[1], best[2], 40, 24))
        cells = [(a, b) for a, b in cells if not (best[1] <= a < best[1] + 40 and best[2] <= b < best[2] + 24)]
    return got


with scene.open(GAME, needs={"mods": ["StarWarsPatches"], "map": "fresh:quicktest", "calm": "standard"}) as s:
    print(s.opened, flush=True)
    first = junk_on_map(s, "the fresh map")
    for i, rect in enumerate(thickest(first, 2)):
        look(s, rect, "map_%d" % i)
    items, absent, why = [], [], {}
    for d in sorted(SKINS):
        name = s.read("def:ThingDef/" + d, "defName")
        if name.state != "ok":
            absent.append(d)
            why[d] = name
            continue
        w, h = (int(s.read("def:ThingDef/" + d, "size." + q).v) for q in "xz")
        turn = s.read("def:ThingDef/" + d, "rotatable")
        items += [(d, rot, h if rot % 2 else w, w if rot % 2 else h) for rot in ((0, 1, 2, 3) if turn.v and w * h > 1 else (0,))]
        label = s.read("def:ThingDef/" + d, "label")
        want = SKINS[d].get("label") or TEXT.get(d, {}).get("label")
        if want and label.v != want:
            row("%s: label" % d, False, "%r, want %r" % (label.v, want))
    print("NOT IN THIS LIST (%d): %s; the first reads %s" % (len(absent), absent, list(why.values())[:1]), flush=True)
    row("the base game's reskinned objects were found, so the rows below look at something", len(items) >= 42, "%d to stage" % len(items))
    items.sort(key=lambda i: (-i[3], i[0], i[1]))
    for n, field in enumerate(fields(items)):
        things = {a: dict(thing=d, at=at(rot, x, z, w, h), rot=rot, faction="none") for a, (d, rot, x, z, w, h) in field.items()}
        s.stage(station=(40, 40, W, H), things=things, terrain={"floor": dict(rect=(0, 0, W, H), terrain="Sand")})
        wrong = {}
        for a in things:
            v = drawn(s, a, things[a]["thing"])
            if v.state != "ok" or not ours(v.v):
                wrong[a] = v
        row("staged field %d: each of %d draws our picture" % (n, len(things)), not wrong, wrong)
        look(s, (40, 40, W, H), "rows_%d" % n)
    incomplete = False
    for step in STEPS:
        try:
            result = checked_raw(s, "jawa/run_genstep", genStepDef=step)
            print("step", step, str(dict(result))[:200], flush=True)
        except Exception as e:
            incomplete = True
            print("step", step, "COULD NOT RUN:", str(e)[:200], flush=True)
    after = junk_on_map(s, "the map after the wreck and ruin steps")
    for i, rect in enumerate(thickest(after, 4)):
        look(s, rect, "steps_%d" % i)
    try:
        ancient_complex(s)
    except Exception as e:
        incomplete = True
        print("ancient complex COULD NOT LOOK:", str(e)[:900], flush=True)
    print("run folder: %s" % s.run_dir, flush=True)
if BAD:
    print("junk reskin look: FAIL: %s" % BAD)
    sys.exit(1)
if incomplete:
    print("junk reskin look: COULD NOT LOOK")
    sys.exit(2)
print("junk reskin look: PASS")
sys.exit(0)
