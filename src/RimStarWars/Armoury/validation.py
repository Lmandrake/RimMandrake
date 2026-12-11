"""validation.py -- modcheck suite for Jawa Armoury Rebalance (mandrake.rsw.armoury).

Run with:

    python.exe src/RimMandrake/Utils/modcheck/cli.py run Armoury

SCOPE (read, not guessed): `Source/RSW_ArmourySettings.cs` -- "This mod is an
'absorbed' bundle: one assembly carrying a dozen otherwise-unrelated runtime
mechanisms, each in its own namespace." 24 toggle/tuning fields across 11
mechanisms (`CompExtraSounds`, `CrystalFormations`, `InstantHealingDrug`,
`JumppackForMeleeAI`, `KoltoTank`, `MentalBreakBlocker`, `MinePocket`,
`SecondaryMineableYield`, `SelfHediffVerb`, `Spinning_Projectile`,
`guy762_Ionization`). This is not a playtest of all
11 (spec §1: "not exhaustive") -- it grounds every toggle in what its C#
ACTUALLY does, at whatever depth is honestly reachable offline+bridge:

  TIER 1 -- real behavior, live damage/hediff read-back (the ion mechanism):
    `ionDamageEnabled`, `ionSeverity` via `guy762_InternalDamage_ion` on a
    mechanoid, read back through `jawa/list_pawns(includeHealth=True)` --
    never through the damage call's own echoed response.
  TIER 2 -- Harmony-patch PRESENCE via `jawa/harmony_patches` (a genuine
    process-wide registry read, not an echo of a request): proves the
    mechanism's Harmony patch is actually applied to the right method, which
    is the one thing that can silently fail (a method rename upstream, a
    duplicate-patch guard, load order) without any other visible symptom.
    Covers `extraSoundsEnabled`, `instantHealEnabled`(+its 2 hour sliders),
    `jumppackEnabled`(+its 2 companions), `mentalBreakBlockerEnabled`,
    `secondaryYieldEnabled`(+its 2 multipliers), `selfHediffVerbEnabled`(+its
    cooldown slider), `returningWeaponEnabled`(+its speed slider).
  TIER 3 -- def-field / spawn wiring via `jawa/get_defs` or a raw spawn: for
    mechanisms with NO Harmony patch and NO cheap live trigger
    (`CrystalFormations` is a worldgen-time-only GenStep; `KoltoTank` and
    `MinePocket` need a powered building or a completed mining job neither
    of which this suite stands up). Confirms the def actually references the
    right class/comp, which is what a typo'd `Class=` attribute breaks.

Every TIER 2/3 component is explicitly a WIRING check, not a full runtime
behavior proof, and says so in its own assertion message on failure. This is
the same register Pits' own validation.py uses for its documented gaps --
see "Still not proven" below for the complete list of what remains unproven
and why.

MW2 IS GONE, NOT A DEPENDENCY (ARMOURY_MW2_CUT_1, 2026-09-13, owner ruled cut
over gate): `kaitorisenkou.ModularWeapons2` was previously a real
undeclared dependency -- the absorbed KotOR content referenced its types
with no MayRequire gate, and a min16 test environment missing it saw those
ThingDefs silently DISCARDED at load (missing-donor-type-eats-the-def),
NREing vanilla `RecipeDefGenerator.SetIngredients`. That is no longer true:
every `ModularWeapons2.*` reference, comp block and root-tag part/mount def
was stripped from this pack's XML (0 remain; verified by grep). This mod's
test environment must NOT carry `kaitorisenkou.ModularWeapons2` for this
suite to describe the shipped game -- if it is present, the weapons/armour
under test render and behave with an inert donor mod alongside them, which
proves nothing this suite claims to prove.

`guy762.MM.KotORCore` is not a dependency either: it was absorbed into this
mod (WEAPONS_DONOR_RETIREMENT_1, 2026-09-19), and every `kotorsound_*`
SoundDef now lives in `Defs/Absorbed_KotorCore/SoundDefs/`. The test
environment is `modcheck_env.py` beside this file (MODCHECK_DONOR_ENVIRONMENTS_1):
the closure of About.xml's `<modDependencies>`, composed by `modcheck run`
through TIERS["armoury"], which forbids ModularWeapons2.

GROUNDING PER MECHANISM (source read, not guessed):
  - `CompExtraSounds/HarmonyCompExtraSounds.cs` -- Harmony id
    "jecstools.jecrell.comps.sounds", postfixes on `Verb_MeleeAttack`'s
    `SoundHitPawn`/`SoundMiss`/`SoundHitBuilding`. `guy762_gamorreanaxe`
    (Defs/Absorbed_KotorCore/.../GamorreanAxe.xml) carries the comp.
  - `CrystalFormations/GenStep_ScatterLightsaberCrystals.cs` -- gated by
    `crystalFormationsEnabled` before any map sweep; wired as GenStepDef
    `KOTOR_CrystalFormation` (order 1100).
  - `InstantHealingDrug/InstantHealingDrug.cs` -- Harmony id
    "kaitorisenkou.InstantHealingDrug", prefix/postfix on
    `JobGiver_TakeCombatEnhancingDrug.TryGiveJob`.
  - `JumppackForMeleeAI/JumppackForMeleeAI.cs` -- Harmony id
    "kaitorisenkou.JumppackForMeleeAI", a TRANSPILER on
    `JobGiver_AIFightEnemy.TryGiveJob`.
  - `KoltoTank/` -- `KoltoTankPatches.cs`'s own comment: "constructs a
    Harmony instance but never calls .Patch() on it -- genuinely a no-op...
    not a port defect." No Harmony evidence exists for this mechanism AT
    ALL; `CompKoltoTank` gates purely through `ThingComp` methods called by
    `Building_KoltoTank` itself. ThingDef `KoltoTank` carries the comp.
  - `MentalBreakBlocker/MentalBreakBlocker.cs` -- Harmony id
    "kaitorisenkou.MentalBreakBlocker", prefix on
    `MentalStateHandler.TryStartMentalState`.
  - `MinePocket/MinePocketJob.cs` -- no Harmony; `TryMakePreToilReservations`
    gates the whole job on `minePocketEnabled` directly. JobDef
    `MinePocket_Job` -> `driverClass MinePocket.MinePocketJob`.
  - `SecondaryMineableYield/SecondaryMineableYield.cs` -- Harmony id
    "kaitorisenkou.SecondaryMineableYield", postfixes on `Mineable`'s
    `TrySpawnYield` and `PreApplyDamage`. `KOTOR_StygiumCrystal`
    (Defs/.../KotORResource_Stygium.xml) carries
    `SecondaryMineableYield.ModExtension_SecondaryMineableYield`.
  - `SelfHediffVerb/SelfHediffVerb.cs` -- Harmony id
    "kaitorisenkou.SelfHediffVerb", patches `Verb.EquipmentSource`'s getter.
    `guy762_stealthbelt` (and two sibling belts) carry
    `VerbProperties_SelfHediff` + `CompProperties_VerbWithCooltime`.
  - `Spinning_Projectile/HarmonyPatches.cs` -- Harmony id
    "Weapon_Spinning_Projectile", postfix on
    `PawnRenderUtility.CarryWeaponOpenly`. 🔴 THE FILE'S OWN HEADER: "nothing
    in this assembly ever sets ThingComp_ReturningWeapon.IsThrowingWeapon to
    true -- no ThingDef points a Verb at SpinningWeaponProjectile... The
    postfix below is therefore currently a no-op even once it actually
    runs." The advertised "weapon flies out and returns" behavior
    (`returningWeaponEnabled`'s own Mod Settings description) is DEAD CODE
    as shipped -- this suite proves the one reachable half (the patch is
    applied) and explicitly does NOT claim the feature works, because by the
    mod's own admission it currently cannot.
  - `guy762_Ionization/DamageWorker_RaceHediffBase.cs` +
    `Defs/Absorbed_KotorCore/DamageDefs/Absorbed_KotorCore_SpecialDamages.xml`
    -- `guy762_InternalDamage_ion` (workerClass
    `guy762_Ionization.DamageWorker_Ionization`, `harmsHealth: false`) adds
    `guy762_IonizationBuildup` at `severityFixed 0.03 * ionSeverity` to any
    mechanoid it hits, gated by `ionDamageEnabled`.
  - `guy762_Ionization/DamageWorker_KotORPlasmaGrenade.cs` -- gates
    `FireUtility.TryStartFireIn` on `plasmaGrenadeFires`, but ONLY inside
    `ExplosionAffectCell` -- i.e. only a real explosion (`GenExplosion`)
    reaches it, never a direct `jawa/damage` hit. Wiring-only for this one;
    see "Still not proven".

Still not proven / likely first-live-run corrections:
  1. Every TIER 2/3 "Harmony patch present" or "def references the right
     class" check proves WIRING, not the mechanism's actual runtime effect
     (an AI actually jumping, a drug actually getting used, a mine actually
     getting defused, a tank actually healing). None of those are exercised
     live here -- they need a real combat/job/power scenario this suite does
     not stand up.
  2. `instantHealReuseHours`, `instantHealRecentHarmHours`,
     `jumppackFlankRanged`, `jumppackDistanceFactor`, `secondaryYieldChance`,
     `secondaryYieldAmount`, `selfHediffCooldown`, `returningWeaponSpeed`,
     `crystalAbundance`, `koltoHealSpeed`, `minePocketDefuseTime` are floor
     entries riding the SAME wiring evidence as their subsystem's main
     toggle -- none of these tuning numbers is independently verified,
     because none has a bridge read-back and `t.set_setting` is assumed
     blocked by the same static-field reflection gap Pits' own suite and
     JawaIonWeapons' suite both already found (`RSW_ArmourySettings`'s
     fields are `public static` the same way).
  3. `plasmaGrenadeFires` -- no bridge tool triggers a real `GenExplosion` at
     a cell that this suite found; only the DamageDef's `workerClass` field
     is checked. The actual "does it start fires" behavior needs a live
     explosion, not attempted here.
  4. `koltoHealEnabled`/`koltoHealSpeed` -- confirms the `KoltoTank` ThingDef
     spawns without a Config error (which a broken `Class=` on its comp
     would cause) but does not power it, put a pawn inside it, or wait for a
     heal tick.
  5. `crystalFormationsEnabled`/`crystalAbundance` -- GenStepDef wiring only;
     this suite never generates a new map, so the actual scatter never runs.
  6. `secondaryYieldEnabled`/`Chance`/`Amount` -- `TrySpawnYield` fires when
     vanilla mining COMPLETES a mineable, which this suite does not
     simulate (a `jawa/damage` hit does not run the mining job's own
     completion path); wiring-only.
"""
import os as _os
import sys as _sys

