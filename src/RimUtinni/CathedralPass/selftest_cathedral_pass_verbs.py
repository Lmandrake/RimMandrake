#!/usr/bin/env python3
"""selftest_cathedral_pass_verbs.py -- offline proof for CATHEDRAL_MECHANOID_PASS_VERBS_1.

Verifies the offline contract of the mechanoid pass and its GM-layer verbs without taking a game or bridge:
  [1] C# Harmony + scope contract  Patch_CathedralPassHostility + CathedralPass.cs + RUT_CathedralPass.xml + DLL
                                   .srchash (faction-13 only, RM_RustCathedral only, retired twin absent,
                                   symmetric HostileTo, forced-hostile mental states still win, setting kill switch,
                                   no goodwill/raid/manhunt); mutation probes prove each guard catches regressions.
  [2] War Lab non-opening          CathedralPass opens nothing at the antipode War Lab (ashfall_research_base.md §6):
                                   CathedralBiomeDefNames is disjoint from WarLabCraterMutation biomes (RM_TheChill,
                                   RM_ChillCrater) and SitePartDefs_WarLab.xml; AshfallCommandCodesFlag and
                                   WarLabCraterMutation have zero coupling to CathedralPass/RUT_CathedralPass;
                                   mutation probes verify regressions are caught.
  [3] Pure verb gate matrix        compute_cathedral_pass_verb (all 96 combinations) + compute_helix_pass_revoke.
  [4] FixtureBridge clan verbs     GRANT at VOUCHED + low Heat, withheld at high Heat, idempotent while held,
                                   REVOKE on stage demotion, go-dark, full discovery, and --disable-cathedral-pass;
                                   no goodwill/raid/manhunt; war_lab_affected=False on every event.
  [5] FixtureBridge Helix REVOKE   dormant pre-reveal (even at VOUCHED / Regard 1000); fires ONCE on reveal_beat_fired
                                   or item 7's RUT_CathedralDescent_Quest EndedSuccess; payload matches
                                   JawaBenchWorldTools.FactionRelationsSet (Mechanoid <-> RUT_Jawa_AscendantHelix,
                                   Hostile, dryRun=False); never touches Player.
  [6] Executor & read-only guard   cathedral_pass_verbs.py dry-run + mock apply + fail-closed guards + Oracle-absent;
                                   gm_blackboard_shadow.py still refuses jawa/static_call and
                                   jawa/faction_relations_set in safe_call.
"""
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_cathedral_pass_verbs_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import hashlib
import importlib.util
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, "..", ".."))
UTILS = os.path.join(SRC, "RimMandrake", "Utils")
BRIDGE_TOOLS = os.path.join(SRC, "RimMandrake", "bridgetools", "JawaBench.BridgeTools")
STRUCT_RUT = os.path.join(SRC, "RimUtinni", "StructureInjectionsRUT")

PASS_CS = os.path.join(HERE, "Source", "CathedralPass.cs")
HOSTILITY_CS = os.path.join(HERE, "Source", "Patch_CathedralPassHostility.cs")
HEDIFF_XML = os.path.join(HERE, "Defs", "HediffDefs", "RUT_CathedralPass.xml")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Utinni.CathedralPass.dll")
SRCHASH = DLL + ".srchash"

WARLAB_CODES_CS = os.path.join(STRUCT_RUT, "Source", "Ashfall", "AshfallCommandCodesFlag.cs")
WARLAB_CRATER_CS = os.path.join(STRUCT_RUT, "Source", "WarLab", "WarLabCraterMutation.cs")
WARLAB_SITE_XML = os.path.join(STRUCT_RUT, "Defs", "WarLab", "SitePartDefs_WarLab.xml")
HELIX_FACTION_XML = os.path.join(SRC, "RimUtinni", "UtinniPatches", "Defs", "FactionDefs", "JawaAscendantHelix.xml")
WORLD_TOOLS_CS = os.path.join(BRIDGE_TOOLS, "JawaBenchWorldTools.cs")
PROBE_TOOLS_CS = os.path.join(BRIDGE_TOOLS, "JawaBenchCompanionProbeTools.cs")

