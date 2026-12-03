#!/usr/bin/env python3
"""Offline selftest for the FlowWorks core/extension split (densification 2026-10-05). No game, no bridge.

Proves: (1) validation.CORE_LIVE_IDS is exactly a clean v2 --mock run's row ids, in order; (2) every ROW_SHOWS /
ROW_TOGGLES key is a real core row and every bar it names is in the walk's checklist; (3) the union of core + extension
claims covers every must-show and cannot-show bar and every Mod Settings toggle, and EXTENSION_ONLY_BARS is exactly
the bars no core row claims; (4) the seven deleted toggle chains are gone and their toggles are still claimed by a
core row; (5) no extension component id collides with a core row id; (6) the coverage join can FAIL (a planted
unclaimed bar comes back uncovered, a stripped toggle comes back uncovered) -- a check that cannot fail proves nothing;
(7) every walk `## must be true` line carries a coverage arrow and `## extended` holds only `- E<n>. ... -> ...` lines
(debug_process.md section 3 and 6b; FLOWWORKS_CHECKOUT_SCOPE_1), each with a planted-line sanity probe.
"""
# selftest temp containment (BENCH, FLOWWORKS_SELFTESTS_FIX_TMPDIR_LEAKS): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_extensions_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import json
import re
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(MOD)))
UTILS = os.path.join(ROOT, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS, os.path.join(UTILS, "modcheck")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from modcheck import northstar, floor  # noqa: E402

DELETED = {"toggle_depth_engine": "depthEngineEnabled", "toggle_dig_to_depth": "digToDepthEnabled",
           "toggle_edge_sinks": "edgeSinksEnabled", "toggle_source_budget": "sourceBudgetEnabled",
           "toggle_sticky_limitless": "stickyLimitlessEnabled", "toggle_rain_fills": "rainFillsExcavationsEnabled",
           "toggle_superdeep_own_faction": "superdeepCapturesOwnFaction"}


def main():
    probs = []
    import importlib.util
    spec = importlib.util.spec_from_file_location("fw_validation_selftest", os.path.join(MOD, "validation.py"))
    vm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vm)
    V = vm.suite
    import validation_v2 as V2
    import extensions as EXT
    # SPIKE_DESCENT_FIX_STABS_NOT_COUNTED: run6's big pirate dies on hit 2 with 3 stab wounds; that is a stabbed descent
    for line, want in (("HITS 3 | INJURIES Stab 3 | bodySize 1", True), ("HITS 2 | INJURIES Stab 3 | bodySize 1.4", True),
                       ("HITS 3 | INJURIES Stab 0 | bodySize 1", False), ("HITS 0 | INJURIES Stab 0 | bodySize 1", False),
                       ("REFUSED: no pawn at (1, 0, 1)", False), ("HITS 4 | INJURIES Stab 4 | bodySize 1", False),
                       # run7: an armored pirate's three hits land as Crush/Crack, not Stab: still wounded
                       ("HITS 3 | INJURIES Stab 0 | WOUNDS Crush 2,Crack 1 | DEFLECTED 0 | bodySize 0.8", True),
                       ("HITS 3 | INJURIES Stab 1 | WOUNDS Stab 1,Bruise 1 | DEFLECTED 1 | bodySize 0.8", True),
                       ("HITS 3 | INJURIES Stab 0 | WOUNDS none | DEFLECTED 0 | bodySize 1", False),
                       ("HITS 3 | INJURIES Stab 0 | WOUNDS none | DEFLECTED 3 | bodySize 1", False)):
        if EXT.spike_descent_stabbed(line) is not want:
            probs.append("spike_descent_stabbed(%r) != %s" % (line, want))
    for line, want in (("HITS 3 | INJURIES Stab 0 | WOUNDS none | DEFLECTED 3 | bodySize 1", True),
                       ("HITS 3 | INJURIES Stab 0 | WOUNDS none | DEFLECTED 2 | bodySize 1", False),
                       ("HITS 3 | INJURIES Stab 0 | bodySize 0.8", False)):
        if EXT.spike_descent_all_armored(line) is not want:
            probs.append("spike_descent_all_armored(%r) != %s" % (line, want))

    class A(object):
        mock, fresh_map, reset_settings, progress, max_job_ticks, fault = True, False, False, None, 6000, []
    import io
    import contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        res = V2.run_live(A)
    ids = [r["id"] for r in res["rows"]]
    if ids != vm.CORE_LIVE_IDS:
        probs.append("CORE_LIVE_IDS != mock row ids: missing %s extra %s" % (
            [i for i in ids if i not in vm.CORE_LIVE_IDS][:5], [i for i in vm.CORE_LIVE_IDS if i not in ids][:5]))
    if not res["green"]:
        probs.append("clean mock run not green")

    ns = northstar.parse(os.path.join(ROOT, "design", "validation_walks", "RimMandrake", "FlowWorks.md"))
    bars = set(ns["must_show"]) | set(ns["cannot_show"])
    for rid, b in vm.ROW_SHOWS.items():
        if rid not in vm.CORE_LIVE_IDS:
            probs.append("ROW_SHOWS key %s is not a core row" % rid)
        probs += ["ROW_SHOWS %s names %s, not a checklist bar" % (rid, x) for x in b if x not in bars]
    for rid, tg in vm.ROW_TOGGLES.items():
        if rid not in vm.CORE_LIVE_IDS:
            probs.append("ROW_TOGGLES key %s is not a core row" % rid)
        if tg not in V.toggles:
            probs.append("ROW_TOGGLES %s names %s, not a suite toggle" % (rid, tg))

    comps = V.components_declared()
    # bars a Stage-3 scene shows (validation.SCENE_BARS): claimed only when the scene's test-table row and code hold
    walk_text = open(os.path.join(ROOT, "design", "validation_walks", "RimMandrake", "FlowWorks.md"), encoding="utf-8").read()
    table = json.load(open(os.path.join(ROOT, "design", "concepts", "FlowWorks", "version", "test_table.json"), encoding="utf-8"))
    scenes_src = open(os.path.join(HERE, "concept_scenes.py"), encoding="utf-8").read()
    sprobs, scene_held = scene_bar_probs(vm.SCENE_BARS, bars, table, scenes_src, walk_text)
    probs += sprobs
    claimed = {s for c in comps for s in c["shows"]}
    probs += ["SCENE_BARS %s: a component claims it, so it is no scene-only bar" % b for b in sorted(set(vm.SCENE_BARS) & claimed)]
    unc = [b for b in floor.uncovered_shows(ns["must_show"], comps) if b not in scene_held]
    orph = floor.orphan_shows(ns["must_show"] + ns["cannot_show"], comps)
    claimed |= scene_held
    if unc or orph or bars - claimed:
        probs.append("coverage: uncovered %s orphans %s unclaimed %s" % (unc, orph, sorted(bars - claimed)))
    tog_unc = floor.uncovered(V.toggles, comps)
    owed = vm.RIVER_TOGGLES_OWED + vm.HOSE_TOGGLES_OWED + vm.EXTENSION_TOGGLES_OWED
    if sorted(tog_unc) != sorted(owed):
        probs.append("toggles uncovered %s != the named owed lists RIVER_ + HOSE_ + EXTENSION_TOGGLES_OWED %s" % (tog_unc, owed))
    # hose port G6.1: the harness covers exactly the switches the C# settings sections expose (typed registry)
    import settings_registry as REG
    reg = set(REG.toggles())
    if reg != set(V.toggles) | set(vm.TOGGLES_NOT_ON_FLOOR) or set(V.toggles) & set(vm.TOGGLES_NOT_ON_FLOOR):
        probs.append("toggle floor vs registry: registry only %s, harness only %s, on both lists %s" % (
            sorted(reg - set(V.toggles) - set(vm.TOGGLES_NOT_ON_FLOOR)), sorted((set(V.toggles) | set(vm.TOGGLES_NOT_ON_FLOOR)) - reg),
            sorted(set(V.toggles) & set(vm.TOGGLES_NOT_ON_FLOOR))))
    core_bars = {b for v in list(vm.ROW_SHOWS.values()) + list(vm.HOSE_ROW_SHOWS.values()) for b in v}
    core_bars |= set(vm.DRIVER_BAR_ROWS)     # bars resting on rows an existing live driver measures (K3)
    # the hose rows (moved from Gimme Some Slack at the hose port): every bar they name is a checklist bar
    probs += ["HOSE_ROW_SHOWS %s names %s, not a checklist bar" % (rid, x) for rid, b in vm.HOSE_ROW_SHOWS.items() for x in b if x not in bars]
    if sorted(bars - core_bars - set(vm.SCENE_BARS)) != sorted(vm.EXTENSION_ONLY_BARS):
        probs.append("EXTENSION_ONLY_BARS drifted: actual %s" % sorted(bars - core_bars - set(vm.SCENE_BARS)))

    ext_names = {n for n, _ in EXT.suite.chains}
    probs += ["deleted chain %s is back" % n for n in DELETED if n in ext_names]
    probs += ["deleted chain %s's toggle %s has no core row" % (n, t) for n, t in DELETED.items()
              if t not in vm.ROW_TOGGLES.values()]
    from modcheck.suite import _DeclarationProbe
    ext_ids = set()
    for _, fn in EXT.suite.chains:
        p = _DeclarationProbe()
        fn(p)
        ext_ids |= {c.name for c in p.components}
    clash = ext_ids & (set(vm.CORE_LIVE_IDS) | set(vm.OFFLINE_IDS) | set(vm.HOSE_ROW_SHOWS) | set(vm.HOFF.OFFLINE_IDS))
    if clash:
        probs.append("extension component ids collide with core rows: %s" % sorted(clash))

    # sanity probes: the join must be able to fail
    # read against the real uncovered list `unc`: a bar already uncovered must not make this probe say the join is blind
    planted = [b for b in floor.uncovered_shows(list(ns["must_show"]) + ["zz_planted_bar"], comps) if b not in scene_held]
    if "zz_planted_bar" not in planted or set(planted) - set(unc) != {"zz_planted_bar"}:
        probs.append("sanity: a planted unclaimed bar did not come back uncovered (%s)" % sorted(set(planted) - set(unc)))
    for label, plant in (("a scene row the test table lacks", {"drained_hole_is_a_prison": ("sc_zz_no_such", "drained_hole_is_a_prison")}),
                         ("a bar whose deciders lack the row", {"toss_flame_from_rim": ("sc_hole_prison", "toss_flame_from_rim")}),
                         ("a provenance row that names another bar", {"geyser_pit_is_a_hot_tub": ("sc_geyser_tub", "inv_liquid_coating")}),
                         ("a bar that is not on the checklist", {"zz_planted_bar": ("sc_coating_wash", "inv_liquid_coating")})):
        if scene_bar_probs(plant, bars, table, scenes_src, walk_text)[1]:
            probs.append("sanity: SCENE_BARS took %s" % label)
    gone = scenes_src.replace("scene_coating_wash = ", "scene_coating_wash_zz = ")
    if scene_bar_probs(vm.SCENE_BARS, bars, table, gone, walk_text)[1] >= {"liquid_coating_washes_off"}:
        probs.append("sanity: SCENE_BARS took a scene whose entry is gone from concept_scenes.py")
    stripped = [dict(c, toggle=None) if c["toggle"] == "viscosityEnabled" else c for c in comps]
    if "viscosityEnabled" not in floor.uncovered(V.toggles, stripped):
        probs.append("sanity: stripping viscosityEnabled claims did not uncover it")

    # (7) walk coverage arrows and the extended section (FLOWWORKS_CHECKOUT_SCOPE_1)
    probs += walk_shape_probs(walk_text)
    if not walk_shape_probs(walk_text.replace("## must be true\n", "## must be true\n- zz planted line\n", 1)):
        probs.append("sanity: a planted arrowless must-be-true line was not caught")
    if not walk_shape_probs(walk_text.replace("## extended\n", "## extended\n- zz planted line\n", 1)):
        probs.append("sanity: a planted malformed extended line was not caught")

    # P12 (hose port step 0): _report_rows never certifies a SKIP (or unknown) row; PASS stays PASS, FAIL stays FAIL
    probs += _report_rows_adapter_probs(vm)
    # (7b) bottles are stuffed (FLOWWORKS_CONTAINER_MATERIALS_1): a bottle spawn_batch without stuff= logs "madeFromStuff but stuff=null"
    import re as _re
    _src = open(EXT if isinstance(EXT, str) else getattr(EXT, "__file__"), encoding="utf-8").read()
    _bad = [m.group(0)[:60] for m in _re.finditer(r'spawn_batch", ops="[^\n]*RM_Bottle_[A-Za-z]+:[^\n]*', _src) if "stuff=" not in m.group(0)]
    probs += ["bottle spawn_batch without stuff=: %s" % x for x in _bad]
    # (8) code review 2026-10-11: checks that could PASS without a reading now FAIL or record UNMEASURED
    probs += _vacuous_check_probs(EXT)
    probs += _proofs_1112_probes(EXT)

    # the offline tier's declared ids are the ids it really emits (a stale list declared 3 phantom components)
    with contextlib.redirect_stdout(io.StringIO()):
        off = [r["id"] for r in vm.offline_rows()]
    if off != vm.OFFLINE_IDS:
        probs.append("OFFLINE_IDS != offline_rows() ids: missing %s extra %s" % (
            [i for i in off if i not in vm.OFFLINE_IDS], [i for i in vm.OFFLINE_IDS if i not in off]))
    probs += _core_rows_from_probs(vm)
    probs += _driver_bar_probs(vm)
    probs += _hose_rows_from_probs(vm)
    probs += _natural_slime_rate_probs(EXT)

    print("selftest_extensions: %s -- %d core rows, %d extension chains / %d components, %d bars (%d core, %d "
          "extension-only), %d toggles" % ("PASS" if not probs else "FAIL", len(ids), len(ext_names), len(ext_ids),
                                           len(bars), len(bars & core_bars), len(vm.EXTENSION_ONLY_BARS),
                                           len(V.toggles)))
    for p in probs:
        print("  - " + p)
    return 0 if not probs else 1


def _natural_slime_rate_probs(EXT):
    """NATURAL_SLIME_DIAGNOSE_NEVER_SLIPS. The c4 live run (2026-10-24) walked a colonist 81,164 -> 88,164 over painted
    RM_SlimeGreenShallow and counted 0 slips while the canal wader slipped. MOD presumed; RULED OUT here, offline:
    natural ground and the canal wader roll the SAME chance per second of walking, and a pawn that really walked the
    strip would almost surely have slipped, so the 0 was the probe (an undrafted one-order _march, which the pather
    sends round the slow strip on the dry bank; the census then rolled on an arrival). The probe now wades the strip
    drafted, one cell per order (89a9a69600; chain PASS in job J20261026T062947Z-4039ea)."""
    out = []
    src = os.path.join(MOD, "Source")
    try:
        math_cs = open(os.path.join(src, "RM_SlimeMath.cs"), encoding="utf-8").read()
        slip_cs = open(os.path.join(src, "RM_SlimeSlip.cs"), encoding="utf-8").read()
        green = open(os.path.join(MOD, "Defs", "LiquidTypes", "TerrainDefs", "RM_SlimeGreen.xml"), encoding="utf-8").read()
        ext = open(EXT if isinstance(EXT, str) else getattr(EXT, "__file__"), encoding="utf-8").read()
        ground_patch = open(os.path.join(MOD, "Patches", "Canals", "RM_SlipperySlimeGround.xml"), encoding="utf-8").read()
        fluids = open(os.path.join(MOD, "Defs", "Canals", "FluidDefs", "FlowWorks_Fluids.xml"), encoding="utf-8").read()
    except OSError as e:
        return ["natural slime rate: a source is unreadable (%s)" % e]
    base = re.search(r"BaseSlipChance\s*=\s*([0-9.]+)f", math_cs)
    cap = re.search(r"MaxSlipChance\s*=\s*([0-9.]+)f", math_cs)
    interval = re.search(r"IntervalTicks\s*=\s*(\d+);", math_cs)
    cost = re.search(r"<defName>RM_SlimeGreenShallow</defName>.*?<pathCost>(\d+)</pathCost>", green, re.S)
    if not (base and cap and interval and cost):
        return ["natural slime rate: BaseSlipChance/MaxSlipChance/IntervalTicks/RM_SlimeGreenShallow pathCost not found"]
    base, cap, interval, cost = float(base.group(1)), float(cap.group(1)), int(interval.group(1)), int(cost.group(1))

    def chance(slip, fill, depth):      # port of RM_SlimeMath.SlipChance, not climbing, multiplier 1
        frac = 0.0 if fill <= 0 or depth <= 0 else (1.0 if fill >= depth else fill / depth)
        return min(cap, base * slip * (0.5 + 0.5 * frac))
    # the natural call shape in RM_SlimeSlip.Tick: one notch of water (U dL), depth 1, not climbing (SlipChance takes dL
    # since RIMMANDRAKE_DELETE_FILL_N_ONE_WATER_NUMBER_SEVEN_FIXES; chance() below works in notches, so that is fill 1)
    if not re.search(r"SlipChance\(ground\.slipperiness,\s*RM_LevelSolve\.U,\s*1,\s*false,\s*false,", slip_cs):
        out.append("RM_SlimeSlip no longer rolls natural ground as SlipChance(s, U, 1, false, ...): re-derive this check")
    # the canal wader fixture: dug D2, filled 2 (brim)
    canal = re.search(r"def _slime_canal\(.*?_dig_run\(t, cells, (\d+)\).*?_fill_fluid\(t, x, z, (\d+),\s*\"(\w+)\"", ext, re.S)
    if not canal:
        return out + ["natural slime rate: _slime_canal's dig depth / fill / fluid not found in extensions.py"]
    d, f, wader_fluid = int(canal.group(1)), int(canal.group(2)), canal.group(3)
    # the REAL slipperiness of each side, read from the defs (never assumed): the natural ground's RM_SlipperyTerrain
    # patch extension, and the wader fluid's FluidDef field
    g = re.search(r'TerrainDef\[defName="RM_SlimeGreenShallow"\]</xpath>\s*<value>\s*<li Class="RimMandrake\.FlowWorks\.'
                  r'RM_SlipperyTerrain">(.*?)</li>', ground_patch, re.S)
    fl = re.search(r"<defName>%s</defName>(.*?)</[\w.]*FluidDef>" % re.escape(wader_fluid), fluids, re.S)
    if not g or not fl:
        return out + ["natural slime rate: RM_SlimeGreenShallow's RM_SlipperyTerrain patch or %s's FluidDef not found"
                      % wader_fluid]
    gs = re.search(r"<slipperiness>([0-9.]+)</slipperiness>", g.group(1))
    fs = re.search(r"<slipperiness>([0-9.]+)</slipperiness>", fl.group(1))
    # an absent field takes the C# default (RM_SlipperyTerrain.slipperiness = 1f; FluidDef reads 0 = not slippery)
    ground_slip = float(gs.group(1)) if gs else 1.0
    fluid_slip = float(fs.group(1)) if fs else 0.0
    nat, wad = chance(ground_slip, 1, 1), chance(fluid_slip, f, d)
    if abs(nat - wad) > 1e-9:
        out.append("natural slime rolls %.3f/s but the canal wader %.3f/s: not the same slip rate" % (nat, wad))
    # 7 cardinal steps along the strip by a 13-tick pawn (cell cost 13 + pathCost), one roll per IntervalTicks walking
    direct = 7 * (13 + cost)
    p0 = (1 - nat) ** (direct / float(interval))
    if p0 > 1e-3:
        out.append("a real walk of the 8-cell strip could plausibly give 0 slips (P=%.4f): a 0 would not convict the probe" % p0)
    # the detour an undrafted pather takes: diagonal off, 5 cells along the dry bank, diagonal back onto the end cell
    detour = 18 + 5 * 13 + (18 + cost)
    if detour >= direct:
        out.append("the dry-bank detour (%d ticks) is not cheaper than the strip (%d): the c4 diagnosis no longer holds" % (detour, direct))
    nat_row = re.search(r'component\("natural_slime_slips".*?(?=\n    with t\.component|\n    t\.bridge_call\("jawa/destroy_batch")', ext, re.S)
    if not nat_row or "_wade(t, pn, strip" not in nat_row.group(0) or "_march(" in nat_row.group(0):
        out.append("natural_slime_slips must wade the strip cell by cell (_wade), never a one-order _march round it")
    return out


