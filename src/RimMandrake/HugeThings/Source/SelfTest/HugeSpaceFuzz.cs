// Fuzz of the reserved room (Kernel/RM_HugeSpaceKernel.cs) against a brute-force model that walks every plant for every question.
// Families: room (index = model after random adds and removes), sower (a random sower that asks first leaves no crown in a crown, no
// plant in a trunk, only low growth under a crown), rule (the numbers of the rule itself), roomcost (a crowded map asks quickly).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;

namespace RimMandrake.HugeThings.SelfTest
{
    internal static class HugeSpaceFuzz
    {
        public static readonly string[] Families = { "room", "sower", "rule", "roomcost" };
        public static long Cases;

        private static HugeRoom Random(Random r, int id, int w, int h)
        {
            float side = 3f + (float)r.NextDouble() * 13f;
            float spacing = r.Next(3) == 0 ? 0.3f : 1f;
            var room = new HugeRoom { Id = id, X = r.Next(w), Z = r.Next(h), Side = side, Crown = side / 2f,
                                      LowMax = r.Next(4) == 0 ? 5f : HugeSpaceRule.DefaultLowMax(side) };   // 5: a jungle tree over bushes of 3 to 5 cells
            room.Radius = HugeSpaceRule.Radius(side, spacing, 1f);
            room.Rank = HugeSpaceRule.Rank(room.Radius, r.Next(12) == 0, (float)r.NextDouble());
            int n = r.Next(5);
            for (int i = 0; i < n; i++)
            {
                int dx = r.Next(-2, 3), dz = r.Next(0, 3);
                if (dx != 0 || dz != 0) room.Trunk.Add(RM_HugeFootprintKernel.Key(room.X + dx, room.Z + dz));
            }
            room.Trunk = room.Trunk.Distinct().ToList();
            return room;
        }

        private static RoomVerdict ModelSmall(IEnumerable<HugeRoom> all, int x, int z, float side)
        {
            if (all.Any(o => HugeSpaceRule.InTrunk(x, z, o))) return RoomVerdict.Trunk;
            return all.Any(o => HugeSpaceRule.Under(x, z, o) && side > o.LowMax) ? RoomVerdict.UnderCrown : RoomVerdict.Free;
        }

        private static bool ModelHugeFree(IEnumerable<HugeRoom> all, int x, int z, float radius, float side, float lowMax, float minRank)
            => !all.Any(o => !(o.X == x && o.Z == z) && o.Rank >= minRank
                             && (HugeSpaceRule.Meet(x, z, radius, o.X, o.Z, o.Radius) && !(side <= o.LowMax || o.Side <= lowMax) || HugeSpaceRule.InTrunk(x, z, o)));

        private static string Room(Random r)
        {
            int w = 20 + r.Next(60), h = 20 + r.Next(60);
            var index = new HugeSpaceIndex(w, h);
            var model = new Dictionary<int, HugeRoom>();
            int lastX = r.Next(w), lastZ = r.Next(h);
            for (int step = 0; step < 40; step++)
            {
                if (model.Count > 0 && r.Next(3) == 0)
                {
                    int id = model.Keys.ElementAt(r.Next(model.Count));
                    model.Remove(id);
                    if (!index.Remove(id)) return "Remove said no for a plant that stands";
                }
                else
                {
                    HugeRoom a = Random(r, step + 1, w, h);
                    model[a.Id] = a;
                    index.Add(a);
                }
                for (int q = 0; q < 12; q++)
                {
                    // the first question of a step is about the cell asked last: what came or went in between must count
                    int x = q == 0 ? lastX : r.Next(w), z = q == 0 ? lastZ : r.Next(h);
                    lastX = x;
                    lastZ = z;
                    float side = (float)r.NextDouble() * 4f;
                    RoomVerdict want = ModelSmall(model.Values, x, z, side), got = index.AskSmall(x, z, side);
                    if (want != got) return "step " + step + " small at " + x + "," + z + ": " + got + ", the model says " + want;
                    float radius = 1f + (float)r.NextDouble() * 8f, rank = r.Next(2) == 0 ? float.MinValue : r.Next(4) == 0 ? HugeSpaceRule.Placed : (float)r.NextDouble() * 60f;
                    float hugeSide = 3f + (float)r.NextDouble() * 13f, lowMax = r.Next(3) == 0 ? 5f : 2f;
                    bool free = index.AskHuge(x, z, radius, hugeSide, lowMax, rank, out HugeRoom by) == RoomVerdict.Free;
                    if (free != ModelHugeFree(model.Values, x, z, radius, hugeSide, lowMax, rank)) return "step " + step + " huge at " + x + "," + z + ": free=" + free + ", the model says otherwise";
                    if (free != (by == null)) return "a refusal without the plant that is in the way";
                }
                if (model.Count > 0)
                {
                    HugeRoom one = model.Values.ElementAt(r.Next(model.Count));
                    var want = model.Values.Where(o => o.Id != one.Id && HugeSpaceRule.Clash(one, o)).Select(o => o.Id).OrderBy(i => i).ToList();
                    if (!want.SequenceEqual(index.Meeting(one).Select(o => o.Id).OrderBy(i => i))) return "Meeting differs from the model";
                }
                int pairs = 0;
                foreach (HugeRoom a in model.Values) foreach (HugeRoom b in model.Values)
                        if (a.Id < b.Id && HugeSpaceRule.Meet(a.X, a.Z, a.Radius, b.X, b.Z, b.Radius)) pairs++;
                if (pairs != index.CountMeeting(o => o.Radius)) return "CountMeeting differs from the model";
            }
            return null;
        }

