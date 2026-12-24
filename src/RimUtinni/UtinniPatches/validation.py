"""validation.py -- modcheck suite for RimUtinni UtinniPatches
(mandrake.rut.patches). list: full (walk doc's own line -- "this mod's
whole purpose is patching third-party defs across ~20 loadAfter mods; the
minimal list cannot exercise it").

THIS MOD IS ENORMOUS (300+ files under Defs/Patches/Textures) and the walk
doc (`design/validation_walks/RimUtinni/UtinniPatches.md`) already itemizes
its own flagship def read-backs in full (## must be true / the walk, steps
1-13) -- this suite does NOT re-walk all ~150 defs as chains, matching
every other suite in this backfill's convention (StructureInjections/
RustChrome/Antiquities/AshkarrWeatherSuite): validation.py chains prove
BEHAVIOR a bridge session can exercise; raw def-existence/log-cleanliness
is that separate walk-doc checklist's own job. What this suite DOES cover
is the mod's actual C# surface -- `Source/AmbientShrineGuardians.cs`,
`Source/GeothermalDensityField.cs`, `Source/PatchOperationSettingGate.cs`,
`Source/UtinniPatchesSettings.cs` -- every
one read whole before writing this, plus a small, representative sample of
the walk doc's own flagship defs (not all ~150).

WHAT THE C# ACTUALLY DOES, and why two of its four mechanisms are
UNCOVERED here rather than faked:

  * `SymbolResolver_Interior_AncientTemple_AmbientDoctrine` (Ambient Shrine
    Guardians) swaps an ancient-temple's mechanoid/fleshbeast/hive guardian
    for a sealed cryptosleep watch, ONLY on 8 named biomes, ONLY during
    real BaseGen map generation of a NEW ancient-temple map. The file's OWN
    header says it outright: "⛔ NOT PROVEN YET. A 0W/0E build proves the
    subclass compiles... it proves NOTHING about this resolver actually
    being picked at map generation... owes a quicktest map on one
    candidate biome... before this may be called done." This suite agrees
    and does not fake that proof: `modcheck.suite.TestContext` has no verb
    that generates a NEW map with a chosen biome (every verb here acts on
    `Find.CurrentMap`, already generated before the chain runs) -- the
    tooling this needs does not exist yet on this bridge.
  * `GenStep_ScatterGeysersDensityField` (Geothermal Density Field) scales
    steam-geyser count by `GeothermalDensityUtility.ComputeDensity` (its
    arithmetic is tested offline by selftest_geothermal_density.py) -- but `ComputeDensity`/
    `CalculateFinalCount` are ONLY ever called from inside real map
    generation too, and neither is exposed by any bridge tool for a direct
    call. Same gap, same reason -- UNCOVERED here, not faked.
  * `PatchOperationSettingGate` (the `utinniWorldIconEnabled` gate on
    `Patches/UtinniWorldIcon.xml`) only ever runs at PATCH-APPLY time,
    which is over long before any bridge session starts (the class's own
    header: "LoadedModManager.LoadAllActiveMods... CreateModClasses()...
    BEFORE LoadModXML()/ApplyPatches()... A settings change therefore
    takes effect on the NEXT game start, not immediately"). Flipping
    `utinniWorldIconEnabled` mid-session via `t.set_setting` changes the
    static field but the def is already built either way -- so this is the
    same "worldgen/boot-time-only toggle" shape StructureInjections'
    `enabled` and RustChrome's `themeEnabled`(false-path) already document,
    and gets the same repo-level (not live) proof: `repo_checks` below
    confirms the XML actually wires `PatchOperationSettingGate` with
    `setting=utinniWorldIconEnabled` and a real `<match>` branch, which is
    everything a live session COULD prove about wiring that already ran.

Still not proven / real gaps:
  1. Ambient Shrine Guardians and Geothermal Density Field: see above --
     both need a "generate a new map with a chosen biome" bridge tool that
     does not exist. Not a smoke-suite gap to paper over; it is this test
     harness's own missing capability.
  2. Walk doc step 6 ("jawa/world_info_get on the frozen Ash'karr worldfile
     ... never a freshly generated world") is NOT what
     `planet_name_patch_on_quicktest_world` below does -- a modcheck
     session's quicktest map necessarily sits on ITS OWN throwaway dev
     world (every suite in this backfill relies on that structurally), not
     the frozen campaign save. This chain proves the `NamerWorld`
     `rulesStrings` patch (walk step 5's def content) actually renames
     WHATEVER world gets generated, which is a stronger live claim than a
     def read-back but still not step 6's specific ask. Confirming the
     FROZEN save's own world.name is a full-campaign-load check, out of
     this suite's quicktest shape (see `rimworld-debug-testing` skill: a
     quicktest is not evidence about the real campaign).
  3. The Conditional-guarded third-party reflavors (`GalacticEmpire_Campaign.xml`,
     `ForgottenArsenal.xml`, and every other `MayRequire`-guarded patch
     among the ~150 in `Patches/`) are NOT swept here -- whether
     `Neronix17.OuterRim.GalacticEmpire` etc. are actually active on
     whatever "full" list a given run uses is itself runtime-variable, and
     auditing every soft-dependent patch's both branches is the walk doc's
     own job (steps 8-9), not duplicated as ~20 more chains here.
"""
import os
import re

from modcheck import Suite, ExpectationFailed, RowDone

suite = Suite("UtinniPatches")
suite.toggles = ["ambientShrineDoctrineEnabled", "geothermalDensityFieldEnabled",
                 "utinniWorldIconEnabled", "holyFlameActEnabled", "mindstoneGalleryEnabled",
                 "zersiumForgeEnabled", "phrikiteDesertEnabled"]

_MOD_DIR = os.path.dirname(os.path.abspath(__file__))
_WORLDICON_PATCH = os.path.join(_MOD_DIR, "Patches", "UtinniWorldIcon.xml")


def _live(t):
    """Distinguishes a real chain run from the offline declaration probe --
    same idiom as AshkarrWeatherSuite/validation.py."""
    return t.session is not None and not t.upstream_failed


@suite.chain("repo_checks")
def repo_checks(t):
    """Pure repo checks against the XML/Defs text itself -- no bridge call,
    runs even under the offline declaration probe. Covers the two
    boot/patch-time-only mechanisms (module docstring) that a live session
    cannot re-observe after the fact."""
    t.clear_area(size=8)

    with t.component("world_icon_gate_wired_correctly", beyond_toggle=True):
        with open(_WORLDICON_PATCH, "r", encoding="utf-8") as f:
            xml = f.read()
        if 'Class="RimMandrake.Utinni.UtinniPatches.PatchOperationSettingGate"' not in xml:
            raise ExpectationFailed(
                "UtinniWorldIcon.xml no longer wires PatchOperationSettingGate")
        if "<setting>utinniWorldIconEnabled</setting>" not in xml:
            raise ExpectationFailed(
                "UtinniWorldIcon.xml's PatchOperationSettingGate is missing "
                "<setting>utinniWorldIconEnabled</setting> -- PatchOperationSettingGate.ApplyWorker "
                "only recognises that exact string (named-switch, not reflection, by design)")
        if "<match" not in xml:
            raise ExpectationFailed(
                "UtinniWorldIcon.xml's gate has no <match> branch -- nothing would "
                "apply even with the setting on")


