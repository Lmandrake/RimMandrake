#!/usr/bin/env python3
"""banned_factions.py - the guard that no faction the owner banned can raid, trade, visit or show in a list.

Registry (data): src/RimMandrake/Utils/factions/banned_factions.json. Removed-entry contract:
 design/specs/2026-12-12-banned-faction-removal/boundary.md. Design and the 1.6 source behind every banish check:
design/RimMandrake/factions_unwanted_and_lingering_2026-10-20.md.

  check-repo              offline, the repo only: each banned def carries the registry's 'banish' values (our own def
                          in its file, a donor/DLC def in the patch file), the orbital traders are unfactioned, and
                          no other XML or C# string literal under src/ names a banned defName. A removed entry
                          has no definition or production reference, including at previously allowlisted paths.
  check-save <rws>...     a savegame: each banned faction is ABSENT, or BANISHED (effectively hidden, defeated, owns
                          no world object). LIVE fails; any removed entry present fails. --dump <capture> resolves def.hidden; without it the stored
                          <hidden> must be True.
  inventory <capture> <rws>
                          a markdown table of every faction in the save (and every FactionDef of ours) with its
                          flags, counts, what its def lets it do, settlements, leader and relation to the player.
  check-dump <capture>    a def-dump capture (DefDump/captures/<id>): each banned def present in the running game has
                          the banish values (removed definitions stay absent), the orbital traders name no faction, and the registry's content_cut
                          holds (no quest, linked site GenStep or ThingSetMaker generates a cut faction's pawns).
                          The post-deploy proof. check-repo also asserts each content_cut op is in the patch.

Exit 0 pass, 1 fail, 2 UNMEASURED (an instrument that saw nothing: no factions parsed, no defs in the dump).
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
REGISTRY = os.path.join(ROOT, "src", "RimMandrake", "Utils", "factions", "banned_factions.json")
PASS, FAIL, UNMEASURED = 0, 1, 2


def load_registry(path=REGISTRY):
    reg = json.load(open(path, encoding="utf-8"))
    reg["_banish_fields"] = {k: v for k, v in reg["banish"].items() if not k.startswith("_")}
    return reg


def _norm(v):
    return str(v).strip().lower()


# ---------------------------------------------------------------- check-repo

def patch_ops(patch_path):
    """{defName: {field: value}} for FactionDefs set by the replace-or-add idiom, and the set of TraderKindDefs whose
    <faction> is removed. Read from the XML structure, not by regex over text."""
    root = ET.parse(patch_path).getroot()
    sets, removed = {}, set()
    rx_field = re.compile(r'^/Defs/FactionDef\[defName="([^"]+)"\]/(\w+)$')
    rx_trader = re.compile(r'^/Defs/TraderKindDef\[defName="([^"]+)"\]/faction$')
    for el in root.iter():
        cls = el.get("Class") or ""
        xp = (el.findtext("xpath") or "").strip()
        if cls == "PatchOperationReplace":
            m = rx_field.match(xp)
            val = el.find("value")
            if m and val is not None and len(val):
                sets.setdefault(m.group(1), {})[m.group(2)] = (val[0].text or "").strip()
        elif cls == "PatchOperationRemove":
            m = rx_trader.match(xp)
            if m:
                removed.add(m.group(1))
    # the nomatch Add must carry the same value as the Replace, or one branch silently disagrees
    adds = {}
    for el in root.iter():
        if (el.get("Class") or "") == "PatchOperationAdd":
            m = re.match(r'^/Defs/FactionDef\[defName="([^"]+)"\]$', (el.findtext("xpath") or "").strip())
            val = el.find("value")
            if m and val is not None:
                for child in val:
                    adds.setdefault(m.group(1), {})[child.tag] = (child.text or "").strip()
    return sets, adds, removed


def own_def_fields(def_file, def_name):
    if not os.path.isfile(def_file):
        return None
    for fd in ET.parse(def_file).getroot().iter("FactionDef"):
        if (fd.findtext("defName") or "").strip() == def_name:
            return {c.tag: (c.text or "").strip() for c in fd}
    return None


_STRING_LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')


def references(root_dir, names, allow, removed_names=()):
    """(relpath, name, where) for every XML element text / attribute or C# string literal naming a banned def,
    outside the allowlist. Comments are not references."""
    hits = []
    removed_names = set(removed_names)
    allow = {os.path.normpath(a["path"] if isinstance(a, dict) else a) for a in allow}
    src = os.path.join(root_dir, "src")
    for dp, dns, fns in os.walk(src):
        dns[:] = [d for d in dns if d not in ("obj", "bin", "__pycache__", ".git")]
        for fn in fns:
            p = os.path.join(dp, fn)
            rel = os.path.normpath(os.path.relpath(p, root_dir))
            # A retained banish def can have reasoned references. A commissioned
            # removal has no such exception, even at a historical allowlisted path.
            checked_names = removed_names if rel in allow else names
            if not checked_names:
                continue
            if fn.endswith(".xml"):
                try:
                    tree = ET.parse(p)
                except ET.ParseError:
                    continue
                for el in tree.getroot().iter():
                    vals = [(el.text or "").strip()] + [v.strip() for v in el.attrib.values()]
                    for v in vals:
                        if v in checked_names:
                            hits.append((rel, v, "<%s>" % el.tag))
            elif fn.endswith(".cs"):
                text = open(p, encoding="utf-8", errors="replace").read()
                text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
                text = re.sub(r"//[^\n]*", "", text)
                for m in _STRING_LIT.finditer(text):
                    if m.group(1) in checked_names:
                        hits.append((rel, m.group(1), "string literal"))
    return hits


def content_cut_repo(reg, patch_path):
    """Each content_cut route has its op in the patch: a quest's rootSelectionWeight set to 0 on both branches, a
    GenStepDef's linkWithSite removed, a ThingSetMakerDef's pawn option removed."""
    cc = reg.get("content_cut")
    if not cc:
        return []
    ops = []
    for el in ET.parse(patch_path).getroot().iter():
        cls = el.get("Class") or ""
        if cls in ("PatchOperationReplace", "PatchOperationAdd", "PatchOperationRemove"):
            val = el.find("value")
            ops.append((cls, (el.findtext("xpath") or "").strip(),
                        {c.tag: (c.text or "").strip() for c in val} if val is not None else {}))
    bad = []
    for q in cc.get("quests_zero_weight", []):
        rep = [v for c, x, v in ops if c == "PatchOperationReplace"
               and x == '/Defs/QuestScriptDef[defName="%s"]/rootSelectionWeight' % q]
        add = [v for c, x, v in ops if c == "PatchOperationAdd" and x == '/Defs/QuestScriptDef[defName="%s"]' % q
               and "rootSelectionWeight" in v]
        if not rep or not add or any(_norm(v.get("rootSelectionWeight")) != "0" for v in rep + add):
            bad.append("QuestScriptDef %s: rootSelectionWeight is not set to 0 (Replace and nomatch Add) in the patch" % q)
    for g in cc.get("gensteps_unlinked", []):
        if not any(c == "PatchOperationRemove" and x == '/Defs/GenStepDef[defName="%s"]/linkWithSite' % g
                   for c, x, _ in ops):
            bad.append("GenStepDef %s: linkWithSite is not removed in the patch" % g)
    for t in cc.get("thingsetmaker_pawn_options_removed", []):
        want = '/Defs/ThingSetMakerDef[defName="%s"]/root/options/li[thingSetMaker/pawnKind="%s"]' % (t["def"], t["pawnKind"])
        if not any(c == "PatchOperationRemove" and x == want for c, x, _ in ops):
            bad.append("ThingSetMakerDef %s: the %s option is not removed in the patch" % (t["def"], t["pawnKind"]))
    return bad


def content_cut_dump(reg, capture):
    """(bad, measured). The loaded defs: each listed quest has weight 0, each listed GenStepDef has no site link, and
    no linked GenStepDef (outside gensteps_unreachable) or any ThingSetMakerDef generates a banned faction or kind."""
    cc = reg.get("content_cut")
    if not cc:
        return [], True
    qd, gd, td = (dump_defs(capture, t) for t in ("QuestScriptDef", "GenStepDef", "ThingSetMakerDef"))
    if not qd or not gd or not td:
        return [], False
    bad = []
    facs, kinds = set(cc.get("factions", [])), set(cc.get("pawn_kinds", []))
    for q in cc.get("quests_zero_weight", []):
        d = qd.get(q)
        if d is not None and float(d["fields"].get("rootSelectionWeight") or 0) != 0:
            bad.append("QuestScriptDef %s: rootSelectionWeight is %r, want 0" % (q, d["fields"].get("rootSelectionWeight")))
    for g in cc.get("gensteps_unlinked", []):
        d = gd.get(g)
        if d is not None and d["fields"].get("linkWithSite"):
            bad.append("GenStepDef %s: still linked to site %s" % (g, d["fields"]["linkWithSite"]))
    skip = set(cc.get("gensteps_unreachable", {}))
    for dn, d in gd.items():
        gs = d["fields"].get("genStep") or {}
        if dn not in skip and d["fields"].get("linkWithSite") and isinstance(gs, dict) and gs.get("factionDef") in facs:
            bad.append("GenStepDef %s (site %s) generates faction %s" % (dn, d["fields"]["linkWithSite"], gs["factionDef"]))
    rx = re.compile(r'"pawnKind": "(%s)"' % "|".join(re.escape(k) for k in sorted(kinds))) if kinds else None
    for dn, d in td.items():
        m = rx.search(json.dumps(d["fields"])) if rx else None
        if m:
            bad.append("ThingSetMakerDef %s still generates pawn kind %s" % (dn, m.group(1)))
    return bad, True


def check_repo(reg, root_dir=ROOT, out=print):
    want = reg["_banish_fields"]
    bad = []
    patch_path = os.path.join(root_dir, reg["patch_file"])
    if not os.path.isfile(patch_path):
        out("FAIL patch file missing: %s" % reg["patch_file"])
        return FAIL
    sets, adds, removed = patch_ops(patch_path)
    n = 0
    for f in reg["factions"]:
        dn = f["defName"]
        n += 1
        if f.get("disposition") == "removed":
            # Its absence/presence is read by the production-reference scan below;
            # no former own_def_file is opened or treated as a required tombstone.
            continue
        if f.get("own_def_file"):
            have = own_def_fields(os.path.join(root_dir, f["own_def_file"]), dn)
            if have is None:
                bad.append("%s: not found in its own def file %s" % (dn, f["own_def_file"]))
                continue
            where = f["own_def_file"]
        else:
            have = sets.get(dn, {})
            add = adds.get(dn, {})
            for k, v in want.items():
                if k in have and _norm(add.get(k)) != _norm(v):
                    bad.append("%s: Replace sets %s=%s but the nomatch Add sets %r" % (dn, k, v, add.get(k)))
            where = reg["patch_file"]
        for k, v in want.items():
            if _norm(have.get(k)) != _norm(v):
                bad.append("%s: %s should be %s, %s has %r" % (dn, k, v, where, have.get(k)))
    for t in reg.get("orbital_traders_unfactioned", []):
        if t not in removed:
            bad.append("TraderKindDef %s: <faction> is not removed in %s" % (t, reg["patch_file"]))
    bad.extend(content_cut_repo(reg, patch_path))
    names = {f["defName"] for f in reg["factions"]}
    removed_names = {f["defName"] for f in reg["factions"] if f.get("disposition") == "removed"}
    for rel, name, where in references(root_dir, names, reg.get("reference_allowlist", []), removed_names):
        if name in removed_names:
            bad.append("%s names removed faction %s (%s); remove the definition/reference or use a wanted faction; "
                       "a removed name has no allowlist exception" % (rel, name, where))
        else:
            bad.append("%s names banned faction %s (%s); point it at a wanted faction, or allowlist it in the registry "
                       "with a reason" % (rel, name, where))
    out("banned factions in registry: %d (a zero is an instrument failure, not a pass)" % n)
    for b in bad:
        out("  FAIL " + b)
    if n == 0:
        return UNMEASURED
    return FAIL if bad else PASS


# ---------------------------------------------------------------- check-save

def dump_defs(capture, def_type):
    path = os.path.join(capture, "defs", def_type + ".json")
    if not os.path.isfile(path):
        return None
    return {d["defName"]: d for d in json.load(open(path, encoding="utf-8"))["defs"]}


def save_factions(rws):
    root = ET.parse(rws).getroot()
    fm = root.find("game/world/factionManager/allFactions")
    if fm is None:
        return None, {}
    owned = {}
    wo = root.find("game/world/worldObjects/worldObjects")
    for o in (wo.findall("li") if wo is not None else []):
        fac = o.findtext("faction")
        if fac:
            owned.setdefault(fac, []).append(o.findtext("def"))
    rows = []
    for f in fm.findall("li"):
        rows.append({
            "loadID": f.findtext("loadID") or "0",   # Scribe omits the default 0
            "def": (f.findtext("def") or "").strip(),
            "name": f.findtext("name"),
            "hidden": f.findtext("hidden"),         # nullable: absent means the def decides
            "defeated": _norm(f.findtext("defeated") or "False") == "true",
        })
    return rows, owned


def check_save(reg, rws, dump=None, out=print):
    rows, owned = save_factions(rws)
    if not rows:
        out("UNMEASURED %s: no factions parsed" % rws)
        return UNMEASURED
    fdefs = dump_defs(dump, "FactionDef") if dump else None
    worst = PASS
    out("%s: %d factions" % (os.path.basename(rws), len(rows)))
    for f in reg["factions"]:
        dn = f["defName"]
        inst = [r for r in rows if r["def"] == dn]
        if not inst:
            out("  ABSENT   %s" % dn)
            continue
        if f.get("disposition") == "removed":
            out("  REMOVED BUT PRESENT %s: %d saved instance(s); hidden/defeated is not absence" % (dn, len(inst)))
            worst = FAIL
            continue
        for r in inst:
            if r["hidden"] is not None:
                hid, how = _norm(r["hidden"]) == "true", "stored"
            elif fdefs is not None and dn in fdefs:
                hid, how = bool(fdefs[dn]["fields"].get("hidden")), "def, per dump"
            else:
                hid, how = False, "def unknown without --dump; stored hidden absent"
            objs = owned.get("Faction_" + r["loadID"], [])
            problems = []
            if not hid:
                problems.append("not hidden (%s)" % how)
            if not r["defeated"]:
                problems.append("not defeated")
            if objs:
                problems.append("owns world objects %s" % objs)
            if problems:
                out("  LIVE     %s loadID %s %r: %s" % (dn, r["loadID"], r["name"], "; ".join(problems)))
                worst = FAIL
            else:
                out("  BANISHED %s loadID %s %r (hidden: %s)" % (dn, r["loadID"], r["name"], how))
    return worst


# ---------------------------------------------------------------- check-dump

def check_dump(reg, capture, out=print):
    fdefs = dump_defs(capture, "FactionDef")
    tdefs = dump_defs(capture, "TraderKindDef")
    if not fdefs or not tdefs:
        out("UNMEASURED %s: FactionDef/TraderKindDef missing or empty" % capture)
        return UNMEASURED
    want = reg["_banish_fields"]
    bad = []
    for f in reg["factions"]:
        dn = f["defName"]
        d = fdefs.get(dn)
        if d is None:
            reason = "removed by design" if f.get("disposition") == "removed" else "its supplier is not loaded"
            out("  ABSENT   %s (%s)" % (dn, reason))
            continue
        if f.get("disposition") == "removed":
            bad.append("%s: removed FactionDef is still loaded; hidden/disabled is not absence" % dn)
            continue
        for k, v in want.items():
            if _norm(d["fields"].get(k)) != _norm(v):
                bad.append("%s: %s is %r, want %s" % (dn, k, d["fields"].get(k), v))
    for t in reg.get("orbital_traders_unfactioned", []):
        d = tdefs.get(t)
        if d is not None and d["fields"].get("faction"):
            bad.append("TraderKindDef %s still names faction %s" % (t, d["fields"]["faction"]))
    cbad, measured = content_cut_dump(reg, capture)
    bad.extend(cbad)
    out("%s: %d FactionDefs, %d TraderKindDefs" % (capture, len(fdefs), len(tdefs)))
    if not measured:
        out("  UNMEASURED content_cut: QuestScriptDef/GenStepDef/ThingSetMakerDef missing or empty in the capture")
    for b in bad:
        out("  FAIL " + b)
    return FAIL if bad else (PASS if measured else UNMEASURED)


# ---------------------------------------------------------------- inventory

def inventory(capture, rws, out=print):
    """Markdown table: every faction in the save, then every FactionDef of ours (packageId mandrake.*) not in it."""
    fdefs = dump_defs(capture, "FactionDef") or {}
    root = ET.parse(rws).getroot()
    allf = root.find("game/world/factionManager/allFactions")
    if allf is None:
        out("UNMEASURED %s: no factionManager/allFactions" % rws)
        return UNMEASURED
    facs = allf.findall("li")
    lid = lambda f: f.findtext("loadID") or "0"
    pid = ["Faction_" + lid(f) for f in facs if "Player" in (f.findtext("def") or "")]
    pid = pid[0] if pid else None
    owned = {}
    wo = root.find("game/world/worldObjects/worldObjects")
    for o in (wo.findall("li") if wo is not None else []):
        owned[o.findtext("faction")] = owned.get(o.findtext("faction"), 0) + 1
    insave = {}
    for f in facs:
        rel = "-" if f.findtext("def") == "PlayerColony" else "Neutral"
        rels = f.find("relations")
        for rr in (rels.findall("li") if rels is not None else []):
            if rr.findtext("other") == pid:
                rel = rr.findtext("kind") or "Neutral"
        insave[f.findtext("def")] = (lid(f), f.findtext("name"), owned.get("Faction_" + lid(f), 0),
                                     "Y" if f.findtext("leader") not in (None, "null") else "no", rel)

    def row(dn):
        x = fdefs.get(dn)
        fl = x["fields"] if x else {}
        groups = [g.get("kindDef") for g in fl.get("pawnGroupMakers") or []]
        can = []
        if "Combat" in groups and not fl.get("raidsForbidden"):
            can.append("raid")
        if fl.get("caravanTraderKinds"):
            can.append("caravan")
        if "Peaceful" in groups or "Trader" in groups:
            can.append("visit")
        if fl.get("canGenerateQuestSites"):
            can.append("questsites")
        flags = " ".join(t for t, k in (("H", "hidden"), ("PE", "permanentEnemy"), ("NE", "naturalEnemy")) if fl.get(k))
        s = insave.get(dn)
        tail = ("%s '%s' | %s | %s | %s |" % s) if s else "absent | | | |"
        return "| `%s` | %s | %s | %s/%s/%s | %s | %s" % (
            dn, x["modName"] if x else "NOT IN DUMP", flags, fl.get("startingCountAtWorldCreation"),
            fl.get("maxConfigurableAtWorldCreation"), fl.get("requiredCountAtGameStart"), ",".join(can) or "-", tail)

    out("| FactionDef | mod | flags | start/maxCfg/required | can (by def) | save loadID+name | settlements | leader | to player |")
    out("|---|---|---|---|---|---|---|---|---|")
    seen = []
    for f in facs:
        seen.append(f.findtext("def"))
        out(row(f.findtext("def")))
    for dn in sorted(d for d, x in fdefs.items() if x.get("packageId", "").startswith("mandrake.") and d not in seen):
        out(row(dn))
    return PASS if facs and fdefs else UNMEASURED


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--registry", default=REGISTRY)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check-repo")
    s = sub.add_parser("check-save")
    s.add_argument("saves", nargs="+")
    s.add_argument("--dump", help="def-dump capture dir, to resolve def.hidden")
    d = sub.add_parser("check-dump")
    d.add_argument("capture")
    i = sub.add_parser("inventory", help="markdown table of a save's factions against a def dump")
    i.add_argument("capture")
    i.add_argument("save")
    a = ap.parse_args(argv)
    reg = load_registry(a.registry)
    if a.cmd == "check-repo":
        rc = check_repo(reg)
    elif a.cmd == "check-save":
        rc = max(check_save(reg, p, a.dump) for p in a.saves)
    elif a.cmd == "inventory":
        return inventory(a.capture, a.save)
    else:
        rc = check_dump(reg, a.capture)
    print({PASS: "PASS", FAIL: "FAIL", UNMEASURED: "UNMEASURED"}[rc])
    return rc


if __name__ == "__main__":
    sys.exit(main())
