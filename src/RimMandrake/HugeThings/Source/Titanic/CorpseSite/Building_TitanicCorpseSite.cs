using System.Collections.Generic;
using System.Text;
using RimWorld;
using UnityEngine;
using System.Linq;
using Verse;
using RimMandrake.HugeThings;

namespace RimMandrake.TitanicCreatures
{
    /// <summary>
    /// Card #4: "T3 corpse becomes a map landmark harvested over days
    /// (camps, spoilage, scavenger draw) - never an instant meat mountain."
    /// This class is the landmark and the spoilage clock; the "over days"
    /// harvesting is JobDriver_HarvestTitanicCorpse /
    /// WorkGiver_HarvestTitanicCorpse working against MakeSessionProducts / CommitHarvest below.
    ///
    /// Spawned in place of the vanilla Corpse by
    /// Patch_Corpse_SpawnSetup_TitanicSite / TitanicCorpseSiteUtility, sized
    /// per Defs/ThingDefs/RM_TitanicCorpseSite.xml (4x4, matching the T3
    /// footprint).
    ///
    /// TITAN_CAMPS_SCAVENGERS_EVENTS_1 adds the other two: once a day a "scavenger draw" (wild predators of the map's own
    /// biomes) and, rarely, a "camp" (a non-hostile faction's people) may come; while they are near the site they eat into
    /// the meat pool (CorpseSiteVisitors). Both have their own Mod Settings toggles under the corpse-site group.
    /// </summary>
    public class Building_TitanicCorpseSite : Building
    {
        private string sourceLabel;
        private ThingDef meatDef;
        private int meatRemaining;
        private ThingDef leatherDef;
        private int leatherRemaining;
        private int lastVisitorsTick = -1;
        private float meatRotProgress;
        private List<Pawn> scavengers = new List<Pawn>();
        private List<Pawn> campers = new List<Pawn>();

        // CORPSE_SITE_SAFETY_1 (B3.12): a pool whose def is gone (a removed mod) is not yield; it can never be harvested or drain.
        public bool HasYield => (meatRemaining > 0 && meatDef != null) || (leatherRemaining > 0 && leatherDef != null);
        private static bool loggedMissingDef;

        public void Setup(string sourceLabelArg, ThingDef meatDefArg, int meatTotal, ThingDef leatherDefArg, int leatherTotal)
        {
            sourceLabel = sourceLabelArg;
            meatDef = meatDefArg;
            meatRemaining = meatTotal;
            leatherDef = leatherDefArg;
            leatherRemaining = leatherTotal;
        }

        public override void SpawnSetup(Map map, bool respawningAfterLoad)
        {
            base.SpawnSetup(map, respawningAfterLoad);
            if (!respawningAfterLoad)
            {
                lastVisitorsTick = Find.TickManager.TicksGame;
            }
        }

        public override void TickRare()
        {
            base.TickRare();
            if (!HasYield)
            {
                Destroy(); // CORPSE_SITE_SAFETY_1 (B3.12): emptied by a load-time reconcile or a mod removal
                return;
            }
            int now = Find.TickManager.TicksGame;
            if (lastVisitorsTick < 0) lastVisitorsTick = now;
            if (now - lastVisitorsTick >= RM_TitanicKernel.TicksPerDay)
            {
                lastVisitorsTick = now;
                DailyVisitors();
            }

            var rot = meatRemaining > 0 ? meatDef?.GetCompProperties<CompProperties_Rottable>() : null;
            if (rot != null)
            {
                // Match CompRottable.CompTickRare and the source meat's fresh lifetime.
                meatRotProgress += GenTemperature.RotRateAtTemperature(AmbientTemperature) * 250;
                if (meatRotProgress >= rot.TicksToRotStart) meatRemaining = 0;
            }
            FinishSession();
        }

