using System;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;

namespace RimMandrake.StarWars.JawaRules
{
    [StaticConstructorOnStartup]
    public static class JawaRulesMod
    {
        // The player's Jawa. Both RUT_Jawa_Colonist and the three Jawa_Tribal_* kinds
        // roll RSW_MandrakeJawa at 1.0; RSW_RimMandrakeJawa is the generated species-catalogue
        // twin and is NOT what our pawnkinds field. Keyed by name so a missing def is
        // a quiet no-op rather than a type-load failure.
        public const string JawaXenotype = "RSW_MandrakeJawa";

        static JawaRulesMod()
        {
            // 🔑 PATCHED BY HAND, NOT BY PatchAll, and the reason is the point.
            // A [HarmonyPatch] target is a STRING and the compiler never checks it. With
            // PatchAll a wrong name throws inside a static constructor, the CLR caches
            // that failure, and the WHOLE MOD is dead for the session - silently, in a
            // batched load, looking exactly like a mod that simply did nothing.
            // Resolving each target explicitly turns that into one named warning and
            // leaves the other rule working.
            var h = new Harmony("mandrake.rsw.jawarules");

            Apply(h, AccessTools.Method(typeof(WorkGiver_GrowerSow), "ExtraRequirements"),
                  typeof(Patch_GrowerSow_ExtraRequirements), "no-sow",
                  "armed for xenotype " + JawaXenotype);

            Apply(h, AccessTools.Method(typeof(PawnComponentsUtility), "CreateInitialComponents"),
                  typeof(Patch_CreateInitialComponents), "droid-relations",
                  "armed for humanlike pawns with no relations tracker");

            Apply(h, AccessTools.Method(typeof(Pawn), "GenerateNecessaryName"),
                  typeof(Patch_GenerateNecessaryName), "pet-names",
                  "armed; tamed and newborn animals will draw from their race namer");

            Apply(h, AccessTools.Method(typeof(PawnGenerator), "RedressPawn"),
                  typeof(Patch_RedressPawn_ForceKind), "pawnkind-redress-fix",
                  "armed; KCSG_PAWNKIND_COLONIST_FALLBACK_1 — a redressed world pawn is forced "
                  + "onto the requested kind and xenotype even when ChangeKind was blocked");

            Apply(h, AccessTools.Method(typeof(PawnRenderNode), "AppendRequests"),
                  typeof(RimMandrake.StarWars.JawaRules.Patch_JawaSkipHumanParts), "jawa-kit-body",
                  "armed; a Jawa is drawn from his kit and never shows skin");

            Apply(h, AccessTools.Method(typeof(PawnRenderer), "LayingFacing"),
                  typeof(Patch_JawaLiesFaceUp), "jawa-lies-face-up",
                  "armed; a downed or dead Jawa shows his hood's opening");

            Apply(h, AccessTools.Method(typeof(PawnGenerator), "GeneratePawn", new[] { typeof(PawnGenerationRequest) }),
                  typeof(RimMandrake.StarWars.JawaRules.Patch_JawaBornDressed), "jawa-born-dressed",
                  "armed; every Jawa of the game arrives in robe and hood");

            Apply(h, AccessTools.Method(typeof(LifeStageWorker_HumanlikeChild), "Notify_LifeStageStarted"),
                  typeof(Patch_JawaGrownDressed), "jawa-grown-dressed",
                  "armed; a Jawa child gets robe and hood when it starts to walk");

            Apply(h, AccessTools.Method(typeof(EquipmentUtility), "CanEquip", new[] { typeof(Thing), typeof(Pawn), typeof(string).MakeByRefType(), typeof(bool) }),
                  typeof(Patch_CutForSmall), "cut-for-small",
                  "armed; the Jawa robe, hood and tool rack fit no tall person");

            Apply(h, AccessTools.Method(typeof(ApparelGraphicRecordGetter), "TryGetGraphicApparel"),
                  typeof(Patch_KitDrawsIt), "kit-draws-it",
                  "armed; no picture is asked for that a robe or hood of the kit does not have");

            Apply(h, AccessTools.Method(typeof(PawnRenderer), "SetStatue"),
                  typeof(Patch_StatueWearer), "statue-wearer",
                  "armed; the clothes of a Jawa's statue know that a Jawa wears them");

            Apply(h, AccessTools.Method(typeof(PawnApparelGenerator), "CanUsePair"),
                  typeof(Patch_BornInJawaCloth), "born-in-jawa-cloth",
                  "armed; only a Jawa is made in the robe or hood of a Jawa");

            Apply(h, AccessTools.Method(typeof(Verse.AI.Pawn_PathFollower), "GenerateNewPathRequest"),
                  typeof(Patch_PairWay), "pair-way",
                  "armed; two who carry one load go one way, inside the allowed area of both");

            Apply(h, AccessTools.Method(typeof(PawnRenderUtility), "DrawEquipmentAndApparelExtras"),
                  typeof(Patch_JawaHoldsLow), "holds-low",
                  "armed; a Jawa aims from under his hood and slings a long gun over his back");

            Apply(h, AccessTools.Method(typeof(Verb), "TryCastNextBurstShot"),
                  typeof(Patch_ThrownBack), "too-big-gun",
                  "armed; a gun that is too big throws a small person back when he is alone with it");

            Apply(h, AccessTools.Method(typeof(Verse.AI.HaulAIUtility), "HaulToStorageJob"),
                  typeof(Patch_LoadForTwo), "load-for-two",
                  "armed; a load too heavy for one small person is carried by two");

            Apply(h, AccessTools.Method(typeof(Verse.AI.Pawn_JobTracker), "TryOpportunisticJob"),
                  typeof(Patch_LoadOnTheWay), "load-on-the-way",
                  "armed; nobody picks up a load for two on his way to other work");

            Apply(h, AccessTools.Method(typeof(MinifiedThing), "GetInspectString"),
                  typeof(Patch_LoadLine), "load-line-crate",
                  "armed; a crate that waits for a second says why");

            Apply(h, AccessTools.Method(typeof(PawnRenderUtility), "DrawCarriedThing"),
                  typeof(Patch_LoadBetween), "load-between",
                  "armed; a load for two hangs between them");

            Apply(h, AccessTools.Method(typeof(Thing), "GetInspectString"),
                  typeof(Patch_LoadLine), "load-line",
                  "armed; a load that waits for a second says why");

            Apply(h, AccessTools.Method(typeof(Pawn), "GetInspectString"),
                  typeof(Patch_SecondLine), "second-line",
                  "armed; a pair is named under both names");

            Apply(h, AccessTools.Method(typeof(Pawn), "GetGizmos"),
                  typeof(Patch_SecondGizmo), "second-hands",
                  "armed; a drafted small person can call a second pair of hands");

            Apply(h, AccessTools.PropertySetter(typeof(Pawn_DraftController), "Drafted"),
                  typeof(Patch_OrderedHimself), "helper-drafted",
                  "armed; a helper whom the player drafts stays drafted");

            Apply(h, AccessTools.Method(typeof(Verse.AI.Pawn_JobTracker), "TryTakeOrderedJob"),
                  typeof(Patch_OrderedHimself), "helper-ordered",
                  "armed; a helper with an order of the player stays drafted");

            Apply(h, AccessTools.PropertyGetter(typeof(Pawn_DraftController), "ShowDraftGizmo"),
                  typeof(Patch_HelperNoDraft), "helper-no-draft",
                  "armed; a droid that helps cannot be drafted");

            Apply(h, AccessTools.Method(typeof(FloatMenuMakerMap), "ShouldGenerateFloatMenuForPawn"),
                  typeof(Patch_HelperNoOrders), "helper-no-orders",
                  "armed; a droid that helps takes no orders");

            Apply(h, AccessTools.Method(typeof(Verse.AI.Toils_Recipe), "FinishRecipeAndStartStoringProduct"),
                  typeof(Patch_FinishedLoad), "load-from-bench",
                  "armed; a finished piece too heavy for one is set down at the bench");

            Apply(h, AccessTools.Method(typeof(OutfitForcedHandler), "AllowedToAutomaticallyDrop"),
                  typeof(Patch_KeepsHisRobe), "robe-kept",
                  "armed; no clothing policy strips a Jawa of robe or hood");

            Apply(h, AccessTools.Method(typeof(JobGiver_OptimizeApparel), "ApparelScoreGain"),
                  typeof(Patch_NotByHimself), "rack-by-order",
                  "armed; nobody straps on a tool rack unasked, and no tall person picks a Jawa robe");

            Apply(h, AccessTools.Method(typeof(JobGiver_OptimizeApparel), "TryGiveJob"),
                  typeof(Patch_KeepsHisRobe.Look), "robe-look",
                  "armed; the game is asked for a Jawa's clothes");

            Apply(h, AccessTools.Method(typeof(JobGiver_OptimizeApparel), "ApparelScoreGain"),
                  typeof(Patch_KeepsHisRobe.Score), "robe-better",
                  "armed; a Jawa changes a worn robe for a better one");

            Apply(h, AccessTools.Method(typeof(CompColorable), "Recolor"),
                  typeof(Patch_DyedRobe), "robe-dyed",
                  "armed; a dyed robe is seen on its Jawa");

            Apply(h, AccessTools.Method(typeof(JobDriver_Hunt), "StartCollectCorpseToil"),
                  typeof(Patch_HunterLoad), "load-of-the-hunter",
                  "armed; a hunter calls a second for a kill too heavy for one");

            Apply(h, AccessTools.Method(typeof(Toils_LayDown), "ApplyBedThoughts"),
                  typeof(Patch_RackBedRoll), "rack-bed-roll",
                  "armed; who wears the tool rack sleeps on its bed roll");

            Apply(h, AccessTools.Method(typeof(CompStatue), "CreateSnapshotOfPawn_HookForMods"),
                  typeof(Patch_StatueTakesLook), "statue-takes-look",
                  "armed; a statue keeps the look of its Jawa");

            Apply(h, AccessTools.Method(typeof(CompStatue), "InitFakePawn_HookForMods"),
                  typeof(Patch_StatueShowsLook), "statue-shows-look",
                  "armed; a statue shows the Jawa it was made after");

            ApplyTranspiler(h, AccessTools.Method(typeof(WorldFeatures), "UpdateAlpha"),
                  typeof(Patch_WorldFeatures_UpdateAlpha), "world-labels",
                  "armed; world feature names peak at "
                  + Patch_WorldFeatures_UpdateAlpha.WantedAlpha.ToString("0.00")
                  + " alpha instead of "
                  + Patch_WorldFeatures_UpdateAlpha.VanillaAlpha.ToString("0.00"));

            ApplyTranspiler(h, AccessTools.Method(typeof(WorldFeatureTextMesh_TextMeshPro),
                                                  "WrapAroundPlanetSurface"),
                  typeof(Patch_WorldFeatureText_Lift), "world-label-lift",
                  "armed; world feature names sit "
                  + Patch_WorldFeatureText_Lift.WantedLift.ToString("0.00")
                  + " above the surface instead of "
                  + Patch_WorldFeatureText_Lift.VanillaLift.ToString("0.00"));
        }

