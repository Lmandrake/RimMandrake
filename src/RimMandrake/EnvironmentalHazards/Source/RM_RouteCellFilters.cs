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
        }
        // group names a finite equivalent pawn class (for example marked /
        // unmarked), never a pawn ID. Its cells must agree within that class.
        public static void RegisterPawn(string key, Func<Pawn, bool> applies,
            Func<Pawn, Map, IntVec3, bool> forbidden, Func<Pawn, string> group)
        {
            if (string.IsNullOrEmpty(key) || applies == null || forbidden == null || group == null)
                throw new ArgumentException("A pawn route filter needs a key, predicates and finite cache class.");
            rules[key] = new Rule { Applies=applies, Forbidden=forbidden, Group=group };
        }
        public static string Key(Pawn p)
        {
            var keys = new List<string>();
            foreach (var r in rules) if (r.Value.Applies(p)) keys.Add(r.Key + "[" + r.Value.Group(p) + "]");
            return string.Join(";", keys);
        }
        public static bool Forbidden(Pawn p, IntVec3 cell)
        {
            foreach (var r in rules.Values) if (r.Applies(p) && r.Forbidden(p, p.Map, cell)) return true;
            return false;
        }
    }
}
