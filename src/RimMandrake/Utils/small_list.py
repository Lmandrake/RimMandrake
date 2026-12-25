#!/usr/bin/env python3
"""small_list.py - each mod's small mod list, in one named place, and the check that it holds every mod the mod needs. No AI.

Owner, 2026-11-24: "Development of the mods is 100% small mod list. Version after version, we build them up only on the mods
they really need". The rule: design/RimMandrake/standing_rulings.md §Mod development runs on small lists. Page:
design/specs/2026-11-24-full-list-walk-not-per-mod/boundary.md.

The one place: design/concepts/<Mod>/version/small_list.json
  {"mod", "tier": a modset_builder tier (its contents are the list), "why",
   "also": {packageId: why}: a mod the C# reaches and no XML names}
A mod's test may run on a smaller tier of its own; his walk, its walk save and every sitting run on this tier, or, in a
joint walk of several mods, on the union of their tiers (`joint__<tier>__<tier>`, checked by `check-joint`).

The check. A patch that matches nothing logs nothing, so a list that lacks the patched mod passes every test and proves nothing.
A mod NEEDS: the modDependencies of its About.xml, each PatchOperationFindMod <mods> name, each MayRequire / MayRequireAnyOf
packageId (one of an AnyOf is enough), each `also`. A needed mod that Baroque Biomes folds in is held by mandrake.rm.biomes.
  FAIL  a needed mod is absent from the list; a DLC, the zoom mod, Character Editor, Cherry Picker or a mod of
        every_list_mods (South Draws Front; for a biome's list Huge Things too) is absent; the tier is refused
  ok    ... unless the needed mod is NOT on the whole list he plays (ModsConfig.FULL.LATEST.xml): no game of ours loads it,
        so the line reads OFF LIST with its name and is no fault
  FAIL  a FindMod name that no mod, installed or ours, has: the patch can never match
  COULD NOT LOOK (exit 2)  an About.xml, patch or list that cannot be read: never read as "not installed"

  small_list.py check [--mod M ...]   one line per fault; exit 0 clean, 1 a fault, 2 could not look
  small_list.py show M                the list, in order, with what needs each mod
  small_list.py check-joint M M ...   the list of one walk of several mods (the union of their lists), the same check
"""
import argparse
import contextlib
import glob
import io
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE) if HERE not in sys.path else None

import every_list_mods  # noqa: E402

BIOMES = "mandrake.rm.biomes"
DLC = ("ludeon.rimworld.royalty", "ludeon.rimworld.ideology", "ludeon.rimworld.biotech", "ludeon.rimworld.anomaly",
       "ludeon.rimworld.odyssey")
ZOOMS = ("ray1203.simplecamerasetting", "brrainz.cameraplus")
# owner 2026-11-25, his FlowWorks walk: "Please add Character Editor to all smallmod lists, beside the Zoom requirement."
# (packageId read from its About.xml, workshop 1874644848)
CHARACTER_EDITOR = "void.charactereditor"
# owner 2026-12-03: "include it in ALL mods from now on, so that there is in fact only a single thingdef list again. We
# never load without it." (modset_builder.resolve_tier adds it to every tier when it is installed)
CHERRY = "owlchemist.cherrypicker"
REPAIR = ("add it to the `want` of the tier in src/RimMandrake/Utils/modset_builder.py that small_list.json names "
          "(design/RimMandrake/standing_rulings.md §Mod development runs on small lists)")


class CouldNotLook(Exception):
    pass


def norm(p):
    p = str(p or "").strip().lower()
    return p[:-len("_steam")] if p.endswith("_steam") else p


def spec_path(root, mod):
    return os.path.join(root, "design", "concepts", mod, "version", "small_list.json")