        // Two separate log lines on purpose: this assembly carries two unrelated rules
        // and a batched load has to be able to blame exactly one of them.
        private static void Apply(Harmony h, MethodBase target, Type patchClass,
                                  string rule, string detail)
        {
            if (target == null)
            {
                Log.Error("[RimMandrake.StarWars.JawaRules] " + rule + ": TARGET METHOD NOT FOUND — this rule is "
                          + "NOT in effect. A game update renamed it. The other rule in this "
                          + "assembly is unaffected.");
                return;
            }
            try
            {
                if (AccessTools.Method(patchClass, "Prefix") != null)
                    h.Patch(target, prefix: new HarmonyMethod(patchClass, "Prefix"));
                else
                    h.Patch(target, postfix: new HarmonyMethod(patchClass, "Postfix"));
                if (AccessTools.Method(patchClass, "Finalizer") != null)
                    h.Patch(target, finalizer: new HarmonyMethod(patchClass, "Finalizer"));
                Log.Message("[RimMandrake.StarWars.JawaRules] " + rule + ": " + detail);
            }
            catch (Exception e)
            {
                Log.Error("[RimMandrake.StarWars.JawaRules] " + rule + ": patch FAILED, rule NOT in effect — "
                          + e.Message);
            }
        }

        // ⚠️ Apply() above hardcodes a POSTFIX. This one exists because world-labels
        // needs a TRANSPILER and nothing else does - see that patch class for why a
        // postfix is the wrong instrument there rather than merely a different one.
        // Same contract: a missing target is one named error, not a dead assembly.
        private static void ApplyTranspiler(Harmony h, MethodBase target, Type patchClass,
                                            string rule, string detail)
        {
            if (target == null)
            {
                Log.Error("[RimMandrake.StarWars.JawaRules] " + rule + ": TARGET METHOD NOT FOUND — this rule is "
                          + "NOT in effect. A game update renamed it. The other rules in "
                          + "this assembly are unaffected.");
                return;
            }
            try
            {
                h.Patch(target, transpiler: new HarmonyMethod(patchClass, "Transpiler"));
                Log.Message("[RimMandrake.StarWars.JawaRules] " + rule + ": " + detail);
            }
            catch (Exception e)
            {
                Log.Error("[RimMandrake.StarWars.JawaRules] " + rule + ": patch FAILED, rule NOT in effect — "
                          + e.Message);
            }
        }

