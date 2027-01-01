// The landing guide: while the player holds the ship over a map, green shows the ground where the whole ship fits and red shows what
// truly stops it ("so the player can just look for those", the owner, 2026-12-31). The map is read a few milliseconds a frame, the
// answer for all four turns is made on a worker thread, and a turn of the ship only changes which finished picture is drawn.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using UnityEngine.Rendering;
using Verse;

namespace RimMandrake.GravshipLanding
{
    /// <summary>The finished answer for one turn of the ship. Made on a worker thread, drawn on the main one.</summary>
    public sealed class TurnAnswer
    {
        public FieldAnswer field;
        public AreaRects green, red;
        public Shape greenFill, redFill, redBars;
        public readonly Shape[] greenCase = new Shape[RM_LandingGuide.Widths.Length], greenLine = new Shape[RM_LandingGuide.Widths.Length], redLine = new Shape[RM_LandingGuide.Widths.Length];

        public IEnumerable<Shape> Shapes { get { return new[] { greenFill, redFill, redBars }.Concat(greenCase).Concat(greenLine).Concat(redLine); } }
    }

    /// <summary>Many shapes of four corners in one mesh. The numbers are made on the worker thread; the main one only hands them to the graphics card.</summary>
    public sealed class Shape
    {
        private Vector3[] v;
        private int[] tri;
        private Mesh mesh;

        /// <param name="corners">x and z of each corner, clockwise, four corners to a shape.</param>
        public Shape(List<float> corners)
        {
            v = new Vector3[corners.Count / 2];
            tri = new int[corners.Count / 8 * 6];
            for (int i = 0; i < v.Length; i++) v[i] = new Vector3(corners[i * 2], 0f, corners[i * 2 + 1]);
            for (int a = 0, b = 0; b < tri.Length; a += 4, b += 6)
            {
                tri[b] = a; tri[b + 1] = a + 1; tri[b + 2] = a + 2; tri[b + 3] = a; tri[b + 4] = a + 2; tri[b + 5] = a + 3;
            }
        }

        public Mesh Mesh
        {
            get
            {
                if (mesh == null && v != null)
                {
                    mesh = new Mesh { name = "RM_LandingGuide", indexFormat = IndexFormat.UInt32, vertices = v, triangles = tri };     // the bounds come with the triangles
                    v = null; tri = null;
                }
                return mesh;
            }
        }

        public void Drop() { if (mesh != null) UnityEngine.Object.Destroy(mesh); mesh = null; v = null; tri = null; }
    }

    public static class RM_LandingGuide
    {
        private const int QuietHole = 12;
        /// <summary>The dark border under the green line is this much wider than the line, so that the line reads on snow and on sand.</summary>
        private const float CaseWider = 1.9f;
        private const float ReadMs = 4f, RereadMs = 1f, RereadPause = 2f;
        /// <summary>Widths of the outline in cells, near to far: the line keeps about three pixels at every zoom.</summary>
        internal static readonly float[] Widths = { 0.12f, 0.3f, 0.7f, 1.4f };

        private static Map map;
        private static Gravship ship;
        private static int hullCells, rulesHash;
        private static RM_FieldReader reader;
        private static byte[] codes;                            // of the answer that stands
        private static TurnAnswer[] turns;                      // by Rot4.AsInt; null until the first answer
        private static Task<TurnAnswer[]> work;
        private static CancellationTokenSource stop;
        private static byte[] workCodes;
        private static float restUntil;
        private static int steppedFrame = -1;

        public static bool On { get { return RM_LandingJudge.Active && GravshipLandingSettings.showLandingGuide; } }
        public static bool Ready { get { return turns != null; } }

        public static void Forget()
        {
            stop?.Cancel();
            stop = null; work = null; workCodes = null; reader = null; codes = null; map = null; ship = null;
            Drop(turns);
            turns = null;
        }

