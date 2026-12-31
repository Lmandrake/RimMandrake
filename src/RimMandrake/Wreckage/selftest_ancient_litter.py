#!/usr/bin/env python3
"""Offline proof: the rule that keeps the base game's "ancient" scenery off our maps is whole, and nothing of ours lays any.

    python3 src/RimMandrake/Wreckage/selftest_ancient_litter.py          exit 0 every row holds, 1 one does not
                                                                         (a machine with no game Data: 1, and it says UNMEASURED)
Rows:
  * every kept object is a building of the game with Ancient in its name, on the list once, with a reason;
  * every step that the rule skips is a gen step of the game, and every mark that it gives salvage is a tile mark of the game;
  * each salvage step is ours, and so is each wreck that the sweep puts where the biome has no wreck field of its own;
  * no gen step of the game with "Ancient" or "Junk" in its name lays only scenery and still runs;
  * no template, def, patch or code file of ours names a swept object, but for the files in NAMES_ONLY, each with its reason;
  * the live proof's verdict: red for one swept object, for a new error line, for a lost story object and for a quest that ends
    otherwise; UNMEASURED for a map that did not come; green for a map with kept objects only.
Each row that looks for something first finds a planted one.
"""
import collections
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import ancient_litter as al  # noqa: E402
import prove_no_ancient_litter_live as proof  # noqa: E402

# Files that name a swept object and lay none.
NAMES_ONLY = {
    "RimMandrake/Ignition/Patches/RM_Ignition_FireKinds.xml": "says how each thing burns, for a player who turns the old scenery on",
    "RimMandrake/Inhabited/Defs/MapGeneratorDefs/MapGeneratorDefs_InhabitedSettlement.xml": "AncientPipelineSection is a gen step here, and the rule skips it",
    "RimMandrake/Stillsand/Patches/RM_GiantSkeletons_Wiring.xml": "AncientPipelineSection and AncientExostriderRemains are gen steps here: it keeps them out",
    "RimUtinni/FallLineArrivals/Defs/GenStepDefs/RUT_FallLine_NoOldJunk.xml": "AncientPipelineSection and AncientExostriderRemains are gen steps here: it keeps them out",
    "RimMandrake/Scarlands/Defs/ChoirDefs/RM_GeigerChoirDef.xml": "says what clicks near a wreck, for a player who turns the old scenery on",
    "RimStarWars/GizkaStowaway/Source/RSW_GizkaHarmonyPatches.cs": "says where a gizka may hide, for a player who turns the old scenery on",
    "RimUtinni/UtinniPatches/Source/AmbientShrineGuardians.cs": "lays the barrels of the sealed ancient danger as the game does; the danger is off, and the sweep takes them",
}
FAILS = []