        private static List<GeneDef> jawaGenes;
        private static readonly System.Collections.Concurrent.ConcurrentDictionary<int, (int count, bool born)> bornJawa = new System.Collections.Concurrent.ConcurrentDictionary<int, (int, bool)>();

        /// <summary>The game renames the xenotype when a xenogerm is implanted and keeps the inborn genes: he is still a Jawa. A child of a Jawa and
        /// another people has only a part of them and is none (that is the owner's to rule: outbox/questions.md 4).</summary>
        private static bool BornJawa(Pawn pawn)
        {
            List<Gene> own = pawn?.genes?.Endogenes;
            if (own == null || own.Count == 0 || !pawn.RaceProps.Humanlike) return false;
            if (bornJawa.TryGetValue(pawn.thingIDNumber, out var known) && known.count == own.Count) return known.born;
            if (jawaGenes == null) jawaGenes = DefDatabase<XenotypeDef>.GetNamedSilentFail(JawaXenotype)?.genes ?? new List<GeneDef>();
            int has = 0;
            for (int i = 0; i < jawaGenes.Count; i++)
                for (int k = 0; k < own.Count; k++) if (own[k].def == jawaGenes[i]) { has++; break; }
            bool born = RSW_RulesKernel.BornJawa(has, jawaGenes.Count);
            bornJawa[pawn.thingIDNumber] = (own.Count, born);
            return born;
        }

