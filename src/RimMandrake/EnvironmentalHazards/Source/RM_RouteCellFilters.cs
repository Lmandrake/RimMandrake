using System;
using System.Collections.Generic;
using Verse;

namespace RimMandrake.EnvironmentalHazards
{
    // Content registers a physical per-map predicate and the pawn class it
    // applies to. A stable set of keys caches grids, never individual requests.
    public static class RM_RouteCellFilters
    {
        private sealed class Rule
        {
            public Func<Pawn, bool> Applies;
            public Func<Pawn, Map, IntVec3, bool> Forbidden;
            public Func<Pawn, string> Group;
        }
        private static readonly SortedDictionary<string, Rule> rules = new SortedDictionary<string, Rule>();
        public static void Register(string key, Func<Pawn, bool> applies, Func<Map, IntVec3, bool> forbidden)
        {
            if (string.IsNullOrEmpty(key) || applies == null || forbidden == null)
                throw new ArgumentException("A route filter needs a stable key and both predicates.");
            rules[key] = new Rule { Applies = applies, Forbidden = (p,m,c) => forbidden(m,c), Group = p => "" };
            Snapshot();
        }
        // group names a finite equivalent pawn class (for example marked /
        // unmarked), never a pawn ID. Its cells must agree within that class.
        public static void RegisterPawn(string key, Func<Pawn, bool> applies,
            Func<Pawn, Map, IntVec3, bool> forbidden, Func<Pawn, string> group)
        {
            if (string.IsNullOrEmpty(key) || applies == null || forbidden == null || group == null)
                throw new ArgumentException("A pawn route filter needs a key, predicates and finite cache class.");
            rules[key] = new Rule { Applies=applies, Forbidden=forbidden, Group=group };
            Snapshot();
        }
        // The rules in key order, as arrays: the readers below run per cell of a path grid, and enumerating the
        // SortedDictionary cost 72 bytes per call (785,562,895 calls and a 90 s collector stall in one tick on
        // LeaningScrub's 24-map range save, 2026-12-13). Rebuilt only when a rule registers.
        private static Rule[] ordered = new Rule[0];
        private static string[] orderedKeys = new string[0];
        private static void Snapshot()
        {
            ordered = new Rule[rules.Count]; orderedKeys = new string[rules.Count];
            int i = 0;
            foreach (var r in rules) { orderedKeys[i] = r.Key; ordered[i] = r.Value; i++; }
        }
        public static string Key(Pawn p)
        {
            Rule[] rs = ordered; string[] ks = orderedKeys;
            List<string> keys = null;
            for (int i = 0; i < rs.Length; i++)
                if (rs[i].Applies(p)) (keys ??= new List<string>()).Add(ks[i] + "[" + rs[i].Group(p) + "]");
            return keys == null ? "" : string.Join(";", keys);
        }
        public static bool Forbidden(Pawn p, IntVec3 cell)
        {
            Rule[] rs = ordered;
            for (int i = 0; i < rs.Length; i++) if (rs[i].Applies(p) && rs[i].Forbidden(p, p.Map, cell)) return true;
            return false;
        }
        // One grid build: each rule's Applies is asked once for the pawn, then only the applying rules read each cell.
        public static void MarkForbidden(Pawn p, Map map, IEnumerable<IntVec3> cells, Action<IntVec3> mark)
        {
            Rule[] rs = ordered;
            var applying = new List<Rule>(rs.Length);
            for (int i = 0; i < rs.Length; i++) if (rs[i].Applies(p)) applying.Add(rs[i]);
            if (applying.Count == 0) return;
            foreach (IntVec3 c in cells)
                for (int i = 0; i < applying.Count; i++)
                    if (applying[i].Forbidden(p, map, c)) { mark(c); break; }
        }
    }
}