        private static string Sower(Random r)
        {
            var seam = new HugeSpaceIndex(20, 20);
            var established = new HugeRoom { Id = 1, X = 8, Z = 9, Radius = 0.5f, Side = 3f, LowMax = 1.5f };
            seam.Add(established);
            var candidate = new HugeRoom { Id = 2, X = 8, Z = 7, Radius = 0.5f, Side = 3f, LowMax = 1.5f,
                                           Trunk = new List<long> { RM_HugeFootprintKernel.Key(8, 9) } };
            if (seam.AskHuge(candidate.X, candidate.Z, candidate.Radius, candidate.Side, candidate.LowMax, float.MinValue, out HugeRoom by, HugeSpaceRule.TrunkReach(candidate), () => candidate.Trunk) != RoomVerdict.Trunk
                || by != established) return "a candidate's trunk covers an established giant's root";

            int w = 50, h = 50;
            var index = new HugeSpaceIndex(w, h);
            var giants = new List<HugeRoom>();
            var small = new List<(int x, int z, float side)>();
            int refused = 0;
            for (int i = 0; i < 1500; i++)
            {
                if (r.Next(4) == 0)
                {
                    HugeRoom a = Random(r, i + 1, w, h);
                    if (index.AskHuge(a.X, a.Z, a.Radius, a.Side, a.LowMax, float.MinValue, out _) != RoomVerdict.Free) { refused++; continue; }
                    // what the game half does on arrival: clear what may not stay in the new room, and refuse a trunk over a neighbour's root
                    if (index.Meeting(a).Count > 0) { refused++; continue; }
                    small.RemoveAll(s => HugeSpaceRule.InTrunk(s.x, s.z, a) || (HugeSpaceRule.Under(s.x, s.z, a) && s.side > a.LowMax));
                    index.Add(a);
                    giants.Add(a);
                }
                else
                {
                    int x = r.Next(w), z = r.Next(h);
                    float side = 0.8f + (float)r.NextDouble() * 2f;
                    if (index.AskSmall(x, z, side) == RoomVerdict.Free) small.Add((x, z, side)); else refused++;
                }
            }
            if (giants.Count < 5 || refused < 100) return "a sower that met nothing: " + giants.Count + " giants, " + refused + " refusals";
            for (int i = 0; i < giants.Count; i++) for (int j = i + 1; j < giants.Count; j++)
                    if (HugeSpaceRule.Clash(giants[i], giants[j])) return "two huge plants stand in one room";
            foreach (var s in small) foreach (HugeRoom g in giants)
                {
                    if (HugeSpaceRule.InTrunk(s.x, s.z, g)) return "a plant stands in a trunk";
                    if (HugeSpaceRule.Under(s.x, s.z, g) && s.side > g.LowMax) return "a plant of " + s.side + " cells stands under a crown that lets " + g.LowMax;
                }
            return null;
        }

