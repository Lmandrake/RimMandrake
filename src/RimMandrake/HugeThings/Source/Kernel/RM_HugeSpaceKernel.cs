// Verse-free kernel of the room a huge plant reserves (owner, 2026-12-29: "Huge Things "reserves" the space around a plant to
// prevent a sea of massive things one square each nested together"). The rule he agreed to:
//   1. nothing grows in the trunk;
//   2. under the crown only low growth may stand;
//   3. two huge plants stand apart by the width of their crowns.
// The crown is a disc on the ground round the plant's cell; its radius is half the drawn crown width x the plant's own spacing x
// Mod Settings. The room is that of the FULL-GROWN plant from its first day, so two sprouts never grow into each other.
// SelfTest/HugeSpaceFuzz.cs compiles this file and checks it against a brute-force model.
//
// COST. A cell answers "what may stand here" from three grids in O(1). A huge candidate asks only the plants of the nearby buckets, and
// the list of one cell is kept while every kind of the biome asks about that same cell. Nothing ever walks the whole map.
using System;
using System.Collections.Generic;

namespace RimMandrake.HugeThings
{
    /// <summary>One huge plant's room.</summary>
    public sealed class HugeRoom
    {
        public int Id, X, Z;

        /// <summary>Drawn side in cells at full growth: what another crown's LowMax is held against.</summary>
        public float Side;

        /// <summary>Half the drawn crown's width in cells, for counts.</summary>
        public float Crown;

        /// <summary>Radius of the reserved disc in cells: half the crown's width x spacing.</summary>
        public float Radius;

        /// <summary>Who keeps its place when a new map is laid out: the larger rank (HugeSpaceRule.Rank).</summary>
        public float Rank;

        /// <summary>The largest drawn side, in cells, of a plant that may stand under this crown.</summary>
        public float LowMax;

        /// <summary>Full-grown trunk cells (RM_HugeFootprintKernel.Key), the root cell not included.</summary>
        public List<long> Trunk = new List<long>();
    }

    public enum RoomVerdict { Free, Trunk, UnderCrown, CrownsMeet }

    public static class HugeSpaceRule
    {
        /// <summary>A plant drawn this wide or wider is huge: it reserves room when its def carries the extension.</summary>
        public const float HugeSide = 3f;

        public const float LowShare = 0.25f, LowFloor = 1.5f, LowCeiling = 2.9f;

        /// <summary>What counts as low growth under a crown when the plant does not say: a quarter of the giant's own drawn side, never
        /// less than 1.5 cells (grass, flowers, a small bush) and never a huge plant.</summary>
        public static float DefaultLowMax(float side) => Math.Min(LowCeiling, Math.Max(LowFloor, side * LowShare));

        /// <summary>Above every wild rank, including radius 600 (width 200, spacing 4, setting 1.5).</summary>
        public const float Placed = 1e15f;

        /// <summary>How much a wide crown's draw counts for. Measured on fresh Greentide and Cauldron maps, 2026-12-29: at 2 the widest trees kept an
        /// eighth of their number and the narrow ones half; see the counts in the commit.</summary>
        public const double RankPower = 4.0;

        /// <summary>Who keeps its place on a new map. A plant that a map maker put there on purpose (not in the biome's wild list) keeps it before
        /// any wild one. Among wild ones a draw decides, weighted by the room that a plant needs: a wide crown meets more rivals, so it must win
        /// each meeting more often to stay as common, against the narrow ones, as the biome's list says. (When the wider crown always won, the
        /// Greentide's rarest and widest tree became five times as common; when the first come won, the wide ones went.)
        /// luck: a number in (0, 1) that belongs to the plant.</summary>
        public static float Rank(float radius, bool placed, float luck)
            => (placed ? Placed : 0f) + (float)Math.Pow(radius + 1f, RankPower) / -(float)Math.Log(Math.Min(0.999f, Math.Max(0.001f, luck)));

        public static float Radius(float crownWidth, float spacing, float settingScale) => crownWidth * 0.5f * spacing * settingScale;

        /// <summary>Two discs meet when their centres are nearer than the two radii together.</summary>
        public static bool Meet(int ax, int az, float ra, int bx, int bz, float rb)
        {
            float dx = ax - bx, dz = az - bz, r = ra + rb;
            return dx * dx + dz * dz < r * r - 0.0001f;
        }