        /// <summary>TITAN_CAMPS_SCAVENGERS_EVENTS_1: visitors near the site take their day's share of the meat, then the day's
        /// rolls for a new scavenger draw and a camp (never while the last ones are still here).</summary>
        private void DailyVisitors()
        {
            scavengers.RemoveAll(p => p == null || p.Dead || p.Destroyed);
            campers.RemoveAll(p => p == null || p.Dead || p.Destroyed || !p.Spawned);
            int near = 0;
            foreach (Pawn p in scavengers) if (CorpseSiteVisitors.AtSite(p, this)) near++;
            foreach (Pawn p in campers) if (CorpseSiteVisitors.AtSite(p, this)) near++;
            int per = RM_HugeThingsSettings.corpseSiteVisitorMeatPerDay;
            int take = RM_TitanicKernel.VisitorTake(meatRemaining, near, per);
            meatRemaining = Mathf.Max(0, meatRemaining - take);
            visitorsEatenTotal += take;
            if (meatRemaining <= 0 || Map == null) return;
            if (RM_HugeThingsSettings.CorpseScavengersActive && !scavengers.Any(p => p.Spawned)
                && Rand.Chance(RM_HugeThingsSettings.corpseSiteScavengerDailyChance))
            {
                int n = RM_TitanicKernel.ScavengerCount(meatRemaining, per, RM_HugeThingsSettings.corpseSiteScavengerMax);
                scavengers.AddRange(CorpseSiteVisitors.DrawScavengers(this, n));
            }
            if (RM_HugeThingsSettings.CorpseCampsActive && campers.Count == 0 && Rand.Chance(RM_HugeThingsSettings.corpseSiteCampDailyChance))
            {
                campers.AddRange(CorpseSiteVisitors.MakeCamp(this));
            }
        }

        private int visitorsEatenTotal;

        /// <summary>Debug/validation hook: the visitors this site tracks, and what they have eaten so far.</summary>
        public int ScavengerCount => scavengers.Count(p => p != null && p.Spawned);
        public int CamperCount => campers.Count(p => p != null && p.Spawned);
        public int VisitorsEatenTotal => visitorsEatenTotal;
        public int MeatRemaining => meatRemaining;
        public IEnumerable<Pawn> Scavengers => scavengers;
        public IEnumerable<Pawn> Campers => campers;
        public void DebugDailyStep()
        {
            DailyVisitors();
            FinishSession();
        }

        /// <summary>
        /// One work session's worth of extraction - never the whole pool, so
        /// harvesting a T3 corpse genuinely takes multiple visits/days rather
        /// than one long toil that behaves like an instant butcher underneath.
        /// CORPSE_SITE_SAFETY_1 (B3.11): this only MAKES the products; the pool is reduced by CommitHarvest with what was actually
        /// placed, so an unplaceable remainder stays in the pool.
        /// </summary>
        public System.Collections.Generic.List<Thing> MakeSessionProducts()
        {
            var results = new System.Collections.Generic.List<Thing>();
            int meatTake = RM_TitanicKernel.HarvestTake(meatRemaining, RM_HugeThingsSettings.corpseSiteHarvestMeatPerSession);
            if (meatTake > 0 && meatDef != null)
            {
                Thing meat = ThingMaker.MakeThing(meatDef);
                meat.stackCount = meatTake;
                results.Add(meat);
            }
            int leatherTake = RM_TitanicKernel.HarvestTake(leatherRemaining, RM_HugeThingsSettings.corpseSiteHarvestLeatherPerSession);
            if (leatherTake > 0 && leatherDef != null)
            {
                Thing leather = ThingMaker.MakeThing(leatherDef);
                leather.stackCount = leatherTake;
                results.Add(leather);
            }
            return results;
        }

        /// <summary>Takes `delivered` units of `def` out of its pool (never below zero).</summary>
        public void CommitHarvest(ThingDef def, int delivered)
        {
            if (def == null || delivered <= 0) return;
            if (def == meatDef) meatRemaining = Mathf.Max(0, meatRemaining - delivered);
            else if (def == leatherDef) leatherRemaining = Mathf.Max(0, leatherRemaining - delivered);
        }