_UTILS = _os.path.normpath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "RimMandrake", "Utils"))
if _os.path.isdir(_UTILS) and _UTILS not in _sys.path:
    _sys.path.insert(0, _UTILS)
from modcheck import Suite, ExpectationFailed, RowDone

suite = Suite("Armoury")
suite.toggles = [
    "extraSoundsEnabled",
    "crystalFormationsEnabled", "crystalAbundance",
    "instantHealEnabled", "instantHealReuseHours", "instantHealRecentHarmHours",
    "jumppackEnabled", "jumppackFlankRanged", "jumppackDistanceFactor",
    "koltoHealEnabled", "koltoHealSpeed",
    "mentalBreakBlockerEnabled",
    "minePocketEnabled", "minePocketDefuseTime",
    "secondaryYieldEnabled", "secondaryYieldChance", "secondaryYieldAmount",
    "selfHediffVerbEnabled", "selfHediffCooldown",
    "returningWeaponEnabled", "returningWeaponSpeed",
    "ionDamageEnabled", "ionSeverity", "plasmaGrenadeFires",
    "durasteelAlloyEnabled",
    "dooniumAsteroidEnabled", "dooniumSmeltEnabled", "phrikSmeltEnabled", "slagRemeltAboardEnabled",
]

ION_DAMAGE = "guy762_InternalDamage_ion"
ION_HEDIFF = "guy762_IonizationBuildup"


# ------------------------------------------------------------------ helpers
def _harmony_owner_present(t, type_name, method_name, owner):
    """READ ONLY, process-wide (spec: an independent channel, not an echo).
    Raises unless `owner` appears on some prefix/postfix/transpiler/finalizer
    of `type_name`(.`method_name`)."""
    r = t.bridge_call("jawa/harmony_patches", typeName=type_name, methodName=method_name)
    # HarmonyPatches' own instrument-blind Fail() nests the flag under
    # `details` (JawaBenchTerrainTools.cs's shared Fail(message, extra) shape
    # is {success, message, details=extra}) -- there is no top-level
    # "harmonyError" key, so this guard never fired and a genuinely blind
    # instrument fell through to the generic "no patch found" raise below,
    # misreporting an instrument failure as a missing patch.
    harmony_err = ((r or {}).get("details") or {}).get("harmonyError")
    if harmony_err:
        raise ExpectationFailed(
            "jawa/harmony_patches itself failed (%r) -- THIS INSTRUMENT IS BLIND, "
            "not proof the patch is missing" % (harmony_err,))
    methods = (r or {}).get("methods") or []
    for m in methods:
        for bucket in ("prefixes", "postfixes", "transpilers", "finalizers"):
            for p in (m.get(bucket) or []):
                if p.get("owner") == owner:
                    return r
    raise ExpectationFailed(
        "no Harmony patch owned by %r found on %s.%s -- methods seen: %r"
        % (owner, type_name, method_name or "*", methods))


def _def_field(t, def_ref, field):
    r = t.bridge_call("jawa/get_defs", defs=def_ref, fields=field)
    rows = (r or {}).get("defs") or []
    if (r or {}).get("notFound"):
        raise ExpectationFailed("%s did not resolve: %r" % (def_ref, r.get("notFound")))
    if not rows:
        raise ExpectationFailed("jawa/get_defs(%s) returned no rows: %r" % (def_ref, r))
    return (rows[0].get("fields") or {}).get(field)


def _class_wired(t, def_ref, xml_rel, needle):
    """A System.Type field (driverClass / workerClass) cannot be read through jawa/get_defs ('(no such field)' -- a
    failed instrument, not a wiring failure: load 14 FAILED three loaded defs on it). So: the shipped XML must carry
    `needle`, and the LIVE def must have resolved (foundCount 1; an unresolvable class discards or errors the def)."""
    import os as _o
    path = _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), "Defs", *xml_rel.split("/"))
    if needle not in open(path, encoding="utf-8").read():
        raise ExpectationFailed("%s no longer carries %s" % (xml_rel, needle))
    r = t.bridge_call("jawa/get_defs", defs=def_ref)
    if t.session is not None and (not r or not r.get("success") or r.get("foundCount") != 1):
        raise ExpectationFailed("%s did not load: %r" % (def_ref, r))


