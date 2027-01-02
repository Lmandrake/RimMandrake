#!/usr/bin/env python3
"""selftest_lightsaber_numbers.py: every lightsaber carries the Armoury's numbers, whichever way the lightsaber mod holds its tools.

"Star Wars : The Force - Lightsaber" has held the tools of its swords on the abstract Force_LightsaberBase, and on each sword (its builds for
RimWorld 1.6 and 1.7 of December 2026). Patches that aimed at one place stopped at the first miss on the user's whole list (2027-01-01) and
left the donor's numbers on the swords. This test runs the Armoury's real patches for that mod, in the game's file order, over small copies of
both shapes, a mix, a sword that nobody here knew, and a mod without the crossguard sword. Exit 0 = clean.

    selftest_lightsaber_numbers.py [--donor FOLDER]    also read the donor's own Defs (a version folder such as .../3466124712/1.7)
"""
import copy
import glob
import os
import sys
import tempfile

from lxml import etree as E

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = "Star Wars : The Force - Lightsaber"
WANT = {"hilt": (15.0, 0.0), "point": (35.0, 0.0), "edge": (35.0, 0.0)}


def patch_files(root=os.path.join(HERE, "Patches")):
    """The game's order: the files of the folder itself, then those of its subfolders."""
    files = glob.glob(os.path.join(root, "**", "*.xml"), recursive=True)
    return sorted(files, key=lambda f: (os.path.dirname(f) != root, f))


def run(op, doc, misses):
    """One operation on the document; False when it fails, as in the game. A failed step ends its sequence."""
    cls = op.get("Class")
    if cls == "PatchOperationSequence":
        return all(run(o, doc, misses) for o in op.findall("operations/li"))
    if cls == "PatchOperationFindMod":
        hit = MOD in {li.text for li in op.findall("mods/li")}
        branch = op.find("match" if hit else "nomatch")
        return branch is None or run(branch, doc, misses)
    nodes = doc.getroottree().xpath("/" + op.findtext("xpath").strip().lstrip("/"))
    if cls == "PatchOperationConditional":
        branch = op.find("match" if nodes else "nomatch")
        return branch is None or run(branch, doc, misses)
    if cls not in ("PatchOperationAdd", "PatchOperationReplace", "PatchOperationRemove"):
        raise ValueError("this test cannot run a " + str(cls))
    for n in nodes:
        value = [copy.deepcopy(v) for v in (op.find("value") if op.find("value") is not None else [])]
        if cls == "PatchOperationAdd":
            n.extend(value)
            continue
        for v in value:
            n.addprevious(v)
        n.getparent().remove(n)
    if not nodes:
        misses.append("%s matched nothing: %s" % (cls, op.findtext("xpath").strip()))
    return bool(nodes)


def _touches_doc(op, names):
    return any(n in (x.text or "") for x in op.iter("xpath") for n in names)


def patched(doc, files=None):
    misses = []
    names = {d.findtext("defName") for d in doc if d.findtext("defName")} | {d.get("Name") for d in doc if d.get("Name")}
    for f in patch_files() if files is None else files:
        for op in E.parse(f).getroot().findall("Operation"):
            if op.get("Class") == "PatchOperationFindMod":
                if MOD in {li.text for li in op.findall("mods/li")}:
                    run(op, doc, misses)
            elif _touches_doc(op, names):
                run(op, doc, misses)
    # The hand positions (WHands.ClutterHandsTDef) belong to a mod that these small copies do not hold.
    return [m for m in misses if "WHands." not in m]


def wrong_numbers(doc):
    """{sword: why} for each sword whose tools, after inheritance, are not the Armoury's."""
    named = {d.get("Name"): d for d in doc if d.get("Name")}
    out = {}
    for d in doc.findall("ThingDef"):
        if d.get("ParentName") != "Force_LightsaberBase":
            continue
        name, lists = d.findtext("defName"), d.findall("tools")
        if len(lists) > 1:
            out[name] = "%d tools lists" % len(lists)
            continue
        at = lists[0] if lists else None
        base = named["Force_LightsaberBase"].findall("tools")
        tools = [] if at is not None and at.get("Inherit") == "False" else [li for t in base for li in t.findall("li")]
        tools += at.findall("li") if at is not None else []
        got = [(li.findtext("label"), float(li.findtext("power")), float(li.findtext("armorPenetration") or -1)) for li in tools]
        if sorted(got) != sorted((k,) + v for k, v in WANT.items()):
            out[name] = got
    return out


def tools_xml(power, extra=""):
    row = "<li><label>%s</label><capacities><li>%s</li></capacities><power>%s</power>%s<cooldownTime>2</cooldownTime></li>"
    ap = "<armorPenetration>1</armorPenetration>"
    return "<tools%s>%s</tools>" % (extra, row % ("hilt", "Blunt", 12, "") + row % ("point", "Force_SaberStab", power, ap)
                                    + row % ("edge", "Force_SaberSlash", power, ap))


