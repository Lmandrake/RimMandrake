#!/usr/bin/env python3
"""DirectSun 0.1.0, Stage 2: write version/test_table.json from the locked design. No model, no game.

Item RIMMANDRAKE_DIRECTSUN_0_1_0_PREFLIGHT_LOCK_BARS_TEST_TABLE. The bar -> test map (BARS below) is this version's design
call, read from tree.json (each leaf's `sees`), scenes.json (`requirement`, `coverage_rest`) and record.json (each
inventory item's proof). Every row declares the files it reads in the form of replay/replay_directsun.py `KEYS` (the six
hub files plus the files its words name), never the mod and never a folder. A row whose code is not written yet is
`new: true`; the preflight (src/RimMandrake/rimflow/preflight.py) routes it to Stage 3.

Each bar also carries the flags that the maturation reader and the status page read (maturation._table_runnable,
maturation_now): `every_decider_runnable_today`, `offline_green_today`, `any_test_runnable_today` and `held`. A test
runs today only when it is written (not `new`) and, for an offline test, its command was run now and passed; a live
test runs today when its file and its entry are written; a look never runs today. A flag is never written true to pass
the reader. The run writes each offline test's `runs_today`; one run of a script serves every row that names it
(a C# case row passes when its `PASS <case>` line is in that run, the rule of `selftest_sun_heat.py --require`).

    python3 design/concepts/DirectSun/version/make_test_table.py [--dry-run] [--no-run]
--no-run measures nothing: every offline test reads UNMEASURED and no bar that it decides reads runnable.
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(HERE, "replay"))
import replay_directsun as RP  # noqa: E402  (CORE, KEYS: the one map of words to files)

CON = "design/concepts/DirectSun"
CB = "src/RimMandrake/CreatureBehaviors"
S = CB + "/Source/"
U = "src/RimMandrake/Utils/"
PROGRAM = S + "SelfTest/Program.cs"
CSPROJ = S + "SelfTest/RimMandrakeCreatureBehaviors.SunHeat.SelfTest.csproj"
SCENES_SCRIPT = CB + "/live_direct_sun_scenes.py"
SCRIPT_ITEM = "RIMMANDRAKE_SCRIPT_DIRECT_SUN_SCENES_EACH_WITH_ITS_FOIL"


def j(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return json.load(f)


def keyed(text, base):
    """CORE + base + the files KEYS maps the words of text to (the replay's own rule)."""
    reads = list(RP.CORE) + [b for b in base if b not in RP.CORE]
    for rx, files in RP.KEYS.items():
        if re.search(rx, text.lower()):
            reads += [f for f in files if f not in reads]
    return reads


def exists(rel):
    return os.path.exists(os.path.join(REPO, rel))


def entry_written(rel, entry):
    """The live scene's entry is written in its file (the rule of preflight.py entries_written)."""
    if not rel or not entry or not exists(rel):
        return False
    with open(os.path.join(REPO, rel), encoding="utf-8", errors="replace") as f:
        src = f.read()
    e = re.escape(entry)
    return bool(re.search(r"^\s*def %s\(|[\"']%s[\"']" % (e, e), src, re.M))


def case_written(name):
    with open(os.path.join(REPO, PROGRAM), encoding="utf-8") as f:
        return ('"%s"' % name) in f.read()


tree, scenes_doc, record = j(CON + "/tree.json"), j(CON + "/scenes.json"), j(CON + "/record.json")
LEAVES = {l["id"]: l for l in tree["leaves"]}
CHECKS = {c["id"]: c for c in tree["checks"]}
LOCKED = j(CON + "/version/locked_bars.json")["ids"]
T = {}

# ---- offline: the built selftests, each run whole ----
for tid, f, observes, extra in [
    ("T_SUN_HEAT", U + "selftest_sun_heat.py",
     "the C# SelfTest of Direct Sun: 55 x sin E, shadows h / tan E long, cover at every E, weather and the strength dial, "
     "glare, the patch graph and dash range, the sun path cost (selftest_sun_heat.py header)",
     [PROGRAM, CSPROJ, S + "RM_ShadePatchGraph.cs", S + "RM_MovingShadeMath.cs", S + "RM_AirHeat.cs",
      S + "RM_TidalSunGlowMath.cs", S + "RM_GlareBlind.cs", S + "RM_ShadeGear.cs"]),
    ("T_DIRECT_SUN", U + "selftest_direct_sun.py",
     "the defs half: every biome carries no sun field, no code names a heat kind, removed fields are stripped at load, "
     "hot air is a vanilla condition, the settings rows match the ruling, the decoy tarp reads as shade to shade "
     "seekers and cools no one",
     [CB + "/Patches/RM_DirectSun_LegacyFields.xml", CB + "/Patches/RM_DirectSun_WeatherSun.xml",
      # decoy (blind look LOOK-DirectSun-blind_round-1-ef6539): the false shade's home, its two seekers, the grid's
      # casting threshold and the tarp's def
      S + "RM_FalseShade.cs", S + "RM_JobGiver_WanderInShadeGrid.cs", S + "RM_ShadeHop.cs",
      "src/RimMandrake/EnvironmentalHazards/Defs/ThingDefs_Buildings/RM_DecoyShadeTarp.xml"]),
    ("T_PLANET_FIXED_SUN", U + "selftest_planet_fixed_sun.py",
     "the shipped geometry on fixed tiles: the sun's elevation and bearing held still, the sky glow a function of E alone",
     [S + "RM_PlanetSunGeometry.cs", S + "RM_TidalSunGlowMath.cs", S + "RM_MapComponent_PinnedSun.cs"]),
    ("T_TREE_CROWNS", U + "selftest_tree_crowns.py",
     "tree crowns: the crown disc's size from the drawn tree, slid hc x cot E down-sun; the giants' crown factors",
     [S + "RM_TreeCrownExtension.cs", S + "RM_TreeCrownPatches.cs", CB + "/Patches/RM_TreeCrowns_Giants.xml"]),
    ("T_SHADE_LESSONS", U + "selftest_shade_lessons.py",
     "the shade lessons: research of the parasol, the tent and the shade ideas learned by study",
     ["src/RimMandrake/EnvironmentalHazards/Source/RM_ShadeLessons.cs",
      "src/RimMandrake/EnvironmentalHazards/Defs/ResearchProjectDefs/RM_ShadeLessons_Research.xml",
      "src/RimMandrake/EnvironmentalHazards/Patches/RM_ShadeLessons_Sources.xml",
      # the selftest reads its design; a judge's room holds all code under src/, but a design only when declared
      "design/RimMandrake/shadecraft_lessons_design_2026-10-31.md"]),
]:
    reads = ([f] + extra) if tid == "T_SHADE_LESSONS" else keyed(observes, [f] + extra)
    T[tid] = dict(id=tid, kind="offline", stage="4-5", file=f, command="python3 " + f, observes=observes,
                  reads=reads, new=False, item=None)

# ---- offline: the tree's checks. A C# case runs alone through selftest_sun_heat.py --require "<case>" ----
CASE = {    # check id -> the Program.cs case that decides it (a new case is named by its check id)
    "C_no_biome_input": "direct sun: the model takes no biome input (same E, same offset and shade in every biome)",
    "C_cast_length": "direct sun: a shadow is h / tan E long; none beside a wall at E 85, about 4 h at E 14",
    "C_mountain_fake_map": "C_mountain_fake_map",
    "C_band_rebuild_equal": "C_band_rebuild_equal",
    "C_light_share": "C_light_share",
    "C_no_condition_lengthens": "C_no_condition_lengthens",
    "C_settings_defaults": "C_settings_defaults",
    "C_drawn_shade_vector": "drawn_shade_vector_points_where_the_grid_casts",
    "C_drawn_shade_lee": "drawn_shade_lee_equals_the_grid_at_every_cell_centre",
}
STEP = {"C_mountain_fake_map": "bundle_0_1_0.md step 1", "C_band_rebuild_equal": "bundle_0_1_0.md step 1",
        "C_light_share": "bundle_0_1_0.md step 1", "C_no_condition_lengthens": "bundle_0_1_0.md step 2",
        "C_settings_defaults": "bundle_0_1_0.md step 2"}
for cid, case in CASE.items():
    c = CHECKS[cid]
    built = case_written(case)
    T[cid] = dict(id=cid, kind="offline", stage="4-5", file=U + "selftest_sun_heat.py", case=case,
                  command='python3 %sselftest_sun_heat.py --require "%s"' % (U, case), observes=c["what"],
                  reads=keyed(c["what"], [U + "selftest_sun_heat.py", PROGRAM, CSPROJ]), new=not built,
                  item=None, owed_by=None if built else STEP.get(cid, "restore the C# selftest case"))
# Removed from the table (polish.md `record:` lines, RIMMANDRAKE_ROUTE_DIRECTSUN_VISIT_ONE_FAILURES_BACK, 2026-12-11):
# C_tick_cost and sc_same_numbers_every_biome. No bar needs either: C_tick_cost decides no bar (it only supported
# three), and sc_air_heat_not_cooled, T_DIRECT_SUN, C_no_biome_input and C_no_condition_lengthens decide
# one_rule_every_map without sc_same_numbers_every_biome. Each read PASS in visit 1, but its repair was not shown red.
# Also removed after the steward classed visit 1's rows: sc_forest_floor (a SITE line; sc_crown_disc_and_felling and
# T_TREE_CROWNS decide inv_tree_crowns and crowns_shade_ground) and sc_mountain_mined_and_unroofed (a HARNESS line;
# sc_mountain_bulk_and_height and C_mountain_fake_map decide inv_mountain_shade and mountain_long_shadow).
REMOVED = {"C_tick_cost", "sc_same_numbers_every_biome", "sc_forest_floor", "sc_mountain_mined_and_unroofed"}


def why_game(sc):
    for leaf in (sc.get("requirement") or []) + (sc.get("features") or []):
        w = (LEAVES.get(leaf, {}).get("sees") or {}).get("live_only_why")
        if w:
            return w
    return {
        "sc_sun_by_height": "Heatstroke is a vanilla hediff given to a live pawn by the felt temperature; the offline "
                            "cases prove the offset, not that a colonist in the open is struck and one under a roof is not.",
        "sc_sun_stands_still": "the sun's height and the sky glow over game hours are read on a loaded map with a "
                               "running clock; the offline test proves the geometry on fixed tiles only.",
        "sc_sand_glare": "the glare hediff grows on a live pawn over ticks on a real terrain grid; the offline cases "
                         "prove the numbers, not that the hediff is given.",
        "sc_air_heat_not_cooled": "air heat is a vanilla GameCondition on a live map; only the loaded game sums it "
                                  "with the sun's offset.",
    }.get(sc["id"], "")


# ---- live: one row per scene of scenes.json (an exploration scene is not an acceptance test) ----
for sc in scenes_doc["scenes"]:
    if sc.get("kind") == "exploration" or sc["id"] in REMOVED:
        continue
    f, entry = sc["entry_point"].split("::")
    text = json.dumps(sc)
    w = why_game(sc)
    T[sc["id"]] = dict(id=sc["id"], kind="live_minimal", stage="6", file=f, entry=entry,
                       command="bridge: %s %s" % (f, entry), observes=str(sc.get("expect", "")),
                       reads=keyed(text, [f]), new=not exists(f), item=sc.get("entry_point_item"),
                       entry_written=entry_written(f, entry),
                       hold=sc.get("hold"), why_game=w, cheaper_why=w)
# his look: the greatbole's drawn crown shadow is his own experiment (inv_drawn_crown_shadow scope opened_by_owner)
T["sc_greatbole_review"] = dict(
    id="sc_greatbole_review", kind="look", stage="8", file=None, reads=[], command="owner look at his walk",
    observes="the greatbole's crown shadow drawn on the ground, beside the mountain band (review save "
             "CROWN_SHADOW_GREATBOLE_REVIEW)", new=False, item="RIMMANDRAKE_TRY_RENDERED_CROWN_SHADOW_ON_ONE_GIANT_TREE")
T["LOOK_STAGE8"] = dict(id="LOOK_STAGE8", kind="look", stage="8", file=None, reads=[], command="owner walk",
                        observes="the owner walks the mod", new=False, item=None)

# ---- bars: (id, decides, supports) ----
BARS = [
    ("inv_direct_sun_heat", ["sc_sun_by_height", "T_SUN_HEAT", "T_DIRECT_SUN"], ["sc_whole_mountain_camp"]),
    ("inv_fixed_sun", ["sc_sun_stands_still", "T_PLANET_FIXED_SUN"], []),
    ("inv_cover", ["sc_cover_at_two_heights"], ["T_SUN_HEAT"]),
    ("inv_wall_lee", ["sc_lee_of_solids", "C_cast_length"], ["T_SUN_HEAT"]),
    ("inv_standing_lee_casters", ["sc_lee_of_solids"], []),
    ("inv_tree_crowns", ["sc_crown_disc_and_felling", "T_TREE_CROWNS"], []),
    ("inv_shade_readable", ["sc_readouts_name_cause"], ["LOOK_STAGE8"]),
    ("inv_drawn_crown_shadow", ["sc_mountain_band_drawn", "sc_greatbole_review"], ["T_TREE_CROWNS"]),
    ("inv_mountain_shade", ["sc_mountain_bulk_and_height", "C_mountain_fake_map"],
     ["C_band_rebuild_equal"]),
    ("inv_air_heat", ["sc_air_heat_not_cooled", "T_DIRECT_SUN"], []),
    ("inv_moving_shade", ["sc_creature_lee_moves"], ["T_SUN_HEAT"]),
    ("inv_shade_hop", ["sc_animals_dash"], ["T_SUN_HEAT"]),
    ("inv_sand_glare", ["sc_sand_glare", "T_SUN_HEAT"], []),
    ("inv_mirage", ["sc_settings_each_off"], ["T_SUN_HEAT"]),
    ("inv_shade_haze", ["sc_settings_each_off", "C_no_condition_lengthens"], []),
    ("inv_sun_pathing", ["sc_colonist_shade_path"], ["T_SUN_HEAT"]),
    ("inv_decoy_tarp", ["sc_settings_each_off", "C_settings_defaults", "T_DIRECT_SUN"], []),
    ("inv_shade_lessons", ["T_SHADE_LESSONS"], ["sc_cover_at_two_heights"]),
    ("inv_sky_light", ["sc_sun_stands_still", "T_PLANET_FIXED_SUN"], []),
    ("inv_settings", ["sc_settings_each_off", "C_settings_defaults"], ["T_DIRECT_SUN"]),
    ("inv_legacy_strip", ["T_DIRECT_SUN"], []),
    ("inv_shade_takes_light", ["sc_crops_in_shade", "sc_panels_in_shade", "C_light_share"], []),
    ("sun_felt_by_height", ["sc_sun_by_height", "T_SUN_HEAT"], []),
    ("sun_stands_still", ["sc_sun_stands_still", "T_PLANET_FIXED_SUN"], []),
    ("cover_takes_sun", ["sc_cover_at_two_heights"], ["T_SUN_HEAT", "T_SHADE_LESSONS"]),
    ("solid_things_cast_lee", ["sc_lee_of_solids", "sc_creature_lee_moves", "C_cast_length"], []),
    ("crowns_shade_ground", ["sc_crown_disc_and_felling", "T_TREE_CROWNS"], []),
    ("mountain_long_shadow", ["sc_mountain_bulk_and_height",
                              "sc_band_takes_heat_and_light", "C_mountain_fake_map", "C_band_rebuild_equal"],
     []),
    ("mountain_band_drawn", ["sc_mountain_band_drawn", "sc_band_takes_heat_and_light"], ["LOOK_STAGE8"]),
    ("shade_takes_light", ["sc_crops_in_shade", "sc_panels_in_shade", "sc_band_takes_heat_and_light", "C_light_share"],
     []),
    ("shade_readable", ["sc_readouts_name_cause"], ["LOOK_STAGE8"]),
    ("animals_dash_shade", ["sc_animals_dash"], ["T_SUN_HEAT"]),
    ("colonists_keep_to_shade", ["sc_colonist_shade_path"], ["T_SUN_HEAT"]),
    ("sand_glare", ["sc_sand_glare", "T_SUN_HEAT"], []),
    ("one_rule_every_map", ["sc_air_heat_not_cooled", "T_DIRECT_SUN",
                            "C_no_biome_input", "C_no_condition_lengthens"], []),
    ("switches_off_cleanly", ["sc_settings_each_off", "C_settings_defaults"], ["T_DIRECT_SUN"]),
    ("whole_camp_under_the_mountain", ["sc_whole_mountain_camp"], ["LOOK_STAGE8"]),
    ("drawn_shade_is_real_shade", ["sc_drawn_shade", "C_drawn_shade_vector", "C_drawn_shade_lee"],
     ["T_PLANET_FIXED_SUN", "LOOK_STAGE8"]),
]
ORDER = {"4-5": 1, "6": 2, "8": 3}
BARS_BASE = []
for bid, dec, sup in BARS:
    src = "tree" if bid in LEAVES else "record"
    BARS_BASE.append(dict(id=bid, source=src + ".json", kind=("live" if LEAVES[bid].get("live_only") else "offline_first")
                          if src == "tree" else "inventory",
                          proves_at=max((T[d]["stage"] for d in dec), key=lambda s: ORDER[s]), decides=dec, supports=sup,
                          offline_decides=[d for d in dec if T[d]["kind"] == "offline"]))
BARS_BASE.sort(key=lambda b: LOCKED.index(b["id"]) if b["id"] in LOCKED else len(LOCKED))

UNMEASURED = {"ran": False, "result": "UNMEASURED", "why": "not run by this make (--no-run)"}


def finish(measure):
    """-> the table. measure(test) -> {"ran", "rc", "result", ...} for each offline test that is written; a test that is
    not written yet is `ran: False` and is owed to the offline build. Nothing here reads the table's own claims."""
    tests = json.loads(json.dumps(T))
    for t in tests.values():
        if t["kind"] == "offline":
            t["runs_today"] = ({"ran": False, "result": "NOT WRITTEN", "why": "not written yet: owed to the offline build (%s)"
                                % (t.get("owed_by") or t.get("item"))} if t["new"] else dict(measure(t)))
        elif t["kind"].startswith("live"):
            t["runs_today"] = {"ran": False, "entry_written": t["entry_written"],
                               "why": "Stage 6 game test; today only its file and entry are looked for"}

    def runnable(tid):
        t = tests[tid]
        if t["kind"] == "offline":
            return not t["new"] and bool(t["runs_today"].get("ran")) and t["runs_today"].get("result") == "PASS"
        if t["kind"].startswith("live"):
            return not t["new"] and bool(t["entry_written"])
        return False                    # a look is his: nothing runs it today

    bars = []
    for b in BARS_BASE:
        b = dict(b)
        b["held"] = []                  # no validation_holding file or owner-look row names DirectSun
        b["offline_green_today"] = bool(b["offline_decides"]) and all(runnable(d) for d in b["offline_decides"])
        b["every_decider_runnable_today"] = all(runnable(d) for d in b["decides"])
        b["any_test_runnable_today"] = any(runnable(x) for x in b["decides"] + b["supports"])
        bars.append(b)
    return dict(mod="DirectSun", version="0.1.0", made=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                made_by=CON + "/version/make_test_table.py (no model)",
                stages={"4-5": "offline", "6": "in game", "8": "his walk"},
                rule="a bar passes when every test in decides passes; supports adds evidence and decides nothing; "
                     "proves_at is the highest stage among the deciders",
                reads_rule="each row reads the six hub files (replay_directsun.CORE) plus the files that its words name "
                           "(replay_directsun.KEYS) and its own file; no row declares the mod or a folder",
                held_statements=[], tests=tests, bars=bars)


def measure_offline():
    """-> measure(test): run each distinct script once; every row that names it reads the same run."""
    runs = {}

    def run(rel):
        if rel not in runs:
            t0 = time.time()
            try:
                p = subprocess.run(["python3", rel], cwd=REPO, capture_output=True, text=True, timeout=3000)
                out, rc = (p.stdout or "") + (p.stderr or ""), p.returncode
            except subprocess.TimeoutExpired:
                out, rc = "", None
            runs[rel] = (out, rc, round(time.time() - t0, 1))
            print("ran %s rc=%s %s s" % (rel, rc, runs[rel][2]), flush=True)
        return runs[rel]

    def measure(t):
        out, rc, secs = run(t["file"])
        lines = [l for l in out.splitlines() if l.strip()]
        res = {"ran": True, "rc": rc, "seconds": secs, "last": lines[-1][:200] if lines else "",
               "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        if rc is None:
            res["result"] = "UNMEASURED"
        elif t.get("case"):
            res["result"] = "PASS" if rc == 0 and re.search(r"^PASS %s$" % re.escape(t["case"]), out, re.M) else "FAIL"
        else:
            res["result"] = "PASS" if rc == 0 else "FAIL"
        return res
    return measure


out = finish(lambda t: dict(UNMEASURED))     # nothing measured; main() measures

if __name__ == "__main__":
    if "--dry-run" in sys.argv:
        print("%d tests, %d bars (dry run, nothing written)" % (len(T), len(out["bars"])))
    else:
        if "--no-run" not in sys.argv:
            out = finish(measure_offline())
        with open(os.path.join(REPO, CON, "version", "test_table.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(out, indent=1) + "\n")
        n = sum(1 for b in out["bars"] if b["every_decider_runnable_today"])
        print("wrote %s/version/test_table.json: %d tests, %d bars, %d runnable today, %d not" % (
            CON, len(T), len(out["bars"]), n, len(out["bars"]) - n))