def naboo_fish_checks():
    """NABOO_FISH_TO_TWILIGHT_1 (offline, XML parsed): mee/faa are off the Scald and on the Twilight
    Sea as floor residents (wildAnimals node names, no <li>) with their catches in fishTypes.
    Live spawn/catch is UNMEASURED here (needs the seabed floor generator; SEABED_PER_SEA_FLOORS_1)."""
    import xml.etree.ElementTree as ET
    bad = []
    pdir = os.path.join(_MOD_DIR, "Patches")

    def ops(fn):
        return ET.parse(os.path.join(pdir, fn)).getroot().findall("Operation")

    def added(fn, biome, sub):
        out = []
        for op in ops(fn):
            for o in [op] + list(op.iter("match")):
                xp = o.findtext("xpath") or ""
                if 'defName="%s"]/%s' % (biome, sub) in xp.replace("Defs/", "/Defs/", 1) or xp.endswith('"%s"]/%s' % (biome, sub)):
                    v = o.find("value")
                    if v is not None:
                        out += [(c.tag, c.text) for c in v]
        return out

    # Owner, Scald sheet 2026-10-05: the sando aqua monster left the Scald too, so the Scald's
    # Utinni wildAnimals patch is gone; nothing Star Wars may ride onto RM_TheScald any more.
    if os.path.exists(os.path.join(pdir, "WildAnimals_TheScald.xml")):
        bad.append("WildAnimals_TheScald.xml is back (the Scald carries no Star Wars resident)")
    tw = dict(added("WildAnimals_TwilightSea.xml", "RM_TwilightSea", "wildAnimals"))
    for n in ("RSW_Mee", "RSW_Faa", "RSW_SandoAquaMonster", "RSW_ColoClawFish"):
        if n not in tw:
            bad.append("%s missing from RM_TwilightSea wildAnimals" % n)
    # only a <li> inside a <value> discards a roster entry; <mods><li> is FindMod's own syntax
    if any(True for op in ops("WildAnimals_TwilightSea.xml") for v in op.iter("value") for _ in v.iter("li")):
        bad.append("<li> in WildAnimals_TwilightSea.xml (discards the entry)")
    c1 = dict(added("WildAnimals_TwilightSea.xml", "RM_TwilightSea", "fishTypes/saltwater_Common"))
    c2 = dict(added("WildAnimals_TwilightSea.xml", "RM_TwilightSea", "fishTypes/saltwater_Uncommon"))
    if "RSW_MeeCatch" not in c1:
        bad.append("RSW_MeeCatch not added to Twilight saltwater_Common")
    if "RSW_FaaCatch" not in c2:
        bad.append("RSW_FaaCatch not added to Twilight saltwater_Uncommon")
    return bad


@suite.chain("naboo_fish_in_twilight")
def naboo_fish_in_twilight(t):
    bad = naboo_fish_checks()
    if bad:
        raise ExpectationFailed("; ".join(bad))


@suite.chain("planet_name_patch_on_quicktest_world")
def planet_name_patch_on_quicktest_world(t):
    """`JawaWorld_Name.xml` replaces RulePackDef `NamerWorld`'s
    `rulesStrings` unconditionally (walk doc bullet 2) -- this proves the
    LIVE EFFECT on whatever world this modcheck session's own quicktest map
    sits on, not the frozen campaign save (module docstring gap #2: that is
    a full-campaign-load check, out of a quicktest's scope per the
    `rimworld-debug-testing` skill)."""
    with t.component("namer_world_patch_renames_the_live_world", beyond_toggle=True):
        r = t.bridge_call("jawa/world_info_get")
        if _live(t):
            info = (r or {}).get("info") or {}
            name = info.get("name")
            if name != "Ash'karr":
                raise ExpectationFailed(
                    "jawa/world_info_get's world name is %r, expected exactly "
                    "\"Ash'karr\" (U+0027 apostrophe) from JawaWorld_Name.xml's "
                    "unconditional NamerWorld patch: %r" % (name, r))


@suite.chain("mindstone_gallery")
def mindstone_gallery(t):
    """LANTERNDEEPS_MINDSTONE_GALLERY_BUILD_1: run on a LANTERN DEEP map that has a Shard-mind. The gallery
    placement threads mindstone veins into the rock face around it. Not proven here: that a freshly generated
    Deep carries it (the genSteps patch) -- enter a new Deep and count RUT_MindstoneVein; and that mining one
    yields RUT_Mindstone (vanilla mineableThing)."""
    with t.component("mindstone_defs_loaded", beyond_toggle=True):
        for d in ("ThingDef/RUT_Mindstone", "ThingDef/RUT_MindstoneVein", "GenStepDef/RUT_LanternDeepMindstoneGallery"):
            r = t.bridge_call("jawa/get_defs", defs=d)
            if t._guard() and (not r or not r.get("success") or r.get("foundCount") != 1):
                raise ExpectationFailed("def did not load: %s -> %r" % (d, r))
    with t.component("gallery_veins_placed", toggle="mindstoneGalleryEnabled"):
        r = t.bridge_call("jawa/static_call", type="RimMandrake.Utinni.UtinniPatches.RUT_MindstoneGalleryProof",
                          method="ProofGallery", args="")
        res = str((r or {}).get("result", ""))
        if t._guard() and (not res.startswith("veins=") or res.startswith("veins=0")):
            raise ExpectationFailed("no mindstone veins placed: %r" % (r,))


# ---- UTINNIPATCHES_COVERAGE_GAPS_1 static bars (no bridge) -------------------------------------------------
_GATE_CLASS = "RimMandrake.Utinni.UtinniPatches.PatchOperationSettingGate"
_CORE_DEFS = "/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/Data/Core/Defs"


def setting_gate_problems(mod_dir=None):
    """(problems, gates_seen). Every PatchOperationSettingGate in Patches/ (any depth) names a <setting> the
    C# switch handles (an unknown name logs Log.Error and returns false = a red 'Patch operation failed'),
    carries a match or nomatch branch, and the case reads a public static bool on UtinniPatchesSettings
    that ExposeData Scribes under the same key (else the toggle never persists)."""
    import re
    import xml.etree.ElementTree as ET
    mod_dir = mod_dir or _MOD_DIR
    src = open(os.path.join(mod_dir, "Source", "PatchOperationSettingGate.cs"), encoding="utf-8").read()
    cases = dict(re.findall(r'case\s+"(\w+)"\s*:\s*on\s*=\s*UtinniPatchesSettings\.(\w+)\s*;', src))
    st = open(os.path.join(mod_dir, "Source", "UtinniPatchesSettings.cs"), encoding="utf-8").read()
    bad, seen = [], 0
    if not cases:
        return ["blind parse: no switch cases read from PatchOperationSettingGate.cs"], 0
    for root, _d, files in os.walk(os.path.join(mod_dir, "Patches")):
        for fn in sorted(files):
            if not fn.endswith(".xml"):
                continue
            p = os.path.join(root, fn)
            for el in ET.parse(p).getroot().iter():
                if el.get("Class") != _GATE_CLASS:
                    continue
                seen += 1
                s = (el.findtext("setting") or "").strip()
                where = "%s gate '%s'" % (fn, s)
                if s not in cases:
                    bad.append("%s: not a case of the C# switch (red 'unknown setting' + patch failed)" % where)
                    continue
                if el.find("match") is None and el.find("nomatch") is None:
                    bad.append("%s: no match/nomatch branch -- gates nothing" % where)
                field = cases[s]
                if not re.search(r"public\s+static\s+bool\s+%s\b" % field, st):
                    bad.append("%s: UtinniPatchesSettings.%s is not a public static bool" % (where, field))
                if not re.search(r'Scribe_Values\.Look\(ref\s+%s\s*,\s*"%s"' % (field, field), st):
                    bad.append("%s: %s is not Scribed under its own key -- the toggle never persists" % (where, field))
    if seen == 0:
        bad.append("blind parse: no PatchOperationSettingGate found under Patches/")
    return bad, seen


