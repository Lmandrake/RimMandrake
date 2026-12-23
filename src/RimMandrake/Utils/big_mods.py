#!/usr/bin/env python3
"""big_mods.py: which mod folder ships inside which big mod (the accepted plan, design/MOD_CONSOLIDATION_PLAN.md).

The one record is src/big_mods.json. This file reads it, checks it against the tree, and answers which parts may join.
The joining itself is biomes_compose.build, through deploy_custom_mods.py --compose <group>.
Boundary page: design/specs/2026-12-23-join-any-big-mod/boundary.md.

    big_mods.py check                 every fault of the list, each with its repair; the known tier exceptions
    big_mods.py show [<group>]        each big mod with its parts, and for each part whether it can join, and why not
    big_mods.py collisions <group>    what would refuse the join if every part had passed (changes nothing)

Exit 0 no fault; 1 a fault, or a collision; 2 the list, or the group, could not be read.
"""
import argparse
import collections
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
SRC = os.path.dirname(os.path.dirname(HERE))
LIST = "big_mods.json"
TIERS = {"RimMandrake": ("mandrake.rm.", "RM_"), "RimStarWars": ("mandrake.rsw.", "RSW_"), "RimUtinni": ("mandrake.rut.", "RUT_")}
VERDICTS = "RimMandrake/Utils/mod_roadmap.json"
PASSED = ("passed", "accepted")


class ListError(Exception):
    """src/big_mods.json cannot be read, or it names no such group."""


def load(src_root):
    """-> the list, or None when this src root has none (a selftest's own tree, an old commit)."""
    p = os.path.join(src_root, LIST)
    if not os.path.isfile(p):
        return None
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        raise ListError("COULD NOT LOOK: src/%s: %s" % (LIST, e))


def group(src_root, name):
    data = load(src_root)
    groups = data["groups"] if data else {}
    if name not in groups:
        alone = [p["folder"].split("/")[1] for p in (data or {}).get("alone", ())]
        raise ListError("no big mod is named %r. The big mods: %s. Alone, each deployed with --mod: %s"
                        % (name, ", ".join(sorted(groups)) or "none", ", ".join(alone) or "none"))
    return data, groups[name]


def about(src_root, folder):
    """-> the About.xml root of <tier>/<mod>, or None when it is absent or does not parse."""
    try:
        return ET.parse(os.path.join(src_root, folder, "About", "About.xml")).getroot()
    except (OSError, ET.ParseError):
        return None


def _version(text):
    n = re.findall(r"\d+", text or "")
    return tuple(int(x) for x in n) or None


def _verdicts(src_root):
    """-> {run: {stamp: word}}, or None when they cannot be read."""
    try:
        with open(os.path.join(src_root, VERDICTS), encoding="utf-8") as fh:
            return json.load(fh)["verdicts"]
    except (OSError, ValueError, KeyError):
        return None


def walk_fault(src_root, part):
    """-> why the part's walk is no pass, or None. The last verdict of the run decides."""
    w = part.get("walk")
    if not w:
        return "it has not passed his walk"
    v = _verdicts(src_root)
    if v is None:
        return "COULD NOT LOOK: src/%s, which holds his verdicts, cannot be read" % VERDICTS
    run = v.get(w.get("run"), {})
    if run.get(w.get("verdict")) not in PASSED:
        return "the verdict %s of %s reads %r, not passed" % (w.get("verdict"), w.get("run"), run.get(w.get("verdict")))
    last = max(run)
    if run[last] not in PASSED:
        return "his later verdict %s of %s reads %r" % (last, w["run"], run[last])
    return None


def ready(src_root, name, part):
    """-> (True, "") when the part may join group `name`, else (False, the reason)."""
    data, _ = group(src_root, name)
    if about(src_root, part["folder"]) is None:
        return False, part.get("planned") or "its folder src/%s has no readable About/About.xml" % part["folder"]
    biomes = data["groups"].get("biomes", {})
    if name != "biomes" and part["folder"] in biomes.get("joined_from_other_groups", {}):
        return False, "it is joined in %s today: %s" % (biomes["name"], biomes["joined_from_other_groups"][part["folder"]])
    why = walk_fault(src_root, part)
    if why:
        return False, why
    here = (about(src_root, part["folder"]).findtext("modVersion") or "").strip()
    if _version(here) is None or _version(here) < (_version(part["walk"].get("build")) or (float("inf"),)):
        return False, ("he walked build %s, and src/%s holds %s: land the walked build first"
                       % (part["walk"].get("build"), part["folder"], here or "a build with no modVersion"))
    return True, ""


