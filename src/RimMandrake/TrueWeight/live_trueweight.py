#!/usr/bin/env python3
"""live_trueweight.py : asks a RUNNING game what things, beasts, wagons and shuttles weigh, and holds the answers against the law's tables.

    live_trueweight.py --sc "<command>"      <command> TYPE METHOD ARGS makes one bridge call jawa/static_call and prints its result
                                             (HanSolo's run kit: --sc tools/sc.sh). A colony must be open. Nothing is left on the map.

It needs no picture, so a headless game will do. It takes about a minute. Exit 0 every check passed, 1 one failed, 2 could not look.
The law's numbers stand in tests/things.tsv, tests/strength.tsv, Defs/RM_StrengthLaw.xml and Defs/RM_Crafts.xml. The wagon sums are worked out
here a second time, and not read from the mod.
"""
import argparse
import csv
import math
import re
import shlex
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
faults, passed = [], 0
# every switch off, so that the game's own numbers stand
SWITCHES = ("bodies", "built", "goods", "designed", "pull", "wagons", "holds")


def check(name, ok, detail=""):
    global passed
    if ok:
        passed += 1
    else:
        faults.append(f"{name}: {detail}")


def near(name, got, want, part=0.01, slack=0.001):
    check(name, abs(got - want) <= part * abs(want) + slack, f"the game says {got:g}, the law {want:g}")


class Game:
    def __init__(self, sc):
        self.sc = shlex.split(sc)

    def ask(self, method, args="x"):
        p = subprocess.run([*self.sc, "RimMandrake.TrueWeight.RM_WeightProof", method, args], capture_output=True, text=True)
        out = p.stdout.strip()
        if p.returncode or not out or "threw" in out[:60] or out.startswith("No public static"):
            print(f"COULD NOT LOOK: {method} {args!r}: exit {p.returncode}: {(out or p.stderr)[:900]}", file=sys.stderr)
            sys.exit(2)
        return out

    def masses(self):
        lines, step = [], 400
        while True:
            try_ = self.ask_part(len(lines), step)
            lines += try_
            if len(try_) < step:
                break
        head = lines[0].split("\t")
        return {(r["defName"], r["stuff"]): r for r in (dict(zip(head, x.split("\t"))) for x in lines[1:])}

    def ask_part(self, at, n):
        p = subprocess.run([*self.sc, "RimMandrake.TrueWeight.RM_WeightProof", "Masses", f"{at} {n}"], capture_output=True, text=True)
        out = p.stdout.rstrip("\n")
        # on a later page an empty reply with exit 0 is the end of the table; a failed call is not
        if p.returncode or "threw" in out[:60] or out.startswith("No public static") or (at == 0 and not out.startswith("defName\t")):
            print(f"COULD NOT LOOK: Masses {at} {n}: exit {p.returncode}: {(out or p.stderr)[:900]}", file=sys.stderr)
            sys.exit(2)
        return out.split("\n") if out else []


def costs(text):
    total = {}
    for x in text.split(";"):
        if ":" in x:
            total[x.split(":")[0]] = total.get(x.split(":")[0], 0) + int(float(x.split(":")[1]))
    return {k: v for k, v in total.items() if v}


