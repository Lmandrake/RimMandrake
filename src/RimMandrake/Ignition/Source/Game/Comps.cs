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

        public override string CompInspectStringExtra()
        {
            return lean <= 0.001f ? "Wind: calm (slack)" : "Wind: toward " + facingDeg.ToString("0") + "°, lean " + lean.ToStringPercent();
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
        /// <summary>Every ember aloft on the current map, drawn each frame from the live flights (plan.md §Embers: "Pool draw
        /// data and batch visible flight instances. Flight, draw and landing share identity"). Each flight draws as a small
        /// hot ember (RM_EmberLook.Of: a warm glow that flickers and cools from orange to deep red) with a faint, warm, short
        /// trail along the path it flew. The drawn point moves every frame: the tick is fractional (DrawTick) and the kernel
        /// carries the last step's drift between its steps (RM_EmberKernel.DrawPositionOf). The user's look of 2026-12-15:
        /// "jerky little glowing dots with white tails that lurch and stutter forward".</summary>
        public static void EmberGlow(Map map, RM_EmberKernel embers, double tick)
        {
            if (embers == null || embers.Flights.Count == 0) return;
            CellRect view = Find.CameraDriver.CurrentViewRect.ExpandedBy(2);
            for (int k = 0; k < Pictures; k++) glowMatrices[k].Clear();
            foreach (EmberFlight fl in embers.Flights.Values)
            {
                EmberSprite s = RM_EmberLook.Of(embers, fl, tick);
                if (!s.Visible || !view.Contains(new IntVec3((int)s.X, 0, (int)s.Z))) continue;
                int level = Level(s.Glow);
                var head = new Vector3((float)s.X, 0f, (float)s.Z);
                var trail = new Vector3((float)s.TrailX, 0f, (float)s.TrailZ);
                if ((head - trail).sqrMagnitude > 0.0004f)
                    AddStreak(glowMatrices[TailPicture], level, trail, head, (float)s.Size * 0.7f, TailAlt);
                float halo = (float)s.Size * HaloScale;
                glowMatrices[HaloPicture].Add(new Drawn(level, Matrix4x4.TRS(new Vector3(head.x, HaloAlt, head.z), Quaternion.identity,
                    new Vector3(halo, 1f, halo))));
                glowMatrices[HeadPicture].Add(new Drawn(level, Matrix4x4.TRS(new Vector3(head.x, HeadAlt, head.z), Quaternion.identity,
                    new Vector3((float)s.Size, 1f, (float)s.Size))));
            }
            // One DrawMesh for each piece, as vanilla draws a mote: an instanced draw of a mote shader showed each ember red
            // and green (live look, Steve2, 2026-12-12).
            for (int k = 0; k < Pictures; k++)
            {
                List<Drawn> all = glowMatrices[k];
                for (int n = 0; n < all.Count; n++) Graphics.DrawMesh(MeshPool.plane10, all[n].Matrix, EmberMat[k][all[n].Level], 0);
            }
        }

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

        private static int Level(double glow) => Mathf.Clamp((int)Math.Round(glow * (Levels - 1)), 0, Levels - 1);

        /// <summary>A streak picture from <paramref name="tail"/> to <paramref name="head"/>: the picture's bright right end
        /// sits at the head, its length is the distance flown (never under <paramref name="minLength"/>; a flight that has
        /// not moved streaks straight down, as a rising spark's tail hangs below it).</summary>
        private static void AddStreak(List<Drawn> into, int level, Vector3 tail, Vector3 head, float width, float alt)
        {
            float dx = head.x - tail.x, dz = head.z - tail.z;
            float len = Mathf.Sqrt(dx * dx + dz * dz);
            float length = Mathf.Max(len, TailMinLength);
            if (len < 0.001f) { dx = 0f; dz = 1f; len = 1f; }
            float angle = Mathf.Atan2(-dz, dx) * Mathf.Rad2Deg;
            Vector3 centre = head - new Vector3(dx / len, 0f, dz / len) * (length * 0.5f);
            centre.y = alt;
            into.Add(new Drawn(level, Matrix4x4.TRS(centre, Quaternion.AngleAxis(angle, Vector3.up), new Vector3(length, 1f, width))));
        }

        private struct Drawn
        {
            public readonly int Level;
            public readonly Matrix4x4 Matrix;
            public Drawn(int level, Matrix4x4 matrix) { Level = level; Matrix = matrix; }
        }

        private const float TailMinLength = 0.06f;
        private const int TailPicture = 0, HaloPicture = 1, HeadPicture = 2, Pictures = 3;
        /// <summary>The halo: the head's picture at HaloScale times its width and HaloShare of its opacity, a soft warm glow
        /// around the ember.</summary>
        private const float HaloScale = 2.6f, HaloShare = 0.22f;
        /// <summary>How many tints of the glow ramp have a material (RM_EmberLook.Colour at Glow = level / (Levels - 1)).</summary>
        private const int Levels = 24;
        /// <summary>The trail's brightness and opacity against the head's: faint.</summary>
        private const float TrailShare = 0.45f;
        private static readonly float TailAlt = AltitudeLayer.MoteOverhead.AltitudeFor() + 0.01f;
        private static readonly float HaloAlt = AltitudeLayer.MoteOverhead.AltitudeFor() + 0.015f;
        private static readonly float HeadAlt = AltitudeLayer.MoteOverhead.AltitudeFor() + 0.02f;
        private static readonly List<Drawn>[] glowMatrices = { new List<Drawn>(), new List<Drawn>(), new List<Drawn>() };
        private static float drawTickShare;
        private static readonly AccessTools.FieldRef<TickManager, float> RealTimeToTickThrough = RealTimeField();
        /// <summary>The pictures of an ember (trail, halo, head) (Textures/Things/Mote/, make_ember_textures.py), each tinted along the glow
        /// ramp, on the post-light alpha shader: the tint is what shows (the old additive glow shader summed a white-yellow
        /// core over bright sand into white), and darkness does not dim an ember. Clamped so bilinear filtering never wraps
        /// bright pixels.</summary>
        private static readonly Material[][] EmberMat =
        {
            Tints("Things/Mote/RM_EmberStreak", TrailShare), Tints("Things/Mote/RM_EmberHead", HaloShare), Tints("Things/Mote/RM_EmberHead", 1f),
        };

        private static Material[] Tints(string path, float share)
        {
            var mats = new Material[Levels];
            for (int i = 0; i < Levels; i++)
            {
                double glow = i / (double)(Levels - 1);
                RM_EmberLook.Colour(glow, out double r, out double g, out double b);
                float a = Mathf.Clamp01((float)glow * 1.8f) * share;
                mats[i] = MaterialPool.MatFrom(path, ShaderDatabase.TransparentPostLight, new Color((float)r, (float)g, (float)b, a));
            }
            return mats;
        }

        private static AccessTools.FieldRef<TickManager, float> RealTimeField()
        {
            try { return AccessTools.FieldRefAccess<TickManager, float>("realTimeToTickThrough"); }
            catch (Exception e)
            {
                Log.Warning("[Ignition] embers draw on whole ticks: TickManager.realTimeToTickThrough not found (" + e.Message + ")");
                return null;
            }
        }

        static RM_IgnitionDraw()
        {
            foreach (Material[] mats in EmberMat)
                foreach (Material m in mats)
                    if (m?.mainTexture != null) m.mainTexture.wrapMode = TextureWrapMode.Clamp;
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
