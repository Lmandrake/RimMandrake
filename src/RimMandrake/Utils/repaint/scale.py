#!/usr/bin/env python3
"""scale.py: how large the repaint of the base game's art is, as groups that a player knows, and every thing of the game that acts.

    scale.py count [--fresh] [--out FILE]   count, and write the list (design/concepts/BaroqueBasics/scale.json)
    scale.py show                           the list as one table, to read

The user, Dec 31 2026: "You are the only source of the entire list of items to repaint right now. So please take a moment to organize a simple
presentation for me to understand the scale of this undertaking, what's already done".

A THING here is one picture path of the game with all its pictures (a family of vanilla_repaint.py). `count` sorts every family of the census into one
group (`group`), reads its state from the book of the repaint (`state`), and reads the game's defs for the parts of a thing that act (`acts`).
`--fresh` reads the game again and stops when the census on disk is no longer what the game holds. It orders no drawing and changes no book.
Page: design/specs/2026-12-31-repaint-scale/boundary.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import vanilla_repaint as V  # noqa: E402  (it also puts Utils/clothes on the path: census.py reads the game's defs)

OUT = ROOT / "design/concepts/BaroqueBasics/scale.json"
LOOKS = ROOT / "design/concepts/BaroqueBasics/styles_families.json"

# id: (the name a player knows, why it is not painted in this undertaking or "")
GROUPS = {
    "furniture": ("Furniture: beds, seats, tables, shelves, lamps", ""),
    "benches": ("Workbenches and production", ""),
    "power": ("Power: generators and the battery", ""),
    "climate": ("Heat and cold", ""),
    "defence": ("Turrets and traps", ""),
    "joy": ("Recreation", ""),
    "misc": ("Consoles, scanners, pods and graves", ""),
    "faith": ("Ritual and ideoligion buildings", ""),
    "dlcmach": ("Gene, mech, deathrest and Anomaly machines", ""),
    "ship": ("Ship and gravship parts", ""),
    "styles": ("Ideoligion styles of furniture", ""),
    "ruins": ("Ruins and ancient things", ""),
    "found": ("Other things found on a map: sculptures, hives, monoliths, mech and ship parts", ""),
    "items": ("Items: food, medicine, resources", ""),
    "weapons": ("Weapons that lie on the floor", ""),
    "plants": ("Plants: crops and the wild plants that our biomes keep", ""),
    "floors": ("Floors and ground", ""),
    "filth": ("Rubble and marks on the floor", ""),
    "signs": ("Menu signs and icons", ""),
    "mechs": ("Mechanoids", ""),
    "entities": ("Entities of Anomaly", ""),
    "hair": ("Hair, beards and heads", ""),
    "walls": ("Walls, doors, fences, conduits: all that joins", "a wall's look is its material; doors wait for the four looks"),
    "clothes": ("Clothing and headgear", "painted by its own program (Utils/clothes)"),
    "effects": ("Effects: sparks, smoke, shots, glows", "drawn by shaders and in motion; not painted"),
    "spots": ("Spots, blueprints, unfinished things, cocoons", "marks of the interface and things nobody looks at"),
    "otherplants": ("Plants that do not grow on our planet", "our biomes do not keep them"),
    "ourmods": ("Pictures of our own mods that still show a borrowed drawing", "not the base game: the art of our own mods"),
    "shipped": ("Things that a mod of ours already draws", "a mod of ours ships this picture"),
}
MENU = {"Furniture": "furniture", "Production": "benches", "Power": "power", "Temperature": "climate", "Security": "defence", "Joy": "joy", "Misc": "misc", "Ideology": "faith",
        "Floors": "faith", "Biotech": "dlcmach", "Anomaly": "dlcmach", "Odyssey": "ship", "Ship": "ship", "Structure": "furniture"}
CATS = {"Icon": "signs", "Hair": "hair", "Machine": "mechs", "Entity": "entities", "Style": "styles", "ground": "floors", "Filth": "filth", "Plant": "plants"}
EFFECTS = ("Mote", "Projectile", "Ethereal", "Attachment", "PsychicEmitter", "")
STATES = ("painted", "not_right", "refused", "drawing", "open")          # refused: the image service will not draw it, so no further round helps


def group(f: dict) -> str:
    """The one group of a family. A family that vanilla_repaint.py does not paint (tier None) goes to the group that says why."""
    if f["cat"] == "Donor":
        return "ourmods"
    if V.tier(f) is None:
        return ("clothes" if f["apparel"] else "walls" if f["link"] or "Door" in f["cls"] or any("Door" in x for x in f["names"]) else "shipped" if f["ours"] else
                "effects" if f["cat"] in EFFECTS or f["cat"] == "Filth" else "otherplants" if f["cat"] == "Plant" else "spots")
    if f["cat"] in CATS:
        return CATS[f["cat"]]
    if f["cat"] == "Item":
        return "weapons" if f["weapon"] or f["cls"] == "" and "weapon" in f["path"] else "items"
    if f["desig"]:
        return MENU.get(f["desig"], "misc")
    n = f["names"][0]
    return "ruins" if n.startswith("Ancient") or "ancient" in f["path"] or "ruins" in f["path"] else "found"


def state(f: dict, b: dict) -> str:
    t = b["things"].get(f["id"])
    return "open" if not t else {"PASS": "painted", "REDO": "not_right", "REFUSED": "refused"}.get(t["verdict"], "drawing")


# ------------------------------------------------------------------ the parts of a thing that act
BARS = {"Building_Battery", "Building_FermentingBarrel", "Building_MechCharger", "Building_MechGestator"}      # each calls GenDraw.DrawFillableBar (read in the 1.7 source)
JOBS = re.compile(r"FermentingBarrel|MechGestator|GrowthVat|GeneAssembler|GeneExtractor|SubcoreScanner|MechCharger|WastepackAtomizer|HoldingPlatform|BioferriteHarvester|"
                  r"Electroharvester|PlantGrower|NutrientPasteDispenser|CryptosleepCasket")
FILLS = re.compile(r"Sarcophagus|Building_Grave|GibbetCage")          # the game draws another picture when a body lies in it
JOB_COMPS = re.compile(r"BiosculpterPod/|NeuralSupercharger|DeepDrill|Deathrest|ThingContainer|WasteProducer|Scanner|TerrainPump")
# what a tag means, in the words of the page
TAGS = {"nopower": "a sign when it has no power or is switched off", "broken": "a sign when it is broken", "nofuel": "a sign when the fuel is out",
        "fuelbar": "a fuel bar on the map", "bar": "a bar of its own (charge, progress)", "turns": "a part that turns", "fire": "a fire drawn on it", "light": "light on the ground round it",
        "smoke": "smoke, sparks or puffs", "second": "a second picture when it is full or empty", "door": "it slides open", "work": "a worker stands at it", "heat": "it heats or cools the room",
        "store": "the stored things lie on it", "job": "a job runs inside it", "trap": "armed until it goes off", "pod": "it loads and launches", "fuel": "it burns fuel",
        "power": "it uses power", "switch": "a player can switch it off"}


def acts(d) -> set[str]:
    """The tags of one merged ThingDef of the game: what acts in it, and what the game shows of that today."""
    txt = lambda t: (d.findtext(t) or "").strip()
    cls, comps = txt("thingClass"), {(li.get("Class") or "") + "/" + (li.findtext("compClass") or ""): li for li in d.findall("comps/li")}
    first = lambda rx: next((li for k, li in comps.items() if re.search(rx, k)), None)
    has = lambda rx: first(rx) is not None
    t = set()
    if has("CompPowerTrader"):
        t |= {"power", "nopower"}
    if has("Flickable"):
        t.add("switch")
    if has("Breakdownable"):
        t.add("broken")
    fuel = first("CompProperties_Refuelable")
    if fuel is not None:
        t.add("fuel")
        if (fuel.findtext("drawOutOfFuelOverlay") or "true").strip().lower() != "false":
            t.add("nofuel")
        if (fuel.findtext("drawFuelGaugeInMap") or "").strip().lower() == "true":
            t.add("fuelbar")
    if has("CompProperties_Battery"):
        t |= {"battery", "bar"}
    if has("CompPowerPlant"):
        t.add("maker")
        if has("CompPowerPlant(Wind|Solar)"):
            t.add("bar")
        if has("CompPowerPlant(Wind|Water)"):
            t.add("turns")
    if cls in BARS:
        t.add("bar")
    if has("Glower"):
        t.add("light")
    if has("HeatPusher|TempControl") or cls in ("Building_Vent", "Building_Cooler", "Building_Heater"):
        t.add("heat")
    if has("TempControl") or cls in ("Building_Vent", "Building_Cooler", "Building_Heater") or "heat" in t and "fuel" in t and not has("Glower|FireOverlay") and "WorkTable" not in cls:
        t.add("climate")
    if cls.startswith("Building_WorkTable") or cls == "Building_ResearchBench":
        t.add("work")
    if d.find("building/turretGunDef") is not None:
        t |= {"turret", "turns"}
    if "Door" in cls:
        t.add("door")
    if has("EmptyStateGraphic"):
        t.add("second")
    if has("FireOverlay"):
        t.add("fire")
    if has("FleckEmitter|MoteEmitter|SmokeCloudMaker|FireBurst"):
        t.add("smoke")
    if cls in ("Building_Storage", "Building_Bookcase", "Building_OutfitStand", "Building_KidOutfitStand") or has("CompEggContainer"):
        t.add("store")
    if JOBS.search(cls) and (cls != "Building_PlantGrower" or "power" in t) or has(JOB_COMPS.pattern):
        t.add("job")
    if FILLS.search(cls):
        t |= {"store", "second"}
    if (d.findtext("building/isTrap") or "").strip().lower() == "true":
        t.add("trap")
    if has("Transporter|Launchable|Shuttle|ShipPart|Gravship") or cls in ("Building_GravEngine", "Building_ShipReactor", "Building_ShipComputerCore"):
        t.add("pod")
    return t


# id: (the name on the page, the rule)
ACTING = {
    "turrets": "Turrets",
    "doors": "Doors",
    "makers": "Generators and the battery",
    "found": "Found things that act: ancient machines, mech and ship parts, crates",
    "traps": "Traps",
    "fire": "Fire and fuel: campfire, torches, braziers, fuelled stove and smithy",
    "powerbench": "Benches that run on power",
    "handbench": "Hand benches",
    "climate": "Heaters, coolers and vents",
    "lights": "Electric lights",
    "jobs": "Vats, pods and machines with a job inside",
    "storage": "Storage that fills: shelves, bookcases, outfit stands",
    "pods": "Pods, shuttles, ship and gravship parts",
    "plugged": "Screens, consoles, scanners and other plugged-in machines",
}


def acting(t: set[str], built: bool) -> str | None:
    """The family of a thing that acts; None: nothing in it acts."""
    if "turret" in t:
        return "turrets" if built else "found"
    if "door" in t:
        return "doors"
    if not built:
        return "found" if t & {"power", "maker", "fuel", "light", "second", "smoke", "job", "bar", "pod", "fire", "climate", "trap"} else None
    if t & {"battery", "maker"}:
        return "makers"
    if "climate" in t:
        return "climate"
    if "trap" in t:
        return "traps"
    if "pod" in t:
        return "pods"
    if "work" in t:
        return "fire" if "fuel" in t else "powerbench" if "power" in t else "handbench"
    if "fire" in t or "fuel" in t and "power" not in t:
        return "fire"
    if "job" in t:
        return "jobs"
    if "store" in t:
        return "storage"
    if "power" in t:
        return "lights" if "light" in t and not t & {"broken"} else "plugged"
    return None


def read_acts() -> dict:
    """{def name: tags} for every thing of the game that is a building. The game's defs are read with their parents merged."""
    import census
    return {(d.findtext("defName") or "").strip(): sorted(acts(d)) for _, d in census.load_defs({"ThingDef"}) if (d.findtext("category") or "").strip() == "Building"}