def row(name, ok, detail=""):
    print("%s  %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else ": %s" % (detail,)))
    if not ok:
        FAILS.append(name)


def names_in(text, path, litter):
    """The swept objects that a file of ours names, outside comments and picture paths."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S) if path.endswith(".xml") else re.sub(r"//.*", "", text) if path.endswith(".cs") else text
    return collections.Counter(w for w in re.findall(r"(?<![\w/])\w+(?![\w/])", text) if w in litter)


def our_files():
    for tier in ("RimMandrake", "RimStarWars", "RimUtinni"):
        for kind in ("Defs/**/*.xml", "Patches/**/*.xml", "Templates/*.txt", "Source/**/*.cs"):
            for f in glob.glob(os.path.join(SRC, tier, "*", kind), recursive=True):
                rel = os.path.relpath(f, SRC).replace(os.sep, "/")
                if "/SelfTest/" not in rel and "/obj/" not in rel and not rel.startswith("RimMandrake/Wreckage/"):
                    yield rel, f


def lays(step):
    """The things that a scatter step of the game names in its tables."""
    out = {e.text.strip() for e in step.iter() if e.tag in ("thingDef", "spawnAtCenter") and e.text}
    return out | {c.tag for t in step.iter("things") for c in t if c.tag != "li"}


def main():
    root = al.data_root()
    if root is None:
        print("UNMEASURED: the game's Data folder is not on this machine (%s)" % (al.ROOTS,))
        return 1
    game, r = al.Game(root), al.rule()
    built, litter = set(game.buildings()), set(al.litter(root, r, game))
    row("the game's own files were read (%d buildings, %d swept, %d kept)" % (len(built), len(litter), len(r["kept"])),
        len(built) > 500 and "AncientPipelineSection" in litter and "Wall" in built and "Wall" not in litter)

    wrong = [n for n, why in r["kept"].items() if n not in built or "Ancient" not in n or not why]
    text = open(al.RULE, encoding="utf-8").read()
    wrong += [n for n in r["kept"] if text.count("<thing>%s</thing>" % n) != 1]
    row("every kept object is an Ancient building of the game, named once, with a reason", not wrong, wrong)
    row("every row of alsoLitter and relicThings is a building of the game", set(r["alsoLitter"] + r["relicThings"]) <= built)

    named = r["skipSteps"] + r["dangerSteps"] + r["wallSteps"] + r["relicSteps"]
    row("every skipped step (%d) is a gen step of the game" % len(named), set(named) <= set(game.steps), sorted(set(named) - set(game.steps)))
    row("every mark that gets salvage is a tile mark of the game", set(r["salvagePlaces"]) <= set(game.mutators))
    ours = {d.findtext("defName") for f in glob.glob(os.path.join(HERE, "Defs", "MapGeneration", "*.xml")) for d in ET.parse(f).getroot()}
    row("every salvage step is ours", set(r["salvagePlaces"].values()) <= ours, set(r["salvagePlaces"].values()) - ours)

    ours = {(d.findtext("defName") or "").strip() for rel, f in our_files() if rel.endswith(".xml") for d in ET.parse(f).getroot().iter("ThingDef")}
    lists = {d.findtext("defName"): d for d in ET.parse(os.path.join(HERE, "Defs", "RM_WreckListDefs", "RM_WreckLists.xml")).getroot()}
    any_land = {e.tag for e in lists["RM_WreckList_AnyLand"].find("wrecks")}
    row("every wreck of the list for any land (%d) is a def of ours" % len(any_land), len(any_land) > 3 and any_land <= ours, sorted(any_land - ours))

    left = {n: sorted(lays(s)) for n, s in game.steps.items() if n not in named and lays(s) and lays(s) <= litter}
    row("no other gen step of the game lays nothing but swept objects", not left, left)
    row("  it sees one", lays(game.steps["AncientPipelineSection"]) <= litter and lays(game.steps["AncientPipelineSection"]))

    sweep = litter - set(r["relicThings"])      # a switch brings the dead exostrider back, so its picture and words stay
    found = {rel: names_in(open(f, encoding="utf-8", errors="replace").read(), rel, sweep if rel.endswith(".xml") else litter) for rel, f in our_files()}
    found = {rel: dict(c) for rel, c in found.items() if c}
    new = {rel: c for rel, c in found.items() if rel not in NAMES_ONLY}
    row("no file of ours lays a swept object", not new, new)
    row("every NAMES_ONLY file still names one", set(NAMES_ONLY) <= set(found), sorted(set(NAMES_ONLY) - set(found)))
    row("  a planted template line is seen, a picture path and a comment are not",
        names_in("THING\tAncientPodCar\t1\t1\t0\t-", "x.txt", litter) == {"AncientPodCar": 1}
        and not names_in("<!-- AncientPodCar --><texPath>Things/Building/Ruins/AncientPodCar</texPath>", "x.xml", litter))
    row("  a planted name of alsoLitter without the word Ancient is seen",
        names_in("THING\tRustedThing\t1\t1\t0\t-", "x.txt", {"RustedThing"}) == {"RustedThing": 1}
        and not names_in("<!-- RustedThing --><texPath>Things/RustedThing</texPath>", "x.xml", {"RustedThing"}))

    kept, also = r["kept"], r["alsoLitter"]
    clean = {"Wall": 40, "AncientHatch": 1, "RM_AncientBloodRainVent": 1}
    cases = [("a clean map with kept objects", {"after": clean, "needs": "AncientHatch"}, "PASS"),
             ("one swept object", {"after": dict(clean, AncientPipelineSection=1)}, "FAIL"),
             ("a new error line", {"after": clean, "errors": ["boom"]}, "FAIL"),
             ("a lost story object", {"after": {"Wall": 1}, "needs": "AncientHatch"}, "FAIL"),
             ("a quest that ends otherwise", {"after": clean, "after_quest": "EndedFailed"}, "FAIL"),
             ("a map that did not come", {"after": None}, "UNMEASURED"),
             ("a site that came without one building", {"kind": "site", "after": {}}, "UNMEASURED"),
             ("a bare natural land", {"kind": "land", "after": {}}, "PASS"),
             ("a story object that the game never laid", {"before": {"Wall": 1}, "after": {"Wall": 1}, "needs": "AncientHatch"}, "UNMEASURED")]
    for name, case, want in cases:
        got = proof.verdict(case, kept, also)
        row("the live verdict on %s is %s" % (name, want), got[0] == want, got)
    got = proof.verdict({"after": dict(clean, RustedThing=1)}, kept, list(also) + ["RustedThing"])
    row("the live verdict on one alsoLitter object without Ancient is FAIL", got[0] == "FAIL", got)

    print("RESULT: %s" % ("RED, %d rows" % len(FAILS) if FAILS else "GREEN"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
