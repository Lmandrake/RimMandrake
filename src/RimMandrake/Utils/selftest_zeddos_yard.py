#!/usr/bin/env python3
"""Offline proof of PLAYER_START_SITE_1's start-site build: Zeddo's Salvage Yard (RUT_ZeddosYard).

    python3 src/RimMandrake/Utils/selftest_zeddos_yard.py

Bars (each prints PASS/FAIL; exit 1 on any FAIL):
  B1 the committed plan is exactly the generator's output (gen_zeddos_yard_plan.py --check)
  B2 the plan passes the StructureInjections template lint (the GenStep's own reader grammar)
  B3 a CLEAR all rect >= hull 92x86 + 2 margin (96x90) sits at the footprint centre and NO thing's
     occupied cells and NO terrain cell fall inside it (the landing clearing)
  B4 both skylines: >= 60 ship-wreck buildings of >= 6 kinds (ruined ships) and >= 400
     AncientMegastructure terrain cells plus wall stubs (old megastructures)
  B5 every THING is a non-abstract ThingDef of the base game, a DLC or this repo, and every TERRAIN a TerrainDef of
     the base game or a DLC (XML, parsed; sanity probe: Steel and AncientMegastructure must be found, else UNMEASURED=FAIL)
  B6 the defs: RUT_GenStep_ZeddosYard runs this plan at order < 600 (before ReserveGravshipArea), and
     TileMutatorDef RUT_ZeddosYard carries it
  B7 canon.yml pins it: planet.start_tile == 17007 (read by a YAML loader that REFUSES a duplicate key;
     plain safe_load keeps the last silently) and planet.start_tile_mutator == RUT_ZeddosYard, whose start_tile_mutator_src names the final-paint list
     (BIOME_PAINT_ONCE_AT_THE_END_1). canon.yml is the committed record the paint list defers to; the item
     prose under infrastructure/state/items/ is not in a clean export, so it is cross-checked only where present
  B8 planted defects are caught: a thing in the clearing and a 95x90 clearing fail B3; a def that exists nowhere and a ThingDef used as
     terrain fail B5; a duplicate canon key fails B7's loader
  B9 the live tier can run clause A1: infrastructure/state/live_proofs/PLAYER_START_SITE_1.txt holds exactly one
     `live-proof A1:` line, it runs zeddos_yard_live_proof.py (which exists) with argument A1, the .criteria file
     holds A1, and the live gate (proof_lint.refused_proof) accepts the line; sanity: a `$(...)` spelling of
     the same line and one ending `; ./game UP` are both refused (the gate can see a refusal)
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

import yaml
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
MOD = os.path.join(REPO, "src", "RimUtinni", "StructureInjectionsRUT")
sys.path.insert(0, os.path.join(MOD, "Source", "ZeddosYard"))
sys.path.insert(0, HERE)
import gen_zeddos_yard_plan as gen  # noqa: E402

PLAN = os.path.join(MOD, "Templates", "zeddos_yard.txt")
DEFS = os.path.join(MOD, "Defs", "GenStepDefs_ZeddosYard.xml")
CANON = os.path.join(REPO, "infrastructure", "state", "canon.yml")
LIVE_TXT = os.path.join(REPO, "infrastructure", "state", "live_proofs", "PLAYER_START_SITE_1.txt")
LIVE_CRIT = os.path.join(REPO, "infrastructure", "state", "live_proofs", "PLAYER_START_SITE_1.criteria")
LIVE_SCRIPT = "src/RimUtinni/StructureInjectionsRUT/Source/ZeddosYard/zeddos_yard_live_proof.py"
PAINT = os.path.join(REPO, "infrastructure", "state", "items", "BIOME_PAINT_ONCE_AT_THE_END_1.md")
from game_paths import A_GAME_DIR  # noqa: E402

GAME_DATA = os.environ.get("RIMWORLD_DATA", os.path.join(A_GAME_DIR, "Data"))
# The item's own numbers, FIXED here (never read from the generator, whose constants a bad edit could
# shrink together with the plan): v2 ring hull 92x86 + a 2-cell margin each side = 96x90.
ITEM_HULL_W, ITEM_HULL_H, ITEM_MARGIN = 92, 86, 2
NEED_W, NEED_H = ITEM_HULL_W + 2 * ITEM_MARGIN, ITEM_HULL_H + 2 * ITEM_MARGIN   # 96, 90

fails = []


def bar(name, ok, detail=""):
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        fails.append(name)


def parse(text):
    p = {"foot": None, "clears": [], "things": [], "terrain": []}
    for raw in text.splitlines():
        if not raw or raw.startswith("#"):
            continue
        f = raw.split("\t")
        if f[0] == "FOOTPRINT":
            p["foot"] = tuple(int(v) for v in f[1:5])
        elif f[0] == "CLEAR":
            p["clears"].append((int(f[1]), int(f[2]), int(f[3]), int(f[4]), f[5]))
        elif f[0] == "THING":
            p["things"].append((f[1], int(f[2]), int(f[3]), int(f[4])))
        elif f[0] == "TERRAIN":
            p["terrain"].append((int(f[1]), int(f[2]), f[3]))
    return p


def clearing_violations(p):
    """-> (clearing rect or None, [violations])."""
    fx, fz, fw, fh = p["foot"]
    cx, cz = fx + fw / 2.0, fz + fh / 2.0
    best = None
    for (x, z, w, h, mode) in p["clears"]:
        if mode == "all" and w >= NEED_W and h >= NEED_H and (w, h) != (fw, fh) \
                and abs(x + w / 2.0 - cx) <= 1 and abs(z + h / 2.0 - cz) <= 1:
            best = (x, z, w, h)
    if best is None:
        return None, ["no centred CLEAR all rect >= %dx%d" % (NEED_W, NEED_H)]
    x0, z0, w, h = best
    inside = lambda a, b: x0 <= a < x0 + w and z0 <= b < z0 + h  # noqa: E731
    bad = []
    for d, x, z, rot in p["things"]:
        if d not in gen.SIZES:
            bad.append("unknown size for %s" % d)
            continue
        if any(inside(a, b) for a, b in gen.occupied(d, x, z, rot)):
            bad.append("%s@%d,%d" % (d, x, z))
    bad += ["terrain %s@%d,%d" % (d, x, z) for x, z, d in p["terrain"] if inside(x, z)]
    return best, bad


_DLC_DEFS = None
_OUR_THINGS = None


def our_thingdefs():
    """-> set of the non-abstract ThingDef names in this repo's mods (Defs and the defs a patch adds)."""
    global _OUR_THINGS
    if _OUR_THINGS is None:
        _OUR_THINGS = set()
        for tier in ("RimMandrake", "RimStarWars", "RimUtinni"):
            for f in Path(REPO, "src", tier).glob("*/[DP]*/**/*.xml"):
                if f.relative_to(Path(REPO, "src", tier)).parts[1] not in ("Defs", "Patches"):
                    continue
                try:
                    root = ET.parse(f).getroot()
                except (ET.ParseError, OSError):
                    continue
                for el in root.iter("ThingDef"):
                    if str(el.get("Abstract", "")).lower() != "true" and el.findtext("defName"):
                        _OUR_THINGS.add(el.findtext("defName").strip())
    return _OUR_THINGS