        /// <summary>Once a frame while a ship waits over a map, held or put down, so that the answer stands when the player takes it up.</summary>
        public static void Step(GravshipLandingMarker marker, Map over)
        {
            if (Time.frameCount == steppedFrame) return;
            steppedFrame = Time.frameCount;
            long t0 = Stopwatch.GetTimestamp();
            StepNow(marker, over);
            Spent(ref stepMax, ref stepSum, t0);
            frames++;
        }

        private static float stepMax, stepSum, drawMax, drawSum;
        private static int frames, draws;

        private static void Spent(ref float max, ref float sum, long since)
        {
            float ms = (Stopwatch.GetTimestamp() - since) * 1000f / Stopwatch.Frequency;
            sum += ms;
            if (ms > max) max = ms;
        }

        private static void StepNow(GravshipLandingMarker marker, Map over)
        {
            if (!On || marker?.gravship == null || over == null) { if (map != null) Forget(); return; }
            int rules = Gen.HashCombineInt(Gen.HashCombineInt(GravshipLandingSettings.boulderCells, GravshipLandingSettings.rockSpurCells),
                Gen.HashCombineInt(GravshipLandingSettings.trunkRefusalSize.GetHashCode(), GravshipLandingSettings.waterOverhangShare.GetHashCode()));
            int cells = marker.GravshipCells.Count();
            if (map != over || ship != marker.gravship || cells != hullCells || rules != rulesHash)
            {
                Forget();
                map = over; ship = marker.gravship; hullCells = cells; rulesHash = rules;
            }
            if (work != null)
            {
                if (!work.IsCompleted) return;
                if (work.Status == TaskStatus.RanToCompletion) { Drop(turns); turns = work.Result; codes = workCodes; }
                else if (work.IsFaulted) Verse.Log.ErrorOnce("[RimMandrake.GravshipLanding] the landing guide failed: " + work.Exception?.InnerException, 771203611);
                work = null; workCodes = null;
                restUntil = Time.realtimeSinceStartup + RereadPause;
                return;
            }
            // The map lives on while the ship waits: read it again, slower, and answer again only when something changed.
            if (reader == null)
            {
                if (turns != null && Time.realtimeSinceStartup < restUntil) return;
                reader = new RM_FieldReader(map);
            }
            if (!reader.Step(turns == null ? ReadMs : RereadMs)) return;
            RM_FieldReader done = reader;
            reader = null;
            if (codes != null && Same(codes, done.codes)) { restUntil = Time.realtimeSinceStartup + RereadPause; return; }
            workCodes = done.codes;
            HullShape hull = HullShape.From(marker.GravshipCells.Select(c => new KeyValuePair<int, int>(c.x, c.z)));
            int turn = marker.GravshipRotation.AsInt, allowed = RM_CrushKernel.WaterAllowance(hull.cells, GravshipLandingSettings.waterOverhangShare);
            stop = new CancellationTokenSource();
            CancellationToken token = stop.Token;
            work = Task.Run(() => Answer(done.codes, done.resists, done.w, done.h, hull, turn, allowed, token), token);
        }

        private static bool Same(byte[] a, byte[] b)
        {
            if (a.Length != b.Length) return false;
            for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) return false;
            return true;
        }

