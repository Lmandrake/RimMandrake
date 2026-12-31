"""selftest_junk_roster.py -- FASCINATING_WORLD_JUNK_1: the junk roster is data, and the game is made to obey it. L0.

Checks, offline, against the base game's own def files (all five DLC):
  * design/Jawa/worldbuilding/junk/junk_roster.json is well formed: every kept def exists in the base game or our src/
    defs, no def sits in two kinds, every kind says was / yields / risks;
  * no row of it names an object that the Wreckage part takes off every new map (Wreckage/ancient_litter.py): a reskin
    of a thing that no map shows is dead weight. The pieces of the dead exostrider are the exception, since a switch
    brings them back;
  * the generated patches are exactly what gen_junk_roster.py makes from the roster, inside the junkReskin gate;
  * no player-facing label of a kept def, and no text of ours, says car / truck / tank / jeep / APC;
  * the wide census (junk_placed_census.json, every placer of the campaign list): each placed object that can still
    stand on a map, whose picture is not ours and that the player does not build, has one decision in the roster; each
    RESKIN has a picture of ours in its folder; no RESKIN or CUT is an object that the player builds; no CUT is still laid;
  * every junk piece of the Zeddo's Yard template is in a kind ruled for the yard;
  * the Fall Line: FallLineArrivals ships noOldJunk = true, sets RUT_FallLine's junkDensityFactor from it, prevents every
    old-junk step of the base game's surface maps, and its DLL matches its .srchash; so does StarWarsPatches' DLL.
Sanity probes prove the instruments can see: a planted unknown def, a planted car label and a planted row for a swept
object must each be refused.
"""
import copy
import hashlib
import json
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from unittest.mock import patch

import gen_junk_roster as gen
import junk_placed_census

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ROSTER = os.path.join(REPO, "design", "Jawa", "worldbuilding", "junk", "junk_roster.json")
YARD = os.path.join(REPO, "src", "RimUtinni", "StructureInjectionsRUT", "Templates", "zeddos_yard.txt")
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Wreckage"))
import ancient_litter  # noqa: E402
SW_SRC = os.path.join(HERE, "Source", "StarWarsPatches")
SW_DLL = os.path.join(HERE, "Assemblies", "RimMandrakeStarWarsPatches.dll")
FL = os.path.join(REPO, "src", "RimUtinni", "FallLineArrivals")
FL_SRC = os.path.join(FL, "Source")
FL_DLL = os.path.join(FL, "Assemblies", "RimMandrake.Utinni.FallLineArrivals.dll")
DATA_ROOTS = [os.environ.get("RIMWORLD_DATA") or "",
              "/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/Data",
              "/mnt/d/SteamLibrary/steamapps/common/RimWorld/Data"]
DLC = ["Core", "Royalty", "Ideology", "Biotech", "Anomaly", "Odyssey"]
EARTH = re.compile(r"\b(cars?|trucks?|tanks?|jeeps?|APCs?|chemtrucks?)\b", re.I)
FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def data_root():
    for r in DATA_ROOTS:
        if r and os.path.isdir(os.path.join(r, "Core", "Defs")):
            return r
    return None


def load_defs(root):
    """defName -> element, and GenStepDef defName -> element, over every base-game def file."""
    things, steps = {}, {}
    for d in DLC:
        for dp, _, fs in os.walk(os.path.join(root, d, "Defs")):
            for f in fs:
                if not f.endswith(".xml"):
                    continue
                try:
                    r = ET.parse(os.path.join(dp, f)).getroot()
                except ET.ParseError:
                    continue
                for e in r:
                    n = e.findtext("defName")
                    if not n:
                        continue
                    if e.tag == "GenStepDef":
                        steps[n] = e
                    elif e.tag == "ThingDef":
                        things.setdefault(n, e)
    return things, steps


OUR_LABELS = {}


def our_thingdefs():
    names = set()
    for dp, _, fs in os.walk(os.path.join(REPO, "src")):
        if os.sep + "Defs" not in dp and os.sep + "Patches" not in dp:
            continue
        for f in fs:
            if f.endswith(".xml"):
                try:
                    for e in ET.parse(os.path.join(dp, f)).getroot().iter("ThingDef"):
                        n = e.findtext("defName")
                        if n:
                            names.add(n)
                            if e.findtext("label"):
                                OUR_LABELS.setdefault(n, e.findtext("label"))
                except ET.ParseError:
                    pass
    return names


