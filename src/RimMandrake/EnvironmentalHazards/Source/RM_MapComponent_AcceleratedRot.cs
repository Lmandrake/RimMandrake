using System;
using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    // ROT_DECAY_HARVEST_1 ("the gut digests"). Opt-in per biome via
    // RM_AcceleratedRotExtension (see that file's own header) on the
    // BiomeDef; inert everywhere else, same "harmless no-op absent the
    // extension" idiom every other biome-scoped mechanism in this assembly
    // uses.
    //
    // CompRottable's real shape (verified via ilspycmd against the live
    // Assembly-CSharp.dll, 2026-09-18 — RimSage does not connect from this
    // laptop/WSL session): `RotProgress` IS a public get/set float property
    // (RimWorld/CompRottable.cs). Vanilla's own CompRottable.TickInterval
    // adds `GenTemperature.RotRateAtTemperature(ambientTemp) * delta` to it
    // on ITS OWN schedule (every tick if tickerType Normal, every 250 ticks
    // if Rare) and separately owns the stage-transition consequences
    // (destroy-on-rotten, rot-stink gas, rot damage). This component does
    // NOT reimplement any of that: it only adds the EXTRA progress a
    // multiplier implies, using the same rate formula, and leaves vanilla's
    // own tick to notice the new Stage and act on it (worst case one
    // TickInterval's-worth of lag, negligible against ×12/×20).
    public class RM_MapComponent_AcceleratedRot : MapComponent
    {
        private const int TickInterval = 250;

        // Rough odds a given outdoor filth thing thins by one point on any
        // one sweep. INVENTED (the spec asks for "slow" thinning, no number
        // given) — at this chance and TickInterval, an average filth (usually
        // dropped at thickness 1) is gone within a few in-game hours of
        // standing in the open, "vanishes here, not survives" without being
        // instant.
        private const float FilthThinChancePerSweep = 0.15f;

        // BENCH's own note on this item: "card 2 may adjust the exposure
        // predicate — build the predicate as one swappable method." This is
        // that method: everything below (the tick loop, the filth sweep)
        // calls ONLY this delegate to ask "is this thing exposed to
        // acceleration", never re-derives the walled+roofed test itself. A
        // future card swaps the predicate here and nothing else changes.
        // Default: vanilla's own "does this cell's room use outdoor
        // temperature" test (Verse.GridsUtility.UsesOutdoorTemperature),
        // which already IS "not enclosed in a walled+roofed room" — the same
        // signal that decides whether a room can hold a stable temperature
        // at all.
        public static Func<Thing, bool> IsExposedToAcceleration = DefaultIsExposed;

        // The things of the period in hand: a copy of map.listerThings.AllThings taken at the first tick of the period
        // that this component sees, swept a stride of it a tick (RM_RotSweepKernel). Before
        // RIMMANDRAKE_ISOLATE_GAME_FREEZES_SMALLEST_LIST_BEYOND_ONE_MOD the whole map was swept in the one tick where
        // TicksGame % TickInterval == 0: 185-475 ms on an RM_TheRot quicktest of 41,460 things (live, 2026-12-03). Each
        // thing is still handled once a period, with the same TickInterval's worth of extra rot. Not saved: after a load,
        // or when the switch comes on, the copy is taken at once and the slices of the phases already gone are skipped
        // for that one period (at most one TickInterval of lag, as above).
        private readonly List<Thing> sweep = new List<Thing>();
        private int sweepPeriod = -1;

        // Things the sweep has handled since the game started, over every map: read by live_rot_sweep_freeze.py through
        // the bridge, so a timing of this component counts only when the sweep really ran (the biome's kit gate or the
        // setting can leave the component ticking with nothing to do). Process-wide, never saved.
        public static long ThingsSwept;

        public RM_MapComponent_AcceleratedRot(Map map)
            : base(map)
        {
        }

        public override void MapComponentTick()
        {
            base.MapComponentTick();

            if (!RM_EnvironmentalHazardsSettings.acceleratedRotEnabled
                || RM_KitFronts.Extension<RM_AcceleratedRotExtension>(map.Biome) == null
                || !RM_KitFronts.Enabled("acceleratedRot", map.Biome))
            {
                if (sweep.Count > 0)
                {
                    sweep.Clear();      // let go of the things while the sweep is off
                }
                sweepPeriod = -1;
                return;
            }

            int tick = Find.TickManager.TicksGame;
            int period = tick / TickInterval;
            if (period != sweepPeriod)
            {
                sweep.Clear();
                sweep.AddRange(map.listerThings.AllThings);
                sweepPeriod = period;
            }

            int count = sweep.Count;
            for (int i = RM_RotSweepKernel.First(count, tick - period * TickInterval, TickInterval); i < count; i += TickInterval)
            {
                ThingsSwept++;
                Thing t = sweep[i];
                if (t == null || t.Destroyed || !t.Spawned || t.Map != map)
                {
                    continue;   // gone, carried or moved off this map since the copy was taken
                }

                if (t is Filth filth)
                {
                    ThinIfOutdoors(filth);
                }
                else
                {
                    AccelerateRot(t);
                }
            }
        }

        private void AccelerateRot(Thing t)
        {
            if (!(t is ThingWithComps twc))
            {
                return;
            }

            CompRottable rot = twc.TryGetComp<CompRottable>();
            if (rot == null || !rot.Active)
            {
                return;
            }

            if (!IsExposedToAcceleration(t))
            {
                return;
            }

            float multiplier = (t is Corpse)
                ? RM_EnvironmentalHazardsSettings.acceleratedRotCorpseMultiplier
                : RM_EnvironmentalHazardsSettings.acceleratedRotItemMultiplier;
            float extra = (multiplier - 1f) * RM_KitFronts.Factor("acceleratedRot", map.Biome); // vanilla's own tick already supplies the base ×1
            if (extra <= 0f)
            {
                return;
            }

            float rate = GenTemperature.RotRateAtTemperature(t.AmbientTemperature);
            if (rate <= 0f)
            {
                return; // frozen — nothing to accelerate
            }

            rot.RotProgress += rate * extra * TickInterval;
        }

        private void ThinIfOutdoors(Filth filth)
        {
            if (!IsExposedToAcceleration(filth))
            {
                return;
            }

            if (Rand.Chance(FilthThinChancePerSweep))
            {
                filth.ThinFilth(); // destroys itself once thickness hits 0 — vanilla's own method
            }
        }

        private static bool DefaultIsExposed(Thing t)
        {
            if (t.Map == null)
            {
                return false;
            }

            return t.Position.UsesOutdoorTemperature(t.Map);
        }
    }
}