        /// <summary>All four turns, on a worker thread: arrays only, nothing of the game.</summary>
        internal static TurnAnswer[] Answer(byte[] codes, bool[] resists, int w, int h, HullShape hull, int turn, int allowed, CancellationToken token)
        {
            var water = new bool[codes.Length];
            for (int i = 0; i < water.Length; i++) water[i] = codes[i] == (byte)FieldCode.DeepWater;
            bool[] lakes = RM_FieldKernel.BodiesOver(water, w, h, allowed);
            var all = new TurnAnswer[4];
            for (int i = 0; i < 4; i++, turn = (turn + 1) % 4, hull = hull.Turned())
            {
                var a = new TurnAnswer { field = RM_FieldKernel.Solve(codes, w, h, hull, allowed, token) };
                var red = new bool[codes.Length];
                // Deep water stops the ship only beyond the overhang: where the hull may reach over the shore, the water is green.
                for (int c = 0; c < red.Length; c++) red[c] = resists[c] || (lakes[c] && !a.field.cover[c]);
                a.green = AreaRects.Of(a.field.cover, w, h, QuietHole, AreaRects.Wider(red, w, h));
                a.red = AreaRects.Of(red, w, h);
                a.greenFill = new Shape(AreaRects.Corners(a.green.fill));
                a.redFill = new Shape(AreaRects.Corners(a.red.fill));
                a.redBars = new Shape(AreaRects.Bars(red, w, h, 4, 2));
                for (int k = 0; k < Widths.Length; k++)
                {
                    a.greenCase[k] = new Shape(AreaRects.Corners(AreaRects.Lines(a.green.edges, Widths[k] * CaseWider)));
                    a.greenLine[k] = new Shape(AreaRects.Corners(AreaRects.Lines(a.green.edges, Widths[k])));
                    a.redLine[k] = new Shape(AreaRects.Corners(AreaRects.Lines(a.red.edges, Widths[k])));
                }
                all[turn] = a;
            }
            return all;
        }

        // ---- what the player reads ---------------------------------------------------------------------------------------------------

        /// <summary>One line under the refusal at the mouse: the cell itself, and whether another turn has room. Null when there is nothing to add.</summary>
        public static string Hint(GravshipLandingMarker marker, IntVec3 mouse)
        {
            if (!On || turns == null || marker == null || marker.gravship != ship) return null;
            string s = null;
            if (mouse.InBounds(map))
            {
                CellVerdict v = RM_LandingJudge.Judge(mouse, map);
                if (v.refusal != null) s = "RM_GravshipLanding_AtMouse".Translate(v.refusal);
                else if (v.ground == GroundVerdict.DeepWater) s = "RM_GravshipLanding_AtMouse".Translate("RM_GravshipLanding_DeepWater".Translate());
            }
            if (turns[marker.GravshipRotation.AsInt].field.places == 0)
            {
                string none = turns.Any(t => t.field.places > 0) ? "RM_GravshipLanding_TurnTheShip".Translate() : "RM_GravshipLanding_NoRoomAtAll".Translate();
                s = s == null ? none : s + "\n" + none;
            }
            return s;
        }

        /// <summary>For the proof: the places of each turn as the guide has them now, or "working".</summary>
        public static string Status(string args)
        {
            string cost = " | ms a frame: step max " + stepMax.ToString("0.0") + " mean " + (stepSum / Math.Max(1, frames)).ToString("0.00") + " in " + frames
                + ", draw max " + drawMax.ToString("0.0") + " mean " + (drawSum / Math.Max(1, draws)).ToString("0.00") + " in " + draws;
            if (args == "reset") { stepMax = stepSum = drawMax = drawSum = 0f; frames = draws = 0; }
            if (!On) return "off";
            return (turns == null ? "working" : string.Join(" ", turns.Select((t, i) => "turn" + i + "=" + t.field.places + " areas=" + t.green.areas).ToArray())) + cost;
        }