# ----------------------------------------------------------------- Tier 1
@suite.chain("ion_damage_mechanism")
def ion_damage_mechanism(t):
    """The one mechanism in this mod with a cheap, real, live proof: hit an
    actual mechanoid with the actual wired DamageDef and read the resulting
    hediff back independently."""
    t.clear_area(size=20)
    mech = t.spawn_pawn("Mech_Scyther", hostile=True)

    with t.component("ion_damage_adds_buildup_hediff", toggle="ionDamageEnabled"):
        before = t.bridge_call("jawa/damage", damageDef=ION_DAMAGE, amount=8,
                               thingId=mech, allowColonists=False)
        row = ((before or {}).get("targets") or (before or {}).get("results") or [{}])[0]
        if row.get("dead"):
            raise ExpectationFailed("mechanoid died from a harmsHealth=false damage def")
        if row.get("hitPointsAfter") != row.get("hitPointsBefore"):
            raise ExpectationFailed(
                "hit points moved on a harmsHealth=false damage def: before=%r after=%r"
                % (row.get("hitPointsBefore"), row.get("hitPointsAfter")))
        pawns = t.bridge_call("jawa/list_pawns", includeHealth=True, limit=50)
        target = next((p for p in (pawns or {}).get("pawns") or [] if p.get("id") == mech), None)
        if target is None:
            raise ExpectationFailed("%s not found in jawa/list_pawns" % mech)
        sev = next((h.get("severity", 0.0) for h in
                    ((target.get("health") or {}).get("hediffs") or [])
                    if h.get("def") == ION_HEDIFF), 0.0)
        if sev <= 0:
            raise ExpectationFailed(
                "%s never appeared on the mechanoid after an ion hit -- "
                "ionDamageEnabled's gate on DamageWorker_RaceHediffBase did not fire"
                % ION_HEDIFF)
        t.screenshot()

    with t.component("ion_severity_matches_default_rate", toggle="ionSeverity"):
        # A SECOND hit, same pawn: severity should have grown by roughly the
        # shipped 0.03 * ionSeverity(default 1.0) again.
        t.bridge_call("jawa/damage", damageDef=ION_DAMAGE, amount=8,
                      thingId=mech, allowColonists=False)
        pawns = t.bridge_call("jawa/list_pawns", includeHealth=True, limit=50)
        target = next((p for p in (pawns or {}).get("pawns") or [] if p.get("id") == mech), None)
        sev = next((h.get("severity", 0.0) for h in
                    ((target.get("health") or {}).get("hediffs") or [])
                    if h.get("def") == ION_HEDIFF), 0.0)
        # Two hits at severityFixed 0.03 -> ~0.06, loose band for engine rounding.
        if not (0.03 <= sev <= 0.15):
            raise ExpectationFailed(
                "after 2 ion hits, %s severity read %r -- expected roughly 0.06 "
                "(2 * 0.03 severityFixed * default ionSeverity 1.0)" % (ION_HEDIFF, sev))


import contextlib as _contextlib


@_contextlib.contextmanager
def _pure(t, name, **kw):
    """t.component() for a PURE READ (a Harmony-registry / def read that shares no state with its neighbours): a FAIL
    does not poison the next component. Without this one dead donor patch (JumppackForMeleeAI throws in its static
    constructor on this list, FULL_LOAD_RESIDUE_TRIAGE_1) left 10 harmony and 6 def components UNMEASURED (load 13)."""
    before = t.upstream_failed
    with t.component(name, **kw) as tt:
        yield tt
    if not before:
        t.upstream_failed = False


# ----------------------------------------------------------------- Tier 2
@suite.chain("harmony_wiring")
def harmony_wiring(t):
    """No pawns. Every component here reads Harmony's own process-wide patch
    registry (`jawa/harmony_patches`) -- see module docstring TIER 2. A
    missing entry means the mechanism's Harmony patch never applied, which
    is invisible any other way short of decompiling the running process."""
    t.clear_area(size=10)

    with _pure(t, "extra_sounds_patches_melee_verb", toggle="extraSoundsEnabled"):
        _harmony_owner_present(t, "Verb_MeleeAttack", "SoundHitPawn",
                               "jecstools.jecrell.comps.sounds")

    with _pure(t, "instant_heal_patches_combat_drug_ai", toggle="instantHealEnabled"):
        _harmony_owner_present(t, "JobGiver_TakeCombatEnhancingDrug", "TryGiveJob",
                               "kaitorisenkou.InstantHealingDrug")
    with _pure(t, "instant_heal_reuse_hours_floor", toggle="instantHealReuseHours"):
        _harmony_owner_present(t, "JobGiver_TakeCombatEnhancingDrug", "TryGiveJob",
                               "kaitorisenkou.InstantHealingDrug")
    with _pure(t, "instant_heal_recent_harm_floor", toggle="instantHealRecentHarmHours"):
        _harmony_owner_present(t, "JobGiver_TakeCombatEnhancingDrug", "TryGiveJob",
                               "kaitorisenkou.InstantHealingDrug")

    with _pure(t, "jumppack_patches_ai_fight_enemy", toggle="jumppackEnabled"):
        _harmony_owner_present(t, "JobGiver_AIFightEnemy", "TryGiveJob",
                               "kaitorisenkou.JumppackForMeleeAI")
    with _pure(t, "jumppack_flank_ranged_floor", toggle="jumppackFlankRanged"):
        _harmony_owner_present(t, "JobGiver_AIFightEnemy", "TryGiveJob",
                               "kaitorisenkou.JumppackForMeleeAI")
    with _pure(t, "jumppack_distance_factor_floor", toggle="jumppackDistanceFactor"):
        _harmony_owner_present(t, "JobGiver_AIFightEnemy", "TryGiveJob",
                               "kaitorisenkou.JumppackForMeleeAI")

    with _pure(t, "mental_break_blocker_patches_try_start", toggle="mentalBreakBlockerEnabled"):
        _harmony_owner_present(t, "MentalStateHandler", "TryStartMentalState",
                               "kaitorisenkou.MentalBreakBlocker")

    with _pure(t, "secondary_yield_patches_mineable", toggle="secondaryYieldEnabled"):
        _harmony_owner_present(t, "Mineable", "TrySpawnYield",
                               "kaitorisenkou.SecondaryMineableYield")
    with _pure(t, "secondary_yield_chance_floor", toggle="secondaryYieldChance"):
        _harmony_owner_present(t, "Mineable", "TrySpawnYield",
                               "kaitorisenkou.SecondaryMineableYield")
    with _pure(t, "secondary_yield_amount_floor", toggle="secondaryYieldAmount"):
        _harmony_owner_present(t, "Mineable", "TrySpawnYield",
                               "kaitorisenkou.SecondaryMineableYield")

    with _pure(t, "self_hediff_verb_patches_equipment_source", toggle="selfHediffVerbEnabled"):
        _harmony_owner_present(t, "Verb", None, "kaitorisenkou.SelfHediffVerb")
    with _pure(t, "self_hediff_cooldown_floor", toggle="selfHediffCooldown"):
        _harmony_owner_present(t, "Verb", None, "kaitorisenkou.SelfHediffVerb")

    with _pure(t, "returning_weapon_patches_carry_openly", toggle="returningWeaponEnabled"):
        # See module docstring: the feature this gates is currently DEAD CODE
        # by the source's own admission (nothing ever sets IsThrowingWeapon).
        # This proves only that the Harmony patch itself is applied.
        _harmony_owner_present(t, "PawnRenderUtility", "CarryWeaponOpenly",
                               "Weapon_Spinning_Projectile")
    with _pure(t, "returning_weapon_speed_floor", toggle="returningWeaponSpeed"):
        _harmony_owner_present(t, "PawnRenderUtility", "CarryWeaponOpenly",
                               "Weapon_Spinning_Projectile")


