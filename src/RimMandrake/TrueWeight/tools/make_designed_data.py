#!/usr/bin/env python3
"""make_designed_data.py - writes the designed recipes of True Weight from the designer's rows in HanSolo.

    python3 make_designed_data.py --hansolo ~/hansolo

Reads   concepts/WholeGame/mass_and_strength/recipes_designed/tools/make_designed.py (its rows() and check(); a broken row stops this program)
Writes  Defs/RM_DesignedRecipes.xml   one row a thing: its recipe and its mass together
        tests/designed.tsv            the same things as the defs hold them today, with the answers, and the goods with their unit mass
"""
import argparse, os, sys
from xml.sax.saxutils import escape

MOD = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def num(x):
    return ("%.2f" % x).rstrip("0").rstrip(".")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--hansolo", required=True)
    a = a.parse_args()
    sys.path.insert(0, os.path.join(a.hansolo, "concepts/WholeGame/mass_and_strength/recipes_designed/tools"))
    import make_designed as M
    asked, out = M.rows()
    bad = M.check(asked, out)
    if bad:
        sys.exit("\n".join(bad))
    _, unit, snap = M.load()

    x = ['<?xml version="1.0" encoding="utf-8"?>',
         "<!-- Things whose recipe and mass were designed from their size (HanSolo concepts/WholeGame/mass_and_strength/recipes_designed).",
         "     massKg: of the lightest stuff, the floor under the sum of the recipe. usualKg: of the usual stuff. A row with no <recipe> keeps the recipe of its mod.",
         "     Written by tools/make_designed_data.py; do not edit by hand. -->",
         "<Defs>", "  <RimMandrake.TrueWeight.RM_DesignedRecipesDef>", "    <defName>RM_DesignedRecipes</defName>", "    <rows>"]
    for g, (kg, why) in M.GOODS.items():
        x.append("      <li><defName>%s</defName><good>true</good><massKg>%s</massKg><usualKg>%s</usualKg><reason>%s</reason></li>" % (g, num(kg), num(kg), escape(why)))
    for r in out:
        recipe = ""
        if r["recipe_moves"]:
            recipe = "<recipe>true</recipe>" + ("<stuff>%d</stuff>" % r["n"] if r["n"] else "")
            if r["cost"]:
                recipe += "<cost>%s</cost>" % "".join("<li><good>%s</good><count>%d</count></li>" % c for c in r["cost"].items())
        x.append("      <li><defName>%s</defName>%s<massKg>%s</massKg><usualKg>%s</usualKg><reason>%s</reason></li>" % (r["name"], recipe, num(r["write"]), num(r["kg"]), escape(r["d"]["size"])))
    x += ["    </rows>", "  </RimMandrake.TrueWeight.RM_DesignedRecipesDef>", "</Defs>", ""]
    open(os.path.join(MOD, "Defs", "RM_DesignedRecipes.xml"), "w", encoding="utf-8").write("\n".join(x))

    cols = ["defName", "kind", "stuffCats", "massAuthored", "cellsX", "cellsZ", "costList", "costStuff", "stuff", "costAfter", "stuffAfter", "stuffUsed", "massAfter"]
    pairs = lambda c: ";".join("%s:%d" % p for p in c.items())
    used = {g for r in out for g in (*r["cost"], *r["t"]["cost"])}
    cats = {}
    for c, goods in snap["stuffs"].items():
        for g in goods:
            cats.setdefault(g, []).append(c)
    with open(os.path.join(MOD, "tests", "designed.tsv"), "w", encoding="utf-8") as f:
        f.write("\t".join(cols) + "\n")
        for g in sorted(used | set(cats)):
            kg = unit.get(g, next((v for c in snap["stuffs"].values() if (v := c.get(g)) is not None), None))
            if kg is not None:
                f.write("\t".join([g, "good", ";".join(cats.get(g, [])), "", "", "", "", "", "", "", "", "", "%g" % kg]) + "\n")
        for r in out:
            t = r["t"]
            size = t["size"] or [r["cells"], 1]
            f.write("\t".join([r["name"], "built", "", "" if t["mass"] is None else "%g" % t["mass"], str(size[0]), str(size[1]), pairs(t["cost"]), str(t["stuff"]), ";".join(t["stuffCategories"]),
                               pairs(r["cost"]), str(r["n"]), r["stuff"] if r["n"] else "", num(r["kg"])]) + "\n")
    print("%d goods and %d things, %d of them with a new recipe" % (len(M.GOODS), len(out), sum(r["recipe_moves"] for r in out)))


if __name__ == "__main__":
    main()