def validate_roster(r, known):
    errs = []
    seen = {}
    for k in r.get("kinds", []):
        for f in ("id", "was", "yields", "risks", "defs", "regions"):
            if not k.get(f):
                errs.append("kind %s lacks %s" % (k.get("id"), f))
        for d in k.get("defs", []):
            if d in seen:
                errs.append("%s in two kinds (%s, %s)" % (d, seen[d], k["id"]))
            seen[d] = k["id"]
            if d not in known:
                errs.append("kept def %s exists nowhere" % d)
    return errs


def dead_rows(r, litter):
    """The rows for an object that no new map shows."""
    rows = [("text", d) for d in r.get("text", {})] + [("reskins", d) for d in r.get("reskins", {})]
    rows += [("kinds", d) for k in r.get("kinds", []) for d in k["defs"]] + [("decisions", d) for g in r.get("decisions", []) for d in g["defs"]]
    return ["%s: %s" % x for x in rows if x[1] in litter]


def label_of(reskin_root, things, d):
    for li in reskin_root.iter("li"):
        if li.findtext("xpath") == '/Defs/ThingDef[defName="%s"]/label' % d:
            return li.findtext("value/label")
    e = things.get(d)
    if e is not None and e.findtext("label"):
        return e.findtext("label")
    return OUR_LABELS.get(d)


def srchash_stale(dll, src):
    stamp = open(dll + ".srchash").read().splitlines()
    dl = [l for l in stamp if l.startswith("# dll:")]
    stale = [] if dl and dl[0].split(":", 1)[1].strip() == sha(dll) else ["dll bytes"]
    for l in stamp:
        if l and not l.startswith("#"):
            h, rel = l.split(" ", 1)
            p = os.path.normpath(os.path.join(src, rel))
            if not os.path.isfile(p) or sha(p) != h:
                stale.append(rel)
    return stale


def decision_errors(census, roster, have, litter=()):
    """The placed objects that can still stand on a map and that the roster fails: undecided, decided twice, a player's own building, or a reskin with no art."""
    errs, done = [], {}
    for g in roster.get("decisions", []):
        if g["do"] not in ("KEEP", "RESKIN", "REPLACE", "CUT") or not g.get("why"):
            errs.append("a group with no known decision or no reason: %s" % g.get("do"))
        for d in g["defs"]:
            if d in done:
                errs.append("%s decided twice" % d)
            done[d] = g["do"]
    skins = roster.get("reskins", {})
    for d, x in census["objects"].items():
        if done.get(d) == "CUT" and x.get("placers"):
            errs.append("%s: CUT still laid by %s" % (d, ", ".join(x["placers"])))
        if x["player_builds"]:
            if done.get(d) in ("RESKIN", "CUT", "REPLACE"):
                errs.append("%s: the player builds it, so it is never changed" % d)
        elif not x["ours"] and d not in done and d not in litter:
            errs.append("%s (%s, %s): placed on our maps, no decision" % (d, x["label"], x["mod"]))
    for d, do in done.items():
        if (do == "RESKIN") != (d in skins):
            errs.append("%s: decisions says %s, reskins %s it" % (d, do, "has" if d in skins else "lacks"))
    for d, r in skins.items():
        if "art" in r and not have.get(r["art"]):
            errs.append("%s: RESKIN with no picture of ours in %s" % (d, r["art"]))
        if d not in roster.get("text", {}) and not r.get("label") and "also" not in r:
            errs.append("%s: RESKIN with no label" % d)
        if EARTH.search((r.get("label") or "") + " " + (r.get("description") or "")):
            errs.append("%s: Earth word in its text" % d)
    return errs


def probe_same_package_dll():
    name, package = "ThirdPartyAbandonedWreck", "thirdparty.wrecks"
    with tempfile.TemporaryDirectory() as dump:
        with open(os.path.join(dump, "manifest.json"), "w", encoding="utf-8") as fh:
            json.dump(dict(capturedUtc="probe", gameVersion="probe", mods=[package]), fh)
        objects = {name: dict(mod=package, player_builds=False)}
        with patch.object(junk_placed_census, "objects", return_value=objects), \
                patch.object(junk_placed_census, "overlay"), \
                patch.object(junk_placed_census, "our_placers", return_value=[]):
            result = junk_placed_census.census(dump, None, {package: [name]}, None)
    check("probe: a mod DLL naming its own wreck is COULD NOT READ",
          result["could_not_read"] == {name: ["dll:" + package]} and name not in result["objects"],
          result["could_not_read"])


