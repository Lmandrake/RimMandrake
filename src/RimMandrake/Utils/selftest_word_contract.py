#!/usr/bin/env python3
"""The census of the contract "word of a thing" (src/RimMandrake/RimProperty/WORD_OF_A_THING.md).

The harm it guards: a mod that declares a topic and touches another type of Property dies at load when Property is absent, and a
Property that names the thing of one mod is no general service.

    python3 src/RimMandrake/Utils/selftest_word_contract.py
"""
import glob
import os
import re
import sys

SRC = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROPERTY = os.path.join(SRC, "RimMandrake", "RimProperty")
CONTRACT = {"RM_WordOfAThing"}


def code(text):
    return re.sub(r"//[^\n]*", "", text)


def types_of_property():
    """Every public type that Property compiles."""
    names = set()
    for f in glob.glob(os.path.join(PROPERTY, "Source", "**", "*.cs"), recursive=True):
        if os.sep + "SelfTest" + os.sep not in f:
            names |= set(re.findall(r"\b(?:class|struct|enum|interface) (\w+)", code(open(f, encoding="utf-8-sig").read())))
    return names


def mod_faults(files, internal):
    """files: {name: text} of one mod that declares a topic."""
    bad = []
    joined = "\n".join(code(t) for t in files.values())
    if "RimMandrake.Property.RM_WordOfAThing" not in joined:
        bad.append("does not ask for the type by its name before the call")
    for name, text in files.items():
        text = code(text)
        for m in re.finditer(r"RM_WordOfAThing\.Declare\(", text):
            head = text[:m.start()].rsplit("[MethodImpl(MethodImplOptions.NoInlining)]", 1)
            if len(head) < 2 or head[1].count("{") - head[1].count("}") != 1:
                bad.append("%s: Declare is not in a method of its own with NoInlining" % name)
        # A bare name needs the namespace in the file; "Property.X" and "RimMandrake.Property.X" need nothing.
        spelled = r"(?<![\w.])(?:(?:RimMandrake\.)?Property\.)" + ("?" if "RimMandrake.Property" in text else "")
        bad += ["%s: uses %s, which is no part of the contract" % (name, t) for t in sorted(internal) if re.search(spelled + t + r"\b", text)]
    return bad


def property_faults(text, things):
    return ["Property names %r" % w for w in things if re.search(w, code(text), re.I)]


def main():
    fails = []

    def check(name, ok, why=""):
        print(("ok   " if ok else "FAIL ") + name + ("" if ok else ": " + str(why)))
        if not ok:
            fails.append(name)

    internal = types_of_property() - CONTRACT
    check("Property's own types are read", "FactionRecord" in internal and "PerceptionUtility" in internal, internal)
    mods = {}
    for f in glob.glob(os.path.join(SRC, "*", "*", "Source", "**", "*.cs"), recursive=True):
        if not f.startswith(PROPERTY + os.sep):
            text = open(f, encoding="utf-8-sig", errors="replace").read()
            if "RM_WordOfAThing" in text:
                mods.setdefault(os.path.relpath(f, SRC).split(os.sep + "Source")[0], {})[os.path.basename(f)] = text
    check("BeskarArmorer declares a topic", any(m.endswith("BeskarArmorer") for m in mods), sorted(mods))
    for m, files in sorted(mods.items()):
        bad = mod_faults(files, internal)
        check("%s keeps the contract" % m, not bad, bad)
    own = "\n".join(open(f, encoding="utf-8-sig").read() for f in glob.glob(os.path.join(PROPERTY, "Source", "**", "*.cs"), recursive=True))
    bad = property_faults(own, ["beskar", "mandalorian", "blackstar"])
    check("Property names no thing and no people of another mod", not bad, bad)

    # the check itself can go red
    good = 'x = GenTypes.GetTypeInAnyAssembly("RimMandrake.Property.RM_WordOfAThing");\n[MethodImpl(MethodImplOptions.NoInlining)]\nvoid D() { RM_WordOfAThing.Declare('
    check("planted: a good one is clean", not mod_faults({"a": good}, internal))
    check("planted: an internal type is caught", mod_faults({"a": "using RimMandrake.Property;\n" + good + "FactionRecord r"}, internal))
    check("planted: a type named with its namespace is caught", mod_faults({"a": good + "RimMandrake.Property.FactionRecord r"}, internal))
    check("planted: a type named from the enclosing namespace is caught", mod_faults({"a": good, "b": "namespace RimMandrake.Utinni { Property.PerceptionUtility u"}, internal))
    check("planted: an unguarded call is caught", mod_faults({"a": "void D() { RM_WordOfAThing.Declare("}, internal))
    check("planted: a name in Property is caught", property_faults('string s = "Beskar";', ["beskar"]))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
