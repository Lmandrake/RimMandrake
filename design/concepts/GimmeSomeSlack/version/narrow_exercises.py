#!/usr/bin/env python3
"""Narrow each in-game check of Gimme Some Slack from whole C# files to the C# members it exercises (exercises.json).

Item RIMMANDRAKE_NARROW_SLACK_CHECKS_TO_CSHARP_MEMBERS_TOOLTIP_RERUNS_ALL. The relation (rerun_relation.py) reads a whole
declared C# file as "every member of it reaches the check" whenever the check's id or entry names nothing in the file, so
a tooltip edit in GimmeSomeSlackMod.cs reran sc_switch_light. This rewrites each whole shipped `.cs` path of
version/exercises.json (the file list stays the hand-made one) into parts that the relation follows by name:

- `F.cs::T1,T2,~` when F holds an ENTRY type: a type that the game or Harmony runs without a name in our C# leading to it.
  That is a type with an attribute ([HarmonyPatch], [StaticConstructorOnStartup]; a [DefOf] class is not one: our code
  names its fields), a type that overrides a member the engine calls, or one whose base the game constructs and calls
  (ENGINE_BASES: a MapComponent, SectionLayer, ThingComp, Alert, Graphic, PlaceWorker, WorkGiver, JobDriver,
  GameComponent). The relation then counts every member of that type, and what those members name in the file. The `~`
  beside them keeps the rule of the next line for the file's other types: without it, an engine-called member of a
  type that the check names (GimmeSomeSlackSettings.ExposeData, the settings scribe) would count for no check.
- `F.cs::~` for every other file: only the members that the check's other declared C# names (to a fixed point) reach it.

Two kinds of type are never ENTRY types, on purpose. A `Mod` or `ModSettings` class: its window is drawn only when the
player opens Mod Settings, and its ExposeData and fields reach the check by name (the probes and the runtime name the
settings class). A value type whose only engine-called members are `ToString`, `Equals` and `GetHashCode`: they run
where the type is used, and `~` counts them when the check names the type.

An in-game check of the test table that exercises.json does not list gets an entry first, derived and marked so in
`why` (DERIVED_WHY): the shipped C# files that the relation reaches from the check's declared C# by type names, or every
shipped C# file when it declares none. A hand-read list from the scene is narrower; it replaces the derived one.

Idempotent: a path that already names parts is left as it is. Paths outside the mod's shipped C# (scripts, defs, the
whole mod "*", other mods' files) are left as they are. `--check` exits 1 when a whole shipped `.cs` path is left, or an
in-game check is not listed.

    python3 design/concepts/GimmeSomeSlack/version/narrow_exercises.py            # rewrite exercises.json
    python3 design/concepts/GimmeSomeSlack/version/narrow_exercises.py --check    # 0: every path narrowed, 1: not
"""
import argparse
import json
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
import rerun_relation as RR  # noqa: E402

MOD = "GimmeSomeSlack"
SRC = "src/RimMandrake/%s/Source/" % MOD
TABLE = "design/concepts/%s/version/exercises.json" % MOD
NOT_ENTRY_BASES = {"Mod", "ModSettings"}
OBJECT_OVERRIDES = {"ToString", "Equals", "GetHashCode"}
# a type the game constructs and calls by its base, even where it overrides nothing (GssSessionReset: a GameComponent whose
# constructor alone runs each new game)
ENGINE_BASES = {"GameComponent", "MapComponent", "WorldComponent", "SectionLayer", "ThingComp", "HediffComp", "Alert",
                "PlaceWorker", "JobDriver", "WorkGiver", "WorkGiver_Scanner", "Designator", "Graphic", "Graphic_Multi",
                "Building", "ThingWithComps", "Thing"}
DERIVED_WHY = ("derived by narrow_exercises.py, not read from the scene: the C# files that the relation reaches from the "
               "check's declared C# by the types they name (a check that declares no C#: every shipped C# file), each "
               "narrowed to its entry types or ~")


def shipped(path):
    return path.startswith(SRC) and path.endswith(".cs") and "/SelfTest/" not in path and "/judge_the_judge/" not in path


def base_of(text, name):
    """The first base type in `class|struct Name : Base, ...`, or ''."""
    m = re.search(r"\b(?:class|struct)\s+%s\b[^:{]*:\s*([\w.]+)" % re.escape(name), text)
    return m.group(1).rsplit(".", 1)[-1] if m else ""


def entry_types(text):
    """The ENTRY types of one C# file's text (module docstring), sorted; [] when it holds none."""
    units = RR.cs_units(text)
    if units is None:
        return None
    got = []
    for t in units.values():
        if t.kind != "type":
            continue
        base = base_of(text, t.name)
        if base in NOT_ENTRY_BASES:
            continue
        if ("attribute" in t.flags and not t.name.endswith("DefOf")) or base in ENGINE_BASES:
            got.append(t.name)
            continue
        engine = {x.name for x in units.values() if x.parent is t and "called by the engine" in x.flags}
        if engine - OBJECT_OVERRIDES:
            got.append(t.name)
    return sorted(set(got))


REFLECTED = re.compile(r'"RimMandrake\.%s((?:\.[A-Za-z_][A-Za-z0-9_]*)+)"' % MOD)


