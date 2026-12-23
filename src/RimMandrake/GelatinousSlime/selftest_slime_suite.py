#!/usr/bin/env python3
"""Offline proof that every GelatinousSlime check can FAIL (and passes on the clean mock).
Runs the suite under the northstar_driver mock once clean and once per injected fault
(NS_SLIME_MOCK_BREAK, see northstar_mock.py); each fault must turn its named component non-PASS.
    python3 src/RimMandrake/GelatinousSlime/selftest_slime_suite.py"""
# selftest temp containment (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit — this
# test used to leave its temp dirs behind in the seat TMPDIR on every run.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_slime_suite_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLI = os.path.join(ROOT, "src", "RimMandrake", "Utils", "northstar_driver", "cli.py")
PLAN = os.path.join(HERE, "northstar_plan.py")

# fault -> components that must NOT pass
CASES = {
    "nodef:ThingDef/RM_RawSlime": ["all_defs_resolve"],
    "notag": ["terrain_tagged"],
    "noflight": ["dwommo_flight_def"],
    "nodef:RecipeDef/RM_Render_TwistedMeat": ["pit_solvent_defs"],
    "nodef:RecipeDef/RM_Render_Ambrosyx": ["pit_solvent_defs"],
    "nodef:ThingDef/RM_Meal_SlimeAmbrosyx": ["pit_solvent_defs"],
    "nodef:ThingDef/RM_TitanoslimeChunk": ["seal_breach_defs"],
    "nodef:ThingDef/RM_Proj_TitanoslimeChunk": ["chunk_bomb_defs"],
    "nodef:ThingDef/RM_ArchiveVat": ["archive_resurrection_defs"],
    "nodry": ["drying_biomes_tagged"],
    "nostep": ["visitor_genstep_registered"],
    "nofarmstep": ["farm_ruins_genstep_registered"],
    "defaultswrong": ["settings_defaults"],
    "noexpose": ["exposure_applies_on_slime"],
    "growfast": ["growth_rate_on_slime"],
    "nolaw2": ["stage3_ends_panic_law2"],
    "noalert": ["standing_alert_lists_pawn"],
    "nodissolve": ["returned_to_the_flow"],
    "nosmear": ["returned_to_the_flow"],
    "antidote_noop": ["antidote_clears_film_and_poisons"],
    "antidote_nocost": ["antidote_clears_film_and_poisons"],
    "eat_nocure": ["raw_slime_cures_poison_and_charges_fee"],
    "eat_nofee": ["raw_slime_cures_poison_and_charges_fee"],
    "nomarkedcost": ["marked_colonist_is_liked_less"],
    "noseeker": ["blank_seeker_reports_unprimed"],
    "noweather": ["slime_rain_can_fall"],
    "noclamp": ["stage_roll_spreads"],
    "noshed": ["sheds_when_cut"],
    "shedignore": ["does_not_shed_when_setting_off"],
    "noload": ["seeker_loads_without_the_dialog"],
    "noswap": ["extract_job_swaps_to_a_loaded_seeker"],
    "slowclock": ["injection_marks_starts_fast_clock_and_antidote_wins_the_race"],
    "noreek": ["injection_marks_starts_fast_clock_and_antidote_wins_the_race"],
    "nocharm": ["injection_marks_starts_fast_clock_and_antidote_wins_the_race"],
    "offignored": ["slimification_off_reverses_the_injected_clock"],
}


def run(env_extra):
    out = os.path.join(tempfile.mkdtemp(prefix="gs_"), "r.json")
    env = dict(os.environ, **env_extra)
    subprocess.run([sys.executable, CLI, "run", "--mock", "--mod", "GelatinousSlime", "--plan", PLAN,
                    "--mock-skip-site", "--out", out], env=env, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, check=False)
    with open(out) as f:
        return {c["name"]: c["verdict"] for c in json.load(f)["components"]}


