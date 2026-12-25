using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    // SANDBUSTER_CASTES_BUILD_1 — the sand busters (dune_sea.md, "Amendment —
    // the sand busters", owner-ruled 2026-09-24 at NIGHTSIDE_ICE_DESIGN_SITTING_1;
    // castes drafted at the 2026-09-27 STILLSAND_DESIGN_SITTING_1, Q9/Q14).
    //
    // A near-verbatim re-skin of RimWorld.IncidentWorker_Infestation (read via
    // RimSage against the decompiled 1.6 source, 2026-09-27) — same points math,
    // same letter/slowdown behaviour, same escalating-mound shape. The two
    // differences from copying that class outright:
    //
    //   1. RimWorld.HiveUtility.TotalSpawnedHivesCount(map) counts
    //      map.listerThings.ThingsOfDef(ThingDefOf.Hive) — an EXACT def match,
    //      not a type check. RM_SandBusterMound is a different ThingDef (even
    //      though its thingClass is the same RimWorld.Hive), so that vanilla
    //      cap-counter would always read 0 for us and never actually cap
    //      anything. This worker re-derives the same 30-mound cap against our
    //      own def instead. The mounds' own breeding (CompSpawnerHives) has the
    //      same blind cap; RM_CompSpawnerMounds at the bottom of this file fixes it.
    //   2. InfestationUtility.SpawnTunnels hardcodes ThingDefOf.TunnelHiveSpawner.
    //      SpawnMounds() below is the same shape, spawning
    //      RM_StillsandDefOf.RM_SandBusterTunnel instead — whose thingClass
    //      (RM_SandBusterTunnelSpawner) is itself a TunnelHiveSpawner subclass,
    //      so the reused CompSpawnerHives.FindChildHiveLocation() and
    //      InfestationCellFinder.TryFindCell()'s `is Hive`/`is TunnelHiveSpawner`
    //      type checks still correctly see our own erupted mounds/markers as
    //      blockers for later placements in the same call.
    //
    // Confinement to the Dune Sea is NOT done here — it is the IncidentDef's own
    // <allowedBiomes><li>RM_Stillsand</li></allowedBiomes>, checked engine-side
    // in IncidentWorker.CanFireNow before CanFireNowSub ever runs (RimWorld/
    // IncidentDef.cs + IncidentWorker.cs, RimSage-read). No C# biome check is
    // needed or present in this class.
    public class RM_IncidentWorker_SandBusterEruption : IncidentWorker
    {
        // Mirrors IncidentWorker_Infestation.HivePoints exactly (one mound per
        // 220 threat points, minimum one).
        public const float MoundPoints = 220f;

        public const int MaxMoundsPerMap = 30;

        public static readonly SimpleCurve PointsFactorCurve = new SimpleCurve
        {
            new CurvePoint(0f, 0.7f),
            new CurvePoint(5000f, 0.45f)
        };

        protected override bool CanFireNowSub(IncidentParms parms)
        {
            Map map = (Map)parms.target;
            if (!base.CanFireNowSub(parms))
            {
                return false;
            }
            if (Faction.OfInsects == null)
            {
                return false;
            }
            if (map.listerThings.ThingsOfDef(RM_StillsandDefOf.RM_SandBusterMound).Count >= MaxMoundsPerMap)
            {
                return false;
            }
            // 0.3.0: its own rules (New/Busters). Only a camp that has been loud on sand for long is answered, and
            // only where there is deep sand on a shoal's rim to come up through.
            if (!RM_StillsandScope.SandBusters)
            {
                return false;
            }
            RM_MapComponent_Loudness loud = map.GetComponent<RM_MapComponent_Loudness>();
            if (loud == null || !loud.Ripe)
            {
                return false;
            }
            return RM_BusterGround.TryFindEruptionCell(map, RM_BusterGround.CampCentre(map), 6f, 50f, out _);
        }

        /// <summary>A staged scene (walk station): the same eruption, not through the storyteller's door.</summary>
        public bool Staged(IncidentParms parms) { return TryExecuteWorker(parms); }

        protected override bool TryExecuteWorker(IncidentParms parms)
        {
            Map map = (Map)parms.target;
            parms.points *= PointsFactorCurve.Evaluate(parms.points);
            int moundCount = Mathf.Max(GenMath.RoundRandom(parms.points / MoundPoints), 1);
            // The per-map cap is a real cap: existing mounds and tunnels still digging count against it.
            int room = MaxMoundsPerMap
                       - map.listerThings.ThingsOfDef(RM_StillsandDefOf.RM_SandBusterMound).Count
                       - map.listerThings.ThingsOfDef(RM_StillsandDefOf.RM_SandBusterTunnel).Count;
            if (room <= 0)
            {
                return false;
            }
            moundCount = Mathf.Min(moundCount, room);
            Thing thing = SpawnMounds(moundCount, map, parms.infestationLocOverride);
            if (thing == null)
            {
                return false;
            }
            map.GetComponent<RM_MapComponent_Loudness>()?.Spent();
            SendStandardLetter(parms, thing);
            Find.TickManager.slower.SignalForceNormalSpeedShort();
            return true;
        }

        // Same shape as InfestationUtility.SpawnTunnels, targeting
        // RM_SandBusterTunnel instead of ThingDefOf.TunnelHiveSpawner.
        private static Thing SpawnMounds(int moundCount, Map map, IntVec3? overrideLoc)
        {
            IntVec3 loc;
            if (overrideLoc.HasValue)
            {
                loc = overrideLoc.Value;
            }
            else if (!RM_BusterGround.TryFindEruptionCell(map, RM_BusterGround.CampCentre(map), 6f, 50f, out loc))
            {
                return null;
            }
            if (!loc.IsValid)
            {
                return null;
            }

            ThingDef tunnelDef = RM_StillsandDefOf.RM_SandBusterTunnel;
            ThingDef moundDef = RM_StillsandDefOf.RM_SandBusterMound;
            CompProperties_SpawnerHives hiveProps = moundDef.GetCompProperties<CompProperties_SpawnerHives>();

            Thing spawnedMarker = GenSpawn.Spawn(ThingMaker.MakeThing(tunnelDef), loc, map, WipeMode.FullRefund);
            for (int i = 0; i < moundCount - 1; i++)
            {
                // Vanilla passes infestationLocOverride.HasValue here: a forced spot may be unroofed.
                if (RM_BusterGround.TryFindEruptionCell(map, loc, 3.5f, 14f, out IntVec3 childLoc))
                {
                    spawnedMarker = GenSpawn.Spawn(ThingMaker.MakeThing(tunnelDef), childLoc, map, WipeMode.FullRefund);
                }
            }
            return spawnedMarker;
        }
    }

    // SANDBUSTER_MOUND_BREED_CAP_FIX: a mound's reproduction. Vanilla CompSpawnerHives stops a hive breeding at
    // HiveUtility.TotalSpawnedHivesCount(map) >= 30, which counts ThingDefOf.Hive only and so reads 0 on a map of
    // sand buster mounds: they bred without limit. This is the same comp held at the same cap counted against our
    // own mound def. At the cap it does what vanilla does when CanSpawnChildHive is false: when the breeding tick
    // comes, it re-rolls the next one instead of breeding, and the inspect line goes quiet.
    // Wired by <compClass> on RM_SandBusterMound's CompProperties_SpawnerHives.
    public class RM_CompSpawnerMounds : CompSpawnerHives
    {
        // Resolved guarded: a renamed field logs once and falls back to holding the comp still at the cap.
        private static readonly AccessTools.FieldRef<CompSpawnerHives, int> NextSpawnTick = ResolveNextSpawnTick();

        private static AccessTools.FieldRef<CompSpawnerHives, int> ResolveNextSpawnTick()
        {
            try
            {
                return AccessTools.FieldRefAccess<CompSpawnerHives, int>("nextHiveSpawnTick");
            }
            catch (System.Exception e)
            {
                Log.Error("[RimMandrake.Stillsand] RM_CompSpawnerMounds: CompSpawnerHives.nextHiveSpawnTick not found ("
                          + e.Message + "); a capped mound will hold still and breed the moment the cap frees.");
                return null;
            }
        }

        public static bool AtCap(Map map)
        {
            return map != null && map.listerThings.ThingsOfDef(RM_StillsandDefOf.RM_SandBusterMound).Count
                   >= RM_IncidentWorker_SandBusterEruption.MaxMoundsPerMap;
        }

        public override void CompTick()
        {
            if (!RM_StillsandScope.SandBusters)
            {
                return;     // switched off: nothing spreads
            }
            // Its own spread: through the sand by the eruption's rule, not vanilla's roofed cave.
            CompCanBeDormant dormant = parent.GetComp<CompCanBeDormant>();
            if (parent.Spawned && !AtCap(parent.Map) && NextSpawnTick != null && (dormant == null || dormant.Awake)
                && Find.TickManager.TicksGame >= NextSpawnTick(this))
            {
                if (canSpawnHives && Find.Storyteller.difficulty.enemyReproductionRateFactor > 0f
                    && RM_BusterGround.TryFindEruptionCell(parent.Map, parent.Position, 3.5f, 10f, out IntVec3 loc)
                    && TrySpawnChildHive(loc, out Hive born))
                {
                    Messages.Message("A second mound has risen out of the sand beside the first.", born, MessageTypeDefOf.NegativeEvent);
                }
                else
                {
                    CalculateNextHiveSpawnTick();
                }
                return;
            }
            if (parent.Spawned && AtCap(parent.Map))
            {
                if (NextSpawnTick != null && Find.TickManager.TicksGame >= NextSpawnTick(this))
                {
                    CalculateNextHiveSpawnTick();
                }
                return;
            }
            base.CompTick();
        }

        public override string CompInspectStringExtra()
        {
            if (canSpawnHives && Find.Storyteller.difficulty.enemyReproductionRateFactor > 0f
                && parent.Spawned && AtCap(parent.Map))
            {
                return null;
            }
            return base.CompInspectStringExtra();
        }
    }
}