        /// <summary>Ends a session: an emptied site goes.</summary>
        public void FinishSession()
        {
            if (!HasYield && !Destroyed)
            {
                Destroy();
            }
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref sourceLabel, "sourceLabel");
            Scribe_Defs.Look(ref meatDef, "meatDef");
            Scribe_Values.Look(ref meatRemaining, "meatRemaining");
            Scribe_Defs.Look(ref leatherDef, "leatherDef");
            Scribe_Values.Look(ref leatherRemaining, "leatherRemaining");
            Scribe_Values.Look(ref lastVisitorsTick, "lastSpoilageTick", -1);
            Scribe_Values.Look(ref meatRotProgress, "meatRotProgress");
            Scribe_Collections.Look(ref scavengers, "rmScavengers", LookMode.Reference);
            Scribe_Collections.Look(ref campers, "rmCampers", LookMode.Reference);
            Scribe_Values.Look(ref visitorsEatenTotal, "rmVisitorsEaten", 0);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                if (scavengers == null) scavengers = new List<Pawn>();
                if (campers == null) campers = new List<Pawn>();
                scavengers.RemoveAll(p => p == null);
                campers.RemoveAll(p => p == null);
                // CORPSE_SITE_SAFETY_1 (B3.12): a pool whose def no longer loads is zeroed (an empty site is removed on its next
                // rare tick, never during load).
                if ((meatDef == null && meatRemaining > 0) || (leatherDef == null && leatherRemaining > 0))
                {
                    if (!loggedMissingDef)
                    {
                        loggedMissingDef = true;
                        Log.Warning("[RimMandrake.TitanicCreatures] a titan corpse site's meat or leather def no longer exists; that pool is emptied.");
                    }
                    if (meatDef == null) meatRemaining = 0;
                    if (leatherDef == null) leatherRemaining = 0;
                }
            }
        }

        /// <summary>From this share of the meat's fresh life on, the pane says the meat is turning (the player's last days to cut it).</summary>
        private const float TurningFrom = 0.7f;

        private bool MeatTurning()
        {
            var rot = meatRemaining > 0 ? meatDef?.GetCompProperties<CompProperties_Rottable>() : null;
            return rot != null && rot.TicksToRotStart > 0 && meatRotProgress >= TurningFrom * rot.TicksToRotStart;
        }

        /// <summary>One click: what is left, in words, and who else is at it. The counts are on the card (SpecialDisplayStats).</summary>
        public override string GetInspectString()
        {
            var sb = new StringBuilder(base.GetInspectString());
            if (sb.Length > 0)
            {
                sb.AppendLine();
            }
            bool meat = meatRemaining > 0 && meatDef != null, hide = leatherRemaining > 0 && leatherDef != null;
            string left = meat && MeatTurning() ? "RM_TitanicCorpseSite_PaneTurning"
                : meat && hide ? "RM_TitanicCorpseSite_PaneMeatAndHide"
                : meat ? "RM_TitanicCorpseSite_PaneMeatOnly" : "RM_TitanicCorpseSite_PaneHideOnly";
            sb.Append(left.Translate(sourceLabel));
            int sc = scavengers.Count(p => CorpseSiteVisitors.AtSite(p, this)), cm = campers.Count(p => CorpseSiteVisitors.AtSite(p, this));
            if (sc + cm > 0)
            {
                sb.AppendLine();
                sb.Append((sc > 0 && cm > 0 ? "RM_TitanicCorpseSite_PaneBoth" : sc > 0 ? "RM_TitanicCorpseSite_PaneScavengers"
                    : "RM_TitanicCorpseSite_PaneCamp").Translate());
            }
            return sb.ToString();
        }

        /// <summary>The card: the two pools and the visitors, as figures.</summary>
        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            foreach (StatDrawEntry row in base.SpecialDisplayStats()) yield return row;
            StatCategoryDef cat = StatCategoryDefOf.Building;
            yield return new StatDrawEntry(cat, "RM_TitanicCorpseSite_CardMeat".Translate(), meatRemaining.ToString(),
                "RM_TitanicCorpseSite_CardMeat_Desc".Translate(), 1980);
            yield return new StatDrawEntry(cat, "RM_TitanicCorpseSite_CardLeather".Translate(), leatherRemaining.ToString(),
                "RM_TitanicCorpseSite_CardLeather_Desc".Translate(), 1970);
            int sc = scavengers.Count(p => CorpseSiteVisitors.AtSite(p, this)), cm = campers.Count(p => CorpseSiteVisitors.AtSite(p, this));
            yield return new StatDrawEntry(cat, "RM_TitanicCorpseSite_CardVisitors".Translate(),
                "RM_TitanicCorpseSite_CardVisitorsValue".Translate(sc, cm), "RM_TitanicCorpseSite_CardVisitors_Desc".Translate(), 1960);
        }
    }
}
