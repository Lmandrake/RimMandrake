// Verse-free decision of where Wrecked Machines places things on a new map (plan.md, order step 5; rule R_placement), and of what
// the base game's generators may hand out (plan.md, order step 6; bar only_by_repair). RM_WreckPlacer (map generation), the proof
// type's Placement() and Patch_NoAncientHandouts call these; SelfTest/PlacementFuzz.cs compiles this file alone. Keep it free of
// Verse/RimWorld/UnityEngine/HarmonyLib (a `using Verse;` here breaks the self-test build, which is the guard rail).
//
// The rule (tree.json R_placement): where wrecks lie is data, a weighted list for ruin rooms and a rare single wreck for an ordinary
// new map. A map that holds ancient ruin rooms gets wrecks in those rooms, and maybe one Ancient Component; it never gets the
// ordinary wreck. A map with no ruin room gets, now and then, one wreck and never a component. Every machine placed is Wrecked. A
// line that is off, or that weighs nothing, is never placed. Nothing here reads a biome.
using System;
using System.Collections.Generic;

namespace RimMandrake.WreckedMachines
{
    public static class RM_WreckedMachinesPlacement
    {
        /// <summary>The top of wrecks on one ruin map, whatever the def or a patch says. Source: the bar wreck_is_found rejects
        /// "every ruin room holds wrecks, so a colony collects a full factory in its first season", and sc_ruin_holds_wrecks calls a
        /// map with more than 12 of this mod's things flooded; 6 wrecks and 1 component stay well under that.</summary>
        public const int WrecksPerRuinMapCap = 6;

        /// <summary>The placement list's row word for the Ancient Component.</summary>
        public const string ComponentRow = "RM_WM_AncientComponent";

        public struct Candidate
        {
            /// <summary>The line's key (or, in the proof's list, the def name of its Wrecked level).</summary>
            public string line;
            /// <summary>The line's Mod Settings switch.</summary>
            public bool on;
            /// <summary>Its weight in the list; 0 or less is never placed.</summary>
            public float weight;
        }

        public struct Rules
        {
            public int wrecksPerRuinMapMin, wrecksPerRuinMapMax;
            public float componentChancePerRuinMap;
            /// <summary>The chance that a new map with no ruin room holds one wreck (a Mod Setting).</summary>
            public float ordinaryMapChance;

            /// <summary>The shipped values (the def RM_WM_Placement and the setting ordinaryMapWreckChance carry the same).</summary>
            public static Rules Shipped => new Rules
            {
                wrecksPerRuinMapMin = 1, wrecksPerRuinMapMax = 3, componentChancePerRuinMap = 0.5f, ordinaryMapChance = 0.2f,
            };
        }

        public struct Plan
        {
            /// <summary>One entry for each wreck to place in a ruin room: the line's key (a line may repeat).</summary>
            public List<string> ruinWrecks;
            /// <summary>Ancient Components to place in ruin rooms: 0 or 1.</summary>
            public int components;
            /// <summary>The line of the one wreck on a map with no ruin room, or null.</summary>
            public string ordinaryWreck;
        }

        private static float Chance(float c)
        {
            return float.IsNaN(c) ? 0f : c < 0f ? 0f : c > 1f ? 1f : c;
        }

        /// <summary>The rules as used: counts inside 0..WrecksPerRuinMapCap and ordered, chances inside 0..1, whatever a patch or a
        /// hand-edited config says.</summary>
        public static Rules Normalize(Rules r)
        {
            int min = Math.Max(0, Math.Min(r.wrecksPerRuinMapMin, WrecksPerRuinMapCap));
            int max = Math.Max(min, Math.Min(r.wrecksPerRuinMapMax, WrecksPerRuinMapCap));
            return new Rules
            {
                wrecksPerRuinMapMin = min, wrecksPerRuinMapMax = max,
                componentChancePerRuinMap = Chance(r.componentChancePerRuinMap), ordinaryMapChance = Chance(r.ordinaryMapChance),
            };
        }

