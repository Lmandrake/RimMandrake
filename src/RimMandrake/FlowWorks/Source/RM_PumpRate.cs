// Verse-free (the SelfTest compiles this file): bigger_pump_serves_more (FlowWorks 0.2.0).
// "A larger pump keeps more outlets running at once and lifts from a deeper pool than a small pump ... A sprinkler that is
// due to spray is served before other ends take the rest." Owner ruling OWNER:1796105717630665211 ("Agreed, no hydraulics
// pressure"): a pump has a RATE (dL a cycle) shared among the ends it feeds, and a LIFT (how far below the brim its intake
// still draws). No pressure simulation. The decisions live here; Building_LiquidPump and RM_Sprinkle call them, and
// SelfTest/PumpLiftChecks.cs runs them against the shipped pump methods (Mod Setting pumpRateEnabled; off = 0.1.0).
using System;
using System.Collections.Generic;

namespace RimMandrake.FlowWorks
{
    public static class RM_PumpRate
    {
        /// <summary>The small pump's lift in metres: the BASIC pump class of the pumps study
        /// (model/pipes_at_pits/pumps.py:115, lift 8 m, "a choice: tuning, not a bar"). The stations lift from the deepest dig
        /// (RM_DigDepthMath.MaxDigCeiling notches of 0.5 m = 20 m), set in their defs.</summary>
        public const float SmallPumpLiftMetres = 8f;

        /// <summary>A pump's rate in dL a cycle: its levelsPerCycle notch-volumes (RM_PumpMath.TankUnitsPerLevel each).</summary>
        public static int RateDl(int levelsPerCycle) => Math.Max(1, levelsPerCycle) * RM_PumpMath.TankUnitsPerLevel;

        /// <summary>True when a pool whose surface stands <paramref name="surfaceMetres"/> from the brim (0 = brim, negative =
        /// below, NaN = dry) is within <paramref name="liftMetres"/> of the pump.</summary>
        public static bool CanLift(float liftMetres, double surfaceMetres) =>
            !double.IsNaN(surfaceMetres) && -surfaceMetres <= liftMetres + 1e-6;

        /// <summary>The tick inside the cycle window starting at <paramref name="windowStart"/> (a multiple of
        /// RM_PumpMath.CycleTicks) on which RM_MapComponent_Sprinklers ticks a head: (tick + thingId) % 250 == 0.</summary>
        public static int HeadTickIn(int windowStart, int thingId)
        {
            int c = RM_PumpMath.CycleTicks;
            int off = (c - ((thingId % c) + c) % c) % c;
            return windowStart + off;
        }

        /// <summary>True when a head (its thingIDNumber, its nextPulseTick; -1 before the first pulse) will pulse at or after
        /// <paramref name="now"/> inside the current cycle window: its RareTick there finds nextPulseTick reached.</summary>
        public static bool DueIn(int now, int thingId, int nextPulseTick)
        {
            int c = RM_PumpMath.CycleTicks;
            int t = HeadTickIn(now / c * c, thingId);
            return t >= now && (nextPulseTick < 0 || t >= nextPulseTick);
        }

        /// <summary>What a pump holds this cycle for one due head: its whole pulse, or nothing when every pump the head may draw
        /// on together (<paramref name="ratesOfItsPumps"/> dL a cycle) could never pay it (holding it would starve the ends
        /// and spray nothing).</summary>
        public static int Reservable(int need, long ratesOfItsPumps) => need > 0 && need <= ratesOfItsPumps ? need : 0;

        /// <summary>What one working pump offers a fountain in a cycle with the rate switch off (0.1.0): 1000 dL.</summary>
        public const int FountainDrawPerPumpDl = 1000;

        /// <summary>bigger_pump_serves_more, a fountain as an outlet: what the fountain may draw this cycle, one offer for each
        /// working pump on its network. Rate on: a pump offers at most <see cref="FountainDrawPerPumpDl"/>, less what its ends have
        /// spent and its due heads hold (so one small pump feeds only as many fountains as its rate holds). Rate off: 1000 dL for each pump.</summary>
        public static long FountainOfferDl(IList<RM_PumpLedger> workingPumps, bool rateOn)
        {
            if (workingPumps == null) return 0;
            long offer = 0;
            foreach (RM_PumpLedger l in workingPumps)
                offer += rateOn ? Math.Min(FountainDrawPerPumpDl, l.FlowRoom) : FountainDrawPerPumpDl;
            return offer;
        }

        /// <summary>Charge what a fountain drew to the pumps' rate, in the order of its offer, each pump up to what it offered
        /// (the pumps are charged what the fountain actually drew, not the offer). Rate off: nothing is charged.</summary>
        public static void ChargeFountainDl(IList<RM_PumpLedger> workingPumps, bool rateOn, long drawnDl)
        {
            if (!rateOn || workingPumps == null) return;
            long left = Math.Max(0L, drawnDl);
            foreach (RM_PumpLedger l in workingPumps)
            {
                if (left <= 0) break;
                int take = (int)Math.Min(left, Math.Min(FountainDrawPerPumpDl, l.FlowRoom));
                l.TakeFlow(take);
                left -= take;
            }
        }

        /// <summary>True when the home pump's remaining rate and the other pumps' unreserved room cover a whole pulse.</summary>
        public static bool CanPay(IList<RM_PumpLedger> ledgers, int need)
        {
            if (ledgers == null || ledgers.Count == 0) return false;
            long room = ledgers[0].PulseRoom;
            for (int i = 1; i < ledgers.Count; i++) room += ledgers[i].FlowRoom;
            return room >= need;
        }

        /// <summary>Charge a whole pulse of <paramref name="need"/> dL to the pumps, the first (the head's home, which reserved
        /// it) first; nothing is charged when they cannot pay it whole. The home's reservation is released by what it paid for.</summary>
        public static bool PayPulse(IList<RM_PumpLedger> ledgers, int need)
        {
            if (!CanPay(ledgers, need)) return false;
            ledgers[0].Reserved -= Math.Min(ledgers[0].Reserved, Math.Max(0, need));
            int left = Math.Max(0, need);
            for (int i = 0; i < ledgers.Count; i++)
            {
                RM_PumpLedger l = ledgers[i];
                int take = Math.Min(i == 0 ? l.PulseRoom : l.FlowRoom, left);
                l.Spent += take;
                left -= take;
                if (left == 0) break;
            }
            return true;
        }
    }

    /// <summary>One pump's rate this cycle: what the ends and heads have spent and what is held for heads due later in it.</summary>
    public sealed class RM_PumpLedger
    {
        public int Cycle = int.MinValue, Rate, Spent, Reserved;

        /// <summary>Open the ledger for <paramref name="cycle"/>; a new cycle starts with the whole rate unspent.</summary>
        public void Open(int cycle, int rate)
        {
            if (cycle != Cycle)
            {
                Cycle = cycle;
                Spent = 0;
                Reserved = 0;
            }
            Rate = rate;
        }

        /// <summary>Hold <paramref name="dl"/> of this cycle's rate for due heads (replaces the earlier hold).</summary>
        public void Reserve(int dl) => Reserved = Math.Max(0, dl);

        /// <summary>What the ends may still take this cycle (the rate less what is spent and held for heads).</summary>
        public int FlowRoom => Math.Max(0, Rate - Spent - Reserved);

        /// <summary>What a head's pulse may still take this cycle (its hold is its own).</summary>
        public int PulseRoom => Math.Max(0, Rate - Spent);

        public void TakeFlow(int dl) => Spent += Math.Max(0, dl);
    }
}
