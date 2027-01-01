using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using System.Text;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>
    /// A creature that holds itself up (gas in the air, its own lightness in water, open space). It is drawn slowly bobbing and
    /// drifting over a soft shadow that stays on the ground. This one line on the race is all that a creature needs:
    ///   &lt;li Class="RimMandrake.CreatureBehaviors.RM_FloatExtension"&gt;&lt;medium&gt;Air&lt;/medium&gt;&lt;/li&gt;
    /// The measures are for a creature drawn one cell wide; RM_FloatMotionMath.cs scales them. A measure left out takes the
    /// medium's own (RM_FloatTuning.Default). Which creatures float: design/RimMandrake/floating_creatures.md.
    /// </summary>
    public class RM_FloatExtension : DefModExtension
    {
        public RM_FloatMedium medium = RM_FloatMedium.Air;
        /// <summary>Cells over the ground.</summary>
        public float height = -1f;
        /// <summary>Cells up and down, each way.</summary>
        public float bob = -1f;
        /// <summary>Cells to each side.</summary>
        public float wander = -1f;
        /// <summary>Degrees each way.</summary>
        public float tilt = -1f;
        /// <summary>Seconds of one bob at normal speed.</summary>
        public float period = -1f;
        /// <summary>Darkness of the shadow, 0 to 1. 0: none.</summary>
        public float shadow = -1f;

        [Unsaved] private RM_FloatTuning tuning;
        /// <summary>See RM_Floating.SetSettler.</summary>
        [Unsaved] internal Func<Pawn, float> settler;

        public RM_FloatTuning Tuning
        {
            get
            {
                if (tuning != null) return tuning;
                RM_FloatTuning t = RM_FloatTuning.Default(medium);
                if (height >= 0f) t.height = height;
                if (bob >= 0f) t.bob = bob;
                if (wander >= 0f) t.wander = wander;
                if (tilt >= 0f) t.tilt = tilt;
                if (period > 0f) t.period = period;
                if (shadow >= 0f) t.shadow = shadow;
                return tuning = t;
            }
        }

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            if (period == 0f) yield return "RM_FloatExtension: period is 0; leave it out or give seconds.";
        }
    }

    /// <summary>On a MapGeneratorDef or a BiomeDef: the whole map lies under water, so a water floater floats on its dry-looking
    /// terrain too. The mod that owns the map declares it (Deep Diving's sea floors).</summary>
    public class RM_UnderwaterMapExtension : DefModExtension
    {
    }

    /// <summary>
    /// The game side of floating. One place moves the body: Pawn_DrawTracker.DrawPos, where the game adds its own lift for a pawn
    /// in flight. Selection brackets, the name, the health bar, the click and the drag box all read it, so they follow. Cell,
    /// path, targeting and the save never do. The height order of South Draws Front is that getter's y, which is not touched.
    /// DrawPos is also read by the game's parallel draw jobs: nothing here writes a shared list, and a creature's state is a
    /// value of the present tick, whoever computes it.
    /// </summary>
    [StaticConstructorOnStartup]
    public static class RM_Floating
    {
        private sealed class State
        {
            public volatile int tick = -1;
            public float strength, aloft, cells;
            public RM_FloatPose pose;
        }

        /// <summary>By ThingDef.index; null for all that do not float. The one test that every other pawn pays.</summary>
        private static RM_FloatExtension[] byDef = new RM_FloatExtension[0];
        /// <summary>By the pawn itself, so a state goes with its pawn and never crosses into another game.</summary>
        private static readonly ConditionalWeakTable<Pawn, State> states = new ConditionalWeakTable<Pawn, State>();
        private static readonly ConditionalWeakTable<Pawn, State>.CreateValueCallback NewState = _ => new State();
        private static readonly Material[] shadowMats = new Material[65];
        private static Texture2D shadowDisc;
        private const float FlightLift = 0.6f;   // Pawn_DrawTracker.FlyingOffset
        private static TerrainAffordanceDef shallowWater;
        private static string patchFault;

        static RM_Floating()
        {
            List<ThingDef> defs = DefDatabase<ThingDef>.AllDefsListForReading;
            int top = 0;
            foreach (ThingDef d in defs) top = Math.Max(top, d.index);
            RM_FloatExtension[] found = new RM_FloatExtension[top + 1];
            bool any = false;
            foreach (ThingDef d in defs)
            {
                RM_FloatExtension ext = d.race != null && !d.IsCorpse ? d.GetModExtension<RM_FloatExtension>() : null;
                if (ext == null) continue;
                found[d.index] = ext;
                any = true;
            }
            if (!any) return;   // no floater in this mod list: nothing is patched
            byDef = found;
            shallowWater = DefDatabase<TerrainAffordanceDef>.GetNamedSilentFail("ShallowWater");
            Harmony h = new Harmony("mandrake.rm.creaturebehaviors.floating");
            Patch(h, AccessTools.PropertyGetter(typeof(Pawn_DrawTracker), nameof(Pawn_DrawTracker.DrawPos)), null, nameof(DrawPosPostfix));
            Patch(h, AccessTools.Method(typeof(PawnRenderer), "GetDrawParms"), null, nameof(DrawParmsPostfix));
            Patch(h, AccessTools.Method(typeof(PawnRenderer), "DrawShadowInternal"), nameof(ShadowPrefix), null);
            Patch(h, AccessTools.Method(typeof(PawnRenderer), nameof(PawnRenderer.RenderPawnAt)), null, nameof(RenderPawnPostfix));
            Patch(h, AccessTools.Method(typeof(PawnRenderer), nameof(PawnRenderer.BodyAngle)), null, nameof(BodyAnglePostfix));
            Patch(h, AccessTools.Method(typeof(PawnRenderer), nameof(PawnRenderer.LayingFacing)), null, nameof(LayingFacingPostfix));
            Patch(h, AccessTools.Method(typeof(PawnRenderer), nameof(PawnRenderer.DynamicDrawPhaseAt)), nameof(DrawPhasePrefix), null);
        }

        private static void Patch(Harmony h, System.Reflection.MethodInfo target, string prefix, string postfix)
        {
            try
            {
                h.Patch(target, prefix == null ? null : new HarmonyMethod(typeof(RM_Floating), prefix),
                    postfix == null ? null : new HarmonyMethod(typeof(RM_Floating), postfix));
            }
            catch (Exception e)
            {
                patchFault = (patchFault ?? "") + (prefix ?? postfix) + " ";
                Log.Warning("[RM CreatureBehaviors] floating creatures: " + (prefix ?? postfix) + " could not be placed: " + e.Message);
            }
        }

        /// <summary>For another feature that lowers a floater's body itself (the gawpsack before a Burn): 0 to 1, how far it has
        /// settled. The motion quiets and the shadow tightens as it settles; the lowering stays that feature's own. Called while
        /// drawing, also from the draw jobs: read only. A mod that does not reference this DLL may call it by reflection.</summary>
        public static void SetSettler(ThingDef race, Func<Pawn, float> settled)
        {
            RM_FloatExtension ext = race?.GetModExtension<RM_FloatExtension>();
            if (ext != null) ext.settler = settled;
        }

        public static bool Floats(ThingDef race) => race != null && race.index < byDef.Length && byDef[race.index] != null;

        private static bool TryExt(Pawn pawn, out RM_FloatExtension ext)
        {
            int i = pawn.def.index;
            ext = i < byDef.Length ? byDef[i] : null;
            return ext != null && RM_CreatureBehaviorsSettings.floatEnabled;
        }

        /// <summary>The one decider of whose shadow a standing pawn has: null when this code does not draw it (not a floater, the
        /// switch off, not spawned, a water floater stranded on land).</summary>
        private static State ShadowState(Pawn pawn, out RM_FloatExtension ext)
        {
            if (!TryExt(pawn, out ext) || !pawn.Spawned) return null;
            State s = Now(pawn, ext, pawn.Map, pawn.Position);
            return s.aloft > 0f ? s : null;
        }

        /// <summary>For RM_LargeShadowPatch, which gives way only to a shadow that this code draws.</summary>
        internal static bool OwnsShadow(Pawn pawn) => ShadowState(pawn, out _) != null;

        private static State Now(Pawn pawn, RM_FloatExtension ext, Map map, IntVec3 cell)
        {
            State s = states.GetValue(pawn, NewState);
            int tick = Find.TickManager.TicksGame;
            float strength = RM_CreatureBehaviorsSettings.floatStrength;
            if (s.tick == tick && s.strength == strength) return s;
            bool up = RM_FloatMotion.Aloft(ext.medium, pawn.Dead, pawn.Downed,
                ext.medium == RM_FloatMedium.Water && InWater(map, cell));
            // The first look (a load, an arrival) starts where the creature belongs; a tick that ran back is a first look too.
            float aloft = s.tick < 0 || s.tick > tick ? (up ? 1f : 0f) : RM_FloatMotion.Approach(s.aloft, up, tick - s.tick);
            Vector2 size = pawn.ageTracker.CurKindLifeStage?.bodyGraphicData?.drawSize ?? Vector2.one;
            s.cells = Mathf.Max(size.x, size.y);
            s.aloft = aloft;
            s.pose = RM_FloatMotion.Pose(ext.Tuning, pawn.thingIDNumber, tick, s.cells, strength, aloft,
                ext.settler != null && !pawn.Dead ? ext.settler(pawn) : 0f, Flight(pawn));
            s.strength = strength;
            s.tick = tick;
            return s;
        }

        private static float Flight(Pawn pawn) => pawn.flight == null ? 0f : pawn.flight.PositionOffsetFactor;

        private static bool InWater(Map map, IntVec3 cell)
        {
            if (map == null || !cell.InBounds(map)) return false;
            return cell.GetTerrain(map).IsWater || map.generatorDef?.GetModExtension<RM_UnderwaterMapExtension>() != null
                || map.Biome?.GetModExtension<RM_UnderwaterMapExtension>() != null;
        }

        // ── the body ─────────────────────────────────────────────────────

        public static void DrawPosPostfix(Pawn ___pawn, ref Vector3 __result)
        {
            if (!TryExt(___pawn, out RM_FloatExtension ext) || !___pawn.Spawned) return;
            RM_FloatPose p = Now(___pawn, ext, ___pawn.Map, ___pawn.Position).pose;
            __result.x += p.dx;
            __result.z += p.dz;
        }

        /// <summary>A body lies where its corpse does: what is left of its height is added here while it comes down.</summary>
        public static void DrawPhasePrefix(Pawn ___pawn, ref Vector3 drawLoc)
        {
            if (!TryExt(___pawn, out RM_FloatExtension ext) || !___pawn.Dead) return;
            Corpse corpse = ___pawn.Corpse;
            if (corpse == null || !corpse.Spawned) return;
            RM_FloatPose p = Now(___pawn, ext, corpse.Map, corpse.Position).pose;
            drawLoc.x += p.dx;
            drawLoc.z += p.dz;
        }

        /// <summary>The slight tilt, about the middle of the body.</summary>
        public static void DrawParmsPostfix(Pawn ___pawn, PawnRenderFlags flags, ref PawnDrawParms __result)
        {
            if (!TryExt(___pawn, out RM_FloatExtension ext) || Still(flags) || !___pawn.Spawned) return;
            float tilt = Now(___pawn, ext, ___pawn.Map, ___pawn.Position).pose.tilt;
            if (tilt != 0f) __result.matrix *= Matrix4x4.Rotate(Quaternion.AngleAxis(tilt, Vector3.up));
        }

        private static bool Still(PawnRenderFlags flags) => flags.FlagSet(PawnRenderFlags.Portrait) || flags.FlagSet(PawnRenderFlags.Cache);

        /// <summary>Asleep it hangs upright in the air, as it does awake. Downed or dead it rolls over as it comes down.</summary>
        public static void BodyAnglePostfix(Pawn ___pawn, PawnRenderFlags flags, ref float __result)
        {
            if (__result == 0f || !TryExt(___pawn, out RM_FloatExtension ext) || Still(flags)) return;
            Thing at = Lying(___pawn);
            if (at == null) return;
            float aloft = RM_FloatMotion.Smooth(Now(___pawn, ext, at.Map, at.Position).aloft);
            if (aloft > 0f) __result = Mathf.DeltaAngle(0f, __result) * (1f - aloft);
        }

        private static Thing Lying(Pawn pawn)
        {
            if (pawn.Spawned) return pawn;
            Corpse corpse = pawn.Dead ? pawn.Corpse : null;
            return corpse != null && corpse.Spawned ? corpse : null;
        }

        public static void LayingFacingPostfix(Pawn ___pawn, ref Rot4 __result)
        {
            if (TryExt(___pawn, out RM_FloatExtension ext) && ___pawn.Spawned && !___pawn.Downed && !___pawn.Dead
                && Now(___pawn, ext, ___pawn.Map, ___pawn.Position).aloft > 0f) __result = ___pawn.Rotation;
        }

        // ── the shadow ───────────────────────────────────────────────────

        /// <summary>A standing floater's shadow is ours; the game's would ride up and down with the body. Last: a prefix that
        /// refuses the shadow (FlowWorks in a dug cell or on a deck, a knockback flight) is asked first, and Harmony then skips
        /// this one. At the same priority the mods' load order decided.</summary>
        [HarmonyPriority(Priority.Last)]
        public static bool ShadowPrefix(Pawn ___pawn, Vector3 drawLoc)
        {
            State s = ShadowState(___pawn, out RM_FloatExtension ext);
            if (s == null) return true;   // an animal like any other
            DrawShadow(___pawn, ext, s, drawLoc, ___pawn.Map, ___pawn.Position);
            return false;
        }

        /// <summary>The game draws no shadow under a pawn that lies down: a sleeping floater still has one, and it fades under one
        /// that comes down.</summary>
        public static void RenderPawnPostfix(Pawn ___pawn, Vector3 drawLoc)
        {
            if (!TryExt(___pawn, out RM_FloatExtension ext)) return;
            Thing at = Lying(___pawn);
            if (at == null || ___pawn.GetPosture() == PawnPosture.Standing || ___pawn.IsHiddenFromPlayer()
                || ___pawn.IsPsychologicallyInvisible()) return;
            State s = Now(___pawn, ext, at.Map, at.Position);
            if (s.aloft > 0f) DrawShadow(___pawn, ext, s, drawLoc, at.Map, at.Position);
        }

        private static void DrawShadow(Pawn pawn, RM_FloatExtension ext, State s, Vector3 drawLoc, Map map, IntVec3 cell)
        {
            TerrainDef ground = cell.GetTerrain(map);
            bool shallow = shallowWater == null || ground.affordances != null && ground.affordances.Contains(shallowWater);
            if (!RM_FloatMotion.CastsShadow(ext.medium, ground.IsWater, shallow)) return;
            float alpha = RM_FloatMotion.ShadowAlpha(ext.Tuning.shadow, s.pose.rise, s.aloft);
            Graphic body = pawn.Drawer.renderer.BodyGraphic;
            if (alpha <= 0f || body == null) return;
            // The ground under the body: where the picture's lowest painted part would touch it with no lift at all. The shadow
            // drifts sideways with the body and never up or down.
            RM_SilMask shape = RM_SilhouetteMasks.Of(body.MatAt(pawn.Rotation, pawn)?.mainTexture);
            float wide = RM_FloatMotion.ShadowWidth((shape.u1 - shape.u0) * body.drawSize.x * 1.15f, s.pose.rise);
            float foot = drawLoc.z - s.pose.dz - FlightLift * Flight(pawn) + (shape.v0 - 0.5f) * body.drawSize.y;
            DrawDisc(new Vector3(drawLoc.x, 0f, foot + wide * 0.12f), wide, wide * 0.45f, alpha);
        }

        /// <summary>One soft shadow on the ground, its middle at `at`.</summary>
        internal static void DrawDisc(Vector3 at, float wide, float deep, float alpha)
        {
            int shade = Mathf.Clamp(Mathf.RoundToInt(alpha * 64f), 0, 64);
            if (shade == 0) return;
            at.y = AltitudeLayer.Shadows.AltitudeFor();
            Material mat = shadowMats[shade] ?? (shadowMats[shade] = MaterialPool.MatFrom(ShadowDisc(), ShaderDatabase.Transparent,
                new Color(1f, 1f, 1f, shade / 64f)));
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(at, Quaternion.identity, new Vector3(wide, 1f, deep)), mat, 0);
        }

        /// <summary>A soft black disc. Not the game's Things/Skyfaller/SkyfallerShadowCircle: that picture is nearly transparent
        /// itself, and under a small floater it made the ground 4% darker (seen in the game, 2026-12-25).</summary>
        private static Texture2D ShadowDisc()
        {
            if (shadowDisc != null) return shadowDisc;
            const int n = 64;
            Texture2D t = new Texture2D(n, n, TextureFormat.RGBA32, false) { name = "RM_FloatShadow", wrapMode = TextureWrapMode.Clamp };
            Color32[] px = new Color32[n * n];
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float u = (x + 0.5f) * 2f / n - 1f, v = (y + 0.5f) * 2f / n - 1f;
                    px[y * n + x] = new Color32(0, 0, 0, (byte)Mathf.RoundToInt(255f * RM_FloatMotion.ShadowDisc(Mathf.Sqrt(u * u + v * v))));
                }
            t.SetPixels32(px);
            t.Apply(false, true);
            return shadowDisc = t;
        }

        // ── for the check suite (static_call) ────────────────────────────

        /// <summary>One line for each floater of the map in view: how it is drawn now, and whether a click on its picture finds it.
        /// Then the cost: the mean time of a DrawPos read of a floater on a new tick, and of any other pawn.</summary>
        public static string Report(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "NO MAP";
            StringBuilder sb = new StringBuilder();
            sb.Append("tick=").Append(Find.TickManager.TicksGame).Append(" on=").Append(RM_CreatureBehaviorsSettings.floatEnabled)
                .Append(" strength=").Append(RM_CreatureBehaviorsSettings.floatStrength.ToString("0.00"))
                .Append(" patchFault=").Append(patchFault ?? "none").Append('\n');
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                if (!Floats(p.def)) continue;
                RM_FloatExtension ext = byDef[p.def.index];
                State s = Now(p, ext, p.Map, p.Position);
                Vector3 d = p.DrawPos;
                bool click = GenUI.ThingsUnderMouse(d, 0.8f, TargetingParameters.ForPawns()).Contains(p);
                sb.Append(p.def.defName).Append(" id=").Append(p.thingIDNumber).Append(" cell=").Append(p.Position.x).Append(',').Append(p.Position.z)
                    .Append(" medium=").Append(ext.medium).Append(" dx=").Append(s.pose.dx.ToString("0.000")).Append(" dz=").Append(s.pose.dz.ToString("0.000"))
                    .Append(" tilt=").Append(s.pose.tilt.ToString("0.0")).Append(" aloft=").Append(s.aloft.ToString("0.00"))
                    .Append(" draw=").Append(d.x.ToString("0.000")).Append(',').Append(d.z.ToString("0.000"))
                    .Append(" y=").Append(d.y.ToString("0.0000")).Append(" cells=").Append(s.cells.ToString("0.00")).Append(" posture=").Append(p.GetPosture())
                    .Append(" downed=").Append(p.Downed).Append(" flying=").Append(p.Flying).Append(" click=").Append(click).Append('\n');
            }
            return sb.ToString();
        }

        /// <summary>The time that DrawPos takes, in microseconds a read: every floater of the map on a fresh tick, read again on the
        /// same tick, and every other pawn. arg: rounds (default 200).</summary>
        public static string Cost(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "NO MAP";
            if (!int.TryParse((arg ?? "").Trim(), out int rounds) || rounds < 1) rounds = 200;
            List<Pawn> floaters = new List<Pawn>(), others = new List<Pawn>();
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned) (Floats(p.def) ? floaters : others).Add(p);
            double Time(List<Pawn> of, bool fresh)
            {
                if (of.Count == 0) return -1;
                float sink = 0f;
                System.Diagnostics.Stopwatch w = new System.Diagnostics.Stopwatch();
                for (int r = 0; r < rounds; r++)
                {
                    if (fresh) foreach (Pawn p in of) if (states.TryGetValue(p, out State s)) s.strength = -1f;   // not this tick's pose
                    w.Start();
                    foreach (Pawn p in of) sink += p.DrawPos.x;
                    w.Stop();
                }
                return sink == float.MinValue ? 0 : w.Elapsed.TotalMilliseconds * 1000 / rounds / of.Count;
            }
            return "floaters=" + floaters.Count + " fresh_us=" + Time(floaters, true).ToString("0.000") + " again_us=" + Time(floaters, false).ToString("0.000")
                + " others=" + others.Count + " other_us=" + Time(others, false).ToString("0.000") + " (-1 = none of that kind here)";
        }
    }
}
