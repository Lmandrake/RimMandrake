using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    // VENOMVINE_CONTACT_VENOM_BUILD_1. XML shape:
    //
    //   <ThingDef ParentName="PlantBase">
    //     <defName>RM_Venomvine</defName>
    //     ...
    //     <comps>
    //       <li Class="RimMandrake.EnvironmentalHazards.CompProperties_ContactVenom">
    //         <damageDef>RM_VenomvineScratch</damageDef>
    //         <damageAmount>3</damageAmount>
    //         <armorPenetration>0.05</armorPenetration>
    //         <contactIntervalTicks>2500</contactIntervalTicks>
    //         <bodyHeight>Bottom</bodyHeight>
    //       </li>
    //     </comps>
    //   </ThingDef>
    //
    // Generic on purpose (design §1b "class shape"): the shrubland thicket
    // form and any later thorn plant reuse this with different numbers, and
    // nothing here names a plant, a biome or a campaign.
    public class CompProperties_ContactVenom : CompProperties
    {
        // The scratch dealt on contact. A DamageDef whose own XML carries the
        // additionalHediffs → this is where the venom lives; no C# here ever
        // touches a HediffDef by name. Null falls back to vanilla Scratch,
        // which is a plain injury with no venom — a legible degradation, not
        // a crash.
        public DamageDef damageDef;

        public float damageAmount = 3f;
        public float armorPenetration = 0.05f;

        // One in-game hour. Also the pruning window: a pawn out of contact
        // for longer than this is forgotten entirely.
        public int contactIntervalTicks = 2500;

        // Thorns take the legs (design §1b "damage shape").
        public BodyPartHeight bodyHeight = BodyPartHeight.Bottom;

        // A plant under this growth does not scratch (VENOMVINE_BUILD_SCRUB_GROWS_TEETH: a fresh runner is safe until half
        // grown). 0 = always armed, every def that does not set it.
        public float minGrowth = 0f;

        // Opt-in: routine player work detours; only the named expedition job crosses.
        public bool avoidRoutine = false;

        public CompProperties_ContactVenom()
        {
            compClass = typeof(CompContactVenom);
        }
    }

    // The plant-side half. It does NOTHING on tick and must never depend on
    // ticking: PlantBase sets tickerType Long (every 2000 ticks, ~33 s) and a
    // pawn crossing a cell is there for ~10-20 ticks, so a comp that watched
    // its own cell from CompTick would miss essentially every crossing
    // (MEASURED, design §1a). All it does is tell the map's
    // MapComponent_ContactVenom which cell it holds; the MapComponent does
    // the sampling at a cadence of its own, O(pawns) and independent of how
    // many vines are standing.
    public class CompContactVenom : ThingComp
    {
        public CompProperties_ContactVenom Props => (CompProperties_ContactVenom)props;

        // The cell actually registered, cached rather than re-read from
        // parent.Position at deregistration time: Thing.DeSpawn clears the
        // thing's map/position state around the comp callback, so the only
        // cell we can be sure of removing is the one we put in.
        private IntVec3 registeredCell = IntVec3.Invalid;

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            Register(parent.Map);
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            Deregister(map);
        }

        /// <summary>The player's people standing in this very stand, first in first. Empty when the readouts or the
        /// thorns are switched off.</summary>
        private List<Pawn> CaughtHere(out MapComponent_ContactVenom tracker)
        {
            tracker = null;
            List<Pawn> inside = new List<Pawn>();
            if (!RM_EnvironmentalHazardsSettings.hazardClockReadoutsEnabled || !RM_EnvironmentalHazardsSettings.contactVenomEnabled
                || parent.Map == null)
            {
                return inside;
            }
            tracker = parent.Map.GetComponent<MapComponent_ContactVenom>();
            if (tracker == null)
            {
                return inside;
            }
            tracker.ColonistsInContact(inside);
            inside.RemoveAll(p => p.Position != parent.Position); // the tracker lists the whole map; keep only this stand's cell
            return inside;
        }

        /// <summary>ENVHAZARDS_HAZARD_CLOCK_READOUTS_1: on the stand, say who is caught in it. The clock is on the card.</summary>
        // ONE_CLICK_KEYS: RM_EnvHaz_Pane_*_One, RM_EnvHaz_Pane_*_Two, RM_EnvHaz_Pane_*_Three, RM_EnvHaz_Pane_*_Many
        public override string CompInspectStringExtra()
        {
            List<Pawn> inside = CaughtHere(out _);
            if (inside.Count == 0)
            {
                return null;
            }
            string key = inside.Count == 1 ? "RM_EnvHaz_Pane_ContactVenom_One"
                : inside.Count == 2 ? "RM_EnvHaz_Pane_ContactVenom_Two"
                : inside.Count == 3 ? "RM_EnvHaz_Pane_ContactVenom_Three"
                : "RM_EnvHaz_Pane_ContactVenom_Many";
            return RM_EnvPaneText.Line(parent, key, inside[0].LabelShortCap);
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            // The same product MapComponent_ContactVenom.ApplyScratch deals.
            float amount = Props.damageAmount * RM_EnvironmentalHazardsSettings.hazardDamageMultiplier
                * RM_EnvironmentalHazardsSettings.contactVenomScratchMultiplier;
            if (!RM_EnvironmentalHazardsSettings.contactVenomEnabled || amount <= 0f)
            {
                yield break;
            }
            string scratchKey = Props.bodyHeight == BodyPartHeight.Bottom ? "RM_EnvHaz_Card_ScratchValueLegs" : "RM_EnvHaz_Card_ScratchValue";
            yield return RM_EnvPaneText.Row(parent, "RM_EnvHaz_Card_Scratch".Translate(), scratchKey.Translate(amount.ToString("0.#")),
                "RM_EnvHaz_Card_ScratchReport".Translate(), 0);
            yield return RM_EnvPaneText.Row(parent, "RM_EnvHaz_Card_Stays".Translate(),
                "RM_EnvHaz_Card_StaysValue".Translate(Props.contactIntervalTicks.ToStringTicksToPeriod()),
                "RM_EnvHaz_Card_StaysReport".Translate(), 1);
            if (Props.minGrowth > 0f)
            {
                yield return RM_EnvPaneText.Row(parent, "RM_EnvHaz_Card_Unarmed".Translate(),
                    "RM_EnvHaz_Card_UnarmedValue".Translate(Props.minGrowth.ToStringPercent()), "RM_EnvHaz_Card_UnarmedReport".Translate(), 2);
            }
            List<Pawn> inside = CaughtHere(out MapComponent_ContactVenom tracker);
            for (int i = 0; i < inside.Count; i++)
            {
                int ticks = tracker.TicksToNextScratch(inside[i]);
                if (ticks < 0)
                {
                    continue; // no clock running on this one
                }
                yield return RM_EnvPaneText.Row(parent, "RM_EnvHaz_Card_NextScratch".Translate(),
                    "RM_EnvHaz_Card_NextScratchValue".Translate(inside[i].LabelShortCap, ticks.ToStringTicksToPeriod()),
                    "RM_EnvHaz_Card_NextScratchReport".Translate(), 3 + i);
            }
        }

        private void Register(Map map)
        {
            if (map == null)
            {
                return;
            }

            MapComponent_ContactVenom tracker = map.GetComponent<MapComponent_ContactVenom>();
            if (tracker == null)
            {
                return;
            }

            registeredCell = parent.Position;
            tracker.RegisterCell(registeredCell, this);
        }

        private void Deregister(Map map)
        {
            if (map == null || !registeredCell.IsValid)
            {
                return;
            }

            map.GetComponent<MapComponent_ContactVenom>()?.DeregisterCell(registeredCell, this);
            registeredCell = IntVec3.Invalid;
        }
    }
}
