#!/usr/bin/env python3
"""T_TAKE_APART_NO_COMPONENT (row plan_refurbished_take_apart, rule R_destroyable): a machine of this mod taken apart, or
destroyed, never leaves an Ancient Component. An offline read of the shipped defs and of the onboarding stamp; the live read
of the same rule is the scene sc_no_handouts (component machines_taken_apart_leave_no_component).

    python3 src/RimMandrake/WreckedMachines/selftest_wm_take_apart.py

The game's rule, read through RimSage on 2026-12-05 (Assembly-CSharp RimWorld/GenLeaving.cs, DoLeavingsFor): a building
that is not a frame leaves part of its costList (CostListAdjusted) in every DestroyMode that leaves resources, Deconstruct
included, and skips an entry only when `def.building.leavingsBlacklist` names its ThingDef (an entry of
`building.forcedCostLeavings` is left whole, before the blacklist is read). `leavings()` below restates that loop for the
cost entries; what it leaves out (killed leavings, a frame's container, slag) holds no costList entry of a built machine.

  defs_blacklist_component  every ThingDef of the mod whose costList holds RM_WM_AncientComponent names it in
                            building/leavingsBlacklist and not in building/forcedCostLeavings, so `leavings()` leaves none
  stamp_blacklists          onboard.py's stamp of a Refurbished level from a row whose refurbishCost holds the component
                            writes the same blacklist (so the next onboarded machine keeps the rule)
  plants                    a def with the blacklist taken out, and one with the component in forcedCostLeavings, read red

Exit 0 PASS; 1 FAIL; 2 COULD NOT LOOK (the Defs folder or onboard.py could not be read), never a verdict on the mod.
"""
import collections
import copy
import importlib.util
import os
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
COMPONENT = "RM_WM_AncientComponent"


def inherited_fields(d, parents, seen):
    """Resolve the component cost and the two building lists from local XML parents."""
    if d in seen:
        raise ValueError("cyclic ThingDef inheritance at " + (d.get("Name") or d.findtext("defName")))
    parent = parents.get(d.get("ParentName"))
    if parent is None or d.get("Inherit", "").lower() == "false":
        cost, black, forced = None, [], []
    else:
        cost, black, forced = inherited_fields(parent, parents, seen | {d})

    costs = d.find("costList")
    if costs is not None:
        entry = costs.find(COMPONENT)
        if entry is not None or costs.get("Inherit", "").lower() == "false":
            cost = entry

    building = d.find("building")
    if building is not None:
        if building.get("Inherit", "").lower() == "false":
            black, forced = [], []
        for tag, inherited in (("leavingsBlacklist", black), ("forcedCostLeavings", forced)):
            field = building.find(tag)
            if field is None:
                continue
            values = [] if field.get("Inherit", "").lower() == "false" else inherited
            values = values + field.findall("li")
            if tag == "leavingsBlacklist":
                black = values
            else:
                forced = values
    return cost, black, forced


def defs_with_component(root):
    """Return concrete defs with the effective cost and leavings fields that the check needs."""
    entries, parents = [], {}
    def_dir = os.path.join(root, "Defs")
    if not os.path.isdir(def_dir):
        raise FileNotFoundError(def_dir)
    for dp, dn, fs in os.walk(def_dir):
        for f in sorted(fs):
            if not f.endswith(".xml"):
                continue
            p = os.path.join(dp, f)
            for d in ET.parse(p).getroot().iter("ThingDef"):
                if d.get("Name"):
                    parents[d.get("Name")] = d
                if d.findtext("defName") and d.get("Abstract", "").lower() != "true":
                    entries.append((os.path.relpath(p, root), d))

    out = []
    for path, d in entries:
        cost, black, forced = inherited_fields(d, parents, set())
        if cost is None:
            continue
        resolved = ET.Element("ThingDef")
        ET.SubElement(resolved, "defName").text = d.findtext("defName")
        ET.SubElement(resolved, "costList").append(cost)
        building = ET.SubElement(resolved, "building")
        ET.SubElement(building, "leavingsBlacklist").extend(black)
        ET.SubElement(building, "forcedCostLeavings").extend(forced)
        out.append((path, resolved))
    return out


def leavings(d):
    """The cost entries a built (not frame) building of def `d` leaves, as GenLeaving.DoLeavingsFor reads them: forced
    entries whole, blacklisted entries skipped, the rest counted (any count above 0 may be left: the fraction is rounded at
    random). -> set of ThingDef names that can be left."""
    black = {(li.text or "").strip() for li in d.findall("building/leavingsBlacklist/li")}
    forced = {(li.text or "").strip() for li in d.findall("building/forcedCostLeavings/li")}
    out = set()
    for e in list(d.find("costList") if d.find("costList") is not None else []):
        if not isinstance(e.tag, str):
            continue
        if e.tag in forced:
            out.add(e.tag)
        elif e.tag not in black and int((e.text or "0").strip() or 0) > 0:
            out.add(e.tag)
    return out


def defs_faults(found):
    return ["%s: %s can leave an Ancient Component when taken apart" % (f, d.findtext("defName"))
            for f, d in found if COMPONENT in leavings(d)]


