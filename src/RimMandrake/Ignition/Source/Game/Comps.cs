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

    public class CompProperties_AshMound : CompProperties
    {
        public CompProperties_AshMound() { compClass = typeof(RM_CompAshMound); }
    }

    /// <summary>The visible mound over loose supplies buried in ash (bar ash). The buried stacks are despawned into the
    /// mound's own holder, so each keeps its identity, count and condition and stops deteriorating; Recover puts exactly
    /// those things back on the cell once.</summary>
    public partial class RM_CompAshMound : ThingComp, IThingHolder
    {
        private ThingOwner<Thing> payload;

        public ThingOwner GetDirectlyHeldThings() => payload ?? (payload = new ThingOwner<Thing>(this));

        public void GetChildHolders(List<IThingHolder> outChildren) =>
            ThingOwnerUtility.AppendThingHoldersFromThings(outChildren, GetDirectlyHeldThings());

        public int PayloadCount => payload?.Count ?? 0;

        /// <summary>Bury one loose stack under this mound. A stack the holder refuses stays where it lay.</summary>
        public bool Bury(Thing t)
        {
            Map map = parent.Map;
            IntVec3 cell = t.Position;
            if (t.Spawned) t.DeSpawn();
            if (!GetDirectlyHeldThings().TryAdd(t, canMergeWithExistingStacks: false))
            {
                if (!t.Destroyed && !t.Spawned && map != null) GenSpawn.Spawn(t, cell, map);
                return false;
            }
            payloadIds.Add(t.ThingID);
            return true;
        }

        /// <summary>The ash is off: put each buried thing back on the mound's cell as itself, then the mound goes.</summary>
        public void Recover()
        {
            Map map = parent.Map;
            IntVec3 cell = parent.Position;
            if (map != null && payload != null)
                foreach (Thing t in new List<Thing>(payload))
                {
                    payload.Remove(t);
                    GenSpawn.Spawn(t, cell, map);
                }
            payloadIds.Clear();
            if (!parent.Destroyed) parent.Destroy();
        }

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            RM_IgnitionMapComponent.Of(parent.Map)?.NoteMound(this);
        }

        public override void PostDestroy(DestroyMode mode, Map previousMap)
        {
            base.PostDestroy(mode, previousMap);
            // destroyed by anything other than Recover (a dev tool, a map edit): never lose the supplies
            if (payload != null && payload.Count > 0 && previousMap != null)
                payload.TryDropAll(parent.Position, previousMap, ThingPlaceMode.Near);
            payloadIds.Clear();
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Collections.Look(ref payloadIds, "payloadIds", LookMode.Value);
            Scribe_Values.Look(ref depth, "depth");
            Scribe_Deep.Look(ref payload, "payload", this);
            if (payloadIds == null) payloadIds = new List<string>();
            if (Scribe.mode == LoadSaveMode.PostLoadInit && payload == null) payload = new ThingOwner<Thing>(this);
        }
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
            if (turbine != null) AddOnce(turbine, new CompProperties_WindReader { drawTail = false });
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
        public static void Ember(Map map, EmberPosition p)
        {
            if (Find.TickManager.TicksGame % 3 != 0) return;
            var v = new Vector3((float)p.X + 0.5f, 0f, (float)p.Y + 0.5f + (float)p.Height * 0.15f);
            if (!v.ToIntVec3().InBounds(map) || !v.ShouldSpawnMotesAt(map)) return;
            FleckMaker.ThrowMicroSparks(v, map);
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