        /// <summary>For the proof: "turnN places=P|x,z;...|x,z;..." with up to n places that green promises, and up to n that it does not (the hull
        /// inside the map). args: "n", for the turn now held, or "n,turn". "working" until the first answer.</summary>
        public static string Sample(string args)
        {
            if (!On) return "off";
            // A game with no window draws nothing, so nothing steps the guide there: it is stepped here.
            GravshipLandingMarker waiting = GravshipLandingProof.Waiting();
            for (int i = 0; i < 2000 && waiting != null && (turns == null || ship != waiting.gravship || map != waiting.Map); i++) { StepNow(waiting, waiting.Map); System.Threading.Thread.Sleep(1); }
            if (turns == null || ship == null) return "working";
            string[] ask = args.Split(',');
            int n = int.Parse(ask[0]), turn = ask.Length > 1 ? int.Parse(ask[1]) : ship.Rotation.AsInt, w = map.Size.x, h = map.Size.z;
            FieldAnswer a = turns[turn].field;
            Func<bool, string> some = want =>
            {
                var l = new List<string>();
                for (int i = 0; i < a.anchors.Length; i++)
                    if (a.anchors[i] == want && (want || new CellRect(i % w - w / 6, i / w - h / 6, w / 3, h / 3).FullyContainedWithin(map.BoundsRect()))) l.Add(i % w + "," + i / w);
                int step = Math.Max(1, l.Count / Math.Max(1, n));
                return string.Join(";", l.Where((c, i) => i % step == 0).Take(n).ToArray());
            };
            return "turn" + turn + " places=" + a.places + " areas=" + turns[turn].green.areas + "|" + some(true) + "|" + some(false);
        }

        // ---- drawing -----------------------------------------------------------------------------------------------------------------

        private static readonly Color GreenFill = new Color(0.10f, 1f, 0.45f, 0.20f), GreenLine = new Color(0.55f, 1f, 0.70f, 0.95f);
        private static readonly Color RedFill = new Color(1f, 0.13f, 0.08f, 0.20f), RedBar = new Color(1f, 0.16f, 0.08f, 0.36f), RedLine = new Color(1f, 0.36f, 0.22f, 0.95f);
        private static readonly Color Casing = new Color(0.03f, 0.03f, 0.03f, 0.75f);
        private static Material greenFillMat, greenLineMat, redFillMat, redBarMat, redLineMat, casingMat;

        private static void Materials()
        {
            if (greenFillMat != null) return;
            greenFillMat = Mat(GreenFill, 3600);
            redFillMat = Mat(RedFill, 3600);
            redBarMat = Mat(RedBar, 3601);          // red differs from green in its pattern too, not only in its colour
            casingMat = Mat(Casing, 3602);
            greenLineMat = Mat(GreenLine, 3604);
            redLineMat = Mat(RedLine, 3605);
        }

        private static Material Mat(Color color, int queue)
        {
            return new Material(ShaderDatabase.MetaOverlay) { name = "RM_LandingGuide", mainTexture = BaseContent.WhiteTex, color = color, renderQueue = queue };
        }

        public static void Draw(int turn)
        {
            if (!On || turns == null || map != Find.CurrentMap) return;
            long t0 = Stopwatch.GetTimestamp();
            DrawNow(turn);
            Spent(ref drawMax, ref drawSum, t0);
            draws++;
        }

        private static void DrawNow(int turn)
        {
            Materials();
            TurnAnswer t = turns[turn];
            // Three pixels of line, at any zoom.
            float cellsPerPixel = 2f * Find.Camera.orthographicSize / Mathf.Max(1, Screen.height);
            int k = 0;
            while (k < Widths.Length - 1 && Widths[k] < 2.6f * cellsPerPixel) k++;
            float y = AltitudeLayer.MetaOverlays.AltitudeFor() - 0.02f;      // under the ghost of the ship
            Put(t.greenFill, greenFillMat, y);
            Put(t.redFill, redFillMat, y + 0.001f);
            Put(t.redBars, redBarMat, y + 0.0015f);
            Put(t.greenCase[k], casingMat, y + 0.002f);
            Put(t.greenLine[k], greenLineMat, y + 0.004f);
            Put(t.redLine[k], redLineMat, y + 0.003f);
        }

        private static void Put(Shape shape, Material mat, float y) { Graphics.DrawMesh(shape.Mesh, Matrix4x4.Translate(new Vector3(0f, y, 0f)), mat, 0); }

        private static void Drop(TurnAnswer[] old)
        {
            if (old == null) return;
            foreach (Shape shape in old.SelectMany(t => t.Shapes)) shape.Drop();
        }
    }
}