def pit_solvent_planted():
    """GELATINOUSSLIME_PIT_SOLVENT_1: the offline checks pass on the shipped XML + PitSolvent.cs and go red on
    each planted defect (the ambrosyx dish turned back into a drug, the recipe dropped from the toggle list)."""
    import xml.etree.ElementTree as ET
    sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
    sys.path.insert(0, HERE)
    import validation as v
    xp = os.path.join(HERE, "Defs", "ThingDefs_Buildings", "SlimePitSolvent.xml")
    xml = open(xp, encoding="utf-8").read()
    cs = open(os.path.join(HERE, "Source", "PitSolvent.cs"), encoding="utf-8").read()
    out = []
    clean = v.pit_solvent_findings(ET.fromstring(xml), cs)
    if clean:
        out.append("pit_solvent_findings not clean on the shipped files: %s" % clean)
    dish = "<defName>RM_Meal_SlimeAmbrosyx</defName>"
    plants = {
        "dish drugCategory": (xml.replace(dish, dish + "<ingestible><drugCategory>Social</drugCategory></ingestible>"), cs),
        "dish CompProperties_Drug": (xml.replace(dish, dish + '<comps><li Class="CompProperties_Drug"><chemical>Ambrosia</chemical></li></comps>'), cs),
        "dish outcomeDoers": (xml.replace(dish, dish + "<ingestible><outcomeDoers><li/></outcomeDoers></ingestible>"), cs),
        "recipe off the toggle": (xml, cs.replace(', "RM_Render_Ambrosyx"', "")),
        "wrong input": (xml.replace("<li>RM_AmbrosyxShroom</li>", "<li>RawFungus</li>", 1), cs),
    }
    for what, (x, c) in plants.items():
        if x == xml and c == cs:
            out.append("planted defect %r did not change anything (selftest is stale)" % what)
        elif not v.pit_solvent_findings(ET.fromstring(x), c):
            out.append("planted defect %r did not turn pit_solvent_findings red" % what)
    return out


def single_stage2_titan_unmeasured():
    """Regression: when only 1 of 16 titanoslimes rolls stage >= 2, does_not_shed_when_setting_off
    must record UNMEASURED ('no second target') rather than reusing the already-cut target."""
    for p in (os.path.join(ROOT, "src", "RimMandrake", "Utils"),
              os.path.join(ROOT, "src", "RimMandrake", "Utils", "modcheck"), HERE):
        if p not in sys.path:
            sys.path.insert(0, p)
    import validation as v
    from suite import TestContext

    class OneStage2Session(object):
        def __init__(self):
            self.n = 0
            self.titans = 0
            self.pawns = {}
            self.settings = {"titanoslimeMaxStage": "5", "titanoslimeSheds": "True"}

        def track(self, *a, **k):
            pass

        def call(self, tool, **p):
            if tool == "jawa/get_terrain_batch":
                x = int(str(p["rects"]).split(",")[0])
                return {"success": True, "distinctTerrains": [v.SLIME_TERRAIN if x < 100 else "Concrete"]}
            if tool == "jawa/mod_settings_field":
                k = p["field"]
                if p.get("action") == "set":
                    self.settings[k] = str(p["value"])
                return {"success": True, "value": self.settings[k]}
            if tool == "jawa/spawn_pawn":
                self.n += 1
                pid = "P%d" % self.n
                st = 1 if self.titans == 0 else 0  # only the first titanoslime rolls stage 2
                self.titans += 1
                st = min(st, int(float(self.settings["titanoslimeMaxStage"])) - 1)
                self.pawns[pid] = {"id": pid, "kind": p["kindDef"], "stage": st}
                return {"success": True, "pawns": [{"id": pid}]}
            if tool == "jawa/inspect_string":
                pw = self.pawns[p["thingIds"]]
                return {"success": True, "things": [{"id": pw["id"], "inspect": ["Stage %d of 5 - titanoslime" % (pw["stage"] + 1)]}]}
            if tool == "jawa/damage":
                pw = self.pawns[p["thingId"]]
                # Shedding drops the titanoslime back to stage 1; a broken titanoslimeSheds=False
                # then sheds nothing on the reused stage-1 target and would falsely PASS.
                if pw["stage"] >= 1:
                    pw["stage"] = 0
                    self.n += 1
                    gid = "G%d" % self.n
                    self.pawns[gid] = {"id": gid, "kind": "RM_Gelatid", "stage": 0}
                return {"success": True}
            if tool == "jawa/list_pawns":
                return {"success": True, "pawns": [{"id": x["id"], "kind": x["kind"], "dead": False} for x in self.pawns.values()]}
            return {"success": True}

    t = TestContext(OneStage2Session(), anchor=(100, 100))
    v.titanoslime(t)
    by_name = {c.name: (c.verdict, c.detail) for c in t.components}
    out = []
    if by_name.get("stage_roll_spreads", ("",))[0] != "PASS":
        out.append("single-stage2 test setup: stage_roll_spreads %r" % (by_name.get("stage_roll_spreads"),))
    if by_name.get("sheds_when_cut", ("",))[0] != "PASS":
        out.append("single-stage2 test setup: sheds_when_cut %r" % (by_name.get("sheds_when_cut"),))
    off = by_name.get("does_not_shed_when_setting_off", ("MISSING", ""))
    if off[0] != "UNMEASURED" or "no second target" not in off[1]:
        out.append("single stage>=2 titanoslime did not yield UNMEASURED ('no second target'): got %r" % (off,))
    return out