FIXTURE = os.path.join(UTILS, "fixtures", "cathedral_offers_ordinary_play.json")

FAILS, RAN = [], []


def check(name, cond, detail=""):
    RAN.append(name)
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sys.path.insert(0, UTILS)
G = _load("gm_blackboard_shadow", os.path.join(UTILS, "gm_blackboard_shadow.py"))
V = _load("cathedral_pass_verbs", os.path.join(UTILS, "cathedral_pass_verbs.py"))
CAT = G.load_cathedral_offer_catalogue()

HOSTILITY_CHECKS = [
    ("setting-gated feature", r'PatchFeature\("Patch_CathedralPassHostility", typeof\(CathedralPassSettings\), "cathedralPassEnabled"\)'),
    ("targets GenHostility.HostileTo(Thing, Thing)", r'HarmonyPatch\(typeof\(GenHostility\), nameof\(GenHostility\.HostileTo\), new\[\] \{ typeof\(Thing\), typeof\(Thing\) \}\)'),
    ("only overrides already-hostile", r'if \(!__result \|\| a == null \|\| b == null\)'),
    ("faction 13 (OfMechanoids) only", r'Faction mechs = Find\.FactionManager\?\.OfMechanoids;'),
    ("symmetric a and b check", r'if \(a\.Faction == mechs\)\s*\{\s*if \(PassApplies\(a, b\)\)\s*\{\s*__result = false;\s*\}\s*\}\s*else if \(b\.Faction == mechs\)\s*\{\s*if \(PassApplies\(b, a\)\)\s*\{\s*__result = false;'),
    ("player-faction pawn only", r'!\(other is Pawn holder\) \|\| holder\.Faction != Faction\.OfPlayer'),
    ("same map required", r'Map map = machine\.MapHeld;\s*if \(map == null \|\| holder\.MapHeld != map\)'),
    ("setting + Cathedral map + pass hediff gated", r'!CathedralPassSettings\.cathedralPassEnabled \|\| !CathedralPass\.IsCathedralMap\(map\)\s*\|\| !CathedralPass\.Holds\(holder\)'),
    ("holder forced-hostile mental state still wins", r'holder\.MentalState != null && holder\.MentalState\.ForceHostileTo\(machine\)'),
    ("mech forced-hostile mental state still wins", r'mechPawn\.MentalState != null && mechPawn\.MentalState\.ForceHostileTo\(holder\)'),
]
HOSTILITY_FORBIDDEN = [
    ("no goodwill mutation", r'TryAffectGoodwillWith|SetRelation|Goodwill'),
    ("no raid or incident", r'IncidentDef|TryExecute|Raid|Manhunter'),
]


def _hostility_block(text):
    start = text.find("Patch_CathedralPassHostility")
    end = text.find("Patch_CathedralPassRetaliation")
    if start < 0 or end < 0:
        return ""
    return text[max(0, start - 120):end]


def check_hostility_source(text):
    block = _hostility_block(text)
    if not block:
        return ["missing Patch_CathedralPassHostility block"]
    bad = []
    for label, rx in HOSTILITY_CHECKS:
        if not re.search(rx, block):
            bad.append("missing: " + label)
    for label, rx in HOSTILITY_FORBIDDEN:
        if re.search(rx, block):
            bad.append("forbidden: " + label)
    return bad


def _cathedral_biomes_from_cs(pass_cs_text):
    m = re.search(r'CathedralBiomeDefNames\s*=\s*\{([^}]*)\}', pass_cs_text)
    if not m:
        return []
    return re.findall(r'"([^"]+)"', m.group(1))