# ------------------------------------------------------------------ the count
def count(fams: list[dict], cen: list[dict], b: dict, looks: dict, acts_of: dict) -> dict:
    """The list. `fams`: the families that vanilla_repaint.py paints (with id and tier); `cen`: every family of the census."""
    painted_id = {f["path"]: f for f in fams}
    look_of = {n: x["looks"] for x in looks["families"] for n in x["defs"]}
    groups = {g: dict(id=g, name=n, out=why, things=0, pictures=0, looks4=0, looks2=0, acting=0, examples=[], **{s: 0 for s in STATES}, **{s + "_pictures": 0 for s in STATES})
              for g, (n, why) in GROUPS.items()}
    rows = []
    for f in cen:
        g, me = groups[group(f)], painted_id.get(f["path"])
        n = max(len(f["pics"]), 1)
        g["things"] += 1
        g["pictures"] += n
        if len(g["examples"]) < 8:
            g["examples"].append(f["names"][0])
        st = None
        if me is not None and not g["out"]:
            st = state(me, b)
            g[st] += 1
            g[st + "_pictures"] += n
        elif not g["out"]:
            raise RuntimeError("%s stands in the painted group %s and vanilla_repaint.py does not paint it" % (f["path"], g["id"]))
        thing = f["cat"] == "Building"            # a menu sign of a bench carries the bench's name and is no bench
        lk = max((look_of.get(x, 1) for x in f["names"]), default=1) if thing else 1
        act = sorted({a for x in f["names"] for a in [acting(set(acts_of.get(x, ())), bool(f["desig"]))] if a}) if thing else []
        if lk > 1:
            g["looks%d" % lk] += 1
        g["acting"] += bool(act)
        rows.append(dict(id=me["id"] if me else None, path=f["path"], name=f["names"][0], label=f.get("label", ""), group=g["id"], state=st, pictures=n,
                         masks=sum(1 for p in f["pics"] if p.get("mask")), looks=lk, acting=act))
    fam_act = {k: dict(id=k, name=v, things=[], shows=Counter()) for k, v in ACTING.items()}
    built = {x for f in cen if f["desig"] for x in f["names"]}
    for name, tags in sorted(acts_of.items()):
        a = acting(set(tags), name in built)
        if a:
            fam_act[a]["things"].append(name)
            fam_act[a]["shows"].update(t for t in tags if t in TAGS)
    for a in fam_act.values():
        a["shows"] = dict(sorted(a["shows"].items(), key=lambda kv: -kv[1]))
    inn = [g for g in groups.values() if not g["out"]]
    total = {k: sum(g[k] for g in inn) for k in ("things", "pictures", *STATES, *(s + "_pictures" for s in STATES))}
    return dict(counted=time.strftime("%Y-%m-%d %H:%M %Z"), groups=list(groups.values()), total=total, outside=dict(things=sum(g["things"] for g in groups.values() if g["out"]),
                pictures=sum(g["pictures"] for g in groups.values() if g["out"])), acting=list(fam_act.values()), tags=TAGS, things=rows)