        public static void ForgetBorn() { bornJawa.Clear(); }

        public static bool IsJawa(Pawn pawn)
        {
            return pawn != null
                && RSW_RulesKernel.IsJawa(pawn.genes != null, pawn.genes != null && pawn.genes.Xenotype != null,
                    pawn.genes != null && pawn.genes.Xenotype != null ? pawn.genes.Xenotype.defName : null, JawaXenotype)
                || BornJawa(pawn);
        }

        // FULL_LOAD_ALPHAGENES_NRE_1 — armed from RSW_JawaRulesMod's CONSTRUCTOR
        // (RSW_JawaRulesSettings.cs), NOT from this class's static ctor above.
        // Read from the 1.6 source: Verse.PlayDataLoader.DoPlayLoad() calls
        // LoadedModManager.LoadAllActiveMods() — which runs CreateModClasses(),
        // i.e. every Mod subclass's constructor — BEFORE it ever reaches
        // RimWorld.DefGenerator.GenerateImpliedDefs_PreResolve(). A
        // [StaticConstructorOnStartup] class (this one) is only invoked much
        // later, via LongEventHandler.ExecuteWhenFinished queued well after that
        // call. A guard armed the JawaRulesMod way would never be in place in
        // time to catch this crash, so it has to live on the Mod constructor's
        // early path instead.
        private static bool raceNullGuardArmed;

        public static void ArmEarlyGuards()
        {
            if (raceNullGuardArmed) return;
            raceNullGuardArmed = true;
            var h = new Harmony("mandrake.rsw.jawarules");
            var target = AccessTools.PropertyGetter(typeof(PawnKindDef), nameof(PawnKindDef.RaceProps));
            if (target == null)
            {
                Log.Error("[RimMandrake.StarWars.JawaRules] pawnkind-raceprops-null-guard: TARGET "
                          + "METHOD NOT FOUND — this guard is NOT in effect. A game update renamed "
                          + "PawnKindDef.RaceProps.");
                return;
            }
            try
            {
                h.Patch(target, prefix: new HarmonyMethod(
                    typeof(Patch_PawnKindDef_RaceProps_NullGuard), "Prefix"));
                Log.Message("[RimMandrake.StarWars.JawaRules] pawnkind-raceprops-null-guard: armed "
                            + "early (before GenerateImpliedDefs_PreResolve) — FULL_LOAD_ALPHAGENES_NRE_1");
            }
            catch (Exception e)
            {
                Log.Error("[RimMandrake.StarWars.JawaRules] pawnkind-raceprops-null-guard: patch "
                          + "FAILED, guard NOT in effect — " + e.Message);
            }
        }
    }

    // FULL_LOAD_ALPHAGENES_NRE_1 — root cause, confirmed via decompile (ilspycmd against the
    // owner's live Workshop copies of both assemblies):
    //
    //   Verse/PawnKindDef.cs:327   public RaceProperties RaceProps => race.race;
    //
    // If a PawnKindDef's `race` field (the ThingDef it points at) is null — a third-party def
    // with a missing/blank <race> tag, or a mod-generated implied PawnKindDef read before its
    // race gets wired up — reading .RaceProps throws NullReferenceException on the SAME
    // expression that is supposed to guard it. AlphaGenes' own filter
    // (AlphaGenes_GeneDefGenerator_ImpliedGeneDefs_Patch.Postfix, decompiled from
    // 2891845502/1.6/Assemblies/AlphaGenes.dll) already tries to protect against exactly this:
    //
    //   .Where((PawnKindDef element) => ((element != null) ? element.RaceProps : null) != null
    //          && element.RaceProps.Animal && !element.RaceProps.Dryad && ...)
    //
    // and still crashes, because the ternary's own TRUE branch (`element.RaceProps`) is the
    // expression that throws — there is no way to null-check a property getter that NREs on
    // its own read. This reproduced 4/4 on the owner's full 621-mod list immediately after
    // "Failed to patch VFEInsectoids 2's Creep with additional genes.", crashing inside
    // RimWorld.DefGenerator.GenerateImpliedDefs_PreResolve -> GeneDefGenerator.ImpliedGeneDefs
    // -> this AlphaGenes postfix, and RimWorld's own recovery then reset ModsConfig.xml to
    // Core-only every time. AlphaGenes, BigAndSmall and VFEInsectoids2 are third-party
    // assemblies we do not control and cannot patch source-first; this guard instead makes the
    // GETTER itself never throw, which is strictly safer for EVERY caller in the game, not
    // just this one collision. It does not identify which specific def has the null race (the
    // offline def dump cannot see this field at all — DefDump drops object-reference fields,
    // per rimworld-def-dump-blind-spots — and the game cannot currently reach a point where a
    // live bridge read could ask it either), but this stops the crash regardless of which def
    // it turns out to be, and the warning below names it the moment it fires.
    public static class Patch_PawnKindDef_RaceProps_NullGuard
    {
        private static readonly System.Collections.Generic.HashSet<string> warnedOnce =
            new System.Collections.Generic.HashSet<string>();

