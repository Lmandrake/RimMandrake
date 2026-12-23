#!/usr/bin/env python3
"""
biomes_compose_prove.py — live load-proof for a joined big mod: 'RimMandrake:
Baroque Biomes' (BAROQUE_BIOMES_COMPOSE_1), or with --group another group of
src/big_mods.json. READ-ONLY bridge calls only.

    python.exe src/RimMandrake/Utils/biomes_compose_prove.py            # current compose_wave
    python.exe src/RimMandrake/Utils/biomes_compose_prove.py --expect-off Contagion
    python.exe src/RimMandrake/Utils/biomes_compose_prove.py --group core    # the parts of Core that have passed

Run under python.exe from the repo root (RimBridge binds Windows loopback;
WSL cannot reach it — CLAUDE.md).

For every composed entry it derives the EXPECTED concrete defs from the entry's
own Defs/ XML — minus files held in DEPLOY_HOLD.txt (never deployed) and minus
any def element whose MayRequire/MayRequireAnyOf names a mod absent from the
live ModsConfig — then asks the running game for every one with jawa/get_defs
and reads the tool's own foundCount/notFound (never a substring match: a failed
call must read as UNMEASURED, not as absent). It also reads each roster
BiomeDef's generatesNaturally and modContentPack, so a toggle's worldgen gate
is checked against what the settings file says.

Exit: 0 every expected def resolved and every gate matches · 1 a gap · 2 could
not ask (bridge down / tool failed) — UNMEASURED, not a finding.
"""
import argparse
import collections
import fnmatch
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import biomes_compose as BC                  # noqa: E402
import deploy_custom_mods as D               # noqa: E402
from game_paths import MODS_CONFIG           # noqa: E402
from rimbridge_client import RimBridge, resolve_endpoint   # noqa: E402

BATCH = 150


def active_ids():
    r = ET.parse(MODS_CONFIG).getroot()
    return {(li.text or "").strip().lower() for li in r.find("activeMods").findall("li")}


def mr_ok(el, active, fmap=None):
    fmap = fmap or {}

    def resolved(x):
        k = x.strip().lower()
        return fmap.get(k, k)
    one = el.get("MayRequire")
    if one and any(resolved(x) not in active for x in one.split(",")):
        return False
    anyof = el.get("MayRequireAnyOf")
    if anyof and not any(resolved(x) in active for x in anyof.split(",")):
        return False
    return True


def _cond_ok(cond, active):
    if "IfModActive" in cond:
        if not any(x.strip().lower() in active for x in cond["IfModActive"].split(",") if x.strip()):
            return False
    if "IfModActiveAll" in cond:
        if any(x.strip().lower() not in active for x in cond["IfModActiveAll"].split(",") if x.strip()):
            return False
    if "IfModNotActive" in cond:
        if any(x.strip().lower() in active for x in cond["IfModNotActive"].split(",") if x.strip()):
            return False
    return True


def expected(e, holds, active, version=None, fmap=None, tid=""):
    d = BC.entry_dir(SRC, e)
    out, skipped_held, skipped_mr = [], 0, 0
    if version:
        rels = sorted(r for r in D.tree(d) if r.split(os.sep)[0] != "About")
        roots = [sub for sub, cond in BC.live_roots(d, rels, version, fmap or {}, tid, e["key"]) if _cond_ok(cond, active)]
    else:
        roots = [""]
    for sub in roots:
        defs_dir = os.path.join(d, sub, "Defs") if sub else os.path.join(d, "Defs")
        for dp, _, fns in os.walk(defs_dir):
            for fn in sorted(fns):
                if not fn.lower().endswith(".xml"):
                    continue
                p = os.path.join(dp, fn)
                key = "%s/%s" % (e["source"], os.path.relpath(p, d).replace(os.sep, "/"))
                try:
                    root = ET.parse(p).getroot()
                except ET.ParseError:
                    continue
                held = any(fnmatch.fnmatch(key, h["pattern"]) for h in holds)
                for el in root:
                    if not isinstance(el.tag, str):
                        continue
                    dn = (el.findtext("defName") or "").strip()
                    if not dn or (el.get("Abstract") or "").lower() == "true":
                        continue
                    if held:
                        skipped_held += 1
                        continue
                    if not mr_ok(el, active, fmap):
                        skipped_mr += 1
                        continue
                    out.append((el.tag, dn))     # full tag: a namespaced custom def type resolves only by its full name
    return sorted(set(out)), skipped_held, skipped_mr