def infestation_ban_problems(core_defs=_CORE_DEFS, mod_dir=None):
    """None if Core is unreachable (UNMEASURED), else problems. The planet-wide ban is a bare
    PatchOperationReplace on Core IncidentDef Infestation/baseChance: Core must still carry that node (a
    Replace that matches nothing logs red), must not carry baseChanceWithRoyalty (which would win over
    baseChance), and our value must be 0 with no other src patch touching that incident's chance."""
    import glob
    import xml.etree.ElementTree as ET
    mod_dir = mod_dir or _MOD_DIR
    if not os.path.isdir(core_defs):
        return None
    inc = None
    for p in glob.glob(os.path.join(core_defs, "**", "*.xml"), recursive=True):
        try:
            r = ET.parse(p).getroot()
        except ET.ParseError:
            continue
        for d in r.findall("IncidentDef"):
            if (d.findtext("defName") or "").strip() == "Infestation":
                inc = d
    bad = []
    if inc is None:
        return ["sanity: Core IncidentDef Infestation not found under %s" % core_defs]
    if inc.find("baseChance") is None:
        bad.append("Core Infestation has no <baseChance>: the Replace matches nothing (red patch error)")
    if inc.find("baseChanceWithRoyalty") is not None:
        bad.append("Core Infestation now carries baseChanceWithRoyalty: zeroing baseChance no longer bans it")
    ops = ET.parse(os.path.join(mod_dir, "Patches", "Infestation_PlanetwideBan.xml")).getroot().findall("Operation")
    vals = [(o.get("Class"), o.findtext("xpath"), o.findtext("value/baseChance")) for o in ops]
    if vals != [("PatchOperationReplace", 'Defs/IncidentDef[defName="Infestation"]/baseChance', "0")]:
        bad.append("Infestation_PlanetwideBan.xml is not the single Replace baseChance=0: %r" % (vals,))
    src_root = os.path.abspath(os.path.join(mod_dir, "..", ".."))
    for p in glob.glob(os.path.join(src_root, "**", "Patches", "**", "*.xml"), recursive=True):
        if os.path.basename(p) == "Infestation_PlanetwideBan.xml":
            continue
        txt = open(p, encoding="utf-8", errors="replace").read()
        if 'IncidentDef[defName="Infestation"]' in txt:
            bad.append("another patch touches Core Infestation: %s" % os.path.relpath(p, src_root))
    return bad


# ---- UTINNIPATCHES_COVERAGE_GAPS_1 (offline half, round 41) -----------------------------------------------------
# Every non-held, non-inactive def this mod ships is IN the load-14 def dump and carries the label its XML authors.
# (The greatbole ladder chain moved to src/RimMandrake/Greentide/validation.py with its comp, GREENTIDE_BASE_PORT_BUILD_1.)
import json as _json


def held_globs(hold_file=None):
    """Globs of UtinniPatches/... paths in src/DEPLOY_HOLD.txt (undeployed ON PURPOSE, so absent from any dump)."""
    hold_file = hold_file or os.path.join(_MOD_DIR, "..", "..", "DEPLOY_HOLD.txt")
    out = []
    for ln in open(hold_file, encoding="utf-8"):
        body = ln.split("#", 1)[0].strip()
        if body.startswith("UtinniPatches/"):
            out.append(body[len("UtinniPatches/"):])
    return out


def shipped_def_rows(mod_dir=None):
    """[(defType, defName, label-or-None, guard-pkgs, relpath)] for every non-abstract top-level def under Defs/."""
    import fnmatch  # noqa: F401
    import xml.etree.ElementTree as ET
    from modcheck import shipped_defs as SD
    mod_dir = mod_dir or _MOD_DIR
    out = []
    for root, dirs, files in os.walk(os.path.join(mod_dir, "Defs")):
        dirs.sort()
        for fn in sorted(files):
            if not fn.endswith(".xml"):
                continue
            rel = os.path.relpath(os.path.join(root, fn), mod_dir).replace(os.sep, "/")
            for el in ET.parse(os.path.join(root, fn)).getroot():
                if not isinstance(el.tag, str) or el.get("Abstract", "").lower() == "true":
                    continue
                name = (el.findtext("defName") or "").strip()
                if name:
                    g = SD.guard_of(el)
                    pk = [x for x in g.replace("anyof:", "").replace(";", ",").split(",") if x]
                    out.append((el.tag, name, (el.findtext("label") or "").strip() or None, pk, rel, g.startswith("anyof:") or ";anyof:" in g))
    return out


def dump_presence_findings(rows_defs, dump_by_type, active_pkgs, held, changed_after_dump=None):
    """(checked, skipped dict, findings). A def is LOST when it is not held, its type is dumped, every non-DLC guard
    package is active (an anyOf guard needs one), and it is absent from the dump. Label drift is a finding too.
    A def absent from the dump, or carrying a different label, whose file was last committed AFTER the dump was captured is skipped ("changed after dump"):
    the dump cannot show what was added or re-gated since (e.g. a guard repointed to the host package after capture)."""
    import fnmatch
    checked, skipped, bad = 0, {"held": 0, "guard inactive": 0, "type not dumped": 0, "changed after dump": 0}, []
    for ty, name, label, pk, rel, is_any in rows_defs:
        if any(fnmatch.fnmatch(rel, g) for g in held):
            skipped["held"] += 1
            continue
        d = dump_by_type.get(ty)
        if d is None:
            skipped["type not dumped"] += 1
            continue
        satisfied = (any(p in active_pkgs for p in pk) if is_any else all(p in active_pkgs for p in pk)) if pk else True
        if not satisfied:
            skipped["guard inactive"] += 1
            continue
        checked += 1
        row = d.get(name)
        if row is None and changed_after_dump is not None and changed_after_dump(rel):
            checked -= 1
            skipped["changed after dump"] += 1
        elif row is None:
            bad.append("%s %s (%s) is not in the dump" % (ty, name, rel))
        elif label is not None and str(row.get("label")) != label and changed_after_dump is not None and changed_after_dump(rel):
            checked -= 1
            skipped["changed after dump"] += 1
        elif label is not None and str(row.get("label")) != label:
            bad.append("%s %s label %r in the dump, %r in the XML" % (ty, name, row.get("label"), label))
    return checked, skipped, bad


def changed_after_dump(base):
    """Predicate rel -> True when the def file's last commit is newer than the dump's capturedUtc (git, run in the mod dir)."""
    import datetime
    import subprocess
    cap = _json.load(open(os.path.join(base, "manifest.json"))).get("capturedUtc")
    cap_ts = datetime.datetime.strptime(cap, "%Y-%m-%dT%H-%M-%SZ" if "-" in cap[11:] else "%Y-%m-%dT%H:%M:%SZ").replace(
        tzinfo=datetime.timezone.utc).timestamp()

    def pred(rel):
        out = subprocess.run(["git", "log", "-1", "--format=%ct", "--", rel], cwd=_MOD_DIR, capture_output=True, text=True).stdout.strip()
        return bool(out) and int(out) > cap_ts
    return pred


def _dump_inputs():
    import game_paths as GP
    base = GP.DEF_DUMP
    man = _json.load(open(os.path.join(base, "manifest.json")))
    active = set((m.get("packageId") or "").lower() for m in man.get("mods", []))
    return base, active


def _dump_types(base, wanted):
    out = {}
    for ty in wanted:
        p = os.path.join(base, "defs", ty + ".json")
        out[ty] = dict((r["defName"], r) for r in _json.load(open(p))["defs"]) if os.path.isfile(p) else None
    return out




