#!/usr/bin/env python3
"""Every Pyrelands live scene loads its own standing save (his order of 2026-12-14 11:14 PM: "move to saved maps that are
tightly controlled for testing purposes for all future tests"; design/RimMandrake/standing_rulings.md §A saved test map
stands until a reason changes it).

Offline. Reads the route's Pyrelands manifest, design/concepts/Pyrelands/version/live_plan.md, design/concepts/Pyrelands/version/range_saves.json and
src/RimMandrake/Utils/scene_sitting_run.py (the route that reloads the site before each scene):
  * every scene of the route is a scene of the live plan and a bay of exactly one standing save;
  * every standing save is a Pyrelands site save that northstar_site.py can load (NS_Pyrelands_site_<k>_<fp12>_<tag>);
  * the route's reload command for a scene names that scene's save (a quiet scene gets the quiet save, a census scene
    the natural site), and a scene with no bay keeps the registered site.

The danger it guards: Steve1 2026-12-14, the route reloaded one save, the natural site with 33 wild animals, 11 of them
predators, before every scene; a scene ran amid the biome's wild cast though it reads none of it, and a run that
skipped the reload ran on the map the last scene left (stranded colonists, UNMEASURED rows).

  python3 <this file>     exit 0 = PASS, 1 = FAIL
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
import scene_sitting_run as R  # noqa: E402
import northstar_site as site  # noqa: E402


def reload_name(cmd):
    # The tag alone can match while a stale fingerprint selects a different map.
    temp = float(cmd[cmd.index("--temp") + 1]) if "--temp" in cmd else site.TARGET_TEMP
    return site.fixture_name(int(cmd[cmd.index("--site") + 1]), cmd[cmd.index("--fingerprint") + 1],
                             temp, cmd[cmd.index("--tag") + 1])

FAILS = []


def check(what, ok, got=None):
    print("%s  %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else " -- %r" % (got,)))
    if not ok:
        FAILS.append(what)


def main():
    scenes = [row[1] for row in R.MANIFEST["Pyrelands"]]   # the scenes the route reloads the site for
    plan = open(os.path.join(ROOT, "design", "concepts", "Pyrelands", "version", "live_plan.md"), encoding="utf-8").read()
    stray = [s for s in scenes if s.startswith("sc_") and s not in plan]
    # the route named sc_grass_regreens, a scene the live plan, scenes.json and the test table call sc_grass_regrows
    check("every sc_ scene of the route is a scene of the live plan (the route names no stale scene)", not stray, stray)
    doc = json.load(open(os.path.join(ROOT, "design", "concepts", "Pyrelands", "version", "range_saves.json"),
                         encoding="utf-8"))
    owner = {}
    for row in doc["saves"]:
        for b in row.get("bays") or []:
            owner.setdefault(b["name"], []).append(row["save"])
    check("scenes.json names scenes (the reader can see them)", len(scenes) > 10, len(scenes))
    loose = [s for s in scenes if len(owner.get(s, [])) != 1]
    check("every scene is a bay of exactly one standing save", not loose, [(s, owner.get(s)) for s in loose])
    prefix = R.site_prefix("Pyrelands")
    check("every standing save is a site save northstar_site.py loads (%s<tag>)" % prefix,
          all(r["save"].startswith(prefix) for r in doc["saves"]), [r["save"] for r in doc["saves"]])
    for sid in scenes:
        cmd = R.pre_for("Pyrelands", sid, ROOT)
        want = owner.get(sid, ["?"])[0]
        actual = reload_name(cmd)
        check("the route reloads %s's own save (%s)" % (sid, want), actual == want, actual)
    cmd = R.pre_for("Pyrelands", "sc_no_such_scene", ROOT)
    check("a scene with no bay keeps the registered site (v030)", reload_name(cmd) == prefix + "v030", cmd)
    check("a quiet scene and a census scene get different saves (the reader is not blind to the bay)",
          R.pre_for("Pyrelands", "sc_three_skies", ROOT) != R.pre_for("Pyrelands", "sc_populations", ROOT))
    # a chain that loads a fresh map itself (its contract inside a many-chain run) loads its scene's standing save
    sys.path.insert(0, HERE)
    import validation as V
    seen = []

    class Site(object):
        @staticmethod
        def reload_fixture(s, save, tile, map_id=None, ignore_mods=False):
            seen.append(save)
            return {"mapBiome": "RM_Pyrelands", "mapId": map_id}

    class T(object):
        session = object()

        def _record(self, *a):
            pass

    keep = V._northstar_site
    V._northstar_site = lambda: Site
    try:
        for sid in ("sc_smoke_weather_chokes", "sc_fire_catches_and_runs", "sc_grass_seen_under_ash",
                    "sc_roofed_grass_declines"):
            del seen[:]
            V._load_registered_site(T(), sid)
            want = owner.get(sid, ["?"])[0]
            check("%s's own fresh load is its standing save %s" % (sid, want), seen == [want], seen)
        del seen[:]
        V._load_registered_site(T())
        check("a load with no scene keeps the registered site", seen == [V._site_registry()["pyrelands"]["save"]], seen)
    finally:
        V._northstar_site = keep
    for f in ("smoke_weather_live.py", "fire_catches_live.py", "grass_under_ash_live.py", "roofed_grass_live.py"):
        src = open(os.path.join(HERE, f), encoding="utf-8").read()
        check("%s passes its scene to its own fresh load" % f, "V._load_registered_site(t, SCENE)" in src)
    # the route's reload and the check it starts are one driver: without one lineage the check's own fresh load, under
    # 10 s after the route's reload, is refused as another bridge client (Steve1 2026-12-15, sc_smoke_weather_chokes
    # UNMEASURED: 'another bridge client is active -- pid 43816 (northstar_site.py) ... 11s ago')
    route = open(os.path.join(ROOT, "src", "RimMandrake", "Utils", "scene_sitting_run.py"), encoding="utf-8").read()
    main_src = route[route.index("def main("):]
    check("the route makes its reloads and its checks one driver lineage before the first reload",
          "export_lineage(" in main_src and main_src.index("export_lineage(") < main_src.index("run_timed(pre_for("))
    print("PASS" if not FAILS else "FAIL: %d" % len(FAILS))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
