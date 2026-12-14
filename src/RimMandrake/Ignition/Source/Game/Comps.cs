// The comps the runtime surface names. Stored fields are generated (Generated/RM_SurfaceFields.g.cs); behaviour is here.
using System;
using System.Collections.Generic;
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
        /// data and batch visible flight instances. Flight, draw and landing share identity"). Each flight is a bit of fire:
        /// a round glowing head (white-yellow core, orange halo) at its true position and height, a glowing orange tail
        /// stretched back along the path it flew in the last <see cref="TailTicks"/> ticks, and a grey smoke streamer behind
        /// that, so the direction and speed of the ember read at a glance (the user's look of 2026-12-12: embers read as
        /// green grass seeds; make them "bits of fire with smoke streamers"). One pooled matrix list per picture, drawn
        /// one Graphics.DrawMesh each.</summary>
        public static void EmberGlow(Map map, RM_EmberKernel embers, int t, Func<IntVec3, WindSample> windAt)
        {
            if (embers == null || embers.Flights.Count == 0) return;
            if (map?.skyManager != null) SetEmberSmokeBrightness(map.skyManager.CurSkyGlow);
            CellRect view = Find.CameraDriver.CurrentViewRect.ExpandedBy(2);
            for (int k = 0; k < Pictures; k++) glowMatrices[k].Clear();
            foreach (EmberFlight fl in embers.Flights.Values)
            {
                EmberPosition p = embers.PositionOf(fl, t);
                if (!view.Contains(new IntVec3((int)p.X, 0, (int)p.Y))) continue;
                Vector3 headAt = DrawPoint(p);
                // The tail and the smoke trail along the path flown, the wind drift of those ticks included (TrailPosition: two
                // PositionOf points differ by the scatter only, which drew tails pointing any way under a gale).
                WindSample over = windAt(new IntVec3((int)Math.Round(p.X), 0, (int)Math.Round(p.Y)));
                Vector3 tailAt = DrawPoint(embers.TrailPosition(fl, t, TailTicks, over));
                Vector3 smokeAt = DrawPoint(embers.TrailPosition(fl, t, SmokeTicks, over));
                // Measure how far the spark actually flew from its launch cell so newly launched sparks never poke a
                // long straight tail backwards upwind across their flame, grass or caption (walk_look_arrival_1, St 1 & 2).
                Vector3 launchAt = DrawPoint(embers.TrailPosition(fl, t, Math.Max(0, t - fl.LaunchedTick), over));
                float flown = Vector3.Distance(headAt, launchAt);
                float maxTail = Mathf.Clamp(flown * 0.50f, TailMinLength, 0.34f);
                float maxSmoke = Mathf.Clamp(0.42f + flown * 0.65f, 0.42f, 0.66f);
                // Separate co-launched embers gently within a cell and lift slightly upward/downwind so sparks rise
                // cleanly above active flames rather than sitting over or under a flame body.
                uint h = unchecked((uint)fl.Serial * 2654435761u);
                float jx = (((h & 0xFFu) / 255f) - 0.5f) * 0.22f;
                float jz = 0.04f + ((((h >> 8) & 0xFFu) / 255f) * 0.14f);
                var sep = new Vector3(jx, 0f, jz);
                Vector3 fallbackDir = new Vector3(0f, 0f, 1f);
                if (over.Strength > 0.05)
                {
                    Vector3 flow = new Vector3((float)(over.Vx / over.Strength), 0f, (float)(over.Vy / over.Strength) + 0.55f);
                    float flowMag = flow.magnitude;
                    if (flowMag > 0.001f)
                    {
                        Vector3 flowDir = flow / flowMag;
                        fallbackDir = flowDir;
                        sep += flowDir * 0.08f;
                        headAt += sep;
                        tailAt += sep;
                        smokeAt += sep;
                        tailAt = Vector3.Lerp(tailAt, headAt - flowDir * maxTail, 0.70f);
                        smokeAt = Vector3.Lerp(smokeAt, headAt - flowDir * maxSmoke, 0.80f);
                    }
                    else
                    {
                        headAt += sep;
                        tailAt += sep;
                        smokeAt += sep;
                    }
                }
                else
                {
                    headAt += sep;
                    tailAt += sep;
                    smokeAt += sep;
                }
                // Keep every rising ember clear of its source flame and any adjacent active flame sprite so ember dots
                // rise above flames instead of pasting over or sitting under a flame (walk_look_arrival_1, St 1 & 2).
                Vector3 cleared = ClearActiveFlames(map, headAt, fl.Source);
                float liftDelta = cleared.z - headAt.z;
                if (liftDelta > 0f)
                {
                    headAt.z += liftDelta;
                    tailAt.z += liftDelta;
                    smokeAt.z += liftDelta;
                }
                // Bound trailing endpoints and guarantee a readable short wispy smoke trail behind every rising spark.
                Vector3 tailVec = headAt - tailAt;
                if (tailVec.magnitude > maxTail) tailAt = headAt - tailVec.normalized * maxTail;
                Vector3 smokeVec = headAt - smokeAt;
                float smokeLen = smokeVec.magnitude;
                if (smokeLen < 0.42f) smokeAt = headAt - (smokeLen > 0.001f ? smokeVec / smokeLen : fallbackDir) * 0.42f;
                else if (smokeLen > maxSmoke) smokeAt = headAt - (smokeVec / smokeLen) * maxSmoke;
                AddStreak(glowMatrices[SmokePicture], smokeAt, headAt, SmokeWidth, SmokeMinLength, SmokeAlt);
                AddStreak(glowMatrices[TailPicture], tailAt, headAt, TailWidth, TailMinLength, TailAlt);
                glowMatrices[HeadPicture].Add(Matrix4x4.TRS(new Vector3(headAt.x, HeadAlt, headAt.z), Quaternion.identity,
                    new Vector3(HeadSize, 1f, HeadSize)));
            }
            // One DrawMesh for each piece, as vanilla draws a mote: the glow shader (MoteGlow) has no GPU-instancing variant,
            // and an instanced draw of it showed each ember red and green (live look, Steve2, 2026-12-12).
            for (int k = 0; k < Pictures; k++)
            {
                List<Matrix4x4> all = glowMatrices[k];
                for (int n = 0; n < all.Count; n++) Graphics.DrawMesh(MeshPool.plane10, all[n], EmberMat[k], 0);
            }
        }

        /// <summary>Where a flight point draws: its cell centre, lifted above the flame tip by BaseLift plus its height.</summary>
        private static Vector3 DrawPoint(EmberPosition p) =>
            new Vector3((float)p.X + 0.5f, 0f, (float)p.Y + 0.5f + BaseLift + (float)p.Height * HeightToScreen);

        /// <summary>Nudge a rising ember head clear of its source flame and any adjacent burning cell's flame body so no
        /// glowing ember dot looks pasted over or stuck underneath an active teardrop flame.</summary>
        private static Vector3 ClearActiveFlames(Map map, Vector3 head, Cell2 source)
        {
            if (Mathf.Abs(head.x - (source.X + 0.5f)) < 0.45f && head.z < source.Y + 0.88f)
                head.z = source.Y + 0.88f;
            RM_IgnitionMapComponent comp = RM_IgnitionMapComponent.Of(map);
            bool[] active = comp?.fireNow;
            if (active == null) return head;
            int gx = Mathf.FloorToInt(head.x), gz = Mathf.FloorToInt(head.z);
            for (int dz = -1; dz <= 1; dz++)
                for (int dx = -1; dx <= 1; dx++)
                {
                    int cx = gx + dx, cz = gz + dz;
                    if (!comp.InBounds(cx, cz) || !active[comp.Idx(cx, cz)]) continue;
                    if (Mathf.Abs(head.x - (cx + 0.5f)) < 0.36f && head.z > cz + 0.10f && head.z < cz + 0.88f)
                        head.z = cz + 0.90f;
                }
            return head;
        }

        /// <summary>A streak picture from <paramref name="tail"/> to <paramref name="head"/>: the picture's bright right end
        /// sits at the head, its length is the distance flown (never under <paramref name="minLength"/>; a flight that has
        /// not moved streaks straight down, as a rising spark's tail hangs below it).</summary>
        private static void AddStreak(List<Matrix4x4> into, Vector3 tail, Vector3 head, float width, float minLength, float alt)
        {
            float dx = head.x - tail.x, dz = head.z - tail.z;
            float len = Mathf.Sqrt(dx * dx + dz * dz);
            float length = Mathf.Max(len, minLength);
            if (len < 0.001f) { dx = 0f; dz = 1f; len = 1f; }
            float angle = Mathf.Atan2(-dz, dx) * Mathf.Rad2Deg;
            Vector3 centre = head - new Vector3(dx / len, 0f, dz / len) * (length * 0.5f);
            centre.y = alt;
            into.Add(Matrix4x4.TRS(centre, Quaternion.AngleAxis(angle, Vector3.up), new Vector3(length, 1f, width)));
        }

        /// <summary>How far up the screen an ember starts above its flame tip and rises per unit of flight height.</summary>
        private const float BaseLift = 0.34f;
        private const float HeightToScreen = 0.50f;
        private const float EmberSmokeNightBrightness = 0.72f;
        private const int TailTicks = 10, SmokeTicks = 36;
        private const float HeadSize = 0.24f, TailWidth = 0.14f, SmokeWidth = 0.36f, TailMinLength = 0.14f, SmokeMinLength = 0.24f;
        private const int SmokePicture = 0, TailPicture = 1, HeadPicture = 2, Pictures = 3;
        private static readonly float SmokeAlt = AltitudeLayer.MoteOverhead.AltitudeFor();
        private static readonly float TailAlt = AltitudeLayer.MoteOverhead.AltitudeFor() + 0.01f;
        private static readonly float HeadAlt = AltitudeLayer.MoteOverhead.AltitudeFor() + 0.02f;
        private static readonly List<Matrix4x4>[] glowMatrices = { new List<Matrix4x4>(), new List<Matrix4x4>(), new List<Matrix4x4>() };
        private static float emberSmokeBrightness = 1f;
        /// <summary>The three pictures of an ember (Textures/Things/Mote/, make_ember_textures.py): smoke on the post-light
        /// alpha shader so grey streamers stay readable over firelight and dawn soil without tinting orange, dimmed only by
        /// sky glow; tail and head on the glow shader. Clamped so bilinear filtering never wraps bright pixels.</summary>
        private static readonly Material[] EmberMat =
        {
            new Material(MaterialPool.MatFrom("Things/Mote/RM_EmberSmoke", ShaderDatabase.TransparentPostLight, Color.white)),
            MaterialPool.MatFrom("Things/Mote/RM_EmberStreak", ShaderDatabase.MoteGlow, Color.white),
            MaterialPool.MatFrom("Things/Mote/RM_EmberHead", ShaderDatabase.MoteGlow, Color.white),
        };

        /// <summary>Dim the ember smoke streamers gently at night while keeping a fire-lit brightness floor
        /// (EmberSmokeNightBrightness) so wispy smoke trails behind glowing sparks stay readable over dawn firelight.</summary>
        public static void SetEmberSmokeBrightness(float skyGlow)
        {
            float b = Mathf.Lerp(EmberSmokeNightBrightness, 1f, Mathf.Clamp01(skyGlow));
            if (Mathf.Abs(b - emberSmokeBrightness) < 0.01f) return;
            emberSmokeBrightness = b;
            if (EmberMat[SmokePicture] != null) EmberMat[SmokePicture].color = new Color(b, b, b, 1f);
        }

        static RM_IgnitionDraw()
        {
            for (int k = 0; k < EmberMat.Length; k++)
            {
                if (EmberMat[k]?.mainTexture != null) EmberMat[k].mainTexture.wrapMode = TextureWrapMode.Clamp;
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