def _section(text, head):
    if ("\n## %s\n" % head) not in text:
        return None
    return text.split("\n## %s\n" % head, 1)[1].split("\n## ", 1)[0]


def scene_bar_probs(scene_bars, bars, table, scenes_src, walk_text):
    """-> (problems, the bars of `scene_bars` that hold). An entry holds when its bar is a checklist bar, its scene row is a
    test-table test of concept_scenes.py whose entry is defined there, the named test-table bar's `decides` holds the row,
    and, where that bar is not the north-star bar itself, the walk's provenance row of the bar names it."""
    probs, held = [], set()
    tests, tbars = table.get("tests") or {}, {b.get("id"): b for b in table.get("bars") or []}
    for bar, (row, tbar) in sorted(scene_bars.items()):
        why = []
        if bar not in bars:
            why.append("not a checklist bar")
        t = tests.get(row)
        if not t:
            why.append("scene row %s is not a test-table test" % row)
        else:
            if not str(t.get("file", "")).endswith("northstar/concept_scenes.py"):
                why.append("scene row %s runs %s, not concept_scenes.py" % (row, t.get("file")))
            e = str(t.get("entry") or "")
            if not e or not re.search(r"^(def %s\(|%s = )" % (re.escape(e), re.escape(e)), scenes_src, re.M):
                why.append("scene row %s's entry %r is not defined in concept_scenes.py" % (row, e))
        if row not in ((tbars.get(tbar) or {}).get("decides") or []):
            why.append("test-table bar %s does not list %s among its deciders" % (tbar, row))
        if tbar != bar and not re.search(r"^\| `%s` \|.*`%s`" % (re.escape(bar), re.escape(tbar)), walk_text, re.M):
            why.append("the walk's provenance row of %s does not name %s" % (bar, tbar))
        if why:
            probs.append("SCENE_BARS %s: %s" % (bar, "; ".join(why)))
        else:
            held.add(bar)
    return probs, held


def walk_shape_probs(text):
    """Every `- ` line under `## must be true` carries a coverage arrow; `## extended` exists and its `- ` lines are
    `- E<n>. <what> -> <flag or UNBUILT>; ...` (debug_process.md 6b)."""
    out = []
    mbt = _section(text, "must be true")
    if mbt is None:
        return ["walk has no ## must be true section"]
    out += ["walk line has no coverage arrow: %s" % ln[:70] for ln in mbt.splitlines()
            if ln.startswith("- ") and "\u2192" not in ln]
    ext = _section(text, "extended")
    if ext is None:
        return out + ["walk has no ## extended section"]
    out += ["extended line is not '- E<n>. ... -> ...': %s" % ln[:70] for ln in ext.splitlines()
            if ln.startswith("- ") and not re.match(r"- E\d+\. .+ -> \S", ln)]
    return out


def _report_rows_adapter_probs(vm):
    import contextlib

    class _C(object):
        def __init__(self, name):
            self.name, self.verdict, self.detail, self.evidence = name, "PASS", "", []

    class _T(object):
        def __init__(self):
            self.components, self.upstream_failed = [], False

        def _guard(self):
            return True

        @contextlib.contextmanager
        def component(self, rid, toggle=None, shows=None):
            c = _C(rid)
            self.components.append(c)
            try:
                yield c
            except vm.ExpectationFailed as e:
                c.verdict, c.detail = "FAIL", str(e)

    t = _T()
    rows = [{"id": "r_pass", "status": "PASS", "detail": "x"}, {"id": "r_skip", "status": "SKIP", "detail": "skipped"},
            {"id": "r_fail", "status": "FAIL", "cls": "MOD", "detail": "bad"},
            {"id": "r_unb", "status": "UNBUILT", "detail": "n"}, {"id": "r_odd", "status": "WEIRD", "detail": "n"}]
    vm._report_rows(t, rows)
    got = {c.name: c.verdict for c in t.components}
    want = {"r_pass": "PASS", "r_skip": "UNMEASURED", "r_fail": "FAIL", "r_unb": "UNMEASURED", "r_odd": "UNMEASURED"}
    return [] if got == want else ["_report_rows adapter: got %s want %s (a SKIP must never certify)" % (got, want)]


def _driver_bar_probs(vm):
    """K3: DRIVER_BAR_ROWS names real rows in real drivers, and the reader can go red: PASS only when every named row is PASS at
    the current hash; a missing row or a SKIP row is UNMEASURED; a FAIL row is FAIL (sanity probes, driver reads patched)."""
    import contextlib
    import re
    probs = []
    for bar, (ids, drv, _what) in vm.DRIVER_BAR_ROWS.items():
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), drv)
        src = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
        if not src:
            probs.append("DRIVER_BAR_ROWS %s: driver %s not found" % (bar, drv))
        for i in ids:
            if not re.search(r'["\']%s["\']' % re.escape(i), src):
                probs.append("DRIVER_BAR_ROWS %s: row %s is not emitted by %s" % (bar, i, drv))

    class _C(object):
        def __init__(self, name):
            self.name, self.verdict, self.detail, self.evidence = name, "PASS", "", []

    class _T(object):
        def __init__(self):
            self.components, self.upstream_failed = [], False

        def _guard(self):
            return True

        @contextlib.contextmanager
        def component(self, rid, toggle=None, shows=None):
            c = _C(rid)
            self.components.append(c)
            try:
                yield c
            except vm.ExpectationFailed as e:
                c.verdict, c.detail = ("UNMEASURED" if str(e).startswith("UNMEASURED") else "FAIL"), str(e)

    from modcheck import status as st
    bar = "limitless_body_marked"
    ids = vm.DRIVER_BAR_ROWS[bar][0]
    saved = (vm.driver_rows_at, vm.repo_dll_sha256, st.mod_hash)
    try:
        vm.repo_dll_sha256 = lambda: "x"
        st.mod_hash = lambda _d: "h"
        for label, rows, want in (
                ("all pass", {i: ({"status": "PASS", "detail": "d"}, "r.json") for i in ids}, "PASS"),
                ("one missing", {ids[0]: ({"status": "PASS", "detail": "d"}, "r.json")}, "UNMEASURED"),
                ("one skip", dict({i: ({"status": "PASS", "detail": "d"}, "r.json") for i in ids},
                                  **{ids[1]: ({"status": "SKIP", "detail": "d"}, "r.json")}), "UNMEASURED"),
                ("one fail", dict({i: ({"status": "PASS", "detail": "d"}, "r.json") for i in ids},
                                  **{ids[1]: ({"status": "FAIL", "class": "MOD", "detail": "d"}, "r.json")}), "FAIL"),
                ("none", {}, "UNMEASURED")):
            vm.driver_rows_at = lambda *_a, _r=rows, **_k: _r
            t = _T()
            vm._driver_bar_component(t, "probe", bar)
            if [c.verdict for c in t.components] != [want]:
                probs.append("_driver_bar_component(%s): %s, want %s" % (label, [c.verdict for c in t.components], want))
    finally:
        vm.driver_rows_at, vm.repo_dll_sha256, st.mod_hash = saved
    return probs


def _core_rows_from_probs(vm):
    """An aborted v2 result that never reached most rows: every CORE_LIVE_IDS id still comes back, the missing ones
    UNMEASURED (they used to be silently absent), and the ABORT row survives."""
    first = vm.CORE_LIVE_IDS[0]
    d = {"mode": "live", "aborted": "engine gone", "rows": [{"id": first, "status": "PASS", "detail": "x"},
                                                            {"id": "ABORT", "status": "FAIL", "detail": "engine gone"}]}
    rows = vm.core_rows_from(("validation_v2_result_X.json", d))
    by = {r["id"]: r["status"] for r in rows}
    probs = []
    if [r["id"] for r in rows[:len(vm.CORE_LIVE_IDS)]] != vm.CORE_LIVE_IDS:
        probs.append("core_rows_from: rows do not follow CORE_LIVE_IDS")
    if by.get(first) != "PASS" or by.get("ABORT") != "FAIL":
        probs.append("core_rows_from: a row the run did emit was lost")
    if any(by.get(rid) != "UNMEASURED" for rid in vm.CORE_LIVE_IDS[1:]):
        probs.append("core_rows_from: an id an aborted run never reached is not UNMEASURED")
    return probs


def _hose_rows_from_probs(vm):
    """A certifiable proof_hose result whose FAIL sits OUTSIDE HOSE_LIVE_IDS (an MX_H05 matrix scene): the row must reach
    modcheck (hose_live_rows used to read only HOSE_LIVE_IDS, so the FAIL was invisible and the suite read green)."""
    first = vm.HOSE_LIVE_IDS[0]
    d = {"mode": "live", "certifiable": True, "rows": [{"id": first, "status": "PASS", "class": "MOD", "detail": "x"},
                                                       {"id": "MX_H05_probe", "status": "FAIL", "class": "MOD", "detail": "y"}]}
    rows = vm.hose_rows_from(("proof_hose_X.json", d))
    by = {r["id"]: r["status"] for r in rows}
    probs = []
    if [r["id"] for r in rows[:len(vm.HOSE_LIVE_IDS)]] != vm.HOSE_LIVE_IDS:
        probs.append("hose_rows_from: rows do not follow HOSE_LIVE_IDS")
    if by.get("MX_H05_probe") != "FAIL":
        probs.append("hose_rows_from: a FAIL row outside HOSE_LIVE_IDS was dropped")
    if by.get(first) != "PASS" or any(by.get(rid) != "UNMEASURED" for rid in vm.HOSE_LIVE_IDS[1:]):
        probs.append("hose_rows_from: an emitted row was lost or a missing id is not UNMEASURED")
    return probs


_PNG = []


def _tiny_png():
    """One 2x2 PNG in a temp dir, reused: enough for _diptych to compose, nothing written into the repo."""
    if not _PNG:
        import tempfile
        from PIL import Image
        p = os.path.join(tempfile.mkdtemp(prefix="selftest_ext_"), "frame.png")
        Image.new("RGB", (2, 2)).save(p)
        _PNG.append(p)
    return _PNG[0]


def _ext_run(EXT, chain, handler, keep=None, settings=None, anchor=None):
    """Run one extension chain against a scripted fake game: `handler(tool, params)` answers every bridge call.
    `settings` (a dict, optional) records every Mod Settings flip and restore as {field: value} so the handler can answer
    by the live setting. Returns {component name: verdict}."""
    from modcheck import TestContext      # the class modcheck.ExpectationFailed pairs with (top-level `suite`)

    class _Sess(object):
        def call(self, tool, **params):
            if settings is not None and tool == "jawa/mod_settings_field" and params.get("action") == "set":
                v = params.get("value")
                settings[params.get("field")] = {"True": True, "False": False}.get(v, v)
            if tool == "jawa/mod_settings_field" and params.get("action") == "get":
                # This fake cannot read a prior. A bare success would mean "empty string setting" to the suite, which would
                # then write "" back at chain exit. Unreadable leaves the field as set, so a case sees the chain's OWN restore.
                return {"success": False}
            if tool in getattr(handler, "session_too", ()):   # tools the handler also answers on the guard-free session (clean-up)
                return handler(tool, params)
            return {"success": True}

    class _T(TestContext):
        def bridge_call(self, tool, **params):
            if not self._guard():
                return None
            return handler(tool, params)

        def wait_ticks(self, n, _chunk=2000):
            return None

        def set_setting(self, type_name, values, persist=False):
            if settings is not None and self._guard():
                settings.update(values)
            return None

        def screenshot(self, *a, **k):      # never the OS-desktop fallback (it wrote 4K .bmp files into Transient/)
            return _tiny_png()

    t = _T(_Sess())
    if anchor is not None:                      # the runner's anchor (default: TestContext's)
        t.anchor = anchor
    fn = dict(EXT.suite.chains)[chain]
    try:
        fn(t)
    except EXT.ExpectationFailed as e:          # outside any component: the runner records it FAIL
        return {"<setup>": "FAIL: %s" % e}
    if keep is not None:
        keep.extend(t.components)
    return {c.name: c.verdict for c in t.components}


def _things(rows):
    """jawa/list_things' REAL success shape (JawaBenchTerrainTools.cs ListThings): rows carry id/def and TOP-LEVEL x/z."""
    rows = [dict(id="T%d" % i, def_=None, **r) for i, r in enumerate(rows)]
    for r in rows:
        r["def"] = r.pop("def_") or r.get("def") or "RM_LiquidFlame"
    return {"success": True, "things": rows, "scanned": len(rows), "countReturned": len(rows), "countMatched": len(rows),
            "isCompleteList": True, "truncated": 0, "pawnsSkipped": 0, "perDef": {}, "ticksGame": 1}


def _rect_xz(p):
    x, z = str(p.get("rect", "")).split(",")[:2]
    return int(x), int(z)


def _proofs_1112_probes(EXT):
    """FlowWorks dense proofs 2026-11-12 (plan: D:\\ClaudeWork\\rimmandrake\\conductor\\proofs_20261112\\FlowWorks\\plan.md):
    each new row PASSes on the designed game, FAILs on the one defect it names (and that defect fails no sibling row
    that is meant to stay independent), and reads UNMEASURED when its instrument is blind. A non-PASS component ends a
    modcheck chain (upstream_failed), so the rows after a FAIL read UNMEASURED, never PASS or FAIL."""
    out = []
    serial = [7000]     # ids unique across runs: _spawn_pawn_at sweeps every EARLIER chain's ids (module-global _SPAWNED)

    def game(defect=None, blind=None):
        """A scripted game: `settings` is live; `defect` names the one broken rule; `blind` the instrument that is dark."""
        live = {}
        st = {"n": 0, "pos": {}, "descents": 0, "last": "-", "gone": set(), "fires": set(), "seen_get": {}}

        def on(field):
            return live.get(field, EXT.REG.BY_KEY[field]["default"])

        def h(tl, p):
            m = p.get("method")
            if tl == "jawa/static_call" and m == "ProofResetRect":
                return {"result": "RESET x left=0"}
            if tl in ("jawa/flowworks_excavation_drive", "jawa/flowworks_excavation_report"):
                return {"success": True, "depth": 4, "waterDl": 0}
            if tl == "jawa/spawn_pawn":
                st["n"] += 1
                serial[0] += 1
                pid = "Human%d" % serial[0]
                st.setdefault("order", []).append(pid)
                st["pos"][pid] = (int(p.get("x")), int(p.get("z")))
                return {"pawns": [{"id": pid}]}
            if tl == "jawa/pawn_force_incapacitate" and p.get("action") == "vanish":
                st["gone"].add(p.get("pawn"))
                return {"success": True}
            if tl == "jawa/list_pawns":
                return {"pawns": [{"id": k, "x": v[0], "z": v[1]} for k, v in st["pos"].items() if k not in st["gone"]]}
            if tl == "jawa/static_call" and m == "ProofForcedFlyer":
                pid, x, z = p.get("args").split(",")
                st["descents"] += 1
                fall = 0.0 if (defect == "no_fall_damage" or (not on("fallDamageEnabled") and defect != "fall_ignores_setting")) else 6.2
                st["last"] = "%s@%s,%s_t=1_fall=%.1f" % (pid, x, z, fall)
                st["pos"][pid] = (int(x), int(z))
                return {"result": "FLYER id=%s from=0,0 to=%s,%s depth=4 launched=True def=PawnFlyer_Stun" % (pid, x, z)}
            held = on("ladderRequiredToExitEnabled") or defect == "ladder_ignores_setting"
            if defect == "never_held":
                held = False
            if tl == "jawa/static_call" and m == "ProofTrap":
                if blind == "trap":
                    return {"result": "REFUSED: no spawned pawn"}
                return {"result": "TRAP descents=%d lastCell=none pos=0,0 held=%s last=%s" % (st["descents"], held, st["last"])}
            if tl == "jawa/flowworks_pit_report":
                return {"success": True, "pawns": [{"id": k, "held": held} for k in st["pos"] if k not in st["gone"]]
                        if p.get("x") is not None else []}
            if tl == "jawa/attack_target_probe":
                if blind == "probe":
                    return {"success": False, "message": "no tool"}
                ids = set(k for k in st["pos"] if k not in st["gone"])
                pit_enemy, open_enemy = st["order"][0], st["order"][1]     # spawned first: the pit enemy, then the open one
                rule = on("superdeepShootingRuleEnabled") or defect == "shoot_ignores_setting"
                alive = [i for i in (pit_enemy, open_enemy) if i in ids]
                if rule and defect != "shoot_no_skip":
                    cands = [i for i in alive if i != pit_enemy] or ([pit_enemy] if defect == "shoot_rerank_only" and alive else [])
                else:
                    # vanilla (AttackTargetFinder.GetAvailableShootingTargetsByScore): a weighted-random pick among every target
                    # within 30 score points of the best, so 6 and 9 squares away are near a coin flip; the fake takes the
                    # FARTHER one, the draw that failed live (testq J20261113T071830Z-7b0808, RIMMANDRAKE_CHECK_SHOOTING_RULE_OFF_PICKS_FARTHER_PIT_FOE)
                    cands = sorted(alive, key=lambda i: i != open_enemy)
                pick = cands[0] if cands else None
                return {"success": True, "primaryVerbRanged": True, "picked": {"id": "Thing_" + pick} if pick else None}
            if tl == "jawa/map_fire" and p.get("action") == "start":
                if blind == "source":
                    return {"success": True, "firesStarted": 0, "cellsFailed": 1}
                x, z = _rect_xz(p)
                st["fires"].add((x, z))
                lit = on("liquidIgnitionEnabled") or defect == "ignite_ignores_setting"
                if lit and defect != "never_ignites":
                    st["fires"] |= {(x + 1, z), (x + 2, z)}
                return {"success": True, "firesStarted": 1, "cellsFailed": 0}
            if tl == "jawa/map_fire" and p.get("action") == "extinguish":
                return {"success": True}
            if tl == "jawa/list_things":
                if blind == "things":
                    return {"success": False}
                x, z = _rect_xz(p)
                return _things([{"def": "Fire", "x": x, "z": z}] if (x, z) in st["fires"] else [])
            if tl == "jawa/pawn_get":
                pid = p.get("pawn")
                if blind == "hediffs":
                    return {"success": True, "pawns": []}
                k = st["seen_get"][pid] = st["seen_get"].get(pid, 0) + 1
                hurts = k >= 2 and (on("liquidCorrosionEnabled") or defect == "corrode_ignores_setting") \
                    and defect != "never_corrodes"
                return {"success": True, "pawns": [{"hediffs": [{"def": "AcidBurn"}] if hurts else []}]}
            return {"success": True}
        return h, live

    def run(chain, **kw):
        h, live = game(**kw)
        return _ext_run(EXT, chain, h, settings=live)

    cases = (
        ("toggle_fall_damage", {}, {"fall_damage_on": "PASS", "fall_damage_off": "PASS"}),
        ("toggle_fall_damage", {"defect": "no_fall_damage"}, {"fall_damage_on": "FAIL", "fall_damage_off": "UNMEASURED"}),
        ("toggle_fall_damage", {"defect": "fall_ignores_setting"}, {"fall_damage_on": "PASS", "fall_damage_off": "FAIL"}),
        ("toggle_fall_damage", {"blind": "trap"}, {"fall_damage_on": "UNMEASURED", "fall_damage_off": "UNMEASURED"}),
        ("toggle_ladder_required", {}, {"ladder_required_on": "PASS", "ladder_required_off": "PASS"}),
        ("toggle_ladder_required", {"defect": "ladder_ignores_setting"}, {"ladder_required_on": "PASS", "ladder_required_off": "FAIL"}),
        ("toggle_ladder_required", {"defect": "never_held"}, {"ladder_required_on": "FAIL", "ladder_required_off": "UNMEASURED"}),
        ("toggle_ladder_required", {"blind": "trap"}, {"ladder_required_on": "PASS", "ladder_required_off": "UNMEASURED"}),
        ("toggle_superdeep_shooting", {}, dict.fromkeys(("shooting_rule_on", "shooting_rule_off", "shooting_rule_on_pit_only"), "PASS")),
        ("toggle_superdeep_shooting", {"defect": "shoot_ignores_setting"},
         {"shooting_rule_on": "PASS", "shooting_rule_on_pit_only": "PASS", "shooting_rule_off": "FAIL"}),
        ("toggle_superdeep_shooting", {"defect": "shoot_rerank_only"},
         {"shooting_rule_on": "PASS", "shooting_rule_on_pit_only": "FAIL", "shooting_rule_off": "UNMEASURED"}),
        # a rule that never skips can still pass the two-enemy ON row (vanilla may draw the open enemy); the one-target
        # pit-only row is what decides it
        ("toggle_superdeep_shooting", {"defect": "shoot_no_skip"},
         {"shooting_rule_on": "PASS", "shooting_rule_on_pit_only": "FAIL", "shooting_rule_off": "UNMEASURED"}),
        ("toggle_superdeep_shooting", {"blind": "probe"},
         dict.fromkeys(("shooting_rule_on", "shooting_rule_off", "shooting_rule_on_pit_only"), "UNMEASURED")),
        ("toggle_liquid_ignition", {}, {"liquid_ignition_on": "PASS", "liquid_ignition_off": "PASS"}),
        ("toggle_liquid_ignition", {"defect": "never_ignites"}, {"liquid_ignition_on": "FAIL", "liquid_ignition_off": "PASS"}),
        ("toggle_liquid_ignition", {"defect": "ignite_ignores_setting"}, {"liquid_ignition_on": "UNMEASURED", "liquid_ignition_off": "FAIL"}),
        ("toggle_liquid_ignition", {"blind": "source"}, {"liquid_ignition_on": "UNMEASURED", "liquid_ignition_off": "UNMEASURED"}),
        ("toggle_liquid_ignition", {"blind": "things"}, {"liquid_ignition_on": "UNMEASURED", "liquid_ignition_off": "UNMEASURED"}),
        ("toggle_liquid_corrosion", {}, {"liquid_corrosion_on": "PASS", "liquid_corrosion_off": "PASS"}),
        ("toggle_liquid_corrosion", {"defect": "never_corrodes"}, {"liquid_corrosion_on": "FAIL", "liquid_corrosion_off": "UNMEASURED"}),
        ("toggle_liquid_corrosion", {"defect": "corrode_ignores_setting"}, {"liquid_corrosion_on": "PASS", "liquid_corrosion_off": "FAIL"}),
        ("toggle_liquid_corrosion", {"blind": "hediffs"}, {"liquid_corrosion_on": "UNMEASURED", "liquid_corrosion_off": "UNMEASURED"}),
    )
    for chain, kw, want in cases:
        got = run(chain, **kw)
        if got != want:
            out.append("proofs_1112 %s %s: %s, want %s" % (chain, kw or "designed", got, want))
    return out