        public static bool Prefix(PawnKindDef __instance, ref RaceProperties __result)
        {
            if (__instance != null && __instance.race == null)
            {
                __result = null;
                string key = __instance.defName ?? "<unnamed PawnKindDef>";
                if (warnedOnce.Add(key))
                {
                    Log.Warning("[RimMandrake.StarWars.JawaRules] pawnkind-raceprops-null-guard: "
                        + "PawnKindDef '" + key + "' has no race (ThingDef) set — RaceProps would "
                        + "NullReferenceException here (FULL_LOAD_ALPHAGENES_NRE_1). Returning null "
                        + "instead of crashing; this def is broken at its source and should be "
                        + "fixed there, not just tolerated here.");
                }
                return false;
            }
            return true;
        }
    }

    // ⛔ NOT a postfix on WorkGiver_GrowerSow.ShouldSkip, which is what the item
    // specified. That class DOES NOT DECLARE ShouldSkip - only WorkGiver_GrowerHarvest
    // and WorkGiver_PlantsCut override it. Harmony resolving that name would have
    // walked up to WorkGiver.ShouldSkip and patched the BASE, which every work giver
    // in the game inherits: a Jawa would have stopped doing ALL WORK. Checked against
    // the 1.6 source before writing a line.
    //
    // ExtraRequirements IS declared on WorkGiver_GrowerSow, takes the pawn, and gates
    // the whole IPlantToGrowSettable - so one hook covers the growing zone AND the
    // hydroponics basin, because both arrive here as the same interface.
    //
    // ⚠️ What this deliberately does NOT touch: WorkGiver_GrowerHarvest and
    // WorkGiver_PlantsCut are separate classes, so harvesting, plant cutting and tree
    // chopping all survive. That was the explicit requirement and it is the failure
    // mode a work-tag ban would have hit.
    public static class Patch_GrowerSow_ExtraRequirements
    {
        public static void Postfix(Pawn pawn, ref bool __result)
        {
            __result = RSW_RulesKernel.SowResult(RSW_JawaRulesSettings.sowBanEnabled, __result, () => JawaRulesMod.IsJawa(pawn));
        }
    }

    // PawnComponentsUtility.CreateInitialComponents creates pawn.relations only inside
    // `if (pawn.RaceProps.IsFlesh)`, and IsFlesh is FleshType.isOrganic
    // (RaceProperties.cs:340). MEASURED 2026-08-23: all four OuterRim droid races we
    // field report intelligence Humanlike and fleshType Asimov_Automaton, whose
    // isOrganic is FALSE - so every humanlike droid was generated with relations null.
    //
    // 🔑 The guard is Humanlike, not "is a droid". Vanilla mechanoids are Animal
    // intelligence, so they are untouched and keep having no relations, which is
    // correct for them. Anything humanlike enough to raid, be captured or hold a
    // social tab is humanlike enough to need the tracker.
    public static class Patch_CreateInitialComponents
    {
        public static void Postfix(Pawn pawn)
        {
            if (!RSW_JawaRulesSettings.droidRelationsEnabled) return;
            try
            {
                if (pawn != null
                    && RSW_RulesKernel.NeedsRelationsTracker(true, pawn.RaceProps != null, pawn.RaceProps != null && pawn.RaceProps.Humanlike, pawn.relations != null))
                {
                    pawn.relations = new Pawn_RelationsTracker(pawn);
                }
            }
            catch (Exception e)
            {
                // Pawn generation is not a place to throw: a failure here would abort
                // the whole pawn and take a raid or a colonist with it.
                Log.WarningOnce("[RimMandrake.StarWars.JawaRules] could not add a relations tracker to "
                                + (pawn == null ? "a null pawn" : pawn.def?.defName)
                                + ": " + e.Message, 0x4A57A1);
            }
        }
    }