        public static bool Under(int cx, int cz, HugeRoom r)
        {
            float dx = cx - r.X, dz = cz - r.Z;
            return dx * dx + dz * dz <= r.Radius * r.Radius;
        }

        public static bool InTrunk(int cx, int cz, HugeRoom r) => r.Trunk.Contains(RM_HugeFootprintKernel.Key(cx, cz));

        /// <summary>How far the trunk reaches from the plant's own cell.</summary>
        public static float TrunkReach(HugeRoom r)
        {
            float far = 0f;
            for (int i = 0; i < r.Trunk.Count; i++)
            {
                float dx = RM_HugeFootprintKernel.KeyX(r.Trunk[i]) - r.X, dz = RM_HugeFootprintKernel.KeyZ(r.Trunk[i]) - r.Z;
                far = Math.Max(far, (float)Math.Sqrt(dx * dx + dz * dz));
            }
            return far;
        }

        /// <summary>A trunk of these measured contact cells never reaches farther than this from its root, whichever way the picture is flipped and
        /// jittered. AskHuge measures a trunk only when a rival's root is this near: with the whole picture's side as the bound, the plant step of
        /// a new Greentide map took half as long again (2026-12-29).</summary>
        public static float TrunkBound(ICollection<long> contact, float measuredSize, float side, float blockScale)
        {
            if (contact.Count == 0 || measuredSize <= 0f) return 0f;
            float k = side * blockScale / measuredSize, far = 0f;
            foreach (long c in contact)
            {
                float dx = (Math.Abs(RM_HugeFootprintKernel.KeyX(c)) + 0.5f) * k + 0.1f, dz = (Math.Abs(RM_HugeFootprintKernel.KeyZ(c)) + 1f) * k + 0.6f;
                far = Math.Max(far, dx * dx + dz * dz);
            }
            return (float)Math.Sqrt(far);
        }

        /// <summary>One of the two is low growth to the other, so it may stand under that crown (a jungle whose trees let bushes of 3 to 5 cells
        /// stand beneath them; with the default line no huge plant is ever low).</summary>
        public static bool LowTo(float sideA, float lowMaxA, float sideB, float lowMaxB) => sideA <= lowMaxB || sideB <= lowMaxA;

        /// <summary>The two cannot both stand: their crowns meet and neither is low growth to the other, or one is rooted in the other's trunk (a
        /// close-set jungle has crowns narrower than the trunk's own reach).</summary>
        public static bool Clash(HugeRoom a, HugeRoom b)
            => Meet(a.X, a.Z, a.Radius, b.X, b.Z, b.Radius) && !LowTo(a.Side, a.LowMax, b.Side, b.LowMax) || InTrunk(a.X, a.Z, b) || InTrunk(b.X, b.Z, a);
    }

    /// <summary>Every huge plant's room on one map.</summary>
    public sealed class HugeSpaceIndex
    {
        private const int BucketShift = 4;   // 16 x 16 cells

        public readonly int Width, Height;
        private readonly int bucketsX, bucketsZ;
        private readonly List<HugeRoom>[] buckets;
        private readonly Dictionary<int, HugeRoom> rooms = new Dictionary<int, HugeRoom>();
        private readonly byte[] trunk;        // how many plants hold this cell as trunk
        private readonly float[] low;         // the smallest LowMax over the crowns above; 0 = no crown
        private float maxRadius, maxTrunk;

        // the giants near the cell asked last: every kind of a biome asks about one cell in turn
        private readonly List<HugeRoom> near = new List<HugeRoom>();
        private int nearX = int.MinValue, nearZ;
        private float nearReach;

        public HugeSpaceIndex(int width, int height)
        {
            Width = width;
            Height = height;
            bucketsX = (width >> BucketShift) + 1;
            bucketsZ = (height >> BucketShift) + 1;
            buckets = new List<HugeRoom>[bucketsX * bucketsZ];
            trunk = new byte[width * height];
            low = new float[width * height];
        }

        public int Count => rooms.Count;

        public IEnumerable<HugeRoom> Rooms => rooms.Values;

        public bool TryGet(int id, out HugeRoom room) => rooms.TryGetValue(id, out room);

        private bool In(int x, int z) => x >= 0 && z >= 0 && x < Width && z < Height;