def reflected(root):
    """-> {naming file: {(target file, type)}}: a shipped type that another shipped file finds by its full name in a
    string (`Assembly.GetType("RimMandrake.GimmeSomeSlack.Aerial.FallenUnkink")`), so no type name leads to it. A check
    that declares the naming file declares the target type as an ENTRY type (AerialMath.FallenPolish runs
    FallenUnkink.Polish on every fallen wire, bar fallen_wire_curves_onto_ground)."""
    files, where = {}, {}
    for dp, _, fn in os.walk(os.path.join(root, SRC)):
        for f in fn:
            rel = os.path.relpath(os.path.join(dp, f), root).replace(os.sep, "/")
            if shipped(rel):
                with open(os.path.join(dp, f), encoding="utf-8") as h:
                    files[rel] = h.read()
    for rel, text in files.items():
        for t in re.findall(r"\b(?:class|struct|interface|enum)\s+([A-Za-z_][A-Za-z0-9_]*)", text):
            where.setdefault(t, set()).add(rel)
    out = {}
    for rel, text in files.items():
        for full in REFLECTED.findall(text):
            t = full.rsplit(".", 1)[-1]
            for target in where.get(t, ()):
                if target != rel:
                    out.setdefault(rel, set()).add((target, t))
    return out


def narrow(path, read, memo, extra=()):
    """-> the declared path for one exercises entry. `read(path)` returns the file's text, or None; `memo` holds each
    file's entry types (one parse per file)."""
    if RR.part_names(path) is not None or not shipped(RR._clean(path)) or RR._clean(path) != path:
        return path
    if path not in memo:
        text = read(path)
        memo[path] = None if text is None else entry_types(text)
    ent = memo[path]
    if ent is None:                                     # a file that does not read stays whole: the relation relates it whole
        return path
    return "%s::%s" % (path, ",".join(sorted(set(ent) | set(extra)) + [RR.REACHED]))


def narrow_table(d, read, refl=None):
    """-> (new table, number of paths narrowed); `checks` only, the rest kept. `refl` is reflected()'s map: a check that
    declares a naming file gets the target file, its target type an ENTRY type."""
    out, n, memo, refl = dict(d), 0, {}, refl or {}
    by_target = {}
    for pairs in refl.values():
        for target, t in pairs:
            by_target.setdefault(target, set()).add(t)
    checks = {}
    for tid, paths in (d.get("checks") or {}).items():
        paths = RR._aslist(paths)
        have = {RR._clean(p) for p in paths}
        paths = paths + sorted({target for p in have for target, _ in refl.get(p, ()) if target not in have})
        new = []
        for p in paths:
            c = RR._clean(p)
            if c in by_target and RR.part_names(p) is not None and not by_target[c] <= RR.part_names(p):
                p = c                                    # an older narrowing that lacks the reflected type: narrow it again
            new.append(narrow(p, read, memo, by_target.get(c, ())))
        n += sum(1 for a, b in zip(paths, new) if a != b)
        checks[tid] = new
    out["checks"] = checks
    return out, n


def undeclared_checks(root, d):
    """-> {check id: [paths]} for each in-game check of the test table that exercises.json does not list: the shipped C#
    files the relation reaches from its declared C# by type names (and those files), or every shipped C# file when it
    declares none; whole paths, for narrow_table to narrow."""
    import maturation as M
    tt, err = M.read_json(root, MOD, "version/test_table.json")
    if tt is None:
        raise SystemExit("UNREADABLE: test_table.json: %s" % err)
    tests = dict(M.ingame_tests(tt))
    rel = RR.Relation(root, MOD, tests)
    own = sorted(f for f in rel._cs_own(rel.new) if shipped(f))
    out = {}
    for tid, spec in tests.items():
        if tid in (d.get("checks") or {}):
            continue
        paths, whole = rel._paths(tid, spec)
        if whole or RR._says_none(paths):
            continue
        cs = sorted(p for p in paths if p.endswith(".cs") and shipped(p))
        out[tid] = sorted(set(cs) | rel.cs_named_files(cs, rel.new)) if cs else own
        out[tid] = [f for f in out[tid] if shipped(f)]
    return out


def whole_left(d):
    return sorted({p for v in (d.get("checks") or {}).values() for p in RR._aslist(v)
                   if RR.part_names(p) is None and shipped(RR._clean(p))})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="exit 1 when the table is not narrowed (a whole shipped .cs path, "
                    "an in-game check not listed, or a path a narrowing would change); write nothing")
    ap.add_argument("--root", default=REPO)
    a = ap.parse_args(argv)
    p = os.path.join(a.root, TABLE)
    with open(p, encoding="utf-8") as f:
        d = json.load(f)

    def read(path):
        try:
            with open(os.path.join(a.root, path), encoding="utf-8") as f:
                return f.read()
        except OSError:
            return None
    refl = reflected(a.root)
    if a.check:
        left, miss = whole_left(d), sorted(undeclared_checks(a.root, d))
        again, _ = narrow_table(d, read, refl)
        stale = sorted(t for t, v in again["checks"].items() if v != RR._aslist(d["checks"][t]))
        for x in left:
            print("WHOLE  %s" % x)
        for x in miss:
            print("UNLISTED  %s" % x)
        for x in stale:
            print("STALE  %s: a narrowing now would change its paths" % x)
        print("%d whole shipped C# path(s) left, %d in-game check(s) not listed, %d check(s) a narrowing would change, in %s"
              % (len(left), len(miss), len(stale), TABLE))
        return 1 if left or miss or stale else 0
    add = undeclared_checks(a.root, d)
    if add:
        d = dict(d, checks=dict(d.get("checks") or {}, **add), why=dict(d.get("why") or {}, **{t: DERIVED_WHY for t in add}))
        print("declared %d in-game check(s) that exercises.json did not list: %s" % (len(add), ", ".join(sorted(add))))
    new, n = narrow_table(d, read, refl)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(new, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("narrowed %d path(s) in %s; %d whole shipped C# path(s) left" % (n, TABLE, len(whole_left(new))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
