#!/usr/bin/env python3
"""texpath_closure_lint.py — a texPath must resolve in a mod that loads whenever the def that names it loads.

WHY. texture_gap_lint.py counts a texPath as found (OK_SRC) when ANY mod under src/ ships the picture. The game only
finds it when the mod that ships it is active. A def of mandrake.rm.biomes that names a picture only SWBestiary ships
loads with no picture on every list without SWBestiary: the DirectSun small list logged "Failed to find any textures
at swanimals/BiomesTeam/BMT_Caverns/Things/Animal/TruffleMole/TruffleMole" (Steve2 Player.log, 2026-12-11 21:43;
item RIMMANDRAKE_FIX_BIVALVE_LATTICE_FROSTBITE_CONFIG_ERRORS). An alternate graphic resolves only when a pawn rolls
it, so its miss logs nothing at load and shows magenta in play.

For each texPath-like element (tag contains "texpath") in src/<tier>/<mod>/{Defs,Patches}/**/*.xml, each literal
expansion, the first class that matches:
  IN_CLOSURE      a PNG for it (file, facing or Graphic_Random folder) is in the referring mod, a mod composed into
                  the same package, or a mod in the referrer's hard-dependency closure (About.xml modDependencies)
  VANILLA         the base game or a DLC ships it (vanilla_art.which: Assets.zip entry names; all five DLCs assumed)
  GUARDED         a MayRequire / MayRequireAnyOf, PatchOperationFindMod match, or LoadFolders IfModActive condition
                  guarantees a mod that ships it
  OUT_OF_CLOSURE  only a mod outside that closure ships it                                          -> FAIL
  UNMEASURED      only an outside mod ships it and the base-game archives could not be read          -> exit 2
Paths no src mod ships at all, and UI/ paths, are texture_gap_lint.py's census, not this one's (not judged, counted).

    python3 src/RimMandrake/Utils/art/texpath_closure_lint.py [--package mandrake.rm.biomes] [-v]
Exit 0 none out of closure; 1 one or more OUT_OF_CLOSURE; 2 none out of closure but some UNMEASURED.
Every run prints the count read in each class, the worst case and the limit (zero OUT_OF_CLOSURE).
"""
from __future__ import annotations

import argparse
import os
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import placeholder_lint as PL  # noqa: E402
import lint_def_type_refs as T  # noqa: E402

FAIL_CLASS = "OUT_OF_CLOSURE"


def vanilla_lookup():
    """-> has(texPath) -> bool for the base game and its DLCs, or None when no base-game archive is readable here.
    texture_gap_lint.py asks the same question through this one function."""
    try:
        import vanilla_art as VA
        if not VA.packs():
            return None
        # the game's own lookup, as PL.resolve does for src: the file, a facing of a Graphic_Multi, or a Graphic_Random
        # folder with a picture in it (vanilla_art.which answers the exact file only)
        return lambda tp: any(VA.which(tp + s) for s in ("",) + PL.FACINGS) or bool(VA.ls(tp.rstrip("/") + "/"))
    except Exception:  # noqa: BLE001  (no install, no zstd-capable zipfile: the cases read UNMEASURED, never pass)
        return None


def refs(path: Path, graph):
    """Yield (texPath, positive guard clauses), where each clause requires any one of its packages."""
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return
    lf = tuple(frozenset({pk})
               for folder, pks in graph.loadfolder_guards(T.find_mod_root(str(path)) or "")
               if str(path).startswith(folder + os.sep) for pk in pks)

    def packages(value):
        return frozenset(x.strip().lower() for x in value.split(",") if x.strip())

    def walk(el, guards):
        guards += tuple(frozenset({pk}) for pk in packages(el.get("MayRequire", "")))
        any_of = packages(el.get("MayRequireAnyOf", ""))
        if any_of:
            guards += (any_of,)
        if isinstance(el.tag, str) and "texpath" in el.tag.lower() and (el.text or "").strip():
            yield el.text.strip().replace("\\", "/"), guards

        match_guard = ()
        if (el.get("Class") or "").endswith("PatchOperationFindMod"):
            names = [(li.text or "").strip().lower() for li in el.findall("mods/li")]
            mods = frozenset(graph.name_pkg.get(nm, nm) for nm in names if nm)
            if mods:
                match_guard = (mods,)
        for ch in el:
            yield from walk(ch, guards + match_guard if ch.tag == "match" else guards)

    yield from walk(root, lf)


def census(package: str | None = None, files=None, roots=None, graph=None, vanilla="load"):
    """-> list of rows {file, texPath, class, owners}; `package` keeps only referrers composed into that package."""
    graph = graph or T.DepGraph()
    roots = PL.texture_roots() if roots is None else roots
    vanilla = vanilla_lookup() if vanilla == "load" else vanilla
    files = PL.def_xml_files() if files is None else files
    pkg_of = {}

    def node_of(mod_root):
        if mod_root not in pkg_of:
            pkg, _ = T.about_info(mod_root) if mod_root else (None, "")
            pkg_of[mod_root] = (pkg, graph.node(pkg))
        return pkg_of[mod_root]

    want = package.lower() if package else None
    rows = []
    for f in files:
        ref_root = T.find_mod_root(str(f))
        ref_pkg, ref_node = node_of(ref_root)
        if want and ref_node != graph.node(want):
            continue
        clo = graph.closure(ref_node) if ref_node else set()
        for tp, guards in refs(Path(f), graph):
            for lit in (PL.expand(tp) or [tp]):
                if lit.startswith("UI/"):
                    continue
                hits = PL.resolve(lit, roots)
                if not hits:
                    continue
                owners = {node_of(T.find_mod_root(str(h))) for h in hits}
                owner_ids = {pkg for owner in owners for pkg in owner if pkg}
                rel = os.path.relpath(f, PL.REPO)
                row = {"file": rel, "texPath": lit, "owners": sorted(p or "?" for p, _ in owners)}
                if any(n == ref_node or n in clo for _, n in owners):
                    row["class"] = "IN_CLOSURE"
                elif vanilla is None:
                    row["class"] = "UNMEASURED"
                elif vanilla(lit):
                    row["class"] = "VANILLA"
                elif any(clause <= owner_ids for clause in guards):
                    row["class"] = "GUARDED"
                else:
                    row["class"] = FAIL_CLASS
                rows.append(row)
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", help="judge only defs that load with this packageId (e.g. mandrake.rm.biomes)")
    ap.add_argument("-v", action="store_true", help="print every row that is not IN_CLOSURE")
    a = ap.parse_args(argv)
    rows = census(a.package)
    c = Counter(r["class"] for r in rows)
    print("texpath_closure_lint%s: %d references read; %s" % (" (" + a.package + ")" if a.package else "", len(rows),
                                                              dict(sorted(c.items()))))
    for r in rows:
        if r["class"] == FAIL_CLASS or (a.v and r["class"] != "IN_CLOSURE"):
            print("  %-14s %s  [%s] ships only in %s" % (r["class"], r["texPath"], r["file"], ", ".join(r["owners"])))
    bad = c.get(FAIL_CLASS, 0)
    print("worst: %d %s (limit 0); %d UNMEASURED" % (bad, FAIL_CLASS, c.get("UNMEASURED", 0)))
    if bad:
        print("texpath_closure_lint: FAIL")
        return 1
    if c.get("UNMEASURED"):
        print("texpath_closure_lint: UNMEASURED (no base-game archive readable: vanilla_art.packs())")
        return 2
    print("texpath_closure_lint: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