        private int BucketOf(int x, int z) => (z >> BucketShift) * bucketsX + (x >> BucketShift);

        public void Add(HugeRoom r)
        {
            if (r == null || !In(r.X, r.Z)) return;
            Remove(r.Id);
            rooms[r.Id] = r;
            int b = BucketOf(r.X, r.Z);
            (buckets[b] ?? (buckets[b] = new List<HugeRoom>())).Add(r);
            if (r.Radius > maxRadius) maxRadius = r.Radius;
            maxTrunk = Math.Max(maxTrunk, HugeSpaceRule.TrunkReach(r));
            nearX = int.MinValue;
            StampCrown(r, 0, 0, Width - 1, Height - 1);
            for (int i = 0; i < r.Trunk.Count; i++)
            {
                int x = RM_HugeFootprintKernel.KeyX(r.Trunk[i]), z = RM_HugeFootprintKernel.KeyZ(r.Trunk[i]);
                if (In(x, z) && trunk[z * Width + x] < byte.MaxValue) trunk[z * Width + x]++;
            }
        }

        public bool Remove(int id)
        {
            if (!rooms.TryGetValue(id, out HugeRoom r)) return false;
            rooms.Remove(id);
            buckets[BucketOf(r.X, r.Z)].Remove(r);
            nearX = int.MinValue;
            for (int i = 0; i < r.Trunk.Count; i++)
            {
                int x = RM_HugeFootprintKernel.KeyX(r.Trunk[i]), z = RM_HugeFootprintKernel.KeyZ(r.Trunk[i]);
                if (In(x, z) && trunk[z * Width + x] > 0) trunk[z * Width + x]--;
            }
            // the crown's cells are cleared, then every crown that reaches into them is laid again inside that box
            int reach = (int)Math.Ceiling(r.Radius);
            int x0 = Math.Max(0, r.X - reach), x1 = Math.Min(Width - 1, r.X + reach), z0 = Math.Max(0, r.Z - reach), z1 = Math.Min(Height - 1, r.Z + reach);
            for (int z = z0; z <= z1; z++) for (int x = x0; x <= x1; x++) low[z * Width + x] = 0f;
            var others = new List<HugeRoom>();
            Collect(r.X, r.Z, reach * 1.5f + 1f + maxRadius, others);
            for (int i = 0; i < others.Count; i++) StampCrown(others[i], x0, z0, x1, z1);
            return true;
        }

        private void StampCrown(HugeRoom r, int minX, int minZ, int maxX, int maxZ)
        {
            int reach = (int)Math.Ceiling(r.Radius);
            for (int z = Math.Max(minZ, r.Z - reach); z <= Math.Min(maxZ, r.Z + reach); z++)
            {
                for (int x = Math.Max(minX, r.X - reach); x <= Math.Min(maxX, r.X + reach); x++)
                {
                    if (!HugeSpaceRule.Under(x, z, r)) continue;
                    int i = z * Width + x;
                    if (low[i] == 0f || r.LowMax < low[i]) low[i] = r.LowMax;
                }
            }
        }

        private void Collect(int x, int z, float reach, List<HugeRoom> into)
        {
            int b0x = Math.Max(0, (int)Math.Floor(x - reach) >> BucketShift), b1x = Math.Min(bucketsX - 1, (int)Math.Ceiling(x + reach) >> BucketShift);
            int b0z = Math.Max(0, (int)Math.Floor(z - reach) >> BucketShift), b1z = Math.Min(bucketsZ - 1, (int)Math.Ceiling(z + reach) >> BucketShift);
            for (int bz = b0z; bz <= b1z; bz++)
            {
                for (int bx = b0x; bx <= b1x; bx++)
                {
                    List<HugeRoom> list = buckets[bz * bucketsX + bx];
                    if (list == null) continue;
                    for (int i = 0; i < list.Count; i++)
                    {
                        float dx = list[i].X - x, dz = list[i].Z - z, r = reach;
                        if (dx * dx + dz * dz <= r * r) into.Add(list[i]);
                    }
                }
            }
        }

        /// <summary>May a plant that is NOT huge, drawn `side` cells wide at full growth, stand here?</summary>
        public RoomVerdict AskSmall(int x, int z, float side)
        {
            if (rooms.Count == 0 || !In(x, z)) return RoomVerdict.Free;
            int i = z * Width + x;
            if (trunk[i] > 0) return RoomVerdict.Trunk;
            return low[i] > 0f && side > low[i] ? RoomVerdict.UnderCrown : RoomVerdict.Free;
        }

