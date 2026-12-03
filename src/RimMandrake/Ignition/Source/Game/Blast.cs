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
        private Dictionary<string, int> blastLingerUntil = new Dictionary<string, int>();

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
            foreach (BlastCell bc in reach)
            {
                var c = new IntVec3(bc.X, 0, bc.Y);
                int i = Idx(c);
                sootDepth[i] += (float)RM_BlastAftermathKernel.Soot(bc.Strength);
                if (sootDepth[i] >= SootVisibleDepth && c.GetFirstThing(map, ThingDefOf.Filth_Ash) == null)
                    FilthMaker.TryMakeFilth(c, map, ThingDefOf.Filth_Ash);
                List<Thing> things = c.GetThingList(map);
                for (int k = 0; k < things.Count; k++)
                {
                    RM_CompPushConsumer pc = things[k].TryGetComp<RM_CompPushConsumer>();
                    if (pc != null && counted.Add(things[k])) pc.received++;
                }
                bool fuel = CanIgnite(c) || ThingFuelCanLight(c);
                if (RM_BlastAftermathKernel.Ignites(bc.Strength, fuel) && TryIgnite(c, "hot_blast"))
                    blastLitTick[i] = t;
            }
            LoftBlastSmoke(n, t);
            return true;
        }

        /// <summary>The public AirWave flash entry: a declared flammable liquid group or combustible gas cloud met a spark.
        /// Handled once per event identity (flashEvents counts it); the whole group burns at once, lighting the fuel it
        /// covers and laying light soot. An undeclared gas kind is refused (no inferred flammability). Returns true when
        /// handled.</summary>
        public bool SubmitFlash(string id, IEnumerable<IntVec3> cells, FlashKind kind, string cause)
        {
            var group = new List<IntVec3>();
            if (cells != null) foreach (IntVec3 c in cells) if (c.InBounds(map)) group.Add(c);
            if (!RM_BlastAftermathKernel.AcceptFlash(blastDedup, id, kind, group.Count, S)) return false;
            flashEvents++;
            int t = Now;
            foreach (IntVec3 c in group)
            {
                int i = Idx(c);
                sootDepth[i] += (float)RM_BlastAftermathKernel.Soot(RM_BlastAftermathKernel.FlashStrength * 0.5);
                if (sootDepth[i] >= SootVisibleDepth && c.GetFirstThing(map, ThingDefOf.Filth_Ash) == null)
                    FilthMaker.TryMakeFilth(c, map, ThingDefOf.Filth_Ash);
                bool fuel = CanIgnite(c) || ThingFuelCanLight(c);
                if (RM_BlastAftermathKernel.Ignites(RM_BlastAftermathKernel.FlashStrength, fuel) && TryIgnite(c, cause ?? "flash"))
                    blastLitTick[i] = t;
            }
            return true;
        }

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
            blastLingerUntil[id] = t + RM_BlastAftermathKernel.LingerSteps * IgnitionMath.AirStepTicks;
        }

        /// <summary>The load-replay stand-in: send the last handled hot notice again with its own identity.</summary>
        public bool ReplayLastHotBlast() => lastHotBlast != null && SubmitBlast(lastHotBlast);

        private void TickBlast(int t)
        {
            if (t % IgnitionMath.AirStepTicks != 0 || blastLingerUntil.Count == 0) return;
            var done = new List<string>();
            foreach (KeyValuePair<string, int> kv in blastLingerUntil)
                if (t >= kv.Value || !S.BlastAftermathEnabled) done.Add(kv.Key);
            foreach (string id in done)
            {
                blastLingerUntil.Remove(id);
                UnregisterSmokeSource(id);
            }
        }

        private void ExposeBlast()
        {
            List<string> seen = Scribe.mode == LoadSaveMode.Saving ? blastDedup.SaveState() : null;
            Scribe_Collections.Look(ref seen, "blastSeen", LookMode.Value);
            Scribe_Deep.Look(ref lastHotBlast, "blastLastHot");
            Scribe_Collections.Look(ref blastLingerUntil, "blastLingerUntil", LookMode.Value, LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                blastDedup = new RM_BlastDeduplicator();
                blastDedup.LoadState(seen);
            }
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                if (blastLingerUntil == null) blastLingerUntil = new Dictionary<string, int>();
                foreach (KeyValuePair<string, int> kv in blastLingerUntil)
                    if (lastHotBlast != null && kv.Key == "blast:" + lastHotBlast.Id)
                        RegisterSmokeSource(new DeclaredSmokeSource
                        {
                            Id = kv.Key, Material = SmokeMaterialKind.Blast, Layer = SmokeLayer.Head,
                            AmountPerStep = RM_BlastAftermathKernel.LingerMass(lastHotBlast.Radius),
                            Cells = new List<IntVec3> { lastHotBlast.Center },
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
