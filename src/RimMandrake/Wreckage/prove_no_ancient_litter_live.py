#!/usr/bin/env python3
"""Live proof: no new map shows the base game's "ancient" scenery; only the kept objects of RM_AncientLitter.xml may stand.

For each case (an ordinary map of a biome, a tile with a mark, a site of one kind, an orbital map) it makes the map, counts every
building on it, and drops it. With --both each map is made twice on the same tile, first with the game's own scenery (the two
switches off), so the second number stands beside the number that it replaces.

  red    a building with Ancient in its name (or a row of alsoLitter) stands on a map and no row of `kept` names it.
  red    a quest whose map is made stands otherwise than in the unchanged game (its two maps are two quests, on two tiles).
  red    a case with a story lost its object: the row `needs` of the case is not on the map.
  red    an error line of the game appears while the map is made with the switches on and not with them off.
  UNMEASURED  a map that did not come. It is never read as a clean map.

    python3 src/RimMandrake/rimflow/game_lock.py run NomadH1 --for "no ancient litter proof (about 40 min)" -- \\
        python3 src/RimMandrake/Wreckage/prove_no_ancient_litter_live.py --game NomadH1 --both --out <file.json> [--only <words>]
        [--off]   see it red: the switches stay off and every map is judged as if they were on
The game must run with Baroque Biomes. It starts a debug colony if none is loaded. No picture is needed.
Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ancient_litter  # noqa: E402
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
READ, SETTINGS = "RimMandrake.Wreckage.RM_AncientLitterReadout", "RimMandrake.Wreckage.RM_WreckageSettings"
SWITCHES = ("noAncientLitter", "noAncientDangers")
MAP_S = 600     # danger: a map that never comes holds the command. The longest measured map took under a minute.

# (name, biome, hilliness, mutators, needs)
LAND = [(b[3:], b, h, "", "") for b, h in (
    ("RM_LongShade", "Flat"), ("RM_Stillsand", "SmallHills"), ("RM_LeaningScrub", "Flat"), ("RM_Wastes", "SmallHills"),
    ("RM_Warscar", "Flat"), ("RM_SleepingIce", "LargeHills"), ("RM_Pyrelands", "SmallHills"), ("RM_WeepingStones", "Mountainous"),
    ("RM_RustCathedral", "Flat"), ("RM_Miasma", "Flat"), ("RM_TheRot", "SmallHills"), ("RM_Greentide", "Flat"))]
MARKS = [("mark " + m, b, "SmallHills", m, need) for m, b, need in (
    ("Junkyard", "RM_LongShade", ""), ("AncientQuarry", "RM_LongShade", "AncientMiningCharge"), ("AncientWarehouse", "RM_Stillsand", "AncientSealedCrate"),
    ("Stockpile", "RM_LeaningScrub", "AncientHatch"), ("AncientGarrison", "RM_Wastes", ""), ("AncientChemfuelRefinery", "RM_LongShade", ""),
    ("AncientLaunchSite", "RM_Stillsand", "AncientTransportPod"), ("AncientInfestedSettlement", "RM_LeaningScrub", ""),
    ("AncientRuins", "RM_Wastes", ""), ("AncientRuins_Frozen", "RM_SleepingIce", ""), ("AncientUplink", "RM_LongShade", "AncientUplink"),
    ("AncientHeatVent", "RM_LongShade", "AncientHeatVent"), ("AncientSmokeVent", "RM_Stillsand", "AncientSmokeVent"),
    ("AncientToxVent", "RM_LeaningScrub", "AncientToxVent"), ("AbandonedColonyTribal", "RM_LongShade", ""),
    ("AbandonedColonyOutlander", "RM_LongShade", ""), ("RM_DerelictClusters", "RM_RustCathedral", "RM_WarscarWreckHull"),
    ("RUT_ZeddosYard", "RM_Stillsand", "RM_WarscarWreckFrame"), ("RSW_PodracerWreck", "RM_LongShade", "RSW_FreshLandspeederWreck"),
    ("RSW_DeadCaravan", "RM_LongShade", "RSW_WreckedSkiff"), ("RSW_RoadWarehouse", "RM_LongShade", ""))]
# (site part, layer, faction, needs)
SITES = [("AncientComplex", "Surface", "", ""), ("AncientComplex_Mechanitor", "Surface", "", ""), ("AncientAltar", "Surface", "", ""),
         ("WorshippedTerminal", "Surface", "TribeCivil", "AncientTerminal_Worshipful"), ("Archonexus", "Surface", "", ""),
         ("GravshipWreckage", "Surface", "", ""), ("AncientReactor", "Surface", "", "AncientGravReactor"),
         ("AncientStockpile", "Surface", "", "AncientHatch"), ("FrozenTerraformer", "Surface", "", "AncientTerraformer"),
         ("CrashedMechanoidPlatform", "Surface", "", ""), ("MechanoidRelay", "Surface", "Mechanoid", ""), ("InsectLair", "Surface", "Insect", ""),
         ("AbandonedSettlement", "Surface", "", ""), ("Opportunity_SurveySite", "Surface", "", ""),
         ("OpportunitySite_AncientLaunchSite", "Surface", "", ""), ("OpportunitySite_AncientGarrison", "Surface", "", ""),
         ("OpportunitySite_AncientChemfuelRefinery", "Surface", "", ""), ("OpportunitySite_AncientWarehouse", "Surface", "", ""),
         ("OpportunitySite_AncientInfestedSettlement", "Surface", "", ""), ("ItemStash", "Surface", "", ""), ("BanditCamp", "Surface", "Pirate", ""),
         ("Outpost", "Surface", "Pirate", ""), ("WorkSite_Mining", "Surface", "Pirate", ""), ("DownedRefugee", "Surface", "", ""),
         ("DistressCall_Fleshbeasts", "Surface", "", ""), ("OrbitalAncientPlatform", "Orbit", "", ""), ("OrbitalMechanoidPlatform", "Orbit", "Mechanoid", ""),
         ("Opportunity_AbandonedPlatform", "Orbit", "", ""),
         ("Opportunity_MechanoidPlatform", "Orbit", "Mechanoid", ""), ("OpportunitySite_Satellite", "Orbit", "", ""),
         ("Opportunity_OrbitalWreck", "Orbit", "", ""), ("OrbitalFugitivePlatform", "Orbit", "", "")]
# (world object, needs): a map that a world object brings without a site part. The mechhive is not here: without its last quest the
# unchanged game cannot drop its map again, and the game is lost for the cases after it (2026-12-31).
OBJECTS = [("AsteroidMiningSite", ""), ("AsteroidBasic", ""), ("OrbitalItemStash", "")]

# (quest, needs): the whole quest, accepted; its own site is entered, and the object that ends or feeds the quest must stand there
QUESTS = [("OpportunitySite_AncientComplex", ""), ("Hack_WorshippedTerminal", "AncientTerminal_Worshipful"),
          ("Gravcore_AncientReactor", "AncientGravReactor"), ("Gravcore_AncientStockpile", "AncientHatch"),
          ("Gravcore_FrozenTerraformer", "AncientTerraformer"), ("Gravcore_OrbitalAncientPlatform", ""), ("Gravcore_MechanoidRelay", ""),
          ("Gravcore_CrashedMechanoidPlatform", ""), ("OpportunitySite_OrbitalWreck", ""), ("OpportunitySite_Satellite", ""),
          ("Opportunity_AncientStructureLaunchSite", "AncientTransportPod"), ("SurveySite", ""), ("GravshipWreckage", "")]


def litter_on(buildings, kept, also=()):
    """{name: count} of the old scenery that no row keeps. `buildings`: {defName: count}. Our own defs carry a prefix with an underscore."""
    ours = ("RM_", "RSW_", "RUT_")
    return {n: c for n, c in buildings.items() if not n.startswith(ours) and ("Ancient" in n or n in also) and n not in kept}


def verdict(case, kept, also):
    """-> ("PASS"|"FAIL"|"UNMEASURED", the reason). A case is {after, before, needs, errors}; `after` None is a map that did not come."""
    if case.get("after") is None:
        return "UNMEASURED", case.get("why", "no map")
    if case.get("kind") in ("site", "quest", "object") and not case["after"]:
        return "UNMEASURED", "the site came with no building at all: nothing was judged"
    bad = litter_on(case["after"], kept, also)
    if bad:
        return "FAIL", "still there: " + ", ".join("%s x%d" % kv for kv in sorted(bad.items()))
    if case.get("errors"):
        return "FAIL", "new error lines: " + " / ".join(case["errors"])[:300]
    if case.get("needs") and not case["after"].get(case["needs"]):
        if case.get("before") is not None and not case["before"].get(case["needs"]):
            return "UNMEASURED", "the game itself laid no %s here" % case["needs"]
        return "FAIL", "the story object %s is gone" % case["needs"]
    if case.get("after_quest", "Ongoing") != case.get("before_quest", "Ongoing"):
        return "FAIL", "with its map made the quest is %s; in the unchanged game it is %s" % (case["after_quest"], case.get("before_quest", "Ongoing"))
    return "PASS", ""


class Game:
    def __init__(self, name):
        out = subprocess.run([sys.executable, os.path.join(UTILS, "game_instance.py"), "env", name], capture_output=True, text=True, check=True).stdout
        for line in out.splitlines():
            key, _, value = line[len("export "):].partition("=")
            os.environ[key] = value.strip("'\"")
        extra = [k for k in ("RM_HOST_GUARD_GEN", "RM_HOST_GUARD_GAME") if k in os.environ]
        os.environ["WSLENV"] = ":".join([os.environ.get("WSLENV", "")] + extra)
        if os.environ.get("RM_GAME_LOGDIR"):
            self.log = os.path.join(os.environ["RM_GAME_LOGDIR"], "Player.log")
        else:                                       # ArchBig: Steam's own install, which needs no environment
            sys.path.insert(0, UTILS)
            import game_instance
            self.log = game_instance.a_player_log()

    def call(self, tool, _s=90, **args):
        for _ in range(4):
            p = subprocess.run(["python.exe", "rimbridge_client.py", "--call", tool, "--json", json.dumps(args), "--yes-i-know-this-is-live",
                                "--timeout", str(_s)], cwd=UTILS, capture_output=True, text=True, timeout=_s + 120, stdin=subprocess.DEVNULL)
            if "{" in p.stdout or "UtilAcceptVsock" not in p.stdout + p.stderr:
                break
            time.sleep(3)       # wait-for: WSL to take a call again; it lost this one before python.exe began
        at = p.stdout.find("{")
        if at < 0:
            raise RuntimeError("%s gave no answer: %s" % (tool, (p.stdout + p.stderr)[-300:]))
        d = json.JSONDecoder().raw_decode(p.stdout[at:])[0]
        return d if "success" in d else d.get("result", d)

    def static(self, method, *args):
        r = self.call("jawa/static_call", type=READ, method=method, **({"args": "|".join(map(str, args))} if args else {}))
        if not r.get("success"):
            raise RuntimeError("%s: %s" % (method, r.get("message")))
        return r.get("result") or ""

    def switch(self, on):
        self.put({f: "true" if on else "false" for f in SWITCHES})

    def put(self, values):
        for f, v in values.items():
            # restore-check: ok main() reads both switches before the first case and puts them back in a finally
            r = self.call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=f, value=v)
            if not r.get("success"):
                raise RuntimeError("the switch %s did not move: %s" % (f, r.get("message")))

    def switches(self):
        out = {}
        for f in SWITCHES:
            r = self.call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field=f)
            if not r.get("success"):
                raise RuntimeError("the switch %s was not read: %s" % (f, r.get("message")))
            out[f] = str(r["value"]).lower()
        return out

    def errors(self):
        with open(self.log, encoding="utf-8", errors="replace") as fh:
            return [ln.split(" ERROR ", 1)[1].strip()[:200] for ln in fh if " ERROR " in ln]


def buildings(g):
    rows = [r.split(":") for r in g.static("Buildings").split(";") if r]
    return {n: int(c) for n, c, _ in rows}, {n: int(i) for n, _, i in rows}


def one_map(g, tile, layer, size, prepare, look=None):
    """Makes the map of a tile, reads it and the maps under it, drops it. -> ({name: count}, seconds, new error lines)."""
    errs, below = len(g.errors()), {}
    if prepare:
        prepare()
    t0 = time.time()
    m = g.call("jawa/world_tile_map_generate", _s=MAP_S, tile=tile, layer="" if layer == "Surface" else layer, sizeX=size, sizeZ=size)
    if m.get("mapId") is None:
        raise RuntimeError(str(m.get("message"))[:200])
    if m.get("wasAlreadyGenerated"):
        raise RuntimeError("the tile had a map already")
    s = time.time() - t0
    g.call("jawa/set_current_map", mapId=m["mapId"])
    seen, indoors = buildings(g)
    for way in filter(None, g.static("Below").split("|")):       # the maps under it: a stockpile, a lair
        for n, c in (r.split(":")[:2] for r in way.split("=", 1)[1].split(";") if r):
            seen[n] = seen.get(n, 0) + int(c)
            below[n] = below.get(n, 0) + int(c)
    new = g.errors()[errs:]
    if look:
        look()
    d = g.call("jawa/map_drop", notifyPlayer=False)
    if not d.get("success"):
        raise RuntimeError("the map was not dropped: %s" % d.get("message"))
    return seen, {"indoors": indoors, "below": below}, round(s, 1), new


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", required=True)
    ap.add_argument("--both", action="store_true")
    ap.add_argument("--off", action="store_true")
    ap.add_argument("--only", default="", help="words, comma-separated: the cases whose name holds one of them; =word: that name exactly")
    ap.add_argument("--size", type=int, default=250)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    r = ancient_litter.rule()
    kept, also = r["kept"], r["alsoLitter"]
    g = Game(a.game)
    st = g.call("jawa/map_info")
    if not st.get("success"):
        g.call("rimworld/start_debug_game_ready", _s=300, readiness="playable", timeoutMs=280000, pauseIfNeeded=True)
        st = g.call("jawa/map_info")
    if not st.get("success"):
        print("UNMEASURED: no colony: %s" % st.get("message"))
        return 2
    cases = [dict(kind="land", name=n, biome=b, hills=h, mutators=m, needs=k) for n, b, h, m, k in LAND + MARKS]
    cases += [dict(kind="site", name="site " + p, part=p, layer=y, faction=f, needs=k) for p, y, f, k in SITES]
    cases += [dict(kind="object", name="object " + o, object=o, needs=k) for o, k in OBJECTS]
    cases += [dict(kind="quest", name="quest " + q, quest=q, needs=k) for q, k in QUESTS]
    words = [w for w in a.only.split(",") if w]
    cases = [c for c in cases if not words or any(w[1:] == c["name"] if w[0] == "=" else w in c["name"] for w in words)]
    out = json.load(open(a.out)) if os.path.exists(a.out) else {}
    tile = {"Surface": st["tile"] + 300, "Orbit": 11}
    prior = g.switches()
    try:
        for c in cases:
            runs = [("before", False), ("after", True)] if a.both else [("after", True)]
            if a.off:
                runs = [("after", False)]
            for key, on in runs:
                try:
                    g.switch(on)
                    tile_now, layer, prepare = quest_site(g, c) if c["kind"] == "quest" else stage(g, c, tile)
                    c[key], c[key + "_where"], c[key + "_s"], new = one_map(g, tile_now, layer, a.size, prepare,
                        (lambda k=key: c.__setitem__(k + "_quest", quest_state(g, c["site"]))) if c["kind"] == "quest" else None)
                    c[key + "_errors"] = new
                except Exception as e:          # noqa: BLE001 - one case that fails says so and the rest run
                    c.setdefault("why", "%s: %s" % (key, str(e)[:240]))
                    c[key] = None
            was = c.get("before_errors", [])
            c["errors"] = sorted({e for e in c.get("after_errors", []) if e not in was})
            c["verdict"], c["reason"] = verdict(c, kept, also)
            b = sum(litter_on(c["before"], kept, also).values()) if c.get("before") else "-"
            n = sum(litter_on(c["after"], kept, also).values()) if c.get("after") is not None else "-"
            ours = {k: v for k, v in (c.get("after") or {}).items() if "Wreck" in k and k.startswith(("RM_", "RSW_", "RUT_"))}
            stay = {k: v for k, v in (c.get("after") or {}).items() if k in kept}
            print("%-10s %-48s before %-4s after %-4s ours %s kept %s %s" % (c["verdict"], c["name"], b, n, ours, stay, c["reason"]), flush=True)
            out[c["name"]] = c
            json.dump(out, open(a.out, "w"), indent=1)
    finally:
        g.put(prior)
    v = [c["verdict"] for c in cases]
    print("%d PASS, %d FAIL, %d UNMEASURED of %d" % (v.count("PASS"), v.count("FAIL"), v.count("UNMEASURED"), len(v)))
    return 1 if "FAIL" in v else 2 if "UNMEASURED" in v or not v else 0


def quest_sites(g):
    return [r.split(":") for r in g.static("QuestSites").split(";") if r]


def quest_state(g, site):
    return next((q[4] for q in quest_sites(g) if q[0] == site), "gone")


def quest_site(g, c):
    """Fires and accepts the quest. -> (the tile of its site, layer, None)."""
    had = {q[0] for q in quest_sites(g)}
    r = g.call("jawa/fire_quest", questDef=c["quest"], points=600, accept=True)
    new = [q for q in quest_sites(g) if q[0] not in had]
    if not new:
        raise RuntimeError("the quest made no site: %s" % str(r.get("message") or r)[:200])
    c["site"], c["parts"] = new[0][0], new[0][5]
    return int(new[0][1]), new[0][2], None


def stage(g, c, tile):
    """-> (tile, layer, what to do just before the map is made)."""
    if c["kind"] == "land":
        if c.get("tile") is None:
            c["tile"] = tile["Surface"]
            tile["Surface"] += 7
        t = c["tile"]

        def prepare():
            g.static("ClearTile", t, "Surface")
            g.call("jawa/world_tile_set", tiles=str(t), biome=c["biome"], temperature=15.0, rainfall=300.0, elevation=300.0, hilliness=c["hills"], swampiness=0.0)
            g.call("jawa/world_mutators_set", action="clear", tiles=str(t))
            if c["mutators"]:
                g.call("jawa/world_mutators_set", action="add", mutators=c["mutators"], tiles=str(t))
            g.call("jawa/world_commit")
            g.call("jawa/colony_found", tile=t, faction="Player")
        return t, "Surface", prepare
    layer = c.get("layer", "Orbit")
    if c.get("tile") is None:
        c["tile"] = tile[layer]
        tile[layer] += 7
    t = c["tile"]

    def prepare():
        g.static("ClearTile", t, layer)
        if layer == "Surface":
            g.call("jawa/world_tile_set", tiles=str(t), biome="RM_LongShade", temperature=15.0, rainfall=300.0, elevation=300.0, hilliness="Flat", swampiness=0.0)
            g.call("jawa/world_mutators_set", action="clear", tiles=str(t))
            g.call("jawa/world_commit")
        if c["kind"] == "site":
            said = g.static("MakeSite", c["part"], t, layer, c["faction"])
        else:
            said = g.static("MakeObject", c["object"], t, layer)
        if not said.startswith("ok"):
            raise RuntimeError(said)
    return t, layer, prepare


if __name__ == "__main__":
    sys.exit(main())
