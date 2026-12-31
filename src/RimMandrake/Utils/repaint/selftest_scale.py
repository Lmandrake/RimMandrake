#!/usr/bin/env python3
"""selftest_scale.py: a small game is sorted into groups, its states are read from a book, and the parts of its things that act are read from defs.

Page: design/specs/2026-12-31-repaint-scale/boundary.md; each `t_` function is one promise by name. A temporary work folder with a census and a book
written here; the game is not read, no model is asked and nothing is drawn.

    python3 src/RimMandrake/Utils/repaint/selftest_scale.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOM = Path(tempfile.mkdtemp(prefix="scale_"))
os.environ.update(RM_REPAINT_WORK=str(ROOM / "vanilla_repaint"), ARTPIPE_STATE_DIR=str(ROOM / "queue"))
sys.path.insert(0, str(HERE))
import scale as S  # noqa: E402

V, FAILS = S.V, []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + ("  (%s)" % detail if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def fam(path: str, name: str, cat: str = "Building", n: int = 1, **kw) -> dict:
    """One family of the census, in the form that vanilla_repaint.py census writes."""
    f = dict(path=path, names=[name], pack="Core", pics=[dict(key="%s%d" % (path, i), file="x.png", mask=None) for i in range(n)], stuff=False, colours=[], ours=False,
             plant=False, apparel=False, link="", weapon=False, label=name.lower(), desc="", cat=cat, cls="Building", gc="Graphic_Single", shader="", draw=[1.0, 1.0],
             grown=None, desig="", tcat=[])
    f.update(kw)
    return f


def game() -> list[dict]:
    return [
        fam("things/building/furniture/bed", "Bed", n=4, desig="Furniture", cls="Building_Bed"),
        fam("things/building/production/smithy", "ElectricSmithy", n=3, desig="Production", cls="Building_WorkTable"),
        fam("things/building/power/battery", "Battery", desig="Power", cls="Building_Battery"),
        fam("things/building/security/turret", "Turret_MiniTurret", n=2, desig="Security", cls="Building_TurretGun"),
        fam("things/building/ruins/ancientturret", "AncientSecurityTurret", cls="Building_TurretGun"),
        fam("things/building/misc/hive", "Hive"),
        fam("things/item/resource/steel", "Steel", cat="Item", n=3, cls="ThingWithComps"),
        fam("things/item/equipment/weaponranged/revolver", "Gun_Revolver", cat="Item", weapon=True, cls="ThingWithComps"),
        fam("ui/icons/electricsmithy_menuicon", "ElectricSmithy", cat="Icon", cls=""),
        fam("things/building/linked/wall", "Wall", link="Basic", desig="Structure"),
        fam("things/building/door/door", "Door", n=2, desig="Structure", cls="Building_Door"),
        fam("things/pawn/humanlike/apparel/duster", "Apparel_Duster", cat="Item", n=5, apparel=True),
        fam("things/mote/spark", "Mote_Spark", cat="Mote", cls="MoteThrown"),
        fam("things/building/ours/still", "RM_Still", n=2, ours=True, desig="Production"),
        fam("things/building/donor/pump", "RM_Pump", cat="Donor", n=2),
    ]


def painted(cen: list[dict]) -> list[dict]:
    """What V.families() gives for this census: the same tier rule and the same id."""
    return [dict(f, tier=V.tier(f), id=re.sub(r"[^a-z0-9]+", "_", f["path"].replace("things/", "", 1))) for f in cen if V.tier(f) is not None]


BOOK = {"sheets": {}, "things": {"building_furniture_bed": {"verdict": "PASS"}, "building_production_smithy": {"verdict": "REDO"},
                                 "item_equipment_weaponranged_revolver": {"verdict": "REFUSED"}, "building_power_battery": {"verdict": None},
                                 "item_resource_steel": {"verdict": "PASS"}}}
LOOKS = {"families": [{"family": "beds", "looks": 4, "defs": ["Bed"]}, {"family": "benches", "looks": 2, "defs": ["ElectricSmithy"]}]}
ACTS = {"Bed": [], "ElectricSmithy": ["broken", "nopower", "power", "switch", "work"], "Battery": ["bar", "battery"], "Turret_MiniTurret": ["power", "turns", "turret"],
        "AncientSecurityTurret": ["turns", "turret"], "Hive": [], "Door": ["door"], "Wall": []}


def counted(cen=None, book=None) -> dict:
    cen = game() if cen is None else cen
    return S.count(painted(cen), cen, BOOK if book is None else book, LOOKS, ACTS)


def thing_def(xml: str):
    return ET.fromstring("<ThingDef>%s</ThingDef>" % xml)


# ------------------------------------------------------------------ the promises
def t_every_thing_has_one_group() -> None:
    cen, got = game(), counted()
    where = {r["name"] + "/" + r["path"]: r["group"] for r in got["things"]}
    check("every family of the census is one line of the list", len(got["things"]) == len(cen) and len(where) == len(cen), "%d of %d" % (len(got["things"]), len(cen)))
    check("each group is a known group", set(where.values()) <= set(S.GROUPS), str(set(where.values()) - set(S.GROUPS)))
    want = {"Bed": "furniture", "ElectricSmithy/things": "benches", "Battery": "power", "Turret_MiniTurret": "defence", "AncientSecurityTurret": "ruins", "Hive": "found",
            "Steel": "items", "Gun_Revolver": "weapons", "ElectricSmithy/ui": "signs", "Wall": "walls", "Door": "walls", "Apparel_Duster": "clothes", "Mote_Spark": "effects",
            "RM_Still": "shipped", "RM_Pump": "ourmods"}
    wrong = {k: g for k, g in where.items() for w, x in want.items() if k.startswith(w) and g != x}
    check("each thing stands in the group that a player would look in", not wrong and len(want) == len(cen), str(wrong))
    out = {g["id"]: g["out"] for g in got["groups"]}
    lost = [r["name"] for r in got["things"] if r["id"] is None and not out[r["group"]]]
    check("a family that the repaint does not paint stands in a group that says why", not lost and all(out[g] for g in ("walls", "clothes", "effects", "shipped", "ourmods")), str(lost))
    odd = fam("things/building/furniture/lamp", "StandingLamp", desig="Furniture")
    try:
        S.count(painted(cen), cen + [odd], BOOK, LOOKS, ACTS)                  # a family of a painted group that the painter's list lacks
        said = ""
    except RuntimeError as e:
        said = str(e)
    check("a family of a painted group that the repaint does not paint stops the count with its path", "things/building/furniture/lamp" in said, said or "no stop")


def t_the_state_is_the_books() -> None:
    st = {r["name"] + "/" + r["group"]: r["state"] for r in counted()["things"]}
    want = {"Bed/furniture": "painted", "ElectricSmithy/benches": "not_right", "Gun_Revolver/weapons": "refused", "Battery/power": "drawing", "Steel/items": "painted",
            "Hive/found": "open", "Turret_MiniTurret/defence": "open"}
    check("PASS is painted, REDO is not right, REFUSED is refused, no verdict is with the painter, no line is open", all(st.get(k) == v for k, v in want.items()),
          str({k: st.get(k) for k in want if st.get(k) != want[k]}))
    b = json.loads(json.dumps(BOOK))
    b["things"]["building_furniture_bed"]["verdict"] = "REDO"
    st = {r["name"]: r["state"] for r in counted(book=b)["things"]}
    check("another verdict in the book is another state in the list", st["Bed"] == "not_right", st["Bed"])


def t_the_sums_agree() -> None:
    cen, got = game(), counted()
    gs = got["groups"]
    check("the things of all groups are the families of the census", sum(g["things"] for g in gs) == len(cen), "%d of %d" % (sum(g["things"] for g in gs), len(cen)))
    check("the pictures of all groups are the pictures of the census", sum(g["pictures"] for g in gs) == sum(len(f["pics"]) for f in cen))
    inn = [g for g in gs if not g["out"]]
    bad = [g["id"] for g in inn if sum(g[s] for s in S.STATES) != g["things"] or sum(g[s + "_pictures"] for s in S.STATES) != g["pictures"]]
    check("the five states of a painted group add up to its things and its pictures", not bad, str(bad))
    t = got["total"]
    check("the total is the painted groups, and the rest is outside", t["things"] + got["outside"]["things"] == len(cen) and t["things"] == sum(t[s] for s in S.STATES)
          and t["things"] == 9 and t["painted"] == 2 and t["not_right"] == 1 and t["refused"] == 1 and t["drawing"] == 1 and t["open"] == 4 and t["painted_pictures"] == 7, str(t))
    check("a thing outside the undertaking has no state", all(r["state"] is None for r in got["things"] if r["group"] in ("walls", "clothes", "effects", "shipped", "ourmods"))
          and all(sum(g[s] for s in S.STATES) == 0 for g in gs if g["out"]))


def t_what_acts_is_read_from_the_def() -> None:
    bench = S.acts(thing_def('<thingClass>Building_WorkTable</thingClass><comps><li Class="CompProperties_Power"><compClass>CompPowerTrader</compClass><basePowerConsumption>210'
                             '</basePowerConsumption></li><li Class="CompProperties_Flickable"/><li Class="CompProperties_Breakdownable"/></comps>'))
    check("a comp line with no lines inside it counts", {"switch", "broken"} <= bench, str(sorted(bench)))
    check("a powered bench: power, its sign, and a worker", {"power", "nopower", "work"} <= bench and "fuel" not in bench, str(sorted(bench)))
    fire = S.acts(thing_def('<thingClass>Building</thingClass><comps><li Class="CompProperties_Refuelable"><fuelCapacity>20</fuelCapacity></li><li Class="CompProperties_Glower">'
                            '<glowRadius>10</glowRadius></li><li Class="CompProperties_FireOverlay"><fireSize>1</fireSize></li></comps>'))
    check("a campfire: fuel, the out-of-fuel sign, fire and light", {"fuel", "nofuel", "fire", "light"} <= fire and "fuelbar" not in fire and "power" not in fire, str(sorted(fire)))
    quiet = S.acts(thing_def('<comps><li Class="CompProperties_Refuelable"><drawOutOfFuelOverlay>false</drawOutOfFuelOverlay><drawFuelGaugeInMap>true</drawFuelGaugeInMap></li></comps>'))
    check("a fuel line that switches the sign off gives no sign, and a gauge line gives the bar", "nofuel" not in quiet and {"fuel", "fuelbar"} <= quiet, str(sorted(quiet)))
    batt = S.acts(thing_def('<thingClass>Building_Battery</thingClass><comps><li Class="CompProperties_Battery"><storedEnergyMax>600</storedEnergyMax></li></comps>'))
    check("the battery draws a bar and uses no power", {"battery", "bar"} <= batt and "power" not in batt, str(sorted(batt)))
    wind = S.acts(thing_def('<comps><li Class="CompProperties_Power"><compClass>CompPowerPlantWind</compClass></li></comps>'))
    check("the wind turbine makes power, turns and draws a bar", {"maker", "turns", "bar"} <= wind and "nopower" not in wind, str(sorted(wind)))
    gun = S.acts(thing_def('<thingClass>Building_TurretGun</thingClass><building><turretGunDef>Gun_MiniTurret</turretGunDef></building>'))
    check("a turret is read from its building lines", {"turret", "turns"} <= gun, str(sorted(gun)))
    check("a door, a trap and a grave are read from class and building lines", "door" in S.acts(thing_def("<thingClass>Building_Door</thingClass>"))
          and "trap" in S.acts(thing_def("<building><isTrap>true</isTrap></building>")) and {"store", "second"} <= S.acts(thing_def("<thingClass>Building_Sarcophagus</thingClass>")))
    check("a thing with nothing that acts has no tag", S.acts(thing_def("<thingClass>Building</thingClass><comps/>")) == set())
    check("each tag that the page words has words", all(S.TAGS[t] for t in ("nopower", "broken", "nofuel", "fuelbar", "bar", "turns", "fire", "light", "second")))


def t_one_acting_family_for_one_thing() -> None:
    a = S.acting
    rows = [({"turret", "turns", "power"}, True, "turrets"), ({"turret", "turns"}, False, "found"), ({"door"}, True, "doors"), ({"door"}, False, "doors"),
            ({"battery", "bar"}, True, "makers"), ({"maker", "fuel", "power"}, True, "makers"), ({"climate", "heat", "power", "nopower"}, True, "climate"), ({"trap"}, True, "traps"),
            ({"pod", "fuel"}, True, "pods"), ({"work", "fuel", "heat"}, True, "fire"), ({"work", "power", "nopower"}, True, "powerbench"), ({"work"}, True, "handbench"),
            ({"fire", "fuel", "light"}, True, "fire"), ({"job", "power"}, True, "jobs"), ({"store"}, True, "storage"), ({"power", "nopower", "light"}, True, "lights"),
            ({"power", "nopower", "light", "broken"}, True, "plugged"), ({"power", "nopower"}, True, "plugged"), ({"power", "nopower"}, False, "found"),
            ({"maker"}, False, "found"), ({"climate", "heat"}, False, "found"), ({"trap"}, False, "found"),       # a machine that a player cannot build
            (set(), True, None), (set(), False, None), ({"heat"}, True, None), ({"store"}, False, None)]
    wrong = [(sorted(t), b, a(set(t), b), w) for t, b, w in rows if a(set(t), b) != w]
    check("each thing follows the first rule that fits", not wrong, str(wrong))
    check("every family that the rule can name is a family of the page", {w for _, _, w in rows if w} == set(S.ACTING), str(set(S.ACTING) ^ {w for _, _, w in rows if w}))
    got = counted()
    of = {x["id"]: x["things"] for x in got["acting"]}
    check("the list names each acting thing in one family", of["turrets"] == ["Turret_MiniTurret"] and of["found"] == ["AncientSecurityTurret"] and of["makers"] == ["Battery"]
          and of["powerbench"] == ["ElectricSmithy"] and of["doors"] == ["Door"] and sum(len(v) for v in of.values()) == 5, str(of))
    shows = {x["id"]: x["shows"] for x in got["acting"]}
    check("and counts what the game shows today in that family", shows["powerbench"] == {"broken": 1, "nopower": 1, "power": 1, "switch": 1, "work": 1} and shows["makers"] == {"bar": 1},
          str(shows["powerbench"]))


def t_a_menu_sign_is_no_bench() -> None:
    got = counted()
    sign, bench = (next(r for r in got["things"] if r["name"] == "ElectricSmithy" and r["group"] == g) for g in ("signs", "benches"))
    check("the bench takes its looks and acts", bench["looks"] == 2 and bench["acting"] == ["powerbench"], str(bench))
    check("the sign with the bench's name takes no look and has no acting part", sign["looks"] == 1 and sign["acting"] == [], str(sign))
    g = {x["id"]: x for x in got["groups"]}
    check("the groups count it so", g["signs"]["looks2"] == 0 and g["signs"]["acting"] == 0 and g["benches"]["looks2"] == 1 and g["benches"]["acting"] == 1
          and g["furniture"]["looks4"] == 1 and g["signs"]["things"] == 1, str(g["signs"]))


def write_work(cen: list[dict]) -> None:
    V.WORK.mkdir(parents=True, exist_ok=True)
    (V.WORK / "census.json").write_text(json.dumps([f for f in cen if f["cat"] != "Donor"]))
    (V.WORK / "extra.json").write_text(json.dumps([f for f in cen if f["cat"] == "Donor"]))
    (V.WORK / "book.json").write_text(json.dumps(BOOK))


def run(args: list[str]) -> str:
    try:
        S.main(args)
        return ""
    except SystemExit as e:
        return str(e)


def t_a_stale_census_stops_the_count() -> None:
    cen = game()
    write_work(cen)
    in_game = [f for f in cen if f["cat"] != "Donor"]
    out = ROOM / "scale.json"
    out.write_text("the old list\n")
    keep = V.read_game, S.read_acts, S.LOOKS
    looks = ROOM / "styles_families.json"
    looks.write_text(json.dumps(LOOKS))
    S.read_acts, S.LOOKS = (lambda: ACTS), looks
    try:
        smithy, steel = in_game[1], in_game[6]
        for what, first, now in (("the game holds a family that the census lacks", "things/building/new/thing", in_game + [fam("things/building/new/thing", "NewThing")]),
                                 ("the game lacks a family that the census holds", smithy["path"], [f for f in in_game if f is not smithy]),
                                 ("the game holds another number of pictures", steel["path"], [dict(f, pics=f["pics"][:1]) if f is steel else f for f in in_game])):
            V.read_game = lambda now=now: now
            said = run(["count", "--fresh", "--out", str(out)])
            check("%s: NOT COUNTED, and the list stays" % what, said.startswith("NOT COUNTED") and "stale" in said and out.read_text() == "the old list\n", said or "it counted")
            check("%s: the first difference is named" % what, "(first: %s)" % first in said, said or "it counted")
        V.read_game = lambda: in_game
        said = run(["count", "--fresh", "--out", str(out)])
        got = json.loads(out.read_text()) if not said else {}
        check("the game as the census has it: counted with the states of the book, and the list says that it is fresh",
              not said and got.get("fresh") is True and got["total"]["things"] == 9 and got["total"]["painted"] == 2 and got["total"]["not_right"] == 1 and got["total"]["refused"] == 1, said or str(got.get("total")))
        V.read_game = lambda: 1 / 0
        said = run(["count", "--out", str(out)])
        check("without --fresh the game is not read, and the list says so", not said and json.loads(out.read_text())["fresh"] is False, said)
    finally:
        V.read_game, S.read_acts, S.LOOKS = keep


def t_the_count_changes_nothing() -> None:
    write_work(game())
    out, looks = ROOM / "out/scale.json", ROOM / "styles_families.json"
    out.parent.mkdir(exist_ok=True)
    looks.write_text(json.dumps(LOOKS))
    seen = lambda: {str(p.relative_to(ROOM)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(ROOM.rglob("*")) if p.is_file() and p != out}
    before = seen()
    keep = S.read_acts, S.LOOKS
    S.read_acts, S.LOOKS = (lambda: ACTS), looks
    try:
        said = run(["count", "--out", str(out)])
    finally:
        S.read_acts, S.LOOKS = keep
    after = seen()
    check("count writes its list", not said and out.is_file() and json.loads(out.read_text())["total"]["things"] == 9, said)
    check("the census and the book stay byte for byte, and no other file comes", before == after and "vanilla_repaint/book.json" in before,
          str(sorted(set(before) ^ set(after)) or [k for k in before if before[k] != after.get(k)]))
    check("no order goes to a painter", not (ROOM / "queue").exists() or not any((ROOM / "queue").rglob("*.json")))


def main() -> int:
    try:
        t_every_thing_has_one_group()
        t_the_state_is_the_books()
        t_the_sums_agree()
        t_what_acts_is_read_from_the_def()
        t_one_acting_family_for_one_thing()
        t_a_menu_sign_is_no_bench()
        t_a_stale_census_stops_the_count()
        t_the_count_changes_nothing()
        text = Path(__file__).read_text()
        lost = [n for n in re.findall(r"^def (t_\w+)", text, re.M) if "        %s()\n" % n not in text]
        check("no test is forgotten", not lost, str(lost))
    finally:
        shutil.rmtree(ROOM, ignore_errors=True)
    print("%d check(s) failed" % len(FAILS) if FAILS else "all green")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