# ----------------------------------------------------------------- Tier 3
@suite.chain("def_and_spawn_wiring")
def def_and_spawn_wiring(t):
    """No Harmony evidence exists for these three mechanisms (KoltoTank's
    own Harmony instance is a documented no-op; MinePocket and
    CrystalFormations gate directly in a JobDriver/GenStep, not a patch).
    Falls back to def-field reads and, for KoltoTank, an actual spawn."""
    t.clear_area(size=10)

    with _pure(t, "crystal_genstep_wired", toggle="crystalFormationsEnabled"):
        # jawa/get_defs shows a GenStep as its FIELDS (groups, order...) and never names the class, so the class is
        # asserted from the shipped XML and the LIVE half proves the def resolved with a real, non-null genStep object
        # (an unresolvable Class= discards the whole def). Load 13: the old read of 'genStep' as a class name gave
        # '(no such field)' and FAILED a def that was wired and loaded.
        import os as _o
        xml_path = _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), "Defs", "Absorbed_KotorCore",
                                "ThingDefs_Resources", "Absorbed_KotorCore_CrystalMapGenerator.xml")
        if 'Class="CrystalFormations.GenStep_ScatterLightsaberCrystals"' not in open(xml_path, encoding="utf-8").read():
            raise ExpectationFailed("KOTOR_CrystalFormation's genStep no longer names CrystalFormations.GenStep_ScatterLightsaberCrystals")
        r = t.bridge_call("jawa/get_defs", defs="GenStepDef/KOTOR_CrystalFormation", deep=True)
        if t.session is not None:
            rows = (r or {}).get("defs") or []
            gs = ((rows[0].get("fields") or {}).get("genStep")) if rows else None
            if (r or {}).get("notFound") or not isinstance(gs, dict) or "groups" not in gs:
                raise ExpectationFailed("GenStepDef/KOTOR_CrystalFormation did not load with a populated genStep: %r" % (r,))
    with _pure(t, "crystal_abundance_floor", toggle="crystalAbundance"):
        cls = _def_field(t, "GenStepDef/KOTOR_CrystalFormation", "genStep")
        if cls is None:
            raise ExpectationFailed("GenStepDef/KOTOR_CrystalFormation.genStep did not resolve")

    with _pure(t, "mine_pocket_job_wired", toggle="minePocketEnabled"):
        _class_wired(t, "JobDef/MinePocket_Job", "Absorbed_KotorCore/Absorbed_KotorCore_JobDefs_misc.xml",
                     "<driverClass>MinePocket.MinePocketJob</driverClass>")
    with _pure(t, "mine_pocket_defuse_time_floor", toggle="minePocketDefuseTime"):
        _class_wired(t, "JobDef/MinePocket_Job", "Absorbed_KotorCore/Absorbed_KotorCore_JobDefs_misc.xml",
                     "<driverClass>MinePocket.MinePocketJob</driverClass>")

    kolto_cell = None
    with _pure(t, "kolto_tank_spawns_with_comp", toggle="koltoHealEnabled"):
        if t.session is not None:
            cells = t.spawn("KoltoTank", count=1)
            if not cells:
                raise ExpectationFailed("t.spawn('KoltoTank') produced no cells")
            x, z = cells[0]
            kolto_cell = (x, z)
            present = t.session.things_at(x, z)
            if "KoltoTank" not in present:
                raise ExpectationFailed(
                    "KoltoTank not found at its own spawn cell (%d,%d) after spawning -- "
                    "either the ThingDef or its CompProperties_KoltoTank failed to load: %r"
                    % (x, z, present))
            t.screenshot()
    with _pure(t, "kolto_heal_speed_floor", toggle="koltoHealSpeed"):
        if t.session is not None:
            cell = kolto_cell or t.anchor
            present = t.session.things_at(*cell)
            if "KoltoTank" not in present:
                raise ExpectationFailed("KoltoTank no longer present at %r for the floor check" % (cell,))

    with _pure(t, "plasma_grenade_damagedef_wired", toggle="plasmaGrenadeFires"):
        _class_wired(t, "DamageDef/guy762_GrenadeDamage_plasma",
                     "Absorbed_KotorCore/DamageDefs/Absorbed_KotorCore_GrenadeDamages.xml",
                     "<workerClass>guy762_Ionization.DamageWorker_KotORPlasmaGrenade</workerClass>")


# ------------------------------------------------- the melee ladder landed (NORTHSTAR_PARTIAL_GAPS_FILL_1)
# The audit's headline gap: "the weapon-ladder rebalance has no component asserting any weapon damage value".
# Armoury_MeleePower.xml is GENERATED (gen_armoury_patch.py): every `tools/li[label=L]/power` it writes is read
# here and compared to the live tool power of each patched def that is loaded (`get_defs fields=tools deep` --
# Tool.power is public). Our absorbed weapons (guy762_*, RSW_JDSA_*) must ALL be loaded and patched; a donor's
# defs (OuterRim_*) count only when that donor is active. RANGED damage is NOT readable this way:
# ProjectileProperties.damageAmountBase is PRIVATE (RimSage 2026-10-03) and DeepSerializeValue reflects public
# fields only, so Armoury_RangedDamage.xml's ladder stays unasserted live until a [Tool] reads GetDamageAmount.
import os as _os
import re as _re
import xml.etree.ElementTree as _ET

_MELEE_PATCH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "Patches", "Armoury_MeleePower.xml")
_TOOL_XPATH = _re.compile(r'^/Defs/ThingDef\[defName="([^"]+)"\]/tools/li\[label="([^"]+)"\]/power$')


def melee_targets(path=_MELEE_PATCH):
    """{defName: {toolLabel: power}} from every PatchOperationReplace on a tool's power in the melee patch."""
    out = {}
    for op in _ET.parse(path).getroot().iter("li"):
        if not op.get("Class", "").endswith("PatchOperationReplace"):
            continue
        m = _TOOL_XPATH.match((op.findtext("xpath") or "").strip())
        val = op.find("value/power")
        if m and val is not None and (val.text or "").strip():
            out.setdefault(m.group(1), {})[m.group(2)] = float(val.text)
    return out


def _ours(name):
    return name.startswith(("guy762_", "RSW_"))


@suite.chain("melee_ladder_landed")
def melee_ladder_landed(t):
    """Every generated melee power value is the live value on every loaded patched weapon."""
    with t.component("melee_patch_powers_are_live", beyond_toggle=True):
        targets = melee_targets()
        ours = sorted(n for n in targets if _ours(n))
        if len(ours) < 10 or "guy762_vsword" not in ours:
            raise ExpectationFailed("the melee patch parse is blind: %d of our own defs (%s)" % (len(ours), ours))
        r = t.bridge_call("jawa/get_defs", defs=";".join("ThingDef/%s" % n for n in sorted(targets)),
                          fields="tools", deep=True)
        if t.session is not None and not t.upstream_failed:
            if not (r or {}).get("success"):
                raise ExpectationFailed("get_defs failed: %r" % r)
            missing = set(r.get("notFound") or [])
            lost = [n for n in ours if n in missing]
            if lost:
                raise ExpectationFailed("our own absorbed weapons are not loaded: %s" % lost)
            rows = dict((row.get("defName"), row) for row in (r.get("defs") or []))
            bad, checked = [], 0
            for name, want in sorted(targets.items()):
                if name not in rows:
                    continue                                   # a donor def whose mod is not active
                tools = ((rows[name].get("fields") or {}).get("tools")) or []
                live = dict((str(tl.get("label")), tl.get("power")) for tl in tools if isinstance(tl, dict))
                for label, power in sorted(want.items()):
                    checked += 1
                    got = live.get(label)
                    try:
                        ok = got is not None and abs(float(got) - power) < 1e-3
                    except (TypeError, ValueError):
                        ok = False
                    if not ok:
                        bad.append("%s/%s: patch %g, live %r" % (name, label, power, got))
            if checked == 0:
                raise ExpectationFailed("compared no tool power at all")
            if bad:
                raise ExpectationFailed("%d of %d patched melee powers are not live (patch did not apply, or a "
                                        "later patch overrides): %s" % (len(bad), checked, "; ".join(bad[:12])))


# ------------------------------------------------- the ranged ladder landed (ARMOURY_PROJECTILE_DAMAGE_TOOL_1)
# ProjectileProperties.damageAmountBase is PRIVATE, so get_defs cannot read it; jawa/projectile_damage (JawaBench,
# JawaBenchProjectileTools.cs) returns the raw private field. Every PatchOperationReplace on
# /Defs/ThingDef[defName=X]/projectile/damageAmountBase in the GENERATED Armoury_RangedDamage.xml is compared to it.
# Required: every def this mod DECLARES (its own Defs/) and every def under a Ludeon FindMod (all DLC assumed).
# A donor group counts only when its defs are loaded, and a group partly loaded is a FAIL (its siblings prove the
# donor active). 🔴 An op on a def we declare must not sit under a donor FindMod: when that donor is not loaded
# the op never runs and our own def keeps the unpatched value (FindMod returns true on no match, so silently).
_RANGED_PATCH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "Patches", "Armoury_RangedDamage.xml")
_DMG_XPATH = _re.compile(r'^/Defs/ThingDef\[defName="([^"]+)"\]/projectile/damageAmountBase$')
_LUDEON_MOD_NAMES = {"Core", "Royalty", "Ideology", "Biotech", "Anomaly", "Odyssey"}


