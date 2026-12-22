using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.LeaningScrub
{
    // ════════════════════════════════════════════════════════════════════
    // LEANINGSCRUB_GPT_ENRICHMENT_1 part 3 — named sweetline trees, on one comp:
    //   name     generated once at first spawn from the comp's namer
    //            RulePackDef, unique among sweetline trees on the map, Scribed;
    //            shown as the tree's label.
    //   wool     a Scribed timer: every woolIntervalDays a mature tree lets go
    //            woolCount of woolThing (sweetline felt) beside its trunk: the
    //            generous free path, which keeps going after a harvest (R11).
    //   felt     SWEETLINE_SCRATCHING_TREE_BUILD_1: the felt store. Animals that
    //            rub their coats off here (RM_SweetlineScratching.cs) bank a share
    //            of each coat; a harvest pays the whole store out on top of the
    //            base yield (GetAdditionalHarvestYield).
    // Plants only TickLong, so the timer rides CompTickLong (never CompTick)
    // and the engine's own Long cadence is the only throttle.
    //
    // NOT here, a filed follow-up: the resident guardian that harm wakes (the guardian
    // creature is not designed yet).
    // ════════════════════════════════════════════════════════════════════
    public class RM_CompProperties_SweetlineStation : CompProperties
    {
        public RulePackDef namer;
        public ThingDef woolThing;
        public int woolCount = 5;
        public float woolIntervalDays = 5f;
        // SWEETLINE_SCRATCHING_TREE_BUILD_1: rubbed coat felts into the bark at this rate (four
        // units of coat make one of felt), up to feltCap; paid out at harvest.
        public float feltPerCoatUnit = 0.25f;
        public float feltCap = 120f;

        public RM_CompProperties_SweetlineStation()
        {
            compClass = typeof(RM_CompSweetlineStation);
        }

        public override IEnumerable<string> ConfigErrors(ThingDef parentDef)
        {
            foreach (string e in base.ConfigErrors(parentDef))
            {
                yield return e;
            }
            if (namer == null)
            {
                yield return "RM_CompProperties_SweetlineStation has no namer.";
            }
            if (woolThing == null)
            {
                yield return "RM_CompProperties_SweetlineStation has no woolThing.";
            }
        }
    }

    public class RM_CompSweetlineStation : ThingComp
    {
        private string treeName;
        private int nextWoolTick = -1;
        private float feltStore;

        public RM_CompProperties_SweetlineStation Props => (RM_CompProperties_SweetlineStation)props;

        public string TreeName => treeName;

        private static bool Enabled => RM_WindCalendar.On(RM_LeaningScrubSettings.sweetlineStationsEnabled);

        private bool everMature;

        // Owner 2026-10-03 (LEANINGSCRUB_SWEETLINE_GUARDIAN_1 ruling, "a harvested tree keeps
        // shedding"): a harvest resets growth to 0.05, so a tree that has once matured counts
        // as grown for shedding and the inspect line.
        private bool Mature
        {
            get
            {
                if (!everMature && parent is Plant plant && plant.LifeStage == PlantLifeStage.Mature)
                {
                    everMature = true;
                }
                return everMature;
            }
        }

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            RM_SweetlineScratching.Register(parent);
            _ = Mature;
            if (treeName == null && Props.namer != null)
            {
                treeName = NameGenerator.GenerateName(Props.namer, n => !NameTakenOnMap(n));
            }
            if (nextWoolTick < 0)
            {
                // Stagger first sheds so a map's trees never shed in unison.
                nextWoolTick = Find.TickManager.TicksGame
                    + Rand.Range(0, (int)(Props.woolIntervalDays * GenDate.TicksPerDay));
            }
        }

        private bool NameTakenOnMap(string candidate)
        {
            Map map = parent.Map;
            if (map == null)
            {
                return false;
            }
            foreach (Thing t in map.listerThings.ThingsOfDef(parent.def))
            {
                if (t != parent && t.TryGetComp<RM_CompSweetlineStation>()?.TreeName == candidate)
                {
                    return true;
                }
            }
            return false;
        }

        public override void CompTickLong()
        {
            base.CompTickLong();
            if (parent.Spawned)
            {
                _ = Mature;
            }
            if (!Enabled || !parent.Spawned || Props.woolThing == null)
            {
                return;
            }
            int now = Find.TickManager.TicksGame;
            if (now < nextWoolTick)
            {
                return;
            }
            nextWoolTick = now + (int)(Props.woolIntervalDays * GenDate.TicksPerDay);
            if (!Mature)
            {
                return;
            }
            Thing wool = ThingMaker.MakeThing(Props.woolThing);
            wool.stackCount = Props.woolCount;
            GenPlace.TryPlaceThing(wool, parent.Position, parent.Map, ThingPlaceMode.Near);
        }

        public float FeltStore => feltStore;

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            RM_SweetlineScratching.Deregister(parent, map);
        }

        /// <summary>SWEETLINE_SCRATCHING_TREE_BUILD_1: an animal finished rubbing its coat off here.</summary>
        public void Notify_Scratched(float coatUnitsFelted)
        {
            feltStore = RM_CoatKernel.AddFelt(feltStore, coatUnitsFelted, Props.feltPerCoatUnit, Props.feltCap);
        }

        // Paid out once per harvest (JobDriver_PlantWork is the only caller). Reset here rather
        // than in PlantCollected so a failed harvest roll does not throw the store away.
        public override IEnumerable<ThingDefCountClass> GetAdditionalHarvestYield()
        {
            _ = Mature;
            int pay = RM_CoatKernel.Payout(feltStore, Enabled, Props.woolThing != null);
            if (pay <= 0)
            {
                return System.Linq.Enumerable.Empty<ThingDefCountClass>();
            }
            feltStore -= pay;
            return new List<ThingDefCountClass> { new ThingDefCountClass(Props.woolThing, pay) };
        }

        public override string TransformLabel(string label)
        {
            if (!Enabled || treeName.NullOrEmpty())
            {
                return label;
            }
            return treeName + " (" + label + ")";
        }

        public override string CompInspectStringExtra()
        {
            if (!Enabled || !Mature || Props.woolThing == null)
            {
                return null;
            }
            string felt = feltStore >= 1f
                ? "\nFelted into the bark: " + Mathf.FloorToInt(feltStore) + " (harvestable)."
                : "";
            int left = nextWoolTick - Find.TickManager.TicksGame;
            if (left <= 0)
            {
                return "Loose " + Props.woolThing.label + " ready to fall." + felt;
            }
            return "Loose " + Props.woolThing.label + " falls in " + left.ToStringTicksToPeriod() + "." + felt;
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref treeName, "rmSweetlineName");
            Scribe_Values.Look(ref nextWoolTick, "rmSweetlineNextWool", -1);
            Scribe_Values.Look(ref everMature, "rmSweetlineEverMature", false);
            Scribe_Values.Look(ref feltStore, "rmSweetlineFeltStore", 0f);
        }
    }
}