def check_warlab_isolation(pass_cs, hostility_cs, codes_cs, crater_cs, warlab_site_xml):
    bad = []
    pass_biomes = set(_cathedral_biomes_from_cs(pass_cs))
    if pass_biomes != {"RM_RustCathedral"}:
        bad.append("CathedralBiomeDefNames expected {'RM_RustCathedral'}, got %r" % (pass_biomes,))
    warlab_biomes = set(re.findall(r'"(RM_[A-Za-z0-9_]+)"', crater_cs))
    if not {"RM_TheChill", "RM_ChillCrater"} <= warlab_biomes:
        bad.append("could not parse War Lab biomes from WarLabCraterMutation.cs: %r" % (warlab_biomes,))
    if pass_biomes & warlab_biomes:
        bad.append("CathedralPass biome overlaps War Lab biome: %r" % (pass_biomes & warlab_biomes))
    for label, text in (("AshfallCommandCodesFlag.cs", codes_cs), ("WarLabCraterMutation.cs", crater_cs), ("SitePartDefs_WarLab.xml", warlab_site_xml)):
        if re.search(r"CathedralPass|RUT_CathedralPass|RM_RustCathedral", text):
            bad.append("%s references CathedralPass or RM_RustCathedral" % label)
    for label, text in (("CathedralPass.cs", pass_cs), ("Patch_CathedralPassHostility.cs", hostility_cs)):
        code = "\n".join(ln for ln in text.splitlines() if not ln.strip().startswith("//"))
        if re.search(r"AshfallCommandCodes|WarLabCrater|RUT_WarLab|RUT_RakatanCommandCodes|RM_TheChill|RM_ChillCrater", code):
            bad.append("%s code references War Lab or command codes" % label)
    return bad


def _srchash_matches(rel_name, abs_path):
    if not os.path.exists(SRCHASH):
        return False
    digest = hashlib.sha256(open(abs_path, "rb").read()).hexdigest()
    for ln in open(SRCHASH, encoding="utf-8"):
        parts = ln.split()
        if len(parts) == 2 and parts[1] == rel_name:
            return parts[0] == digest
    return False


def criterion_1_harmony_and_scope():
    print("\n[1] C# Harmony scope, HediffDef, and DLL currency")
    pass_cs = open(PASS_CS, encoding="utf-8").read()
    hostility_cs = open(HOSTILITY_CS, encoding="utf-8").read()
    bad = check_hostility_source(hostility_cs)
    check("1a Patch_CathedralPassHostility contract (12 guards)", not bad, bad)

    mutants = [
        ("drop faction-13 check", hostility_cs.replace("Find.FactionManager?.OfMechanoids;", "a.Faction;")),
        ("drop same-map check", hostility_cs.replace("holder.MapHeld != map", "false")),
        ("drop Cathedral map check", hostility_cs.replace("!CathedralPass.IsCathedralMap(map)", "false")),
        ("drop setting gate", hostility_cs.replace("!CathedralPassSettings.cathedralPassEnabled", "false")),
        ("drop mental-state override", hostility_cs.replace("holder.MentalState.ForceHostileTo(machine)", "false")),
        ("inject goodwill write", hostility_cs.replace("__result = false;", "__result = false; mechs.TryAffectGoodwillWith(Faction.OfPlayer, 1);")),
    ]
    for label, m in mutants:
        check("1b mutant caught: %s" % label, m != hostility_cs and bool(check_hostility_source(m)))

    biomes = _cathedral_biomes_from_cs(pass_cs)
    check("1c CathedralPass.CathedralBiomeDefNames is RM_RustCathedral only (retired twin absent)",
          biomes == ["RM_RustCathedral"], biomes)
    check("1d public GM API methods exist (Grant, Revoke, GrantToClan, RevokeFromAll)",
          all(sig in pass_cs for sig in ("public static bool Grant(Pawn pawn)", "public static bool Revoke(Pawn pawn)",
                                         "public static int GrantToClan()", "public static int RevokeFromAll()")))
    root = ET.parse(HEDIFF_XML).getroot()
    hdef = root.find("HediffDef")
    check("1e RUT_CathedralPass HediffDef present and non-curable marker",
          hdef is not None and hdef.findtext("defName") == "RUT_CathedralPass"
          and hdef.findtext("isBad") == "false" and hdef.findtext("everCurableByItem") == "false")
    dll_bytes = open(DLL, "rb").read()
    check("1f built DLL carries Patch_CathedralPassHostility and GrantToClan/RevokeFromAll",
          all(tok in dll_bytes for tok in (b"Patch_CathedralPassHostility", b"GrantToClan", b"RevokeFromAll")))
    check("1g DLL .srchash matches CathedralPass.cs and Patch_CathedralPassHostility.cs",
          _srchash_matches("CathedralPass.cs", PASS_CS) and _srchash_matches("Patch_CathedralPassHostility.cs", HOSTILITY_CS))