        private static bool Eligible(Candidate c)
        {
            return c.on && c.weight > 0f && !float.IsNaN(c.weight) && !string.IsNullOrEmpty(c.line);
        }

        /// <summary>The index of the candidate that the draw u (0 &lt;= u &lt; 1) picks by weight among the eligible ones, or -1 when
        /// none is eligible.</summary>
        public static int Pick(IList<Candidate> table, double u)
        {
            double total = 0;
            for (int i = 0; i < table.Count; i++) if (Eligible(table[i])) total += table[i].weight;
            if (total <= 0) return -1;
            double at = (u < 0 ? 0 : u >= 1 ? 0.999999999 : u) * total;
            int last = -1;
            for (int i = 0; i < table.Count; i++)
            {
                if (!Eligible(table[i])) continue;
                last = i;
                at -= table[i].weight;
                if (at < 0) return i;
            }
            return last;
        }

        /// <summary>The plan of one new map. ruinRooms: how many ancient ruin rooms the map holds (0: an ordinary map). rand: draws in
        /// 0..1, the game's seeded Rand in play.</summary>
        public static Plan PlanFor(int ruinRooms, bool placeInRuins, bool placeOnOrdinaryMaps, IList<Candidate> table, Rules rules, Func<double> rand)
        {
            Rules r = Normalize(rules);
            var plan = new Plan { ruinWrecks = new List<string>(), components = 0, ordinaryWreck = null };
            if (Pick(table, 0) < 0) return plan;
            if (ruinRooms > 0)
            {
                if (!placeInRuins) return plan;
                int n = r.wrecksPerRuinMapMin + (int)Math.Floor(rand() * (r.wrecksPerRuinMapMax - r.wrecksPerRuinMapMin + 1));
                n = Math.Min(Math.Min(n, r.wrecksPerRuinMapMax), ruinRooms);
                for (int i = 0; i < n; i++) plan.ruinWrecks.Add(table[Pick(table, rand())].line);
                if (rand() < r.componentChancePerRuinMap) plan.components = 1;
                return plan;
            }
            if (placeOnOrdinaryMaps && rand() < r.ordinaryMapChance) plan.ordinaryWreck = table[Pick(table, rand())].line;
            return plan;
        }

        /// <summary>What map generation may place now, read from the switches: (row, "ruin"|"ordinary") for each eligible line, and
        /// the Ancient Component in ruins, where the effective counts and chances permit placement.</summary>
        public static List<KeyValuePair<string, string>> PlacementList(IList<Candidate> table, bool placeInRuins, bool placeOnOrdinaryMaps, Rules rules)
        {
            Rules r = Normalize(rules);
            bool ruinWrecks = placeInRuins && r.wrecksPerRuinMapMax > 0;
            bool ordinaryWreck = placeOnOrdinaryMaps && r.ordinaryMapChance > 0;
            var rows = new List<KeyValuePair<string, string>>();
            bool any = false;
            foreach (Candidate c in table)
            {
                if (!Eligible(c)) continue;
                any = true;
                if (ruinWrecks) rows.Add(new KeyValuePair<string, string>(c.line, "ruin"));
                if (ordinaryWreck) rows.Add(new KeyValuePair<string, string>(c.line, "ordinary"));
            }
            if (placeInRuins && any && r.componentChancePerRuinMap > 0) rows.Add(new KeyValuePair<string, string>(ComponentRow, "ruin"));
            return rows;
        }

        /// <summary>Is this generated thing one that the base game's reward, loot and trader generators may not hand out? The Ancient
        /// Component always (only a ruin gives one); a Kludged or Refurbished level always (only a repair makes one); an Original
        /// while its line is on (a line off gives the ordinary machine back). level: RM_WreckedMachinesKernel's level ints.</summary>
        public static bool StripsHandout(bool isComponent, bool ofALine, int level, bool lineOn)
        {
            if (isComponent) return true;
            if (!ofALine) return false;
            if (level == RM_WreckedMachinesKernel.Kludged || level == RM_WreckedMachinesKernel.Refurbished) return true;
            return level == RM_WreckedMachinesKernel.Original && lineOn;
        }
    }
}