def rows(name):
    return list(csv.DictReader(open(HERE / "tests" / name, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE))


def num(text, word):
    m = re.search(rf"\b{word} (-?[\d.E+]+)", text)
    return float(m.group(1)) if m else math.nan


def designed():
    """The designer's answers, by defName: what each designed thing costs and weighs."""
    return {r["defName"]: r for r in rows("designed.tsv") if r["kind"] == "built"}


def recipes(g):
    """Every designed thing of this game: its mass and its recipe with the switch on, and its mod's own recipe with the switch off."""
    want = designed()
    on = g.masses()
    g.ask("Set", "goods=false")          # the rule that takes a quarter for furniture is off: some recipes come out of it as the design has them
    bare = g.masses()
    g.ask("Set", "designed=false")
    off = g.masses()
    g.ask("Set", "defaults")             # the part masses holds that off and on again changes nothing
    seen = priced = changed = 0
    for name, r in want.items():
        have = on.get((name, r["stuffUsed"]))
        if not have:
            continue
        seen += 1
        near("designed " + name, float(have["mass"]), float(r["massAfter"]), 0.01, 0.011)
        after = costs(";".join(x for x in (r["costAfter"], f"{r['stuffUsed']}:{r['stuffAfter']}" if r["stuffUsed"] else "") if x))
        today = costs(";".join(x for x in (r["costList"], f"{r['stuffUsed']}:{r['costStuff']}" if r["stuffUsed"] else "") if x))
        if have["cost"]:                                         # a thing that nobody can build has no recipe to read here
            priced += 1
            check("recipe of " + name, costs(have["cost"]) == after, f"{have['cost']}, the design says {after}")
            if after != today:
                changed += 1
                check("switched off, the recipe of its mod: " + name, costs(off[(name, r["stuffUsed"])]["cost"]) != after, off[(name, r["stuffUsed"])]["cost"])
    other = [k for k in bare if k[0] not in want and k[0] not in ("Napalm", "RM_DeadSmartsteel", "RM_LivePatternMetal") and bare[k]["cost"] != off.get(k, {}).get("cost")]
    check("the switch changes no other recipe", not other, str(other[:5]))
    check("designed things were read", seen > 20, str(seen))
    # the small pyramid is made at a bench too: its bill asks what the thing asks, with the switch of the goods on, with it off, and with the designs off
    bills = []
    for s in ("defaults", "goods=false", "designed=false", "defaults"):
        g.ask("Set", s)
        bills.append(g.ask("Bill", "AM_Pyramid"))
    if "no bill" not in bills:
        two = [(num(b, "bill"), num(b, "def")) for b in bills]
        check("a bill at a bench asks what the thing asks", all(a == b for a, b in two), str(bills))
        check("the small pyramid takes 1,800 blocks, and the count of its mod when switched off", [b for _, b in two[:2]] == [1800, 1800] and two[2][1] != 1800 and two[3][1] == 1800, str(bills))
    print(f"designed: {seen} of {len(want)} things are in this game, {priced} can be built, {changed} of them by a new recipe")


def masses(g):
    table, law = rows("things.tsv"), {r["defName"]: r for r in rows("strength.tsv")}
    mends = {e.findtext("defName"): float(e.findtext("mendedMassKg")) for e in ET.parse(HERE / "Defs/RM_MassRules.xml").iter("li") if e.findtext("kind") == "mend"}
    design = designed()
    mends.update((k, float(r["massAfter"])) for k, r in design.items())
    mends.update((k, float(e.findtext("usualKg"))) for e in ET.parse(HERE / "Defs/RM_DesignedRecipes.xml").iter("li") if e.findtext("good") == "true" for k in [e.findtext("defName")])
    on = g.masses()
    for s in SWITCHES:
        g.ask("Set", s + "=false")
    off = g.masses()
    g.ask("Set", "defaults")
    again = g.masses()
    n = {"goods": 0, "built": 0, "creatures": 0, "corpses": 0, "not in this game": 0, "other recipe in this list of mods": 0}
    for r in table:
        name, want = r["defName"], mends.get(r["defName"], float(r["massAfter"] or 0))
        have = on.get((name, r["stuffUsed"])) or on.get((name, ""))
        if not have:
            n["not in this game"] += 1
            continue
        built = r["kind"] == "built"
        if costs(off.get((name, have["stuff"]), {}).get("cost", "")) != costs(";".join(x for x in (r["costList"], f"{have['stuff']}:{r['costStuff']}" if have["stuff"] else "") if x)):
            n["other recipe in this list of mods"] += 1          # the table was made on his whole list, where other mods change some recipes
            continue
        n["built" if built else "goods"] += 1
        near(("built " if built else "thing ") + name, float(have["mass"]), want, 0.01, 5.01 if built and r["costStuff"] not in ("", "0") and r["costList"] else 0.001)
    for v in ("RM_Barrel_FreshWater", "RM_Bucket_FreshWater", "RM_Bottle_FreshWater"):
        if (v, "") in on:       # FlowWorks weighs the vessel and its litres; this mod adds nothing to them
            near(v + " weighs the same with this mod and without", float(on[(v, "")]["mass"]), float(off[(v, "")]["mass"]))
            print("  ", v, on[(v, "")]["mass"])
    sizes = {}
    for (name, _), have in on.items():
        kind = have["kind"]
        if kind in ("", "Item", "Building", "Plant", "Pawn") or not have["size"] or float(have["size"]) <= 0:
            continue
        corpse = kind.startswith("corpse ")
        n["corpses" if corpse else "creatures"] += 1
        race = name[len("Corpse_"):] if corpse else name
        sizes.setdefault(race, set()).add(round(float(have["mass"]), 2))
        if not corpse and race in law and law[race]["bodyMass"] and abs(float(law[race]["bodySize"]) - float(have["size"])) < 0.001:
            n["of them weighed by the table"] = n.get("of them weighed by the table", 0) + 1
            near("creature " + race, float(have["mass"]), float(law[race]["bodyMass"]), 0.01, 0.01)
    for race, two in sizes.items():
        check("corpse of " + race, max(two) - min(two) <= 0.01 * max(two) + 0.01, f"two masses: {two}")
    print("masses:", ", ".join(f"{v} {k}" for k, v in n.items()))
    check("enough was read", n["built"] > 100 and n["goods"] > 200 and n["creatures"] > 60, str(n))

    # the switches: off gives the game's own numbers back, and on gives the law's again; the prices hold
    for r in table:
        have = off.get((r["defName"], ""))
        if have and r["massAuthored"] and not (r["kind"] == "built" and r["costStuff"] not in ("", "0")):
            near("switched off: " + r["defName"], float(have["mass"]), float(r["massAuthored"]), 0.001)
    diff = [k for k in on if on[k]["mass"] != again.get(k, {}).get("mass") or on[k]["cost"] != again[k]["cost"]]
    check("off and on again changes nothing", not diff, str(diff[:5]))
    moved = [(k, off[k]["price"], on[k]["price"]) for k in on if on[k]["price"] and off.get(k, {}).get("price")
             and k[0] not in design               # a designed thing is worth what its new recipe is worth
             and abs(float(on[k]["price"]) - float(off[k]["price"])) > 0.01 * float(off[k]["price"]) + 0.05]
    check("a changed recipe keeps its price", not moved, f"{len(moved)}: {moved[:5]}")
    cheaper = sum(on[k]["cost"] != off.get(k, {}).get("cost") for k in on)
    print(f"switches: {len(off)} rows read off and on; {cheaper} recipes differ by the switch; prices that moved: {len(moved)}")


def wagons(g):
    law = ET.parse(HERE / "Defs/RM_StrengthLaw.xml").getroot()
    road = float(next(law.iter("roadDraft")).text)
    beast = g.ask("Body", "Muffalo").split("grown")[1]
    pull, pack = num(beast, "pull"), num(beast, "pack")
    near("a muffalo weighs by its size", num(beast, "mass"), 60 * num(beast, "size") ** 3)
    for size, tare, hold in (("large", 1500, 6000), ("light", 300, 1500)):
        for beasts in (1, 4, 8):
            text = g.ask("Window", f"{size} {beasts} Muffalo 100")
            person = num(text, "person")
            # the smallest team that can move the full wagon; with too few beasts all of them; a team that cannot move the empty wagon packs
            team = min(beasts, math.ceil((tare + hold) * road / pull))
            gross = min(tare + hold, team * pull / road)
            want = person + (gross + (beasts - team) * pack if gross > tare else beasts * pack)
            near(f"window: {size} wagon, {beasts} beasts", num(text, "capacity"), want, 0.01)
            near(f"window: what stands in it, {size}, {beasts}", num(text, "usage"), tare + 500, 0.01, 30)
            print(f"  {size} wagon, {beasts} muffalos: the window says {num(text, 'capacity'):,.0f} kg, the law {want:,.0f} kg, a day {num(text, 'tilesPerDay'):.1f} tiles")
    text = g.ask("Window", "none 2 Muffalo 20")
    near("window: no wagon, two packs", num(text, "capacity"), num(text, "person") + 2 * pack)
    for spec, slow in (("large 7 Muffalo 1100", True), ("large 7 Muffalo 0", False), ("none 2 Muffalo 20", False)):
        text = g.ask("Caravan", spec)
        check(f"caravan {spec} is not stuck", "stuck False" in text, text.split("\n")[0])
        for d, a, b in re.findall(r"draft ([\d.]+) with (\d+) without (\d+)", text):
            gross = 7000 if slow else 1500
            want = max(1.0, gross * float(d) / (7 * pull)) if spec.startswith("large") else 1.0
            check(f"caravan {spec} on draft {d}", abs(int(a) / int(b) - want) < 0.05 * want, f"{int(a) / int(b):.2f} times slower, the law {want:.2f}")
        print("  caravan", spec, "|", text.split("\n")[0], "|", text.split("\n")[1][:150])


def send(g, advance):
    """The whole way of a player: two people load a large wagon and 400 bars (2,000 kg) for four muffalos, and go."""
    text = g.ask("Window", "large 4 Muffalo 400 send")
    check("the window sends them", text.startswith("sent True"), text.split("\n")[0])
    for _ in range(12):
        subprocess.run([*shlex.split(advance), "5000"], capture_output=True, text=True)
        where = g.ask("Gone")
        print("  ", where.replace("\n", " ")[:600])
        for line in where.split("\n"):
            if line.startswith("loading ") and " capLeft " in line:
                check("capacity stays positive while loading", num(line, "capLeft") >= 0, line[:200])
        if where.startswith("gone") or where == "nobody":
            break
    gone = next((x for x in where.split("\n") if x.startswith("gone")), "")
    check("they left with everything", "400 Steel" in gone and "1 RM_WagonLarge" in gone, where[:900])
    check("and can move it", num(gone, "usage") <= num(gone, "capacity") and num(gone, "usage") > 3400, gone)


def crafts(g):
    n = 0
    for line in g.ask("Shuttles").split("\n"):
        m = re.match(r"(\S+) (air|orbital|none) hold (\S+) room (\S+)(?: full (\S+) kg (\S+)(?: checkFull (True|False) checkOver (True|False))?(?: launchFull (True|False) launchOver (True|False))?)?", line)
        check("shuttle line " + line, bool(m), "not read")
        if not m:
            continue
        n += 1
        if m[2] == "none":              # scrap: no law for it, so the hold that its own mod gave stands
            check(f"{m[1]} keeps its own hold", float(m[3]) not in (20000, 100000) and float(m[4]) == 0, line)
            print("  " + line)
            continue
        near("hold of " + m[1], float(m[3]), 100000 if m[2] == "orbital" else 20000)
        near("room of " + m[1], float(m[4]), 200 if m[2] == "orbital" else 0)
        if m[5]:
            near(f"{m[1]} filled with 200 stacks", float(m[5]), 200)
            check(f"{m[1]} room check ran", bool(m[7] or m[9]), line)
            if m[7]:
                check(f"{m[1]} accepts 200 stacks in load dialog", m[7] == "True", line)
                check(f"{m[1]} rejects 201 stacks in load dialog", m[8] == "False", line)
            if m[9]:
                check(f"{m[1]} launches at 200 stacks", m[9] == "True", line)
                check(f"{m[1]} stays down at 201 stacks", m[10] == "False", line)
        print("  " + line)
    check("shuttles were read", n >= 2, str(n))


def rewards(g):
    on = g.ask("Rewards", "150")
    for s in SWITCHES:
        g.ask("Set", s + "=false")
    off = g.ask("Rewards", "150")
    g.ask("Set", "defaults")
    (a, what_on), (b, what_off) = on.split(" what "), off.split(" what ")
    print("  rewards with the mod:   ", a)
    print("  rewards without the mod:", b)
    other = [(x, y) for x, y in zip(what_on.split("|"), what_off.split("|")) if x != y]
    check("the same rewards come out", not other, f"{len(other)} of 150 differ: {other[:3]}")
    check("no reward comes out empty", num(a, "empty") <= num(b, "empty"), a)
    check("the old weights are put away after a reward", a.endswith("counting 0"), a)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--sc", required=True)
    a.add_argument("--only", nargs="*", choices=["masses", "recipes", "wagons", "crafts", "rewards", "send"])
    a.add_argument("--advance", help="<command> TICKS runs the game on (HanSolo's run kit: --advance tools/advance.sh); needed for the part send")
    o = a.parse_args()
    if o.only and "send" in o.only and not o.advance:
        a.error("--only send needs --advance: nobody would be sent")
    g = Game(o.sc)
    for name, f in (("masses", masses), ("recipes", recipes), ("wagons", wagons), ("crafts", crafts), ("rewards", rewards)):
        if not o.only or name in o.only:
            f(g)
    if o.advance and (not o.only or "send" in o.only):
        send(g, o.advance)
    log = g.ask("Errors")
    check("no error in the log", log.startswith("0 errors"), log[:900])
    for x in faults[:40]:
        print("FAIL", x)
    print(f"{'PASS' if not faults else 'FAIL'} {passed} of {passed + len(faults)} checks")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
