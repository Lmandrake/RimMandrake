using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // ════════════════════════════════════════════════════════════════════
    // Orichalc, the metal of the Rakata, acts and heals only inside the field of an emitter (the user, 2026-12-25 and
    // 2026-12-26; design/truestore/the_ship.md, "Its metal and the emitters"). No emitter is built, so today every
    // answer here is no.
    //
    // To build an emitter: give its ThingDef a comp that implements RM_IEmitterField. Nothing else registers it. How far
    // the field reaches, what power it needs and which things it mends are that comp's own answer.
    // ════════════════════════════════════════════════════════════════════
    public interface RM_IEmitterField
    {
        /// <summary>Does this emitter, as it runs now, fill this thing? The thing is spawned on the emitter's map.</summary>
        bool FieldCovers(Thing thing);
    }

    public static class RM_EmitterField
    {
        private static List<ThingDef> emitterDefs;

        // Read once, at the first question: a spawned thing asks, so every def is loaded.
        private static List<ThingDef> EmitterDefs => emitterDefs ?? (emitterDefs =
            DefDatabase<ThingDef>.AllDefsListForReading.FindAll(d => d.comps != null && d.comps.Exists(
                c => c.compClass != null && typeof(RM_IEmitterField).IsAssignableFrom(c.compClass))));

        /// <summary>Is this thing inside the field of an emitter? No for a thing that is not on a map.</summary>
        public static bool Covers(Thing thing)
        {
            if (thing == null || !thing.Spawned)
            {
                return false;
            }
            foreach (ThingDef def in EmitterDefs)
            {
                foreach (Thing emitter in thing.Map.listerThings.ThingsOfDef(def))
                {
                    foreach (ThingComp comp in ((ThingWithComps)emitter).AllComps)
                    {
                        if (comp is RM_IEmitterField field && field.FieldCovers(thing))
                        {
                            return true;
                        }
                    }
                }
            }
            return false;
        }
    }

    /// <summary>
    /// The game's own self-healing, held to an emitter's field. Outside a field no time counts toward the next hit point.
    ///   &lt;li Class="CompProperties_SelfhealHitpoints"&gt;
    ///     &lt;compClass&gt;RimMandrake.CreatureBehaviors.RM_CompSelfhealInEmitterField&lt;/compClass&gt;
    ///     &lt;ticksPerHeal&gt;500&lt;/ticksPerHeal&gt;
    ///   &lt;/li&gt;
    /// </summary>
    public class RM_CompSelfhealInEmitterField : CompSelfhealHitpoints
    {
        public override void CompTickInterval(int delta)
        {
            if (RM_EmitterField.Covers(parent)) base.CompTickInterval(delta);
        }

        public override void CompTickRare()
        {
            if (RM_EmitterField.Covers(parent)) base.CompTickRare();
        }

        public override void CompTickLong()
        {
            if (RM_EmitterField.Covers(parent)) base.CompTickLong();
        }
    }
}