def manifest(src_root, name, every=False):
    """The group as a join list in the form of Biomes.compose.json (biomes_compose.build reads it). `every` takes the
    parts that have not passed too: for a reading, never for a join."""
    import biomes_compose
    if name == "biomes":
        m = biomes_compose.load_manifest(src_root)
        if m is None:
            raise ListError("COULD NOT LOOK: src/%s is absent" % biomes_compose.MANIFEST_REL)
        return m
    data, g = group(src_root, name)
    entries, out = [], []
    for p in g["parts"]:
        ok, why = ready(src_root, name, p)
        if ok or (every and about(src_root, p["folder"]) is not None):
            tier, folder = p["folder"].split("/")
            entries.append({"key": folder, "source": folder, "tier": tier, "dest": "Parts/" + folder, "label": p["name"],
                            "wave": 0, "group": "part"})
        else:
            out.append((p["name"], why))
    return {"group": name, "target": g["target"], "compose_wave": 0, "entries": entries, "left_out": out,
            "about": {"name": g["name"], "packageId": g["packageId"], "author": data["author"],
                      "supportedVersions": data["supportedVersions"], "description": g["description"]}}


def joined(src_root, also=None):
    """The join lists that count as shipped today: Baroque Biomes, each group whose `joined` is true, and `also` (the
    group that this run joins)."""
    import biomes_compose
    out = []
    m = biomes_compose.load_manifest(src_root)
    if m:
        out.append(m)
    data = load(src_root)
    for name, g in (data["groups"] if data else {}).items():
        if name != "biomes" and (g.get("joined") or name == also):
            out.append(manifest(src_root, name))
    return out


# ------------------------------------------------------------------ the check
def _places(data):
    """[(where, group or None, part)]"""
    out = [("groups." + n, g, p) for n, g in data["groups"].items() for p in g["parts"]]
    return out + [(k, None, p) for k in ("alone", "never_shipped") for p in data.get(k, ())]


def tier_faults(src_root, folder, tier):
    """-> what about the folder carries another tier than `tier`: its folder, its package id, its def names."""
    from deploy_def_guard import def_files, parse_defs, xml_files
    pid_pre, _ = TIERS[tier]
    out = []
    if folder.split("/")[0] != tier:
        out.append("its folder is in %s" % folder.split("/")[0])
    pid = (about(src_root, folder).findtext("packageId") or "").strip()
    if not pid.lower().startswith(pid_pre):
        out.append("its package id is %s" % pid)
    other = collections.Counter()
    for _, p in def_files(xml_files(os.path.join(src_root, folder), prune=("Textures", "Sounds", "Assemblies"))):
        for _, dn in parse_defs(p)[0]:
            other.update(pre for t, (_, pre) in TIERS.items() if t != tier and dn.startswith(pre))
    out += ["%d def%s named %s" % (n, "" if n == 1 else "s", pre) for pre, n in sorted(other.items())]
    return out


def _order_faults(src_root, name, g):
    pid = {}
    for i, p in enumerate(g["parts"]):
        a = about(src_root, p["folder"])
        if a is not None:
            pid[(a.findtext("packageId") or "").strip().lower()] = (i, p["folder"], a)
    for i, folder, a in pid.values():
        for field, before in (("loadAfter", True), ("forceLoadAfter", True), ("modDependencies", True),
                              ("loadBefore", False), ("forceLoadBefore", False)):
            for li in a.findall(field + "/li"):
                o = pid.get((li.findtext("packageId") or li.text or "").strip().lower())
                if o and o[1] != folder and (o[0] > i) == before:
                    yield ("groups.%s: %s stands %s %s, but its About.xml says %s. REPAIR: move its line in src/%s"
                           % (name, folder, "before" if before else "after", o[1], field, LIST))


def _biomes_faults(src_root, data):
    import biomes_compose
    g = data["groups"].get("biomes")
    m = biomes_compose.load_manifest(src_root)
    if not g or not m:
        return ["COULD NOT LOOK: the biomes group or src/%s is absent" % biomes_compose.MANIFEST_REL]
    own, guests, out = {p["folder"] for p in g["parts"]}, g.get("joined_from_other_groups", {}), []
    entries = {biomes_compose.entry_tier(e) + "/" + e["source"] for e in biomes_compose.composed_entries(m)}
    for f in sorted(entries - own - set(guests)):
        out.append("%s is joined in %s, but its home is another place. REPAIR: name it in joined_from_other_groups with the "
                   "reason, or take it out of src/%s" % (f, g["name"], biomes_compose.MANIFEST_REL))
    for f in sorted((set(guests) - entries) | (set(guests) & own)):
        out.append("joined_from_other_groups names %s, which is no guest there. REPAIR: delete its line" % f)
    if (m["about"]["packageId"], m["target"], m["about"]["supportedVersions"]) != (
            g["packageId"], g["target"], data["supportedVersions"]):
        out.append("groups.biomes and src/%s differ in packageId, target or supportedVersions" % biomes_compose.MANIFEST_REL)
    return out