def _vacuous_check_probs(EXT):
    out = []
    # _expect: an empty list (list_things found nothing) used to PASS because only `is False` raised
    for cond, want in (([], True), ("", True), (0, True), (None, False), ([1], False), (True, False)):
        try:
            EXT._expect(cond, "x")
            raised = False
        except EXT.ExpectationFailed:
            raised = True
        if raised != want:
            out.append("_expect(%r) raised=%s, want %s" % (cond, raised, want))

    def base(tool, p):
        if tool == "jawa/static_call" and p.get("method") == "ProofResetRect":
            return {"result": "RESET x left=0"}
        if tool == "jawa/static_call" and p.get("method") == "ProofFillWithFluid":
            return {"result": "FILLED"}
        if tool == "jawa/static_call" and p.get("method") == "ProofSetBodyFraction":   # plot D stages its small pond
            return {"result": "SET #1 frac 0.200 stock 20.00 of 100.00"}
        if tool == "jawa/static_call" and p.get("method") == "ProofPitWater":          # exact dug water: dry by default
            return {"result": "PITWATER dl=0 wet=0 cells=1"}
        if tool == "jawa/flowworks_excavation_drive" or tool == "jawa/flowworks_excavation_report":
            return {"success": True, "depth": 4, "waterDl": 0}
        if tool == "jawa/spawn_pawn":
            return {"pawns": [{"id": "P1"}]}
        return {"success": True}

    # fall_damage / liquid_ignition are measured now: _proofs_1112_probes (PASS, FAIL on the defect, UNMEASURED when blind)
    # placement checks: list_things finding nothing FAILs (was PASS)
    got = _ext_run(EXT, "toggle_trap_trigger", lambda tl, p: _things([]) if tl == "jawa/list_things" else base(tl, p))
    if got.get("trap_trigger_off") != "FAIL":
        out.append("trap_trigger_off with the cover gone: %s" % got)
    got = _ext_run(EXT, "toggle_trap_trigger", lambda tl, p: _things([{"x": 0, "z": 0}] * 9) if tl == "jawa/list_things" else base(tl, p))
    if got.get("trap_trigger_off") != "PASS":
        out.append("trap_trigger_off with the cover standing: %s" % got)
    # a staging call the bridge refused (the cover never spawned) is UNMEASURED: it used to leave "cover standing" true
    got = _ext_run(EXT, "toggle_trap_trigger", lambda tl, p: {"success": False, "message": "MOCK refusal"} if tl == "jawa/spawn_batch"
                   else (_things([{"x": 0, "z": 0}] * 9) if tl == "jawa/list_things" else base(tl, p)))
    if got.get("trap_trigger_off") != "UNMEASURED":
        out.append("trap_trigger_off with spawn_batch refused: %s" % got)
    # a setting a `finally` could not put back is reported, never swallowed
    class _RS(object):
        def __init__(self, reply):
            self.reply = reply

        def call(self, *a, **k):
            if isinstance(self.reply, Exception):
                raise self.reply
            return self.reply

    class _RT(object):
        def __init__(self, reply):
            self.session = _RS(reply)
    n0 = len(EXT.RESTORE_FAILED)
    import io as _io
    import contextlib as _cl
    with _cl.redirect_stdout(_io.StringIO()):
        EXT._restore(_RT({"success": False}), "T", "f1", True)
        EXT._restore(_RT(RuntimeError("boom")), "T", "f2", True)
        EXT._restore(_RT({"success": True}), "T", "f3", True)
    new = EXT.RESTORE_FAILED[n0:]
    del EXT.RESTORE_FAILED[n0:]
    if [f for f, _ in new] != ["f1", "f2"]:
        out.append("_restore must record a refused and a raising restore (and not a good one): %s" % new)
    # a spawn that returns no id is UNMEASURED, not a vacuous "not held"
    got = _ext_run(EXT, "toggle_trap_trigger", lambda tl, p: {"pawns": []} if tl == "jawa/spawn_pawn"
                   else (_things([{"x": 0, "z": 0}] * 9) if tl == "jawa/list_things" else base(tl, p)))
    if got.get("trap_trigger_off") != "UNMEASURED":
        out.append("trap_trigger_off with no pawn spawned: %s" % got)
    # pit fill OFF: a pirate missing from the census used to read drown 0 / tox 0 = PASS
    got = _ext_run(EXT, "toggle_pit_fill_effects", lambda tl, p: {"result": "FILLFX 0"} if (
        tl == "jawa/static_call" and p.get("method") == "ProofReport") else base(tl, p))
    if got.get("pit_drowning_off") != "FAIL":
        out.append("pit_drowning_off with no census row: %s" % got)
    got = _ext_run(EXT, "toggle_pit_fill_effects", lambda tl, p: {
        "result": "FILLFX 2 | P1@1,1 fluid=RM_Fluid_Water drown=0 tox=0"} if (
        tl == "jawa/static_call" and p.get("method") == "ProofReport") else base(tl, p))
    if got.get("pit_drowning_off") != "PASS":
        out.append("pit_drowning_off with a dry census row: %s" % got)
    # rivers: service_has_river_policy_and_trace_setting ended in NameError (_note undefined) after its checks passed
    import extensions_rivers as RIV
    comps = []
    got = _ext_run(RIV, "taken_by_land", lambda tl, p: {"success": True, "result": "TAKEN river=True traceSetting=True pending=0 gale=False"},
                   keep=comps)
    if got != {"service_has_river_policy_and_trace_setting": "PASS"}:
        out.append("rivers taken_by_land on a good reply: %s" % got)
    # ... and the note it leaves must RENDER: {"note","value"} evidence died in report._row with KeyError 'call'
    from modcheck import report as REPORT
    for c in comps:
        try:
            REPORT._row(c.as_dict())
        except Exception as e:              # noqa: BLE001
            out.append("rivers %s does not render in the modcheck sheet: %r" % (c.name, e))
    out += _new_probes(EXT, RIV, base)
    out += _repair_probes(EXT, base)
    out += _fw_fails_1026_probes(EXT, base)
    # canal pathCost read as a number: the old substring probe `"pathCost":30` also matched 300
    for reply, want in (({"defs": [{"fields": {"pathCost": 300}}]}, 300), ({"defs": [{"fields": {"pathCost": 30}}]}, 30),
                        ({"success": False}, None)):
        if EXT._def_field(reply, "pathCost") != want:
            out.append("_def_field(%r, pathCost) != %r" % (reply, want))
    return out