def ranged_targets(path=_RANGED_PATCH):
    """[(defName, value, guard)] where guard is the FindMod's mod name, or None for a def-guarded (own) op."""
    out = []
    for op in _ET.parse(path).getroot().findall("Operation"):
        mods = [li.text for li in op.findall("mods/li")]
        guard = mods[0] if op.get("Class", "").endswith("PatchOperationFindMod") and mods else None
        for li in op.iter("li"):
            if not li.get("Class", "").endswith("PatchOperationReplace"):
                continue
            m = _DMG_XPATH.match((li.findtext("xpath") or "").strip())
            val = li.find("value/damageAmountBase")
            if m and val is not None and (val.text or "").strip():
                out.append((m.group(1), int(val.text), guard))
    return out


def own_declared_defnames(defs_dir=None):
    """Every defName a ThingDef in this mod's own Defs/ declares (the absorbed KotOR/JDS/OPTurret sets included)."""
    defs_dir = defs_dir or _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "Defs")
    names = set()
    for dp, _dn, fns in _os.walk(defs_dir):
        for fn in fns:
            if not fn.endswith(".xml"):
                continue
            try:
                root = _ET.parse(_os.path.join(dp, fn)).getroot()
            except _ET.ParseError:
                continue
            for td in root.iter("ThingDef"):
                n = td.findtext("defName")
                if n:
                    names.add(n.strip())
    return names


@suite.chain("ranged_ladder_landed")
def ranged_ladder_landed(t):
    """Every generated projectile damageAmountBase is the live raw value on every loaded patched projectile."""
    targets = ranged_targets()
    own = own_declared_defnames()
    with t.component("own_ranged_ops_carry_no_donor_guard", beyond_toggle=True):
        if not targets or not own:
            raise ExpectationFailed("the ranged patch / own-def parse is blind: %d ops, %d own defs"
                                    % (len(targets), len(own)))
        bad = sorted("%s (under FindMod '%s')" % (n, g) for n, _v, g in targets
                     if n in own and g is not None and g not in _LUDEON_MOD_NAMES)
        if bad:
            raise ExpectationFailed("%d op(s) on defs this mod declares sit under a donor FindMod, so they never run "
                                    "when that donor is not loaded: %s" % (len(bad), "; ".join(bad)))
    with t.component("ranged_patch_damage_is_live", beyond_toggle=True):
        if len(targets) < 20 or not any(n in own for n, _v, _g in targets):
            raise ExpectationFailed("the ranged patch parse is blind: %d ops, %d on our own defs"
                                    % (len(targets), sum(1 for n, _v, _g in targets if n in own)))
        r = t.bridge_call("jawa/projectile_damage", defs=";".join(sorted({n for n, _v, _g in targets})))
        if t.session is not None and not t.upstream_failed:
            if not (r or {}).get("success"):
                raise ExpectationFailed("projectile_damage failed: %r" % r)
            missing = set(r.get("notFound") or [])
            rows = dict((row.get("defName"), row) for row in (r.get("rows") or []) if row.get("found"))
            required = sorted({n for n, _v, g in targets if n in own or g is None or g in _LUDEON_MOD_NAMES})
            lost = [n for n in required if n in missing]
            if lost:
                raise ExpectationFailed("required projectiles are not loaded: %s" % lost)
            groups = {}
            for n, _v, g in targets:
                if g is not None and g not in _LUDEON_MOD_NAMES and n not in own:
                    groups.setdefault(g, set()).add(n)
            partial = ["%s: %s missing of %d" % (g, sorted(ns & missing), len(ns))
                       for g, ns in sorted(groups.items()) if (ns & missing) and (ns - missing)]
            if partial:
                raise ExpectationFailed("a donor group is partly loaded: %s" % "; ".join(partial))
            bad, checked = [], 0
            for n, want, _g in targets:
                if n not in rows:
                    continue                                   # a donor def whose mod is not active
                checked += 1
                row = rows[n]
                got = row.get("damageAmountBase")
                if not row.get("isProjectile"):
                    bad.append("%s: not a projectile" % n)
                    continue
                try:
                    ok = int(got) == want
                except (TypeError, ValueError):
                    ok = False
                if not ok:
                    bad.append("%s: patch %d, live %r" % (n, want, got))
            if checked == 0:
                raise ExpectationFailed("compared no projectile at all")
            if bad:
                raise ExpectationFailed("%d of %d patched projectile damages are not live (patch did not apply, or a "
                                        "later patch overrides): %s" % (len(bad), checked, "; ".join(bad[:12])))


# ------------------------------------------------- alloy forge durasteel (SHIP_ALLOY_FORGE_1)
_DURASTEEL_PATCH = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "Patches", "RSW_AlloyForge_Durasteel.xml")


def durasteel_static():
    """Offline: the patch adds RSW_AlloyDurasteel (Steel + RSW_Zersium -> RSW_Durasteel), carries no research of its
    own, prepends it to the forge's processor, and the whole thing is conditional on RSW_Durasteel existing."""
    bad = []
    root = _ET.parse(_DURASTEEL_PATCH).getroot()
    cond = [o for o in root.iter() if o.get("Class") == "PatchOperationConditional"]
    if not cond or (cond[0].findtext("xpath") or "").strip() != '/Defs/ThingDef[defName="RSW_Durasteel"]':
        bad.append("not conditional on RSW_Durasteel")
    procs = list(root.iter("PipeSystem.ProcessDef"))
    if len(procs) != 1 or procs[0].findtext("defName") != "RSW_AlloyDurasteel":
        return bad + ["RSW_AlloyDurasteel ProcessDef missing"]
    p = procs[0]
    ins = sorted(li.findtext("thing") for li in p.findall("ingredients/li"))
    if ins != ["RSW_Zersium", "Steel"]:
        bad.append("ingredients %r, want Steel + RSW_Zersium" % ins)
    if [li.findtext("thing") for li in p.findall("results/li")] != ["RSW_Durasteel"]:
        bad.append("result is not RSW_Durasteel")
    if p.find("researchPrerequisites") is not None:
        bad.append("durasteel carries its own research; the forge is its only gate")
    adds = [o for o in root.iter() if o.get("Class") == "PatchOperationAdd" and "VFEFactory_AutomatedAlloyForge" in (o.findtext("xpath") or "")]
    if not adds or adds[0].findtext("order") != "Prepend" or "RSW_AlloyDurasteel" not in [li.text for li in adds[0].iter("li")]:
        bad.append("RSW_AlloyDurasteel is not prepended to the forge's processes")
    return bad


@suite.chain("alloy_forge_durasteel")
def alloy_forge_durasteel(t):
    with t.component("durasteel_patch_shape", beyond_toggle=True):
        bad = durasteel_static()
        if bad:
            raise ExpectationFailed("; ".join(bad))
    with t.component("durasteel_on_the_forge", toggle="durasteelAlloyEnabled"):
        if t.session is None:
            return
        r = t.bridge_call("jawa/get_defs", defs="ThingDef/RSW_Durasteel")
        if not r or not r.get("success"):
            t.upstream_reason = "UNMEASURED: get_defs failed: %r" % (r,)
            t.upstream_failed = True
            return
        if r.get("foundCount") != 1:
            t.upstream_reason = "UNMEASURED: RSW_Durasteel not defined yet (CANON_MATERIALS_BUILD_1); the patch is inert by design"
            t.upstream_failed = True
            return
        # deep=True: list fields otherwise read back as bare type names (WreckedMachines validation, MEASURED 2026-10-07).
        f = t.bridge_call("jawa/get_defs", defs="ThingDef/VFEFactory_AutomatedAlloyForge", fields="comps", deep=True)
        rows = (f or {}).get("defs") or []
        if not rows:
            t.upstream_reason = "UNMEASURED: could not read the forge's comps: %r" % (f,)
            t.upstream_failed = True
            return
        comps = str((rows[0].get("fields") or {}).get("comps"))
        if "RSW_AlloyDurasteel" not in comps:
            raise ExpectationFailed("RSW_Durasteel exists but RSW_AlloyDurasteel is not on the forge: %s" % comps[:300])