def main():
    root = data_root()
    check("base game Data is readable", root is not None, DATA_ROOTS)
    if root is None:
        return 1
    things, steps = load_defs(root)
    known = set(things) | our_thingdefs()
    roster = json.load(open(ROSTER, encoding="utf-8"))

    errs = validate_roster(roster, known)
    check("roster well formed (%d kinds, %d kept defs)" % (
        len(roster["kinds"]), sum(len(k["defs"]) for k in roster["kinds"])), not errs, errs)
    bad = copy.deepcopy(roster)
    bad["kinds"][0]["defs"].append("AncientHoverTruckThatIsNotReal")
    check("probe: a planted unknown def is refused", bool(validate_roster(bad, known)))

    rule = ancient_litter.rule()
    litter = set(ancient_litter.litter(root, rule)) - set(rule["relicThings"])
    dead = dead_rows(roster, litter)
    check("no row for one of the %d objects that no new map shows" % len(litter), len(litter) > 100 and not dead, dead)
    bad = copy.deepcopy(roster)
    bad["reskins"]["AncientPodCar"] = {"art": "RSW_Junk/AncientPodCar", "draw": [3, 2]}
    check("probe: a reskin row for a swept object is refused", dead_rows(bad, litter) == ["reskins: AncientPodCar"])

    # labels: no earth vehicle nouns on any kept def
    rroot = ET.parse(gen.OUT_RESKIN).getroot()
    loud = []
    for k in roster["kinds"]:
        for d in k["defs"]:
            lab = label_of(rroot, things, d) or ""
            if EARTH.search(lab):
                loud.append("%s: %s" % (d, lab))
    for li in rroot.iter("li"):
        desc = li.findtext("value/description")
        if desc and EARTH.search(desc):
            loud.append("%s description: %s" % (li.findtext("xpath"), EARTH.findall(desc)))
    check("no car/truck/tank on a kept def's label or a reskin description", not loud, loud)
    check("probe: the noun check sees 'ancient car'", bool(EARTH.search("ancient car")))

    # re-text: every kept def that keeps its vanilla picture carries a scavenger label + description, or a stated exemption
    text = roster.get("text", {})
    exempt = {e["def"]: e["why"] for e in roster.get("text_exempt", [])}
    tpath = os.path.join(HERE, "Patches", "AncientJunk_RosterText.xml")
    check("AncientJunk_RosterText.xml == gen_junk_roster.py output",
          os.path.isfile(tpath) and open(tpath, encoding="utf-8").read() == gen.build_text(roster))
    troot = ET.parse(tpath).getroot() if os.path.isfile(tpath) else None
    check("the text patch sits in the junkReskin gate",
          troot is not None and len(troot) == 1 and troot[0].findtext("setting") == "junkReskin")
    vanilla_look = [d for k in roster["kinds"] if k.get("skin") == "vanilla" for d in k["defs"]]
    bare = [d for d in vanilla_look if d not in text and d not in exempt]
    check("every vanilla-look kept def (%d) is re-texted (%d) or exempt with a reason (%d)" % (
        len(vanilla_look), len([d for d in vanilla_look if d in text]), len([d for d in vanilla_look if d in exempt])),
        not bare, bare)
    stray = [d for d in text if d not in things]
    check("every re-texted def is a base-game def", not stray, stray)
    words = [(d, f) for d, t in text.items() for f in ("label", "description")
             if not t.get(f) or EARTH.search(t[f]) or re.search(r"\b(road|highway|motorway|supermarket|shopping)\b", t[f], re.I)]
    check("no re-text is empty or says car/truck/tank/road", not words, words)
    labels = [t["label"] for t in text.values()]
    check("re-text labels are distinct", len(labels) == len(set(labels)),
          sorted({l for l in labels if labels.count(l) > 1}))

    yard = {ln.split("\t")[1] for ln in open(YARD, encoding="utf-8") if ln.startswith("THING\t")}
    ruled = {d for k in roster["kinds"] if "zeddos_yard" in k["regions"] for d in k["defs"]}
    check("every piece of the Zeddo's Yard template (%d kinds) is in a kind ruled for zeddos_yard" % len(yard),
          len(yard) > 6 and yard <= ruled, sorted(yard - ruled))
    prevent = ET.parse(os.path.join(FL, "Defs", "GenStepDefs", "RUT_FallLine_NoOldJunk.xml")).getroot()
    listed = sorted(li.text for li in prevent.iter("li"))
    # every step the base game's surface map generators run whose name or class
    # says junk, ruins, debris, remains, shrines or ancient things
    derived = set()
    for dp, _, fs in os.walk(root):
        for f in fs:
            if not (f.endswith(".xml") and "MapGeneration" in dp):
                continue
            try:
                r2 = ET.parse(os.path.join(dp, f)).getroot()
            except ET.ParseError:
                continue
            for mg in r2.iter("MapGeneratorDef"):
                if (mg.findtext("defName") or mg.get("Name")) not in ("MapCommonBase", "Base_Player"):
                    continue
                for li in mg.findall("genSteps/li"):
                    st = steps.get(li.text)
                    cls = st.find("genStep").get("Class", "") if st is not None and st.find("genStep") is not None else ""
                    if re.search(r"Ancient|Junk|Ruin|Debris|Remains|Shrine", (li.text or "") + " " + cls):
                        derived.add(li.text)
    check("the base game's own surface map generators' old-junk steps (%d, derived from MapCommonBase + Base_Player) "
          "are all prevented" % len(derived), len(derived) >= 10 and derived <= set(listed), sorted(derived - set(listed)))
    unknown = [n for n in listed if n not in steps]
    check("every prevented step exists in the base game", not unknown, unknown)

    # every placer of the campaign list, not only the scatter
    probe_same_package_dll()
    placed = json.load(open(os.path.join(os.path.dirname(ROSTER), "junk_placed_census.json"), encoding="utf-8"))
    have = gen.pictures()
    errs = decision_errors(placed, roster, have, litter)
    check("every placed junk object (%d placed) has a decision, and every RESKIN its picture" % len(placed["objects"]),
          len(placed["objects"]) > 500 and not errs, "%d: %s" % (len(errs), errs[:12]))
    cut_probe = copy.deepcopy(placed)
    cut_def = next(d for g in roster["decisions"] if g["do"] == "CUT" for d in g["defs"])
    cut_placer = "PrefabDef:PlantedCampaignPrefab"
    cut_probe["objects"][cut_def] = dict(label="painted floor", mod="probe.mod", ours=False,
                                          player_builds=False, placers=[cut_placer])
    check("probe: a campaign prefab still laying a CUT def is caught",
          any(cut_def in e and cut_placer in e for e in decision_errors(cut_probe, roster, have, litter)))
    probe = copy.deepcopy(placed)
    probe["objects"]["AncientParkingMeter"] = dict(probe["objects"]["AncientATM"], label="ancient parking meter", ours=False)
    check("probe: a new placed object with no decision is caught", len(decision_errors(probe, roster, have, litter)) == len(errs) + 1)
    check("probe: a RESKIN whose folder is empty is caught",
          any("no picture" in e for e in decision_errors(placed, roster, {}, litter)))
    check("AncientJunk_RosterReskin.xml == gen_junk_roster.py output (art that landed since needs one run of it)",
          os.path.isfile(gen.OUT_RESKIN) and open(gen.OUT_RESKIN, encoding="utf-8").read() == gen.build_reskin(roster, have))
    sroot = ET.parse(gen.OUT_RESKIN).getroot()
    check("the roster reskin sits in the junkReskin gate", len(sroot) == 1 and sroot[0].findtext("setting") == "junkReskin")
    lone = [e.text for e in sroot.iter("texPath") if e.text.startswith(gen.RUINS) and not have.get(e.text[len(gen.RUINS):])]
    check("no reskin points at a folder with no picture", not lone, lone)
    cut_all = {d for g in roster["decisions"] if g["do"] == "CUT" for d in g["defs"]}
    laid = []
    for dp, _, fs in os.walk(os.path.join(REPO, "src")):
        if os.path.basename(dp) == "Templates":
            for f in fs:
                for ln in open(os.path.join(dp, f), encoding="utf-8", errors="replace"):
                    if ln.startswith("THING\t") and ln.split("\t")[1].strip() in cut_all:
                        laid.append("%s in %s" % (ln.split("\t")[1], f))
    check("no site template of ours lays a CUT object", not laid, laid)

    # the Fall Line carries no old junk
    fl = open(os.path.join(FL_SRC, "FallLineArrivalsMod.cs")).read()
    check("FallLineArrivals: noOldJunk ships true and sets RUT_FallLine.junkDensityFactor",
          "public static bool noOldJunk = true;" in fl and 'GetNamedSilentFail("RUT_FallLine")' in fl
          and "junkDensityFactor = FallLineArrivalsSettings.noOldJunk ? 0f : 1f" in fl
          and "[StaticConstructorOnStartup]\n    public static class FallLineOldJunk" in fl
          and "FallLineOldJunk.Apply();" in fl and "m.extraGenSteps.Add(prevent)" in fl
          and "m.extraGenSteps.Remove(prevent)" in fl)
    check("noOldJunk is declared before the shippedDefaults snapshot",
          fl.find("public static bool noOldJunk") < fl.find("shippedDefaults = SnapshotDefaults()"))
    for dll, src in ((FL_DLL, FL_SRC), (SW_DLL, SW_SRC)):
        stale = srchash_stale(dll, src)
        check("%s matches its .srchash" % os.path.basename(dll), not stale, stale)

    print("%d junk-roster selftest(s) FAILED" % len(FAILS) if FAILS else "all junk-roster checks passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
