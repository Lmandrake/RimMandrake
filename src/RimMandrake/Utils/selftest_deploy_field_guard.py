#!/usr/bin/env python3
"""Selftest of deploy_field_guard.py: the case of 2027-01-01 (a new Droidworks beside an old Inhabited) goes red, also at the deploy door, and what the
game accepts stays green. The DLLs here are byte strings with the names of a real one (name + NUL).

    python3 src/RimMandrake/Utils/selftest_deploy_field_guard.py
"""
import contextlib
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import deploy_field_guard as F                                   # noqa: E402
import deploy_custom_mods as D                                   # noqa: E402

TYPE = "RimMandrake.Inhabited.SettlementManifestDef"
YARD = """<Patch><Operation Class="PatchOperationConditional"><xpath>Defs/%s[defName="Yard"]</xpath><match Class="PatchOperationAdd">
<xpath>Defs/%s[defName="Yard"]</xpath><value><tile>1</tile><elsewhereAway>8</elsewhereAway></value></match></Operation></Patch>""" % (TYPE, TYPE)


def dll(*names):
    return b"\0" + b"\0".join(n.encode() for n in names) + b"\0"


OLD = dll("SettlementManifestDef", "RimMandrake.Inhabited", "tile", "crew", "VehicleLib")
NEW = dll("SettlementManifestDef", "RimMandrake.Inhabited", "tile", "crew", "VehicleLib", "elsewhereAway")


def mod(root, name, files, pid=None):
    files = dict(files, **{"About/About.xml": "<ModMetaData><packageId>%s</packageId></ModMetaData>" % (pid or "mandrake.rm." + name.lower())})
    for rel, text in files.items():
        p = os.path.join(root, name, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode())
    return os.path.join(root, name)


def game(root, inhabited=OLD, xml=None):
    """A game folder; returns its Mods folder."""
    mods = os.path.join(root, "Mods")
    mod(mods, "Inhabited", {"Assemblies/Inhabited.dll": inhabited, "Defs/Own.xml": xml or "<Defs/>"})
    mod(mods, "Vehicles", {"1.7/Assemblies/VehicleLib.dll": dll("fuelCapacity")}, "smashphil.vehicleframework")
    with open(os.path.join(root, "Assembly-CSharp.dll"), "wb") as f:
        f.write(dll("Def", "label", "modContentPack", "comps"))
    return mods


def fields(mods, extra=None, only=None):
    all_mods = {n: os.path.join(mods, n) for n in os.listdir(mods)}
    all_mods.update(extra or {})
    return [(f[0], f[3]) for f in F.check(all_mods, F.game_assembly(mods), only)[0]]