        private static string Rule(Random r)
        {
            // the Cauldron's agaritox, 9 cells wide: two of them stand 9 cells apart, grass and flowers may stand under, a bush of 2.5 not
            float rad = HugeSpaceRule.Radius(9f, 1f, 1f);
            if (HugeSpaceRule.Meet(0, 0, rad, 9, 0, rad)) return "crowns that only touch must not count as meeting";
            if (!HugeSpaceRule.Meet(0, 0, rad, 8, 0, rad)) return "two 9-cell crowns 8 cells apart must meet";
            if (HugeSpaceRule.DefaultLowMax(9f) != 2.25f || HugeSpaceRule.DefaultLowMax(3f) != 1.5f || HugeSpaceRule.DefaultLowMax(16f) != 2.9f) return "the low-growth line moved";
            if (HugeSpaceRule.DefaultLowMax(30f) >= HugeSpaceRule.HugeSide) return "a huge plant counts as low growth";
            if (HugeSpaceRule.Rank(40f, false, 0.999f) >= HugeSpaceRule.Placed
                || HugeSpaceRule.Rank(600f, false, 0.999f) >= HugeSpaceRule.Placed)
                return "a wild giant crosses the placed cutoff";
            // a trunk never reaches past its bound, at any size, setting, flip and jitter; and the bound is no wider than it must be
            float side = 3f + (float)r.NextDouble() * 17f, scale = 0.5f + (float)r.NextDouble();
            var mask = new HugeMask { MeasuredSize = side };
            for (int i = r.Next(8); i >= 0; i--) mask.Contact.Add(RM_HugeFootprintKernel.Key(r.Next(-(int)(side / 2f), (int)(side / 2f) + 1), r.Next(0, 1 + (int)(side / 3f))));
            float bound = HugeSpaceRule.TrunkBound(mask.Contact, side, side, scale), far = 0f;
            for (int i = 0; i < 4; i++)
            {
                HugeQuad quad = RM_HugeFootprintKernel.Quad(40, 40, 1f, side, (float)r.NextDouble() * 0.1f - 0.05f, (float)r.NextDouble() * 0.1f - 0.05f);
                var trunk = new HugeRoom { X = 40, Z = 40, Trunk = RM_HugeFootprintKernel.ContactCells(40, 40, quad, scale, i % 2 == 0, mask) };
                far = Math.Max(far, HugeSpaceRule.TrunkReach(trunk));
            }
            if (far > bound) return "a trunk reaches " + far + " cells, past its bound " + bound;
            if (far > 0f && bound > far + 1.5f * scale + 2.5f && mask.Contact.Count == 1) return "the bound " + bound + " is far past the trunk's reach " + far;
            if (HugeSpaceRule.TrunkBound(new HashSet<long>(), side, side, scale) != 0f) return "a plant with no trunk cells has a trunk to look for";
            float a = (float)r.NextDouble() * 20f;
            if (HugeSpaceRule.Rank(1.5f, true, 0.001f) <= HugeSpaceRule.Rank(a, false, 0.999f)) return "a wild giant outranks a placed one";
            var bush = new HugeRoom { Id = 1, X = 0, Z = 0, Side = 5f, Radius = 0.6f, LowMax = 5f };
            var tree = new HugeRoom { Id = 2, X = 1, Z = 0, Side = 11f, Radius = 3f, LowMax = 5f };
            if (HugeSpaceRule.Clash(bush, tree)) return "a jungle tree that lets 5-cell bushes beneath it drives one away";
            tree.LowMax = 2.75f; bush.LowMax = 1.5f;
            if (!HugeSpaceRule.Clash(bush, tree)) return "a 5-cell bush under a crown that lets 2.75 is no clash";
            // the draw: radius 3 against radius 1 weighs 4^4 to 2^4, so it wins 16 times of 17
            int wins = 0;
            for (int i = 0; i < 4000; i++) if (HugeSpaceRule.Rank(3f, false, (float)r.NextDouble()) > HugeSpaceRule.Rank(1f, false, (float)r.NextDouble())) wins++;
            if (wins < 3650 || wins > 3880) return "the weighted draw: the wide crown won " + wins + " of 4000, not about 3765";
            return null;
        }

        private static string Cost(Random r)
        {
            var index = new HugeSpaceIndex(250, 250);
            for (int i = 0; i < 4000; i++)
            {
                HugeRoom a = Random(r, i + 1, 250, 250);
                a.Radius = Math.Min(a.Radius, 3f);
                if (index.AskHuge(a.X, a.Z, a.Radius, a.Side, a.LowMax, float.MinValue, out _) == RoomVerdict.Free) index.Add(a);
            }
            if (index.Count < 300) return "not a crowded map: " + index.Count;
            Stopwatch sw = Stopwatch.StartNew();
            long free = 0;
            for (int z = 0; z < 250; z++) for (int x = 0; x < 250; x++) for (int kind = 0; kind < 22; kind++)
                        if (index.AskHuge(x, z, 1f + kind * 0.3f, 6f, 2f, float.MinValue, out _) == RoomVerdict.Free) free++;
            sw.Stop();
            Console.WriteLine("  roomcost: " + index.Count + " giants, 62,500 cells x 22 huge kinds in " + sw.ElapsedMilliseconds + " ms, free " + free);
            // guards against a walk of the whole map for each plant: that costs minutes. Measured 2026-12-29: see the printed line.
            return sw.ElapsedMilliseconds > 20000 ? "asking takes " + sw.ElapsedMilliseconds + " ms" : null;
        }

        public static bool Run(double scale, int? one, string only)
        {
            bool ok = true;
            foreach (string f in Families)
            {
                if (only != null && only != f) continue;
                int n = f == "roomcost" ? 1 : Math.Max(1, (int)((f == "room" ? 300 : 100) * scale));
                int bad = 0;
                int count = one.HasValue ? 1 : n;
                for (int i = 0; i < count; i++)
                {
                    int seed = one ?? (i + 1);
                    Cases++;
                    var r = new Random(seed);
                    string why = f == "room" ? Room(r) : f == "sower" ? Sower(r) : f == "rule" ? Rule(r) : Cost(r);
                    if (why == null) continue;
                    if (bad++ < 3) Console.WriteLine("FAIL " + f + " seed " + seed + ": " + why);
                }
                Console.WriteLine((bad == 0 ? "PASS " : "FAIL ") + f + ": " + count + " cases, " + bad + " bad");
                ok &= bad == 0;
            }
            return ok;
        }
    }
}