    // STAR_WARS_PET_NAMES_1, part 3 of 3. The corpus is a RulePackDef and the patch
    // points the races at it - but BOTH moments the owner named would ignore it.
    //
    // 🔴 WHY DEF XML ALONE CANNOT DELIVER THIS. Read from the 1.6 source:
    //   TAMED  -> InteractionWorker_RecruitAttempt.DoRecruit -> RecruitUtility.Recruit
    //             -> Pawn.SetFaction -> Pawn.GenerateNecessaryName()
    //   BORN   -> PawnGenerator.GeneratePawn -> the same GenerateNecessaryName()
    // and that method hard-codes NameStyle.Numeric - literally "Dromedary 1". The
    // race's nameGenerator is NEVER consulted on either path. The only routine
    // vanilla route that reads it is the BOND relation, which is rare and already
    // works with no code at all.
    //
    // ⚠️ GenerateNecessaryName is a short non-virtual method and the JIT MAY INLINE
    // it into SetFaction. Harmony does not error when its target was inlined - it
    // silently does nothing, which is this project's most-paid-for failure class.
    // If the next load still shows "Dromedary 1", that is the cause, and the fallback
    // is a postfix on PawnBioAndNameGenerator.GeneratePawnName guarded on
    // style == NameStyle.Numeric - a much larger method and far less inline-prone.
    // The Apply() line above will still say "armed", because being patched and being
    // REACHED are different claims. Only the in-game name settles it.
    public static class Patch_GenerateNecessaryName
    {
        public static void Postfix(Pawn __instance)
        {
            if (!RSW_JawaRulesSettings.petNamesEnabled) return;
            try
            {
                var p = __instance;
                if (p == null || p.RaceProps == null) return;

                // ⛔ Animals only. GenerateNecessaryName also fires for Biotech MECHS,
                // and a mechanoid called "Warranty Void" is a different feature.
                // Only replace a name nobody chose (kernel: no name or a numerical placeholder). A bonded animal already has a
                // real name from the Full path, and a player rename must never be clobbered.
                if (!RSW_RulesKernel.NeedsPetName(true, true, p.RaceProps.Animal, p.Faction != null, p.Faction == Faction.OfPlayer,
                        p.Name != null, p.Name != null && p.Name.Numerical)) return;

                var namer = p.RaceProps.GetNameGenerator(p.gender);
                if (namer == null) return;

                string n = NameGenerator.GenerateName(
                    namer, x => !new NameSingle(x).UsedThisGame);
                if (!string.IsNullOrEmpty(n))
                    p.Name = new NameSingle(n);
            }
            catch (Exception e)
            {
                // Naming is cosmetic; taming and birth are not. Never throw here.
                Log.WarningOnce("[RimMandrake.StarWars.JawaRules] pet-names: " + e.Message, 0x4A57A2);
            }
        }
    }

    // KCSG_PAWNKIND_COLONIST_FALLBACK_1 — a raid, quest, faction roster or KCSG
    // dungeon layout can ask PawnGenerator for one of our PawnKindDefs and silently
    // get back a vanilla Colonist/Baseliner instead, with the right faction, no
    // error, and no KCSG involved (reproduces through the plain vanilla debug
    // "Spawn Pawn..." action). Root-caused from the 1.6 decompile via RimSage:
    //
    //   PawnGenerator.GeneratePawn(kind, faction) leaves forceGenerateNewPawn FALSE,
    //   so GenerateOrRedressPawnInternal can roll Rand.Chance(ChanceToRedressAnyWorldPawn)
    //   and, on a hit, pull an EXISTING pawn out of Find.WorldPawns
    //   (GetValidCandidatesToRedress) instead of generating a fresh one.
    //   RedressPawn is then supposed to force that recycled pawn onto the requested
    //   kind via `pawn.ChangeKind(request.KindDef)` (Verse/Pawn.cs:6094, unconditional
    //   in vanilla) — but does NOT touch the pawn's xenotype/genes at all.
    //
    // That ChangeKind call is Harmony-prefixed by HumanoidAlienRaces
    // (AlienRace.HarmonyPatches.ChangeKindPrefix, workshop 839005762) — the standing
    // suspect for why the kind correction sometimes does not take, leaving the
    // recycled pawn's OLD kind (usually vanilla Colonist) and OLD xenotype
    // (usually Baseliner) standing in for the requested Helix/etc. kind. This is a
    // vanilla-redress / third-party-Harmony-patch interaction, not a misconfigured
    // field on any of our own FactionDefs or PawnKindDefs — useFactionXenotypes
    // being true on every affected kind is a correlation (it is what makes a kind
    // "Humanlike-alien-race-flavoured" and therefore reachable by that patch), not
    // the cause. See infrastructure/state/items/KCSG_PAWNKIND_COLONIST_FALLBACK_1.md
    // and its sibling SPAWN_PAWN_SUBSTITUTES_VANILLA_KIND_1.md (which fixed our own
    // jawa/spawn_pawn bridge tool locally with forceGenerateNewPawn: true — a fix
    // that cannot reach KCSG, raids, quests or faction rosters because we do not
    // control those call sites).
    //
    // Mitigation, not a root fix: whatever blocked ChangeKind runs as a Harmony
    // Prefix on Pawn.ChangeKind, so calling ChangeKind again here would hit the
    // exact same prefix. Assigning the field directly bypasses it. Re-rolling the
    // xenotype repairs the other half of the same symptom, since RedressPawn never
    // touches genes at all (correct kind + wrong xenotype is not an improvement).
    public static class Patch_RedressPawn_ForceKind
    {
        public static void Postfix(Pawn pawn, PawnGenerationRequest request)
        {
            if (!RSW_JawaRulesSettings.pawnKindRedressFixEnabled) return;
            try
            {
                if (!RSW_RulesKernel.ForceKind(true, pawn != null, request.KindDef != null, pawn != null && pawn.kindDef != request.KindDef)) return;

                string before = pawn.kindDef?.defName;
                pawn.kindDef = request.KindDef;

                if (ModsConfig.BiotechActive && pawn.genes != null && request.KindDef.useFactionXenotypes)
                {
                    XenotypeDef wanted = PawnGenerator.GetXenotypeForGeneratedPawn(request);
                    if (RSW_RulesKernel.ForceXenotype(true, true, true, wanted != null, pawn.genes.Xenotype != wanted))
                    {
                        pawn.genes.SetXenotype(wanted);
                    }
                }

                // Log.Message, not Log.WarningOnce: WarningOnce dedupes by KEY, not by
                // text, and every mismatch for every pawn/kind would otherwise share this
                // one literal key — printing once per session, total, no matter how many
                // times this mitigation actually re-fires. This path is exception-guarded
                // and rare (a redress mismatch, not a per-tick call), so there's no spam
                // risk in logging every occurrence.
                Log.Message("[RimMandrake.StarWars.JawaRules] pawnkind-redress-fix: a "
                    + "recycled world pawn came back as '" + before + "' instead of the "
                    + "requested '" + request.KindDef.defName + "' (KCSG_PAWNKIND_COLONIST_FALLBACK_1) "
                    + "— corrected in place.");
            }
            catch (Exception e)
            {
                // Pawn generation is not a place to throw: a failure here would abort
                // the whole pawn and take a raid or a colonist with it.
                Log.WarningOnce("[RimMandrake.StarWars.JawaRules] pawnkind-redress-fix: " + e.Message,
                    0x4A57A4);
            }
        }
    }