def quiet(call, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        return call(*args), out.getvalue()


def yard_of(t):
    return mod(os.path.join(t, "src"), "Droidworks", {"Patches/CrackingYard.xml": YARD})


BODY = "<Defs><%s><defName>A</defName>%s</%s></Defs>"


def t_a_missing_field_is_named(t):
    old, yard = game(t + "/old"), yard_of(t)
    yield "a new Droidworks beside an old Inhabited", fields(old, {"Droidworks": yard}, {"Droidworks"}), [("Droidworks", "elsewhereAway")]
    yard_dll = mod(t + "/src_dll", "Droidworks", {
        "Patches/CrackingYard.xml": YARD,
        "Assemblies/Droidworks.dll": dll("SettlementManifestDef", "RimMandrake.Inhabited", "elsewhereAway"),
    })
    yield "a new Droidworks with a DLL referencing the missing field beside an old Inhabited", fields(
        old, {"Droidworks": yard_dll}, {"Droidworks"}), [("Droidworks", "elsewhereAway")]
    ext_patch = ('<Patch><Operation Class="PatchOperationAdd">'
                 '<xpath>/Defs/ThingDef[defName="A"]/modExtensions/li[@Class="%s"]</xpath>'
                 '<value><eyeTexPath>x</eyeTexPath></value></Operation></Patch>' % TYPE)
    ext_mod = mod(t + "/src_ext", "ExtPatch", {"Patches/Ext.xml": ext_patch})
    yield "a PatchOperationAdd targeting li[@Class=...] with a missing field", fields(
        old, {"ExtPatch": ext_mod}, {"ExtPatch"}), [("ExtPatch", "eyeTexPath")]
    new = game(t + "/new", NEW)
    mod(new, "Droidworks", {"Patches/CrackingYard.xml": YARD})
    back = mod(t + "/src", "Inhabited", {"Assemblies/Inhabited.dll": OLD})
    yield "an old Inhabited put beside a new Droidworks", fields(new, {"Inhabited": back}, {"Inhabited"}), [("Droidworks", "elsewhereAway")]
    typo = game(t + "/typo", OLD, '<Defs><ThingDef><comps><li Class="%s"><crow>2</crow></li></comps></ThingDef></Defs>' % TYPE)
    yield "a wrong field in a Class element", fields(typo), [("Inhabited", "crow")]
    found, text = quiet(D._field_guard, [("Droidworks", yard)], old)
    yield "the deploy door gets the finding, with file, type and DLL", (
        len(found), all(w in text for w in ("CrackingYard.xml", TYPE, "Inhabited.dll"))), (1, True)
    found_dll, text_dll = quiet(D._field_guard, [("Inhabited", back)], new)
    yield "the deploy door gets the finding when the DLL side is deployed, with file, type and DLL", (
        len(found_dll), all(w in text_dll for w in ("CrackingYard.xml", TYPE, "Inhabited.dll"))), (1, True)
    yield "the command ends with 1", quiet(F.main, [old, "--with", yard])[0], 1


def t_a_deploy_is_refused_for_its_own_mods_only(t):
    old = game(t + "/old")
    mod(old, "Droidworks", {"Patches/CrackingYard.xml": YARD})
    data = mod(t + "/src", "Other", {"Defs/A.xml": "<Defs/>"})
    code = mod(t + "/src", "Code", {"Assemblies/Code.dll": dll("Thing", "RimMandrake.Code")})
    yield "a deploy of data", fields(old, {"Other": data}, {"Other"}), []
    yield "a deploy of data at the deploy door", quiet(D._field_guard, [("Other", data)], old)[0], []
    yield "a deploy with a DLL", fields(old, {"Code": code}, {"Code"}), []


def t_what_the_game_accepts_is_clean(t):
    new, yard = game(t + "/new", NEW), yard_of(t)
    yield "the matching pair", fields(new, {"Droidworks": yard}, {"Droidworks"}), []
    yield "the matching pair at the deploy door", quiet(D._field_guard, [("Droidworks", yard)], new)[0], []
    yield "the command ends with 0", quiet(F.main, [new, "--with", yard])[0], 0
    own = game(t + "/own", OLD, BODY % (TYPE, "<modContentPack/><fuelCapacity>1</fuelCapacity><crew>2</crew>", TYPE))
    yield "fields of the game and of another mod's DLL that ours uses", fields(own), []
    mod(own, "Yard", {"Defs/Y.xml": '<Defs><ThingDef><comps><li Class="%s"><crow>2</crow></li></comps></ThingDef></Defs>' % TYPE,
                      "Patches/Old.xml": '<Patch><Operation Class="PatchOperationRemove"><xpath>Defs/ThingDef/comps/li[@Class=\'%s\']/crow</xpath>'
                                         '</Operation></Patch>' % TYPE})
    yield "a field that a patch takes off", fields(own), []
    cross = game(t + "/cross", OLD)
    mod(cross, "Cleanup", {"Patches/Old.xml": '<Patch><Operation Class="PatchOperationRemove">'
                                              '<xpath>Defs/ThingDef/comps/li[@Class=\'%s\']/crow</xpath></Operation>'
                                              '<Operation Class="PatchOperationRemove">'
                                              '<xpath>Defs/%s[defName="A"]/beak</xpath></Operation></Patch>' % (TYPE, TYPE)})
    yard_only = mod(t + "/src_only", "YardOnly", {
        "Defs/Y.xml": '<Defs><ThingDef><comps><li Class="%s"><crow>2</crow></li></comps></ThingDef>'
                      '<%s><defName>A</defName><beak>1</beak></%s></Defs>' % (TYPE, TYPE, TYPE),
    })
    yield "a field taken off by another deployed mod during a data-only deploy", fields(
        cross, {"YardOnly": yard_only}, {"YardOnly"}), []
    joined = game(t + "/joined")
    give = '<Defs><%s><defName>Y</defName><elsewhereAway>8</elsewhereAway></%s></Defs>' % (TYPE, TYPE)
    big = mod(t + "/big", "Big", {"Big/_Kits/Inhabited/Assemblies/Inhabited.dll": NEW, "Big/Yard/Defs/Y.xml": give})
    yield "a joined mod that holds its DLLs four folders deep", fields(joined, {"Big": big}, {"Big"}), []
    bigger = mod(t + "/big", "Bigger", {"Big/_Kits/Inhabited/Assemblies/Inhabited.dll": OLD, "Big/Yard/Defs/Y.xml": give})
    yield "the same with an old DLL in it is red", fields(joined, {"Big": bigger}, {"Big"}), [("Big", "elsewhereAway")]
    cleaner = mod(t + "/big", "Cleaner", {"Big/_Kits/Old/Patches/Old.xml": '<Patch><Operation Class="PatchOperationRemove"><xpath>Defs/%s/elsewhereAway'
                                          '</xpath></Operation></Patch>' % TYPE})
    yield "a patch four folders deep takes the field off", fields(joined, {"Big": bigger, "Cleaner": cleaner}, {"Big"}), []
    stale = game(t + "/stale", NEW)
    mod(stale, "Forgotten", {"Defs/Y.xml": give.replace("elsewhereAway", "oldField")})
    yield "a leftover of ours that no list names is not judged", quiet(D._field_guard, [("Inhabited", stale + "/Inhabited")], stale)[0], []


def t_a_type_that_is_not_deployed_is_not_judged(t):
    yield "no DLL has the type", fields(game(t + "/gone", dll("Nothing"), BODY % (TYPE, "<crow/>", TYPE))), []


def t_could_not_look_is_not_clean(t):
    old, yard = game(t + "/old"), yard_of(t)
    yield "no such folder", quiet(F.main, [t + "/nowhere"])[0], 2
    os.remove(t + "/old/Assembly-CSharp.dll")
    yield "no game assembly, the command", quiet(F.main, [old, "--with", yard])[0], 2
    found, text = quiet(D._field_guard, [("Droidworks", yard)], old)
    yield "no game assembly, the deploy door says so", (found, "COULD NOT LOOK" in text), ([], True)


def main():
    bad = 0
    for test in (t_a_missing_field_is_named, t_a_deploy_is_refused_for_its_own_mods_only, t_what_the_game_accepts_is_clean,
                 t_a_type_that_is_not_deployed_is_not_judged, t_could_not_look_is_not_clean):
        name = test.__name__
        with tempfile.TemporaryDirectory() as t:
            for what, got, expected in test(t):
                bad += got != expected
                print("%s %s: %s%s" % ("ok  " if got == expected else "FAIL", name, what, "" if got == expected else ": %r, not %r" % (got, expected)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