def criterion_2_warlab_isolation():
    print("\n[2] War Lab non-opening assertion (ashfall_research_base.md §6)")
    pass_cs = open(PASS_CS, encoding="utf-8").read()
    hostility_cs = open(HOSTILITY_CS, encoding="utf-8").read()
    codes_cs = open(WARLAB_CODES_CS, encoding="utf-8").read()
    crater_cs = open(WARLAB_CRATER_CS, encoding="utf-8").read()
    warlab_xml = open(WARLAB_SITE_XML, encoding="utf-8").read()
    bad = check_warlab_isolation(pass_cs, hostility_cs, codes_cs, crater_cs, warlab_xml)
    check("2a CathedralPass has zero War Lab coupling and disjoint biomes", not bad, bad)

    # Mutation probes: prove the assertion catches real regressions
    m_biome = pass_cs.replace('"RM_RustCathedral"', '"RM_RustCathedral", "RM_TheChill"')
    check("2b mutant caught: adding RM_TheChill to CathedralBiomeDefNames",
          bool(check_warlab_isolation(m_biome, hostility_cs, codes_cs, crater_cs, warlab_xml)))
    m_codes = codes_cs + "\n// test\nvar x = CathedralPassDefOf.RUT_CathedralPass;\n"
    check("2c mutant caught: AshfallCommandCodesFlag referencing RUT_CathedralPass",
          bool(check_warlab_isolation(pass_cs, hostility_cs, m_codes, crater_cs, warlab_xml)))
    m_code_ref = pass_cs.replace("return n;", "if (AshfallCommandCodesFlag.HasBeenSeized) return n; return n;", 1)
    check("2d mutant caught: CathedralPass.cs referencing AshfallCommandCodesFlag",
          bool(check_warlab_isolation(m_code_ref, hostility_cs, codes_cs, crater_cs, warlab_xml)))


def criterion_3_gate_matrix():
    print("\n[3] Pure verb gate matrix")
    bad = []
    for posture, heat, dark, fall, held, enabled in itertools.product(
        (0, 1, 2), (0.0, 15.0, 15.1, 40.0), (False, True), (False, True), (False, True), (False, True)
    ):
        act, why = G.compute_cathedral_pass_verb(posture, heat, dark, fall, held, enabled)
        if held:
            want = "REVOKE" if (fall or dark or posture < 2 or not enabled) else None
        else:
            want = "GRANT" if (enabled and not fall and not dark and posture >= 2 and heat <= G.CATHEDRAL_PASS_HEAT_CEILING) else None
        if act != want:
            bad.append((posture, heat, dark, fall, held, enabled, act, want, why))
    check("3a 192 clan pass combinations match exact GRANT/REVOKE contract", not bad, bad[:3])

    helix_bad = []
    for revealed, revoked in itertools.product((False, True), (False, True)):
        do_rev, _ = G.compute_helix_pass_revoke(revealed, revoked)
        if do_rev != (revealed and not revoked):
            helix_bad.append((revealed, revoked, do_rev))
    check("3b Helix REVOKE fires if and only if knowledge_revealed and not yet revoked", not helix_bad, helix_bad)


def _ordinary(polls=220, missions="complete", descent="complete", changes=None):
    fx = json.load(open(FIXTURE, encoding="utf-8"))
    fx["board"] = {}
    fx["polls"] = polls
    fx.setdefault("player", {})
    fx["player"]["mission_responses"] = [missions]
    fx["player"]["descent_response"] = descent
    if changes:
        fx["changes"] = changes
    return fx