def _onboard():
    spec = importlib.util.spec_from_file_location("wm_onboard", os.path.join(HERE, "Source", "onboard.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def stamp_faults(ob):
    """Stamps the Refurbished level of a minimal donor and row through onboard.derive, and reads its leavings."""
    from lxml import etree
    donor = etree.fromstring(
        "<ThingDef ParentName='BuildingBase'><defName>Donor</defName><label>donor</label>"
        "<graphicData><texPath>Things/Donor</texPath></graphicData>"
        "<costList><Steel>260</Steel></costList><useHitPoints>true</useHitPoints>"
        "<statBases><WorkToBuild>5000</WorkToBuild><MaxHitPoints>450</MaxHitPoints><Beauty>-10</Beauty></statBases>"
        "<comps/></ThingDef>")
    row = etree.fromstring(
        "<Row><key>donor</key><label>donor</label><refurbished>RM_WM_Donor_Refurbished</refurbished>"
        "<kludged>RM_WM_Donor_Kludged</kludged><refurbishWork>4000</refurbishWork><kludgeWork>2000</kludgeWork>"
        "<refurbishCost><Steel>200</Steel><%s>1</%s></refurbishCost><kludgeCost><Steel>100</Steel></kludgeCost>"
        "<refurbishedMovable>true</refurbishedMovable><kludgedMovable>false</kludgedMovable></Row>" % (COMPONENT, COMPONENT))
    tx = collections.defaultdict(lambda: "text")   # every text the stamp asks for
    bad = []
    for level in ("Refurbished", "Kludged"):
        d = ob.derive(copy.deepcopy(donor), row, level, "donor", 99, tx, [])
        d = ET.fromstring(etree.tostring(d))
        has = d.find("costList/" + COMPONENT) is not None
        if has and COMPONENT in leavings(d):
            bad.append("the stamp's %s level costs the component and can leave it when taken apart" % level)
        if level == "Refurbished" and not has:
            bad.append("the stamp's Refurbished level lost the component from its costList (the fixture no longer reads the rule)")
    return bad


def inherited_cost_plant():
    """Only the concrete child with an inherited, unprotected cost should fail."""
    with tempfile.TemporaryDirectory() as root:
        defs = os.path.join(root, "Defs")
        os.mkdir(defs)
        with open(os.path.join(defs, "Parent.xml"), "w", encoding="utf-8") as f:
            f.write(f'<Defs><ThingDef Name="CostBase" Abstract="True"><costList><{COMPONENT}>1</{COMPONENT}>'
                    "</costList></ThingDef></Defs>")
        with open(os.path.join(defs, "Children.xml"), "w", encoding="utf-8") as f:
            f.write('<Defs><ThingDef ParentName="CostBase"><defName>Inherited_Refurbished</defName></ThingDef>'
                    '<ThingDef ParentName="CostBase"><defName>Protected</defName><building><leavingsBlacklist>'
                    f"<li>{COMPONENT}</li></leavingsBlacklist></building></ThingDef>"
                    '<ThingDef ParentName="CostBase"><defName>Overridden</defName><costList Inherit="False">'
                    "<Steel>1</Steel></costList></ThingDef></Defs>")
        faults = defs_faults(defs_with_component(root))
    return len(faults) == 1 and "Inherited_Refurbished" in faults[0]


def main():
    try:
        found = defs_with_component(HERE)
        ob = _onboard()
    except Exception as e:  # noqa: BLE001
        print("T_TAKE_APART_NO_COMPONENT: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e))
        return 2
    fails = []
    if not found:
        fails.append("no def of the mod costs the component: the read is blind (the rows' Refurbished levels cost one)")
    f1 = defs_faults(found)
    print("defs_blacklist_component: %d defs cost the component, %d can leave it (limit 0)" % (len(found), len(f1)))
    fails += f1
    f2 = stamp_faults(ob)
    print("stamp_blacklists: %s" % ("PASS" if not f2 else "FAIL"))
    fails += f2
    # plants: the read must go red on a def that lost its blacklist, and on one that forces the component back
    plants = 0
    if found:
        f, d = found[0]
        p1 = copy.deepcopy(d)
        b = p1.find("building")
        for lb in list(b.findall("leavingsBlacklist")) if b is not None else []:
            b.remove(lb)
        p2 = copy.deepcopy(d)
        b2 = p2.find("building")
        if b2 is None:
            b2 = ET.SubElement(p2, "building")
        ET.SubElement(ET.SubElement(b2, "forcedCostLeavings"), "li").text = COMPONENT
        plants = len(defs_faults([(f, p1), (f, p2)]))
    print("plants: %d of 2 read red" % plants)
    if plants != 2:
        fails.append("a planted def without the blacklist or with the component forced was not read red (%d of 2)" % plants)
    inherited_red = inherited_cost_plant()
    print("inherited cost plant: %s" % ("read red" if inherited_red else "missed"))
    if not inherited_red:
        fails.append("the inherited cost plant did not flag exactly the unprotected child")
    for m in fails:
        print("  - " + m)
    print("T_TAKE_APART_NO_COMPONENT: %s" % ("PASS" if not fails else "FAIL"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
