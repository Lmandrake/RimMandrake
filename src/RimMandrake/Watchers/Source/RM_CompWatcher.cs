using System.Collections.Generic;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Watchers
{
    public class RM_CompProperties_Watcher : CompProperties
    {
        public RM_CompProperties_Watcher()
        {
            compClass = typeof(RM_CompWatcher);
        }
    }

    /// <summary>
    /// WATCHER_CREATURES_MOD_1, design §3. Injected on every race carrying RM_WatcherExtension.
    /// Two jobs: the medium backstop (the RM_CompWaterLocked shape: found off its medium while
    /// idling, walk back; this also covers a wild spawn on a non-medium cell), and the orphan guard
    /// (a hidden hediff with no watch job holding it is removed: the hidden state can never outlive
    /// the job). If no medium cell is reachable it gives up and lives as a plain animal that never
    /// hides (it only ever hides on its medium), re-checking now and then.
    /// Tamed members obey the same lock (owner ruling Q3, 2026-10-03: a tamed piinnok always stays
    /// on deep sand: it lives in a pen with deep sand or heads back to it).
    /// </summary>
    public class RM_CompWatcher : ThingComp
    {
        private const int CheckInterval = RM_WatcherKernel.CheckInterval;
        private const int NoMediumRecheckTicks = RM_WatcherKernel.NoMediumRecheckTicks;

        public int noMediumUntilTick = -1;
        /// <summary>A neighbour's alarm ripple holds it under until this tick (RM_WatcherAlarm).</summary>
        public int alarmUntilTick = -1;
        private RM_WatcherExtension ext;

        public RM_WatcherExtension Ext => ext ?? (ext = parent.def.GetModExtension<RM_WatcherExtension>());

        public bool Alarmed => Find.TickManager.TicksGame < alarmUntilTick;

        public bool NoMediumReachable => Find.TickManager.TicksGame < noMediumUntilTick;

        // Idle jobs the backstop may interrupt. Fleeing, eating, sleeping, being led or carried are left alone.
        private static readonly HashSet<string> IdleJobs = new HashSet<string> { "Wait", "Wait_Wander", "GotoWander", "Goto", "Wait_MaintainPosture" };

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref noMediumUntilTick, "rmWatcherNoMediumUntil", -1);
            Scribe_Values.Look(ref alarmUntilTick, "rmWatcherAlarmUntil", -1);
            Scribe_Values.Look(ref hideTick, "rmWatcherHideTick", -100000);
            Scribe_Values.Look(ref riseTick, "rmWatcherRiseTick", -100000);
        }

        /// <summary>Whom it watches now (set by the watch job; null while it watches nobody or hides).</summary>
        public Pawn watched;

        // --- the watching eye (members with RM_WatcherExtension.eyeTexPath; RM_WatcherEyeDraw). Not saved, but for the two ticks:
        // after a load the eye starts at rest, and a hidden one is still a dimple.
        /// <summary>The eye's moving state, stepped by RM_WatcherEyeDraw only while it is drawn.</summary>
        public EyeState eye;
        public int eyeTick = -100000;
        /// <summary>When it last went under and when it last came up (RM_WatcherUtility.Hide / Emerge). They only time the two moving
        /// pictures; whether it IS under is the hidden hediff's to say.</summary>
        public int hideTick = -100000, riseTick = -100000;

        /// <summary>The comp of a living eye member, or null.</summary>
        public static RM_CompWatcher EyeOf(Pawn p)
        {
            RM_CompWatcher c = p.GetComp<RM_CompWatcher>();
            return c != null && c.Ext != null && !c.Ext.eyeTexPath.NullOrEmpty() ? c : null;
        }

        // The engine keeps a pawn's list of pictures until something it compares changes, and "spawned" is not one of those things. An
        // eye member's body picture is off only while it is spawned (RM_PawnRenderNodeWorker_WatcherEye), so the list is made again
        // at each spawn and despawn: else a carried one showed nothing, and one set down showed its old body under the eye.
        private void RedrawBody()
        {
            if (Ext != null && !Ext.eyeTexPath.NullOrEmpty() && parent is Pawn p)
            {
                p.Drawer?.renderer?.SetAllGraphicsDirty();
            }
        }

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            RedrawBody();
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            RedrawBody();
        }

        public override void PostDraw()
        {
            base.PostDraw();
            RM_WatcherExtension e = Ext;
            if (e == null || e.eyeTexPath.NullOrEmpty() || !(parent is Pawn p) || p.Dead || !p.Spawned)
            {
                return;
            }
            RM_WatcherEyeDraw.Draw(this, p, e);
        }

        public override void CompTick()
        {
            base.CompTick();
            if (!parent.IsHashIntervalTick(CheckInterval))
            {
                return;
            }
            var pawn = parent as Pawn;
            RM_WatcherExtension e = Ext;
            if (pawn == null || e == null || !pawn.Spawned || pawn.Dead)
            {
                return;
            }
            JobDef cur = pawn.CurJobDef;
            if (!RM_JobDriver_Watch.InWatchJob(pawn) && RM_WatcherUtility.IsHidden(pawn, e))
            {
                RM_WatcherSign none = null;
                RM_WatcherUtility.Emerge(pawn, e, ref none, false);
                RM_WatcherUtility.RemoveSignsOf(pawn, pawn.Map, e.signDef);
            }
            if (!RM_WatcherKernel.ShouldSeekMedium(RM_WatchersSettings.watchersEnabled, RM_WatchersSettings.stayOnMedium, e.HasMedium,
                    pawn.Downed, pawn.InMentalState, NoMediumReachable, RM_WatcherUtility.OnMedium(pawn, e),
                    cur != null, cur != null && IdleJobs.Contains(cur.defName)))
            {
                return;
            }
            if (RM_WatcherUtility.TryFindMediumCell(pawn, e, out IntVec3 cell))
            {
                Job go = JobMaker.MakeJob(RM_WatchersDefOf.RM_WatcherRelocate, cell);
                go.locomotionUrgency = LocomotionUrgency.Walk;
                pawn.jobs.StartJob(go, JobCondition.InterruptForced);
            }
            else
            {
                noMediumUntilTick = Find.TickManager.TicksGame + NoMediumRecheckTicks;
            }
        }

        public override string CompInspectStringExtra()
        {
            return Alarmed ? "RM_Watchers_InspectAlarmed".Translate().ToString() : null;
        }
    }

    /// <summary>Gives every race carrying RM_WatcherExtension its RM_CompWatcher (the
    /// RM_SandSwimStartup pattern), so a member writes one extension and nothing else.</summary>
    [StaticConstructorOnStartup]
    public static class RM_WatcherStartup
    {
        static RM_WatcherStartup()
        {
            foreach (ThingDef def in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (def.race == null || !def.HasModExtension<RM_WatcherExtension>())
                {
                    continue;
                }
                if (def.comps == null)
                {
                    def.comps = new List<CompProperties>();
                }
                if (!def.comps.Exists(c => c is RM_CompProperties_Watcher))
                {
                    def.comps.Add(new RM_CompProperties_Watcher());
                }
                RM_WatcherExtension ext = def.GetModExtension<RM_WatcherExtension>();
                AuditMedium(def, ext);
                RM_WatcherDeath.InstallDeathAction(def, ext);
                foreach (string err in RM_WatcherKernel.FragilityErrors(def.race.baseHealthScale, ext.maxLethalDamage))
                {
                    Log.Error("[Watchers] " + def.defName + ": " + err);
                }
            }
        }

        /// <summary>The water half of the medium lock (owner ruling 2026-10-08: media are ground AND water). A water medium works on
        /// the kit as built (the sign is Ethereal, so it spawns on any terrain; relocation and wander only need Standable cells) as long
        /// as the terrain is passable, the race is waterSeeker where the terrain is avoidWander, and no swimming sprite hides the peek.</summary>
        private static void AuditMedium(ThingDef race, RM_WatcherExtension ext)
        {
            if (ext == null || !ext.HasMedium)
            {
                return;
            }
            bool impassable = false, avoidWander = false, water = false;
            foreach (TerrainDef t in ext.mediumTerrains)
            {
                if (t == null)
                {
                    continue;
                }
                impassable |= t.passability == Traversability.Impassable;
                avoidWander |= t.avoidWander;
                water |= t.IsWater;
            }
            bool swimSprite = false;
            foreach (PawnKindDef k in DefDatabase<PawnKindDef>.AllDefsListForReading)
            {
                if (k.race != race || k.lifeStages == null)
                {
                    continue;
                }
                foreach (PawnKindLifeStage ls in k.lifeStages)
                {
                    swimSprite |= ls?.swimmingGraphicData != null;
                }
            }
            var errors = new List<string>();
            var warnings = new List<string>();
            RM_WatcherKernel.MediumAudit(impassable, avoidWander, water, race.race.waterSeeker, swimSprite, errors, warnings);
            foreach (string e in errors)
            {
                Log.Error("[Watchers] " + race.defName + ": " + e);
            }
            foreach (string w in warnings)
            {
                Log.Warning("[Watchers] " + race.defName + ": " + w);
            }
        }
    }
}
