// Hot-blast aftermath (contract AirWave, bar blast). A blast notice (a vanilla hot explosion, or a declared one through
// SubmitBlast) is handled once per event identity (RM_BlastAftermathKernel.Accept). Its hot air reaches along open air
// (RM_BlastAftermathKernel.Reach: walls and shut doors shelter, gaps and open doors attenuate), lays soot on each reached
// cell, lights exposed fuel strong enough to catch (blastLitTick), counts once at each declared push consumer it reaches,
// and lofts Blast smoke at the centre that keeps rising for a few air steps and drifts with the wind.
// Off (blastAftermathEnabled): no notice is handled; vanilla's own explosion is untouched. Ignition throws nothing.
using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    /// <summary>One blast notice: identity, centre, radius, hot or harmless.</summary>
    public sealed class BlastNotice : IExposable
    {
        public string Id;
        public IntVec3 Center;
        public float Radius;
        public bool Hot;

        public void ExposeData()
        {
            Scribe_Values.Look(ref Id, "id");
            Scribe_Values.Look(ref Center, "center");
            Scribe_Values.Look(ref Radius, "radius");
            Scribe_Values.Look(ref Hot, "hot");
        }
    }

    public partial class RM_IgnitionMapComponent
    {
        /// <summary>Soot at or above this depth shows as vanilla ash filth on the cell (the soot a player sees).</summary>
        public const float SootVisibleDepth = 0.1f;

        private RM_BlastDeduplicator blastDedup = new RM_BlastDeduplicator();
        private BlastNotice lastHotBlast;
        private RM_BlastLingerBook blastLingers = new RM_BlastLingerBook();

        private bool FloorTakesSootAt(IntVec3 c)
        {
            if (!RM_SootKernel.Enabled(S)) return false;
            TerrainDef floor = map.terrainGrid.TerrainAt(c);
            return floor != null && RM_SootKernel.FloorTakesSoot(floor.IsFloor, floor.IsRoad, floor.IsWater);
        }

        /// <summary>Vanilla Filth_Ash has drawSize 3 (Graphic_Cluster scatter up to ~0.45 plus half-size 1.5 reaches
        /// ~1.95 cells onto neighbours). Skip spawning Filth_Ash within 2 cells of built floors that already wear floor
        /// soot paint so pale ash clump tips never bleed across charred concrete tiles (walk_look_arrival_1, Station 6 Blast).</summary>
        private bool NearSootedFloor(IntVec3 c)
        {
            for (int dz = -2; dz <= 2; dz++)
                for (int dx = -2; dx <= 2; dx++)
                {
                    var n = new IntVec3(c.x + dx, 0, c.z + dz);
                    if (n.InBounds(map) && FloorTakesSootAt(n)) return true;
                }
            return false;
        }

        /// <summary>The public AirWave entry: a blast at `center` of `radius`, hot or harmless, with its event identity.
        /// Returns true when it left an aftermath (hot, on, and not seen before).</summary>
        public bool SubmitBlast(BlastNotice n)
        {
            if (n == null || !n.Center.InBounds(map)) return false;
            if (!RM_BlastAftermathKernel.Accept(blastDedup, n.Id, n.Hot, S)) return false;
            blastNotices++;
            lastHotBlast = n;
            int t = Now;
            List<BlastCell> reach = RM_BlastAftermathKernel.Reach(n.Center.x, n.Center.z, n.Radius, Width, Height,
                (x, z) => gameMap.BlocksAir(new Cell2(x, z)), BlastTransmission);
            var counted = new HashSet<Thing>();
            bool blastOriginRecorded = false;
            Cell2 blastAnchor = C2(n.Center);
            foreach (BlastCell bc in reach)
            {
                var c = new IntVec3(bc.X, 0, bc.Y);
                int i = Idx(c);
                sootDepth[i] += (float)RM_BlastAftermathKernel.Soot(bc.Strength);
                if (sootDepth[i] >= SootVisibleDepth && !NearSootedFloor(c) && c.GetFirstThing(map, ThingDefOf.Filth_Ash) == null)
                    FilthMaker.TryMakeFilth(c, map, ThingDefOf.Filth_Ash);
                List<Thing> things = c.GetThingList(map);
                for (int k = 0; k < things.Count; k++)
                {
                    RM_CompPushConsumer pc = things[k].TryGetComp<RM_CompPushConsumer>();
                    if (pc != null && counted.Add(things[k])) pc.received++;
                }
                bool fuel = CanIgnite(c) || ThingFuelCanLight(c);
                if (RM_BlastAftermathKernel.Ignites(bc.Strength, fuel) && TryIgnite(c, "hot_blast"))
                {
                    blastLitTick[i] = t;
                    if (!blastOriginRecorded)
                    {
                        RecordFireOrigin(blastAnchor, t, "hot_blast", "unknown");
                        blastOriginRecorded = true;
                    }
                    Cell2 cell2 = C2(c);
                    if (!cell2.Equals(blastAnchor))
                        RecordFireSpread(blastAnchor, cell2, t, "hot_blast", "unknown");
                }
            }
            LaySoot(reach);
            LoftBlastSmoke(n, t);
            ShowBlastSmoke(n);
            return true;
        }

        /// <summary>The public AirWave flash entry: a declared flammable liquid group or combustible gas cloud met a spark.
        /// Handled once per event identity (flashEvents counts it); the whole group burns at once, lighting the fuel it
        /// covers and laying light soot. An undeclared gas kind is refused (no inferred flammability). Returns true when
        /// handled.</summary>
        public bool SubmitFlash(string id, IEnumerable<IntVec3> cells, FlashKind kind, string cause)
        {
            var group = new List<IntVec3>();
            var seen = new HashSet<IntVec3>();
            if (cells != null)
                foreach (IntVec3 c in cells)
                    if (c.InBounds(map) && seen.Add(c)) group.Add(c);
            if (!RM_BlastAftermathKernel.AcceptFlash(blastDedup, id, kind, group.Count, S)) return false;
            flashEvents++;
            int t = Now;
            RM_IgnitionAirWave.Publish(map, new FlashNotice
            {
                Id = id, Cells = group, Tick = t, Strength = RM_BlastAftermathKernel.FlashStrength, Kind = kind,
                Cause = cause ?? "flash",
            });
            bool flashOriginRecorded = false;
            Cell2 flashAnchor = default(Cell2);
            foreach (IntVec3 c in group)
            {
                int i = Idx(c);
                sootDepth[i] += (float)RM_BlastAftermathKernel.Soot(RM_BlastAftermathKernel.FlashStrength * 0.5);
                if (sootDepth[i] >= SootVisibleDepth && !NearSootedFloor(c) && c.GetFirstThing(map, ThingDefOf.Filth_Ash) == null)
                    FilthMaker.TryMakeFilth(c, map, ThingDefOf.Filth_Ash);
                bool fuel = CanIgnite(c) || ThingFuelCanLight(c);
                if (RM_BlastAftermathKernel.Ignites(RM_BlastAftermathKernel.FlashStrength, fuel) && TryIgnite(c, cause ?? "flash"))
                {
                    blastLitTick[i] = t;
                    Cell2 cell2 = C2(c);
                    if (!flashOriginRecorded)
                    {
                        flashAnchor = cell2;
                        RecordFireOrigin(flashAnchor, t, cause ?? "flash", "unknown");
                        flashOriginRecorded = true;
                    }
                    else if (!cell2.Equals(flashAnchor))
                    {
                        RecordFireSpread(flashAnchor, cell2, t, cause ?? "flash", "unknown");
                    }
                }
            }
            return true;
        }

        /// <summary>The public AirWave query: the cells the air from `origin` reaches within `radius` and the strength
        /// that arrives at each (closed doors, walls and solid roofs stop it, open doors attenuate).</summary>
        public List<BlastCell> AirReach(IntVec3 origin, float radius) =>
            origin.InBounds(map)
                ? RM_BlastAftermathKernel.Reach(origin.x, origin.z, radius, Width, Height, (x, z) => gameMap.BlocksAir(new Cell2(x, z)), BlastTransmission)
                : new List<BlastCell>();

        /// <summary>An open door lets part of the air through; every other passable cell lets all of it through.</summary>
        private double BlastTransmission(int x, int z)
        {
            Building ed = new IntVec3(x, 0, z).GetEdifice(map);
            return ed is Building_Door d && d.Open ? RM_BlastAftermathKernel.OpenDoorTransmission : 1.0;
        }

        private void LoftBlastSmoke(BlastNotice n, int t)
        {
            // the column is there at once (outdoors), then the scorched centre keeps smoking for LingerSteps air steps
            if (!map.roofGrid.Roofed(n.Center))
            {
                FinishAirWrite();   // a sum still running reads the puffs
                plumes.Puffs.Add(new SmokePuff(n.Center.x, n.Center.z, RM_BlastAftermathKernel.SmokeMass(n.Radius), 0.72, 0.0,
                                               SmokeMaterialKind.Blast));
                plumes.RebuildIndex();
                WriteAirFields();
            }
            string id = "blast:" + n.Id;
            RegisterSmokeSource(new DeclaredSmokeSource
            {
                Id = id, Material = SmokeMaterialKind.Blast, Layer = SmokeLayer.Head,
                AmountPerStep = RM_BlastAftermathKernel.LingerMass(n.Radius), Cells = new List<IntVec3> { n.Center },
            });
            blastLingers.Add(id, n.Center.x, n.Center.z, n.Radius, t + RM_BlastAftermathKernel.LingerSteps * IgnitionMath.AirStepTicks);
        }

        /// <summary>The blast smoke's look (bar blast_show_smoke): the rising, non-spinning column RM_BlastSmokeShow.Plan
        /// gives, drawn as vanilla Smoke flecks (MoteOverhead, beneath thrown pawns and goods). Drawn only on the map in view
        /// and near the camera: a fleck nobody sees costs frames. The wind is Ignition's direction at the centre at the
        /// game's own wind speed (the plan's FullWind is in WindSpeed's units).</summary>
        private void ShowBlastSmoke(BlastNotice n)
        {
            if (Find.CurrentMap != map || FleckDefOf.Smoke == null) return;
            if (!Find.CameraDriver.CurrentViewRect.ExpandedBy((int)Math.Ceiling(n.Radius) + 4).Contains(n.Center)) return;
            WindSample w = WindAt(n.Center);
            double ws = map.windManager.WindSpeed;
            double vx = w.Strength > 1e-9 ? w.Vx / w.Strength * ws : 0.0, vz = w.Strength > 1e-9 ? w.Vy / w.Strength * ws : 0.0;
            Vector3 root = n.Center.ToVector3Shifted();
            int seed = Gen.HashCombineInt(n.Id?.GetHashCode() ?? 0, n.Center.GetHashCode());
            foreach (BlastSmokePuff p in RM_BlastSmokeShow.Plan(n.Radius, vx, vz, map.roofGrid.Roofed(n.Center), seed))
            {
                FleckCreationData d = FleckMaker.GetDataStatic(root + new Vector3((float)p.OffsetX, 0f, (float)p.OffsetZ), map,
                    FleckDefOf.Smoke, (float)p.Scale);
                d.rotation = (float)p.RotationDeg;
                d.rotationRate = (float)p.RotationRateDeg;
                d.velocityAngle = (float)p.VelocityAngleDeg;
                d.velocitySpeed = (float)p.Speed;
                d.solidTimeOverride = Math.Max(0.5f, (float)p.Seconds - FleckDefOf.Smoke.fadeInTime - FleckDefOf.Smoke.fadeOutTime);
                d.instanceColor = new Color((float)p.Grey, (float)p.Grey, (float)p.Grey, (float)p.Alpha);
                map.flecks.CreateFleck(d);
            }
        }

        /// <summary>The load-replay stand-in: send the last handled hot notice again with its own identity.</summary>
        public bool ReplayLastHotBlast() => lastHotBlast != null && SubmitBlast(lastHotBlast);

        private void TickBlast(int t)
        {
            if (t % IgnitionMath.AirStepTicks != 0 || blastLingers.Count == 0) return;
            foreach (string id in blastLingers.Expire(t, S.BlastAftermathEnabled)) UnregisterSmokeSource(id);
        }

        private void ExposeBlast()
        {
            List<string> seen = Scribe.mode == LoadSaveMode.Saving ? blastDedup.SaveState() : null;
            Scribe_Collections.Look(ref seen, "blastSeenTyped", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars && seen == null)
            {
                List<string> legacySeen = null;
                Scribe_Collections.Look(ref legacySeen, "blastSeen", LookMode.Value);
                seen = RM_BlastAftermathKernel.UpgradeLegacySeen(legacySeen);
            }
            Scribe_Deep.Look(ref lastHotBlast, "blastLastHot");
            List<string> lingers = Scribe.mode == LoadSaveMode.Saving ? blastLingers.SaveState() : null;
            Scribe_Collections.Look(ref lingers, "blastLingers", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                blastDedup = new RM_BlastDeduplicator();
                blastDedup.LoadState(seen);
                blastLingers = new RM_BlastLingerBook();
                blastLingers.LoadState(lingers);
            }
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                if (blastLingers == null) blastLingers = new RM_BlastLingerBook();
                foreach (KeyValuePair<string, BlastLinger> kv in blastLingers.All)
                    RegisterSmokeSource(new DeclaredSmokeSource
                    {
                        Id = kv.Key, Material = SmokeMaterialKind.Blast, Layer = SmokeLayer.Head,
                        AmountPerStep = RM_BlastAftermathKernel.LingerMass(kv.Value.Radius),
                        Cells = new List<IntVec3> { new IntVec3(kv.Value.X, 0, kv.Value.Z) },
                    });
            }
        }
    }

    /// <summary>A vanilla hot explosion (bomb or flame) is a hot blast notice, once per explosion.</summary>
    [HarmonyPatch(typeof(Explosion), nameof(Explosion.StartExplosion))]
    public static class Patch_Explosion_StartExplosion
    {
        public static void Postfix(Explosion __instance)
        {
            if (__instance == null || !__instance.Spawned || !RM_IgnitionSettings.blastAftermathEnabled) return;
            DamageDef d = __instance.damType;
            if (d != DamageDefOf.Bomb && d != DamageDefOf.Flame) return;
            RM_IgnitionMapComponent.Of(__instance.Map)?.SubmitBlast(new BlastNotice
            {
                Id = "explosion:" + __instance.ThingID, Center = __instance.Position, Radius = __instance.radius, Hot = true,
            });
        }
    }
}