def _run(fx, restore=False, inject=None, **kw):
    flags = {
        "assailant_mission_completions": 0,
        "restore_choice_made": restore,
        "misdirection_quest_success": False,
        "reveal_beat_fired": False,
    }
    log_path = tempfile.mktemp(suffix=".jsonl")
    board = G.ShadowBlackboard(log_path, story_flags=flags, offer_catalogue=CAT, **kw)
    rb = G.FixtureBridge(fx)
    recs = []
    for i in range(fx["polls"]):
        if inject:
            inject(board, i + 1)
        r = board.poll(rb)
        rb.observe(r, CAT)
        recs.append(r)
        G.safe_call(rb, "rimworld/step_game_ticks", {"ticks": fx["tick_step"]})
    return board, recs, log_path


def _evs(recs, etype):
    return [(r["poll"], e) for r in recs for e in r["would_fire"] if e["type"] == etype]


def criterion_4_clan_verbs():
    print("\n[4] FixtureBridge GM-layer GRANT and clan REVOKE verbs")
    # 4a: ordinary climb to VOUCHED at low heat -> GRANT once, idempotent
    board, recs, _ = _run(_ordinary(polls=140), restore=False)
    grants = _evs(recs, "cathedral_pass_grant")
    revokes = _evs(recs, "cathedral_pass_revoke")
    first_vouched = next(r["poll"] for r in recs if r["conduct_posture"] == 2)
    check("4a GRANT fires once on first VOUCHED low-heat poll", len(grants) == 1 and grants[0][0] == first_vouched, (grants, first_vouched))
    check("4b no GRANT at WARY/TOLERATED and no spurious REVOKE while standing holds", not revokes and board.clan_pass_held)
    check("4c GRANT payload targets CathedralPass.GrantToClan and sets war_lab_affected=False",
          grants[0][1]["bridge_call"] == {"tool": "jawa/static_call", "params": {"type": G.CATHEDRAL_PASS_CLASS, "method": "GrantToClan", "args": ""}}
          and grants[0][1]["scope"]["war_lab_affected"] is False
          and grants[0][1]["scope"]["biomes"] == ["RM_RustCathedral"])

    # 4d: high Heat at VOUCHED withholds GRANT until Heat cools
    def hold_high_heat(b, poll):
        if first_vouched <= poll <= first_vouched + 3:
            b.heat = 20.0

    _, recs_hot, _ = _run(_ordinary(polls=160), restore=False, inject=hold_high_heat)
    grants_hot = _evs(recs_hot, "cathedral_pass_grant")
    vouched_hot_rec = next(r for r in recs_hot if r["poll"] == first_vouched)
    check("4d high Heat at VOUCHED withholds GRANT (withheld_heat), then grants once Heat cools",
          vouched_hot_rec["cathedral_pass"]["clan_gate_reason"] == "withheld_heat"
          and len(grants_hot) == 1 and grants_hot[0][0] > first_vouched + 3,
          (vouched_hot_rec["cathedral_pass"], grants_hot))

    # 4e: stage demotion revokes held pass once (no goodwill/raid/manhunt)
    revoke_call = {"tool": "jawa/static_call", "params": {"type": G.CATHEDRAL_PASS_CLASS, "method": "RevokeFromAll", "args": ""}}

    def demote_after_grant(b, poll):
        if poll == first_vouched + 4:
            b.cathedral_regard = 5.0

    board_dem, recs_dem, _ = _run(_ordinary(polls=first_vouched + 10), restore=False, inject=demote_after_grant)
    revs_dem = _evs(recs_dem, "cathedral_pass_revoke")
    check("4e stage demotion revokes clan pass once with exact RevokeFromAll payload, no_manhunt_or_raid, goodwill_unchanged, war_lab_affected=False",
          len(revs_dem) == 1 and revs_dem[0][1]["reason"] == "stage_demotion"
          and revs_dem[0][1]["bridge_call"] == revoke_call
          and revs_dem[0][1]["war_lab_affected"] is False
          and revs_dem[0][1]["no_manhunt_or_raid"] is True and revs_dem[0][1]["goodwill_unchanged"] is True
          and not board_dem.clan_pass_held, revs_dem)

    # 4f: go-dark flip revokes held pass, holds GRANT shut for the full 10-day dark hold even after VOUCHED re-climbs, then resumes
    fx_gd = _ordinary(polls=first_vouched + 55)
    fx_gd["changes"] = {}
    dark_poll = first_vouched + 3
    board_gd, recs_gd, gd_log_path = _run(
        fx_gd, restore=False,
        exposure_godark_threshold=10.0, pursuit_event_on_poll=dark_poll,
    )
    revs_gd = _evs(recs_gd, "cathedral_pass_revoke")
    dark_tick = recs_gd[dark_poll - 1]["ticksGame"]
    hold_recs = [r for r in recs_gd[dark_poll:] if r["ticksGame"] - dark_tick < G.CATHEDRAL_FAVOURS_DARK_HOLD_TICKS]
    hold_vouched = [r for r in hold_recs if r["conduct_posture"] == 2]
    after_hold_recs = [r for r in recs_gd[dark_poll:] if r["ticksGame"] - dark_tick >= G.CATHEDRAL_FAVOURS_DARK_HOLD_TICKS]
    check("4f go-dark flip revokes held clan pass (reason=go_dark) with exact RevokeFromAll payload and war_lab_affected=False",
          len(revs_gd) == 1 and revs_gd[0][0] == dark_poll and revs_gd[0][1]["reason"] == "go_dark"
          and revs_gd[0][1]["bridge_call"] == revoke_call
          and revs_gd[0][1]["war_lab_affected"] is False
          and not recs_gd[dark_poll - 1]["cathedral_pass"]["clan_pass_held"], revs_gd)
    check("4f dark hold suppresses re-GRANT across all 10 days even after posture re-climbs to VOUCHED, then resumes",
          bool(hold_vouched)
          and all(r["cathedral_pass"]["clan_gate_reason"] == "dark_hold" for r in hold_vouched)
          and not _evs(hold_recs, "cathedral_pass_grant")
          and len(_evs(after_hold_recs, "cathedral_pass_grant")) == 1
          and board_gd.clan_pass_held,
          (len(hold_vouched), _evs(hold_recs, "cathedral_pass_grant"), _evs(after_hold_recs, "cathedral_pass_grant")))

    # 4g: --disable-cathedral-pass suppresses GRANT
    board_off, recs_off, _ = _run(_ordinary(polls=first_vouched + 5), restore=False, pass_enabled=False)
    check("4g pass_enabled=False suppresses GRANT completely",
          not _evs(recs_off, "cathedral_pass_grant") and not board_off.clan_pass_held
          and recs_off[-1]["cathedral_pass"]["clan_gate_reason"] == "pass_disabled")

    # 4h: full_discovery revokes a held clan pass with reason=full_discovery and suppresses GRANT permanently
    fx_fd = _ordinary(polls=first_vouched + 58)
    fx_fd["changes"] = {}
    fd_poll = first_vouched + 50

    def trigger_full_discovery(b, poll):
        if poll == fd_poll:
            b.exposure_pressure = 25.0

    board_fd, recs_fd, _ = _run(
        fx_fd, restore=False,
        exposure_godark_threshold=10.0, full_discovery_threshold=20.0,
        pursuit_event_on_poll=dark_poll, inject=trigger_full_discovery,
    )
    fd_revs = [(p, e) for p, e in _evs(recs_fd, "cathedral_pass_revoke") if p == fd_poll]
    after_fd = recs_fd[fd_poll:]
    check("4h full_discovery revokes re-granted clan pass on the discovery poll (reason=full_discovery) and suppresses re-GRANT",
          recs_fd[fd_poll - 2]["cathedral_pass"]["clan_pass_held"] is True
          and recs_fd[fd_poll - 1]["full_discovery"] is True
          and len(fd_revs) == 1 and fd_revs[0][1]["reason"] == "full_discovery"
          and fd_revs[0][1]["bridge_call"] == revoke_call
          and fd_revs[0][1]["war_lab_affected"] is False
          and not board_fd.clan_pass_held
          and bool(after_fd)
          and all(r["cathedral_pass"]["clan_gate_reason"] == "full_discovery" for r in after_fd)
          and not _evs(after_fd, "cathedral_pass_grant"),
          (fd_revs, [r["cathedral_pass"] for r in recs_fd[fd_poll - 2:fd_poll + 2]]))
    return gd_log_path