def _fw_fails_1026_probes(EXT, base):
    """FlowWorks FAIL sweep 2026-10-26: one case per harness fix, each red on the old chain."""
    out = []

    # LADDER_PRISON_FIX_COLONIST_STAYS_HELD: since LADDER_PARITY_BUILD_NO_KEYS_REQUIRED (owner 2026-10-23, ladderNoKeys
    # default True) a lowered ladder lets EVERYONE out, so "a hostile is held" is the KEYS mode only. The fake game models
    # RM_LadderParityMath.MayClimbLowered: prison door off or no keys = nobody held; keys = only the hostile held.
    st = {"ladderNoKeys": True, "ladderPrisonDoorEnabled": True}
    kinds = {}

    def ladder_h(tl, p):
        if tl == "jawa/spawn_pawn":
            pid = "P%d" % (len(kinds) + 1)
            kinds[pid] = p.get("faction")
            return {"pawns": [{"id": pid}]}
        if tl == "jawa/flowworks_pit_report":
            keys = st.get("ladderPrisonDoorEnabled") and not st.get("ladderNoKeys")
            return {"pawns": [{"id": k, "held": bool(keys and f == "hostile")} for k, f in kinds.items()]}
        return base(tl, p)
    got = _ext_run(EXT, "ladder_prison_door", ladder_h, settings=st)
    want = {"lowered_lets_colonist_out": "PASS", "lowered_holds_hostile": "PASS", "prison_door_off_lets_hostile_out": "PASS"}
    if got != want or st.get("ladderNoKeys") is not True:
        out.append("ladder_prison_door must read the hostile rows in keys mode and restore ladderNoKeys=True: %s %s"
                   % (got, st))

    # POOL_PIT_FIX_DROWNING_CENSUS_EMPTY: a conscious occupant SWIMS out of a brim-full 2 m pit, so the census only ever
    # holds a pawn that was downed in it. The fake game: rows for downed pawns only, by the fluid it was spawned into.
    def fill_game(chain, drown_on=True):
        spawned, downed, fluid_at = {}, set(), {}

        def h(tl, p):
            if tl == "jawa/static_call" and p.get("method") == "ProofFillWithFluid":
                a = str(p.get("args", "")).split(",")          # "x,z,F,fluid" (_fill_fluid)
                fluid_at["%s,%s" % (a[0], a[1])] = a[3] if len(a) > 3 else "?"
                return {"result": "FILLED"}
            if tl == "jawa/spawn_pawn":
                pid = "P%d" % (len(spawned) + 1)
                spawned[pid] = "%s,%s" % (p.get("x"), p.get("z"))
                return {"pawns": [{"id": pid}]}
            if tl == "jawa/pawn_health" and p.get("hediff") == "Anesthetic" and p.get("action") == "add":
                downed.add(p.get("pawn"))
            if tl == "jawa/static_call" and p.get("method") == "ProofReport" and "PitFillEffects" in str(p.get("type")):
                rows = []
                for pid in sorted(downed):
                    fl = fluid_at.get(spawned[pid], "?")
                    rows.append("%s@%s D=4 F=4 fluid=%s swimmer=False drown=%s tox=%s burning=False" % (
                        pid, spawned[pid], fl, "0.4" if (drown_on and "Water" in fl) else "0",
                        "0.3" if (drown_on and "Poison" in fl) else "0"))
                return {"result": "FILLFX %d | %s" % (len(rows), " | ".join(rows))}
            return base(tl, p)
        return _ext_run(EXT, chain, h)
    got = fill_game("pit_fill_effects")
    if got.get("pit_fluid_effects_per_cell") != "PASS":
        out.append("pit_fill_effects must down its occupants before the census (they swim out): %s" % got)
    got = fill_game("toggle_pit_fill_effects", drown_on=False)
    if got != {"pit_drowning_off": "PASS", "poison_fill_off": "PASS"}:
        out.append("toggle_pit_fill_effects must down its occupants before the census (they swim out): %s" % got)

    # NATURAL_SLIME_FIX_WALKER_NEVER_SLIPS: the fake game is the sweep's (J20261026T004751Z): a one-cell wading step
    # (waitTicks 60) leaves the colonist mid-route on the canal BANK (slime is slow), so after the OFF wade it is in no
    # census row; only a long order puts it back in the slime. A slip is counted (and kept, like RM_SlimeSlip's dict) for a
    # pawn ordered while in slime with the setting on. Natural slime: only drafted one-cell steps along the strip slip; one
    # undrafted _march to the far end routes round it (the _wade finding, 2026-10-24).
    sst = {"slimeSlipEnabled": True}
    where, slips, natural = {}, {}, {}
    strip_z = []

    # slime_crossing_is_slow (WB-pipeline-read-other-20261128-214105): a lane whose canal was filled with slime
    # (ProofFillWithFluid ... RM_Fluid_SlimeGreen) takes 400 ticks a crossing, a water lane 200; `cross` overrides the ticks
    # one crossing needs by lane (None: never arrives; "paused" / "stall": the wait ends paused / advances no tick). Each
    # order_pawn wait of SLIME_CROSS_CHUNK ticks walks that much of the crossing (live: one 3000-tick wait broke the 30 s
    # client deadline at 60 ticks/s), so a crossing longer than a chunk spans several waits to the same end square.
    slime_x, cross, left = set(), {}, {}
    crossers, vanished = set(), set()    # the lane colonists (ordered in chunks) and those the clean-up vanished
    # each lane colonist's MoveSpeed (jawa/pawn_stats): `speed` overrides it by lane (None: the stat does not read); a
    # crossing's ticks are the lane's ticks at EXT.SLIME_WALKER_SPEED stretched by that walker's speed (visit 14, ArchBig
    # 2026-11-28: two generated colonists walked 1458 and 1195 ticks over the same water)
    spawn_x, speed = {}, {}

    def lane_of(pid):
        """slime or water by the colonist's spawn column: the slime lane is the left one (extensions lanes: x0+16 < x0+20)."""
        xs = list(spawn_x.values())[-2:]      # the two last spawned: the lane colonists, spawned slime lane first
        return "slime" if spawn_x.get(pid) == min(xs) else "water"

    def slime_game(tl, p):
        if tl == "jawa/pawn_force_incapacitate" and p.get("action") == "vanish":
            if p.get("pawn") in crossers:    # only a vanish after the crossing: the chain-start _SPAWNED sweep of the previous
                vanished.add(p.get("pawn"))  # case's pawns (the mock's ids repeat) must not stand in for this case's clean-up
            return {"success": True, "destroyedAfter": True}
        if tl == "jawa/static_call" and p.get("method") == "ProofFillWithFluid" and "RM_Fluid_SlimeGreen" in str(p.get("args")):
            slime_x.add(int(str(p["args"]).split(",")[0]))
        if tl == "jawa/order_pawn" and int(p.get("waitTicks") or 0) == EXT.SLIME_CROSS_CHUNK:
            crossers.add(p.get("pawnId"))
            lane = "slime" if int(p.get("x")) in slime_x else "water"
            need = cross.get(lane, 400 if lane == "slime" else 200)
            walker = speed.get(lane_of(p.get("pawnId")), EXT.SLIME_WALKER_SPEED)
            if isinstance(need, int) and walker:
                need = int(round(need * EXT.SLIME_WALKER_SPEED / walker))
            w, key = EXT.SLIME_CROSS_CHUNK, (p.get("pawnId"), int(p.get("z")))
            if need == "paused":
                return {"success": True, "waitEnded": "paused", "ticksElapsed": 5}
            if need == "stall":
                return {"success": True, "waitEnded": "ticks", "ticksElapsed": 0}
            if key not in left:
                left.clear()
                left[key] = need
            if left[key] is None or left[key] > w or not p.get("stopOnArrival"):
                # the real tool ends a wait on arrival only with stopOnArrival=true (JawaBenchTerrainTools OrderPawn,
                # default false; live 2026-11-28 run 160949: every chunk ran its full 500 ticks): a pawn there waits out the chunk
                if left[key] is not None and left[key] <= w:
                    left[key] = 0
                    return {"success": True, "waitEnded": "ticks", "ticksElapsed": w}
                left[key] = None if left[key] is None else left[key] - w
                return {"success": True, "waitEnded": "ticks", "ticksElapsed": w}
            step = left.pop(key)
            return {"success": True, "waitEnded": "arrived", "ticksElapsed": step}
        if tl == "jawa/set_terrain_batch" and "RM_SlimeGreenShallow" in str(p.get("ops")):
            strip_z.append(int(str(p["ops"]).split(":")[1].split(",")[1]))
        if tl == "jawa/pawn_stats" and p.get("stats") == "MoveSpeed":
            crossers.add(p.get("pawn"))     # only the lane colonists' speeds are read: a stop here must still vanish both
            v = speed.get(lane_of(p.get("pawn")), EXT.SLIME_WALKER_SPEED)
            return {"stats": [] if v is None else [{"defName": "MoveSpeed", "value": v}]}
        if tl == "jawa/spawn_pawn":
            pid = "P%d" % (len(where) + 1)
            where[pid] = "canal" if not strip_z else "strip"
            spawn_x[pid] = int(p.get("x"))
            return {"pawns": [{"id": pid}]}
        if tl == "jawa/order_pawn":
            pid, z = p.get("pawnId"), int(p.get("z"))
            if strip_z and z == strip_z[0]:
                if p.get("draft") and int(p.get("waitTicks") or 0) <= 600 and sst.get("slimeSlipEnabled"):
                    natural[pid] = natural.get(pid, 0) + 1
            else:
                if where.get(pid) == "canal" and sst.get("slimeSlipEnabled"):
                    slips[pid] = 1
                where[pid] = "canal" if int(p.get("waitTicks") or 0) >= 600 else "bank"
            return {"success": True, "ticksElapsed": p.get("waitTicks")}
        if tl == "jawa/static_call" and p.get("method") == "ProofReport" and "SlimeSlip" in str(p.get("type")):
            if str(p.get("args")).strip() == "reset":
                slips.clear()
                natural.clear()
            rows = []
            for pid, w in where.items():
                if w == "canal" or slips.get(pid):
                    rows.append("%s@%d,%d D=2 F=2 fluid=%s slips=%d" % (pid, 93, 167, EXT.SLIME if w == "canal" else "none",
                                                                     slips.get(pid, 0)))
                elif w == "strip" and natural.get(pid, 0) >= 3:
                    rows.append("%s@93,%d ground=RM_SlimeGreenShallow slips=1 climbSlips=0" % (pid, strip_z[0]))
            return {"result": "SLIME %d enabled=%s | %s" % (len(rows), sst.get("slimeSlipEnabled"), " | ".join(rows))}
        return base(tl, p)
    slime_game.session_too = ("jawa/pawn_force_incapacitate",)
    got = _ext_run(EXT, "slime_slip", slime_game, settings=sst)
    if got != {"slime_slips_the_wader": "PASS", "slime_slip_off": "PASS", "natural_slime_slips": "PASS",
               "slime_crossing_is_slow": "PASS"}:
        out.append("slime_slip must put the OFF wader back in the slime and wade the natural strip cell by cell: %s" % got)

    # slime_crossing_is_slow, each way it must not PASS: the plant (the slime lane holds water: both lanes 200 ticks) FAILs;
    # a slime lane only one stun slower than water is the edge (PASS at exactly SLIME_STUN_TICKS over three crossings,
    # FAIL one tick under); a water lane that never arrives is UNMEASURED; a slime lane out of ticks counts its wait
    import scene_plants as SP
    cases = []
    for label, plants, ov, want in (
            ("plant slime_is_water", {"slime_is_water"}, {}, "FAIL"),
            ("slime one stun slower", set(), {"slime": 200 + EXT.SLIME_STUN_TICKS // 3}, "PASS"),
            ("slime a tick under one stun", set(), {"slime": 199 + EXT.SLIME_STUN_TICKS // 3}, "FAIL"),
            ("water never arrives", set(), {"water": None}, "UNMEASURED"),
            ("water order paused", set(), {"water": "paused"}, "UNMEASURED"),
            ("water wait advances no tick", set(), {"water": "stall"}, "UNMEASURED"),
            ("slime out of ticks", set(), {"slime": None}, "PASS"),
            # crossings longer than one chunk: every chunk's ticks count (a lost chunk would read these wrong)
            ("both lanes span two chunks, alike", set(), {"slime": 900, "water": 900}, "FAIL"),
            ("both span chunks, slime one stun slower", set(), {"slime": 900 + EXT.SLIME_STUN_TICKS // 3, "water": 900}, "PASS"),
            ("slime spans six chunks", set(), {"slime": EXT.SLIME_CROSS_WAIT - 1}, "PASS"),
            ("slime spans two chunks, water one", set(), {"slime": EXT.SLIME_CROSS_CHUNK + 40, "water": 400}, "PASS"),
            ("water spans two chunks, slime one", set(), {"slime": 450, "water": EXT.SLIME_CROSS_CHUNK + 20}, "FAIL"),
            # two walking speeds, not two fluids (visit 14): each lane's ticks are scaled by its own colonist's MoveSpeed
            ("plant slime_is_water, slime colonist slower", {"slime_is_water"}, {"speed": {"slime": 3.7}}, "FAIL"),
            ("slime colonist faster than the water one", set(), {"speed": {"slime": 6.0, "water": 4.0}}, "PASS"),
            ("alike lanes, water colonist slower", set(), {"slime": 200, "speed": {"water": 3.7}}, "FAIL"),
            ("slime colonist's MoveSpeed does not read", set(), {"speed": {"slime": None}}, "UNMEASURED")):
        ov = dict(ov)
        speed.clear(); speed.update(ov.pop("speed", {})); spawn_x.clear()
        where.clear(); slips.clear(); natural.clear(); del strip_z[:]; slime_x.clear(); cross.clear(); cross.update(ov)
        left.clear(); crossers.clear(); vanished.clear()
        sst["slimeSlipEnabled"] = True
        SP.PLANTS = frozenset(plants)
        try:
            v = _ext_run(EXT, "slime_slip", slime_game, settings=sst).get("slime_crossing_is_slow")
        finally:
            SP.PLANTS = frozenset()
        stay = sorted(crossers - vanished)
        cases.append(v == want and len(crossers) == 2 and not stay)
        if v != want:
            out.append("slime_crossing_is_slow %s: %s, want %s" % (label, v, want))
        if len(crossers) != 2 or stay:
            out.append("slime_crossing_is_slow %s: lane colonists %s, left on the plot %s (want 2, none left)"
                       % (label, sorted(crossers), stay))
    print("slime_crossing_is_slow probes: %d cases, %d wrong (edge: exactly one stun, %d ticks, over %d crossings)"
          % (len(cases), cases.count(False), EXT.SLIME_STUN_TICKS, EXT.SLIME_CROSSINGS))
    out += _pit_cover_fall_probes(EXT, base)
    return out


def _pit_cover_fall_probes(EXT, base):
    """pit_cover_fall (WB-pipeline-read-other-20261128-214105): the woven deck under a hostile gives way and the spikes under
    it stab on the fall (new Stab hediffs, a generated pawn's old Stab scar does not count); the light colonist and pirate
    on the reinforced twin do not spring it. Each way it must not PASS: the plant (no spikes staged) FAILs; spikes that
    never staged without the plant, or a fall square a player could not spike, are UNMEASURED; a fall with only Blunt hurts (the old Stab scar kept) FAILs; a colonist
    or light hostile that is not on the frame FAILs (a hostile
    that cannot be pinned there is UNMEASURED); hediffs that do not read are UNMEASURED."""
    import scene_plants as SP
    out = []

    def game(spikes_stage=True, stab=True, colonist_off=False, hediffs_read=True, legal=True, pirate_off=False, pin=True):
        st = {"spiked": False, "n": 0, "pos": {}, "gets": {}, "vanished": 0}

        def h(tl, p):
            if tl == "jawa/static_call" and p.get("method") == "ProofPlacement":
                return {"result": "ACCEPT depth 4 drop 4" if legal else "REFUSE depth 4 drop 0"}
            if tl == "jawa/spawn_batch":
                if EXT.SPIKES in str(p.get("ops")) and spikes_stage:
                    st["spiked"] = True
                return {"success": True}
            if tl == "jawa/list_things":
                d = p.get("defName")
                if d == EXT.SPIKES:
                    return _things([{"x": 0, "z": 0, "def": d}] if st["spiked"] else [])
                if d == "RM_PitCover_WovenScrap":
                    return _things([])
                return _things([{"x": 0, "z": 0, "def": d}] * 9)
            if tl == "jawa/spawn_pawn":
                st["n"] += 1
                pid = "P%d" % st["n"]
                st["pos"][pid] = (int(p.get("x")), int(p.get("z")))
                if colonist_off and p.get("kindDef") == "Colonist":
                    st["pos"][pid] = (0, 0)
                if pirate_off and p.get("kindDef") == "Pirate" and st["n"] > 1:    # the light hostile walked off the twin
                    st["pos"][pid] = (0, 0)
                return {"pawns": [{"id": pid}]}
            if tl == "jawa/pawn_get":
                pid = p.get("pawn")
                st["gets"][pid] = st["gets"].get(pid, 0) + 1
                if not hediffs_read:
                    return {"success": True, "pawns": [{}]}
                hs = [{"def": "Stab"}]                       # an old scar the generated pawn came with
                if st["gets"][pid] > 1:
                    hs = hs + [{"def": "Bruise"}] + ([{"def": "Stab"}] if (stab and st["spiked"]) else [])
                return {"success": True, "pawns": [{"hediffs": hs}]}
            if tl == "jawa/flowworks_pit_report":
                xz = (int(p.get("x")), int(p.get("z")))
                return {"success": True, "pawns": [{"id": "P1", "held": True}] if st["pos"].get("P1") == xz else []}
            if tl == "jawa/list_pawns":
                return {"success": True, "pawns": [{"id": k, "x": v[0], "z": v[1]} for k, v in st["pos"].items()]}
            if tl == "jawa/pawn_force_incapacitate" and p.get("action") == "vanish":
                if st["pos"].pop(p.get("pawn"), None) is not None:
                    st["vanished"] += 1
                return {"success": True}
            if tl == "jawa/pen_pin":
                return {"success": pin, "pinned": 1 if pin else 0, "selected": 1}
            return base(tl, p)
        h.st, h.session_too = st, ("jawa/pawn_force_incapacitate",)
        return h

    both = ("heavy_springs_woven_cover", "light_does_not_spring_reinforced")
    n = 0
    for label, plants, kw, want in (
            ("healthy", set(), {}, ("PASS", "PASS")),
            # a component that did not PASS ends the chain (modcheck suite._exit: upstream_failed), so the light row after
            # it reads UNMEASURED, never a verdict
            ("plant pit_no_spikes", {"pit_no_spikes"}, {}, ("FAIL", "UNMEASURED")),
            ("spikes never staged", set(), {"spikes_stage": False}, ("UNMEASURED", "UNMEASURED")),
            ("fall with no spike wound", set(), {"stab": False}, ("FAIL", "UNMEASURED")),
            ("hediffs unread", set(), {"hediffs_read": False}, ("UNMEASURED", "UNMEASURED")),
            ("colonist off the frame", set(), {"colonist_off": True}, ("PASS", "FAIL")),
            ("light hostile off the frame", set(), {"pirate_off": True}, ("PASS", "FAIL")),
            ("light hostile could not be pinned", set(), {"pin": False}, ("PASS", "UNMEASURED")),
            ("spikes not buildable on the fall square", set(), {"legal": False}, ("UNMEASURED", "UNMEASURED"))):
        SP.PLANTS = frozenset(plants)
        try:
            g = game(**kw)
            got = _ext_run(EXT, "pit_cover_fall", g)
        finally:
            SP.PLANTS = frozenset()
        n += 1
        # whatever the rows read, no pawn the chain spawned is left on the plot (a left hostile fought the next run's fixtures)
        if g.st["pos"]:
            out.append("pit_cover_fall %s: pawns left on the plot %s (%d spawned, %d vanished)"
                       % (label, sorted(g.st["pos"]), g.st["n"], g.st["vanished"]))
        if tuple(got.get(c) for c in both) != want:
            out.append("pit_cover_fall %s: %s, want %s" % (label, got, dict(zip(both, want))))
    print("pit_cover_fall probes: %d cases, %d wrong" % (n, len(out)))
    return out


def _declared_toggles(M, chain):
    from modcheck.suite import _DeclarationProbe
    p = _DeclarationProbe()
    dict(M.suite.chains)[chain](p)
    return {c.name: c.toggle for c in p.components}


FILLIN_OK = {"jawa/flowworks_job_probe": {"success": True, "pawn": {"id": "P1", "workTypeDisabled": False, "canReach": True},
                                           "workGiver": {"hasJobOnCell": True, "jobDef": "RM_FillInCanalJob"}},
             "jawa/ordered_job": {"accepted": True}}


def _gravel_mock(tl, p, orders=None):
    """FILLIN_PROOF_FIX_ORDER_NEVER_FILLS: the fill-in order must carry staged gravel as targetB (an unpaid pit with a bare order
    ends at once in the live game). -> a reply, or None when `tl` is not about the gravel/order."""
    if tl == "rimworld/spawn_thing" and p.get("defName") == "RM_Gravel":
        return {"success": True}
    if tl == "jawa/list_things" and p.get("defName") == "RM_Gravel":
        return {"success": True, "things": [{"id": "G1"}]}
    if tl == "jawa/ordered_job":
        if orders is not None:
            orders.append(dict(p))
        return {"accepted": p.get("targetBId") == "G1"}      # a bare order is the live defect: not a fill
    return None


def _repair_probes(EXT, base):
    """2026-10-11 live repairs (PIT_CHAINS_REPAIR_STALE_SINCE_RULING, EXT_FLUID_SET_REPAIR_ASKED_TOO_LATE,
    GOLDEN_SITE_REBUILD_RIVER_RUNS_DRY): each case is red on the code the live run used."""
    out = []

    # pits: an open pit is entered only by force (FLOWWORKS_PIT_FALL_ONLY_FORCED_1); no chain may order a pawn in
    def pit(launched=True, held=True, thrown=True):
        seen = {"order": 0, "fly": 0}

        def h(tl, p):
            if tl == "jawa/order_pawn":
                seen["order"] += 1
            if tl == "jawa/static_call" and p.get("method") == "ProofForcedFlyer":
                seen["fly"] += 1
                pid, x, z = p.get("args").split(",")
                return {"result": "FLYER id=%s from=0,0 to=%s,%s depth=4 launched=%s def=%s" % (
                    pid, x, z, launched, "PawnFlyer_Stun" if thrown else "PawnFlyer")}
            if tl == "jawa/flowworks_pit_report":
                return {"success": True, "pawns": [{"id": "P1", "held": held}]}
            return base(tl, p)
        return seen, h
    for chain, comp in (("plot_G_pit", "pit_captures_hostile"), ("toggle_superdeep_capture", "superdeep_capture_on"),
                        ("toggle_ladder_required", "ladder_required_on")):
        # thrown=False: a DLL still launching the unstunned jump flyer (lands safely by pitJumpLandsSafe) is UNMEASURED
        for launched, held, thrown, want in ((True, True, True, "PASS"), (True, False, True, "FAIL"),
                                             (False, True, True, "UNMEASURED"), (True, True, False, "UNMEASURED")):
            seen, h = pit(launched, held, thrown)
            got = _ext_run(EXT, chain, h).get(comp)
            if got != want:
                out.append("%s/%s forced launched=%s held=%s: %s, want %s" % (chain, comp, launched, held, got, want))
            if seen["order"]:
                out.append("%s orders a pawn into an open pit (%d order_pawn): the path veto refuses it" % (chain, seen["order"]))
            if not seen["fly"]:
                out.append("%s never forces a pawn in (no ProofForcedFlyer)" % chain)
    # TOGGLE_LADDER_FIX_REQUIRED_PAWN_ESCAPES_PIT: the rescue-ladder queue must be OFF while the held pawn is read
    live, rescue = {}, []
    _, hp = pit(True, True)

    def h_rescue(tl, p):
        if tl == "jawa/flowworks_pit_report":
            rescue.append(live.get("pitRescueLadderEnabled"))
        return hp(tl, p)
    _ext_run(EXT, "toggle_ladder_required", h_rescue, settings=live)
    if not rescue or any(v is not False for v in rescue):
        out.append("toggle_ladder_required reads the pit with pitRescueLadderEnabled %s, want False (rescue ladder lets the colonist out)" % rescue)
    seen, h = pit(True, True)       # ON: the first forced pirate is held; OFF: the second is not
    h1 = lambda tl, p: ({"success": True, "pawns": [{"id": "P1", "held": seen["fly"] < 2}]}  # noqa: E731
                        if tl == "jawa/flowworks_pit_report" else h(tl, p))
    got = _ext_run(EXT, "toggle_superdeep_capture", h1)
    if got.get("superdeep_capture_off") != "PASS":
        out.append("superdeep_capture_off: forced in, not held, capture OFF must PASS: %s" % got)
    seen, h = pit(True, True)
    h2 = lambda tl, p: {"success": True, "pawns": []} if tl == "jawa/flowworks_pit_report" else h(tl, p)  # noqa: E731
    if _ext_run(EXT, "toggle_superdeep_capture", h2).get("superdeep_capture_off") != "UNMEASURED":
        out.append("superdeep_capture_off: a pirate on no pit cell must be UNMEASURED, not a vacuous 'not held'")

    # tar: the body's fluid is its terrain's; read back fresh + tar, never via ActiveFluid (refused on a shared map)
    def tar(formed=True, fluid="RM_Fluid_Tar"):
        seen = {"active": 0}

        def h(tl, p):
            if tl == "jawa/flowworks_set_active_fluid":
                seen["active"] += 1
                return {"success": False, "message": "REFUSED: ActiveFluid must be set before first classification"}
            if tl == "jawa/flowworks_body_report":
                return {"success": True, "classified": True, "formedByThisCall": formed, "body": {"id": 7}}
            if tl == "jawa/static_call" and p.get("method") == "ProofCensus":
                return {"result": "FLUIDID wet 0 | recorded 0 | unrecorded 0 | fluids [] | bodies [3:RM_Fluid_Water,7:%s]" % fluid}
            return base(tl, p)
        return seen, h
    for formed, fluid, want in ((True, "RM_Fluid_Tar", "PASS"), (False, "RM_Fluid_Tar", "UNMEASURED"),
                                (True, "RM_Fluid_Water", "FAIL")):
        seen, h = tar(formed, fluid)
        got = _ext_run(EXT, "plot_C2_tar_and_fluids", h).get("tar_fluid_set")
        if got != want:
            out.append("tar_fluid_set formed=%s fluid=%s: %s, want %s" % (formed, fluid, got, want))
        if seen["active"]:
            out.append("plot_C2 still asks for an ActiveFluid switch (refused on any shared map)")
    # slime: each cell takes the NAMED fluid; a cell that reports another fluid FAILs
    for res, want in (("FILLED (1,1) F=3 fluid=RM_Fluid_SlimeGreen", "PASS"), ("FILLED (1,1) F=3 fluid=RM_Fluid_Water", "FAIL")):
        got = _ext_run(EXT, "plot_F_slime", lambda tl, p: {"result": res} if (
            tl == "jawa/static_call" and p.get("method") == "ProofFillWithFluid") else base(tl, p)).get("slime_fluid_set")
        if got != want:
            out.append("slime_fluid_set on %r: %s, want %s" % (res, got, want))

    # fill-in: a colonist that cannot mine is UNMEASURED; the WorkGiver refusing the designated cell is the mod's FAIL
    def fillin(probe, depth_after):
        st_in = {}

        def h(tl, p):
            if tl == "jawa/flowworks_job_probe":
                return probe
            if tl == "jawa/ordered_job":
                st_in["ordered"] = True
            g = _gravel_mock(tl, p)
            if g is not None:
                return g
            if tl == "jawa/flowworks_excavation_report":    # the dug D=1 until the order, then `depth_after`
                return {"success": True, "depth": depth_after if st_in.get("ordered") else 1, "waterDl": 0}
            return base(tl, p)
        return _ext_run(EXT, "toggle_fill_in", h).get("fill_in_on")
    ok = FILLIN_OK["jawa/flowworks_job_probe"]
    for probe, d, want in ((ok, 0, "PASS"), (ok, 1, "FAIL"),
                           (dict(ok, pawn={"id": "P1", "workTypeDisabled": True}), 1, "UNMEASURED"),
                           (dict(ok, workGiver={"hasJobOnCell": False}), 1, "FAIL")):
        if fillin(probe, d) != want:
            out.append("fill_in_on probe=%r D=%d: %s, want %s" % (probe.get("pawn"), d, fillin(probe, d), want))
    # fill-in OFF: the mod must be ASKED with a capable pawn; a WorkGiver still handing the job with the setting off FAILs
    def fillin_off(has_job):
        def h(tl, p):
            if tl == "jawa/flowworks_job_probe":         # ON (first probe) hands the job; OFF answers `has_job`
                st_off["probes"] = st_off.get("probes", 0) + 1
                return dict(ok, workGiver={"hasJobOnCell": has_job or st_off["probes"] == 1,
                                           "jobDef": "RM_FillInCanalJob", "shouldSkip": False})
            if tl == "jawa/ordered_job":
                st_off["ordered"] = True
            g = _gravel_mock(tl, p)
            if g is not None:
                return g
            if tl == "jawa/flowworks_excavation_drive" and "a" not in st_off:
                st_off["a"] = p.get("x")                     # the chain digs the ON cell first
            if tl == "jawa/flowworks_excavation_report":    # the ON cell is filled in once ordered; OFF's stays D=1
                # by CELL, not call order: _wait_filled_in polls the ON cell before _expect_state reads it
                return {"success": True, "depth": 0 if p.get("x") == st_off.get("a") and st_off.get("ordered") else 1,
                        "waterDl": 0}
            return base(tl, p)
        st_off = {}
        return h
    for has_job, want in ((False, "PASS"), (True, "FAIL")):
        got = _ext_run(EXT, "toggle_fill_in", fillin_off(has_job))
        if got.get("fill_in_off") != want:
            out.append("fill_in_off with hasJobOnCell=%s: %s, want %s (%s)" % (has_job, got.get("fill_in_off"), want, got))
    # FILLIN_PROOF_FIX_BYSTANDER_DOWNED_MIDWAIT: the map's own colonist (Hansol) is vanished AFTER the fixture colonist spawns; the
    # fixture, a dead pawn and a hostile are not touched
    for chain in ("toggle_fill_in", "toggle_fill_in_displacement"):
        log = []

        def hb(tl, p, log=log):
            if tl == "jawa/list_pawns":
                return {"success": True, "pawns": [
                    {"id": "Human46068", "isPlayer": True, "dead": False},
                    {"id": "P1", "isPlayer": True, "dead": False},
                    {"id": "Human9", "isPlayer": True, "dead": True},
                    {"id": "Raider1", "isPlayer": False, "dead": False}]}
            if tl == "jawa/pawn_force_incapacitate":
                log.append(("vanish", p.get("pawn")))
            if tl == "jawa/spawn_pawn":
                log.append(("spawn", None))
            if tl == "jawa/flowworks_excavation_report":     # the dug D=1 (_expect_dug_one reads it before the spawn)
                return {"success": True, "depth": 1, "waterDl": 10000}
            g = _gravel_mock(tl, p)
            if g is not None:
                return g
            return base(tl, p)
        _ext_run(EXT, chain, hb)
        vs = [e for e in log if e[0] == "vanish" and e[1] == "Human46068"]
        # (the sweep of an EARLIER chain's P1 before the spawn is the existing behaviour; only vanishes after it count)
        after = log[log.index(("spawn", None)) + 1:] if ("spawn", None) in log else log
        if not vs or [e for e in after if e[0] == "vanish" and e[1] != "Human46068"]:
            out.append("%s: bystander colonist not vanished, or a fixture/dead/hostile pawn was: %r" % (chain, log))
        elif log.index(("spawn", None)) > log.index(vs[0]):
            out.append("%s: bystander vanished before the fixture colonist spawned (colony would read empty): %r" % (chain, log))
    # fire: an unlit run is UNMEASURED (the old vanilla-Fire light silently never took)
    for lit, flames, want in (("REFUSED", 1, "UNMEASURED"), ("LIT (1,1)", 0, "FAIL"), ("LIT (1,1)", 1, "PASS")):
        got = _ext_run(EXT, "plot_E_fire", lambda tl, p: {"result": lit} if (
            tl == "jawa/static_call" and p.get("method") == "ProofIgnite") else (
            _things([{"x": 0, "z": 0}] * flames) if tl == "jawa/list_things" else base(tl, p))).get("fire_reaches_reservoir")
        if got != want:
            out.append("fire_reaches_reservoir lit=%s flames=%d: %s, want %s" % (lit, flames, got, want))

    # pond: a pond with stock left is UNMEASURED; an empty pond whose channel still gains is FAIL
    def pond(stock, gain):
        st = {"n": None}          # reports counted from the first stock read: 12 for F before the wait, then after

        def h(tl, p):
            if tl == "jawa/flowworks_body_report":
                if p.get("classify") is False:      # _pond_stock's read, not pond_before_draw's classification
                    st["n"] = st["n"] or 0
                return {"success": True, "formedByThisCall": True, "body": {"id": 1, "stock": stock, "limitless": False}}
            if tl == "jawa/flowworks_excavation_report":
                after = st["n"] is not None and st["n"] >= 12
                if st["n"] is not None:
                    st["n"] += 1
                return {"success": True, "depth": 3, "waterDl": (2 if (gain and after) else 1) * 10000, "isSourceCell": False}
            if tl == "jawa/static_call" and p.get("method") == "ProofPitWater":   # the bar reads exact water (dl)
                after = st["n"] is not None and st["n"] >= 12
                if st["n"] is not None:
                    st["n"] += 1
                return {"result": "PITWATER dl=%d wet=1 cells=1" % (20000 if (gain and after) else 10000)}
            return base(tl, p)
        return _ext_run(EXT, "plot_D_limited_pond", h).get("pond_empty_stops_flow")
    for stock, gain, want in ((5.0, False, "UNMEASURED"), (0.0, False, "PASS"), (0.4, False, "PASS"), (0.0, True, "FAIL")):
        if pond(stock, gain) != want:
            out.append("pond_empty_stops_flow stock=%s gain=%s: %s, want %s" % (stock, gain, pond(stock, gain), want))
    # pond_recharge_visible reads the stock: flat FAILs (it used to claim refillEnabled with frames only), rising PASSes
    def recharge(rise):
        st = {"reads": 0}

        def h(tl, p):
            if tl == "jawa/flowworks_body_report":
                if p.get("classify") is False:
                    st["reads"] += 1
                return {"success": True, "formedByThisCall": True,
                        "body": {"id": 1, "limitless": False, "stock": 0.2 * st["reads"] if rise else 0.2}}
            if tl == "jawa/flowworks_excavation_report":
                return {"success": True, "depth": 3, "waterDl": 10000, "isSourceCell": False}
            if tl == "jawa/static_call" and p.get("method") == "ProofPitWater":
                return {"result": "PITWATER dl=10000 wet=1 cells=1"}
            return base(tl, p)
        return _ext_run(EXT, "plot_D_limited_pond", h).get("pond_recharge_visible")
    for rise, want in ((False, "FAIL"), (True, "PASS")):
        if recharge(rise) != want:
            out.append("pond_recharge_visible rise=%s: %s, want %s" % (rise, recharge(rise), want))
    # canal_fill_front reads EXACT water (ProofPitWater dl), not the integer F: 2026-10-24 live plot C crept one cell per
    # pulse, 0.74 level each (terrain RM_WaterThin, source paid the levels), while F read 0000000000 and the bar FAILed
    # "channel stayed dry, source debited". Old bar on this reading: FAIL; new: PASS. Dry dl with a debit: FAIL.
    def canal(dl_front, pit_ok=True):
        st = {}

        def h(tl, p):
            if tl == "jawa/flowworks_body_report":      # classify=True: stock0 before the window; False: after (paid 3 x 0.74)
                stock = 287.6 if p.get("classify") else 287.6 - 0.7414 * 3
                return {"success": True, "isSourceCell": True, "body": {"id": 1, "stock": stock, "limitless": False}}
            if tl == "jawa/flowworks_engine_state":
                st["e"] = st.get("e", 1000) + 750
                return {"success": True, "depthEngineEnabled": True, "nextPulseTick": st["e"], "pulseIntervalTicks": 250}
            if tl == "jawa/flowworks_excavation_report":
                return {"success": True, "depth": 1, "waterDl": 0, "isSourceCell": False}
            if tl == "jawa/static_call" and p.get("method") == "ProofPitWater":
                if not pit_ok:
                    return {"result": "REFUSED: no excavation engine"}
                x = int(str(p.get("args")).split(",")[0])
                i = x - st.setdefault("x0", x)       # the first read is the mouth (cells[0])
                return {"result": "PITWATER dl=%d wet=1 cells=1" % (dl_front if 0 <= i < 3 else 0)}
            return base(tl, p)
        return _ext_run(EXT, "plot_C_limitless_canal", h).get("canal_fill_front")
    for dl, ok, want in ((7414, True, "PASS"), (0, True, "FAIL"), (7414, False, "UNMEASURED")):
        got = canal(dl, ok)
        if got != want:
            out.append("canal_fill_front dl=%d pitwater_ok=%s: %s, want %s" % (dl, ok, got, want))
    # all_off_still_digs shares plot T with plot_C2: its dug run must keep a dry row off C2's tar strip (a body stays
    # classified for the map's life and 8-adjacency joins it). 2026-10-24 live: the run sat inside the strip, F=1. And it
    # digs in DRY ground: all-off keeps limitless sources (RimMandrakeFlowWorksMod.cs Phase 4 block), so a run opened onto
    # a pond is SUPPOSED to fill (FLOWWORKS_MODCHECK_FIX_SIX_STANDING_FAILS) -- no liquid painted, none 8-adjacent.
    def painted(chain):
        cells, digs = set(), set()

        def h(tl, p):
            if tl == "jawa/set_terrain_batch":
                for op in str(p.get("ops", "")).split(";"):
                    terr, _, r = op.partition(":")
                    if terr and terr != "Soil" and r:
                        x, z, w, hh = (int(v) for v in r.split(",")[:4])
                        cells.update((x + i, z + j) for i in range(w) for j in range(hh))
            if tl == "jawa/flowworks_excavation_drive":
                digs.add((int(p["x"]), int(p["z"])))
            return base(tl, p)
        _ext_run(EXT, chain, h)
        return cells, digs
    tar, _ = painted("plot_C2_tar_and_fluids")
    pond, dug = painted("all_off_still_digs")
    near = {(x + dx, z + dz) for x, z in tar | pond for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
    if not tar or pond or not dug or dug & near:
        out.append("all_off_still_digs must dig dry ground off plot_C2's tar strip: %d liquid cells painted, %d of %d dug"
                   " cells within 1 of liquid (%d tar)" % (len(pond), len(dug & near), len(dug), len(tar)))
    # plot_F slime_occupant_look sets its colonist down INSIDE the D=3 run (a walk in from outside is a ladderless 1.5 m
    # drop the pit path veto refuses: 2026-10-24 live the pawn never left its spawn cell)
    spawns, runs = [], set()

    def fh(tl, p):
        if tl == "jawa/spawn_pawn":
            spawns.append((int(p["x"]), int(p["z"])))
        if tl == "jawa/flowworks_excavation_drive":
            runs.add((int(p["x"]), int(p["z"])))
        if tl == "jawa/static_call" and p.get("method") == "ProofFillWithFluid":
            return {"result": "FILLED fluid=" + EXT.SLIME}
        if tl == "jawa/flowworks_excavation_report":
            return {"success": True, "depth": 3, "waterDl": 30000}
        return base(tl, p)
    _ext_run(EXT, "plot_F_slime", fh)
    if not spawns or not runs or any(sp not in runs for sp in spawns):
        out.append("plot_F slime occupant must be set down inside the slime run: spawns %s, run %s" % (spawns, sorted(runs)))
    # dig_finds: the letter is owed only for a FIRST find (Scribed found-list); on a re-run save no letter is right
    def digs(first0, letter, finds=True):
        g = {"depth": 0, "finds": 0, "first": first0, "letters": 0, "cuts": 0}

        def h(tl, p):
            if tl == "jawa/ordered_job":
                g["depth"] += 1
                g["cuts"] += 1
                if g["cuts"] == 2 or (g["cuts"] == 3 and finds):   # cut 1 is the digFindsEnabled OFF side
                    g["finds"] += 1
                if g["cuts"] == 3 and letter:                       # the C# grows the found-list with the letter
                    g["first"] += 1
                    g["letters"] += 1
                return {"success": True, "accepted": True}
            if tl == "jawa/flowworks_excavation_report":
                return {"success": True, "depth": g["depth"], "waterDl": 0}
            if tl == "jawa/static_call" and p.get("method") == "ProofReport":
                return {"result": "DIGFINDS finds %d | budget 5 | first-found %d | last Steel" % (g["finds"], g["first"])}
            if tl == "jawa/letter_list":
                return {"letters": [{"label": {"RawText": "Found while digging: Steel"}}] * g["letters"]}
            return base(tl, p)
        return _ext_run(EXT, "dig_finds", h).get("first_find_sends_letter")
    for first0, letter, finds, want in ((0, True, True, "PASS"), (3, True, True, "PASS"), (0, False, True, "FAIL"),
                                        (3, False, True, "UNMEASURED"), (0, True, False, "FAIL")):   # no find: FAIL since the reset forgets rolledDepth
        got = digs(first0, letter, finds)
        if got != want:
            out.append("first_find_sends_letter first-found=%d letter=%s find=%s: %s, want %s" % (first0, letter, finds, got, want))
    # dig_finds_nothing (scene_plants): a fake game that finds only while digFindsEnabled reads ON. Planted, the forced cut of
    # cut_turns_up_local_find lands and finds nothing -> FAIL (the next row reads UNMEASURED upstream); unplanted all three
    # rows PASS; either way the setting ends ON
    import scene_plants as SP

    def digs_by_setting(plants):
        dst = {"digFindsEnabled": True, "digFindLetterEnabled": True}
        g = {"depth": 0, "finds": 0, "first": 0, "letters": 0}

        def h(tl, p):
            if tl == "jawa/ordered_job":
                g["depth"] += 1
                if dst.get("digFindsEnabled") is True:
                    g["finds"] += 1
                    if dst.get("digFindLetterEnabled") is True:
                        g["first"] += 1
                        g["letters"] += 1
                return {"success": True, "accepted": True}
            if tl == "jawa/flowworks_excavation_report":
                return {"success": True, "depth": g["depth"], "waterDl": 0}
            if tl == "jawa/static_call" and p.get("method") == "ProofReport":
                return {"result": "DIGFINDS finds %d | budget 5 | first-found %d | last Steel" % (g["finds"], g["first"])}
            if tl == "jawa/letter_list":
                return {"letters": [{"label": {"RawText": "Found while digging: Steel"}}] * g["letters"]}
            return base(tl, p)
        SP.PLANTS = frozenset(plants)
        try:
            return _ext_run(EXT, "dig_finds", h, settings=dst), dst.get("digFindsEnabled")
        finally:
            SP.PLANTS = frozenset()
    for plants, want in ((set(), {"finds_off_none": "PASS", "cut_turns_up_local_find": "PASS", "first_find_sends_letter": "PASS"}),
                         ({"dig_finds_nothing"}, {"finds_off_none": "PASS", "cut_turns_up_local_find": "FAIL",
                                                  "first_find_sends_letter": "UNMEASURED"})):   # a FAIL drops the guard
        got, after = digs_by_setting(plants)
        if got != want or after is not True:
            out.append("dig_finds plants %s: %s (digFindsEnabled after %r), want %s and ON" % (sorted(plants), got, after, want))
    # a sticky pond (classified by an earlier chain on this map) is UNMEASURED, never a draw/recession reading
    sticky = lambda tl, p: ({"success": True, "formedByThisCall": False, "body": {"id": 1, "stock": 0.0, "limitless": False}}  # noqa: E731
                            if tl == "jawa/flowworks_body_report" else base(tl, p))
    if _ext_run(EXT, "plot_D_limited_pond", sticky).get("pond_before_draw") != "UNMEASURED":
        out.append("pond_before_draw on an inherited body must be UNMEASURED")
    # LIQUID_DEPTH_REWIRE_FIVE_IS_DEAD: the small pond is staged by ProofSetBodyFraction (the budget slider is gone); an older
    # DLL that refuses the call leaves pond_before_draw UNMEASURED, never a draw reading on a full pond
    refused = lambda tl, p: ({"result": "REFUSED no such method"} if tl == "jawa/static_call" and p.get("method") == "ProofSetBodyFraction"  # noqa: E731
                             else {"success": True, "formedByThisCall": True, "body": {"id": 1, "stock": 0.0, "limitless": False}}
                             if tl == "jawa/flowworks_body_report" else base(tl, p))
    if _ext_run(EXT, "plot_D_limited_pond", refused).get("pond_before_draw") != "UNMEASURED":
        out.append("pond_before_draw with the pond staging refused must be UNMEASURED")
    got = _ext_run(EXT, "toggle_recession", sticky)
    if got != {"recession_on": "UNMEASURED", "recession_off": "UNMEASURED"}:
        out.append("toggle_recession on inherited bodies must be UNMEASURED: %s" % got)

    # two sites: --merge joins a dry and a river half only when they are the same build and together run everything
    import extension_proof as EP
    dry_n = [n for n, _ in EP.site_chains("dry")]
    riv_n = [n for n, _ in EP.site_chains("river")]

    def half(site, names, **kw):
        h = dict(script="extension_proof", mode="live", mod="FlowWorks", site=site, mod_hash="H",
                 env={"running_sha256": "R", "assembly_sha256": "A"}, chains_run=list(names), all_green=True,
                 chains=[{"name": n, "components": []} for n in names])
        h.update(kw)
        return h
    m, ref = EP.merge(half("dry", dry_n), half("river", riv_n))
    if ref or set(m["chains_run"]) != set(dry_n + riv_n) or not m["all_green"]:
        out.append("merge of two clean halves refused or lost chains: %s" % ref)
    for why, d, r in (("different mod_hash", half("dry", dry_n), half("river", riv_n, mod_hash="H2")),
                      ("different assembly", half("dry", dry_n), half("river", riv_n, env={"running_sha256": "R", "assembly_sha256": "B"})),
                      ("dry half ran a river chain", half("dry", dry_n + riv_n[:1]), half("river", riv_n)),
                      ("a chain unrun", half("dry", dry_n[1:]), half("river", riv_n)),
                      ("halves swapped", half("river", riv_n), half("dry", dry_n))):
        if not EP.merge(d, r)[1]:
            out.append("merge accepted %s" % why)
    m, _ = EP.merge(half("dry", dry_n), half("river", riv_n, all_green=False))
    if m["all_green"]:
        out.append("merge: a red river half came out all_green")

    # RIVER_SITE_FIX_GEYSER_ON_EVERY_TILE: a geyser far from every plot must not reject a river site (it rejected 40 of
    # 40 tiles); on the dry site a geyser inside a plot buffer must, one outside every plot must not
    import river_site as RS
    import site_spec as S
    size = (250, 250)
    plot = S.layout(size)[0]["rect"]               # plot A footprint
    inside = (plot[0] + 1, plot[1] + 1)

    def geyser_at(cell):
        def call(tool, **kw):
            x, z, w, h = [int(v) for v in kw["rect"].split(",")]
            hit = kw["defName"] == "SteamGeyser" and x <= cell[0] < x + w and z <= cell[1] < z + h
            return {"things": [{"def": kw["defName"]}] if hit else []}
        return call
    free = (110, 40)                                # between plot rows, outside every buffered rect
    if any(x[0] <= free[0] < x[0] + x[2] and x[1] <= free[1] < x[1] + x[3] for x in (p["buffered"] for p in S.layout(size))):
        out.append("river_site probe: the chosen free cell is inside a plot buffer (probe is wrong)")
    if RS.scenery_blockers(geyser_at(inside), size, False):
        out.append("river_site: a geyser rejected a RIVER site (the river chains use no plot)")
    if RS.scenery_blockers(geyser_at(inside), size, True) != ["SteamGeyser"]:
        out.append("river_site: a geyser inside plot A was not reported on the DRY site")
    if RS.scenery_blockers(geyser_at(free), size, True):
        out.append("river_site: a geyser outside every plot rejected the DRY site")
    return out


def _new_probes(EXT, RIV, base):
    """Re-review 2026-10-11: one case per fixed check, each red on the old code."""
    out = []

    def run(M, chain, h):
        return _ext_run(M, chain, h)

    # owed rows declare NO toggle (a declared toggle on an UNMEASURED-by-construction row counted as floor coverage)
    dec = _declared_toggles(EXT, "machinery_found_works")
    if any(dec.get(n) for n in ("ruins_mapgen", "ruin_stock_mapgen", "pipe_adapters")):
        out.append("machinery owed rows still declare a toggle: %s" % dec)
    # RIVER_STEAM_ANIMATION_1 (2026-10-15): the old read-back-only row is gone; ProofSteam's counters decide. A steam
    # biome that throws ribbons whatever the setting: ON PASS, OFF FAIL, gate UNMEASURED. A biome without the extension
    # whose painted river stays silent: only the gate measures. A map that never answers: nothing measures.
    def steam_game(ext, thrown, river=8):
        def h(tl, p):
            if tl == "jawa/static_call" and p.get("method") == "ProofSteam":
                vents = 1 if ext else 0
                return {"result": "STEAM biome=B ext=%s on=True river=%d vents=%d due=%d thrown=%d tick=1"
                                  % (ext, river, vents, thrown, thrown)}
            return base(tl, p)
        return h
    got = run(EXT, "toggle_river_steam", steam_game(True, 5))
    if got != {"river_steam_on": "PASS", "river_steam_off": "FAIL", "river_steam_biome_gate": "UNMEASURED"}:
        out.append("river steam on a steam biome that ignores the setting: %s" % got)
    kept = []
    got = _ext_run(EXT, "toggle_river_steam", steam_game(False, 0), keep=kept)
    if got != {"river_steam_on": "UNMEASURED", "river_steam_off": "UNMEASURED", "river_steam_biome_gate": "PASS"}:
        out.append("river steam on a silent non-steam biome: %s" % got)
    # the UNMEASURED reason names the biome to re-run on: it must be a BiomeDef that exists (it named the pre-rename
    # RM_FE_Pyrelands, PYRELANDS_DEFNAME_RENAME_1, until review 2026-10-26)
    with open(os.path.join(ROOT, "src", "RimMandrake", "Pyrelands", "Defs", "BiomeDefs", "Pyrelands.xml"), encoding="utf-8") as f:
        biomes = set(re.findall(r"<defName>(\w+)</defName>", f.read()))
    on = [c for c in kept if c.name == "river_steam_on"]
    named = re.findall(r"\bRM_\w+", on[0].detail if on else "")
    if not named or not set(named) <= biomes:
        out.append("river steam UNMEASURED reason names no live Pyrelands BiomeDef (%s): %r"
                   % (sorted(biomes), on[0].detail if on else None))
    got = run(EXT, "toggle_river_steam", steam_game(False, 0, river=0))
    if got.get("river_steam_biome_gate") != "FAIL":
        out.append("river steam gate PASSed with no river painted: %s" % got)
    got = run(EXT, "toggle_river_steam", base)
    if set(got.values()) != {"UNMEASURED"}:
        out.append("river steam on a map that never answers ProofSteam: %s" % got)
    # RIMMANDRAKE_STAGE_RIVER_STEAM_PLOT_CELLS_WONT_READ_BACK (testq J20261127T102417Z-b7c73d): an earlier chain's
    # floodwater, ice or Substructure on the plot reads before the top grid, so a Soil repaint without clearOverlays
    # does not read back (the engine's TerrainAt; JawaBenchTerrainTools.cs) and _stage refuses the whole chain at setup.
    def overlaid(tl, p):
        if tl == "jawa/set_terrain_batch" and str(p.get("ops", "")).startswith("Soil:"):
            clear = bool(p.get("clearOverlays"))
            return {"success": clear, "cellsFailedVerify": 0 if clear else 29,
                    "message": "Applied 1/1 op(s)" + ("" if clear else ", WARNING 29 did not read back")}
        return steam_game(True, 5)(tl, p)
    got = _ext_run(EXT, "toggle_river_steam", overlaid)
    if "<setup>" in got:
        out.append("plot prep repaints Soil without clearOverlays, so an earlier chain's overlay refuses the chain: %s"
                   % got)
    # LIQUID_FIRE_QUEUE_ORIGIN_1 (2026-10-15): a torch that advances nothing, a round trip that loses the front and a
    # pond lit past the reach each read red; the healthy game reads green.
    def fire_game(torch_lights=True, same=True, far=0):
        st = {"torch": False}
        def h(tl, p):
            m = p.get("method") if tl == "jawa/static_call" else None
            if m == "ProofIgnite":
                return {"result": "LIT (1, 0, 1) | FIRE burning 1"}
            if m == "ProofTorch":
                st["torch"] = True
                return {"result": "TORCH 1,1 fire=True"}
            if m == "ProofCell":
                x = int(p.get("args").split(",")[0])
                st.setdefault("xs", set()).add(x)
                lit = st["torch"] and torch_lights and x == min(st["xs"])   # the torch fuse lies west of its twin
                return {"result": "FIRECELL %s burning=%s pending=%s due=3000 hops=0 now=100"
                                  % (p.get("args"), lit, not lit)}
            if m == "ProofFrontRoundTrip":
                return {"result": "ROUNDTRIP pending=1 restored=%d same=%s" % (1 if same else 0, same)}
            if m == "ProofSourceSpread":
                return {"result": "SPREAD from=1,1 reach=1 burningSource=2 pendingSource=0 far=%d maxDist=1" % far}
            if tl == "jawa/flowworks_body_report":
                return {"success": True, "formedByThisCall": True, "body": {"stock": 10}}
            return base(tl, p)
        return h, st
    def fire_run(**kw):
        h, _st = fire_game(**kw)
        return run(EXT, "fire_queue_origin", h)
    got = fire_run()
    if got != {"fire_torch_advances_pending": "PASS", "fire_front_survives_save": "PASS", "fire_reach_capped_at_source": "PASS"}:
        out.append("fire_queue_origin on a healthy game: %s" % got)
    if fire_run(torch_lights=False).get("fire_torch_advances_pending") != "FAIL":
        out.append("fire_torch_advances_pending passed a torch that lit nothing")
    if fire_run(same=False).get("fire_front_survives_save") != "FAIL":
        out.append("fire_front_survives_save passed a lost front")
    if fire_run(far=2).get("fire_reach_capped_at_source") != "FAIL":
        out.append("fire_reach_capped_at_source passed pond cells beyond reach")
    if _declared_toggles(RIV, "taken_by_land").get("service_has_river_policy_and_trace_setting"):
        out.append("taken_by_land still claims takenByLandTraceEnabled")
    if _declared_toggles(RIV, "placer_flood").get("flood_refill") != "placerFloodRefill":
        out.append("flood_refill does not claim placerFloodRefill (PLACER_STOCK_PROVE_FLOOD_REFILL)")

    # fill-in displacement: no fill-in happened (D stays 1) used to PASS at after == before
    def disp(depth_after, fill=1, ov=0.0):
        st = {"designated": False}

        def h(tl, p):
            if tl == "jawa/designate_batch":
                st["designated"] = True
            g = _gravel_mock(tl, p)
            if g is not None:
                return g
            if tl == "jawa/flowworks_job_probe":
                return FILLIN_OK[tl]
            if tl == "jawa/flowworks_excavation_report":
                r = {"success": True, "depth": depth_after if st["designated"] else 1, "isSourceCell": False,
                     "overflowDestroyedTotal": ov if st["designated"] else 0.0}
                if not st["designated"]:
                    r["waterDl"] = 10000         # the D=1 run brims before the fill-in
                elif fill is not None:
                    r["waterDl"] = fill * 10000
                return r
            return base(tl, p)
        return run(EXT, "toggle_fill_in_displacement", h).get("fill_in_displacement_on")
    for args, want in (((1,), "UNMEASURED"), ((0, None), "UNMEASURED"), ((0,), "PASS"), ((0, 0, 3.0), "PASS"),
                       ((0, 0, 0.0), "FAIL")):
        if disp(*args) != want:
            out.append("fill_in_displacement_on %s: %s, want %s" % (args, disp(*args), want))

    # refill reads the pond STOCK: ON must rise, OFF must not; a pond the channel never drew is UNMEASURED and a
    # static pond can no longer PASS ON (source-cell counts passed both sides on a pond that never changed)
    def refill(stocks, formed=True, cap=125.0):
        seq = list(stocks)

        def h(tl, p):
            if tl == "jawa/flowworks_body_report":
                if p.get("classify") is not False:
                    return {"success": True, "formedByThisCall": formed, "body": {"id": 1, "capacity": cap, "stock": cap}}
                return {"success": True, "body": {"id": 1, "stock": seq.pop(0) if len(seq) > 1 else seq[0]}}
            return base(tl, p)
        return run(EXT, "toggle_refill", h)
    for stocks, formed, want in (((119.0, 120.0, 120.0, 120.0), True, ("PASS", "PASS")),
                                 ((119.0, 119.0, 119.0, 119.0), True, ("FAIL", "UNMEASURED")),
                                 ((125.0, 125.0), True, ("UNMEASURED", "UNMEASURED")),
                                 ((119.0, 120.0, 120.0, 121.0), True, ("PASS", "FAIL")),
                                 ((119.0, 120.0), False, ("UNMEASURED", "UNMEASURED"))):
        got = refill(stocks, formed)
        if (got.get("refill_on"), got.get("refill_off")) != want:
            out.append("toggle_refill stocks=%s formed=%s: %s, want %s" % (stocks, formed, got, want))

    # recession: a fresh pond the channel drew down is measured; an undrawn one is UNMEASURED on the OFF side
    # recession_on (FLOWWORKS_MODCHECK_FIX_SIX_STANDING_FAILS) is a SHELVING pond: its WaterDeep squares are the core,
    # read wet or dry by `core`; every other square (the far rim corner on ON, the 3x3 pond on OFF) answers `rim`.
    # rim_off overrides the OFF side's far read when given.
    def recession_game(stock_after, rim, core=True, limitless=False, set_res="SET #1 frac 0.300 stock 21.00 of 70.00",
                       rim_off=None, calls=None):
        deep, n_body = set(), [0]

        def h(tl, p):
            if calls is not None:
                calls.append((tl, dict(p)))
            if tl == "jawa/set_terrain_batch":
                for op in str(p.get("ops", "")).split(";"):
                    terr, _, r = op.partition(":")
                    if terr == "WaterDeep" and r:
                        x, z = (int(v) for v in r.split(",")[:2])
                        deep.add((x, z))
            if tl == "jawa/static_call" and p.get("method") == "ProofSetBodyFraction":
                return {"result": set_res}
            if tl == "jawa/flowworks_body_report":
                if p.get("classify") is not False:
                    n_body[0] += 1
                    cap = 70.0 if n_body[0] == 1 else 45.0
                    return {"success": True, "formedByThisCall": True,
                            "body": {"id": n_body[0], "capacity": cap, "stock": cap, "limitless": limitless}}
                return {"success": True, "body": {"id": n_body[0], "stock": stock_after}}
            if tl == "jawa/flowworks_excavation_report":
                cell = (int(p["x"]), int(p["z"]))
                src = core if cell in deep else (rim_off if rim_off is not None and n_body[0] > 1 else rim)
                return {"success": True, "depth": 0, "waterDl": 0, "isSourceCell": src}
            return base(tl, p)
        return h
    got = run(EXT, "toggle_recession", recession_game(9.0, False))
    if got.get("recession_on") != "PASS":
        out.append("recession_on with the far cell dried: %s" % got)
    for kw, want in (({"rim": True}, "FAIL"),                      # the far rim corner still a source: no recession
                     ({"rim": False, "core": False}, "UNMEASURED"),  # the whole pond drained, not a receding shore
                     ({"rim": False, "limitless": True}, "UNMEASURED"),
                     ({"rim": False, "set_res": "REFUSED no such method"}, "UNMEASURED")):
        got = run(EXT, "toggle_recession", recession_game(9.0, **kw)).get("recession_on")
        if got != want:
            out.append("recession_on %s: %s, want %s" % (kw, got, want))
    for st, far, want in ((9.0, True, "PASS"), (9.0, False, "FAIL"), (45.0, True, "UNMEASURED")):
        got = run(EXT, "toggle_recession", recession_game(st, False, rim_off=far)).get("recession_off")
        if got != want:
            out.append("recession_off stock=%s far source=%s: %s, want %s" % (st, far, got, want))
    # (b) the ON side really shelves the pond (WaterDeep core painted) and stages it at SHELF_FRACTION of capacity
    calls = []
    run(EXT, "toggle_recession", recession_game(9.0, False, calls=calls))
    deep_ops = [p for tl, p in calls if tl == "jawa/set_terrain_batch" and "WaterDeep:" in str(p.get("ops", ""))]
    fr = [p for tl, p in calls if tl == "jawa/static_call" and p.get("method") == "ProofSetBodyFraction"]
    if not deep_ops or len(fr) != 1 or not str(fr[0].get("args", "")).endswith(";%s" % EXT.SHELF_FRACTION):
        out.append("toggle_recession must paint a WaterDeep core and stage it at SHELF_FRACTION: deep ops %d, fraction calls %s"
                   % (len(deep_ops), fr))
    # (a) the twin behind recession_on: the shelving pond at SHELF_FRACTION, drawn by the 12-cell D=3 channel, dries its
    # far rim corner and keeps its core wet; the old FLAT 5x5 (all bed 2, 50 levels) keeps the corner wet -- why plot D's
    # pond_shoreline_recedes could never pass under the exactly-level ruling
    beds = EXT._shelving_beds(0, 0)
    chan = EXT._channel_from(5, 2, 12)
    cap = sum(beds.values())
    ws = EXT._level_water_by_square(beds, chan, 3, cap * EXT.SHELF_FRACTION)
    flat = EXT._level_water_by_square({c: 2 for c in beds}, chan, 3, 50)
    if cap != 70 or ws[(0, 0)] != 0 or ws[(2, 2)] <= 0 or ws[(4, 2)] <= 0 or flat[(0, 0)] <= 0:
        out.append("shelving twin: capacity %d (want 70), corner %.0f core %.0f spur %.0f (want 0, >0, >0); flat corner %.0f (want >0)"
                   % (cap, ws[(0, 0)], ws[(2, 2)], ws[(4, 2)], flat[(0, 0)]))
    # (c) liquid_pump's fixture stays clear of every plot-D recession pond and its 8-ring (a sticky body fed the old channel)
    ponds = set()
    for tl, p in calls:
        if tl == "jawa/set_terrain_batch":
            for op in str(p.get("ops", "")).split(";"):
                terr, _, r = op.partition(":")
                if terr.startswith("Water") and r:
                    x, z, w, hh = (int(v) for v in r.split(",")[:4])
                    ponds.update((x + i, z + j) for i in range(w) for j in range(hh))
    ring = {(x + dx, z + dz) for x, z in ponds for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
    pump_cells = set()

    def pump_h(tl, p):
        if tl == "jawa/flowworks_excavation_drive" or (tl.startswith("jawa/spawn") and "x" in p and "z" in p):
            pump_cells.add((int(p["x"]), int(p["z"])))
        return base(tl, p)
    run(EXT, "liquid_pump", pump_h)
    if not ponds or not pump_cells or pump_cells & ring:
        out.append("liquid_pump fixture inside a recession pond's footprint or 8-ring: %s" % sorted(pump_cells & ring))
    # (c2) PUMP_TANK_FIX_DRAWS_TOO_LITTLE (run7): the channel levels its water, so two draws leave 40,000 dL as 13,333 a
    # cell; excavation_report's floored fill reads 1+1+1 = 3 and the old bar FAILed "channel levels 3, expected 6 - moved 2"
    # with the tank holding exactly 20,000. The bar reads exact water (ProofPitWater): unpowered 6.00, drawn 4.00 -> PASS.
    # A channel that really kept all six levels while the pump claims two moves must still FAIL.
    def pump_game(drawn_dl):
        st = {"on": False}

        def h(tl, p):
            if tl == "jawa/battery_set":
                st["on"] = True
            if tl == "jawa/static_call" and p.get("method") == "ProofPump":
                if st["on"]:
                    return {"result": "PUMP running=True moved=2 pour=False tank=RM_Liquid_FreshWater:20000"}
                return {"result": "PUMP running=False moved=0 pour=False tank=empty"}
            if tl == "jawa/static_call" and p.get("method") == "ProofPitWater":
                return {"result": "PITWATER dl=%d wet=1 cells=1" % (drawn_dl if st["on"] else 20000)}
            if tl == "jawa/flowworks_excavation_report":
                return {"success": True, "depth": 2, "waterDl": drawn_dl if st["on"] else 20000}
            return base(tl, p)
        got = run(EXT, "liquid_pump", h)
        return got.get("pump_unpowered_idle"), got.get("pump_draws_into_tank")
    for dl, want in ((13333, ("PASS", "PASS")), (20000, ("PASS", "FAIL"))):
        got = pump_game(dl)
        if got != want:
            out.append("liquid_pump levelled channel %d dL/cell after 2 draws: (unpowered, draws) %s, want %s" % (dl, got, want))
    # (d) slime_slips_the_wader wades ONE cell per order along the canal (one long _march let the pather detour on the bank)
    canal, orders = [], []

    def slime_h(tl, p):
        if tl == "jawa/flowworks_excavation_drive":
            canal.append((int(p["x"]), int(p["z"])))
        if tl in ("jawa/order_pawn", "jawa/spawn_pawn"):
            orders.append((int(p["x"]), int(p["z"])))      # the census reports the pawn where it was last sent
        if tl == "jawa/static_call" and p.get("method") == "ProofFillWithFluid":
            return {"result": "FILLED fluid=" + EXT.SLIME}
        if tl == "jawa/static_call" and p.get("method") == "ProofReport" and orders:
            return {"result": "P1@%d,%d fluid=%s slips=0" % (orders[-1][0], orders[-1][1], EXT.SLIME)}
        return base(tl, p)
    run(EXT, "slime_slip", slime_h)
    jumps = [(a, b) for a, b in zip(orders, orders[1:]) if max(abs(a[0] - b[0]), abs(a[1] - b[1])) != 1]
    if len(orders) < 10 or any(o not in canal for o in orders) or jumps:
        out.append("slime_slip must wade one canal cell per order: %d orders, off-canal %s, jumps %s"
                   % (len(orders), [o for o in orders if o not in canal][:3], jumps[:3]))
    # (e) fill-in waits on the pawn's MiningSpeed: the 0.1 floor needs 37,650 ticks (6,400 / 0.17), not the old flat 2,500
    class _FT(object):
        ticks = 0

        def __init__(self, speed):
            self.speed = speed

        def bridge_call(self, tool, **p):
            if tool == "jawa/pawn_stats":
                return {"stats": [{"stat": "MiningSpeed", "value": self.speed}]} if self.speed is not None else {}
            return {"success": True, "depth": 1, "waterDl": 10000}

        def wait_ticks(self, n, _chunk=2000):
            self.ticks += n

        def _guard(self):
            return True
    slow, fast, unread = (EXT._fill_in_budget(_FT(s), "P1") for s in (0.1, 2.0, None))
    ft = _FT(0.1)
    waited = EXT._wait_filled_in(ft, "P1", (1, 1))
    if slow < 37650 or not fast < slow or unread != EXT.FILL_IN_TICKS_MAX or waited < 37650 or ft.ticks < 37650:
        out.append("fill-in budget: speed 0.1 -> %d, 2.0 -> %d, unread -> %d; waited %d (game ticks %d) on a D=1 cell that"
                   " never filled (want >= 37650: 6400 work / (0.1 x 1.7))" % (slow, fast, unread, waited, ft.ticks))

    # list_things with no `success` used to read as "no flame" (canal_fire OFF, explosion OFF PASSed blind)
    def fire(chain, lit_cells, shape=True):
        def h(tl, p):
            if tl == "jawa/list_things":
                if not shape:
                    return {"things": []}
                return _things([{"x": _rect_xz(p)[0], "z": _rect_xz(p)[1]}] if _rect_xz(p) in lit_cells(p) else [])
            if tl == "jawa/static_call" and p.get("method") == "ProofIgnite":
                return {"success": True, "result": "LIT"}
            return base(tl, p)
        return run(EXT, chain, h)
    got = fire("toggle_canal_fire", lambda p: set(), shape=False)
    if got.get("canal_fire_off_is_inert") != "UNMEASURED":
        out.append("canal_fire_off on a reply with no success: %s" % got)
    got = fire("toggle_canal_fire", lambda p: set())
    if got.get("canal_fire_off_is_inert") != "PASS" or got.get("canal_fire_on_lights") != "FAIL":
        out.append("canal fire: an instrument that sees no flame when ON must FAIL the ON side: %s" % got)
    got = fire("fire_explosion", lambda p: set(), shape=False)
    if got.get("explosion_off_does_not_light") != "UNMEASURED":
        out.append("explosion_off on a reply with no success: %s" % got)
    # rain: the open row never lit, the roofed row did -> "fewer than 6 open lit" used to PASS without a douse
    roofed = set()

    def h_rain(tl, p):
        if tl == "jawa/set_roof_batch":
            for op in p["ops"].split(";"):
                x, z = op.split(":")[1].split(",")[:2]
                roofed.add((int(x), int(z)))
        if tl == "jawa/list_things":
            c = _rect_xz(p)
            return _things([{"x": c[0], "z": c[1]}] if c in roofed else [])
        if tl == "jawa/static_call" and p.get("method") == "ProofIgnite":
            return {"success": True, "result": "LIT"}
        return base(tl, p)
    got = run(EXT, "fire_rain", h_rain)
    if got.get("rain_douses_open_fire") != "FAIL":
        out.append("rain_douses_open_fire with the open row never lit: %s" % got)

    # tar front: a channel that took no liquid at all (wet 0) used to PASS as "viscosity lag" (the check alone: the
    # chain around it needs real screenshots for its diptych)
    class _TT(object):
        def __init__(self, fills):
            self.fills = list(fills)

        def _guard(self):
            return True

        def bridge_call(self, tool, **p):
            if tool == "jawa/static_call":       # the bar reads exact water (ProofPitWater dl), not the integer F
                return {"result": "PITWATER dl=%d wet=1 cells=1" % self.fills.pop(0)}
            return {"success": True, "depth": 1, "waterDl": 0}
    cells = [(i, 0) for i in range(4)]
    # a sub-notch tar film (dl 3000 = 0.3 level, F reads 0) is wet: the integer-F bar called it "no liquid at all"
    for fills, want in (([0, 0, 0, 0], True), ([10000] * 4, True), ([10000, 10000, 0, 0], False), ([3000, 0, 0, 0], False)):
        try:
            EXT._expect_tar_lag(_TT(fills), cells)
            raised = False
        except EXT.ExpectationFailed:
            raised = True
        if raised != want:
            out.append("tar lag check on fills %s: raised=%s, want %s" % (fills, raised, want))

    # tank loop (TANK_LOOP_REBUILD_BOTTLES_FIND_THE_RIVER): a stateful fake game. `moves` = the WorkGivers act; a Store tank
    # staged at TANK_STAGE_UNITS falls, a Fill tank staged empty rises, a bottle pond fill swaps empty -> filled.
    def tank_game(moves, tank_refused=False, bottle="plot"):
        # realistic: one 1.5 L bottle (15 units) moves, the inspect line rounds like RM_Volume.FormatLitres (0.1 kL from
        # 1 kL up, so 12 kL - 1.5 L still reads "12 kL"), and a mode-only ProofTank keeps the stock and reads it exactly
        st = {"mode": None, "units": 0, "polls": 0, "bottle_polls": 0, "moved": False, "bq": [], "bpolls": 0}

        def fmt(u):
            l = u / 10.0
            return ("%g kL" % round(l / 1000.0, 1 if l < 100000 else 0)) if l >= 1000 else ("%g L" % round(l, 0 if l >= 100 else 1))

        def live_units():
            st["polls"] += 1
            if moves and st["polls"] >= 3 and not st["moved"]:
                st["moved"] = True
                st["units"] += 15 if st["mode"] == "Fill" else -15
            return st["units"]

        def h(tl, p):
            if tl == "jawa/static_call" and p.get("method") == "ProofTank":
                if tank_refused:
                    return {"result": "REFUSED: no RM_LiquidTank"}
                a = p["args"].split(";")
                if len(a) == 4 and int(a[3]) > 160000:      # a real RM_LiquidTank holds 160,000 units (16 kL)
                    return {"result": "REFUSED: tank would not take %s %s" % (a[3], a[2])}
                if len(a) == 4:
                    st["mode"], st["units"], st["polls"], st["moved"] = a[1], int(a[3]), 0, False
                    u = st["units"]
                else:
                    st["mode"] = a[1]
                    u = live_units()
                return {"result": "TANK mode=%s effective=%s liquid=x units=%d" % (a[1], a[1], u)}
            if tl == "jawa/build_batch" and "RM_LiquidTank" in str(p.get("ops")):
                st["units"], st["polls"], st["moved"] = 0, 0, False     # a new tank is empty
            if tl == "jawa/inspect_string":
                u = live_units()
                return {"things": [{"inspect": ("Holding: Fresh water (%s / 16 kL)" % fmt(u)) if u else "Empty"}]}
            if tl == "jawa/spawn_batch" and "RM_BottleEmpty" in str(p.get("ops")):
                st["bq"].append(["E", True])                    # a staged empty, spawned on the plot
                st["bpolls"] = 0
            if tl == "jawa/static_call" and p.get("method") == "ProofBottleCount":
                # RIMMANDRAKE_TRACE_FLOWWORKS_BOTTLE_LOOP_EMPTY_GONE_NONE_FILLED: the bottle rows count MAP-WIDE, held
                # included. bottle="plot": the fill lands on the plot; "carry": the filled bottle is in a colonist's
                # hands (the Steve2 2026-11-24 shape a plot census read as (0, 0)); "drunk": filled then drunk at once
                # (a dirty bottle); "lost": the empty is picked up and never filled.
                st["bpolls"] += 1
                if moves and st["bpolls"] == 2:         # the first read after the baseline sees the fill
                    b = next((b for b in st["bq"] if b[0] == "E"), None)
                    if b is not None:
                        b[:] = {"plot": ["F", True], "carry": ["F", False], "drunk": ["D", True], "lost": ["E", False]}[bottle]
                parts = []
                for k, d in (("E", "RM_BottleEmpty"), ("D", "RM_BottleDirty"), ("F", "RM_Bottle_FreshWater")):
                    on = sum(1 for b in st["bq"] if b[0] == k and b[1])
                    held = sum(1 for b in st["bq"] if b[0] == k and not b[1])
                    parts.append("%s=%d/%d/%d" % (d, on, on, held))
                return {"result": "BOTTLES " + " ".join(parts) + " holders=-"}
            if tl == "jawa/list_things":
                st["bottle_polls"] += 1
                done = moves and st["bottle_polls"] >= 4
                dn = p.get("defName")
                n = (0 if done else 1) if dn == "RM_BottleEmpty" else ((1 if done else 0) if dn == "RM_Bottle_FreshWater" else 0)
                return {"success": True, "things": [{"id": "B", "x": 0, "z": 0}] * n}
            return base(tl, p)
        return h
    got = _ext_run(EXT, "toggle_tank_loop", tank_game(True))
    if (got.get("tank_loop_on"), got.get("tank_loop_pour_in")) != ("PASS", "PASS"):
        out.append("tank loop that moves liquid both ways: %s" % got)
    if got.get("tank_loop_off") != "FAIL":
        out.append("tank_loop_off with a loop that ignores the setting: %s" % got)
    got = _ext_run(EXT, "toggle_tank_loop", tank_game(False))
    if got.get("tank_loop_on") != "FAIL" or "PASS" in (got.get("tank_loop_pour_in"), got.get("tank_loop_off")):
        out.append("tank loop that never moves must FAIL ON and pass nothing after: %s" % got)
    got = _ext_run(EXT, "toggle_tank_loop", tank_game(True, tank_refused=True))
    if got.get("tank_loop_on") == "PASS" or got.get("tank_loop_pour_in") == "PASS":
        out.append("tank loop with ProofTank refused must not PASS: %s" % got)
    got = _ext_run(EXT, "toggle_bottle_loop", tank_game(True))
    if got.get("bottle_loop_on") != "PASS" or got.get("bottle_loop_off") != "FAIL":
        out.append("bottle loop that fills regardless of the setting: %s" % got)
    got = _ext_run(EXT, "toggle_bottle_loop", tank_game(False))
    if got.get("bottle_loop_on") != "FAIL":
        out.append("bottle loop that never fills must FAIL ON: %s" % got)
    for shape, want in (("carry", "PASS"), ("drunk", "PASS"), ("lost", "FAIL")):
        got = _ext_run(EXT, "toggle_bottle_loop", tank_game(True, bottle=shape)).get("bottle_loop_on")
        if got != want:
            out.append("bottle_loop_on when the bottle is %s: %s, want %s" % (shape, got, want))
    # BOTTLE_DIRTY_OFF_REPAIR_EMPTY_GOES_MISSING (L1 2026-10-15): the residue lands beside the DRINKER. The first drinker
    # works through the wash row and wanders off the plot; reusing him for bottle_dirty_off put the clean empty off the
    # census and read FAIL on a mod that did right. A stateful fake: pawns have positions, a drink places the residue
    # at the drinker, the wash row's census moves the first drinker off the plot.
    # BOTTLE_WASH_FIX_LOSES_BOTTLE (run7): the wash row counts bottles MAP-WIDE, held ones included (ProofBottleCount).
    # wash="walk": the wash turns the dirty one clean on the plot; "carry": the run7 shape, the wash happens and every
    # plot bottle is then in a hauler's hands or pack (old plot census: 0/0/0 -> "washing lost a bottle", FAIL; new:
    # PASS); "destroy": the wash deletes the bottle (FAIL either way); "never": nothing is washed (FAIL).
    def bottle_game(mod_ok, wash="walk"):
        st = {"pawns": {}, "things": [], "drinks": 0, "washed": False, "n": 0, "counts": 0}

        def do_wash():
            st["washed"] = True
            if wash == "never":
                return
            for th in [th for th in st["things"] if th[0] == "RM_BottleDirty"]:
                if wash == "destroy":
                    st["things"].remove(th)
                else:
                    th[0] = "RM_BottleEmpty"
            if wash == "carry":
                for th in st["things"]:
                    th[1] = th[2] = None                              # in a hauler's hands / a pack
            first = st["drinker"]
            st["pawns"][first] = (st["pawns"][first][0] - 40, st["pawns"][first][1] + 8)   # walked off

        def h(tl, p):
            if tl == "jawa/spawn_pawn":
                st["n"] += 1
                pid = "P%d" % st["n"]
                st["pawns"][pid] = (p["x"], p["z"])
                return {"success": True, "pawns": [{"id": pid}]}
            if tl == "jawa/spawn_batch":
                for op in p["ops"].split(";"):
                    d, xz = op.split(":")
                    x, z = (int(v) for v in xz.split(","))
                    st["things"].append([d, x, z])
                return {"success": True}
            if tl == "jawa/static_call" and p.get("method") == "ProofBottle":
                pid, cell = p["args"].split(";")
                cx, cz = (int(v) for v in cell.split(","))
                hit = [th for th in st["things"] if th[0] == "RM_Bottle_FreshWater" and (th[1], th[2]) == (cx, cz)]
                if not hit or pid not in st["pawns"]:
                    return {"result": "REFUSED"}
                st["things"].remove(hit[0])
                st["drinks"] += 1
                st.setdefault("drinker", pid)
                px, pz = st["pawns"][pid]
                res = "RM_BottleDirty" if st["drinks"] == 1 or not mod_ok else "RM_BottleEmpty"
                st["things"].append([res, px, pz + 1])
                return {"result": "DRANK RM_Bottle_FreshWater by %s at %s residueAt=%d,%d" % (pid, cell, px, pz + 1)}
            if tl == "jawa/static_call" and p.get("method") == "ProofBottleCount":
                st["counts"] += 1
                if st["counts"] == 2 and not st["washed"]:                     # the wash row's first poll
                    do_wash()
                defs, rect = p["args"].split(";")
                x, z, w, hh = (int(v) for v in rect.split(","))
                parts = []
                for d in defs.split(","):
                    mine = [th for th in st["things"] if th[0] == d]
                    on = [th for th in mine if th[1] is not None]
                    inr = [th for th in on if x <= th[1] < x + w and z <= th[2] < z + hh]
                    parts.append("%s=%d/%d/%d" % (d, len(inr), len(on), len(mine) - len(on)))
                return {"result": "BOTTLES " + " ".join(parts) + " holders=-"}
            if tl == "jawa/list_things":
                if st["drinks"] == 1:
                    st["polls"] = st.get("polls", 0) + 1
                if st["drinks"] == 1 and not st["washed"] and st["polls"] > 3 and not st["counts"]:
                    if any(th[0] == "RM_BottleDirty" for th in st["things"]):   # HEAD's plot-census wash row
                        do_wash()
                x, z, w, hh = (int(v) for v in p["rect"].split(","))
                n = [th for th in st["things"] if th[0] == p.get("defName") and th[1] is not None
                     and x <= th[1] < x + w and z <= th[2] < z + hh]
                return {"success": True, "things": [{"id": "B", "x": th[1], "z": th[2]} for th in n]}
            return base(tl, p)
        return h
    got = _ext_run(EXT, "toggle_bottle_dirty", bottle_game(True))
    if got.get("bottle_dirty_off") != "PASS":
        out.append("bottle_dirty_off with a drinker who walked off the plot during the wash row must still PASS: %s" % got)
    got = _ext_run(EXT, "toggle_bottle_dirty", bottle_game(False))
    if got.get("bottle_dirty_off") != "FAIL":
        out.append("bottle_dirty_off on a mod that leaves a dirty bottle with the stage OFF must FAIL: %s" % got)
    for wash, want in (("walk", "PASS"), ("carry", "PASS"), ("destroy", "FAIL"), ("never", "FAIL")):
        got = _ext_run(EXT, "toggle_bottle_dirty", bottle_game(True, wash)).get("bottle_wash_returns_clean")
        if got != want:
            out.append("bottle_wash_returns_clean when the wash %s: %s, want %s" % (wash, got, want))
    # rivers (FW_RIVER_SITE_DIAGNOSE_NOBODY_SWEPT_AWAY): returns_home used to only READ the book, and nothing ever
    # put a pawn in the current, so it read UNMEASURED on every pass 4-8. It now stages throwaway colonists on edge
    # river cells and waits for the book to rise. A stateful fake: `wash` = whether the current carries anyone off.
    # turns_npc: RIVER_SWEEP_FIX_COLONISTS_RETURN_AS_NPCS, the live 2026-10-17 shape (the same pawn back, as TradersGuild)
    # SWEEP_PRISONER_FIX_NEVER_RETURNS: held_gone = the staged prisoner leaves with the colonist; held_back = it is walked
    # home with the rest (False: the live day 3 shape, gone and never back); held_status = the guest status the tool reads back
    # held_escapes: SWEEP_PRISONER_RETURN, the live day 4 shape (back on the map, then gone again before the stay ends)
    def swept(before=0, wash=True, edge_water=True, comes_back=True, turns_npc=False, held_gone=False, held_back=True,
              held_status="Prisoner", held_escapes=False, blind_list=False, wash_n=1, back_one=False):
        # wash_n: how many throwaway colonists the current carries off; back_one: the return walks only the first home
        # and the rest stay off the map (the book still reads pending=0), a swept colonist lost without a sign
        st = {"pending": before, "spawned": [], "gone": set(), "ticks": 0, "returned": False, "villagers": [], "stayed": False}

        def h(tl, p):
            if tl == "jawa/static_call" and p.get("method") == "ProofSwept":
                if p.get("args") == "return":
                    if comes_back:
                        lost = set(st["villagers"][:1]) if (held_gone and not held_back) else set()
                        if back_one:
                            lost |= set(st["swept_colonists"][1:])
                        st["gone"] = set(i for i in st["gone"] if i in lost)
                    st["pending"] = 0
                    st["returned"] = True
                elif st["returned"]:
                    st["stayed"] = True             # the row's read after its stay wait
                    # HARNESS_REPAIR_CAUSE_4D2C5B87_3 (testq J20261124T075639Z-b97376, live): Seraph, a staged throwaway
                    # the current had NOT carried off, took a river Bruise 15 ticks into this stay wait. The stay wait is
                    # the same hazard on the same staged pawns, so it carries the same declaration (or the clock stops).
                    import clockgate
                    sid = int(st["spawned"][-1][1:]) if st["spawned"] else -1
                    st["stay_label"] = clockgate.expected_stop_label(
                        {"state": "stopped", "stopBy": {"kind": "hurt", "severity": "damage", "subjectId": sid,
                                                        "detail": "health 1 -> 0.94; newest hediff Bruise/Arm age 45"},
                         "triggers": []})
                    st["stay_label_other"] = clockgate.expected_stop_label(
                        {"state": "stopped", "stopBy": {"kind": "hurt", "severity": "damage", "subjectId": 99999,
                                                        "detail": "health 1 -> 0.94; newest hediff Bruise/Arm age 45"},
                         "triggers": []})
                    if held_escapes and st["villagers"]:
                        st["gone"].add(st["villagers"][0])
                elif wash and st["spawned"] and st["ticks"] >= 1:
                    st["pending"] = before + 1
                    st["swept_colonists"] = [i for i in st["spawned"] if i not in st["villagers"]][:wash_n]
                    st["gone"].update(st["swept_colonists"])
                    if held_gone and st["villagers"]:
                        st["gone"].add(st["villagers"][0])
                return {"success": True, "result": "SWEPT pending=%d" % st["pending"]}
            if tl == "jawa/pawn_set_guest_status":
                pid = p.get("pawn")
                was = held_status if (st["returned"] and pid == (st["villagers"] or [None])[0]) else (
                    p.get("guestStatus") if st["returned"] else "Guest")
                return {"success": True, "guestStatusBefore": was}
            if tl == "jawa/map_info":
                return {"success": True, "sizeX": 50, "sizeZ": 40}
            if tl == "jawa/get_terrain_batch":
                # edge_water "sea": the r7 tile 60145 shape, moving water on its inflow (north) edge only and the sea
                # along the south edge (TESTENV_RIVERSITE_HARDEN_RIVER_ENDS_AT_SEA)
                if edge_water == "sea":
                    return {"success": True, "ops": "WaterMovingShallow:20,39,5,1;WaterOceanShallow:0,0,50,1"}
                return {"success": True, "ops": "WaterMovingChestDeep:20,0,5,1;WaterMovingShallow:0,10,1,4;Soil:30,39,5,1"
                        if edge_water else "Soil:0,0,50,1"}
            if tl == "jawa/spawn_pawn":
                pid = "P%d" % len(st["spawned"])
                st["spawned"].append(pid)
                if p.get("kindDef") == "Villager":
                    st["villagers"].append(pid)
                st["ticks"] += 1          # stands in for wait_ticks (a no-op in _ext_run)
                return {"success": True, "pawns": [{"id": pid}]}
            if tl == "jawa/list_pawns":
                if blind_list:          # an unanswered list must not read as "every staged pawn left the map"
                    return {"success": False, "message": "MOCK: no list"}
                return {"success": True, "pawns": [{"id": i} for i in st["spawned"] if i not in st["gone"]]}
            if tl == "jawa/pawn_get":
                pid = p.get("pawn")
                fac = "TradersGuild" if (turns_npc and st["returned"]) else "PlayerColony"
                return {"success": True, "pawns": [{"thingId": "Human%s" % pid, "thingIdNumber": pid, "name": "N " + pid,
                                                    "kindDef": "Colonist", "faction": fac}]}
            return {"success": True}
        return run(RIV, "swept", h).get("returns_home"), st
    for kw, want in (({}, "PASS"), ({"before": 2}, "PASS"), ({"wash": False}, "UNMEASURED"),
                     ({"edge_water": False}, "UNMEASURED"), ({"comes_back": False}, "FAIL"), ({"turns_npc": True}, "FAIL"),
                     ({"held_gone": True}, "PASS"), ({"held_gone": True, "held_back": False}, "FAIL"),
                     ({"held_gone": True, "held_status": "Guest"}, "FAIL"),
                     ({"held_gone": True, "held_escapes": True}, "FAIL"), ({"held_escapes": True}, "PASS"),
                     ({"blind_list": True}, "UNMEASURED"), ({"wash_n": 2}, "PASS"),
                     ({"wash_n": 2, "back_one": True}, "FAIL")):
        got, st = swept(**kw)
        if got != want:
            out.append("returns_home %s: %s, want %s" % (kw, got, want))
    got, st = swept(edge_water="sea")
    if got != "UNMEASURED" or st["spawned"] or st["ticks"]:
        out.append("returns_home on a river that ends in the sea (one moving edge) must be UNMEASURED up front, staging "
                   "nobody and waiting no ticks: %s, staged %s" % (got, st["spawned"]))
    got, st = swept(held_gone=True)
    if not st["stayed"]:
        out.append("returns_home must re-read the map after a %d-tick stay when a prisoner came back" % RIV.PRISONER_STAY_TICKS)
    if not (st.get("stay_label") or "").startswith("swept bruise") or st.get("stay_label_other"):
        out.append("returns_home must declare a river Bruise on ITS staged pawns (only) during the %d-tick prisoner stay "
                   "(HARNESS_REPAIR_CAUSE_4D2C5B87_3): own %r, other pawn %r"
                   % (RIV.PRISONER_STAY_TICKS, st.get("stay_label"), st.get("stay_label_other")))
    got, st = swept()
    if not st["spawned"] or len(st["spawned"]) > 12:
        out.append("returns_home staged %d colonists (want 1..12)" % len(st["spawned"]))
    # TESTENV_SWEPT_BRUISE_HARDEN_OWN_HAZARD: while the row waits on the current, a Bruise on ITS staged pawn is a declared
    # disturbance (clockgate resumes past it); another pawn's bruise, or another harm, is not; after the row nothing is
    import clockgate
    seen = {}

    def bruise_game(tl, p):
        if tl == "jawa/spawn_pawn":                  # every staged throwaway is Human460400 (thingIDNumber 460400)
            seen.setdefault("spawned", [])
            return {"success": True, "pawns": [{"id": "Human460400"}]}
        if tl == "jawa/static_call" and p.get("method") == "ProofSwept" and p.get("args") == "read" and "spawned" in seen:
            def trig(sid, hed):
                return {"state": "stopped", "stopBy": {"kind": "hurt", "severity": "damage", "subjectId": sid,
                        "detail": "health 1 -> 0.95; newest hediff %s/Torso age 30" % hed},
                        "triggers": [{"kind": "hurt", "severity": "damage", "subjectId": sid,
                                      "detail": "health 1 -> 0.95; newest hediff %s/Torso age 30" % hed}]}
            seen["own_bruise"] = clockgate.expected_stop_label(trig(460400, "Bruise"))
            seen["other_pawn"] = clockgate.expected_stop_label(trig(999, "Bruise"))
            seen["other_hediff"] = clockgate.expected_stop_label(trig(460400, "Burn"))
            seen.setdefault("spawned", []).append("x")
            return {"success": True, "result": "SWEPT pending=1"}
        if tl == "jawa/static_call" and p.get("method") == "ProofSwept":
            return {"success": True, "result": "SWEPT pending=0"}
        if tl == "jawa/map_info":
            return {"success": True, "sizeX": 50, "sizeZ": 40}
        if tl == "jawa/get_terrain_batch":             # inflow south, outflow east: a site with a downstream edge
            return {"success": True, "ops": "WaterMovingChestDeep:20,0,5,1;WaterMovingShallow:49,10,1,4"}
        if tl == "jawa/list_pawns":
            return {"success": True, "pawns": []}
        if tl == "jawa/pawn_get":
            return {"success": True, "pawns": [{"thingId": "Human460400", "thingIdNumber": 460400, "faction": "PlayerColony"}]}
        return {"success": True}
    run(RIV, "swept", bruise_game)
    if not (seen.get("own_bruise") or "").startswith("swept bruise") or seen.get("other_pawn") or seen.get("other_hediff"):
        out.append("returns_home must declare ONLY a Bruise on its own staged pawn during the wait: %s" % seen)
    if clockgate.EXPECTED:
        out.append("returns_home left its expected disturbance active after the row: %s" % clockgate.EXPECTED)
    terr = dict([((x, 0), "WaterMovingShallow") for x in range(10, 30)] + [((49, z), "WaterMovingChestDeep") for z in range(5, 9)])
    cells = RIV.edge_river_cells(terr, (50, 40))
    if not any(c[0] == 49 for c in cells[:2]) or any(not (c[1] == 0 or c[0] == 49) for c in cells):
        out.append("edge_river_cells must interleave both runs and stay on the edge: %s" % cells)

    # placer (FW_RIVER_SITE_DIAGNOSE_NOBODY_SWEPT_AWAY): SelfCheck pans once at a 5-11% hit chance after the washes
    # drained the stock, so pan=nothing was the expected answer. The row now raises yield + stock for its tries,
    # restores both, and reads the draw off the stock book. `pans` = SelfCheck's pan per try; `book_ok` = the book
    # moves by the pan; `readable` = the settings read answers.
    def placer(pans, book_ok=True, readable=True):
        st = {"try": -1, "panned": 0, "stock": 50.0, "sets": {"panningYieldMultiplier": "1", "placerStockPercent": "2"}}

        def h(tl, p):
            if tl == "jawa/mod_settings_field":
                return {"success": True, "value": st["sets"].get(p.get("field"))} if readable else {"success": False}
            if p.get("args") == "selfcheck":
                st["try"] += 1
                pan = pans[min(st["try"], len(pans) - 1)]
                m = re.match(r"pan=(\w+)x(\d+)$", pan)
                if m and book_ok:
                    st["panned"] += int(m.group(2))
                    st["stock"] -= int(m.group(2))
                after = st["stock"] + (int(m.group(2)) if m and book_ok else 0)
                return {"success": True, "result": "site=1,1 rot=0 poolCount=3 lane=1 before=60.0 after=%.1f got=3 "
                        "drawMatches=True inPool=True off=sluice=off pan=%s washes=" % (after, pan)}
            return {"success": True, "result": "PLACER stock=%.1f cap=56.0 sluiced=0 panned=%d refills=1 pool=Jade:3,"
                    % (st["stock"], st["panned"])}
        return run(RIV, "placer", h), st
    for pans, kw, want in ((["pan=nothing"] * 3 + ["pan=RM_Goldx3"], {}, "PASS"),
                           (["pan=nothing"], {}, "FAIL"),                  # 8 rolls at >=50% all nothing: a reading
                           (["pan=stockspent"], {}, "UNMEASURED"), (["pan=noroom"], {}, "UNMEASURED"),
                           (["pan=nothing", "pan=stockspent"], {}, "UNMEASURED"),
                           (["pan=off"], {}, "FAIL"), (["pan=RM_Goldx0"], {}, "FAIL"),
                           (["pan=RM_Goldx3"], {"book_ok": False}, "FAIL"), (["pan=RM_Goldx3"], {"readable": False}, "UNMEASURED")):
        got, st = placer(pans, **kw)
        if got.get("panning_draws_stock") != want:
            out.append("panning_draws_stock on %s %s: %s, want %s" % (pans, kw, got.get("panning_draws_stock"), want))
    # panning_job_colonist_stays (GOLD_PANNING_PROVE_THE_COLONIST_STAYS): the REAL job via jobstart / jobread / jobclean.
    # `job` overrides the scripted watch; `finish_at` = the read (1000-tick chunks) on which the session has ended.
    def pan_job(job=None, start=None, finish_at=6, unmeasured_start=None):
        st = {"reads": 0, "cleaned": 0, "panned": 0, "sets": {"panningYieldMultiplier": "1", "placerStockPercent": "2"}}
        sv = {"pawn": "Ana", "spot": "10,12", "dist": "4.0", "mining": "6", "ticksWanted": "5000",
              "shouldSkip": "False", "hasJob": "True", "started": "True"}
        sv.update(start or {})
        done = {"curJob": "RM_PanForPlacerJob", "onSpotNow": "True", "panTicks": "5000", "onSpot": "5000",
                "offSpot": "0", "sessions": "1", "result": "pan=RM_Goldx2", "fell": "2.00", "bookPanned": "2",
                "ends": "Succeeded"}
        done.update(job or {})
        going = dict(done, sessions="0", result="none", fell="NaN", bookPanned="-1", ends="-",
                     panTicks="1000", onSpot="1000")

        def h(tl, p):
            if tl == "jawa/mod_settings_field":
                return {"success": True, "value": st["sets"].get(p.get("field"))}
            a = p.get("args")
            tail = " | PLACER stock=56.0 cap=56.0 sluiced=0 panned=0 refills=1 pool=Jade:3,"
            if a == "jobstart":
                if unmeasured_start:
                    return {"success": True, "result": unmeasured_start}
                return {"success": True, "result": "jobstart " + " ".join("%s=%s" % kv for kv in sv.items()) + tail}
            if a == "jobread":
                st["reads"] += 1
                w = done if st["reads"] >= finish_at else going
                return {"success": True, "result": "jobread " + " ".join("%s=%s" % kv for kv in w.items()) + tail}
            if a == "jobclean":
                st["cleaned"] += 1
                return {"success": True, "result": "jobclean removed=1" + tail}
            if a == "selfcheck":                # a passing forced pan, so this row is not read as downstream of a FAIL
                st["panned"] += 3
                return {"success": True, "result": "site=1,1 rot=0 poolCount=3 lane=1 before=60.0 after=%.1f got=3 "
                        "drawMatches=True inPool=True off=sluice=off pan=pan=RM_Goldx3 washes=" % (53.0 - st["panned"])}
            return {"success": True, "result": "PLACER stock=%.1f cap=56.0 sluiced=0 panned=%d refills=1 pool=Jade:3,"
                    % (50.0 - st["panned"], st["panned"])}
        keep = []
        got = _ext_run(RIV, "placer", h, keep=keep).get("panning_job_colonist_stays")
        st["why"] = [(c.name, c.verdict, c.detail) for c in keep if c.verdict != "PASS"]
        return got, st
    for kw, want, cleaned in (({}, "PASS", 1),
                              ({"job": {"result": "pan=nothing", "fell": "0.00", "bookPanned": "0"}}, "PASS", 1),
                              ({"finish_at": 99}, "FAIL", 1),                                  # never finished
                              ({"job": {"ends": "InterruptForced", "sessions": "0", "panTicks": "2100",
                                        "onSpot": "2100"}}, "FAIL", 1),                        # pulled away mid-session
                              ({"job": {"ends": "Succeeded,Incompletable"}}, "FAIL", 1),      # ended twice
                              ({"job": {"offSpot": "40", "onSpot": "4960"}}, "FAIL", 1),       # stepped off the bank
                              ({"job": {"panTicks": "1200", "onSpot": "1200"}}, "FAIL", 1),    # session cut short
                              ({"job": {"sessions": "2"}}, "FAIL", 1),
                              ({"job": {"bookPanned": "0"}}, "FAIL", 1),                       # book disagrees
                              ({"job": {"fell": "0.00"}}, "FAIL", 1),                          # stock did not fall
                              ({"job": {"fell": "NaN"}}, "UNMEASURED", 1),                     # no book: never a pass
                              ({"job": {"result": "pan=off"}}, "FAIL", 1),
                              ({"job": {"result": "pan=stockspent"}}, "UNMEASURED", 1),
                              ({"start": {"hasJob": "False", "started": "False"}}, "FAIL", 1),  # WorkGiver offered none
                              ({"start": {"started": "False"}}, "FAIL", 1),
                              ({"unmeasured_start": "UNMEASURED: no free colonist able to mine"}, "UNMEASURED", 0)):
        got, st = pan_job(**kw)
        if got != want or st["cleaned"] != cleaned:
            out.append("panning_job_colonist_stays on %s: %s (cleaned %d), want %s (cleaned %d): %s"
                       % (kw, got, st["cleaned"], want, cleaned, st["why"]))
    # flood_refill (PLACER_STOCK_PROVE_FLOOD_REFILL): one "floodpair" reading, a real flood edge with the setting on, then off
    good = {"flood": "True", "on_refilled": "True", "on_refills": "+1", "on_stock": "56.0",
            "off_refilled": "False", "off_refills": "+0", "off_stock": "0.0", "cap": "56.0"}

    def flood_run(over=None, raw=None):
        kv = dict(good, **(over or {}))
        line = raw if raw is not None else "FLOODPAIR " + " ".join("%s=%s" % i for i in kv.items()) + " at=(3,0,4) | PLACER stock=9.0"

        def h(tl, p):
            if tl == "jawa/mod_settings_field":
                return {"success": True, "value": "1"}
            if p.get("args") == "floodpair":
                return {"success": True, "result": line}
            if p.get("args") == "selfcheck":
                return {"success": True, "result": "site=1,1 rot=0 poolCount=3 lane=1 before=60.0 after=53.0 got=3 "
                        "drawMatches=True inPool=True off=sluice=off pan=pan=RM_Goldx3 washes="}
            return {"success": True, "result": "PLACER stock=50.0 cap=56.0 sluiced=0 panned=3 refills=1 pool=Jade:3,"}
        return run(RIV, "placer_flood", h).get("flood_refill")
    for over, raw, want in ((None, None, "PASS"),
                            ({"off_refilled": "True", "off_refills": "+1", "off_stock": "56.0"}, None, "FAIL"),  # setting ignored
                            ({"on_refilled": "False", "on_refills": "+0", "on_stock": "0.0"}, None, "FAIL"),    # edge never fires
                            ({"on_refills": "+2"}, None, "FAIL"),                                                 # refilled twice
                            ({"on_stock": "30.0"}, None, "FAIL"),                                                 # not to the cap
                            ({"flood": "False"}, None, "UNMEASURED"), ({"cap": "0.0", "on_stock": "0.0"}, None, "UNMEASURED"),
                            (None, "UNMEASURED: no SeasonalFlood def (Odyssey) | PLACER stock=9.0", "UNMEASURED"),
                            (None, "FLOODPAIR flood=True | PLACER stock=9.0", "UNMEASURED")):
        got = flood_run(over, raw)
        if got != want:
            out.append("flood_refill on %s %s: %s, want %s" % (over, raw, got, want))
    return out


if __name__ == "__main__":
    sys.exit(main())