# ------------------------------------------------- donor durasteel conversion (CANON_MATERIALS_BUILD_1 L2)
_ARMOURY_DIR = _os.path.dirname(_os.path.abspath(__file__))


def durasteel_convert_static(patch_path=None, defs_dir=None):
    """Offline: no source def still names KOTOR_AlloyDurasteel, the donor-conversion patch removes the steel+uranium
    recipes and the donor def, and it carries one Replace for EVERY stack count the source now spends on RSW_Durasteel
    (a count the patch lacks would leave the donor def named after it is removed)."""
    import re as _re
    patch_path = patch_path or _os.path.join(_ARMOURY_DIR, "Patches", "RSW_DurasteelConvert.xml")
    defs_dir = defs_dir or _os.path.join(_ARMOURY_DIR, "Defs")
    bad, counts = [], set()
    for d, _, fs in _os.walk(defs_dir):
        for f in fs:
            if not f.endswith(".xml") or f == "RSW_Durasteel.xml":   # that file's comment cites the donor by name
                continue
            t = open(_os.path.join(d, f), encoding="utf-8").read()
            if "KOTOR_AlloyDurasteel" in t:
                bad.append("%s still names KOTOR_AlloyDurasteel" % f)
            if "kotor_IngotDurasteel" in t:
                bad.append("%s still carries kotor_IngotDurasteel" % f)
            counts.update(int(n) for n in _re.findall(r"<RSW_Durasteel>(\d+)</RSW_Durasteel>", t))
    root = _ET.parse(patch_path).getroot()
    xps = [o.findtext("xpath") or "" for o in root.iter("Operation")]
    have = set(int(n) for x in xps for n in _re.findall(r'KOTOR_AlloyDurasteel\[text\(\)="(\d+)"\]', x))
    for need in sorted(counts - have):
        bad.append("patch has no Replace for stack count %d" % need)
    joined = "\n".join(xps) + "\n"
    for must in ("kotor_IngotDurasteel_recipe", "kotor_IngotDurasteel_10xrecipe", 'defName="KOTOR_AlloyDurasteel"', "/Defs//KOTOR_AlloyDurasteel\n"):
        if must not in joined:
            bad.append("patch does not remove %s" % must)
    return bad


def durasteel_outerrim_static(patch_path=None):
    """Offline: the OuterRim conversion patch is well formed: every count Replace keeps its count, li/thingDef/
    mineableThing/thing forms are covered and the donor def is removed."""
    import re as _re
    patch_path = patch_path or _os.path.join(_ARMOURY_DIR, "Patches", "RSW_DurasteelConvert_OuterRim.xml")
    bad, root = [], _ET.parse(patch_path).getroot()
    seen = set()
    for o in root.iter("Operation"):
        xp = o.findtext("xpath") or ""
        m = _re.search(r'OuterRim_Durasteel\[text\(\)="(\d+)"\]', xp)
        if m:
            seen.add(m.group(1))
            if (o.findtext("value/RSW_Durasteel") or "") != m.group(1):
                bad.append("count %s Replace writes %r" % (m.group(1), o.findtext("value/RSW_Durasteel")))
    if len(seen) < 20:
        bad.append("only %d count Replaces" % len(seen))
    xs = "\n".join(o.findtext("xpath") or "" for o in root.iter("Operation")) + "\n"
    # mineableThing/thing: the producers effective_def_lint.py's removed_refs found (LKDurasteel_Ore, WorkSite_Mining)
    for must in ('li[text()="OuterRim_Durasteel"]', 'thingDef[text()="OuterRim_Durasteel"]', 'defName="OuterRim_Durasteel"',
                 '/Defs//OuterRim_Durasteel\n', 'mineableThing[text()="OuterRim_Durasteel"]', '/thing[text()="OuterRim_Durasteel"]'):
        if must not in xs:
            bad.append("patch lacks " + must)
    return bad


def plasteel_cut_static(defs_dirs=None, patch_path=None):
    """Offline: no source def defines a plasteel-making recipe other than the alloy forge's, and the donor cut patch names
    both kotor_Plasteel recipes and Rimefeller's Make_PlasteelComposite (steel + synthylene -> UncuredPlasteel)."""
    import re as _re
    root = _os.path.dirname(_ARMOURY_DIR)
    defs_dirs = defs_dirs or [_os.path.join(_ARMOURY_DIR, "Defs"), _os.path.join(root, "..", "RimUtinni", "ResearchRetag", "Defs")]
    patch_path = patch_path or _os.path.join(_ARMOURY_DIR, "Patches", "RSW_PlasteelRecipesCut.xml")
    bad = []
    for dd in defs_dirs:
        for d, _, fs in _os.walk(dd):
            for f in fs:
                if f.endswith(".xml"):
                    t = open(_os.path.join(d, f), encoding="utf-8").read()
                    for n in _re.findall(r"<defName>(kotor_Plasteel_\w*|Make_PlasteelGF)</defName>", t):
                        bad.append("%s still defines %s" % (f, n))
    p = open(patch_path, encoding="utf-8").read()
    for n in ("kotor_Plasteel_recipe", "kotor_Plasteel_10xrecipe", "Make_PlasteelComposite"):
        if 'defName="%s"' % n not in p:
            bad.append("cut patch does not name " + n)
    return bad


def transparisteel_fold_static(stillsand_defs=None, flowworks_defs=None, patch_path=None, own_defs=None):
    """Offline (GLASS_TO_TRANSPARISTEEL_1): apply the fold patch to the real Stillsand + FlowWorks + Armoury defs with the
    Utils/patch_sim.py simulator, then assert: no recipe produces RM_SunGlass/RM_LensGlass; nothing but the two glass defs
    themselves still names them in a cost or ingredient; the lens and bottle recipes take RSW_Transparisteel; one melt
    recipe turns RM_FineSand into it; and with Stillsand absent the patch is a no-op."""
    import glob as _glob, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_ARMOURY_DIR), "..", "RimMandrake", "Utils"))
    import patch_sim as _ps
    src = _os.path.normpath(_os.path.join(_ARMOURY_DIR, "..", ".."))
    g = lambda *a: _glob.glob(_os.path.join(src, *a), recursive=True)
    stillsand_defs = stillsand_defs if stillsand_defs is not None else g("RimMandrake", "Stillsand", "Defs", "**", "*.xml")
    flowworks_defs = flowworks_defs if flowworks_defs is not None else g("RimMandrake", "FlowWorks", "Defs", "**", "*.xml")
    own_defs = own_defs if own_defs is not None else [_os.path.join(_ARMOURY_DIR, "Defs", "ThingDefs", "RSW_Transparisteel.xml")]
    patch_path = patch_path or _os.path.join(_ARMOURY_DIR, "Patches", "RSW_Transparisteel_GlassFold.xml")
    bad = []
    old = ("RM_SunGlass", "RM_LensGlass")
    root = _ps.merge_defs(stillsand_defs + flowworks_defs + own_defs)
    try:
        _ps.apply_patch_file(patch_path, root)
    except Exception as e:  # unsupported/failed op is UNMEASURED, never a pass
        return ["patch did not simulate: %s" % e]
    for r in root.iter("RecipeDef"):
        n = r.findtext("defName")
        for pr in r.findall("products/*"):
            if pr.tag in old:
                bad.append("recipe %s still produces %s" % (n, pr.tag))
        for li in r.iter("li"):
            if (li.text or "").strip() in old:
                bad.append("recipe %s still takes %s" % (n, li.text.strip()))
    for t in root.iter("ThingDef"):
        if t.findtext("defName") in old:
            continue
        for e in t.findall("costList/*"):
            if e.tag in old:
                bad.append("%s costList still names %s" % (t.findtext("defName"), e.tag))
    bottle = [r for r in root.iter("RecipeDef") if r.findtext("defName") == "RM_Make_Bottle_Glass"]
    if not bottle or [li.text for li in bottle[0].findall("fixedIngredientFilter/thingDefs/li")] != ["RSW_Transparisteel"]:
        bad.append("bottle recipe does not take RSW_Transparisteel")
    melt = [r for r in root.iter("RecipeDef") if r.findtext("defName") == "RSW_MeltTransparisteel"]
    if len(melt) != 1 or melt[0].find("products/RSW_Transparisteel") is None \
            or [li.text for li in melt[0].findall("ingredients/li/filter/thingDefs/li")] != ["RM_FineSand"]:
        bad.append("RSW_MeltTransparisteel missing or not fine sand -> transparisteel")
    if [r.findtext("defName") for r in root.iter("RecipeDef") if r.findtext("defName") in ("RM_MeltSunGlass", "RM_MeltLensGlass")]:
        bad.append("an old melt recipe survives")
    # Stillsand absent: the patch must change nothing and not raise
    lone = _ps.merge_defs(own_defs)
    before = _ET.tostring(lone)
    try:
        _ps.apply_patch_file(patch_path, lone)
        if _ET.tostring(lone) != before:
            bad.append("patch is not a no-op without Stillsand")
    except Exception as e:
        bad.append("patch raised without Stillsand: %s" % e)
    return bad