    // 🔴 Owner, 2026-08-23: "make the world labels twice as opaque."
    //
    // The world labels are the italic names printed across the planet - the regions,
    // seas and ranges from `WorldFeature`. They peak at THIRTY PERCENT alpha:
    //
    //     WorldFeatures.cs:17   private const float BaseAlpha = 0.3f;
    //     WorldFeatures.cs:102  float num = 0.3f * feature.alpha;
    //
    // `feature.alpha` is the 0..1 FADE PROGRESS driven by camera altitude, not the
    // opacity - it reaches 1 and the text still draws at 0.3. So 0.3 is the ceiling
    // and it is the only number worth changing. Doubled: 0.60.
    //
    // ⛔ A POSTFIX IS THE WRONG INSTRUMENT HERE, AND NOT MERELY A DIFFERENT ONE.
    // The original writes the colour only when it has drifted:
    //     if (!Mathf.Approximately(text.Color.a, num)) { text.Color = …; text.WrapAroundPlanetSurface(…); }
    // A postfix that raised the alpha afterwards would leave `text.Color.a` at 0.6·a
    // while the original keeps computing 0.3·a, so that guard would MISS ON EVERY
    // FRAME - and `WrapAroundPlanetSurface` rebuilds the text mesh geometry. Two mesh
    // rebuilds per named feature per frame, for 71 features, to change one constant.
    //
    // ⇒ Transpile the constant instead. The guard keeps working, the cost is zero, and
    // there is exactly one `ldc.r4 0.3` in the method to hit. `BaseAlpha` being a const
    // means the compiler has already inlined it, so the literal is what is in the IL.
    //
    // ⚠️ IT COUNTS ITS OWN HITS AND SAYS SO. A transpiler that matches nothing returns
    // the method unchanged and Harmony reports SUCCESS - the silent-failure shape this
    // project keeps paying for. Anything other than exactly one substitution is a named
    // error in the log, and the IL is still returned intact so the game runs either way.
    public static class Patch_WorldFeatures_UpdateAlpha
    {
        public const float VanillaAlpha = 0.3f;
        public const float WantedAlpha = 0.6f;

        // MOD_OPTIONS_RETROFIT_1: the baked-in literal is replaced with a CALL to
        // RSW_JawaRulesSettings.CurrentWorldLabelAlpha() instead of a second literal,
        // so the settings slider (and its on/off toggle) is read live on every frame
        // this method runs, with no re-patch and no restart needed to feel it move.
        private static readonly System.Reflection.MethodInfo AlphaGetter =
            AccessTools.Method(typeof(RSW_JawaRulesSettings), nameof(RSW_JawaRulesSettings.CurrentWorldLabelAlpha));

