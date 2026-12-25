using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // Bar 11: the soorrak flies, and nests where nothing walks.
    //
    // Core flight (Pawn_FlightTracker, read in 1.7.5028): a pawn takes off only when a job starts whose JobDef has
    // tryStartFlying (GotoWander, AttackMelee and the verb jobs; NOT Goto, Ingest, LayDown, Wait_Wander) and only if
    // it is off cooldown, with chance flightStartChanceOnJobStart (overrideFlyChance for some jobs). It stays up for
    // MaxFlightTime seconds or until a job starts that has neither tryStartFlying nor ifFlyingKeepFlying (ForceLand),
    // then FlightCooldown seconds grounded. A flying pawn paths on the Flying path grid, which passes only what is
    // forcePassableByFlyingPawns (deep water); natural rock blocks it, and every path also needs ordinary walking
    // reachability first (Pawn_PathFollower.StartPath). So vanilla flight can never reach a pocket walled in rock.
    //
    // The nest is such a pocket, so the trip home and the trip out are this job: RM_JobDriver_SoorrakSoar takes off
    // (core StartFlying: the flight state, the wing-beat animation and the shadow are core's own), and flies a
    // straight line cell by cell over anything, kept aloft while the cell under it is not walkable. It lands where it
    // ends (a standable cell), by core's own landing when the next job starts.
    // Two guards keep a soorrak out of the rock: core ForceLand is refused while it is over an unwalkable cell (it
    // lands at the end of its soar instead), and a path is never started from such a cell (its comp flies it to
    // the nearest standable cell on the next tick).
    // ════════════════════════════════════════════════════════════════════
    public class RM_JobDriver_SoorrakSoar : JobDriver
    {
        private List<IntVec3> line;
        private int lineIndex;
        private float progress;
        private int waitedForTakeoff;

        private IntVec3 Dest => job.targetA.Cell;

        public override bool TryMakePreToilReservations(bool errorOnFailed) => true;

        public override string GetReport()
        {
            return "soaring.";
        }

        protected override IEnumerable<Toil> MakeNewToils()
        {
            Toil takeoff = ToilMaker.MakeToil("RM_SoarTakeoff");
            takeoff.initAction = () =>
            {
                pawn.pather?.StopDead();
                if (!pawn.Flying)
                {
                    pawn.flight?.StartFlying();
                }
            };
            takeoff.tickAction = () =>
            {
                if (pawn.Flying)
                {
                    ReadyForNextToil();
                    return;
                }
                RM_SoorrakFlightUtil.ClearCooldown(pawn); // a soar is a deliberate flight: it does not wait out the cooldown
                pawn.flight?.StartFlying();
                if (++waitedForTakeoff > 300)
                {
                    EndJobWith(JobCondition.Incompletable);
                }
            };
            takeoff.defaultCompleteMode = ToilCompleteMode.Never;
            yield return takeoff;

            Toil fly = ToilMaker.MakeToil("RM_SoarFly");
            fly.handlingFacing = true;
            fly.tickAction = () =>
            {
                if (!pawn.Flying)
                {
                    RM_SoorrakFlightUtil.ClearCooldown(pawn);
                    pawn.flight?.StartFlying();
                    if (!pawn.Flying)
                    {
                        EndJobWith(JobCondition.Incompletable);
                        return;
                    }
                }
                RM_SoorrakFlightUtil.KeepAloft(pawn);
                if (line == null)
                {
                    line = RM_SoorrakFlightUtil.Line(pawn.Position, Dest);
                    lineIndex = 0;
                    // One facing for the whole soar. Turned at each cell, a slanted line flipped the bird between the rear and the
                    // side view, and the game restarts the wing beat at each flip.
                    if (Dest != pawn.Position)
                    {
                        pawn.Rotation = Rot4.FromAngleFlat((Dest - pawn.Position).AngleFlat);
                    }
                }
                float speed = pawn.GetStatValue(StatDefOf.MoveSpeed) * Mathf.Max(1f, pawn.RaceProps.flightSpeedFactor) / 60f;
                progress += speed;
                while (lineIndex < line.Count)
                {
                    IntVec3 next = line[lineIndex];
                    float cost = (next.x != pawn.Position.x && next.z != pawn.Position.z) ? 1.41f : 1f;
                    if (progress < cost)
                    {
                        break;
                    }
                    progress -= cost;
                    pawn.Position = next;
                    pawn.pather?.StopDead();
                    lineIndex++;
                    RM_CompSoorrakNest nest = pawn.TryGetComp<RM_CompSoorrakNest>();
                    if (nest != null)
                    {
                        nest.cellsFlown++;
                    }
                }
                if (lineIndex >= line.Count || pawn.Position == Dest)
                {
                    ReadyForNextToil();
                }
            };
            fly.defaultCompleteMode = ToilCompleteMode.Never;
            yield return fly;
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref progress, "rmSoarProgress", 0f);
            Scribe_Values.Look(ref waitedForTakeoff, "rmSoarWaited", 0);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                line = null; // rebuilt from where it is now
            }
        }
    }

    public static class RM_SoorrakFlightUtil
    {
        private static AccessTools.FieldRef<Pawn_FlightTracker, int> flyingTicks;
        private static AccessTools.FieldRef<Pawn_FlightTracker, int> cooldownTicks;
        private static bool resolved;

        private static void Resolve()
        {
            if (resolved)
            {
                return;
            }
            resolved = true;
            try
            {
                flyingTicks = AccessTools.FieldRefAccess<Pawn_FlightTracker, int>("flyingTicks");
                cooldownTicks = AccessTools.FieldRefAccess<Pawn_FlightTracker, int>("flightCooldownTicks");
            }
            catch (Exception e)
            {
                Log.Warning("[RM Stillsand] soorrak: flight tracker fields not found (" + e.Message + "); long soars may land early.");
            }
        }

        public static void KeepAloft(Pawn p)
        {
            Resolve();
            if (flyingTicks != null && p.flight != null && p.Flying)
            {
                flyingTicks(p.flight) = 0;
            }
        }

        public static void ClearCooldown(Pawn p)
        {
            Resolve();
            if (cooldownTicks != null && p.flight != null && !p.Flying)
            {
                cooldownTicks(p.flight) = 0;
            }
        }

        public static bool OverRock(Pawn p)
        {
            return p.Spawned && !p.Position.Walkable(p.Map);
        }

        public static List<IntVec3> Line(IntVec3 a, IntVec3 b)
        {
            var cells = new List<IntVec3>();
            int x0 = a.x, z0 = a.z, x1 = b.x, z1 = b.z;
            int dx = Math.Abs(x1 - x0), dz = Math.Abs(z1 - z0);
            int sx = x0 < x1 ? 1 : -1, sz = z0 < z1 ? 1 : -1;
            int err = dx - dz;
            while (x0 != x1 || z0 != z1)
            {
                int e2 = 2 * err;
                if (e2 > -dz) { err -= dz; x0 += sx; }
                if (e2 < dx) { err += dx; z0 += sz; }
                cells.Add(new IntVec3(x0, 0, z0));
            }
            return cells;
        }

        public static IntVec3 NearestStandable(Map map, IntVec3 from)
        {
            if (from.InBounds(map) && from.Standable(map))
            {
                return from;
            }
            for (int r = 1; r < 60; r++)
            {
                foreach (IntVec3 c in GenRadial.RadialCellsAround(from, r, true))
                {
                    if (c.InBounds(map) && c.Standable(map) && (c - from).LengthHorizontalSquared > (r - 1) * (r - 1))
                    {
                        return c;
                    }
                }
            }
            return IntVec3.Invalid;
        }

        public static Job SoarTo(IntVec3 cell)
        {
            JobDef def = DefDatabase<JobDef>.GetNamedSilentFail("RM_SoorrakSoar");
            if (def == null)
            {
                return null;
            }
            Job j = JobMaker.MakeJob(def, cell);
            j.locomotionUrgency = LocomotionUrgency.Sprint;
            return j;
        }
    }

    [StaticConstructorOnStartup]
    public static class RM_SoorrakFlightPatches
    {
        static RM_SoorrakFlightPatches()
        {
            try
            {
                var h = new Harmony("mandrake.rm.stillsand.soorrak");
                var forceLand = AccessTools.Method(typeof(Pawn_FlightTracker), nameof(Pawn_FlightTracker.ForceLand));
                if (forceLand != null)
                {
                    h.Patch(forceLand, prefix: new HarmonyMethod(typeof(RM_SoorrakFlightPatches), nameof(ForceLandPrefix)));
                }
                var startPath = AccessTools.Method(typeof(Pawn_PathFollower), nameof(Pawn_PathFollower.StartPath));
                if (startPath != null)
                {
                    h.Patch(startPath, prefix: new HarmonyMethod(typeof(RM_SoorrakFlightPatches), nameof(StartPathPrefix)));
                }
                // review_004 SR4-2: drawn above the fog while it flies
                var cull = AccessTools.Method(typeof(DynamicDrawManager), "ComputeCulledThings");
                if (cull != null)
                {
                    h.Patch(cull, prefix: new HarmonyMethod(typeof(RM_SoorrakFlightPatches), nameof(CullPrefix)),
                        postfix: new HarmonyMethod(typeof(RM_SoorrakFlightPatches), nameof(CullPostfix)));
                    cullHooked = true;
                }
                // monolith blind review: not culled is not enough. The fog (AltitudeLayer.FogOfWar) and the rock's top (just
                // above it) are drawn over the Pawn layer, so the bird is also lifted above both while it flies over fog.
                var drawPos = AccessTools.PropertyGetter(typeof(Pawn_DrawTracker), nameof(Pawn_DrawTracker.DrawPos));
                if (drawPos != null)
                {
                    h.Patch(drawPos, postfix: new HarmonyMethod(typeof(RM_SoorrakFlightPatches), nameof(DrawPosPostfix)));
                    liftHooked = true;
                    try
                    {
                        var block = AccessTools.Method(typeof(PawnRenderNodeWorker), nameof(PawnRenderNodeWorker.GetMaterialPropertyBlock));
                        if (block != null)
                        {
                            h.Patch(block, postfix: new HarmonyMethod(typeof(RM_SoorrakFlightPatches), nameof(TintPostfix)));
                            tintHooked = true;
                        }
                    }
                    catch (Exception e) { Log.Warning("[Stillsand] soorrak night tint not armed: " + e.Message); }
                }
            }
            catch (Exception e)
            {
                Log.Error("[RM Stillsand] soorrak flight patches failed: " + e);
            }
        }

        private static readonly AccessTools.FieldRef<Pawn_FlightTracker, Pawn> flightPawn = SafeRef<Pawn_FlightTracker, Pawn>("pawn");
        private static readonly AccessTools.FieldRef<Pawn_PathFollower, Pawn> patherPawn = SafeRef<Pawn_PathFollower, Pawn>("pawn");

        private static AccessTools.FieldRef<T, F> SafeRef<T, F>(string name) where T : class
        {
            try { return AccessTools.FieldRefAccess<T, F>(name); }
            catch { return null; }
        }

        // ── review_004 SR4-2: the bird is seen while it flies over the fogged rock ──
        // The base game culls a thing on a fogged cell unless its def has seeThroughFog (DynamicDrawManager.ComputeCulledThings
        // copies the flag into its cull job, read in 1.7.5028). The nest's rock is fogged, so the take-off and the landing, the
        // best moment of the nest, were not drawn: the bird popped out at the rock's edge. For the one frame's cull, the
        // soorrak's def is made see-through-fog while one of them flies over fog and none stands grounded on a fogged cell (a
        // grounded one in unseen rock stays hidden, as before), then put back. Nothing is saved; switch: SoorrakNest.
        public static bool cullHooked;
        public static int framesShownOverFog;
        private static ThingDef soorrakDef;
        private static bool soorrakDefLooked;

        private static readonly AccessTools.FieldRef<DynamicDrawManager, Map> drawMap = SafeRef<DynamicDrawManager, Map>("map");

        public static void CullPrefix(DynamicDrawManager __instance, out bool __state)
        {
            __state = false;
            try
            {
                if (!soorrakDefLooked)
                {
                    soorrakDefLooked = true;
                    soorrakDef = DefDatabase<ThingDef>.GetNamedSilentFail("RM_Soorrak");
                }
                if (soorrakDef == null || soorrakDef.seeThroughFog || drawMap == null || !RM_ScopeAsk.SoorrakNest) return;
                Map map = drawMap(__instance);
                if (map == null || !RM_StillsandScope.IsStillsand(map)) return;
                bool anyOverFog = false;
                IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
                for (int i = 0; i < pawns.Count; i++)
                {
                    Pawn p = pawns[i];
                    if (p.def != soorrakDef) continue;
                    if (!p.Flying)
                    {
                        if (p.Position.Fogged(map)) return;          // one on foot in unseen rock: keep the base game's culling for all
                        continue;
                    }
                    if (!DrawnOverFog(p, map)) continue;
                    anyOverFog = true;
                }
                if (!anyOverFog) return;
                soorrakDef.seeThroughFog = true;
                __state = true;
                framesShownOverFog++;
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[RM Stillsand] soorrak over fog: " + e, 0x51A7F06);
            }
        }

        /// <summary>The game culls a pawn by the cell it is drawn on, which lags a cell behind the one it stands on (1.7). Asked only
        /// by its standing cell, the bird vanished for a few ticks each time it left the unseen rock (seen 2026-12-25).</summary>
        private static bool DrawnOverFog(Pawn p, Map map)
        {
            if (p.Position.Fogged(map)) return true;
            IntVec3 drawn = p.DrawPos.ToIntVec3();
            return drawn.InBounds(map) && drawn.Fogged(map);
        }

        public static void CullPostfix(bool __state)
        {
            if (__state && soorrakDef != null) soorrakDef.seeThroughFog = false;
        }

        // monolith blind review (SR4-2): drawn above the fog and the rock's top (FogOfWar + 0.05) while it flies over or beside a fogged
        // cell; a cheap def test first, since DrawPos is read for every pawn every frame.
        public static bool liftHooked;
        public static int framesLifted;

        /// <summary>An adult's wings reach about four cells from its own cell: beside the rock's edge a wing still lies over the rock's top,
        /// which would cut it off. So the lift holds until the bird is five cells clear (selftest_soorrak_flight.py: rock top).</summary>
        private static bool NearFog(IntVec3 at, Map map)
        {
            if (at.Fogged(map)) return true;
            int n = GenRadial.NumCellsInRadius(4.9f);
            for (int i = 1; i < n; i++)
            {
                IntVec3 c = at + GenRadial.RadialPattern[i];
                if (c.InBounds(map) && c.Fogged(map)) return true;
            }
            return false;
        }

        public static void DrawPosPostfix(Pawn ___pawn, ref Vector3 __result)
        {
            if (soorrakDef == null || ___pawn == null || ___pawn.def != soorrakDef) return;
            if (!___pawn.Spawned || !___pawn.Flying || !RM_ScopeAsk.SoorrakNest) return;
            Map map = ___pawn.Map;
            if (!RM_StillsandScope.IsStillsand(map) || !NearFog(___pawn.Position, map)) return;
            float y = AltitudeLayer.FogOfWar.AltitudeFor() + 0.1f;
            if (__result.y < y) { __result.y = y; framesLifted++; liftedFrame = RealTime.frameCount; liftedId = ___pawn.thingIDNumber; }
        }

        // review_005 SR5-2: lifted above the light layer the bird kept its daylight colours through the night ("like a lamp"),
        // as the rock's top did before SR4-5. While it is lifted it takes the sky's own colour, the one the game lays over the
        // ground; nothing under the pinned sun, where it is always day.
        // RealTime.frameCount, not Time.frameCount: DrawPos is also read on the pre-draw job's worker threads.
        private static int liftedFrame = -1, liftedId = -1;
        public static int framesTinted;
        public static bool tintHooked;

        public static void TintPostfix(PawnDrawParms parms, Material material, MaterialPropertyBlock __result)
        {
            Pawn p = parms.pawn;
            if (__result == null || p == null || soorrakDef == null || p.def != soorrakDef || RM_StillsandScope.PinnedSun) return;
            if (p.thingIDNumber != liftedId || RealTime.frameCount - liftedFrame > 1 || material == null) return;
            Color sky = MatBases.LightOverlay.color;
            Color c = parms.tint * material.color;
            __result.SetColor(ShaderPropertyIDs.Color, new Color(c.r * Mathf.Clamp01(sky.r), c.g * Mathf.Clamp01(sky.g), c.b * Mathf.Clamp01(sky.b), c.a));
            framesTinted++;
        }

        // No landing inside rock: over an unwalkable cell a soorrak stays up (its soar or its comp brings it down).
        public static bool ForceLandPrefix(Pawn_FlightTracker __instance)
        {
            Pawn p = flightPawn != null ? flightPawn(__instance) : null;
            if (p == null || p.Dead || p.TryGetComp<RM_CompSoorrakNest>() == null)
            {
                return true;
            }
            return !RM_SoorrakFlightUtil.OverRock(p);
        }

        // No walking out of rock: a path from an unwalkable cell is refused; the comp flies it out next tick.
        public static bool StartPathPrefix(Pawn_PathFollower __instance)
        {
            Pawn p = patherPawn != null ? patherPawn(__instance) : null;
            if (p == null || !p.Spawned || p.TryGetComp<RM_CompSoorrakNest>() == null)
            {
                return true;
            }
            if (!RM_SoorrakFlightUtil.OverRock(p))
            {
                return true;
            }
            p.TryGetComp<RM_CompSoorrakNest>().needRescue = true;
            return false;
        }
    }
}