@suite.chain("defs_vs_dump_static")
def defs_vs_dump_static(t):
    """Offline: the ~430 defs this mod ships are in the load-14 def dump (held / guard-inactive ones named, not passed) and
    carry their XML label. UNMEASURED without a readable dump."""
    with t.component("shipped_defs_are_in_the_dump_with_their_labels", beyond_toggle=True):
        try:
            base, active = _dump_inputs()
            rows_defs = shipped_def_rows()
            dump = _dump_types(base, sorted(set(r[0] for r in rows_defs)))
        except Exception as e:
            t.upstream_failed = True
            t.upstream_reason = "UNMEASURED: no readable def dump (%s)" % e
            return
        held = held_globs()
        if len(rows_defs) < 300 or len(held) < 5 or "mandrake.rut.patches" not in active or not dump.get("ThingDef"):
            raise ExpectationFailed("blind parse: %d defs, %d hold globs, patches mod active=%s" % (len(rows_defs), len(held), "mandrake.rut.patches" in active))
        checked, skipped, bad = dump_presence_findings(rows_defs, dump, active, held, changed_after_dump(base))
        if checked < 300:
            raise ExpectationFailed("only %d defs were checkable (skipped %s)" % (checked, skipped))
        if bad:
            raise ExpectationFailed("%d of %d checked defs lost or drifted (skipped %s): %s" % (len(bad), checked, skipped, "; ".join(bad[:5])))





@suite.chain("settings_gates_static")
def settings_gates_static(t):
    """Static: settings-gated patch ops (PatchOperationSettingGate) all name a handled, Scribed toggle."""
    with t.component("every_setting_gate_names_a_handled_scribed_toggle", beyond_toggle=True):
        bad, seen = setting_gate_problems()
        if bad:
            raise ExpectationFailed("%d gate problem(s) over %d gate(s): %s" % (len(bad), seen, bad))


@suite.chain("infestation_ban_static")
def infestation_ban_static(t):
    """Static: the planet-wide Infestation ban lands on Core's current IncidentDef and is the only hand on it.
    Live readback (get_defs IncidentDef/Infestation baseChance == 0) is the deploy-side bar."""
    with t.component("infestation_ban_lands_on_core_baseChance", beyond_toggle=True):
        bad = infestation_ban_problems()
        if bad is None:
            t._why = "Core Defs unreachable from this machine (%s)" % _CORE_DEFS
            t.upstream_failed = True
            t.upstream_reason = "UNMEASURED: " + t._why
            return
        if bad:
            raise ExpectationFailed("; ".join(bad))


@suite.chain("webwork_egg_market")
def webwork_egg_market(t):
    """Biome card 5 (owner, by card, 2026-10-22): the Hutt Cartel egg black market and the Wildsteam weaver caravan,
    ported from the cut mandrake.rut.shokkweaveeconomy. Static half: selftest_webwork_egg_market.findings() applies the
    two patch files to the real defs and checks the original numbers. Live half: the patched defs as loaded (needs a game on a list with this mod; no live run recorded yet).
    Not proven by either: a caravan actually arriving and rolling its stock (needs a forced trader-caravan incident)."""
    with t.component("egg_market_patches_produce_the_original_defs", beyond_toggle=True):
        import sys
        if _MOD_DIR not in sys.path:
            sys.path.insert(0, _MOD_DIR)
        try:
            import selftest_webwork_egg_market as eggm
        except ImportError as e:   # lxml is not on every interpreter modcheck runs under
            t.upstream_failed = True
            t.upstream_reason = "UNMEASURED: %s" % e
            raise RowDone
        bad = eggm.findings()
        if bad:
            raise ExpectationFailed("; ".join(bad))
    with t.component("egg_market_defs_live_as_patched", beyond_toggle=True):
        # Field reads in the shape Webwork/validation.py measured live (2026-10-03): one deep get_defs row's `fields`.
        want = {"ThingDef/RM_OllathrixEgg": ("tradeability", lambda v: v.strip("[]'\" ") == "All"),
                "FactionDef/RUT_Jawa_HuttCartel": ("caravanTraderKinds", lambda v: "RUT_Caravan_HuttCartel_EggMarket" in v),
                "FactionDef/RUT_Jawa_WildsteamClan": ("caravanTraderKinds", lambda v: "RUT_Caravan_Wildsteam_Weavers" in v),
                "TraderKindDef/RUT_Caravan_Wildsteam_Weavers": ("stockGenerators", lambda v: "RareThrixweave" in v),
                "TraderKindDef/RUT_Caravan_HuttCartel_EggMarket": ("stockGenerators", lambda v: "RareThrixweave" in v)}
        for spec, (field, ok) in want.items():
            r = t.bridge_call("jawa/get_defs", defs=spec, fields=field, deep=True, limit=2)
            if not _live(t):
                return
            rows = (r or {}).get("defs") or []
            if not isinstance(r, dict) or r.get("success") is False or int(r.get("foundCount", 0)) != 1 or not rows:
                raise ExpectationFailed("%s did not load: %s" % (spec, str(r)[:200]))
            f = rows[0].get("fields") or {}
            if field not in f:
                t.upstream_failed = True
                t.upstream_reason = "UNMEASURED: get_defs returned no %s for %s" % (field, spec)
                return
            v = f[field] if isinstance(f[field], str) else repr(f[field])
            if not ok(v):
                raise ExpectationFailed("%s %s live is %s" % (spec, field, v[:200]))


