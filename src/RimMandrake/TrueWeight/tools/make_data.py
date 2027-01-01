#!/usr/bin/env python3
"""make_data.py - writes the data files of True Weight from the laws of HanSolo (Monolith's job 9 and the beast body law).

    python3 make_data.py --hansolo ~/hansolo --comps comps.tsv

Reads (git, so no checkout of a branch is needed):
  origin/mass-and-strength  concepts/WholeGame/mass_and_strength/partB/data/MassRules.xml
  origin/beast-body         concepts/WholeGame/normalization_2026-12/BEAST_BODY/tables/beasts.csv
  the checkout              mass_and_strength/tables/creature_strength.csv, partB/tables/all_masses.csv, GimmeAHand/tables/things_mass.csv
  comps.tsv                 defName, thingClass, comp classes, stuff categories of each ThingDef (from the def capture)
Writes:
  Defs/RM_MassRules.xml       the rules of mass, field for field, less two sorts of exception:
      kind bodySize            the program reads a body's size from its def
      a mend that goes UP      (164 rows: a bed of steel 60 -> 225 kg, a hospital bed 153 -> 603). Those were fitted to ten times the game's own
                               number, and for furniture that number is real already. The 117 mends that go down stay (a piano 1,480 -> 370).
  Defs/RM_CreatureBodies.xml  what each creature is made of and how it is built: two words for each, and a number only where the law table has its own
  tests/things.tsv, tests/strength.tsv   inputs and answers for the offline test of the kernel
"""
import argparse, collections, csv, io, math, os, re, subprocess, sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.normpath(os.path.join(HERE, ".."))
DENSITY = {"flesh": 1.0, "machine": 1.5, "slime": 1.0, "hollow": 0.1, "plant": 0.7, "stone": 2.5, "spirit": 0.1}   # BEAST_BODY/THE_LAW.md
PACK = {"people": .5, "ape": .3, "hooves": 1, "pads": .4, "paws": .6, "biped beast": .8, "crawler": .6, "serpent": 0, "insect and crab": None,
        "flyer": 0, "swimmer": 0, "floater": 0, "droid and mech": 1, "vehicle": 0}


def show(repo, ref, path):
    return subprocess.run(["git", "-C", repo, "show", "%s:%s" % (ref, path)], check=True, capture_output=True, text=True).stdout


def table(text):
    return list(csv.DictReader(io.StringIO(text)))


def pack_law(m):
    return 0.29 * m if m <= 600 else 174 * (m / 600) ** (2 / 3)


def class_pack(build, m, pack_animal):
    b = PACK[build]
    if b is None:
        b = 3 - 2.5 * min(2.0, max(0.0, math.log10(max(m, 1e-9)))) / 2
    return max(b, 0.5) if pack_animal else b


