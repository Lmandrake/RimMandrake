#!/usr/bin/env python3
"""lint_engine_members.py - every member of Unity that a DLL of ours calls must exist in the engine that RimWorld 1.7 ships.

WHY. Our projects compile against Unity's own DLLs. RimWorld 1.7 runs on UnityStubs.dll, which holds the same types with fewer
members. A call of a missing one compiles, loads with a clean log, and throws MissingMethodException at the first use:
2026-12-31, `AudioSource.rolloffMode` has a setter there and no getter, and every sound of every map threw.

    python3 src/RimMandrake/Utils/lint_engine_members.py [<dll> ...]      no name: every committed DLL under src/RimMandrake

One line for each missing member, then the census. Exit 0 none missing, 1 some missing, 2 UNMEASURED (no engine DLL or dnfile here).
It compares the type, the name and the number of parameters; a type that the engine does not hold at all is reported too.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
ENGINE = os.environ.get("RM_ENGINE_STUBS") or "/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/UnityStubs.dll"
# a call that asks which calls the engine has, and catches the answer: Ignition's Prof.MeshApiProbe
ASKED_ON_PURPOSE = {("RimMandrakeIgnition.dll", "UnityEngine.Mesh", "SetIndices")}


def params_of(signature):
    """The number of parameters in a method signature blob; None for a field."""
    b = bytes(signature)
    if b[0] & 0x0F == 6:
        return None
    i = 1
    if b[0] & 0x10:                 # generic: its own count stands first
        i += 1
    return b[i]


def full_name(row):
    return "%s.%s" % (row.TypeNamespace, row.TypeName)


def engine_members(path):
    """({type: {(name, parameters)}}, {type: its base type}) of the engine; nested types by their bare name."""
    import dnfile
    members, bases = {}, {}
    for t in dnfile.dnPE(path).net.mdtables.TypeDef.rows:
        name = full_name(t)
        have = members.setdefault(name, set())
        for m in t.MethodList or []:
            have.add((str(m.row.Name), params_of(m.row.Signature.value)))
        for f in t.FieldList or []:
            have.add((str(f.row.Name), None))
        base = t.Extends.row if t.Extends else None
        if base is not None and hasattr(base, "TypeName"):
            bases[name] = full_name(base)
    return members, bases


def missing(dll, members, bases):
    """[(type, member, parameters)] that this DLL names and the engine does not hold."""
    import dnfile
    tables, out = dnfile.dnPE(dll).net.mdtables, set()
    for r in (tables.MemberRef.rows if tables.MemberRef else []):
        owner = r.Class.row if r.Class else None
        if owner is None or not str(getattr(owner, "TypeNamespace", "")).startswith("UnityEngine"):
            continue
        scope = getattr(owner.ResolutionScope, "row", None)
        if not str(getattr(scope, "Name", "")).startswith("Unity"):
            continue
        name, want = full_name(owner), (str(r.Name), params_of(r.Signature.value))
        at, found = name, False
        while at in members and not found:
            found = want in members[at]
            at = bases.get(at, "")
        if not found and not (name in members and at.startswith("System.") and want in {("ToString", 0), ("GetHashCode", 0), ("Equals", 1), ("GetType", 0), (".ctor", 0)}):
            out.add((name,) + want)
    return sorted(out, key=str)


def committed_dlls():
    for folder, dirs, files in os.walk(SRC):
        dirs[:] = [d for d in dirs if d not in ("obj", "bin", "SelfTest")]
        if os.path.basename(folder) == "Assemblies":
            yield from (os.path.join(folder, f) for f in sorted(files) if f.endswith(".dll"))


def main(argv):
    try:
        members, bases = engine_members(ENGINE)
    except (ImportError, OSError) as e:
        print("UNMEASURED: %s: %s" % (type(e).__name__, e))
        return 2
    dlls, bad = list(argv or committed_dlls()), 0
    for dll in dlls:
        for name, member, n in missing(dll, members, bases):
            if (os.path.basename(dll), name, member) in ASKED_ON_PURPOSE:
                continue
            bad += 1
            print("MISSING  %-46s %s.%s%s" % (os.path.basename(dll), name, member, "" if n is None else " (%d parameters)" % n))
    print("engine members: %d DLLs read, %d missing members" % (len(dlls), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