@suite.chain("zersium_forge")
def zersium_forge(t):
    """ZERSIUM_FORGE_BIOME_1: zersium (RSW_Zersium, mandrake.rsw.armoury) is mined only in the Forge. Its ore has
    scatter/deep commonality 0 and its one placement is RUT_ZersiumForgeLumps, registered on Base_Player and gated
    on RM_TheForge plus the zersiumForgeEnabled setting. Live half: run on ANY map; on a Forge map
    the probe must report ore cells > 0, on any other map exactly 0 (the home-biome rule's guard). Not proven
    here: that mining a cell yields RSW_Zersium (vanilla mineableThing), and stated vs placed amounts across seeds."""
    import xml.etree.ElementTree as ET
    armoury = os.path.join(_MOD_DIR, "..", "..", "RimStarWars", "Armoury", "Defs", "ThingDefs", "RSW_Zersium.xml")
    with t.component("zersium_wiring_static", beyond_toggle=True):
        defs = {d.findtext("defName"): d for d in ET.parse(armoury).getroot().findall("ThingDef")}
        ore = defs.get("RSW_MineableZersium")
        if "RSW_Zersium" not in defs or ore is None:
            raise ExpectationFailed("RSW_Zersium / RSW_MineableZersium missing from %s" % armoury)
        b = ore.find("building")
        if b.findtext("mineableThing") != "RSW_Zersium" or b.findtext("mineableScatterCommonality") != "0":
            raise ExpectationFailed("ore must yield RSW_Zersium with scatter commonality 0 (home biome only)")
        if b.findtext("deepCommonality") not in (None, "0"):
            raise ExpectationFailed("ore must have no deep-drill route")
        gs = ET.parse(os.path.join(_MOD_DIR, "Defs", "MapGeneration", "RUT_ZersiumForgeLumps.xml")).getroot().find("GenStepDef/genStep")
        biomes = sorted(li.text for li in gs.find("allowedBiomes"))
        if gs.findtext("forcedDefToScatter") != "RSW_MineableZersium" or biomes != ["RM_TheForge"]:
            raise ExpectationFailed("GenStep must force RSW_MineableZersium on exactly the Forge pair, got %r" % biomes)
        reg = ET.parse(os.path.join(_MOD_DIR, "Patches", "RUT_ZersiumForgeLumps_Register.xml")).getroot()
        if "RUT_ZersiumForgeLumps" not in [li.text for li in reg.iter("li")]:
            raise ExpectationFailed("RUT_ZersiumForgeLumps is not registered on Base_Player")
    with t.component("zersium_min_lumps_guard", beyond_toggle=True):
        # Cause of 3 of 4 empty Forge maps (2026-10-09): vanilla scatter takes ~2 lumps from a few bounded random
        # cell draws and returns on the first miss. Guard: the def states a floor of >=1 lumps and the C# keeps
        # the exhaustive-scan fallback that honours it.
        gs2 = ET.parse(os.path.join(_MOD_DIR, "Defs", "MapGeneration", "RUT_ZersiumForgeLumps.xml")).getroot().find("GenStepDef/genStep")
        ml = gs2.findtext("minLumps")
        if ml is None or int(ml) < 1:
            raise ExpectationFailed("GenStep must declare minLumps >= 1 (got %r)" % ml)
        src = open(os.path.join(_MOD_DIR, "Source", "RUT_GenStep_ZersiumForgeLumps.cs"), encoding="utf-8").read()
        if "minLumps" not in src or "map.AllCells" not in src:
            raise ExpectationFailed("GenStep C# lost the minLumps exhaustive-scan fallback")
    with t.component("zersium_defs_loaded", beyond_toggle=True):
        for d in ("ThingDef/RSW_Zersium", "ThingDef/RSW_MineableZersium", "GenStepDef/RUT_ZersiumForgeLumps"):
            r = t.bridge_call("jawa/get_defs", defs=d)
            if t._guard() and (not r or not r.get("success") or r.get("foundCount") != 1):
                raise ExpectationFailed("def did not load: %s -> %r" % (d, r))
    with t.component("zersium_only_in_forge", toggle="zersiumForgeEnabled"):
        r = t.bridge_call("jawa/static_call", type="RimMandrake.Utinni.UtinniPatches.RUT_ZersiumForgeProof",
                          method="Probe", args="x")
        res = str((r or {}).get("result", ""))
        if t._guard():
            f = dict(kv.split("=", 1) for kv in res.split() if "=" in kv)
            if "cells" not in f:
                raise ExpectationFailed("probe could not ask: %r" % (r,))
            cells = int(f["cells"])
            if f.get("allowed") == "True" and f.get("enabled") == "True" and cells == 0:
                raise ExpectationFailed("Forge map carries no zersium ore: %r" % res)
            if f.get("allowed") != "True" and cells != 0:
                raise ExpectationFailed("zersium ore outside the Forge: %r" % res)


@suite.chain("phrikite_desert")
def phrikite_desert(t):
    """ASTEROID_DESERT_ORES_1: phrikite (RSW_Phrikite -> RSW_Phrik, mandrake.rsw.armoury) is mined only in the extreme desert.
    Ore scatter/deep commonality 0; its one placement is RUT_PhrikiteDesertLumps, registered on Base_Player and gated on
    RM_Stillsand plus phrikiteDesertEnabled. The desert choice is PROVISIONAL (owner question open).
    Live half like zersium: ore cells > 0 on an allowed map, exactly 0 elsewhere. Not proven here: that the smelt aboard runs
    (Armoury's chain), and stated vs placed amounts across seeds."""
    import xml.etree.ElementTree as ET
    armoury = os.path.join(_MOD_DIR, "..", "..", "RimStarWars", "Armoury", "Defs", "ThingDefs", "RSW_Phrik.xml")
    with t.component("phrikite_wiring_static", beyond_toggle=True):
        defs = {d.findtext("defName"): d for d in ET.parse(armoury).getroot().findall("ThingDef")}
        ore = defs.get("RSW_MineablePhrikite")
        if "RSW_Phrik" not in defs or "RSW_Phrikite" not in defs or ore is None:
            raise ExpectationFailed("RSW_Phrik / RSW_Phrikite / RSW_MineablePhrikite missing from %s" % armoury)
        b = ore.find("building")
        if b.findtext("mineableThing") != "RSW_Phrikite" or b.findtext("mineableScatterCommonality") != "0":
            raise ExpectationFailed("ore must yield RSW_Phrikite with scatter commonality 0 (desert only)")
        if b.findtext("deepCommonality") not in (None, "0"):
            raise ExpectationFailed("ore must have no deep-drill route")
        gs = ET.parse(os.path.join(_MOD_DIR, "Defs", "MapGeneration", "RUT_PhrikiteDesertLumps.xml")).getroot().find("GenStepDef/genStep")
        biomes = sorted(li.text for li in gs.find("allowedBiomes"))
        if gs.findtext("forcedDefToScatter") != "RSW_MineablePhrikite" or biomes != ["RM_Stillsand"]:
            raise ExpectationFailed("GenStep must force RSW_MineablePhrikite on exactly the desert pair, got %r" % biomes)
        if int(gs.findtext("minLumps") or 0) < 1:
            raise ExpectationFailed("GenStep must declare minLumps >= 1")
        reg = ET.parse(os.path.join(_MOD_DIR, "Patches", "RUT_PhrikiteDesertLumps_Register.xml")).getroot()
        if "RUT_PhrikiteDesertLumps" not in [li.text for li in reg.iter("li")]:
            raise ExpectationFailed("RUT_PhrikiteDesertLumps is not registered on Base_Player")
        src = open(os.path.join(_MOD_DIR, "Source", "RUT_GenStep_ZersiumForgeLumps.cs"), encoding="utf-8").read()
        if "RUT_GenStep_PhrikiteDesertLumps" not in src or "phrikiteDesertEnabled" not in src:
            raise ExpectationFailed("the phrikite GenStep class or its setting is missing from the C#")
    with t.component("phrikite_defs_loaded", beyond_toggle=True):
        for d in ("ThingDef/RSW_Phrik", "ThingDef/RSW_MineablePhrikite", "GenStepDef/RUT_PhrikiteDesertLumps"):
            r = t.bridge_call("jawa/get_defs", defs=d)
            if t._guard() and (not r or not r.get("success") or r.get("foundCount") != 1):
                raise ExpectationFailed("def did not load: %s -> %r" % (d, r))
    with t.component("phrikite_only_in_desert", toggle="phrikiteDesertEnabled"):
        r = t.bridge_call("jawa/static_call", type="RimMandrake.Utinni.UtinniPatches.RUT_PhrikiteDesertProof",
                          method="Probe", args="x")
        res = str((r or {}).get("result", ""))
        if t._guard():
            f = dict(kv.split("=", 1) for kv in res.split() if "=" in kv)
            if "cells" not in f:
                raise ExpectationFailed("probe could not ask: %r" % (r,))
            cells = int(f["cells"])
            if f.get("allowed") == "True" and f.get("enabled") == "True" and cells == 0:
                raise ExpectationFailed("desert map carries no phrikite ore: %r" % res)
            if f.get("allowed") != "True" and cells != 0:
                raise ExpectationFailed("phrikite ore outside the desert: %r" % res)


