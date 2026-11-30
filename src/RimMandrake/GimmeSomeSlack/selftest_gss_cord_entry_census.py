#!/usr/bin/env python3
"""Gimme Some Slack's cord-entry census (the mixed-mod rule, design/RimMandrake/standing_rulings.md §A need that crosses two
mods; item RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE).

His words, 2026-11-29: "The electric cables need to go into pipe devices like pumps that take pipe connections in all
directions from diagonals... otherwise they look like they come in through a pipe connector and it looks very odd."

The contract is Gimme Some Slack's: a def may carry `CordEntryExtension` with `entry` (Source/Core/CordEntry.cs lists the
modes and which of them are port-clear). A def that carries none takes the default (`Side`). The item's mod declares in
its own def, in a <li> guarded by MayRequire on Gimme Some Slack.

Red for:
  * a def that takes a cord (power, or the conduit-ruin tag) and joins pipes, with no declaration;
  * a declaration that breaks the contract: an unknown entry, an entry that is not port-clear on a pipe device, or a
    declaration in another mod with no MayRequire on Gimme Some Slack.

Population: the def XML of each mod of ours in the list (default Gimme Some Slack and FlowWorks, the joint small list's mods
that live in this repo), with ParentName inheritance inside those mods. Not read: third-party mods (not in this repo) and
FlowWorks' whole-def patches for third-party pipe mods (they load only beside those mods).

"Joins pipes" is FlowWorks' liquid net (RM_LiquidNet.RoleOfKind): a pump or tank class, a pipe adapter, converter,
reactor or sprinkler comp, a recipe user of a liquid-bath recipe, or the pipe-ruin tag. These are FlowWorks TYPES, never
its items: the census keeps no defName of another mod.

    python3 src/RimMandrake/GimmeSomeSlack/selftest_gss_cord_entry_census.py [--mods GimmeSomeSlack FlowWorks ...]
exit 0 green, 1 red, 2 could not look.
"""
import argparse
import copy
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
CONTRACT = os.path.join(HERE, "Source", "Core", "CordEntry.cs")
EXT_CLASS = "RimMandrake.GimmeSomeSlack.CordEntryExtension"
GSS_ID = "mandrake.rm.gimmesomeslack"

PIPE_CLASSES = ("Building_LiquidPump", "Building_LiquidTank")
PIPE_COMPS = ("CompProperties_LiquidPipeAdapter", "CompProperties_LiquidConverter", "CompProperties_LiquidReactor",
              "CompProperties_RM_SprinklerHead", "CompProperties_RM_SmartSprinkler")
PIPE_TAG, CONDUIT_TAG = "RM_RuinDrawsPipes", "RM_RuinDrawsConduit"
BATH_EXT = "RM_RecipeLiquidExtension"


class CouldNotLook(Exception):
    pass


def contract():
    """-> (modes, port_clear, default) read from the contract's own C# (one copy)."""
    try:
        s = open(CONTRACT, encoding="utf-8").read()
    except OSError as e:
        raise CouldNotLook("the contract %s: %s" % (CONTRACT, e))
    m = re.search(r"enum\s+CordEntryMode\s*\{([^}]*)\}", s)
    p = re.search(r"PortClear\s*=\s*\{([^}]*)\}", s)
    d = re.search(r"Default\s*=\s*CordEntryMode\.(\w+)", s)
    if not (m and p and d):
        raise CouldNotLook("%s: no CordEntryMode enum, PortClear list or Default" % CONTRACT)
    modes = [x.strip() for x in re.sub(r"//[^\n]*", "", m.group(1)).split(",") if x.strip()]
    clear = re.findall(r"CordEntryMode\.(\w+)", p.group(1))
    return modes, clear, d.group(1)


def about_id(moddir):
    try:
        r = ET.parse(os.path.join(moddir, "About", "About.xml")).getroot()
    except (OSError, ET.ParseError) as e:
        raise CouldNotLook("%s About.xml: %s" % (moddir, e))
    return (r.findtext("packageId") or "").strip().lower()


def is_list(el):
    kids = list(el)
    return bool(kids) and all(k.tag == "li" for k in kids)


def merge(parent, child):
    """RimWorld XML inheritance, as far as this census needs it: a child's scalar wins, lists append (Inherit="False"
    replaces), other nodes merge by tag."""
    out = copy.deepcopy(parent)
    for c in child:
        old = out.find(c.tag)
        if old is None or c.get("Inherit", "").lower() == "false":
            if old is not None:
                out.remove(old)
            out.append(copy.deepcopy(c))
        elif is_list(c) or is_list(old):
            for li in c:
                old.append(copy.deepcopy(li))
        elif len(c):
            out.remove(old)
            out.append(merge(old, c))
        else:
            out.remove(old)
            out.append(copy.deepcopy(c))
    for k, v in child.attrib.items():
        out.set(k, v)
    return out