        public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> src)
        {
            var original = new List<CodeInstruction>(src);
            var patched = new List<CodeInstruction>(original.Count);
            int hits = 0;
            foreach (var ins in original)
            {
                if (ins.opcode == OpCodes.Ldc_R4
                    && ins.operand is float f
                    && Mathf.Approximately(f, VanillaAlpha))
                {
                    hits++;
                    // Carry the labels and exception blocks across, or a branch target
                    // that pointed at this instruction lands nowhere. A parameterless
                    // static Call has the same stack effect as the Ldc_R4 it replaces:
                    // one float pushed.
                    var rep = new CodeInstruction(OpCodes.Call, AlphaGetter);
                    rep.labels.AddRange(ins.labels);
                    rep.blocks.AddRange(ins.blocks);
                    patched.Add(rep);
                    continue;
                }
                patched.Add(ins);
            }

            if (hits != 1)
            {
                Log.Error("[RimMandrake.StarWars.JawaRules] world-labels: expected exactly ONE "
                          + VanillaAlpha.ToString("0.00") + " constant in "
                          + "WorldFeatures.UpdateAlpha and found " + hits
                          + ". The label opacity is NOT what was asked for. A game "
                          + "update changed the method; re-read it before trusting "
                          + "the 'armed' line above.");
                return original;   // a partial rewrite (some corners lifted) is worse than none
            }
            return patched;
        }
    }

    // 🔴 Owner, 2026-08-24: "the labels for the world continue to intersect the surface …
    // They need to be slightly farther out from the planet."
    //
    // Every glyph of a world feature name is re-projected onto a shell just above the
    // planet, and the shell's height is one literal, written four times:
    //
    //     WorldFeatureTextMesh_TextMeshPro.cs:146-149
    //         …MultiplyPoint(…).normalized * (layer.Radius + 0.4f)
    //
    // For scale, the game's own shells around the same sphere are clouds at +0.2 and the
    // atmospheric glow at +16.1. So 0.4 is hard against the surface, and lifting it to
    // 1.5 leaves the text an order of magnitude clear of the terrain while staying ten
    // times below the glow.
    //
    // ⚠️ WHAT THIS DOES NOT CLAIM. A perfect sphere at +0.4 should not intersect a
    // terrain mesh whose vertices sit at exactly Radius - each glyph quad's four corners
    // are individually normalised onto the shell, so the chord sag inside one glyph is
    // ~0.1 at most. The observed intersection therefore has a cause this patch does not
    // identify, and raising the shell treats the symptom the owner reported rather than
    // that cause. ⇒ **If 1.5 does not clear it, the number is not the problem** - do not
    // simply keep raising it, because the labels will detach from the limb long before
    // an unrelated cause is fixed by brute force.
    //
    // ⛔ A POSTFIX CANNOT DO THIS, for the same structural reason as the alpha patch but
    // worse: WrapAroundPlanetSurface has already written the vertex buffer and called
    // UpdateVertexData by the time a postfix runs, so a postfix would have to walk and
    // rewrite every vertex of every glyph a second time, per rebuild.
    //
    // ⚠️ FOUR hits, not one - the literal appears once per quad corner. A count of
    // anything else means the method changed shape and is a named error, and the IL is
    // returned intact so the game still runs.
    //
    // ⭐ WorldFeatureTextMesh_Legacy.WrapAroundPlanetSurface is an EMPTY method body, so
    // there is deliberately nothing to patch on the legacy path. Its labels are not
    // wrapped onto the sphere at all and never were.
    public static class Patch_WorldFeatureText_Lift
    {
        public const float VanillaLift = 0.4f;
        public const float WantedLift = 1.5f;
        private const int ExpectedHits = 4;

        // MOD_OPTIONS_RETROFIT_1: same live-read-instead-of-literal swap as the alpha
        // patch above — see its comment.
        private static readonly System.Reflection.MethodInfo LiftGetter =
            AccessTools.Method(typeof(RSW_JawaRulesSettings), nameof(RSW_JawaRulesSettings.CurrentWorldLabelLift));

        public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> src)
        {
            var original = new List<CodeInstruction>(src);
            var patched = new List<CodeInstruction>(original.Count);
            int hits = 0;
            foreach (var ins in original)
            {
                if (ins.opcode == OpCodes.Ldc_R4
                    && ins.operand is float f
                    && Mathf.Approximately(f, VanillaLift))
                {
                    hits++;
                    var rep = new CodeInstruction(OpCodes.Call, LiftGetter);
                    rep.labels.AddRange(ins.labels);
                    rep.blocks.AddRange(ins.blocks);
                    patched.Add(rep);
                    continue;
                }
                patched.Add(ins);
            }

            if (hits != ExpectedHits)
            {
                Log.Error("[RimMandrake.StarWars.JawaRules] world-label-lift: expected exactly " + ExpectedHits
                          + " " + VanillaLift.ToString("0.00") + " constants in "
                          + "WorldFeatureTextMesh_TextMeshPro.WrapAroundPlanetSurface and "
                          + "found " + hits + ". The labels are NOT lifted, or are lifted "
                          + "on only some corners, which would SHEAR the glyphs. Re-read "
                          + "the method before trusting the 'armed' line above.");
                return original;   // a partial rewrite (some corners lifted) is worse than none
            }
            return patched;
        }
    }
}
