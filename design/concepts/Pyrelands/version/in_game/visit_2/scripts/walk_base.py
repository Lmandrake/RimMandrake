"""Pyrelands 0.3.0 visit 2: an UNTUNED walk base. python.exe, ArchBig held, a fresh game process on tier pyrelands.

Why: walk_twins refuses a walk save whose game carries jawaBenchTuned / jawaBenchSaveDirty (JawaBenchDeviations: a settings
overlay sets Tainted, and a load keeps it: Record.Load does `Tainted |= tuned`). Every Pyrelands fixture is tuned: the site
build's isolate() and every reload's settle_site write mod settings through jawa/mod_settings_field. So visit 1's walk save
(staged on fixture v030v1big) was refused as tuned, and no walk staged on any fixture can pass.

This runs northstar_site.build_site's recipe on the live game with no settings write: fresh quicktest world, tile pick,
retile to RM_Pyrelands, mutators cleared, mid-Summer noon, 250x250 map, colonists home, the quicktest colony retired, the
map-only quiet controls (threat structures, hostiles, proximity letters: no settings), food, colony named, fog off. No
isolate (the mod's own fire and migration mechanics stay as shipped, as in play), no reload, no settle. The map is left
current and paused for walk_save.py, and saved as NS_Pyrelands_site_1_<fp12>_v030walk so a later walk can start from it.

    python.exe design\\concepts\\Pyrelands\\version\\in_game\\visit_2\\scripts\\walk_base.py
"""
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 7))
for p in ("Pyrelands", "Utils", "Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", *p.split("/")))
import northstar_site as NS  # noqa: E402

FP = "417df172fdb5e402"
TAG = "v030walk"
EVID = os.path.join(ROOT, "design/concepts/Pyrelands/version/in_game/visit_2/evidence")


def main():
    from northstar_driver.session import FastSession
    from game_paths import SAVES
    from rmpaths import rm_str
    work = rm_str("scratch", "pyrelands_sites")
    s = FastSession(strict=False)
    rec = {"tag": TAG, "why": "untuned walk base: build_site without isolate, reload or settle"}
    with s:
        rec["world"] = NS.fresh_quicktest_world(s)
        rec["colonyTile"] = NS._call(s, "jawa/map_info").get("tile")
        rec["pick"] = NS.choose_tile(s, os.path.join(work, "site_walk"), rec["colonyTile"])
        centre = rec["pick"]["centre"]
        rec["retiled"] = NS.retile(s, rec["pick"]["patch"], NS.TARGET_TEMP)
        NS.strip_mutators(s, centre)
        rec["ticksGameNoon"] = NS.set_midsummer_noon(s, rec["pick"]["lat"], rec["pick"]["long"])
        g = NS.generate(s, centre)
        rec["mapId"] = g["mapId"]
        h = NS.home(s, g["mapId"])
        rec["colonists"] = h["colonists"]
        rec["retired"] = NS.retire_offsite_colonies(s, centre)
        rec["quietMap"] = NS._QS().site_profile_receipt(s, "pyrelands_walk_base", controls=NS._QS().MAP_ONLY)
        rec["food"] = NS.stock_food(s, NS.P.MAP_SIZE // 2, NS.P.MAP_SIZE // 2)
        rec["named"] = NS.name_colony(s, centre)
        NS.fog_off(s, (NS.P.MAP_SIZE, NS.P.MAP_SIZE))
        NS._call(s, "jawa/set_current_map", mapId=g["mapId"])
        mi = NS._call(s, "jawa/map_info")
        rec["mapInfo"] = {k: mi.get(k) for k in ("mapId", "tile", "mapBiome", "outdoorTempNow", "season")}
        if mi.get("mapBiome") != NS.BIOME:
            raise SystemExit("walk base: current map biome %s, want %s" % (mi.get("mapBiome"), NS.BIOME))
        name = NS.fixture_name(1, FP, NS.TARGET_TEMP, TAG)
        rec["save"] = NS.save_fixture(s, name, SAVES, os.path.join(work, "saves_backup_walk"))
        rec["saveName"] = name
    with open(os.path.join(EVID, "walk_base.json"), "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1, sort_keys=True, default=str)
    print("walk base %s: tile %s map %s %s" % (rec["saveName"], centre, rec["mapId"], rec["mapInfo"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