def source_generates(e, dn):
    """The generatesNaturally the game loads for BiomeDef `dn` of this part: its own, else its nearest ParentName's
    (any file of the part), else the game's default, true."""
    by_name, start = {}, None
    for dp, _, fns in os.walk(os.path.join(BC.entry_dir(SRC, e), "Defs")):
        for fn in sorted(fns):
            if not fn.lower().endswith(".xml"):
                continue
            try:
                r = ET.parse(os.path.join(dp, fn)).getroot()
            except ET.ParseError:
                continue
            for el in r.findall("BiomeDef"):
                if el.get("Name"):
                    by_name[el.get("Name")] = el
                if (el.findtext("defName") or "").strip() == dn:
                    start = el
    seen = set()
    while start is not None:
        v = start.findtext("generatesNaturally")
        if v is not None:
            return v.strip().lower() != "false"
        parent = start.get("ParentName")
        start = None if parent in seen else by_name.get(parent)
        seen.add(parent)
    return True


def ask(rb, pairs, fields=""):
    """-> {(type, name): def dict} for found; raises on a failed call."""
    found = {}
    for i in range(0, len(pairs), BATCH):
        chunk = pairs[i:i + BATCH]
        res = rb.call("jawa/get_defs", {"defs": ";".join("%s/%s" % p for p in chunk),
                                         "fields": fields, "limit": len(chunk)})
        if not isinstance(res, dict) or not res.get("success"):
            raise RuntimeError("jawa/get_defs failed: %s" % str(res))
        if res.get("requested") != len(chunk):
            raise RuntimeError("asked %d, tool says requested=%s" % (len(chunk), res.get("requested")))
        for dd in res.get("defs", []):
            if dd.get("found"):
                t, _, n = (dd.get("requested") or "").partition("/")
                found[(t, n)] = dd
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--expect-off", action="append", default=[],
                    help="roster key whose toggle the settings file turns OFF")
    ap.add_argument("--group", default="biomes", help="a group of src/big_mods.json (default: biomes)")
    a = ap.parse_args()
    try:
        m = BC.joining(SRC, a.group)
    except BC.ComposeError as e:
        print("UNMEASURED: %s" % e)
        return 2
    entries = BC.composed_entries(m)
    holds = D.load_holds()
    active = active_ids()
    version = m["about"]["supportedVersions"][-1]
    fmap = BC.folded_ids(SRC, also=a.group)
    tid = m["about"]["packageId"].lower()
    print("live ModsConfig: %d active; %s %s" % (
        len(active), m["about"]["packageId"],
        "ACTIVE" if tid in active else "NOT ACTIVE"))
    host, port, token = resolve_endpoint()
    if not token:
        print("UNMEASURED: no bridge token in Player.log")
        return 2
    gaps = 0
    try:
        with RimBridge(host, port, token) as rb:
            print("\n%-16s %8s %8s %6s %6s  %s" % ("entry", "expected", "found", "held", "MayReq", "missing"))
            for e in entries:
                pairs, sh, smr = expected(e, holds, active, version=version, fmap=fmap, tid=tid)
                found = ask(rb, pairs)
                miss = [p for p in pairs if p not in found]
                gaps += bool(miss)
                print("%-16s %8d %8d %6d %6d  %s" % (e["key"], len(pairs), len(pairs) - len(miss),
                                                    sh, smr, ", ".join("%s/%s" % p for p in miss[:6])
                                                    + (" …+%d" % (len(miss) - 6) if len(miss) > 6 else "")))
            print("\nworldgen gate (BiomeDef.generatesNaturally) and owning mod:")
            for e in entries:
                for dn in BC.biome_defnames(BC.entry_dir(SRC, e)):
                    f = ask(rb, [("BiomeDef", dn)], "generatesNaturally")
                    dd = f.get(("BiomeDef", dn))
                    if not dd:
                        print("  %-22s NOT LOADED" % dn)
                        gaps += 1
                        continue
                    gn = str((dd.get("fields") or {}).get("generatesNaturally")).lower()
                    owner = dd.get("packageId")
                    if owner != m["about"]["packageId"]:
                        gaps += 1
                    # the gate ANDs with the def's own shipped value (WeepingStones ships false)
                    want = "false" if (e["key"] in a.expect_off
                                       or not source_generates(e, dn)) else "true"
                    ok = gn == want
                    gaps += not ok
                    print("  %-22s generatesNaturally=%-5s (want %-5s) %s  loaded from %s (%s)"
                          % (dn, gn, want, "OK" if ok else "MISMATCH", owner, dd.get("modName")))
    except Exception as ex:                   # bridge down, tool failed: could not ask
        print("UNMEASURED: %s: %s" % (type(ex).__name__, ex))
        return 2
    print("\n%s" % ("PROVEN: every expected def resolved and every gate matches"
                    if not gaps else "GAPS: %d (see above)" % gaps))
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