@suite.chain("transparisteel_fold")
def transparisteel_fold(t):
    with t.component("transparisteel_fold_shape", beyond_toggle=True):
        bad = transparisteel_fold_static()
        if bad:
            raise ExpectationFailed("; ".join(bad[:10]))


def ores_and_smelts_static(defs_dir=None, ast_patch=None, smelt_patch=None):
    """Offline (ASTEROID_DESERT_ORES_1): doonium and phrik defs exist with ore scatter/deep 0 and the right mineableThing;
    the asteroid patch adds the doonium ore to exactly the three allowlisted GenSteps and nothing on a planet places it; the
    smelter patch defines the four processes with the right ingredients/results and attaches each to every ship smelter."""
    import re as _re
    d = defs_dir or _os.path.join(_ARMOURY_DIR, "Defs", "ThingDefs")
    ast_patch = ast_patch or _os.path.join(_ARMOURY_DIR, "Patches", "RSW_OdysseyAsteroid_Doonium.xml")
    smelt_patch = smelt_patch or _os.path.join(_ARMOURY_DIR, "Patches", "RSW_Smelter_Alloys.xml")
    bad = []
    defs = {}
    for f in ("RSW_Doonium.xml", "RSW_Phrik.xml"):
        try:
            for t in _ET.parse(_os.path.join(d, f)).getroot().findall("ThingDef"):
                defs[t.findtext("defName")] = t
        except Exception as e:
            bad.append("%s unreadable: %s" % (f, e))
    for mine, ore, metal in (("RSW_MineableDoonium", "RSW_DooniumOre", "RSW_Doonium"), ("RSW_MineablePhrikite", "RSW_Phrikite", "RSW_Phrik")):
        for n in (mine, ore, metal):
            if n not in defs:
                bad.append("%s not defined" % n)
        if mine in defs:
            b = defs[mine].find("building")
            if b is None or b.findtext("mineableThing") != ore:
                bad.append("%s does not yield %s" % (mine, ore))
            elif b.findtext("mineableScatterCommonality") != "0" or b.findtext("deepCommonality") not in (None, "0"):
                bad.append("%s has a scatter or deep route (must be 0)" % mine)
    try:
        ap = _ET.parse(ast_patch).getroot()
        steps = set()
        for op in ap.iter("Operation"):
            x = op.findtext("xpath") or ""
            m = _re.search(r'GenStepDef\[defName="([^"]+)"\]/genStep/mineableCounts$', x)
            if m:
                steps.add(m.group(1))
                if op.find("value/RSW_MineableDoonium") is None:
                    bad.append("asteroid op for %s adds something other than RSW_MineableDoonium" % m.group(1))
            elif "GenStepDef" in x:
                bad.append("unscoped GenStepDef xpath: " + x)
        if steps != {"Asteroid", "Asteroid_NoRuins", "AsteroidBasic"}:
            bad.append("doonium GenStep allowlist is %s" % sorted(steps))
    except Exception as e:
        bad.append("asteroid patch unreadable: %s" % e)
    try:
        sp = _ET.parse(smelt_patch).getroot()
        procs = {p.findtext("defName"): p for p in sp.iter("PipeSystem.ProcessDef")}
        want = {"RSW_SmeltDoonium": ({"RSW_DooniumOre", "RM_GlowerCrust"}, "RSW_Doonium"),
                "RSW_SmeltPhrik": ({"RSW_Phrikite"}, "RSW_Phrik"),
                "RSW_SmeltPlasteelFromSlag": ({"KotORChunk_plasteel"}, "Plasteel"),
                "RSW_SmeltDurasteelFromSlag": ({"KotORChunk_durasteel"}, "RSW_Durasteel")}
        smelters = ("VFEFactory_AutomatedSmelter", "RM_WM_AutomatedSmelter_Kludged", "RM_WM_AutomatedSmelter_Refurbished")
        attach = {}
        for op in list(sp.iter("li")) + list(sp.iter("match")):  # match: the guarded Add inside a def-exists Conditional
            x = op.findtext("xpath") or ""
            m = _re.search(r'ThingDef\[defName="([^"]+)"\]/comps/li\[@Class="PipeSystem.CompProperties_AdvancedResourceProcessor"\]/processes$', x)
            if m:
                for li in op.findall("value/li"):
                    attach.setdefault(li.text, set()).add(m.group(1))
        for n, (ings, res) in want.items():
            p = procs.get(n)
            if p is None:
                bad.append("process %s not defined" % n)
                continue
            if {i.text for i in p.findall("ingredients/li/thing")} != ings:
                bad.append("%s ingredients are not %s" % (n, sorted(ings)))
            if [r.text for r in p.findall("results/li/thing")] != [res]:
                bad.append("%s does not result in %s" % (n, res))
            if attach.get(n) != set(smelters):
                bad.append("%s is attached to %s, not all four smelters" % (n, sorted(attach.get(n, []))))
    except Exception as e:
        bad.append("smelter patch unreadable: %s" % e)
    return bad


@suite.chain("ores_and_smelts")
def ores_and_smelts(t):
    with t.component("ores_and_smelts_shape", beyond_toggle=True):
        bad = ores_and_smelts_static()
        if bad:
            raise ExpectationFailed("; ".join(bad[:10]))
    for tog, dn in (("dooniumAsteroidEnabled", "ThingDef/RSW_MineableDoonium"), ("dooniumSmeltEnabled", "PipeSystem.ProcessDef/RSW_SmeltDoonium"),
                    ("phrikSmeltEnabled", "PipeSystem.ProcessDef/RSW_SmeltPhrik"), ("slagRemeltAboardEnabled", "PipeSystem.ProcessDef/RSW_SmeltPlasteelFromSlag")):
        _before = t.upstream_failed
        with t.component("defs_present_" + tog, toggle=tog):
            if t.session is None:
                raise RowDone
            r = t.bridge_call("jawa/get_defs", defs=dn)
            if not r or not r.get("success"):
                t.upstream_reason = "UNMEASURED: get_defs failed: %r" % (r,)
                t.upstream_failed = True
                raise RowDone
            if r.get("foundCount") != 1:
                t.upstream_reason = "UNMEASURED: %s absent (VFE Factory or the patch not loaded)" % dn
                t.upstream_failed = True
                raise RowDone
        if not _before:
            t.upstream_failed = False


