// The comps the runtime surface names. Stored fields are generated (Generated/RM_SurfaceFields.g.cs); behaviour is here.
using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    // ---------------------------------------------------------------- wind readers: sock, vane, turbine, spray
    public class CompProperties_WindReader : CompProperties
    {
        public float tailLength = 0.9f;
        public float tailWidth = 0.28f;
        public Color tailColor = new Color(0.95f, 0.45f, 0.15f);
        public Vector3 pivotOffset = new Vector3(0f, 0f, 0.35f);
        public bool drawTail = true;
        /// <summary>What this reader is seen to do in a calm: Slack (cloth), Vane (metal), Still (anything else).</summary>
        public string calmLook = "Still";

        public CompProperties_WindReader() { compClass = typeof(RM_CompWindReader); }
    }

    /// <summary>Reads the public Wind contract at its cell: faces the way the air moves, leans with strength, slack in calm.</summary>
    public partial class RM_CompWindReader : ThingComp
    {
        public CompProperties_WindReader Props => (CompProperties_WindReader)props;

        public override void CompTick()
        {
            if (!parent.Spawned || !parent.IsHashIntervalTick(RM_IgnitionMapComponent.WindStepTicks)) return;
            Refresh();
        }

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            if (!respawningAfterLoad) Refresh();
        }

        public void Refresh()
        {
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(parent.Map);
            if (m == null || m.cellWindX == null) return;
            WindSample w = m.WindAt(parent.Position);
            facingDeg = (float)RM_WindReaderRule.Facing(facingDeg, w);
            lean = (float)RM_WindReaderRule.Lean(w.Strength);
        }

        public override void PostDraw()
        {
            base.PostDraw();
            if (!Props.drawTail) return;
            // placeholder art: a tail quad pointing along the flow, its length the lean (art owed through `art install`)
            float len = Props.tailLength * (0.15f + 0.85f * lean);
            Vector3 dir = new Vector3(Mathf.Cos(facingDeg * Mathf.Deg2Rad), 0f, Mathf.Sin(facingDeg * Mathf.Deg2Rad));
            Vector3 pivot = parent.DrawPos + Props.pivotOffset;
            pivot.y = AltitudeLayer.MoteOverhead.AltitudeFor();
            Vector3 centre = pivot + dir * (len * 0.5f);
            Quaternion rot = Quaternion.AngleAxis(-facingDeg + 90f, Vector3.up);
            Matrix4x4 m = Matrix4x4.TRS(centre, rot, new Vector3(Props.tailWidth, 1f, len));
            Graphics.DrawMesh(MeshPool.plane10, m, SolidColorMaterials.SimpleSolidColorMaterial(Props.tailColor), 0);
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref facingDeg, "facingDeg");
            Scribe_Values.Look(ref lean, "lean");
        }

        // ONE_CLICK_KEYS: RM_Ignition_Pane_Wind_*, RM_Ignition_Point_*
        public override string CompInspectStringExtra()
        {
            string look = RM_WindReaderRule.PaneState(lean);
            if (look == "Calm") return ("RM_Ignition_Pane_Wind_Calm_" + Props.calmLook).Translate().Resolve();
            return ("RM_Ignition_Pane_Wind_" + look).Translate(TowardWord()).Resolve();
        }

        private string TowardWord() => ("RM_Ignition_Point_" + RM_WindReaderRule.PointName(facingDeg)).Translate().Resolve();

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            foreach (StatDrawEntry e in base.SpecialDisplayStats() ?? new List<StatDrawEntry>()) yield return e;
            if (RM_WindReaderRule.PaneState(lean) == "Calm")
            {
                yield return RM_PaneText.Row(parent, "RM_Ignition_Wind_Strength_Label".Translate(), "RM_Ignition_Wind_StrengthCalm_Value".Translate(),
                    "RM_Ignition_Wind_Strength_Report".Translate(), 1);
                yield break;
            }
            yield return RM_PaneText.Row(parent, "RM_Ignition_Wind_Toward_Label".Translate(),
                "RM_Ignition_Wind_Toward_Value".Translate(TowardWord(), facingDeg.ToString("0")), "RM_Ignition_Wind_Toward_Report".Translate(), 0);
            yield return RM_PaneText.Row(parent, "RM_Ignition_Wind_Strength_Label".Translate(), lean.ToStringPercent(),
                "RM_Ignition_Wind_Strength_Report".Translate(), 1);
        }
    }

    // ---------------------------------------------------------------- room ports: chimney, smoke hole
    public class CompProperties_RoomVent : CompProperties
    {
        public float share = 0.6f;
        public CompProperties_RoomVent() { compClass = typeof(RM_CompRoomVent); }
    }

    /// <summary>A roof port of the room it stands in (AirWave): the room store exchanges with outdoor air through it.</summary>
    public class RM_CompRoomVent : ThingComp
    {
        public double Share => Math.Max(0f, ((CompProperties_RoomVent)props).share) * Math.Max(0f, RM_IgnitionSettings.ventilationScale);
    }

    // ---------------------------------------------------------------- pawn watches (added to every race by RM_IgnitionDefInjector)
    public class CompProperties_BreathingWatch : CompProperties
    {
        public CompProperties_BreathingWatch() { compClass = typeof(RM_CompBreathingWatch); }
    }

    public partial class RM_CompBreathingWatch : ThingComp
    {
        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref dose, "dose");
            Scribe_Values.Look(ref eyeIrritant, "eyeIrritant");
            Scribe_Values.Look(ref warnedTick, "warnedTick", -1);
            Scribe_Values.Look(ref episodeOpen, "episodeOpen");
            Scribe_Values.Look(ref lastStage, "lastStage");
            Scribe_Values.Look(ref collapseTick, "collapseTick", -1);
            Scribe_Values.Look(ref lastAvoidTick, "lastAvoidTick", -1);
            Scribe_Values.Look(ref gasDose, "gasDose");
            Scribe_Values.Look(ref warned, "warned");
            Scribe_Values.Look(ref deathCounted, "deathCounted");
        }
    }

    public class CompProperties_ShotWatch : CompProperties
    {
        public CompProperties_ShotWatch() { compClass = typeof(RM_CompShotWatch); }
    }

    public partial class RM_CompShotWatch : ThingComp
    {
    }

    public class CompProperties_HeatExposure : CompProperties
    {
        public CompProperties_HeatExposure() { compClass = typeof(RM_CompHeatExposure); }
    }

    public partial class RM_CompHeatExposure : ThingComp
    {
    }

    // ---------------------------------------------------------------- fan, ash mound, push consumer
    public class CompProperties_GasFan : CompProperties
    {
        public float strength = 5f;
        public float radius = 9f;
        public CompProperties_GasFan() { compClass = typeof(RM_CompGasFan); }
    }

    public partial class RM_CompGasFan : ThingComp
    {
    }

    public class CompProperties_PushConsumer : CompProperties
    {
        public CompProperties_PushConsumer() { compClass = typeof(RM_CompPushConsumer); }
    }

    public partial class RM_CompPushConsumer : ThingComp
    {
        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref received, "received");
        }
    }

    // ---------------------------------------------------------------- defs added at startup
    [StaticConstructorOnStartup]
    public static class RM_IgnitionDefInjector
    {
        static RM_IgnitionDefInjector()
        {
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.race != null)
                {
                    AddOnce(d, new CompProperties_BreathingWatch());
                    AddOnce(d, new CompProperties_ShotWatch());
                    AddOnce(d, new CompProperties_HeatExposure());
                }
                else if (d.building?.turretGunDef != null)
                {
                    AddOnce(d, new CompProperties_ShotWatch());
                }
            }
            ThingDef turbine = DefDatabase<ThingDef>.GetNamedSilentFail("WindTurbine");
            if (turbine != null) AddOnce(turbine, new CompProperties_WindReader { drawTail = true, tailLength = 1.6f, tailWidth = 0.18f, tailColor = new Color(0.55f, 0.55f, 0.6f) });
        }

        private static void AddOnce(ThingDef d, CompProperties p)
        {
            if (d.comps == null) d.comps = new List<CompProperties>();
            foreach (CompProperties c in d.comps) if (c.compClass == p.compClass) return;
            d.comps.Add(p);
        }
    }

    // ---------------------------------------------------------------- draw helpers (placeholder art; art owed)
    [StaticConstructorOnStartup]
    public static class RM_IgnitionDraw
    {
        /// <summary>Every ember on the current map, drawn each frame in the look he approved (11:00 AM PST 2026-12-15:
        /// "Those are superb!"; specification src/RimMandrake/Ignition/ember_mockup.py; RM_EmberShow makes the pieces): an
        /// orange body with a yellow-white core and a soft glow, a streak along the last tenth of a second of its path, a pale
        /// smoke trail on most, a glow on the ground where one touched down and a flare where it lit. The tick is fractional
        /// (DrawTick), so every piece moves every frame. Glowing pieces draw after the light (darkness does not dim them);
        /// the smoke is lit like smoke.</summary>
        public static void EmberGlow(Map map, RM_EmberKernel embers, RM_EmberShow show, double tick)
        {
            if (show == null) return;
            pieces.Clear();
            CellRect view = Find.CameraDriver.CurrentViewRect.ExpandedBy(3);
            // a piece is drawn only inside the view (below); an ember whose head lies more than a trail's length outside
            // it makes no pieces at all (fire cost, 2026-12-18: 7 ms a frame for the whole map's embers at 3,600 fires)
            // A long front in view flies many hundreds of embers at once, five to nine quads each: 5,900 quads a frame
            // with 450 flames in view (review 021, N2, measured 2026-12-19). Past EmberTrailsMax in view the pale smoke
            // trails are left out; past EmberMax only that many are drawn.
            int crowd = RM_IgnitionProf.NoFix ? 0 : show.InViewLast;
            show.SkipSmoke = crowd > EmberTrailsMax;
            show.KeepOf1024 = crowd > EmberMax ? Mathf.Max(64, 1024 * EmberMax / crowd) : 1024;
            if (RM_IgnitionProf.NoFix) show.Frame(embers, tick, pieces);
            else show.Frame(embers, tick, pieces, view.minX - EmberCullMargin, view.minZ - EmberCullMargin, view.maxX + 1 + EmberCullMargin, view.maxZ + 1 + EmberCullMargin);
            LastPieces = pieces.Count; LastDrawn = 0;
            if (pieces.Count == 0) return;
            for (int n = 0; n < pieces.Count; n++)
            {
                EmberPiece p = pieces[n];
                if (p.Alpha <= 0.004 || !view.Contains(new IntVec3((int)p.X, 0, (int)p.Z))) continue;
                LastDrawn++;
                Material mat = MaterialFor(p);
                float alt = Alt[(int)p.Kind];
                Matrix4x4 m;
                if (p.Kind == EmberPieceKind.Streak || p.Kind == EmberPieceKind.Smoke)
                {
                    float dx = (float)(p.X - p.X2), dz = (float)(p.Z - p.Z2);
                    float len = Mathf.Sqrt(dx * dx + dz * dz);
                    if (len < 0.001f) continue;
                    // a smoke segment is a soft blob from tail to head, its ends rounded by its width
                    float length = p.Kind == EmberPieceKind.Smoke ? len + (float)p.Width : len;
                    float angle = Mathf.Atan2(-dz, dx) * Mathf.Rad2Deg;
                    var centre = new Vector3((float)(p.X + p.X2) * 0.5f, alt, (float)(p.Z + p.Z2) * 0.5f);
                    m = Matrix4x4.TRS(centre, Quaternion.AngleAxis(angle, Vector3.up), new Vector3(length, 1f, (float)p.Width));
                }
                else
                {
                    float w = (float)p.Width;
                    m = Matrix4x4.TRS(new Vector3((float)p.X, alt, (float)p.Z), Quaternion.identity, new Vector3(w, 1f, w));
                }
                Graphics.DrawMesh(MeshPool.plane10, m, mat, 0);
            }
        }

        private static readonly List<EmberPiece> pieces = new List<EmberPiece>();
        /// <summary>Dev read-out: pieces made and pieces drawn in the last frame.</summary>
        public static int LastPieces, LastDrawn;
        private const double EmberCullMargin = 12.0;
        public const int EmberTrailsMax = 400, EmberMax = 800;

        /// <summary>The fractional game tick of this frame: the whole tick plus the share of the next tick the tick manager
        /// has already run through in real time (TickManager.realTimeToTickThrough lies in (-time per tick, 0] after its
        /// update). Held while paused. Without it every frame inside one tick drew the same point.</summary>
        public static double DrawTick()
        {
            TickManager tm = Find.TickManager;
            float mult = tm.TickRateMultiplier;
            if (!tm.Paused && mult > 0f && RealTimeToTickThrough != null)
                drawTickShare = Mathf.Clamp01(1f + RealTimeToTickThrough(tm) * 60f * mult);
            return tm.TicksGame + drawTickShare;
        }

        /// <summary>Opacity steps of a piece's material (and of its colour for a body, which cools from hot to deep
        /// orange): enough that a fading ember never steps visibly.</summary>
        private const int AlphaLevels = 32, ColourLevels = 8;
        private static readonly Dictionary<int, Material> mats = new Dictionary<int, Material>();

        private static Material MaterialFor(EmberPiece p)
        {
            int a = Mathf.Clamp(Mathf.RoundToInt((float)p.Alpha * (AlphaLevels - 1)), 0, AlphaLevels - 1);
            // a body's colour runs from its cool orange (red 240) to its hot orange (red 255): its colour step
            int c = p.Kind == EmberPieceKind.Body || p.Kind == EmberPieceKind.Streak || p.Kind == EmberPieceKind.GroundBody
                ? Mathf.Clamp(Mathf.RoundToInt((float)((p.R * 255.0 - 240.0) / 15.0) * (ColourLevels - 1)), 0, ColourLevels - 1) : 0;
            int key = ((int)p.Kind * ColourLevels + c) * AlphaLevels + a;
            if (mats.TryGetValue(key, out Material mat)) return mat;
            float alpha = a / (float)(AlphaLevels - 1);
            Color colour;
            Shader shader;
            Texture2D tex = p.Kind == EmberPieceKind.Streak ? StreakTex : DotTex;
            if (p.Kind == EmberPieceKind.Halo || p.Kind == EmberPieceKind.GroundHalo || p.Kind == EmberPieceKind.Flare)
            {
                // additive light: the colour times the amount (the mock-up's HALO * amount added to the ground)
                shader = ShaderDatabase.MoteGlow;
                colour = new Color((float)p.R * alpha, (float)p.G * alpha, (float)p.B * alpha, alpha);
            }
            else if (p.Kind == EmberPieceKind.Smoke)
            {
                shader = ShaderDatabase.Transparent;
                colour = new Color((float)p.R, (float)p.G, (float)p.B, alpha);
            }
            else
            {
                shader = ShaderDatabase.TransparentPostLight;
                double r = p.Kind == EmberPieceKind.Core || p.Kind == EmberPieceKind.GroundCore ? p.R : (240.0 + 15.0 * c / (ColourLevels - 1)) / 255.0;
                double g = p.Kind == EmberPieceKind.Core || p.Kind == EmberPieceKind.GroundCore ? p.G : (105.0 + 45.0 * c / (ColourLevels - 1)) / 255.0;
                double b = p.Kind == EmberPieceKind.Core || p.Kind == EmberPieceKind.GroundCore ? p.B : (18.0 + 12.0 * c / (ColourLevels - 1)) / 255.0;
                colour = new Color((float)r, (float)g, (float)b, alpha);
            }
            mat = MaterialPool.MatFrom(new MaterialRequest(tex, shader, colour));
            mats[key] = mat;
            return mat;
        }

        /// <summary>Altitude of each piece kind (EmberPieceKind order): smoke lowest, then the streak, the glow, the body and
        /// the core on top; ground pieces just above the ground layer of motes.</summary>
        private static readonly float[] Alt =
        {
            AltitudeLayer.MoteOverhead.AltitudeFor() + 0.005f,   // Smoke
            AltitudeLayer.MoteOverhead.AltitudeFor() + 0.010f,   // Streak
            AltitudeLayer.MoteOverhead.AltitudeFor() + 0.015f,   // Halo
            AltitudeLayer.MoteOverhead.AltitudeFor() + 0.020f,   // Body
            AltitudeLayer.MoteOverhead.AltitudeFor() + 0.025f,   // Core
            AltitudeLayer.MoteLow.AltitudeFor() + 0.005f,        // GroundHalo
            AltitudeLayer.MoteLow.AltitudeFor() + 0.010f,        // GroundBody
            AltitudeLayer.MoteLow.AltitudeFor() + 0.015f,        // GroundCore
            AltitudeLayer.MoteOverhead.AltitudeFor() + 0.012f,   // Flare
        };

        /// <summary>The two pictures, made at startup (no art file): a white round gaussian dot whose opacity reaches zero at
        /// its edge (3 sigma), and a white streak, a gaussian across its width whose opacity rises from its tail (left) to
        /// its head (right). The tint gives every colour.</summary>
        private static readonly Texture2D DotTex = MakeDot(64);
        private static readonly Texture2D StreakTex = MakeStreak(128, 32);

        private static Texture2D MakeDot(int n)
        {
            var tex = new Texture2D(n, n, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            float c = (n - 1) / 2f, sigma = n / 6f;
            var px = new Color[n * n];
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float d2 = (x - c) * (x - c) + (y - c) * (y - c);
                    float a = Mathf.Exp(-d2 / (2f * sigma * sigma));
                    if (a < 0.012f) a = 0f;
                    px[y * n + x] = new Color(1f, 1f, 1f, a);
                }
            tex.SetPixels(px);
            tex.Apply(false, true);
            return tex;
        }

        private static Texture2D MakeStreak(int w, int h)
        {
            var tex = new Texture2D(w, h, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            float c = (h - 1) / 2f, sigma = h / 6f;
            var px = new Color[w * h];
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    float q = x / (float)(w - 1);                    // 0 tail .. 1 head
                    float along = q * q * q * Mathf.Clamp01((1f - q) * 12f + 0.35f);
                    float across = Mathf.Exp(-(y - c) * (y - c) / (2f * sigma * sigma));
                    float a = along * across;
                    if (a < 0.012f || x == 0 || x == w - 1) a = 0f;
                    px[y * w + x] = new Color(1f, 1f, 1f, a);
                }
            tex.SetPixels(px);
            tex.Apply(false, true);
            return tex;
        }

        private static float drawTickShare;
        private static readonly AccessTools.FieldRef<TickManager, float> RealTimeToTickThrough = RealTimeField();

        private static AccessTools.FieldRef<TickManager, float> RealTimeField()
        {
            try { return AccessTools.FieldRefAccess<TickManager, float>("realTimeToTickThrough"); }
            catch (Exception e)
            {
                Log.Warning("[Ignition] embers draw on whole ticks: TickManager.realTimeToTickThrough not found (" + e.Message + ")");
                return null;
            }
        }

        /// <summary>A fire-weather column (placeholder art: rising dark smoke over the centre, sized by strength).</summary>
        public static void Column(Map map, double x, double z, double strength)
        {
            float size = Mathf.Clamp((float)(1.0 + strength / 8.0), 1f, 6f);
            for (int k = 0; k < 3; k++)
            {
                var v = new Vector3((float)x + 0.5f, 0f, (float)z + 0.5f + k * size * 0.6f);
                if (!v.ToIntVec3().InBounds(map) || !v.ShouldSpawnMotesAt(map)) continue;
                FleckMaker.ThrowSmoke(v, map, size);
            }
        }
    }
}