def dlc_defnames():
    """-> {"ThingDef": set, "TerrainDef": set} of every NON-abstract def under the game's Data/*/Defs
    (base game + the five DLC), parsed as XML (comments are not defs; a ThingDef name is not a
    TerrainDef). None if the folder is unreadable."""
    global _DLC_DEFS
    if _DLC_DEFS is not None:
        return _DLC_DEFS
    if not os.path.isdir(GAME_DATA):
        return None
    names = {"ThingDef": set(), "TerrainDef": set()}
    for top in os.listdir(GAME_DATA):
        for dp, _, fs in os.walk(os.path.join(GAME_DATA, top, "Defs")):
            for f in fs:
                if not f.endswith(".xml"):
                    continue
                try:
                    root = ET.parse(os.path.join(dp, f)).getroot()
                except (ET.ParseError, OSError):
                    continue
                for el in root:
                    if el.tag in names and str(el.get("Abstract", "")).lower() != "true":
                        dn = (el.findtext("defName") or "").strip()
                        if dn:
                            names[el.tag].add(dn)
    _DLC_DEFS = names
    return names


def missing_defs(p):
    """-> sorted names the plan uses under the wrong type or not at all; None when the instrument is blind."""
    names = dlc_defnames()
    if names is None or "Steel" not in names["ThingDef"] or "AncientMegastructure" not in names["TerrainDef"]:
        return None
    miss = ["THING " + d for d in {t[0] for t in p["things"]} - names["ThingDef"] - our_thingdefs()]
    miss += ["TERRAIN " + d for d in {t[2] for t in p["terrain"]} if d not in names["TerrainDef"]]
    return sorted(miss)


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that refuses a duplicate mapping key (plain safe_load silently keeps the last one)."""


def _no_dup_mapping(loader, node, deep=False):
    seen = set()
    for k, _ in node.value:
        key = loader.construct_object(k, deep=deep)
        if key in seen:
            raise yaml.constructor.ConstructorError(None, None, "duplicate key %r" % (key,), k.start_mark)
        seen.add(key)
    return loader.construct_mapping(node, deep)


_UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _no_dup_mapping)


def load_planet(path):
    """-> (planet dict or None, error or None)."""
    try:
        doc = yaml.load(open(path, encoding="utf-8"), Loader=_UniqueKeyLoader) or {}
    except yaml.YAMLError as e:
        return None, str(e).splitlines()[0] if str(e) else repr(e)
    return doc.get("planet") or {}, None


def b10_run(added):
    """-> (exit code, printed lines) of zeddos_yard_live_proof.main(['x', 'A1']) against a fake bridge on a 250 map: the
    map holds one plan-def building (id OLD) in the clearing before the GenStep; with added, the GenStep puts another
    (id NEW) there. The yard's growth and the megastructure cell read as a real yard."""
    import contextlib
    import importlib.util
    import io
    spec = importlib.util.spec_from_file_location("zy_live_b10", os.path.join(REPO, LIVE_SCRIPT))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    st = {"ran": False}

    class Fake:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def call(self, method, params=None):
            params = params or {}
            if method == "jawa/map_info":
                return {"mapId": 7, "sizeX": 250, "sizeZ": 250}
            if method == "jawa/run_genstep":
                st["ran"] = True
                return {"success": True}
            if method == "jawa/get_terrain_batch":
                return {"success": True, "cellsRead": 1, "distinctTerrains": [m.gen.MEGA_TERRAIN]}
            if method == "jawa/list_things":
                if params.get("rect"):
                    rows = [{"id": "OLD"}] + ([{"id": "NEW"}] if st["ran"] and added else [])
                    return {"success": True, "things": rows, "isCompleteList": True, "countMatched": len(rows)}
                n = (100 if "AncientFortifiedWall" not in params["defName"] else 20) if st["ran"] else 0
                return {"success": True, "countMatched": n}
            raise AssertionError(method)
    m.rb.resolve_endpoint = lambda: ("h", 1, "t")
    m.rb.RimBridge = Fake
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            rc = m.main(["x", "A1"])
    except SystemExit as e:         # the old proof raised on a reply it could not read
        rc = 2
        out.write(str(e))
    return rc, out.getvalue().strip()


