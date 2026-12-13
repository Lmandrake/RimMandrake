#!/usr/bin/env python3
"""Read a mod DLL as the game's startup check reads it: which types would log
"Type X probably needs a StaticConstructorOnStartup attribute, because it has a field F of type T"?

DANGER GUARDED: a type with a static asset field and no [StaticConstructorOnStartup] logs one load warning per type on every
load (FlowWorks: 9 lines through one save load, WreckedMachines visit 1, 2026-12-13), and an asset made in a static
initializer off the main thread fails. Each such line also buries a real load fault in a drain_log read.

THE RULE READ (Verse.StaticConstructorOnStartupUtility.ReportProbablyMissingAttributes, RimWorld 1.6/1.7): for every type
of every loaded assembly that has no StaticConstructorOnStartup attribute, its own or inherited (Attribute.IsDefined with
inherit), the first DECLARED static field (public or not) whose type, or an array's element type, is assignable to
UnityEngine.Texture, Material, Shader, GameObject, MaterialPropertyBlock or Verse.Graphic.
A generic instance (Dictionary<_, Material>) is not assignable, so the game does not name it, and neither does this lint.

The base chain of a type outside the mod DLL is read from the game's own DLLs (lint_harmony_targets.game_managed()):
without them the lint cannot decide an external type and prints COULD NOT LOOK (exit 2), never a clean reading.

Usage: static_asset_lint.py <mod.dll>...      exit 0 CLEAN (no type named), 1 NAMED (one line per type), 2 COULD NOT LOOK
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lint_harmony_targets as L  # noqa: E402  - the shared dnfile helpers (coded-index fix, game index)

ASSET_ROOTS = ("UnityEngine.Texture", "UnityEngine.Material", "UnityEngine.Shader", "UnityEngine.GameObject",
               "UnityEngine.MaterialPropertyBlock", "Verse.Graphic")
ATTRIBUTE = "Verse.StaticConstructorOnStartup"
# Namespaces of assemblies a mod references that hold no Unity or Verse asset type (the BCL; Harmony, which references
# no UnityEngine assembly). A field typed from any other unindexed assembly leaves the reading undecided (COULD NOT LOOK).
OUTSIDE_ASSETS = ("System.", "HarmonyLib.", "Mono.")

# ECMA-335 II.23.1.16 element types used by a field signature
CLASS, VALUETYPE, SZARRAY, ARRAY, GENERICINST, CMOD_REQD, CMOD_OPT = 0x12, 0x11, 0x1D, 0x14, 0x15, 0x1F, 0x20


def _name(row):
    ns = str(getattr(row, "TypeNamespace", "") or "")
    return (ns + "." if ns else "") + str(row.TypeName)


def field_type_token(sig):
    """The TypeDefOrRef coded index (tag, row) a field's type is, with arrays unwrapped (as the game's IsArray check);
    None for a primitive, a generic instance or a generic parameter (none of which the game's check names)."""
    b = bytes(sig)
    if not b or b[0] != 0x06:
        return None
    i = 1
    while b[i] in (CMOD_REQD, CMOD_OPT):
        _, i = L._compressed(b, i + 1)
    while b[i] in (SZARRAY, ARRAY):
        i += 1
        while b[i] in (CMOD_REQD, CMOD_OPT):
            _, i = L._compressed(b, i + 1)
    if b[i] not in (CLASS, VALUETYPE):
        return None
    coded, _ = L._compressed(b, i + 1)
    return coded & 0x3, coded >> 2       # tag 0 TypeDef, 1 TypeRef, 2 TypeSpec


def read_dll(path):
    """[(typeFullName, baseFullName|None, hasOwnAttribute, [(fieldName, fieldTypeFullName)])] for every TypeDef."""
    import dnfile
    L._fix_dnfile_coded_index_width(dnfile)
    pe = dnfile.dnPE(path)
    md = pe.net.mdtables
    tdefs = md.TypeDef.rows if md.TypeDef else []
    trefs = md.TypeRef.rows if md.TypeRef else []
    enclosing = {}
    for n in (md.NestedClass.rows if md.NestedClass else []):
        if n.NestedClass is None or n.EnclosingClass is None:
            raise RuntimeError("%s: NestedClass metadata unreadable" % path)
        enclosing[n.NestedClass.row_index] = n.EnclosingClass.row_index

    def full(ri, depth=0):
        r = tdefs[ri - 1]
        if ri in enclosing and depth < 8:
            return full(enclosing[ri], depth + 1) + "+" + str(r.TypeName)
        return _name(r)

    def token_name(tag, ri):
        if tag == 0:
            return full(ri)
        if tag == 1:
            return _name(trefs[ri - 1])
        return None

    method_owner = {}
    for ri, r in enumerate(tdefs, 1):
        for m in (r.MethodList or []):
            method_owner[m.row_index] = ri
    attributed = set()
    for ca in (md.CustomAttribute.rows if md.CustomAttribute else []):
        if ca.Parent is None or getattr(ca.Parent.table, "name", "") != "TypeDef":
            continue
        ctor = ca.Type.row
        if type(ctor).__name__ == "MemberRefRow":
            cls = ctor.Class.row
            owner = _name(cls) if type(cls).__name__ in ("TypeRefRow", "TypeDefRow") else None
        else:
            o = method_owner.get(ca.Type.row_index)
            owner = full(o) if o else None
        if owner == ATTRIBUTE:
            attributed.add(ca.Parent.row_index)

    out = []
    for ri, r in enumerate(tdefs, 1):
        base = None
        if r.Extends is not None and r.Extends.row is not None:
            br = r.Extends.row
            kind = type(br).__name__
            base = full(r.Extends.row_index) if kind == "TypeDefRow" else _name(br) if kind == "TypeRefRow" else None
        fields = []
        for f in (r.FieldList or []):
            fr = f.row
            if not fr.Flags.fdStatic:
                continue
            tok = field_type_token(fr.Signature.value if hasattr(fr.Signature, "value") else fr.Signature)
            if tok:
                fields.append((str(fr.Name), token_name(*tok)))
        out.append((full(ri), base, ri in attributed, fields))
    return out


def lint(dll, game_types):
    """(named, undecided): named = [(type, field, fieldType)] the game would warn on; undecided = external types whose
    base chain is not in the game index (the reading cannot be clean while any is in a static field)."""
    rows = read_dll(dll)
    local = {t: (base, attr) for t, base, attr, _ in rows}

    def chain(t):
        seen = []
        while t and t not in seen and len(seen) < 64:
            seen.append(t)
            if t in local:
                t = local[t][0]
            elif t in game_types:
                t = game_types[t].get("base")
            else:
                return seen, False
        return seen, True

    def attributed(t):
        return any(local.get(x, (None, False))[1] for x in chain(t)[0])

    named, undecided = [], set()
    for t, _, _, fields in rows:
        if attributed(t):
            continue
        for fname, ftype in fields:
            if not ftype:
                continue
            links, whole = chain(ftype)
            if any(x in ASSET_ROOTS for x in links):
                named.append((t, fname, ftype))
                break
            if not whole and not links[-1].startswith(OUTSIDE_ASSETS):
                undecided.add(links[-1])
    return named, sorted(undecided)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    managed = L.game_managed()
    game = [os.path.join(managed, d) for d in ("Assembly-CSharp.dll", "UnityEngine.CoreModule.dll")]
    missing = [p for p in game + argv if not os.path.isfile(p)]
    if missing:
        print("COULD NOT LOOK: missing " + ", ".join(missing))
        return 2
    types = L.load_index(game)["types"]
    rc = 0
    for dll in argv:
        named, undecided = lint(dll, types)
        for t, f, ft in named:
            print("NAMED %s: type %s, static field %s of type %s, has no [StaticConstructorOnStartup]"
                  % (os.path.basename(dll), t, f, ft))
        if named:
            rc = 1
        elif undecided:
            print("COULD NOT LOOK %s: base chain unknown for %s" % (os.path.basename(dll), ", ".join(undecided[:8])))
            rc = max(rc, 2)
        else:
            print("CLEAN %s: no type the game's startup check would name" % os.path.basename(dll))
    return rc


if __name__ == "__main__":
    sys.exit(main())