def read_mod(moddir):
    """-> {defName-or-Name: (raw element, file)} of the ThingDefs and RecipeDefs of one mod's Defs folder."""
    things, recipes = {}, {}
    files = sorted(glob.glob(os.path.join(moddir, "Defs", "**", "*.xml"), recursive=True))
    if not files:
        raise CouldNotLook("%s has no Defs/*.xml" % moddir)
    for f in files:
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError as e:
            raise CouldNotLook("%s: %s" % (f, e))
        for d in root:
            key = (d.findtext("defName") or d.get("Name") or "").strip()
            if not key:
                continue
            if d.tag == "ThingDef":
                things.setdefault(key, (d, f))
            elif d.tag == "RecipeDef":
                recipes.setdefault(key, (d, f))
    return things, recipes


def resolved(name, raw, cache, depth=0):
    if name in cache:
        return cache[name]
    el, _f = raw[name]
    parent = el.get("ParentName")
    out = merge(resolved(parent, raw, cache, depth + 1), el) if parent in raw and depth < 32 else copy.deepcopy(el)
    cache[name] = out
    return out


def classes(el, path):
    return [li.get("Class", "") for li in el.findall(path + "/li")]


def takes_cord(d):
    if (d.findtext("building/isPowerConduit") or "").strip().lower() == "true":
        return False          # a conduit or cord is the line itself, not a device a cord goes into
    comps = classes(d, "comps")
    tags = [x.text.strip() for x in d.findall("building/buildingTags/li") if x.text]
    return any(c.split(".")[-1] == "CompProperties_Power" for c in comps) or CONDUIT_TAG in tags


def joins_pipes(d, baths):
    tc = (d.findtext("thingClass") or "").strip().split(".")[-1]
    comps = [c.split(".")[-1] for c in classes(d, "comps")]
    tags = [x.text.strip() for x in d.findall("building/buildingTags/li") if x.text]
    return tc in PIPE_CLASSES or any(c in PIPE_COMPS for c in comps) or PIPE_TAG in tags or d.findtext("defName") in baths


def bath_users(recipes, things):
    """Recipe users of a liquid-bath recipe (RM_LiquidNet.IsBathBench), named by either side."""
    bath = {n for n, (r, _f) in recipes.items() if any(c.endswith(BATH_EXT) for c in classes(r, "modExtensions"))}
    users = set()
    for n in bath:
        users |= {li.text.strip() for li in recipes[n][0].findall("recipeUsers/li") if li.text}
    for n, (t, _f) in things.items():
        if any((li.text or "").strip() in bath for li in t.findall("recipes/li")):
            users.add(n)
    return users


def census(mods):
    modes, clear, default = contract()
    if default not in modes or not clear or any(c not in modes for c in clear):
        raise CouldNotLook("the contract is incoherent: modes %s, port-clear %s, default %s" % (modes, clear, default))
    red, green = [], []
    for mod in mods:
        moddir = os.path.join(SRC, mod)
        mid = about_id(moddir)
        things, recipes = read_mod(moddir)
        baths = bath_users(recipes, things)
        cache = {}
        for name, (raw, f) in sorted(things.items()):
            if raw.get("Abstract", "").lower() == "true":
                continue
            d = resolved(name, things, cache)
            decl = [li for li in d.findall("modExtensions/li") if li.get("Class") == EXT_CLASS]
            rel = os.path.relpath(f, SRC)
            pipe = joins_pipes(d, baths)
            # the guard lives on the <li> as written, in this def or a parent of this mod
            for li in decl:
                if mid != GSS_ID and GSS_ID not in (li.get("MayRequire") or "").lower().split(","):
                    red.append("%s %s (%s): the declaration has no MayRequire=\"%s\"" % (mod, name, rel, GSS_ID))
            if len(decl) > 1:
                red.append("%s %s (%s): %d cord-entry declarations; one only" % (mod, name, rel, len(decl)))
            entry = (decl[-1].findtext("entry") or default).strip() if decl else None
            if entry is not None and entry not in modes:
                red.append("%s %s (%s): entry '%s' is not a mode of the contract (%s)" % (mod, name, rel, entry, ", ".join(modes)))
                continue
            if not (pipe and takes_cord(d)):
                continue
            if entry is None:
                red.append("%s %s (%s): takes a cord and joins pipes, and declares no cord entry" % (mod, name, rel))
            elif entry not in clear:
                red.append("%s %s (%s): entry '%s' puts the cord on a pipe port (port-clear: %s)" % (mod, name, rel, entry, ", ".join(clear)))
            else:
                green.append("%s %s: %s" % (mod, name, entry))
    return red, green


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mods", nargs="+", default=["GimmeSomeSlack", "FlowWorks"])
    a = ap.parse_args(argv)
    try:
        red, green = census(a.mods)
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    for g in green:
        print("ok   %s" % g)
    for r in red:
        print("FAIL %s" % r)
    if not red and not green:
        print("COULD NOT LOOK: no def takes a cord and joins pipes in %s; the census read nothing it decides on" % ", ".join(a.mods))
        return 2
    print("%s: %d pipe devices declared port-clear, %d faults" % ("RED" if red else "GREEN", len(green), len(red)))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