        /// <summary>May a huge plant with this radius, drawn side and own low-growth line stand here? minRank: only plants of this rank or more are in the way (a new map, where
        /// the higher rank takes the place); float.MinValue: every one is (a living map, where the first come stays). A plant rooted in the
        /// very cell is not in its own way.</summary>
        public RoomVerdict AskHuge(int x, int z, float radius, float side, float lowMax, float minRank, out HugeRoom blocker,
            float candidateTrunkReach = 0f, Func<List<long>> candidateTrunk = null)
        {
            blocker = null;
            if (rooms.Count == 0 || !In(x, z)) return RoomVerdict.Free;
            float reach = Math.Max(radius + maxRadius, Math.Max(maxTrunk, candidateTrunkReach));
            if (nearX != x || nearZ != z || reach > nearReach)
            {
                near.Clear();
                Collect(x, z, reach, near);
                nearX = x;
                nearZ = z;
                nearReach = reach;
            }
            List<long> proposedKeys = null;
            for (int i = 0; i < near.Count; i++)
            {
                HugeRoom r = near[i];
                if (r.X == x && r.Z == z || r.Rank < minRank) continue;
                if (HugeSpaceRule.Meet(x, z, radius, r.X, r.Z, r.Radius) && !HugeSpaceRule.LowTo(side, lowMax, r.Side, r.LowMax)) { blocker = r; return RoomVerdict.CrownsMeet; }
                if (trunk[z * Width + x] > 0 && HugeSpaceRule.InTrunk(x, z, r)) { blocker = r; return RoomVerdict.Trunk; }
                if (candidateTrunk == null) continue;
                float dx = r.X - x, dz = r.Z - z;
                if (dx * dx + dz * dz > candidateTrunkReach * candidateTrunkReach) continue;
                if ((proposedKeys ?? (proposedKeys = candidateTrunk())).Contains(RM_HugeFootprintKernel.Key(r.X, r.Z)))
                {
                    blocker = r;
                    return RoomVerdict.Trunk;
                }
            }
            return RoomVerdict.Free;
        }

        /// <summary>Every huge plant that cannot stand beside this one (never itself).</summary>
        public List<HugeRoom> Meeting(HugeRoom r)
        {
            var found = new List<HugeRoom>();
            Collect(r.X, r.Z, Math.Max(r.Radius + maxRadius, Math.Max(maxTrunk, HugeSpaceRule.TrunkReach(r))), found);
            found.RemoveAll(o => o.Id == r.Id || !HugeSpaceRule.Clash(r, o));
            return found;
        }

        /// <summary>The huge plant over or in this cell, for the message that names it.</summary>
        public HugeRoom Over(int x, int z)
        {
            var found = new List<HugeRoom>();
            Collect(x, z, Math.Max(maxRadius, maxTrunk), found);
            foreach (HugeRoom r in found) if (HugeSpaceRule.InTrunk(x, z, r)) return r;
            foreach (HugeRoom r in found) if (HugeSpaceRule.Under(x, z, r)) return r;
            return null;
        }

        /// <summary>Pairs of huge plants whose crowns meet, for a count. radiusOf lets the count use the drawn crown and not the reserved one;
        /// lowToo: also the pairs where one is low growth to the other.</summary>
        public int CountMeeting(Func<HugeRoom, float> radiusOf, bool lowToo = true)
        {
            int n = 0;
            float max = 0f;
            foreach (HugeRoom r in rooms.Values) max = Math.Max(max, radiusOf(r));
            var found = new List<HugeRoom>();
            foreach (HugeRoom r in rooms.Values)
            {
                found.Clear();
                float mine = radiusOf(r);
                Collect(r.X, r.Z, mine + max, found);
                foreach (HugeRoom o in found) if (o.Id > r.Id && HugeSpaceRule.Meet(r.X, r.Z, mine, o.X, o.Z, radiusOf(o))
                        && (lowToo || !HugeSpaceRule.LowTo(r.Side, r.LowMax, o.Side, o.LowMax))) n++;
            }
            return n;
        }
    }
}