# RIMMANDRAKE_PROVE_DOONIUM_PHRIKITE_ON_THEIR_OWN_MAPS_FOREST_SAYS_ZERO (ASTEROID_DESERT_ORES_1 A2): doonium on its OWN map.
# Odyssey's asteroid GenStep places ONE ore per map: SpaceMapParent.preciousResource, which WorldComponent_LocationGenerator
# draws from GeneratedLocationDef Asteroids.preciousResources (patched to carry doonium). So the bar is two readings:
# (1) the live draw pool carries RSW_MineableDoonium; (2) a fresh AsteroidBasic map on the Orbit layer whose precious resource
# is doonium carries doonium ore cells. PASS: cells > 0 with the asteroid's vacstone > 0. FAIL: cells 0 on a map whose
# vacstone > 0 (the census saw the asteroid). Vacstone 0 = the instrument saw no asteroid: UNMEASURED, never a verdict.
DOONIUM_ORE = "RSW_MineableDoonium"
ASTEROID_MAP_SIDE = 150      # the GenStep's ore count is per map, not per area: the smallest map that holds the asteroid


def _count_on_current(t, def_name):
    """-> countMatched of `def_name` on the current map; UNMEASURED when the census scanned nothing."""
    r = t.bridge_call("jawa/list_things", defName=def_name, limit=1) or {}
    if r.get("success") is False or not r.get("scanned") or "countMatched" not in r:
        raise ExpectationFailed("UNMEASURED: census of %s could not ask (scanned=%r): %r"
                                % (def_name, r.get("scanned"), r.get("message")))
    return int(r["countMatched"])


def _free_orbit_tile(t, precious):
    """-> the first Orbit-layer tile with no map and no world object (the dry run of world_tile_map_generate would
    create the parent), or None. Read only."""
    lay = t.bridge_call("jawa/world_layers") or {}
    orbit = [x for x in lay.get("layers") or [] if x.get("def") == "Orbit"]
    if not orbit:
        raise ExpectationFailed("UNMEASURED: no Orbit planet layer on this world (Odyssey off?): %r" % lay.get("layers"))
    n = int(orbit[0].get("tilesCount") or 0)
    from itertools import chain

    stride = max(1, n // 60)
    sampled = range(0, n, stride)
    remaining = (tile for tile in range(n) if tile % stride)
    for tile in chain(sampled, remaining):
        d = t.bridge_call("jawa/world_tile_map_generate", tile=tile, layer="Orbit", suggestedMapParent="AsteroidBasic",
                          preciousResource=precious, dryRun=True) or {}
        if "preciousResource" not in d and d.get("success"):
            raise ExpectationFailed("UNMEASURED: world_tile_map_generate has no preciousResource= (deployed companion "
                                    "older than RIMMANDRAKE_PROVE_DOONIUM_PHRIKITE_ON_THEIR_OWN_MAPS_FOREST_SAYS_ZERO)")
        if d.get("success") and d.get("parentCreated") and not d.get("wasAlreadyGenerated"):
            return tile
    return None


def doonium_reading(gen, rock, ore):
    """-> (PASS|FAIL|UNMEASURED, why) of one generated asteroid: `gen` the world_tile_map_generate reply, `rock` and
    `ore` the vacstone and doonium-ore counts on it (None: not counted)."""
    if not isinstance(gen, dict) or gen.get("success") is not True:
        return "UNMEASURED", "no asteroid map was generated: %r" % (gen,)
    if gen.get("wasAlreadyGenerated"):
        return "UNMEASURED", "the tile already carried a map: not a fresh asteroid"
    if (gen.get("mapGenerator"), gen.get("preciousResource")) != ("AsteroidBasic", DOONIUM_ORE):
        return "UNMEASURED", "the map is %s with precious %s, not an AsteroidBasic doonium asteroid" % (
            gen.get("mapGenerator"), gen.get("preciousResource"))
    if rock is None or ore is None:
        return "UNMEASURED", "the census did not count (vacstone %r, doonium %r)" % (rock, ore)
    if rock <= 0:
        return "UNMEASURED", "the census saw no vacstone, so no asteroid"
    if ore <= 0:
        return "FAIL", "a fresh doonium asteroid (%d vacstone) carries no doonium ore" % rock
    return "PASS", "%d vacstone, %d doonium ore cells" % (rock, ore)


@suite.chain("doonium_on_asteroid_map")
def doonium_on_asteroid_map(t):
    with t.component("doonium_in_asteroid_draw_pool", toggle="dooniumAsteroidEnabled"):
        if t.session is None:
            raise RowDone
        pool = _def_field(t, "GeneratedLocationDef/Asteroids", "preciousResources")
        if not isinstance(pool, list) or not pool:
            raise ExpectationFailed("UNMEASURED: Asteroids.preciousResources read as %r" % (pool,))
        if DOONIUM_ORE not in [str(x) for x in pool]:
            raise ExpectationFailed("the asteroid draw pool lacks %s: %r" % (DOONIUM_ORE, pool))
    with t.component("doonium_ore_on_generated_asteroid", toggle="dooniumAsteroidEnabled"):
        if t.session is None or not t._guard():
            raise RowDone
        home = (t.bridge_call("jawa/map_info") or {}).get("mapId")
        tile = _free_orbit_tile(t, DOONIUM_ORE)
        if tile is None:
            raise ExpectationFailed("UNMEASURED: no free Orbit-layer tile for a fresh asteroid map")
        g = t.bridge_call("jawa/world_tile_map_generate", tile=tile, layer="Orbit", suggestedMapParent="AsteroidBasic",
                          preciousResource=DOONIUM_ORE, sizeX=ASTEROID_MAP_SIDE, sizeZ=ASTEROID_MAP_SIDE) or {}
        if g.get("success") is not True:
            raise ExpectationFailed("UNMEASURED: no asteroid map generated at Orbit tile %s: %r" % (tile, g))
        try:
            rock = ore = None
            if doonium_reading(g, 1, 1)[0] == "PASS":     # the map is the asked asteroid: count on it
                sc = t.bridge_call("jawa/set_current_map", mapId=g["mapId"]) or {}
                if sc.get("success") is not True:
                    raise ExpectationFailed("UNMEASURED: set_current_map(%s) refused: %r" % (g["mapId"], sc))
                rock, ore = _count_on_current(t, "Vacstone"), _count_on_current(t, DOONIUM_ORE)
                t.screenshot()
            verdict, why = doonium_reading(g, rock, ore)
            why = "Orbit tile %s: %s" % (tile, why)
            if verdict != "PASS":
                raise ExpectationFailed(why if verdict == "FAIL" else "UNMEASURED: " + why)
            print("doonium_on_asteroid_map: " + why)
        finally:
            if home is not None:
                t.bridge_call("jawa/set_current_map", mapId=home)
            if not g.get("wasAlreadyGenerated") and g.get("mapIndex") is not None:   # never drop a map this run did not make
                t.bridge_call("jawa/map_drop", mapIndex=g.get("mapIndex"), notifyPlayer=False)


@suite.chain("durasteel_convert")
def durasteel_convert(t):
    with t.component("durasteel_convert_shape", beyond_toggle=True):
        bad = durasteel_convert_static() + durasteel_outerrim_static() + plasteel_cut_static()
        if bad:
            raise ExpectationFailed("; ".join(bad[:10]))


if __name__ == "__main__":
    _bad = durasteel_static() + durasteel_convert_static()
    print("DURASTEEL STATIC: %s" % ("PASS (0 findings)" if not _bad else "FAIL"))
    for _p in _bad:
        print("  - " + _p)
    _sys.exit(1 if _bad else 0)