# RIMMANDRAKE_PROVE_DOONIUM_PHRIKITE_ON_THEIR_OWN_MAPS_FOREST_SAYS_ZERO (ASTEROID_DESERT_ORES_1 A3): phrikite on its OWN map.
# phrikite_only_in_desert reads whatever map the run stands on (a TemperateForest quicktest: cells 0, allowed False), so it
# never saw a desert map. This chain generates a fresh RM_Stillsand player map (a native Stillsand tile when the world has
# one, else a hilly land tile set to RM_Stillsand before generation: the test-fixture write, so the GenStep sees the biome)
# and reads RUT_PhrikiteDesertProof on it. PASS: allowed=True enabled=True cells>0. FAIL: allowed=True enabled=True cells=0.
# Not a desert map, the setting off, or a failed probe: UNMEASURED. The lumps need natural rock, so hilly tiles only.
PHRIKITE_BIOME = "RM_Stillsand"
PHRIKITE_MAP_SIDE = 150
PHRIKITE_TILE_SCAN = 4000
_ROCKY = ("Mountainous", "LargeHills", "SmallHills")


def _phrikite_tile(t):
    """-> (tile, native) of the rockiest free land tile among the first PHRIKITE_TILE_SCAN: a native RM_Stillsand tile
    first, else any land tile (its biome is then set by the fixture write). Read only."""
    best = {}
    for start in range(0, PHRIKITE_TILE_SCAN, 200):
        rows = (t.bridge_call("jawa/world_tile_get", range="%d-%d" % (start, start + 199), limit=200) or {}).get("tiles") or []
        if not rows:
            break
        cands = [w for w in rows if not w.get("waterCovered") and w.get("hilliness") in _ROCKY]
        if not cands:
            continue
        objs = t.bridge_call("jawa/world_objects_get", tiles=",".join(str(w.get("tile")) for w in cands), limit=200) or {}
        if objs.get("success") is not True:
            continue
        taken = set(o.get("tile") for o in objs.get("objects") or [])
        for w in cands:
            if w.get("tile") in taken:
                continue
            key = (w.get("biome") == PHRIKITE_BIOME, _ROCKY[::-1].index(w["hilliness"]))
            if key not in best:
                best[key] = w.get("tile")
        if (True, 2) in best:
            break
    if not best:
        return None, False
    k = max(best)
    return best[k], k[0]


def phrikite_reading(gen, probe):
    """-> (PASS|FAIL|UNMEASURED, why) of one generated map: `gen` the world_tile_map_generate reply, `probe` the
    RUT_PhrikiteDesertProof.Probe result string (None: not probed)."""
    if not isinstance(gen, dict) or gen.get("success") is not True:
        return "UNMEASURED", "no map was generated: %r" % (gen,)
    if gen.get("wasAlreadyGenerated") or gen.get("biome") != PHRIKITE_BIOME:
        return "UNMEASURED", "the map is %s (already generated: %r), not a fresh %s map" % (
            gen.get("biome"), gen.get("wasAlreadyGenerated"), PHRIKITE_BIOME)
    if probe is None:
        return "UNMEASURED", "not probed"
    f = dict(kv.split("=", 1) for kv in str(probe).split() if "=" in kv)
    if f.get("biome") != PHRIKITE_BIOME or not str(f.get("cells", "")).isdigit():
        return "UNMEASURED", "the probe did not read the %s map: %r" % (PHRIKITE_BIOME, probe)
    if f.get("enabled") != "True":
        return "UNMEASURED", "phrikiteDesertEnabled is off on this run: %r" % probe
    if f.get("allowed") != "True":
        return "FAIL", "the phrikite GenStep does not allow its own biome %s: %r" % (PHRIKITE_BIOME, probe)
    if int(f["cells"]) == 0:
        return "FAIL", "a fresh %s map carries no phrikite ore: %r" % (PHRIKITE_BIOME, probe)
    return "PASS", str(probe)


@suite.chain("phrikite_on_stillsand_map")
def phrikite_on_stillsand_map(t):
    with t.component("phrikite_lumps_on_generated_stillsand", toggle="phrikiteDesertEnabled"):
        if t.session is None or not t._guard():
            raise RowDone
        home = (t.bridge_call("jawa/map_info") or {}).get("mapId")
        tile, native = _phrikite_tile(t)
        if tile is None:
            raise ExpectationFailed("UNMEASURED: no free hilly land tile among the first %d world tiles" % PHRIKITE_TILE_SCAN)
        kw = {} if native else {"biome": PHRIKITE_BIOME}
        g = t.bridge_call("jawa/world_tile_map_generate", tile=tile, sizeX=PHRIKITE_MAP_SIDE, sizeZ=PHRIKITE_MAP_SIDE, **kw) or {}
        if g.get("success") is not True:
            raise ExpectationFailed("UNMEASURED: no map generated at tile %s: %r" % (tile, g))
        try:
            res = None
            if phrikite_reading(g, "biome=%s enabled=True allowed=True cells=1" % PHRIKITE_BIOME)[0] == "PASS":
                sc = t.bridge_call("jawa/set_current_map", mapId=g["mapId"]) or {}
                if sc.get("success") is not True:
                    raise ExpectationFailed("UNMEASURED: set_current_map(%s) refused: %r" % (g["mapId"], sc))
                r = t.bridge_call("jawa/static_call", type="RimMandrake.Utinni.UtinniPatches.RUT_PhrikiteDesertProof",
                                  method="Probe", args="x")
                res = str((r or {}).get("result", ""))
                t.screenshot()
            verdict, why = phrikite_reading(g, res)
            why = "tile %s (%s): %s" % (tile, "native" if native else "biome set", why)
            if verdict != "PASS":
                raise ExpectationFailed(why if verdict == "FAIL" else "UNMEASURED: " + why)
            print("phrikite_on_stillsand_map: " + why)
        finally:
            if home is not None:
                t.bridge_call("jawa/set_current_map", mapId=home)
            if not g.get("wasAlreadyGenerated") and g.get("mapIndex") is not None:   # never drop a map this run did not make
                t.bridge_call("jawa/map_drop", mapIndex=g.get("mapIndex"), notifyPlayer=False)


@suite.chain("mindstone_matrix_recipes")
def mindstone_matrix_recipes(t):
    """MINDSTONE_MATRIX_KINDLED_BUILD_1: RUT_Mindstone -> RUT_MindstoneMatrix -> RSW_DW_Head_Mindstone, both at
    RSW_DW_ReassemblyHarness. The XML half runs offline; the def read-back needs Droidworks loaded. Not proven
    here: a pawn completing both bills (needs a bill pipeline), and the assembly half, which is Droidworks'
    own mindstone_head_wiring chain."""
    import xml.etree.ElementTree as ET
    with t.component("matrix_recipes_shaped", beyond_toggle=True):
        root = ET.parse(os.path.join(_MOD_DIR, "Defs", "RecipeDefs", "RUT_MindstoneMatrix_Recipes.xml")).getroot()
        want = {"RUT_CutMindstoneMatrix": ("RUT_Mindstone", "RUT_MindstoneMatrix"),
                "RUT_CaseMindstoneHead": ("RUT_MindstoneMatrix", "RSW_DW_Head_Mindstone")}
        for rd in root.findall("RecipeDef"):
            name = rd.findtext("defName")
            if name not in want:
                continue
            ing, prod = want.pop(name)
            if rd.get("MayRequire") != "mandrake.rsw.droidworks":
                raise ExpectationFailed("%s lacks MayRequire=mandrake.rsw.droidworks on its root" % name)
            if [li.text for li in rd.find("recipeUsers")] != ["RSW_DW_ReassemblyHarness"]:
                raise ExpectationFailed("%s is not on RSW_DW_ReassemblyHarness" % name)
            firsts = [li.find("filter").find("thingDefs")[0].text for li in rd.find("ingredients")]
            if ing not in firsts or [p.tag for p in rd.find("products")] != [prod]:
                raise ExpectationFailed("%s: ingredients %r / products %r" % (name, firsts, [p.tag for p in rd.find("products")]))
        if want:
            raise ExpectationFailed("recipes missing: %r" % sorted(want))
    with t.component("matrix_defs_loaded", beyond_toggle=True):
        for d in ("ThingDef/RUT_MindstoneMatrix", "RecipeDef/RUT_CutMindstoneMatrix", "RecipeDef/RUT_CaseMindstoneHead"):
            r = t.bridge_call("jawa/get_defs", defs=d)
            if t._guard() and (not r or not r.get("success") or r.get("foundCount") != 1):
                raise ExpectationFailed("def did not load: %s -> %r" % (d, r))