def main():
    text = open(PLAN, encoding="utf-8").read()
    bar("B1 plan == generator output", text == gen.render())

    import lint_structureinjections_defs as lint
    errs = [e for e in lint.template_findings(MOD) if "zeddos_yard" in e]
    bar("B2 template lint", not errs, "; ".join(errs[:3]))

    p = parse(text)
    rect, bad = clearing_violations(p)
    bar("B3 landing clearing", rect is not None and not bad,
        "rect=%s need>=%dx%d violations=%s" % (rect, NEED_W, NEED_H, bad[:5]))

    ships = [t for t in p["things"] if t[0] in gen.SHIP_DEFS]
    kinds = {t[0] for t in ships}
    mega = sum(1 for t in p["terrain"] if t[2] == gen.MEGA_TERRAIN)
    walls = sum(1 for t in p["things"] if t[0] == gen.MEGA_WALL)
    bar("B4 both skylines", len(ships) >= 60 and len(kinds) >= 6 and mega >= 400 and walls >= 10,
        "ship wrecks=%d kinds=%d megastructure cells=%d wall stubs=%d" % (len(ships), len(kinds), mega, walls))

    has_game_data = os.path.isdir(GAME_DATA)
    if has_game_data:
        miss = missing_defs(p)
        bar("B5 defs are base game / DLC / ours", miss == [],
            "UNMEASURED (game Data unreadable)" if miss is None else "missing=%s" % miss)
    else:
        print("UNMEASURED, not a pass or a fail — B5 defs are base game / DLC / ours (game Data dir absent: %s)" % GAME_DATA)

    root = ET.parse(DEFS).getroot()
    gs = [g for g in root.findall("GenStepDef") if g.findtext("defName") == "RUT_GenStep_ZeddosYard"]
    tm = [m for m in root.findall("TileMutatorDef") if m.findtext("defName") == "RUT_ZeddosYard"]
    ok6 = (len(gs) == 1 and gs[0].findtext("genStep/planFile") == "Templates/zeddos_yard.txt"
           and int(gs[0].findtext("order") or 9999) < 600
           and len(tm) == 1 and [li.text for li in tm[0].findall("extraGenSteps/li")] == ["RUT_GenStep_ZeddosYard"])
    bar("B6 GenStepDef + TileMutatorDef", ok6)

    planet, yerr = load_planet(CANON)
    planet = planet or {}
    src = str(planet.get("start_tile_mutator_src") or "")
    bar("B7 canon pins the start", yerr is None and planet.get("start_tile") == 17007
        and planet.get("start_tile_mutator") == "RUT_ZeddosYard" and "BIOME_PAINT_ONCE_AT_THE_END_1" in src,
        "yaml error=%r start_tile=%r start_tile_mutator=%r src_names_paint_list=%s"
        % (yerr, planet.get("start_tile"), planet.get("start_tile_mutator"), "BIOME_PAINT_ONCE_AT_THE_END_1" in src))
    if os.path.exists(PAINT):  # a seat clone carries the item prose; a clean export does not
        paint = open(PAINT, encoding="utf-8").read()
        bar("B7b paint-list item names the mutator", "RUT_ZeddosYard" in paint and "start_tile_mutator" in paint)
    else:
        print("INFO B7b paint-list item not in this tree (items/ absent); canon.yml is the record")

    # B8 planted defects: the instruments must be able to see a failure.
    planted = dict(p, things=p["things"] + [("ShipChunk", gen.W // 2, gen.H // 2, 0)])
    _, bad8 = clearing_violations(planted)
    # a plan whose centred clearing is one cell short of 96x90 must fail B3 (the fixed floor, not gen's)
    short = dict(p, clears=[c for c in p["clears"] if c[4] != "all" or (c[2], c[3]) == tuple(p["foot"][2:4])]
                 + [((gen.W - 95) // 2, (gen.H - 90) // 2, 95, 90, "all")])
    short_rect, _ = clearing_violations(short)
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".yml", delete=False) as tf:
        tf.write("planet:\n  start_tile: 1\n  start_tile: 17007\n  start_tile_mutator: RUT_ZeddosYard\n")
        tf_path = tf.name
    try:
        _, dup_err = load_planet(tf_path)
    finally:
        os.unlink(tf_path)
    if has_game_data:
        planted2 = dict(p, things=p["things"] + [("RSW_NoSuchWreck", 3, 3, 0)])
        miss8 = missing_defs(planted2)
        planted3 = dict(p, terrain=p["terrain"] + [(3, 3, "Steel")])        # a ThingDef named as terrain
        miss8b = missing_defs(planted3)
        bar("B8 planted defects caught", bool(bad8) and short_rect is None and miss8 is not None and "THING RSW_NoSuchWreck" in miss8
            and miss8b is not None and "TERRAIN Steel" in miss8b and dup_err is not None,
            "clearing=%s short95x90=%s defs=%s terrain-type=%s dup-key=%r" % (bad8[:1], short_rect, miss8, miss8b, dup_err))
    else:
        bar("B8 planted defects caught (offline)", bool(bad8) and short_rect is None and dup_err is not None,
            "clearing=%s short95x90=%s dup-key=%r (defs/terrain-type UNMEASURED: game Data absent)"
            % (bad8[:1], short_rect, dup_err))

    # B9 the live line is one the live tier will run (a gate refusal sent this item back twice, gen 6 and 7)
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
    import json
    import proof_lint as rl
    lr = rl.live_rules(json.load(open(str(FIXTURE_ROOT / "rimflow/run_rules.json"))))
    a1 = [ln.split(":", 1)[1].strip() for ln in open(LIVE_TXT).read().splitlines() if ln.startswith("live-proof A1:")]
    crit = open(LIVE_CRIT).read() if os.path.exists(LIVE_CRIT) else ""
    line = a1[0] if len(a1) == 1 else ""
    words = line.split()
    why = rl.refused_proof(lr, "The formal player start site", crit, line) if line else "no single A1 line"
    bad_dollar = rl.refused_proof(lr, "t", crit, line.replace(LIVE_SCRIPT, '"$(wslpath -w %s)x"' % LIVE_SCRIPT, 1))
    bad_apply = rl.refused_proof(lr, "t", crit, line + "; ./game UP")
    bar("B9 live gate accepts A1", len(a1) == 1 and LIVE_SCRIPT in words and words[words.index(LIVE_SCRIPT) + 1:][:1] == ["A1"]
        and os.path.isfile(os.path.join(REPO, LIVE_SCRIPT)) and re.search(r"(?m)^A1\b", crit) is not None
        and why is None and bad_dollar is not None and bad_apply is not None,
        "lines=%d why=%r crit_A1=%s sanity_dollar=%r sanity_apply=%r" % (len(a1), why, "A1" in crit, bad_dollar, bad_apply))

    # B10 the A1 proof judges the clearing on what the GenStep ADDS (fake bridge, no game): a building the map held before
    # stays and PASSes; one the GenStep adds FAILs. J20261126T192339Z-57e668 failed on 1 pre-existing quicktest thing.
    held, added = b10_run(added=False), b10_run(added=True)
    bar("B10 A1 clearing counts only new things", held[0] == 0 and "need 0; 1 the map held before stayed" in held[1]
        and added[0] == 1 and "new inside clearing (75, 78, 100, 94) = 1" in added[1],
        "held=%r added=%r" % (held, added))

    if fails:
        print("RESULT: RED " + ", ".join(fails))
    elif not has_game_data:
        print("RESULT: UNMEASURED, not a pass or a fail (game Data dir absent)")
    else:
        print("RESULT: GREEN")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
