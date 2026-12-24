using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.TileFeatures
{
    public class RM_CompProperties_GeyserGas : CompProperties
    {
        public GasType gasType = GasType.ToxGas;
        public IntRange activeTicksRange = new IntRange(1500, 3000);
        public IntRange inactiveTicksRange = new IntRange(30000, 90000);
        public int gasPerRareTick = 1020;

        // Keyed lines of the inspect pane, one pair per vent, set in the def.
        public string blowingKey;
        public string quietKey;

        public RM_CompProperties_GeyserGas()
        {
            compClass = typeof(RM_CompGeyserGas);
        }

        public override IEnumerable<string> ConfigErrors(ThingDef parentDef)
        {
            foreach (string e in base.ConfigErrors(parentDef)) yield return e;
            if (blowingKey.NullOrEmpty() || quietKey.NullOrEmpty())
                yield return "RM_CompProperties_GeyserGas on " + parentDef.defName + ": blowingKey and quietKey are both needed for the inspect pane";
        }
    }

    /// <summary>A natural vent: quiet for a while, then releases vanilla grid gas from its centre for a while.
    /// The parent must tick rarely (tickerType Rare).</summary>
    // ONE_CLICK_KEYS: RM_TileFeatures_Pane_*Vent_*
    public class RM_CompGeyserGas : ThingComp
    {
        private bool active;
        private int ticksLeft = -1;

        public RM_CompProperties_GeyserGas Props => (RM_CompProperties_GeyserGas)props;

        public bool Active => active;

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            if (!respawningAfterLoad && ticksLeft < 0) ticksLeft = Props.inactiveTicksRange.RandomInRange;
        }

        public override void CompTickRare()
        {
            base.CompTickRare();
            Map map = parent.Map;
            if (map == null) return;
            ticksLeft -= GenTicks.TickRareInterval;
            if (ticksLeft <= 0)
            {
                active = !active;
                ticksLeft = active ? Props.activeTicksRange.RandomInRange : Props.inactiveTicksRange.RandomInRange;
            }
            if (active && RM_TileFeaturesSettings.ventsEnabled && Props.gasPerRareTick > 0)
                GasUtility.AddGas(parent.OccupiedRect().CenterCell, map, Props.gasType, Props.gasPerRareTick);
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            yield return RM_PaneText.Row(parent, "RM_TileFeatures_Card_Blows_Label".Translate(),
                "RM_TileFeatures_Card_Blows_Value".Translate(Hours(Props.activeTicksRange.min), Hours(Props.activeTicksRange.max)),
                "RM_TileFeatures_Card_Blows_Report".Translate(), 0);
            yield return RM_PaneText.Row(parent, "RM_TileFeatures_Card_Rests_Label".Translate(),
                "RM_TileFeatures_Card_Rests_Value".Translate(Hours(Props.inactiveTicksRange.min), Hours(Props.inactiveTicksRange.max)),
                "RM_TileFeatures_Card_Rests_Report".Translate(), 1);
        }

        private static string Hours(int ticks) => ticks.ToStringTicksToPeriod(allowSeconds: false);

        public override string CompInspectStringExtra()
        {
            if (!RM_TileFeaturesSettings.ventsEnabled) return "RM_TileFeatures_Pane_Vent_SwitchedOff".Translate().Resolve();
            string key = active ? Props.blowingKey : Props.quietKey;
            return key.NullOrEmpty() ? null : key.Translate().Resolve();
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref active, "rmVentActive", false);
            Scribe_Values.Look(ref ticksLeft, "rmVentTicksLeft", -1);
        }
    }
}