# ---------------------------------------------------------------- UTINNI_WORLDMAP_FLIGHT_ICON_1
# The globe in flight draws OUR ship (A1, A3). The only in-flight captures (2026-09-24, full list) showed vanilla's
# dome, so a def read-back is not enough: this chain flies a real gravship and reads the textures the Gravship
# WORLD OBJECT draws mid-flight (jawa/world_objects_get textures=true: o.ExpandingIcon zoomed out, o.Material's
# mainTexture zoomed in; read from the instance, because a subclass may override either), then captures the globe
# centred on the ship at three altitudes for the art judge (A2, A3). The launch destroys the origin map: run this
# chain alone (`--chains world_icon_in_flight`). A gravship on the world map is not a flyer (owner's flight rule
# covers creature flyers; Conductor class call 2026-11-27).
WORLD_ICON_WANT = {"expandingIcon": "RUT_Utinni", "materialTexture": "RUT_UtinniCaravan"}
WORLD_ICON_VANILLA = {"expandingIcon": "Gravship", "materialTexture": "Caravan"}
WORLD_ICON_ALTITUDES = (("close", 160), ("mid", 400), ("far", 900))
FILL_PREFIXES = ("DEBUG: Fill", "DEV: Set fuel to max")   # gravship_fuel.FILL_PREFIXES (exact prefixes, not 'fill')


def world_icon_findings(reply, field):
    """Judge one field of a `jawa/world_objects_get def=Gravship textures=true` reply.
    -> (verdict, text): verdict "PASS", "FAIL" or "UNMEASURED". Pure: the offline selftest drives it."""
    if not isinstance(reply, dict) or reply.get("success") is not True:
        return "UNMEASURED", "world_objects_get did not answer: %s" % str(reply)[:200]
    rows = [o for o in (reply.get("objects") or []) if isinstance(o, dict) and "textures" in o]
    if not rows:
        if reply.get("objects"):
            return "UNMEASURED", "rows carry no textures (a companion without textures=true?): %s" % str(reply)[:200]
        return "UNMEASURED", "no Gravship world object exists (not in flight)"
    got = [str((o.get("textures") or {}).get(field)) for o in rows]
    bad = [g for g in got if g.startswith("ERROR") or g in ("None", "(none)", "(unnamed)")]
    if bad:
        return "UNMEASURED", "%s unreadable: %s" % (field, bad)
    want = WORLD_ICON_WANT[field]
    wrong = [g for g in got if g != want]
    if wrong:
        hint = " (vanilla's own texture: the patch did not reach this def)" if WORLD_ICON_VANILLA[field] in wrong else ""
        return "FAIL", "the ship in flight draws %s=%s, want %s%s" % (field, wrong, want, hint)
    return "PASS", "%s=%s on %d ship(s) in flight" % (field, want, len(got))


def _wc(t, tool, **kw):
    r = t.session.call(tool, **kw)
    return r if isinstance(r, dict) else {}


WALK_CALL_S = 20     # one order_pawn wait: under the bridge client's 30 s read limit, which cut the one 180 s wait
WALK_ROUNDS = 9      # hang guard on a colonist who cannot reach the pad: 9 x 20 s = the 180 s that prove_gravship.py's
                     # one walk was given (its walks arrived well inside it, 2026-08-29)


def walk_onto_pad(call, X, Z):
    """Walk every colonist onto the 20x20 pad at (X, Z), in orders that each fit the client's read limit and end on
    arrival. -> how many stand on the pad after the last order."""
    ends = []
    for _ in range(WALK_ROUNDS):
        r = call("jawa/order_pawn", pawnId="colonists", x=X + 8, z=Z + 8, waitTicks=5000,
                 timeoutSeconds=WALK_CALL_S, unpause=True, stopOnArrival=True)
        ends = [row.get("end") or {} for row in (r.get("pawns") or [])]
        if r.get("success") is True or r.get("waitEnded") == "arrived":
            break
    return sum(1 for e in ends if X <= e.get("x", -1) < X + 20 and Z <= e.get("z", -1) < Z + 20)