SWORDS = ("Force_Lightsaber_Custom", "Force_Lightsaber_Dual", "Force_Lightsaber_Inquisitor", "Force_Lightsaber_Curved", "Force_Lightsaber_Shoto",
          "Force_Lightsaber_Crossguard", "Force_Broadsaber", "Force_Darksaber", "Force_Lightsaber_NobodyKnewThisOne")


def donor(on_base, on_swords, swords=SWORDS):
    """A small copy of the lightsaber mod. on_swords: the swords that hold tools of their own."""
    xml = '<Defs><ThingDef Abstract="True" Name="Force_LightsaberBase" ParentName="BaseWeapon">%s</ThingDef>' % (tools_xml(28) if on_base else "")
    for n, s in enumerate(swords):
        xml += ('<ThingDef ParentName="Force_LightsaberBase"><defName>%s</defName>%s<equippedStatOffsets><MoveSpeed>0</MoveSpeed></equippedStatOffsets>'
                '<comps><li Class="Lightsaber.CompProperties_LightsaberBlade"><allowedCategories/></li></comps></ThingDef>'
                % (s, tools_xml(22 + n) if s in on_swords else ""))
    xml += '<ThingDef ParentName="BaseWeapon"><defName>Force_ImbuedBlade</defName>%s</ThingDef>' % tools_xml(27).replace(">hilt<", ">handle<")
    return E.fromstring(xml + '<RecipeDef Name="Lightsaber_Crafting" Abstract="True"><recipeUsers><li>TableMachining</li></recipeUsers></RecipeDef></Defs>')


def donor_from(folder):
    doc = E.Element("Defs")
    for f in glob.glob(os.path.join(folder, "Defs", "**", "*.xml"), recursive=True) + glob.glob(
            os.path.join(folder, "Mods", "Royalty", "Defs", "**", "*.xml"), recursive=True):
        doc.extend(c for c in E.parse(f).getroot() if isinstance(c.tag, str))
    return doc


def main(argv):
    cases = {"tools on the base alone": donor(True, ()),
             "tools on each sword": donor(False, SWORDS),
             "tools on some swords and the base": donor(True, SWORDS[::2]),
             "a mod without the crossguard sword": donor(False, SWORDS, [s for s in SWORDS if "Crossguard" not in s])}
    if "--donor" in argv:
        cases["the donor's own files"] = donor_from(argv[argv.index("--donor") + 1])
    bad = 0
    for what, doc in cases.items():
        count = len([d for d in doc.findall("ThingDef") if d.get("ParentName") == "Force_LightsaberBase"])
        misses, wrong = patched(doc), wrong_numbers(doc)
        ok = count > 0 and not misses and not wrong
        bad += not ok
        print("%s %s: %d swords%s" % ("ok  " if ok else "FAIL", what, count, "" if ok else ", %d wrong" % len(wrong)))
        for m in misses:
            print("       " + m)
        for k, v in sorted(wrong.items()):
            print("       %s: %s" % (k, v))
    blind = donor(False, SWORDS)
    ok = len(wrong_numbers(blind)) == len(SWORDS)
    bad += not ok
    print("%s the check sees the donor's numbers on an unpatched mod" % ("ok  " if ok else "FAIL"))
    with tempfile.TemporaryDirectory() as td:
        sub = os.path.join(td, "sub")
        os.makedirs(sub)
        rogue = os.path.join(sub, "Rogue.xml")
        with open(rogue, "w", encoding="utf-8") as fh:
            fh.write('<Patch><Operation Class="PatchOperationAdd"><xpath>/Defs/ThingDef[defName="Force_Lightsaber_Custom"]</xpath>'
                     '<value>%s</value></Operation></Patch>' % tools_xml(26, ' Inherit="False"'))
        nested = os.path.join(sub, "NestedOtherMod.xml")
        with open(nested, "w", encoding="utf-8") as fh:
            fh.write('<Patch><Operation Class="PatchOperationFindMod"><mods><li>%s</li></mods>'
                     '<match Class="PatchOperationFindMod"><mods><li>Some Unloaded Mod</li></mods>'
                     '<match Class="PatchOperationRemove"><xpath>/Defs/ThingDef[@Name="Force_LightsaberBase"]/tools</xpath></match>'
                     '</match></Operation></Patch>' % MOD)
        d_rogue = donor(False, SWORDS)
        patched(d_rogue, patch_files() + [rogue])
        ok = "Force_Lightsaber_Custom" in wrong_numbers(d_rogue)
        bad += not ok
        print("%s the check catches an unguarded subfolder patch overwriting a sword" % ("ok  " if ok else "FAIL"))
        d_nested = donor(False, SWORDS)
        misses_n = patched(d_nested, patch_files() + [nested])
        ok = not misses_n and not wrong_numbers(d_nested)
        bad += not ok
        print("%s a nested FindMod for an unloaded mod does not run" % ("ok  " if ok else "FAIL"))
    d_comment = donor(True, ())
    patched(d_comment)
    d_comment.find('.//ThingDef[@Name="Force_LightsaberBase"]/tools').insert(0, E.Comment("note"))
    ok = not wrong_numbers(d_comment)
    bad += not ok
    print("%s a comment inside <tools> does not break the check" % ("ok  " if ok else "FAIL"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
