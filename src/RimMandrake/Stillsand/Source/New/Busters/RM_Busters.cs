using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // The sand busters' own rules (0.3.0). "The eruption you triggered": a camp that has been loud on sand for long
    // is answered from below.
    //   - RM_MapComponent_Loudness adds up loud work done on sand (building, mining, drilling, gunfire) and lets it
    //     die away. Only past its threshold can the storyteller's eruption fire; work on rock never counts.
    //   - An eruption comes up through the deep sand on a shoal's rim, as near the loud work as there is such a cell
    //     (RM_BusterGround). Never through rock, never under a roof; through firm sand only when the switch
    //     "Firm sand is safe from below" is off.
    //   - Mounds spread by the same rule (RM_CompSpawnerMounds), not by vanilla's roofed-cave rule.
    //   - One mound sleeps on a shoal's rim of every new map (RM_GenStep_BusterMound): a fight to pick or to walk
    //     round. It opens when something walks close or strikes it (RM_SandBusterMoundThing).
    // Switch: RM_StillsandScope.SandBusters.
    // ════════════════════════════════════════════════════════════════════
    public static class RM_BusterGround
    {
        public static bool IsDeep(IntVec3 c, Map map)
        {
            return c.InBounds(map) && c.GetTerrain(map) == RM_StillsandScope.DeepSand && RM_StillsandScope.DeepSand != null;
        }

        public static bool IsFirmSand(IntVec3 c, Map map)
        {
            if (!c.InBounds(map)) return false;
            string n = c.GetTerrain(map).defName;
            return n == "Sand" || n == "SoftSand";
        }

        public static bool IsSand(IntVec3 c, Map map)
        {
            return IsDeep(c, map) || IsFirmSand(c, map);
        }

        /// <summary>Deep sand that touches firm sand: the rim of a shoal.</summary>
        public static bool Rim(IntVec3 c, Map map)
        {
            if (!IsDeep(c, map)) return false;
            for (int i = 0; i < 8; i++)
            {
                if (IsFirmSand(c + GenAdj.AdjacentCells[i], map)) return true;
            }
            return false;
        }

        public static bool MoundNear(IntVec3 c, Map map, float radius)
        {
            foreach (Thing t in map.listerThings.ThingsOfDef(RM_StillsandDefOf.RM_SandBusterMound))
            {
                if (t.Position.InHorDistOf(c, radius)) return true;
            }
            foreach (Thing t in map.listerThings.ThingsOfDef(RM_StillsandDefOf.RM_SandBusterTunnel))
            {
                if (t.Position.InHorDistOf(c, radius)) return true;
            }
            return false;
        }

        public static bool EruptOk(IntVec3 c, Map map)
        {
            if (!c.InBounds(map) || c.Fogged(map) || c.Roofed(map) || !c.Standable(map) || c.GetEdifice(map) != null) return false;
            if (c.DistanceToEdge(map) < 6) return false;
            if (!(RM_StillsandScope.FirmSandSafe ? Rim(c, map) : IsSand(c, map))) return false;
            return !MoundNear(c, map, 3.4f);
        }

        /// <summary>A cell to come up through: the nearest dozen fitting cells round <paramref name="near"/>, one at random.</summary>
        public static bool TryFindEruptionCell(Map map, IntVec3 near, float minDist, float maxDist, out IntVec3 cell)
        {
            List<IntVec3> found = new List<IntVec3>();
            int n = GenRadial.NumCellsInRadius(Mathf.Min(maxDist, GenRadial.MaxRadialPatternRadius - 1f));
            for (int i = 0; i < n && found.Count < 12; i++)
            {
                IntVec3 c = near + GenRadial.RadialPattern[i];
                if (c.InHorDistOf(near, minDist)) continue;
                if (EruptOk(c, map)) found.Add(c);
            }
            if (found.Count == 0)
            {
                cell = IntVec3.Invalid;
                return false;
            }
            cell = found.RandomElement();
            return true;
        }

        /// <summary>Where the camp is, when no loud work has been heard yet.</summary>
        public static IntVec3 CampCentre(Map map)
        {
            RM_MapComponent_Loudness loud = map.GetComponent<RM_MapComponent_Loudness>();
            if (loud != null && loud.HasCentre) return loud.Centre;
            Pawn p = map.mapPawns.FreeColonistsSpawned.FirstOrDefault();
            if (p != null) return p.Position;
            Thing b = map.listerBuildings.allBuildingsColonist.FirstOrDefault();
            return b != null ? b.Position : map.Center;
        }
    }

    public class RM_MapComponent_Loudness : MapComponent
    {
        public const float Threshold = 400f, Max = 1000f, DecayPerCheck = 0.4f;
        public const int Interval = 250;

        public float level;
        private float cx = -1f, cz = -1f;
        private bool told;
        public int lastLoud;      // probe: loud workers at the last check

        public RM_MapComponent_Loudness(Map map) : base(map) { }

        public bool HasCentre => cx >= 0f;
        public IntVec3 Centre => new IntVec3(Mathf.RoundToInt(cx), 0, Mathf.RoundToInt(cz));
        public bool Ripe => level >= Threshold;

        public override void ExposeData()
        {
            Scribe_Values.Look(ref level, "rmLoudLevel", 0f);
            Scribe_Values.Look(ref cx, "rmLoudX", -1f);
            Scribe_Values.Look(ref cz, "rmLoudZ", -1f);
            Scribe_Values.Look(ref told, "rmLoudTold", false);
        }

        public static bool Loud(Pawn p)
        {
            JobDriver d = p.jobs?.curDriver;
            if (d is JobDriver_Mine || d is JobDriver_ConstructFinishFrame || d is JobDriver_Deconstruct || d is JobDriver_OperateDeepDrill
                || d is JobDriver_Repair || d is JobDriver_Uninstall || d is JobDriver_AffectFloor)
            {
                return !p.pather.Moving;
            }
            Stance_Busy busy = p.stances?.curStance as Stance_Busy;
            return busy?.verb != null && !busy.verb.IsMeleeAttack;
        }

        public override void MapComponentTick()
        {
            if ((Find.TickManager.TicksGame + map.uniqueID * 37) % Interval != 0) return;
            if (!RM_StillsandScope.SandBusters || !RM_StillsandScope.IsStillsand(map))
            {
                return;
            }
            int n = 0;
            float sx = 0f, sz = 0f;
            List<Pawn> pawns = map.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer);
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (p.Downed || !RM_BusterGround.IsSand(p.Position, map) || !Loud(p)) continue;
                n++;
                sx += p.Position.x;
                sz += p.Position.z;
            }
            lastLoud = n;
            if (n > 0)
            {
                float mx = sx / n, mz = sz / n;
                if (cx < 0f) { cx = mx; cz = mz; }
                else { cx = Mathf.Lerp(cx, mx, 0.05f); cz = Mathf.Lerp(cz, mz, 0.05f); }
            }
            level = Mathf.Clamp(level + n - DecayPerCheck, 0f, Max);
            if (!told && level >= Threshold * 0.6f)
            {
                told = true;
                if (map.IsPlayerHome)
                {
                    Messages.Message("You feel it through your boots: each hammer blow is answered, faintly, from far below the camp.",
                        new LookTargets(new TargetInfo(HasCentre ? Centre : map.Center, map)), MessageTypeDefOf.CautionInput, historical: false);
                }
            }
            else if (told && level < Threshold * 0.25f)
            {
                told = false;
            }
        }

        public void Spent()
        {
            level = 0f;
            told = false;
        }
    }

    /// <summary>The mound. A mound laid down with the map sleeps under an open sky (vanilla's hive wakes the moment
    /// it is not fogged) and opens when something walks close, or strikes it. It leaves a scar when it is broken.</summary>
    public class RM_SandBusterMoundThing : Hive
    {
        public bool sleeper;
        public const float WakeRadius = 7.9f;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref sleeper, "rmSleeper", false);
        }

        protected override void TickInterval(int delta)
        {
            if (sleeper && Spawned && CompDormant != null && !CompDormant.Awake)
            {
                if (this.IsHashIntervalTick(60, delta) && RM_StillsandScope.SandBusters && SomebodyClose())
                {
                    Open();
                }
                return;
            }
            if (sleeper)
            {
                // woken some other way (struck, a wall raised beside it, another mound's call): it opens the same way
                Opened();
            }
            CompSpawnerPawn brood = PawnSpawner;
            if (brood != null) brood.canSpawnPawns = RM_StillsandScope.SandBusters;      // switched off: no new brood
            base.TickInterval(delta);
        }

        private bool SomebodyClose()
        {
            IReadOnlyList<Pawn> pawns = Map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                // people, their animals and raiders wake it; the wild herds walk past (they would open it before anybody saw it sleep)
                if (p.Faction == null || p.Faction == Faction || p.BodySize < 0.5f || p.Downed || !p.Position.InHorDistOf(Position, WakeRadius)) continue;
                if (p.IsPsychologicallyInvisible()) continue;      // a swimmer under the sand
                return true;
            }
            return false;
        }

        public void Open()
        {
            CompDormant?.WakeUp();
            Opened();
        }

        private void Opened()
        {
            sleeper = false;
            GetComp<CompSpawnerHives>()?.CalculateNextHiveSpawnTick();
            Messages.Message("The mound has opened.", this, MessageTypeDefOf.ThreatSmall);
        }

        public override void Destroy(DestroyMode mode = DestroyMode.Vanish)
        {
            Map map = Map;
            IntVec3 at = Position;
            bool scar = Spawned && mode != DestroyMode.Vanish;
            base.Destroy(mode);
            if (scar && map != null)
            {
                RM_SandMarks.Place(map, at, DefDatabase<ThingDef>.GetNamedSilentFail("RM_Filth_StillsandFunnel"));
            }
        }
    }

    /// <summary>One sleeping mound on a shoal's rim, far from where the crew lands.</summary>
    public class RM_GenStep_BusterMound : GenStep
    {
        public float minFromStart = 45f;
        public float chance = 1f;

        public override int SeedPart => 915530277;

        public override void Generate(Map map, GenStepParams parms)
        {
            if (!RM_StillsandScope.SandBusters || !Rand.Chance(chance) || Faction.OfInsects == null) return;
            string r = Place(map, RM_MapGenUtil.StartOr(map, map.Center), minFromStart);
            Log.Message("[RM Stillsand] sleeping buster mound: " + r);
        }

        public static string Place(Map map, IntVec3 start, float minFromStart)
        {
            List<IntVec3> rim = new List<IntVec3>();
            foreach (IntVec3 c in map.AllCells)
            {
                if (c.DistanceToEdge(map) < 10 || c.InHorDistOf(start, minFromStart) || RM_MapGenUtil.Reserved(c, 4)) continue;
                if (!RM_BusterGround.Rim(c, map) || c.Roofed(map) || !c.Standable(map) || c.GetEdifice(map) != null) continue;
                if (RM_BusterGround.MoundNear(c, map, 20f)) continue;
                rim.Add(c);
            }
            if (rim.Count == 0) return "no shoal rim far enough from " + start;
            return PlaceAt(map, rim.RandomElement());
        }

        public static string PlaceAt(Map map, IntVec3 c)
        {
            RM_SandBusterMoundThing mound = ThingMaker.MakeThing(RM_StillsandDefOf.RM_SandBusterMound) as RM_SandBusterMoundThing;
            if (mound == null) return "the mound's class is not RM_SandBusterMoundThing";
            mound.sleeper = true;
            GenSpawn.Spawn(mound, c, map, WipeMode.Vanish);
            return "at " + c.x + "," + c.z;
        }
    }

    /// <summary>Bridge probes (jawa/static_call, one string each).</summary>
    public static class RM_BusterProbe
    {
        public static string State(string unused)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            RM_MapComponent_Loudness loud = map.GetComponent<RM_MapComponent_Loudness>();
            System.Text.StringBuilder sb = new System.Text.StringBuilder();
            sb.Append("switch=").Append(RM_StillsandScope.SandBusters).Append(" firmSafe=").Append(RM_StillsandScope.FirmSandSafe)
              .Append(" loud=").Append(loud == null ? "none" : loud.level.ToString("0.0") + "/" + RM_MapComponent_Loudness.Threshold + " workers=" + loud.lastLoud
                  + " centre=" + (loud.HasCentre ? loud.Centre.x + "," + loud.Centre.z : "none"));
            foreach (Thing t in map.listerThings.ThingsOfDef(RM_StillsandDefOf.RM_SandBusterTunnel))
            {
                sb.Append(" | tunnel@").Append(t.Position.x).Append(',').Append(t.Position.z).Append(' ').Append(Ground(t.Position, map));
            }
            foreach (Thing t in map.listerThings.ThingsOfDef(RM_StillsandDefOf.RM_SandBusterMound))
            {
                Hive h = t as Hive;
                RM_SandBusterMoundThing m = t as RM_SandBusterMoundThing;
                CompSpawnerPawn sp = h?.PawnSpawner;
                sb.Append(" | mound@").Append(t.Position.x).Append(',').Append(t.Position.z).Append(' ').Append(Ground(t.Position, map))
                  .Append(" class=").Append(t.GetType().Name)
                  .Append(" awake=").Append(h?.CompDormant?.Awake).Append(" sleeper=").Append(m?.sleeper)
                  .Append(" hp=").Append(t.HitPoints)
                  .Append(" brood=").Append(sp == null ? "?" : string.Join(",", sp.spawnedPawns.Where(p => p != null && !p.Dead).Select(p => p.kindDef.defName + (p.Downed ? "(down)" : ""))))
                  .Append(" duty=").Append(sp?.Lord?.CurLordToil?.GetType().Name ?? "none");
            }
            return sb.ToString();
        }

        private static string Ground(IntVec3 c, Map map)
        {
            return RM_BusterGround.Rim(c, map) ? "rim" : RM_BusterGround.IsDeep(c, map) ? "deep" : RM_BusterGround.IsFirmSand(c, map) ? "FIRM" : "OTHER:" + c.GetTerrain(map).defName;
        }

        /// <summary>"n": set the loudness level.</summary>
        public static string Loud(string arg)
        {
            RM_MapComponent_Loudness loud = Find.CurrentMap?.GetComponent<RM_MapComponent_Loudness>();
            if (loud == null) return "no component";
            if (float.TryParse(arg, out float v)) loud.level = v;
            return State("");
        }

        /// <summary>"" = by the finder round the camp; "x,z" = round that cell; ",points" optional third.</summary>
        public static string Erupt(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            IncidentDef def = DefDatabase<IncidentDef>.GetNamedSilentFail("RM_SandBusterEruption");
            if (def == null) return "no incident def";
            string[] a = (arg ?? "").Split(',');
            IntVec3 near = a.Length >= 2 && int.TryParse(a[0], out int x) && int.TryParse(a[1], out int z) ? new IntVec3(x, 0, z) : RM_BusterGround.CampCentre(map);
            float points = a.Length >= 3 && float.TryParse(a[2], out float pts) ? pts : 300f;
            if (!RM_BusterGround.TryFindEruptionCell(map, near, 4f, 50f, out IntVec3 cell)) return "no cell to come up through near " + near;
            IncidentParms parms = new IncidentParms { target = map, points = points, infestationLocOverride = cell, forced = true };
            bool staged = a.Length >= 4 && a[3] == "staged";
            if (staged && !RM_StillsandScope.SandBusters) return "fired=False switched off";
            bool ok = staged && def.Worker is RM_IncidentWorker_SandBusterEruption w ? w.Staged(parms) : def.Worker.TryExecute(parms);
            return "fired=" + ok + " near=" + near.x + "," + near.z + " " + State("");
        }

        /// <summary>"x,z": a sleeping mound there; "" = by the map generator's rule.</summary>
        public static string Mound(string arg)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "no map";
            string[] a = (arg ?? "").Split(',');
            if (a.Length >= 2 && int.TryParse(a[0], out int x) && int.TryParse(a[1], out int z)) return RM_GenStep_BusterMound.PlaceAt(map, new IntVec3(x, 0, z));
            return RM_GenStep_BusterMound.Place(map, RM_BusterGround.CampCentre(map), 45f);
        }
    }
}