def main():
    bad = []
    clean = run({"NS_SLIME_MOCK_BREAK": ""})
    n = len(clean)
    nonpass = {k: v for k, v in clean.items() if not v.startswith("PASS")}
    if n < 31 or set(nonpass) != {"drying_biome_decays"}:
        bad.append("clean run: %d components, non-pass %s (expected only drying_biome_decays UNMEASURED)" % (n, nonpass))
    dry = run({"NS_SLIME_MOCK_BIOME": "Desert"})
    if not dry.get("drying_biome_decays", "").startswith("PASS") or any(
            v == "FAIL" for v in dry.values()):
        bad.append("Desert run: %s" % {k: v for k, v in dry.items() if not v.startswith("PASS")})
    bp = os.path.join(tempfile.mkdtemp(prefix="gs_"), "bad.xml")
    with open(bp, "w") as f:
        f.write('<Patch><Operation Class="PatchOperationRemove" MayRequire="x"><xpath>/Defs/BiomeDef[defName="RM_GelatinousSlime"]/baseWeatherCommonalities/Rain</xpath></Operation></Patch>')
    got = run({"NS_SLIME_MOCK_BREAK": "", "NS_SLIME_RAIN_PATCH": bp})
    if got.get("campaign_rain_strip_patch", "MISSING").startswith("PASS"):
        bad.append("broken rain-strip patch did not turn campaign_rain_strip_patch red")
    leak = os.path.join(tempfile.mkdtemp(prefix="gs_"), "Defs")
    os.makedirs(leak)
    with open(os.path.join(leak, "x.xml"), "w") as f:
        f.write("<Defs><GeneDef><label>wookiee hide</label></GeneDef></Defs>")
    got = run({"NS_SLIME_MOCK_BREAK": "", "NS_SLIME_LEAK_DIR": os.path.dirname(leak)})
    if got.get("free_tier_text_leak", "MISSING").startswith("PASS"):
        bad.append("canon term in a scanned dir did not turn free_tier_text_leak red")
    for fault, comps in CASES.items():
        got = run({"NS_SLIME_MOCK_BREAK": fault})
        for c in comps:
            if got.get(c, "MISSING").startswith("PASS"):
                bad.append("fault %s did not turn %s red (%s)" % (fault, c, got.get(c, "MISSING")))
    bad += pit_solvent_planted()
    bad += single_stage2_titan_unmeasured()
    # defs/patches vs C# (Approach B lint; the kernel fuzz is selftest_gelatinousslime_fuzz.py, which needs dotnet.exe)
    lint = subprocess.run([sys.executable, os.path.join(ROOT, "src", "RimMandrake", "Utils", "lint_gelatinousslime_defs.py"), "--quiet"], capture_output=True, text=True)
    if lint.returncode != 0 or " 0 ERROR" not in lint.stdout:
        bad.append("def lint (lint_gelatinousslime_defs.py) has errors: " + (lint.stdout + lint.stderr)[-400:])
    # Regression (GELATINOUSSLIME_SEEKER_MARK_FAILS_1): with the Utinni gene layer absent SlimeDefs.TheReek is null and
    # a rider-less seeker (RiderGene null) compared equal to it, doubling the mark. The call must null-guard.
    gs = open(os.path.join(ROOT, "src", "RimMandrake", "GelatinousSlime", "Source", "GeneSeeker.cs"), encoding="utf-8").read()
    if "comp.RiderGene == SlimeDefs.TheReek" in gs.replace("SlimeDefs.TheReek != null && comp.RiderGene == SlimeDefs.TheReek", ""):
        bad.append("GeneSeeker.cs compares comp.RiderGene to SlimeDefs.TheReek without a null guard")
    print("selftest_slime_suite: %d components clean, %d faults, %d problem(s)" % (n, len(CASES), len(bad)))
    for b in bad:
        print("  FAIL " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
