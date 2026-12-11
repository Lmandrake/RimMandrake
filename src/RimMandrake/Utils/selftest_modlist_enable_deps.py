#!/usr/bin/env python3
"""modlist_swap.py --enable: a mod folder's dependency that is on neither the live list nor FULL.LATEST is resolved through
the installed mods (modset_builder.package_closure), not refused, when a mod folder or the Workshop holds it.

Harm guarded: on 2026-12-10 `--enable RimMandrake.Biomes SWBestiary Ignition` (the flyer state read of
FLYER_TIER_THREE_REBUILD_EASY_WINGS_ONLY) refused with "needs mandrake.rm.ignition, which neither the live list nor
FULL.LATEST holds", though Ignition was deployed in the game's Mods folder and named in the same call: every live proof
whose `live-mods:` line names a biome folded into RimMandrake.Biomes could not set up its list.
Kept: a dependency installed nowhere still refuses by name, and nothing is written.
Temp files only; the scan of this host's installs is replaced (no Windows mount read)."""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import zoom_guard as Z
import modlist_swap as S
import modset_builder as MB

fails = []


def check(name, cond):
    if not cond:
        fails.append(name)


def cfg(ids):
    return "<ModsConfigData>\n  <activeMods>\n%s  </activeMods>\n</ModsConfigData>" % "".join(
        "    <li>%s</li>\n" % i for i in ids)


def ids_of(p):
    return Z.active_ids(open(p, encoding="utf-8").read())


ABOUT = {"Biomes": ("mandrake.rm.biomes", ["ludeon.rimworld", "mandrake.rm.ignition"]),
         "Orphan": ("mandrake.rm.orphan", ["nobody.has.this"])}
IGNITION_DEP = "fixture.ignition.support"
INSTALLED = {"mandrake.rm.ignition": ["brrainz.harmony", IGNITION_DEP, "mandrake.rm.ignition"]}


def closure(pkgs):
    seen, missing = [], []
    for p in pkgs:
        if p in INSTALLED:
            seen += [x for x in INSTALLED[p] if x not in seen]
        else:
            missing.append(p)
    return seen, missing


# merged, pure: an unranked id never goes ahead of an id listed before it in `add` (its dependency), even when a later
# new id is ranked ahead of that dependency; and an id already live is no "later" id to go before
got = S.merged(["h", "d"], ["d", "a", "r"], ["r", "h", "d"])
check("merged keeps an unranked id after its dependency: %r" % got, got == ["r", "h", "d", "a"])
got = S.merged(["b", "h"], ["a", "b"], [])
check("merged puts no new id ahead of an id that was live: %r" % got, got == ["b", "h", "a"])

BASE = ["brrainz.harmony", "ludeon.rimworld", Z.ZOOM]
with tempfile.TemporaryDirectory() as d:
    live, full = os.path.join(d, "live.xml"), os.path.join(d, "full.xml")
    saved = (S.LIVE, S.STORE, S.FULL, S.about, S.split_names, MB.package_closure, Z.zoom_installed)
    S.LIVE, S.STORE, S.FULL = live, os.path.join(d, "store"), full
    S.about = lambda n: ABOUT.get(n)
    S.split_names = lambda names, folder=None: ([], list(names))
    MB.package_closure = closure
    Z.zoom_installed = lambda: True
    try:
        open(full, "w").write(cfg(BASE))
        open(live, "w").write(cfg(BASE))
        rc = S.enable(["Biomes"], True)
        got = ids_of(live)
        check("a deployed dependency off both lists is enabled, not refused (rc %r)" % rc, rc == 0)
        check("the dependency and the mod are both on the list: %r" % got,
              "mandrake.rm.ignition" in got and "mandrake.rm.biomes" in got)
        check("the dependency comes before the mod that needs it: %r" % got,
              "mandrake.rm.ignition" in got and "mandrake.rm.biomes" in got
              and got.index("mandrake.rm.ignition") < got.index("mandrake.rm.biomes"))
        check("Ignition's installed dependency off both lists comes before Ignition: %r" % got,
              IGNITION_DEP in got and "mandrake.rm.ignition" in got
              and got.index(IGNITION_DEP) < got.index("mandrake.rm.ignition"))
        check("no id twice: %r" % got, len(got) == len(set(got)))
        # the case of 2026-12-10: the mod is on FULL.LATEST (placed by its rank), its dependency is not (placed last)
        open(full, "w").write(cfg(BASE + ["mandrake.rm.biomes"]))
        open(live, "w").write(cfg(BASE))
        rc = S.enable(["Biomes"], True)
        got = ids_of(live)
        check("ranked mod, unranked dependency: the dependency still comes first: %r" % got,
              rc == 0 and "mandrake.rm.ignition" in got and "mandrake.rm.biomes" in got
              and got.index("mandrake.rm.ignition") < got.index("mandrake.rm.biomes"))
        open(full, "w").write(cfg(BASE))
        open(live, "w").write(cfg(BASE))
        rc = S.enable(["Orphan"], True)
        check("a dependency installed nowhere still refuses (rc %r)" % rc, rc == 2)
        check("a refusal writes nothing", ids_of(live) == BASE)
    finally:
        S.LIVE, S.STORE, S.FULL, S.about, S.split_names, MB.package_closure, Z.zoom_installed = saved

if fails:
    print("FAIL selftest_modlist_enable_deps: " + "; ".join(fails))
    sys.exit(1)
print("PASS selftest_modlist_enable_deps")
