// The few members of the game that RM_EmitterField.cs touches. CompSelfhealHitpoints is the game's own body (1.7).
using System;
using System.Collections.Generic;

namespace Verse
{
    public class CompProperties { public Type compClass; }
    public class ThingDef { public string defName; public List<CompProperties> comps = new List<CompProperties>(); }
    public static class DefDatabase<T> { public static readonly List<T> AllDefsListForReading = new List<T>(); }

    public class ListerThings
    {
        public readonly List<Thing> all = new List<Thing>();
        public List<Thing> ThingsOfDef(ThingDef def) => all.FindAll(t => t.def == def);
    }

    public class Map { public readonly ListerThings listerThings = new ListerThings(); }

    public class Thing
    {
        public ThingDef def;
        public Map Map;
        public int HitPoints, MaxHitPoints, x;
        public bool Spawned => Map != null;
    }

    public class ThingWithComps : Thing
    {
        public readonly List<ThingComp> AllComps = new List<ThingComp>();
    }

    public class ThingComp
    {
        public ThingWithComps parent;
        public CompProperties props;
        public virtual void CompTickInterval(int delta) { }
        public virtual void CompTickRare() { }
        public virtual void CompTickLong() { }
    }
}

namespace RimWorld
{
    public class CompProperties_SelfhealHitpoints : Verse.CompProperties { public int ticksPerHeal; }

    public class CompSelfhealHitpoints : Verse.ThingComp
    {
        public int ticksPassedSinceLastHeal;
        public CompProperties_SelfhealHitpoints Props => (CompProperties_SelfhealHitpoints)props;
        public override void CompTickInterval(int delta) { TickInterval(delta); }
        public override void CompTickRare() { TickInterval(250); }
        public override void CompTickLong() { TickInterval(2000); }

        private void TickInterval(int ticks)
        {
            ticksPassedSinceLastHeal += ticks;
            if (ticksPassedSinceLastHeal >= Props.ticksPerHeal)
            {
                ticksPassedSinceLastHeal = 0;
                if (parent.HitPoints < parent.MaxHitPoints)
                {
                    parent.HitPoints++;
                }
            }
        }
    }
}
