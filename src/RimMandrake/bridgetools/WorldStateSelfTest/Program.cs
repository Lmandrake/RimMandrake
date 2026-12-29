// Unit group for JawaBenchWorldStateCore (production file). Prints "U <name> ok" or "U <name> FAIL <why>" per case
// and "U-count <n>" last; driven by src/RimMandrake/Utils/selftest_world_state_core.py.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Threading;
using RimBridgeServer.Sdk;
using C = JawaBench.BridgeTools.JawaBenchWorldStateCore;
using S = JawaBench.BridgeTools.WorldTileState;

namespace JawaBench.BridgeTools
{
    internal static class Program
    {
        static int n;
        static void U(string name, bool ok, string why = "") { n++; Console.WriteLine("U " + name + (ok ? " ok" : " FAIL " + why)); }
        static KeyValuePair<int, string> L(int t, string d = "Creek") => new KeyValuePair<int, string>(t, d);

        static S T(int id, params KeyValuePair<int, string>[] rivers) => new S { Tile = id, Biome = "RM_Wastes", Rivers = rivers.ToList() };

        static void Refused(string name, string line, string says)
        {
            string e; var s = C.Parse(line, out e);
            U(name, s == null && e != null && e.Contains(says), "got " + (e ?? "a state"));
        }

        static void BridgeRefusesOneEndedWrite()
        {
            var ctx = new InlineContext();
            string[] Read()
            {
                var answer = JawaBenchTerrainTools.WorldStateGet(ctx, CancellationToken.None, tiles: "0,1").GetAwaiter().GetResult();
                return ((IEnumerable<string>)answer.GetType().GetProperty("lines").GetValue(answer)).ToArray();
            }

            var before = Read();
            var proposed = C.Parse(before[0], out _);
            proposed.Rivers.Add(L(1));
            proposed.Temperature = 30;
            var put = JawaBenchTerrainTools.WorldStatePut(ctx, CancellationToken.None, lines: C.Format(proposed)).GetAwaiter().GetResult();
            bool success = (bool)put.GetType().GetProperty("success").GetValue(put);
            U("links.bridge_refuses_one_ended_write", !success && Read().SequenceEqual(before),
                "the tool must refuse and leave both tiles unchanged");
        }

        static int Main()
        {
            string err;
            var full = new S
            {
                Tile = 11943, Biome = "RM_TheScald", Elevation = -350f, Hilliness = 1, Temperature = 36.4f, Rainfall = 12f, Swampiness = 0.1f,
                Pollution = 0.25f, RiverDist = 255, Feature = 7, LandmarkDef = "Bay", LandmarkName = "Ash|kar; the: 50% Bay", LandmarkCombo = true,
                Rivers = { L(777), L(11947, "HugeRiver") }, Roads = { L(5, "DirtRoad") }, Mutators = { "B_second", "A_first" },
            };
            string line = C.Format(full);
            var back = C.Parse(line, out err);
            U("line.round_trip_whole", back != null && C.Format(back) == line, err + " " + line);
            U("line.name_with_separators_survives", back != null && back.LandmarkName == full.LandmarkName && line.Split('|').Length == C.Fields, line);
            U("line.mutator_order_kept", back != null && string.Join(",", back.Mutators) == "B_second,A_first");
            U("line.combo_kept", back != null && back.LandmarkCombo);
            U("line.crlf_is_read", C.Parse(line + "\r", out err) != null, err);
            var bare = C.Parse(C.Format(T(3)), out err);
            U("line.bare_tile", bare != null && bare.Rivers.Count == 0 && bare.Mutators.Count == 0 && bare.LandmarkDef == "" && bare.Feature == -1, err);
            CultureInfo.CurrentCulture = new CultureInfo("de-DE");
            U("line.no_locale_comma", C.Format(full) == line);
            CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;

            string ok = "3|RM_Wastes|100|1|20|0|0|0|0|||||-1";
            U("line.known_good", C.Parse(ok, out err) != null, err);
            Refused("refuse.short_line", "3|RM_Wastes|100", "fields");
            Refused("refuse.no_biome", "3||100|1|20|0|0|0|0|||||-1", "no biome");
            Refused("refuse.nan", "3|RM_Wastes|NaN|1|20|0|0|0|0|||||-1", "finite");
            Refused("refuse.hilliness_6", "3|RM_Wastes|100|6|20|0|0|0|0|||||-1", "hilliness");
            Refused("refuse.river_distance_over_a_byte", "3|RM_Wastes|100|1|20|0|0|0|256|||||-1", "one byte");
            Refused("refuse.link_without_def", "3|RM_Wastes|100|1|20|0|0|0|0|4:||||-1", "bad link");
            Refused("refuse.two_links_to_one_tile", "3|RM_Wastes|100|1|20|0|0|0|0|4:Creek;4:River||||-1", "two links");
            Refused("refuse.repeated_mutator", "3|RM_Wastes|100|1|20|0|0|0|0|||A;A||-1", "repeated");
            Refused("refuse.landmark_without_combo", "3|RM_Wastes|100|1|20|0|0|0|0||||Bay:x|-1", "landmark");

            // a line of tiles 1-2-3-4, each touching the next; live world has a creek 2-3
            var world = new Dictionary<int, S> { { 1, T(1) }, { 2, T(2, L(3)) }, { 3, T(3, L(2)) }, { 4, T(4) } };
            Func<int, S> live = i => world.ContainsKey(i) ? world[i] : null;
            Func<int, IEnumerable<int>> neighbors = a => world.Keys.Where(b => Math.Abs(a - b) == 1);
            Func<S[], List<string>> F = set => C.LinkFaults(set, live, neighbors);
            U("links.both_ends_listed", F(new[] { T(1, L(2)), T(2, L(1), L(3)) }).Count == 0, string.Join(" / ", F(new[] { T(1, L(2)), T(2, L(1), L(3)) })));
            U("links.unchanged_neighbour_may_stay_out", F(new[] { T(2, L(3)) }).Count == 0);
            U("links.one_ended_new", F(new[] { T(1, L(2)) }).Count == 1);
            U("links.one_ended_removal", F(new[] { T(2) }).Count == 1);
            U("links.removal_at_both_ends", F(new[] { T(2), T(3) }).Count == 0);
            U("links.other_size_at_other_end", F(new[] { T(2, L(3, "River")) }).Count == 1);
            U("links.not_adjacent", F(new[] { T(1, L(4)), T(4, L(1)) }).Count == 2);
            U("links.tile_listed_twice", F(new[] { T(4), T(4) }).Any(x => x.Contains("twice")));
            U("links.tile_off_planet", F(new[] { T(9) }).Any(x => x.Contains("not on the planet")));
            var ra = T(1); ra.Roads.Add(L(2, "DirtRoad"));
            U("links.road_one_ended", F(new[] { ra }).Count == 1);

            world[2] = T(2, L(3));
            world[3] = T(3);
            U("links.incoming_only_from_untouched_tile", F(new[] { T(3) }).Count == 1);

            BridgeRefusesOneEndedWrite();
            Console.WriteLine("U-count " + n);
            return 0;
        }
    }
}