VESSELS = """    </exceptions>
      <!-- A full vessel of FlowWorks holds 1.5, 15 or 208 litres at a kilogram each, and the empty vessel (0.15, 0.8, 3 kg). -->
      <vessels>
        <li><prefix>RM_Bottle_</prefix><massKg>1.65</massKg></li>
        <li><prefix>RM_Bucket_</prefix><massKg>15.8</massKg></li>
        <li><prefix>RM_Barrel_</prefix><massKg>211</massKg></li>
      </vessels>
"""


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--hansolo", required=True); a.add_argument("--comps", required=True)
    a = a.parse_args()
    wg = "concepts/WholeGame/"; ms = wg + "mass_and_strength/"
    rules = show(a.hansolo, "origin/mass-and-strength", ms + "partB/data/MassRules.xml")
    beasts = table(show(a.hansolo, "origin/beast-body", wg + "normalization_2026-12/BEAST_BODY/tables/beasts.csv"))
    rd = lambda p: table(open(os.path.join(a.hansolo, p), encoding="utf-8").read())
    strength, masses, things = rd(ms + "tables/creature_strength.csv"), rd(ms + "partB/tables/all_masses.csv"), rd("concepts/GimmeAHand/tables/things_mass.csv")

    # ---- the rules of mass
    body = re.sub(r"\s*<li>\s*<defName>[^<]*</defName>\s*<kind>bodySize</kind>.*?</li>", "", rules, flags=re.S)
    body = body.replace("GimmeAHand.MassRulesDef", "RimMandrake.TrueWeight.RM_MassRulesDef").replace("<defName>MassRules</defName>", "<defName>RM_MassRules</defName>\n    <rules>")
    body = body.replace("  </RimMandrake.TrueWeight.RM_MassRulesDef>", "    </rules>\n  </RimMandrake.TrueWeight.RM_MassRulesDef>")
    body = re.sub(r"<!-- Written by.*?-->", "<!-- The rules of mass (HanSolo concepts/GimmeAHand/MASSES.md), one file for the whole game. Written by tools/make_data.py; do not edit by hand. -->", body, count=1, flags=re.S)
    plain = {r["defName"]: float(r["mass_after"]) for r in masses}
    def keep(m):
        return m.group(0) if float(re.search(r"<mendedMassKg>([^<]*)<", m.group(0)).group(1)) < plain[re.search(r"<defName>([^<]*)<", m.group(0)).group(1)] else ""
    body = re.sub(r"\s*<li>\s*<defName>[^<]*</defName>\s*<kind>mend</kind>.*?</li>", keep, body, flags=re.S)
    body = body.replace("    </exceptions>\n", VESSELS, 1)
    body = body.replace("    <gemCategory>", "    <gems><li>Jade</li></gems>  <!-- a gem also where no mod of gems is loaded: the base game files it with the stones -->\n    <gemCategory>", 1)
    n_ex = len(ET.fromstring(body)[0].find("rules/exceptions"))
    open(os.path.join(MOD, "Defs", "RM_MassRules.xml"), "w", encoding="utf-8").write(body)

    # ---- the creatures
    base = {r["defName"]: r for r in strength if not r["xenotype"] and r["cls"] != "special"}
    made = {r["defName"]: r for r in beasts}
    groups, body_mass = collections.defaultdict(list), {}
    for n in sorted(set(base) | set(made)):
        s, b = base.get(n), made.get(n)
        build = s["build"] if s else {"winged": "flyer", "long_thin": "serpent"}.get(b["build"], "pads")
        cls = s["cls"] if s else b["cls"]
        if build == "vehicle" or cls in ("humanlike", "xenotype", "vehicle"):
            continue                                     # a person is known by its intelligence; a vehicle has its own strength
        mat = b["material"] if b else "flesh"
        flies = b["flies"] == "yes" if b else build == "flyer"       # a hen is built as a bird and weighs as one that walks
        droid = cls in ("droid", "mech")
        density = 1.0 if droid else DENSITY[mat] * (0.5 if flies and mat == "flesh" else 1.0)
        kind = ("droid" if droid else "floater" if (mat == "hollow" or build == "floater") else "flier" if flies else "sea creature" if build == "swimmer" else "terrestrial")
        pack = ""
        if s and float(s["M_after"]) > 0:
            own = float(s["pack_day"]) / pack_law(float(s["M_after"])); want = class_pack(build, float(s["M_after"]), s["packAnimal"] == "1")
            if abs(own - want) > 0.01 * max(want, 0.05):
                pack = "%.3g" % own
        groups[(kind, "%.3g" % density, build, pack)].append(n)
        if not droid and b:
            body_mass[n] = (b["size_after"], b["mass_after"])
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           "<!-- What a creature is, in two words: its kind (droid, terrestrial, flier, sea creature, floater) and its build. With its size these give its mass, its pack and its pull.",
           "     density: the mass of its body against flesh of the same size (gas 0.1, a body that flies 0.5, stone 2.5). pack: only where the strength table has its own number.",
           "     Written by tools/make_data.py from creature_strength.csv and beasts.csv. A creature that is not named here is read by rule from its def. -->",
           "<Defs>", "  <RimMandrake.TrueWeight.RM_CreatureBodiesDef>", "    <defName>RM_CreatureBodies</defName>", "    <groups>"]
    for (kind, dens, build, pack), names in sorted(groups.items()):
        out += ["      <li>", "        <kind>%s</kind><density>%s</density><build>%s</build>%s" % (kind, dens, build, "<pack>%s</pack>" % pack if pack else ""),
                "        <creatures>" + "".join("<li>%s</li>" % n for n in names) + "</creatures>", "      </li>"]
    out += ["    </groups>", "  </RimMandrake.TrueWeight.RM_CreatureBodiesDef>", "</Defs>", ""]
    open(os.path.join(MOD, "Defs", "RM_CreatureBodies.xml"), "w", encoding="utf-8").write("\n".join(out))

    # ---- the offline test: inputs and answers
    comps = {l.split("\t")[0]: l.rstrip("\n").split("\t")[1:] for l in open(a.comps, encoding="utf-8")}
    want = {r["defName"]: r for r in masses}
    cols = ["defName", "category", "thingClass", "comps", "stuffCats", "massAuthored", "cellsX", "cellsZ", "fill", "passability", "stackLimit", "costList", "costStuff", "stuff",
            "weapon", "apparel", "isStuff", "naturalRock", "mineable", "massAfter", "rule", "kind", "stuffUsed"]
    dlc = ("Core", "Royalty", "Ideology", "Biotech", "Anomaly", "Odyssey")
    mends = {e.find("defName").text for e in ET.fromstring(body)[0].find("rules/exceptions")}
    goods = {p.split(":")[0] for r in things for p in r["costList"].split(";") if p}
    n = 0
    with open(os.path.join(MOD, "tests", "things.tsv"), "w", encoding="utf-8") as f:
        f.write("\t".join(cols) + "\n")
        for r in things:
            w = want[r["defName"]]
            if w["kind"] not in ("built", "weapon", "apparel", "item-held", "good", "stuff", "chunk") or r["defName"] not in comps:
                continue
            if not (r["mod"] in dlc or r["defName"] in mends or r["is_stuff"] == "1" or r["defName"] in goods):
                continue
            c = comps[r["defName"]]
            f.write("\t".join([r["defName"], r["category"], r["thingClass"], c[1], c[2], r["mass_authored"], r["cells_x"], r["cells_z"], r["fill"], r["passability"], r["stackLimit"], r["costList"],
                               r["costStuff"], r["stuff"], r["weapon"], r["apparel"], r["is_stuff"], r["natural_rock"], r["mineable"], w["mass_after"], w["rule"], w["kind"], w["stuff_used"]]) + "\n")
            n += 1
    with open(os.path.join(MOD, "tests", "strength.tsv"), "w", encoding="utf-8") as f:
        f.write("defName\tbuild\tmass\tpackAnimal\tsize\tpackDay\tpullDay\tbodySize\tbodyMass\n")     # bodyMass: what the game must say, by the kind of the body (beasts.csv)
        for r in strength:
            if r["cls"] not in ("vehicle", "special"):
                f.write("\t".join([r["defName"] + ("/" + r["xenotype"] if r["xenotype"] else ""), r["build"], r["M_after"], r["packAnimal"], r["body_size_after"], r["pack_day"], r["pull_day"], *(body_mass.get(r["defName"]) or ((r["body_size_after"], r["M_after"]) if r["cls"] in ("droid", "mech") and not r["xenotype"] else ("", "")))]) + "\n")
    print("rules: %d exceptions; creatures: %d in %d groups, %d with their own pack; test things %d" %
          (n_ex, sum(map(len, groups.values())), len(groups), sum(len(v) for k, v in groups.items() if k[3]), n))


if __name__ == "__main__":
    sys.exit(main())
