#!/usr/bin/env python3
"""selftest_wildbiomes_evictions_moved.py -- the eviction generator canonicalizes moved RSW_ names, and
neither the shipped evictions file nor the rosters still name a creature the SWB->RM moves renamed.

Offline, no capture needed: reads design/Jawa/fauna/rehome_names.xml, the shipped evictions XML and roster JSONs."""
import glob
import json
import os
import re
import sys
import subprocess
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "design", "Jawa", "fauna"))
import biome_wildbiomes_evictions as E  # noqa: E402

FAILS = []
CASES = 0


def check(cond, what):
    global CASES
    CASES += 1
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)




def _existing_check(relative, label):
    result = subprocess.run([sys.executable, os.path.join(E.REPO, relative)],
                            cwd=E.REPO, capture_output=True, text=True)
    check(result.returncode == 0, label + ("" if result.returncode == 0 else ": " + (result.stdout + result.stderr)[-1200:]))


def t_offline_history_survives_runtime_alias_removal():
    global mv, mvk
    mv = E.moved_names()
    check(mv.get("RSW_Ikee") == "RM_Ikee", "alias map: RSW_Ikee -> RM_Ikee")
    check(mv.get("Corpse_RSW_Baseopsis") == "Corpse_RM_Baseopsis", "alias map: corpse names too")
    check("RSW_Tellurox" not in mv, "ThingDef map holds no PawnKind-only alias (RSW_Tellurox)")
    mvk = E.moved_names(("ThingDef", "PawnKindDef"))
    check(mvk.get("RSW_Tellurox") == "RM_Tellurox",
          "kind map: PawnKind-only rename RSW_Tellurox -> RM_Tellurox")
    check(mvk.get("RSW_TelluroxRace") == "RM_TelluroxRace", "kind map keeps ThingDef aliases")
    check(len(mv) >= 40, "alias map reads the whole file (%d entries)" % len(mv))

    xml = os.path.join(E.REPO, "src", "RimUtinni", "UtinniPatches", "Patches", "BiomeCastEvictions_WildBiomes.xml")
    txt = open(xml, encoding="utf-8").read()
    named = set(re.findall(r'defName="([^"]+)"', txt))
    stale = sorted(n for n in named if n in mv)
    check(not stale, "evictions file names no moved (old) def: %s" % stale[:5])

    bad = []
    for fp in glob.glob(os.path.join(E.ROSTERS, "*.json")):
        for f in (json.load(open(fp, encoding="utf-8")).get("fauna") or []):
            if f.get("def") in mvk:
                bad.append((os.path.basename(fp), f["def"]))
    check(not bad, "rosters name no moved (old) def: %s" % bad[:5])


def t_runtime_compatibility_stays_with_its_target_home():
    # The generator reads the offline record, never compatibility owned by a runtime mod.
    record = ET.parse(E.REHOME_NAMES).getroot()
    check(record.tag == "RehomeNames", "offline rename record is not a runtime Def")
    for home in sorted({m.findtext("targetHome") for m in record.findall("move")} - {"LeaningScrub"}):
        path = os.path.join(E.REPO, "src", "RimMandrake", home, "Defs", "Misc", "RM_" + home + "Rehome_Aliases.xml")
        rows = {(r.findtext("from"), r.findtext("to"), r.findtext("defType"))
                for r in ET.parse(path).getroot().findall(".//aliases/li")}
        expected = {(r.findtext("from"), r.findtext("to"), r.findtext("defType"))
                    for r in record.findall("move") if r.findtext("targetHome") == home}
        check(rows == expected, "existing runtime compatibility stays with target home " + home)
        about = ET.parse(os.path.join(E.REPO, "src", "RimMandrake", home, "About", "About.xml")).getroot()
        dependencies = {row.findtext("packageId") for row in about.findall("modDependencies/li")}
        load_after = {row.text for row in about.findall("loadAfter/li")}
        check("mandrake.rm.environmentalhazards" in dependencies and "mandrake.rm.environmentalhazards" in load_after,
              "runtime alias owner loads its engine first " + home)
    _existing_check("src/RimStarWars/SWBestiary/selftest_swb_twins_dedupe.py",
                    "positive Stillsand/SWB twin compatibility remains valid")


def t_scrub_removal_does_not_become_relocation():
    _existing_check("src/RimMandrake/LeaningScrub/selftest_stage3_removals.py",
                    "runtime aliases do not relocate removed Scrub compatibility")


def t_typed_moves_have_one_answer():
    original = E.REHOME_NAMES
    with tempfile.TemporaryDirectory() as temporary:
        try:
            E.REHOME_NAMES = os.path.join(temporary, "moves.xml")
            with open(E.REHOME_NAMES, "w") as stream:
                stream.write("<RehomeNames><move><from>old</from><to>one</to><defType>ThingDef</defType></move>"
                             "<move><from>old</from><to>two</to><defType>ThingDef</defType></move></RehomeNames>")
            try:
                E.moved_names()
                check(False, "conflicting selected moves fail explicitly")
            except ValueError:
                check(True, "conflicting selected moves fail explicitly")
            with open(E.REHOME_NAMES, "w") as stream:
                stream.write("<Defs/>")
            try:
                E.moved_names()
                check(False, "wrong or empty offline schema fails explicitly")
            except ValueError:
                check(True, "wrong or empty offline schema fails explicitly")
            os.unlink(E.REHOME_NAMES)
            try:
                E.moved_names()
                check(False, "missing offline record fails explicitly")
            except FileNotFoundError:
                check(True, "missing offline record fails explicitly")
        finally:
            E.REHOME_NAMES = original
    check(E.moved_names() == mv, "fault probes leave the historical input unchanged")


def main():
    t_offline_history_survives_runtime_alias_removal()
    t_runtime_compatibility_stays_with_its_target_home()
    t_scrub_removal_does_not_become_relocation()
    t_typed_moves_have_one_answer()
    print("worst=%d faults; limit=0; cases=%d" % (len(FAILS), CASES))
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