def criterion_5_helix_revoke():
    print("\n[5] FixtureBridge GM-layer REVOKE (Helix) keyed on reveal flag")
    # 5a: dormant pre-reveal even at VOUCHED with forced Regard 1000
    def max_regard(b, poll):
        b.cathedral_regard = 1000.0

    board_pre, recs_pre, _ = _run(_ordinary(polls=140), restore=False, inject=max_regard)
    check("5a Helix REVOKE stays dormant pre-reveal (even VOUCHED + Regard 1000)",
          not _evs(recs_pre, "cathedral_helix_pass_revoke") and not board_pre.helix_pass_revoked
          and recs_pre[-1]["cathedral_pass"]["helix_gate_reason"] == "dormant_pre_reveal")

    # 5b: fires ONCE when item 7 descent ends in Success
    board_rev, recs_rev, log_path = _run(_ordinary(polls=220), restore=True)
    hrevs = _evs(recs_rev, "cathedral_helix_pass_revoke")
    reveal_poll = _evs(recs_rev, "cathedral_reveal_beat")[0][0]
    check("5b Helix REVOKE fires exactly once on the item-7 reveal poll",
          len(hrevs) == 1 and hrevs[0][0] == reveal_poll and board_rev.helix_pass_revoked, (hrevs, reveal_poll))
    bc = hrevs[0][1]["bridge_call"]
    check("5c Helix REVOKE payload flips Mechanoid <-> RUT_Jawa_AscendantHelix to Hostile (never Player, war_lab_affected=False)",
          bc == {"tool": "jawa/faction_relations_set", "params": {"faction": "Mechanoid", "other": "RUT_Jawa_AscendantHelix", "kind": "Hostile", "dryRun": False}}
          and hrevs[0][1]["player_goodwill_unchanged"] is True and hrevs[0][1]["war_lab_affected"] is False, bc)

    # 5d: verify defName and bridge tool signatures exist in real repo files
    helix_xml = open(HELIX_FACTION_XML, encoding="utf-8").read()
    world_tools = open(WORLD_TOOLS_CS, encoding="utf-8").read()
    probe_tools = open(PROBE_TOOLS_CS, encoding="utf-8").read()
    check("5d RUT_Jawa_AscendantHelix FactionDef + jawa/faction_relations_set + jawa/static_call exist in repo",
          "<defName>RUT_Jawa_AscendantHelix</defName>" in helix_xml
          and '"jawa/faction_relations_set"' in world_tools
          and '"jawa/static_call"' in probe_tools)
    return log_path