def fresh(cen: list[dict]) -> str:
    """'' when the game holds what the census on disk says; else what differs. Reads the game's defs and pictures again (about a minute)."""
    now, old = {f["path"]: len(f["pics"]) for f in V.read_game()}, {f["path"]: len(f["pics"]) for f in cen if f["cat"] != "Donor" and f.get("pack") != "ours"}
    extra = {f["path"] for f in json.loads((V.WORK / "extra.json").read_text())} if (V.WORK / "extra.json").is_file() else set()
    old = {k: v for k, v in old.items() if k not in extra}
    gone, new, other = sorted(set(old) - set(now)), sorted(set(now) - set(old)), sorted(k for k in set(old) & set(now) if old[k] != now[k])
    return "" if not (gone or new or other) else "the census on disk is stale: %d gone, %d new, %d with another count of pictures (first: %s). Run vanilla_repaint.py census." % (
        len(gone), len(new), len(other), (gone + new + other)[0])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("count"); p.add_argument("--fresh", action="store_true"); p.add_argument("--out", type=Path, default=OUT)
    sub.add_parser("show")
    a = ap.parse_args(argv)
    if a.cmd == "count":
        cen = V.read_census()
        if a.fresh:
            stale = fresh(cen)
            if stale:
                raise SystemExit("NOT COUNTED: " + stale)
        got = count(V.families(), cen, V.book(), json.loads(LOOKS.read_text()), read_acts())
        got["fresh"] = bool(a.fresh)
        a.out.write_text(json.dumps(got, indent=1) + "\n")
        print("%d things in the undertaking (%d pictures), %d painted; %d things outside it; written to %s" % (got["total"]["things"], got["total"]["pictures"], got["total"]["painted"], got["outside"]["things"], a.out))
    got = json.loads((a.out if a.cmd == "count" else OUT).read_text())
    if a.cmd == "show":
        print("counted %s" % got["counted"])
        for g in got["groups"]:
            print("%-11s %5d things %5d pictures | painted %4d  not right %3d  refused %3d  drawing %3d  open %3d | 4 looks %2d  2 looks %2d  acts %3d | %s%s" % (
                g["id"], g["things"], g["pictures"], g["painted"], g["not_right"], g["refused"], g["drawing"], g["open"], g["looks4"], g["looks2"], g["acting"], g["name"], "  (OUTSIDE: %s)" % g["out"] if g["out"] else ""))
        for x in got["acting"]:
            print("%-11s %3d  %s | %s" % (x["id"], len(x["things"]), x["name"], x["shows"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
