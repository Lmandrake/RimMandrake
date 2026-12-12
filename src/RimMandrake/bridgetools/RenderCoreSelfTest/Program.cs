// Units of JawaBenchRenderCore.cs. Prints "U <name> ok" or "U <name> FAIL <why>" per unit and "U-count <n>" last; driven by
// src/RimMandrake/bridgetools/selftest_render_core.py, which plants one fault per rule and sees its unit go red.
// The fixtures copy the shapes of GimmeSomeSlack's RM_MapComponent_Aerial (shockCells: cell index -> cell; lays: fallen cord
// -> its lays, each lay a list of points) with no RimWorld types: Cell stands for IntVec3, written by the leaf callback.
using System;
using System.Collections.Generic;
using C = JawaBench.BridgeTools.JawaBenchRenderCore;

namespace JawaBench.BridgeTools
{
    internal struct Cell { public int x, z; public Cell(int x, int z) { this.x = x; this.z = z; } }

    internal struct P2
    {
        public double X, Z;
        public P2(double x, double z) { X = x; Z = z; }
        public override string ToString() => "(" + X.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + "," +
                                              Z.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + ")";
    }

    internal class Lay { public List<P2> Pts = new List<P2>(); public bool Blocked; public int GroundFrom = -1; }

    internal class Cord { public int seed; private float length = 2.5f; public float Length => length; }

    internal class Owner { public Owner Back; public int n = 7; }

    internal class BaseState
    {
        private int state = 3;
        private int ShockCount => state;
    }

    internal class DerivedState : BaseState { public int state = 7; }

    internal static class Program
    {
        static int n;

        static void U(string name, Func<string> body)
        {
            n++;
            string why;
            try { why = body(); }
            catch (Exception e) { why = e.GetType().Name + ": " + e.Message; }
            Console.WriteLine("U " + name + (why == null ? " ok" : " FAIL " + why));
        }

        static string Leaf(object v) => v is Cell c ? "(" + c.x + ", 0, " + c.z + ")" : null;

        static string R(object v, int limit, int depth, C.Cut cut = null) => C.Render(v, 0, limit, depth, Leaf, cut);

        static string Is(string got, string want) => got == want ? null : "got <" + got + "> want <" + want + ">";

        static Dictionary<int, Cell> ShockCells(int count)
        {
            var d = new Dictionary<int, Cell>();
            for (int i = 0; i < count; i++) d[1000 + i] = new Cell(i, 5);
            return d;
        }

        static int Main()
        {
            U("default_cuts_at_twelve_as_before", () =>
            {
                var cut = new C.Cut();
                string s = R(ShockCells(38), C.DefaultLimit, 1, cut);
                return s.EndsWith("] (38 total)") && s.Split("[10").Length - 1 == 12 && cut.Any ? null : "cut " + cut.Any + ": " + s;
            });
            U("default_writes_pairs_by_their_tostring", () => Is(R(new Dictionary<int, int> { { 1, 2 } }, C.DefaultLimit, 1) + " " +
                R(new KeyValuePair<int, int>(1, 2), C.DefaultLimit, 1), "[[1, 2]] [1, 2]"));
            U("default_writes_objects_by_their_tostring", () => Is(R(new Lay(), C.DefaultLimit, 1), "JawaBench.BridgeTools.Lay"));
            U("default_nested_list_by_tostring", () =>
            {
                string s = R(new List<List<int>> { new List<int> { 1 } }, C.DefaultLimit, 1);
                return s.StartsWith("[System.Collections.Generic.List`1[") ? null : s;
            });
            U("whole_collection_within_limit_not_cut", () =>
            {
                var cut = new C.Cut();
                string s = R(ShockCells(38), 1000000, 2, cut);
                return !cut.Any && !s.Contains("total") && s.Contains("1037 => (37, 0, 5)") && s.Contains("1000 => (0, 0, 5)") ? null : "cut " + cut.Any + ": " + s;
            });
            U("limit_cut_is_said", () =>
            {
                var cut = new C.Cut();
                string s = R(ShockCells(3), 2, 2, cut);
                return cut.Any && s.EndsWith(" (3 total)") ? null : "cut " + cut.Any + ": " + s;
            });
            U("nested_cut_is_said", () =>
            {
                var cut = new C.Cut();
                var l = new Lay();
                for (int i = 0; i < 5; i++) l.Pts.Add(new P2(i, i));
                R(new List<Lay> { l }, 3, 3, cut);
                return cut.Any ? null : "a cut list inside an object left cut unset";
            });
            U("deep_reads_the_drawn_points", () =>
            {
                var lay = new Lay { GroundFrom = 1 };
                lay.Pts.Add(new P2(10.5, 20.25)); lay.Pts.Add(new P2(11, 21));
                var lays = new Dictionary<Cord, List<Lay>> { { new Cord { seed = 9 }, new List<Lay> { lay } } };
                return Is(R(lays, 1000000, C.MaxDepth),
                          "[{seed=9, length=2.5} => [{Pts=[(10.50,20.25), (11.00,21.00)], Blocked=False, GroundFrom=1}]]");
            });
            U("deep_reads_hidden_base_fields", () => Is(R(new DerivedState(), 12, 2),
                "{state=7, JawaBench.BridgeTools.BaseState.state=3}"));
            U("reads_private_base_property", () =>
            {
                var property = C.FindReadableProperty(typeof(DerivedState), "ShockCount");
                return Is(property?.GetValue(new DerivedState())?.ToString(), "3");
            });
            U("depth_bounds_the_walk", () =>
            {
                var o = new Owner(); o.Back = o;
                return Is(R(o, 1000000, 2), "{Back={Back=JawaBench.BridgeTools.Owner, n=7}, n=7}");
            });
            U("leaf_comes_first", () => Is(R(new Cell(3, 4), 12, C.MaxDepth), "(3, 0, 4)"));
            U("refuses_limit_below_one", () => C.Refusal(0, 1) != null && C.Refusal(1, 1) == null ? null : "limit 0 accepted or 1 refused");
            U("refuses_depth_outside_bounds", () => C.Refusal(12, 0) != null && C.Refusal(12, 5) != null && C.Refusal(12, 4) == null
                ? null : "depth 0 or past MaxDepth accepted, or MaxDepth refused");
            Console.WriteLine("U-count " + n);
            return 0;
        }
    }
}