def load_spec(root, mod):
    p = spec_path(root, mod)
    if not os.path.isfile(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        raise CouldNotLook("%s: %s" % (p, e))
    if not isinstance(d, dict) or not str(d.get("tier") or "").strip():
        raise CouldNotLook("%s names no tier" % p)
    return d


def mod_dir(root, mod):
    for tier in ("RimMandrake", "RimStarWars", "RimUtinni"):
        d = os.path.join(root, "src", tier, mod)
        if os.path.isdir(d):
            return d
    raise CouldNotLook("no source folder of %s under src/" % mod)


def mod_needs(root, mod):
    """-> needs() of the mod: of its folder src/<tier>/<Mod>, or, for a mod built inside other mods' folders, of each
    folder that design/concepts/<Mod>/code_home.json names: its About.xml and the Defs and Patches among its `only`
    paths (mod_built.code_homes; item RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER). CouldNotLook when the file
    cannot be used, or the mod has no folder."""
    rimflow = os.path.join(os.path.dirname(HERE), "rimflow")
    if rimflow not in sys.path:
        sys.path.insert(0, rimflow)
    import mod_built as MBT

    def read(rel):
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return None
        except (OSError, UnicodeDecodeError) as e:
            raise CouldNotLook("%s: %s" % (rel, e))
    homes, problem = MBT.code_homes(mod, read, lambda rel: os.path.isdir(os.path.join(root, rel)))
    if problem:
        raise CouldNotLook(problem)
    if not homes:
        raise CouldNotLook("no source folder of %s under src/" % mod)
    out = {}
    for h in homes:
        d = os.path.join(root, h["folder"])
        own = None if h["only"] is None else [os.path.relpath(os.path.join(root, x), d).replace(os.sep, "/")
                                               for x in h["only"]]
        for k, rels in needs(d, own).items():
            out.setdefault(k, set()).update("%s/%s" % (h["folder"], r) if len(homes) > 1 or own else r for r in rels)
    return {k: sorted(v) for k, v in out.items()}


def needs(moddir, only=None):
    """-> {("id"|"name"|"any", key): sorted relative paths}. An "any" key holds its packageIds joined by commas, a "name" key
    the names of one FindMod joined by newlines; one of them is enough. only: the paths under moddir (files or folders)
    whose Defs and Patches are read; About.xml is always read."""
    out = {}

    def put(kind, key, rel):
        out.setdefault((kind, key), set()).add(rel)
    files = [os.path.join(moddir, "About", "About.xml")]
    for sub in ("Defs", "Patches"):
        files += sorted(glob.glob(os.path.join(moddir, "**", sub, "**", "*.xml"), recursive=True))
    for f in dict.fromkeys(files):
        rel = os.path.relpath(f, moddir).replace(os.sep, "/")
        if re.search(r"(^|/)(bin|obj|review|diag)/", rel):
            continue
        if only is not None and rel != "About/About.xml" and not any(rel == o or rel.startswith(o + "/") for o in only):
            continue
        try:
            r = ET.parse(f).getroot()
        except (OSError, ET.ParseError, LookupError) as e:
            raise CouldNotLook("%s: %s" % (f, e))
        if rel == "About/About.xml":
            for d in list(r.findall("modDependencies/li")) + list(r.findall("modDependenciesByVersion/v1.6/li")):
                if norm(d.findtext("packageId")):
                    put("id", norm(d.findtext("packageId")), rel)
            continue
        for e in r.iter():
            for a, kind in (("MayRequire", "id"), ("MayRequireAnyOf", "any")):
                if e.get(a):
                    ids = [norm(x) for x in e.get(a).split(",") if norm(x)]
                    if kind == "id":
                        for x in ids:
                            put("id", x, rel)
                    elif ids:
                        put("any", ",".join(ids), rel)
            if e.get("Class") == "PatchOperationFindMod":
                names = [li.text.strip() for li in e.findall("mods/li") if (li.text or "").strip()]
                if names:                           # FindMod matches when ANY of its mods is active
                    put("name", "\n".join(names), rel)
    return {k: sorted(v) for k, v in out.items()}


def full_list(root=REPO):
    p = os.path.join(root, "infrastructure", "state", "modlists", "ModsConfig.FULL.LATEST.xml")
    try:
        a = ET.parse(p).getroot().find("activeMods")
    except (OSError, ET.ParseError) as e:
        raise CouldNotLook("%s: %s" % (p, e))
    ids = {norm(li.text) for li in a.findall("li")} if a is not None else set()
    if not ids:
        raise CouldNotLook("%s lists no mod" % p)
    return ids


def scan():
    """modset_builder.scan(), or CouldNotLook when an install root is absent or an About.xml could not be read."""
    import modset_builder as MB
    if getattr(MB.scan, "__module__", "") == MB.__name__ and getattr(MB.scan, "__name__", "") == "scan":
        absent = [p for p in (MB.DATA, MB.WORKSHOP) if not os.path.isdir(p)]
        if absent:
            raise CouldNotLook("install folder not reachable on this machine: %s" % ", ".join(absent))
    for _try in (1, 2, 3):          # a drvfs read can fail once for want of memory (measured 2026-11-24, five files)
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                got = MB.scan(keep=True)
        except OSError as e:
            raise CouldNotLook("modset_builder.scan: %s" % e)
        if "could not parse" not in err.getvalue():
            return got
    raise CouldNotLook("modset_builder.scan: %s" % err.getvalue().strip().splitlines()[0].strip())


def with_our_names(installed, root=REPO):
    """installed plus our own source mods: a mod folded into Baroque Biomes has no folder in the game, but has its name."""
    import modset_builder as MB
    out = dict(installed)
    for f in sorted(glob.glob(os.path.join(root, "src", "*", "*", "About", "About.xml"))):
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                rec = MB.read_about(f)
        except OSError as e:
            raise CouldNotLook("%s: %s" % (f, e))
        if "could not parse" in err.getvalue():
            raise CouldNotLook("%s: %s" % (f, err.getvalue().strip().splitlines()[0].strip()))
        if rec:
            out.setdefault(rec["packageId"], rec)
    return out


def resolve(tier, installed):
    import modset_builder as MB
    try:
        if MB.tier_def(tier, installed) is None:
            return [], ["modset_builder has no tier %s" % tier]
        ordered, missing, refusals = MB.resolve_tier(tier, installed)
    except ValueError as e:
        return [], [str(e)]
    return [norm(x) for x in ordered], (["missing %s" % ", ".join(missing)] if missing else []) + list(map(str, refusals or []))


def folded(root=REPO):
    import biomes_compose
    try:
        return {norm(x) for x in biomes_compose.folded_ids(os.path.join(root, "src"))}
    except (OSError, ValueError, KeyError, biomes_compose.ComposeError) as e:
        raise CouldNotLook("Biomes.compose.json: %s" % e)


def judge(need, also, tier_list, installed, full, fold):
    """-> (faults, off): one line each. Pure: every reading is an argument."""
    have = {norm(x) for x in tier_list}
    ids_of_name = {}
    for pid, rec in installed.items():
        ids_of_name.setdefault(str(rec.get("name") or "").strip().lower(), set()).add(norm(pid))
    faults, off = [], []

    def held(p):
        return p in have or (p in fold and BIOMES in have)

    def one(label, pids, where):
        if not pids:
            faults.append("no mod, installed or ours, is named %s (%s): the patch can never match" % (label, where[0]))
        elif any(held(p) for p in pids):
            return
        elif any(p in full or (p in fold and BIOMES in full) for p in pids):
            faults.append("%s is needed (%s) and the list lacks it: %s" % (label, ", ".join(where[:3]), REPAIR))
        else:
            off.append("OFF LIST %s: not on the whole list he plays (%s)" % (label, where[0]))
    for (kind, key), where in sorted(need.items()):
        if kind == "name":
            names = key.split("\n")
            if any(n.lower() in ("core", "royalty", "ideology", "biotech", "anomaly", "odyssey") for n in names):
                continue                            # the game's own folders, held by the DLC check below
            one("'%s'" % "' or '".join(names), sorted(set().union(*(ids_of_name.get(n.lower(), set()) for n in names))), where)
        else:
            one(key, key.split(",") if kind == "any" else [key], where)
    for pid, why in sorted((also or {}).items()):
        one(norm(pid), [norm(pid)], ["also: %s" % why])
    for d in DLC:
        if d not in have:
            faults.append("%s (an expansion) is absent: every list holds all five" % d)
    if not any(z in have for z in ZOOMS):
        faults.append("no advanced-zoom mod (%s): a sitting keeps it" % " or ".join(ZOOMS))
    if CHARACTER_EDITOR not in have:
        faults.append("no Character Editor (%s): a sitting keeps it beside the zoom mod; %s" % (CHARACTER_EDITOR, REPAIR))
    if CHERRY not in have:
        faults.append("no Cherry Picker (%s): every list loads it, so there is one def list; install it on this machine, "
                      "or %s" % (CHERRY, REPAIR))
    biome = every_list_mods.list_holds_biome(have, lambda p: (installed.get(p) or {}).get("dir"))
    for p in every_list_mods.missing_from(have, biome):
        faults.append("%s is absent: %s; deploy it (deploy_custom_mods.py --mod %s --apply)" % (
            p, "every biome's list loads it, or a click on a large plant's picture misses the plant" if p in every_list_mods.BIOME
            else "every list loads it, or overlapping plants and animals draw in a random order", every_list_mods.ADDED[p]))
    return faults, off


def check(root, mod, installed, full, fold):
    sp = load_spec(root, mod)
    if sp is None:
        return ["no %s: the mod has no small list" % os.path.relpath(spec_path(root, mod), root)], []
    named = with_our_names(installed, root)
    tl, bad = resolve(sp["tier"], named)
    if bad:
        return ["tier %s is refused: %s" % (sp["tier"], "; ".join(bad))], []
    return judge(mod_needs(root, mod), sp.get("also"), tl, named, full, fold)


def walk_save_why(root, mod, save_mods, installed=None):
    """-> None when the walk save's mods are the mod's small list, else the reason in one sentence. The exit reads it."""
    sp = load_spec(root, mod)
    if sp is None:
        return None                                 # `check` names a mod with no list; a save is not judged without one
    want, bad = resolve(sp["tier"], installed if installed is not None else scan())
    if bad:
        return "the mod's small list (tier %s) cannot be built: %s" % (sp["tier"], "; ".join(bad))
    # the launch adds these to the list, whatever the save holds, so a save staged before they came stands
    w, s = set(want) - set(every_list_mods.ADDED), {norm(x) for x in save_mods or []} - set(every_list_mods.ADDED)
    if w == s:
        return None
    lack, more = sorted(w - s), sorted(s - w)
    return ("the walk savegame is not on %s's small list, tier %s (%d mods): it has %d; %s%s. Stage the save on that tier "
            "(design/RimMandrake/standing_rulings.md §Mod development runs on small lists)" % (
                mod, sp["tier"], len(w), len(s), "lacks %s" % ", ".join(lack[:4]) if lack else "lacks none",
                "; has also %s%s" % (", ".join(more[:4]), " and %d more" % (len(more) - 4) if len(more) > 4 else "")
                if more else ""))


def list_faults(root, mod):
    """-> the mod's small-list faults as read on this machine now (a mod with no small_list.json: none). Raises CouldNotLook."""
    if load_spec(root, mod) is None:
        return []
    return check(root, mod, scan(), full_list(root), folded(root))[0]


def joint_tier(root, mods):
    """-> the joint__ tier of the walked mods' small lists, in the order named. Raises CouldNotLook for a mod with no list.
    One walk may cover several mods (design/RimMandrake/standing_rulings.md §One walk may cover several mods)."""
    import modset_builder as MB
    tiers = []
    for m in mods:
        sp = load_spec(root, m)
        if sp is None:
            raise CouldNotLook("%s has no %s" % (m, os.path.relpath(spec_path(root, m), root)))
        tiers.append(sp["tier"])
    return MB.joint_tier_name(tiers)


def joint_list(root, mods, installed):
    """-> (the joint walk's list, faults): the union of the walked mods' small lists, each mod once."""
    if len(mods) < 2 or len(dict.fromkeys(mods)) != len(mods):
        return [], ["a joint walk names two or more mods, each once (got %s)" % ", ".join(mods)]
    name = joint_tier(root, mods)
    tl, bad = resolve(name, with_our_names(installed, root))
    return (tl, []) if not bad else ([], ["tier %s is refused: %s" % (name, "; ".join(bad))])


def check_joint(root, mods, installed, full, fold):
    """-> one line per fault of the joint walk's list: it is the union of the mods' own lists (a rival zoom mod aside), and
    it holds every mod that each walked mod needs (the judge of `check`). Each line names its mod."""
    named = with_our_names(installed, root)
    tl, faults = joint_list(root, mods, named)
    if faults:
        return faults
    union = set()
    for m in mods:
        own, bad = resolve(load_spec(root, m)["tier"], named)
        if bad:
            faults.append("%s: its own tier is refused: %s" % (m, "; ".join(bad)))
        union |= set(own)
    lack, more = sorted(union - set(tl) - set(ZOOMS)), sorted(set(tl) - union - set(ZOOMS))
    if lack or more:
        faults.append("the joint list is not the union of the mods' lists: lacks %s; has also %s" % (
            ", ".join(lack) or "none", ", ".join(more) or "none"))
    for m in mods:
        sp = load_spec(root, m)
        faults += ["%s: %s" % (m, x) for x in judge(mod_needs(root, m), sp.get("also"), tl, named, full, fold)[0]]
    return faults


def mods_with_lists(root=REPO):
    return sorted(os.path.basename(os.path.dirname(os.path.dirname(p))) for p in glob.glob(spec_path(root, "*")))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--mod", action="append", default=[])
    s = sub.add_parser("show")
    s.add_argument("mod")
    j = sub.add_parser("check-joint", help="the list of one walk of several mods: the union of their small lists")
    j.add_argument("mods", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "check-joint":
        try:
            installed = scan()
            faults = check_joint(REPO, a.mods, installed, full_list(), folded())
            tl = joint_list(REPO, a.mods, installed)[0] if not faults else []
        except CouldNotLook as e:
            print("COULD NOT LOOK: %s" % e)
            return 2
        for x in faults:
            print("FAIL  joint %s: %s" % ("+".join(a.mods), x))
        if not faults:
            print("ok    joint %s: tier %s, %d mods" % ("+".join(a.mods), joint_tier(REPO, a.mods), len(tl)))
        return 1 if faults else 0
    mods = [a.mod] if a.cmd == "show" else (a.mod or mods_with_lists())
    if not mods:
        print("COULD NOT LOOK: no mod has a small_list.json")
        return 2
    try:
        installed, full, fold = scan(), full_list(), folded()
        bad = 0
        for m in mods:
            faults, off = check(REPO, m, installed, full, fold)
            for x in faults:
                print("FAIL  %s: %s" % (m, x))
            for x in off:
                print("note  %s: %s" % (m, x))
            bad += len(faults)
            sp = load_spec(REPO, m)
            tl = resolve(sp["tier"], with_our_names(installed, REPO))[0] if sp else []
            print("%s  %s: %s" % ("FAIL" if faults else "ok  ", m, "tier %s, %d mods" % (sp["tier"], len(tl)) if sp else "no list"))
            if a.cmd == "show":
                print("\n".join("  " + x for x in tl))
        print("small lists: %d mod(s), %d fault(s)" % (len(mods), bad))
        return 1 if bad else 0
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
