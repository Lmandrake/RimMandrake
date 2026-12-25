using System.Collections.Generic;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // ════════════════════════════════════════════════════════════════════
    // FOOTPRINT_TRACK_GRID_1 — a read-only state window on the grid for the
    // modcheck suite (CreatureBehaviors/validation.py). Public static fields
    // so `jawa/mod_settings_field typeName=RimMandrake.CreatureBehaviors.
    // RM_TrackGridDiag action=list` reads them with no new bridge tool. The
    // counters are session-scoped (never saved) and cost an increment per
    // print; nothing reads them in play.
    //
    // A chain reads them BEFORE and AFTER driving a walk and asserts on the
    // deltas, so an earlier session's numbers never satisfy a check.
    // ════════════════════════════════════════════════════════════════════
    public static class RM_TrackGridDiag
    {
        /// <summary>Ground cell entries the postfix saw with tracks on (any surface or none).</summary>
        public static int stepsSeen;
        /// <summary>Prints laid (any map).</summary>
        public static int printsWritten;
        /// <summary>Prints laid by a walker that was invisible at the time.</summary>
        public static int invisiblePrintsWritten;
        /// <summary>Prints removed through the erase API (ClearCell / ClearRect; not sweeps or ClearAll).</summary>
        public static int cleared;
        /// <summary>Wake trough cells a submerged sand swimmer laid beside its path (STILLSAND_SAND_SWIM_REMAINDER_1 §1).</summary>
        public static int wakeTroughPrints;

        private static readonly Dictionary<string, int> troughByPawn = new Dictionary<string, int>();

        internal static void NotedTrough(Pawn pawn)
        {
            wakeTroughPrints++;
            int n;
            troughByPawn.TryGetValue(pawn.ThingID, out n);
            troughByPawn[pawn.ThingID] = n + 1;
        }

        /// <summary>Live state read for the sand-swim proof (jawa/static_call; arg: a swimmer's ThingID, so a wild
        /// swimmer elsewhere on the map cannot satisfy the check). prints = that swimmer's trough cells, total = all.</summary>
        public static string WakeTroughReport(string pawnId)
        {
            int n;
            troughByPawn.TryGetValue((pawnId ?? "").Trim(), out n);
            return "WAKETROUGH prints=" + n + " total=" + wakeTroughPrints + " all=" + printsWritten;
        }

        public static string lastPrintPawn = "";
        public static string lastPrintCell = "";
        public static bool lastPrintInvisible;
        public static string lastPrintTexPath = "";
        /// <summary>Records held by the grid of the map that took the last print, right after it.</summary>
        public static int lastPoolCount;
        public static int lastPoolCapacity;
        /// <summary>Flagged-invisible records held by that grid, right after the last print.</summary>
        public static int lastPoolInvisible;

        // Per-walker tally (ThingID -> [prints, invisible prints]). The global counters above cannot say WHO laid a
        // print, so any other pawn on the strip (wildlife, a visitor, a stray colonist) inflates a control arm or
        // overwrites lastPrintInvisible; a suite that needs attribution reads PrintsBy(pawnId) instead.
        private static readonly Dictionary<string, int[]> byPawn = new Dictionary<string, int[]>();

        /// <summary>"prints|invisiblePrints|lastInvisible" laid by one pawn since session start (static_call arg: its ThingID).</summary>
        public static string PrintsBy(string pawnId)
        {
            int[] v;
            if (!byPawn.TryGetValue((pawnId ?? "").Trim(), out v)) return "0|0|false";
            return v[0] + "|" + v[1] + "|" + (v[2] == 1 ? "true" : "false");
        }

        // ── wheel tracks, treads, troughs and metal feet (RM_RollPool) ────
        /// <summary>Marks laid in the roll store, the time that took, and the meshes rebuilt for them.</summary>
        public static int rollsWritten;
        public static long rollWriteTicks;
        public static int rollMeshes, rollMeshRecords, rollMeshVerts, rollMeshMostVerts, rollMeshMade;
        public static long rollMeshTicks, rollMeshMostTicks, rollReadTicks, rollLayTicks, rollCopyTicks, rollUploadTicks;
        private static readonly Dictionary<string, KeyValuePair<int, string>> rollsBy = new Dictionary<string, KeyValuePair<int, string>>();

        internal static void NotedRoll(Pawn pawn, RM_GaitSpec spec, long took)
        {
            rollsWritten++;
            rollWriteTicks += took;
            KeyValuePair<int, string> had;
            rollsBy.TryGetValue(pawn.ThingID, out had);
            rollsBy[pawn.ThingID] = new KeyValuePair<int, string>(had.Key + 1, spec.kind.ToString());
        }

        internal static void NotedRollMesh(int records, int made, int verts, long took)
        {
            rollMeshes++;
            rollMeshRecords += records;
            rollMeshMade += made;
            rollMeshVerts += verts;
            rollMeshTicks += took;
            if (verts > rollMeshMostVerts) rollMeshMostVerts = verts;
            if (took > rollMeshMostTicks) rollMeshMostTicks = took;
        }

        /// <summary>"marks|kind" laid by one pawn since the session began (static_call arg: its ThingID).</summary>
        public static string RollsBy(string pawnId)
        {
            KeyValuePair<int, string> v;
            return rollsBy.TryGetValue((pawnId ?? "").Trim(), out v) ? v.Key + "|" + v.Value : "0|";
        }

        /// <summary>What the rolled tracks cost (static_call; arg "reset" starts the count again).</summary>
        public static string RollCost(string arg)
        {
            double ms = 1000.0 / System.Diagnostics.Stopwatch.Frequency;
            string s = "ROLLCOST marks=" + rollsWritten + " usPerMark=" + (rollsWritten > 0 ? rollWriteTicks * ms * 1000.0 / rollsWritten : 0).ToString("F2")
                + " meshes=" + rollMeshes + " msPerMesh=" + (rollMeshes > 0 ? rollMeshTicks * ms / rollMeshes : 0).ToString("F3")
                + " msMost=" + (rollMeshMostTicks * ms).ToString("F3") + " recordsPerMesh=" + (rollMeshes > 0 ? rollMeshRecords / (double)rollMeshes : 0).ToString("F1")
                + " parts(read,lay,copy,upload)=" + (rollReadTicks * ms / System.Math.Max(1, rollMeshes)).ToString("F2") + "," + (rollLayTicks * ms / System.Math.Max(1, rollMeshes)).ToString("F2")
                + "," + (rollCopyTicks * ms / System.Math.Max(1, rollMeshes)).ToString("F2") + "," + (rollUploadTicks * ms / System.Math.Max(1, rollMeshes)).ToString("F2")
                + " madePerMesh=" + (rollMeshes > 0 ? rollMeshMade / (double)rollMeshes : 0).ToString("F1")
                + " vertsPerMesh=" + (rollMeshes > 0 ? rollMeshVerts / rollMeshes : 0) + " vertsMost=" + rollMeshMostVerts;
            if ((arg ?? "").Trim() == "reset")
            {
                rollsBy.Clear();
                rollsWritten = rollMeshes = rollMeshRecords = rollMeshVerts = rollMeshMostVerts = 0;
                rollWriteTicks = rollMeshTicks = rollMeshMostTicks = rollReadTicks = rollLayTicks = rollCopyTicks = rollUploadTicks = 0;
            }
            return s;
        }

        internal static void Noted(RM_MapComponent_TrackGrid grid, Pawn pawn, IntVec3 c, bool invisible, string tex)
        {
            printsWritten++;
            int[] mine;
            if (!byPawn.TryGetValue(pawn.ThingID, out mine)) byPawn[pawn.ThingID] = mine = new int[3];
            mine[0]++;
            if (invisible) mine[1]++;
            mine[2] = invisible ? 1 : 0;
            if (invisible) invisiblePrintsWritten++;
            lastPrintPawn = pawn.ThingID;
            lastPrintCell = c.x + "," + c.z;
            lastPrintInvisible = invisible;
            lastPrintTexPath = tex ?? "";
            RM_TrackPool pool = grid.Pool;
            lastPoolCount = pool?.Count ?? 0;
            lastPoolCapacity = pool?.Capacity ?? 0;
            lastPoolInvisible = pool?.InvisibleCount ?? 0;
        }
    }
}