def problems(src_root):
    """Every fault of the list against the tree -> [text]."""
    data = load(src_root)
    if data is None:
        return ["COULD NOT LOOK: src/%s is absent" % LIST]
    out, seen, ids = [], {}, {}
    for where, g, p in _places(data):
        f = p["folder"]
        if f in seen:
            out.append("%s is in %s and in %s. REPAIR: delete one line" % (f, seen[f], where))
        seen[f] = where
        if about(src_root, f) is None:
            if not p.get("planned"):
                out.append("%s (%s) has no folder with a readable About/About.xml. REPAIR: correct the name, or say why "
                           "in `planned`" % (f, where))
            continue
        if p.get("walk"):
            why = walk_fault(src_root, p)
            if why:
                out.append("%s: its walk is no pass: %s. REPAIR: delete `walk`" % (f, why))
        if where == "never_shipped":
            continue
        tier = g["tier"] if g else f.split("/")[0]
        bad = tier_faults(src_root, f, tier)
        if bad and not p.get("tier_exception"):
            out.append("%s is in a %s place, but %s. REPAIR: rename them before the world save, or say why in "
                       "`tier_exception`" % (f, tier, "; ".join(bad)))
        if p.get("tier_exception") and not bad:
            out.append("%s has its tier now. REPAIR: delete `tier_exception`" % f)
    for tier in TIERS:
        base = os.path.join(src_root, tier)
        for n in sorted(os.listdir(base)) if os.path.isdir(base) else ():
            if os.path.isfile(os.path.join(base, n, "About", "About.xml")) and "%s/%s" % (tier, n) not in seen:
                out.append("%s/%s ships and has no home. REPAIR: add its line to one big mod, to `alone` or to "
                           "`never_shipped` in src/%s" % (tier, n, LIST))
    for name, g in data["groups"].items():
        if not g["packageId"].startswith(TIERS[g["tier"]][0]):
            out.append("groups.%s: the package id %s is not of the tier %s" % (name, g["packageId"], g["tier"]))
        for k in ("packageId", "target"):
            if g[k].lower() in ids:
                out.append("groups.%s and groups.%s share the %s %s" % (name, ids[g[k].lower()], k, g[k]))
            ids[g[k].lower()] = name
        out += _order_faults(src_root, name, g) if not g.get("join_list") else []
    return out + _biomes_faults(src_root, data)


def exceptions(src_root):
    """The parts whose tier is wrong today and known -> [text]."""
    data = load(src_root)
    if data is None:
        return []
    return ["%s: %s Read now: %s" % (p["folder"], p["tier_exception"],
                                     "; ".join(tier_faults(src_root, p["folder"], g["tier"] if g else p["folder"].split("/")[0])))
            for _, g, p in _places(data) if p.get("tier_exception") and about(src_root, p["folder"]) is not None]


# --------------------------------------------------------------- the commands
def show(src_root, only=None):
    data = load(src_root) if only is None else group(src_root, only)[0]
    if data is None:
        raise ListError("COULD NOT LOOK: src/%s is absent" % LIST)
    for name, g in data["groups"].items():
        if only not in (None, name):
            continue
        rows = [(p, *ready(src_root, name, p)) for p in g["parts"]]
        print("%s  %s, %s: %d part(s), %d can join%s" % (name, g["name"], g["packageId"], len(rows), sum(ok for _, ok, _ in rows),
                                                         "; joined" if g.get("joined") else ""))
        if g.get("join_list"):
            print("    joined by src/%s, which takes each of its entries, walked or not" % g["join_list"])
        for p, ok, why in rows:
            print("    %-34s %-28s %s" % (p["folder"], p["name"], "passed: can join" if ok else why))
    if only is None:
        for k, word in (("alone", "stays alone"), ("never_shipped", "never ships")):
            print("%s: %s" % (word, ", ".join(p["name"] for p in data[k])))


def main():
    ap = argparse.ArgumentParser(description="Which mod folder ships inside which big mod (src/big_mods.json).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    s = sub.add_parser("show")
    s.add_argument("group", nargs="?")
    sub.add_parser("collisions").add_argument("group")
    a = ap.parse_args()
    try:
        if a.cmd == "show":
            show(SRC, a.group)
            return 0
        if a.cmd == "collisions":
            import biomes_compose
            m = manifest(SRC, a.group, every=True)
            read = {}
            bad = biomes_compose.collisions(SRC, m, read)
            print("%s: read %d part(s), %d path(s), %d def and parent name(s), %d settings class(es): %s"
                  % (a.group, len(biomes_compose.composed_entries(m)), read["paths"], read["defs"], read["settings"],
                     "%d collision(s)" % len(bad) if bad else "no collision"))
            for b in bad:
                print("  ! " + b)
            return 1 if bad else 0
        data = load(SRC)
        if data is None:
            raise ListError("COULD NOT LOOK: src/%s is absent" % LIST)
        bad = problems(SRC)
        for b in bad:
            print("FAULT  " + b)
        known = exceptions(SRC)
        for x in known:
            print("KNOWN  " + x)
        print("%d folder(s) in %d big mod(s), %d alone, %d never shipped; %d fault(s), %d known tier exception(s)"
              % (sum(len(g["parts"]) for g in data["groups"].values()), len(data["groups"]), len(data["alone"]),
                 len(data["never_shipped"]), len(bad), len(known)))
        return 1 if bad else 0
    except ListError as e:
        print("big_mods.py: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