def criterion_6_executor_and_readonly(log_path, revoke_log_path):
    print("\n[6] Bridge verb executor (cathedral_pass_verbs.py) and read-only guard")
    records = V.load_records(log_path)
    dry = V.apply_pass_verbs(records, dry_run=True)
    types_planned = [c["event_type"] for c in dry["planned"]]
    check("6a dry-run plans GRANT + Helix REVOKE from real shadow log with 0 applied",
          dry["dry_run"] is True and dry["applied"] == 0
          and types_planned == ["cathedral_pass_grant", "cathedral_helix_pass_revoke"], dry)

    # Combine with the real clan-revoke record emitted by gm_blackboard_shadow.py in 4f and apply against a mock bridge
    real_revoke_records = [
        r for r in V.load_records(revoke_log_path)
        if any(e.get("type") == "cathedral_pass_revoke" for e in r.get("would_fire") or [])
    ]
    combined = list(records) + real_revoke_records

    class MockBridge:
        def __init__(self, fail_on=None):
            self.calls = []
            self.fail_on = fail_on

        def call(self, tool, params):
            self.calls.append((tool, params))
            if self.fail_on and tool == self.fail_on:
                return {"success": False, "error": "injected"}
            return {"success": True}

    mb = MockBridge()
    applied = V.apply_pass_verbs(combined, rb=mb, dry_run=False)
    check("6b mock apply executes all 3 ruled verbs from real shadow logs in order",
          len(real_revoke_records) == 1
          and applied["applied"] == 3
          and [c[0] for c in mb.calls] == ["jawa/static_call", "jawa/faction_relations_set", "jawa/static_call"]
          and mb.calls[2][1]["method"] == "RevokeFromAll",
          mb.calls)

    # Fail-closed guards: never touch Player, wrong method, or War Lab
    bad_cases = [
        ("Player faction target", "cathedral_helix_pass_revoke",
         {"tool": "jawa/faction_relations_set", "params": {"faction": "Mechanoid", "other": "Player", "kind": "Hostile", "dryRun": False}}),
        ("War Lab static_call", "cathedral_pass_grant",
         {"tool": "jawa/static_call", "params": {"type": "RimMandrake.Utinni.StructureInjectionsRUT.AshfallCommandCodesFlag", "method": "Seize", "args": ""}}),
        ("unknown tool", "cathedral_pass_grant",
         {"tool": "jawa/storyteller_fire", "params": {"incidentDef": "RaidEnemy"}}),
    ]
    for label, etype, bcall in bad_cases:
        mb_guard = MockBridge()
        refused = False
        try:
            V.apply_pass_verbs([{"poll": 1, "ticksGame": 0, "would_fire": [{"type": etype, "bridge_call": bcall}]}],
                               rb=mb_guard, dry_run=False)
        except ValueError:
            refused = True
        check("6c fail-closed guard refuses %s before any bridge call" % label, refused and not mb_guard.calls)

    # Bridge failure raises RuntimeError
    mb_err = MockBridge(fail_on="jawa/faction_relations_set")
    raised = False
    try:
        V.apply_pass_verbs(combined, rb=mb_err, dry_run=False)
    except RuntimeError:
        raised = True
    check("6d bridge success=False raises RuntimeError", raised)

    # Read-only guard on gm_blackboard_shadow.py
    for forbidden in ("jawa/static_call", "jawa/faction_relations_set"):
        blocked = False
        try:
            G.safe_call(MockBridge(), forbidden, {})
        except RuntimeError:
            blocked = True
        check("6e gm_blackboard_shadow safe_call still refuses %s" % forbidden, blocked)

    # Oracle-absent & CLI dry-run
    v_src = open(os.path.join(UTILS, "cathedral_pass_verbs.py"), encoding="utf-8").read()
    check("6f cathedral_pass_verbs.py is Oracle-absent (no subprocess/os.system/claude)",
          not re.search(r"\bsubprocess\b|\bPopen\b|os\.system|\bclaude\b", v_src))
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep) if not os.path.exists(os.path.join(p, "claude")))
    cli = subprocess.run([sys.executable, os.path.join(UTILS, "cathedral_pass_verbs.py"), log_path, "--dry-run"],
                         capture_output=True, text=True, env=env)
    check("6g CLI --dry-run exits 0 Oracle-absent and prints GRANT + Helix REVOKE",
          cli.returncode == 0 and "cathedral_pass_grant" in cli.stdout and "cathedral_helix_pass_revoke" in cli.stdout,
          cli.stdout + cli.stderr)


def main():
    criterion_1_harmony_and_scope()
    criterion_2_warlab_isolation()
    criterion_3_gate_matrix()
    revoke_log_path = criterion_4_clan_verbs()
    log_path = criterion_5_helix_revoke()
    criterion_6_executor_and_readonly(log_path, revoke_log_path)
    print("\n%d/%d checks passed" % (len(RAN) - len(FAILS), len(RAN)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