def _fly_a_ship(t):
    """Build a minimal flyable ship at the anchor (prove_gravship.py's steps), launch it to a near tile, and stop
    the clock while it is on the globe. -> dict(origin, target, ship). Raises ExpectationFailed('UNMEASURED: ...')."""
    import time
    x0, z0 = t.anchor
    X, Z = x0 - 10, z0 - 6
    t.clear_area(size=44)
    _wc(t, "jawa/set_roof_batch", ops="Clear:%d,%d,22,29" % (X - 1, Z - 8))
    _wc(t, "jawa/set_terrain_batch", ops="Soil:%d,%d,22,29" % (X - 1, Z - 8))
    _wc(t, "jawa/set_substructure_batch", action="set", rect="%d,%d,20,20" % (X, Z), doLeavings=False)
    for op in ("GravEngine:%d,%d" % (X + 10, Z + 10), "PilotConsole:%d,%d" % (X + 5, Z + 10),
               "ChemfuelTank:%d,%d" % (X + 14, Z + 10), "SmallThruster:%d,%d,0" % (X + 10, Z + 1)):
        r = _wc(t, "jawa/build_batch", ops=op, faction="PlayerColony")
        if not r.get("success") or r.get("failed"):
            raise ExpectationFailed("UNMEASURED: could not build %s: %s" % (op, str(r)[:200]))
    _wc(t, "jawa/map_commit", full=True)
    tx = X + 10
    occ = [z for z in range(Z - 2, Z + 4)
           if any(th.get("defName") == "SmallThruster"
                  for th in ((_wc(t, "rimworld/get_cell_info", x=tx, z=z).get("cell") or {}).get("things") or []))]
    if not occ:
        raise ExpectationFailed("UNMEASURED: the thruster is not on the map")
    zone = "%d,%d,1,5" % (tx, min(occ) - 5)
    _wc(t, "jawa/set_substructure_batch", action="remove", rect=zone, doLeavings=False)
    _wc(t, "jawa/destroy_batch", rects=zone, categories="All")
    _wc(t, "jawa/map_commit", full=True)
    # fuel: VGE's pipe model or vanilla's facility model, asked of the DefDatabase (gravship_fuel.fuel_mode)
    pipe = _wc(t, "jawa/get_def", defName="VGE_AstrofuelPipe", defType="ThingDef")
    if pipe.get("success") is True:
        raise ExpectationFailed("UNMEASURED: VGE is on this list; this scene lays no astrofuel pipe "
                                "(prove_gravship.py does: gravship_fuel.pipe_run)")
    tanks = [(th.get("x"), th.get("z")) for th in (_wc(t, "jawa/list_things", defName="ChemfuelTank", limit=5)
                                                  .get("things") or [])]
    if not tanks:
        raise ExpectationFailed("UNMEASURED: the chemfuel tank is not on the map")
    _wc(t, "rimworld/set_god_mode", enabled=True)
    filled = False
    try:
        _wc(t, "rimworld/click_cell", x=tanks[0][0], z=tanks[0][1])
        for g in (_wc(t, "rimworld/list_selected_gizmos").get("gizmos") or []):
            if any((g.get("label") or "").startswith(p) for p in FILL_PREFIXES):
                filled = bool(_wc(t, "rimworld/execute_gizmo", gizmoId=g.get("gizmoId") or g.get("id")).get("success"))
                break
    finally:
        _wc(t, "rimworld/set_god_mode", enabled=False)
        _wc(t, "rimworld/clear_selection")
    if not filled:
        raise ExpectationFailed("UNMEASURED: the tank's fill gizmo was not found or failed")
    _wc(t, "rimworld/step_game_ticks", ticks=900)          # comps register on the rare tick (250)
    st = _wc(t, "jawa/gravship_status")
    engines = st.get("engines") or []
    if not engines:
        raise ExpectationFailed("UNMEASURED: gravship_status names no engine: %s" % str(st)[:200])
    origin = engines[0].get("tile")
    import os as _os
    csv = _os.path.join(_os.environ.get("TEMP") or r"C:\Windows\Temp", "world_icon_neighbors.csv")
    _wc(t, "jawa/world_neighbors", path=csv)
    nbr = {}
    try:
        with open(csv) as fh:
            for line in fh:
                p = line.strip().split(",")
                if p and p[0].isdigit():
                    nbr[int(p[0])] = [int(q) for q in p[1:] if q.strip().lstrip("-").isdigit()]
    except OSError as e:
        raise ExpectationFailed("UNMEASURED: the neighbour dump is unreadable (%s)" % e)
    # the farthest ring the thrusters reach first: a longer hop keeps the ship on the globe for more ticks
    target, refusals = None, []
    for cand in [c for ring in reversed(tile_rings(nbr, origin, 3)) for c in ring]:
        chk = _wc(t, "jawa/gravship_launch_check", targetTile=cand)
        if chk.get("wouldLaunch"):
            target = cand
            break
        refusals.append((cand, chk.get("reasons")))
    if target is None:
        raise ExpectationFailed("UNMEASURED: no near tile accepts a launch: %s" % str(refusals[:4])[:300])
    # colonists left off the pad die with the origin map, and a colony with nobody left ends the game
    aboard = walk_onto_pad(lambda tool, **kw: _wc(t, tool, **kw), X, Z)
    t._record("colonists standing on the pad", aboard)
    if aboard < 1:
        raise ExpectationFailed("UNMEASURED: no colonist reached the pad, and the launch would end the colony")
    go = _wc(t, "jawa/gravship_launch", targetTile=target, dryRun=False)
    t._record("gravship_launch %s -> %s" % (origin, target), go)
    if go.get("launched") is not True:
        raise ExpectationFailed("UNMEASURED: the launch did not go: %s" % str(go)[:300])
    # the cutscene runs on the wall clock, travel on ticks: step in small slices and stop at the first sighting
    deadline = time.time() + 600     # hang guard: the 2026-08-29 prove_gravship run reached landing in under 180 s
    while time.time() < deadline:
        r = _wc(t, "jawa/world_objects_get", **{"def": "Gravship", "textures": True})
        if r.get("count"):
            # the Gravship world object keeps its start tile through the hop (2026-11-27 ArchSmall: tile 182 = origin
            # after 600 more ticks), so the captures centre on that tile
            tile = (((r.get("objects") or [{}])[0].get("row") or {}).get("tile"))
            return {"origin": origin, "target": target, "ship": r, "nbr": nbr,
                    "shipTile": tile if tile is not None else origin}
        st = _wc(t, "jawa/gravship_status")
        if st.get("landingConfirmationPending"):
            raise ExpectationFailed("UNMEASURED: the ship landed between two reads (no flight was seen)")
        if not st.get("cutsceneInProgress"):
            _wc(t, "rimworld/step_game_ticks", ticks=5)
        time.sleep(1)
    raise ExpectationFailed("UNMEASURED: no Gravship world object appeared in 600 s after the launch")


def tile_rings(nbr, origin, n):
    """Rings 1..n of tiles around `origin` from a neighbour map {tile: [tiles]}. -> [[ring1], [ring2], ...], each
    without repeats and without a tile of an inner ring. Pure: the offline selftest drives it."""
    seen, rings, edge = {origin}, [], [origin]
    for _ in range(n):
        ring = []
        for a in edge:
            for b in nbr.get(a, []):
                if b not in seen:
                    seen.add(b)
                    ring.append(b)
        rings.append(ring)
        edge = ring
    return rings


def _globe_shots(t, tile, aside=None):
    """Capture the globe centred on `tile` at each altitude. -> [(name, altitude, path or None, why)]."""
    import time
    out = []
    # the 2026-11-27 close shot centred on the ship had a dark box over half of it (likely the hover box at the screen
    # centre): one more close shot is centred on a neighbouring tile, so the ship sits off the centre
    views = [(name, alt, tile) for name, alt in WORLD_ICON_ALTITUDES]
    if aside is not None:
        views.insert(1, ("close_aside", WORLD_ICON_ALTITUDES[0][1], aside))
    for name, alt, centre in views:
        v = _wc(t, "jawa/world_view", show=True, centerTile=centre, altitude=alt, northUp=True)
        _wc(t, "jawa/clear_ui")
        time.sleep(1.5)        # let the camera settle and the expanding icons fade to their altitude
        s = _wc(t, "rimworld/take_screenshot", fileName="world_icon_in_flight_%s_%d" % (name, int(time.time())),
                suppressMessage=True)
        path = s.get("path")
        out.append((name, alt, path, None if path else "view %s / shot %s" % (str(v)[:120], str(s)[:120])))
        if path and t._current is not None:
            t._current.screenshots.append(path)
    return out


@suite.chain("world_icon_in_flight")
def world_icon_in_flight(t):
    state = {}
    with t.component("ship_in_flight_draws_our_icon_zoomed_out", toggle="utinniWorldIconEnabled"):
        if not _live(t):
            raise RowDone()
        state.update(_fly_a_ship(t))
        t._record("Gravship world object textures in flight", state["ship"])
        verdict, text = world_icon_findings(state["ship"], "expandingIcon")
        if verdict != "PASS":
            raise ExpectationFailed(text if verdict == "FAIL" else "UNMEASURED: " + text)
    with t.component("ship_in_flight_draws_our_ship_zoomed_in", toggle="utinniWorldIconEnabled"):
        if not _live(t):
            raise RowDone()
        verdict, text = world_icon_findings(state.get("ship"), "materialTexture")
        if verdict != "PASS":
            raise ExpectationFailed(text if verdict == "FAIL" else "UNMEASURED: " + text)
    with t.component("globe_captured_on_the_ship_for_the_judge", beyond_toggle=True):
        if not _live(t):
            raise RowDone()
        tile = state.get("shipTile", state["origin"])
        aside = next((b for b in state.get("nbr", {}).get(tile, []) if b != state["origin"]), None)
        shots = _globe_shots(t, tile, aside)
        t._record("globe captures on the ship (tile %s)" % tile, {"shots": shots, "target": state["target"]})
        missing = [s for s in shots if not s[2]]
        if missing:
            raise ExpectationFailed("UNMEASURED: %d of %d captures came back empty: %s"
                                    % (len(missing), len(shots), missing))
        # land the ship so the game is left on a map, not mid-flight (the landed map is a scratch quicktest map)
        for _ in range(60):
            if _wc(t, "jawa/gravship_status").get("landingConfirmationPending"):
                break
            _wc(t, "rimworld/step_game_ticks", ticks=250)
        land = _wc(t, "jawa/gravship_land")
        t._record("gravship_land after the captures", land)
        _wc(t, "jawa/world_view", show=False)
