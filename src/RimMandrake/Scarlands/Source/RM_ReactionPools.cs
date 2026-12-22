using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Scarlands
{
    // WARSCAR_RAINBOW_POOLS_1. A reaction-liquor pool cycles through four phases over a day: scenery and danger, nothing
    // is drawn from it. The phase shows as a tint on every pool cell AND a per-phase icon (colour-blind safe). The
    // terrain is FlowWorks' RM_ReactionLiquorShallow/Deep (registry row RM_Liquid_ReactionLiquor), which burns whoever
    // wades in it; with FlowWorks absent no pool is placed. A corpse lying in a pool dissolves to bone filth.

    [DefOf]
    public static class RM_PoolDefOf
    {
        public static ThingDef RM_ReactionPool;
        public static ThingDef RM_FilthBone;
        static RM_PoolDefOf() { DefOfHelper.EnsureInitializedInCtor(typeof(RM_PoolDefOf)); }
    }

    public static class PoolPhase
    {
        public const int Count = 4;
        public static readonly string[] IconPaths =
        {
            "Things/Effect/RM_PoolPhaseIcon_Amber", "Things/Effect/RM_PoolPhaseIcon_Violet",
            "Things/Effect/RM_PoolPhaseIcon_Green", "Things/Effect/RM_PoolPhaseIcon_Bloom"
        };
        public static readonly Color[] Tints =
        {
            new Color(0.95f, 0.65f, 0.15f, 0.38f), new Color(0.55f, 0.25f, 0.85f, 0.38f),
            new Color(0.55f, 0.95f, 0.6f, 0.38f), new Color(1f, 0.4f, 0.75f, 0.38f)
        };
        public const int DissolveTicks = 60000;       // a day

        public static int CycleTicks { get { return Mathf.Max(1000, Mathf.RoundToInt(RM_WarscarSettings.poolCycleHours * 2500f)); } }
        public static int QuarterTicks { get { return Mathf.Max(250, CycleTicks / Count); } }
        public static bool IsPoolTerrain(TerrainDef t) { return t != null && t.defName.StartsWith("RM_ReactionLiquor"); }
    }

    // One per pool: its phase clock and the drawing of tint and icon.
    public class Thing_ReactionPool : ThingWithComps
    {
        public int offsetTicks;
        private List<IntVec3> cells = new List<IntVec3>();
        private static readonly Dictionary<int, Material> tintMats = new Dictionary<int, Material>();
        private static readonly Dictionary<int, Material> iconMats = new Dictionary<int, Material>();

        public List<IntVec3> Cells { get { return cells; } }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref offsetTicks, "offsetTicks", 0);
        }

        public override void SpawnSetup(Map map, bool respawningAfterLoad)
        {
            base.SpawnSetup(map, respawningAfterLoad);
            cells.Clear();
            foreach (IntVec3 c in GenRadial.RadialCellsAround(Position, 10f, true))
                if (c.InBounds(map) && PoolPhase.IsPoolTerrain(c.GetTerrain(map))) cells.Add(c);
            MapComponent_ReactionPools comp = map.GetComponent<MapComponent_ReactionPools>();
            if (comp != null) comp.Register(this);
        }

        public override void DeSpawn(DestroyMode mode = DestroyMode.Vanish)
        {
            Map m = Map;
            base.DeSpawn(mode);
            MapComponent_ReactionPools comp = m == null ? null : m.GetComponent<MapComponent_ReactionPools>();
            if (comp != null) comp.Unregister(this);
        }

        public int Phase()
        {
            int q = PoolPhase.QuarterTicks;
            int v = (Find.TickManager.TicksGame + offsetTicks) / q;
            return ((v % PoolPhase.Count) + PoolPhase.Count) % PoolPhase.Count;
        }

        protected override void DrawAt(Vector3 drawLoc, bool flip = false)
        {
            if (!Spawned || cells.Count == 0) return;
            int phase = Phase();
            Material tint;
            if (!tintMats.TryGetValue(phase, out tint))
            {
                tint = MaterialPool.MatFrom(BaseContent.WhiteTex, ShaderDatabase.Transparent, PoolPhase.Tints[phase]);
                tintMats[phase] = tint;
            }
            float y = AltitudeLayer.FloorEmplacement.AltitudeFor();
            for (int i = 0; i < cells.Count; i++)
            {
                if (!PoolPhase.IsPoolTerrain(cells[i].GetTerrain(Map))) continue;   // liquor replaced since spawn: no tint
                Vector3 p = cells[i].ToVector3Shifted();
                p.y = y;
                Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(p, Quaternion.identity, Vector3.one), tint, 0);
            }
            Material icon;
            if (!iconMats.TryGetValue(phase, out icon))
            {
                icon = MaterialPool.MatFrom(PoolPhase.IconPaths[phase], ShaderDatabase.Transparent);
                iconMats[phase] = icon;
            }
            Vector3 centre = Position.ToVector3Shifted();
            centre.y = AltitudeLayer.MetaOverlays.AltitudeFor();
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(centre, Quaternion.identity, new Vector3(3f, 1f, 3f)), icon, 0);
        }
    }

    // Registers pools, and dissolves corpses lying in one to bone filth over a day (never to nothing).
    public class MapComponent_ReactionPools : MapComponent
    {
        private readonly List<Thing_ReactionPool> pools = new List<Thing_ReactionPool>();
        private Dictionary<int, int> corpseSince = new Dictionary<int, int>();

        public MapComponent_ReactionPools(Map map) : base(map) { }

        public List<Thing_ReactionPool> Pools { get { return pools; } }
        public void Register(Thing_ReactionPool p) { if (!pools.Contains(p)) pools.Add(p); }
        public void Unregister(Thing_ReactionPool p) { pools.Remove(p); }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Collections.Look(ref corpseSince, "corpseSince", LookMode.Value, LookMode.Value);
            if (corpseSince == null) corpseSince = new Dictionary<int, int>();
        }

        public override void MapComponentTick()
        {
            int now = Find.TickManager.TicksGame;
            if (now % 250 != 0 || pools.Count == 0 || !RM_WarscarSettings.poolsEnabled) return;
            HashSet<int> seen = new HashSet<int>();
            List<Corpse> dissolve = null;
            for (int i = 0; i < pools.Count; i++)
            {
                List<IntVec3> cells = pools[i].Cells;
                for (int k = 0; k < cells.Count; k++)
                {
                    if (!PoolPhase.IsPoolTerrain(cells[k].GetTerrain(map))) continue;   // liquor replaced since spawn
                    List<Thing> things = map.thingGrid.ThingsListAtFast(cells[k]);
                    for (int t = 0; t < things.Count; t++)
                    {
                        Corpse c = things[t] as Corpse;
                        if (c == null) continue;
                        seen.Add(c.thingIDNumber);
                        int since;
                        if (!corpseSince.TryGetValue(c.thingIDNumber, out since)) { corpseSince[c.thingIDNumber] = now; continue; }
                        if (now - since >= PoolPhase.DissolveTicks)
                        {
                            if (dissolve == null) dissolve = new List<Corpse>();
                            dissolve.Add(c);
                        }
                    }
                }
            }
            List<int> stale = null;
            foreach (int id in corpseSince.Keys)
                if (!seen.Contains(id)) { if (stale == null) stale = new List<int>(); stale.Add(id); }
            if (stale != null) for (int i = 0; i < stale.Count; i++) corpseSince.Remove(stale[i]);
            if (dissolve == null) return;
            for (int i = 0; i < dissolve.Count; i++)
            {
                Corpse c = dissolve[i];
                if (c.Destroyed || !c.Spawned) continue;
                IntVec3 at = c.Position;
                float size = c.InnerPawn != null ? c.InnerPawn.BodySize : 1f;
                if (c.InnerPawn != null)
                {
                    if (c.InnerPawn.apparel != null) c.InnerPawn.apparel.DropAll(at);
                    if (c.InnerPawn.equipment != null) c.InnerPawn.equipment.DropAllEquipment(at);
                    // Corpse.Destroy -> PostCorpseDestroy destroys the inventory: drop it while the corpse is still spawned.
                    if (c.InnerPawn.inventory != null) c.InnerPawn.inventory.DropAllNearPawn(at);
                }
                c.Destroy();
                FilthMaker.TryMakeFilth(at, map, RM_PoolDefOf.RM_FilthBone, Mathf.Clamp(Mathf.RoundToInt(size * 2f), 1, 5));
                corpseSince.Remove(c.thingIDNumber);
            }
        }
    }

    // Puts 1..poolsPerMap pools on the map: a blob of shallow liquor with a deep core.
    public class GenStep_ReactionPools : GenStep
    {
        public override int SeedPart { get { return 84921913; } }

        public override void Generate(Map map, GenStepParams parms)
        {
            if (!RM_WarscarSettings.poolsEnabled) return;
            TerrainDef shallow = DefDatabase<TerrainDef>.GetNamedSilentFail("RM_ReactionLiquorShallow");
            TerrainDef deep = DefDatabase<TerrainDef>.GetNamedSilentFail("RM_ReactionLiquorDeep");
            if (shallow == null || deep == null) return;   // FlowWorks absent: no pool terrain exists
            int want = Rand.RangeInclusive(1, Mathf.Clamp(Mathf.RoundToInt(RM_WarscarSettings.poolsPerMap), 1, 3));
            List<IntVec3> centres = new List<IntVec3>();
            for (int attempt = 0; attempt < 200 && centres.Count < want; attempt++)
            {
                IntVec3 c = new IntVec3(Rand.RangeInclusive(16, map.Size.x - 17), 0, Rand.RangeInclusive(16, map.Size.z - 17));
                float r = Rand.Range(3.2f, 4.6f);
                bool ok = true;
                for (int i = 0; i < centres.Count && ok; i++) if (centres[i].DistanceTo(c) < 24f) ok = false;
                if (!ok) continue;
                foreach (IntVec3 cell in GenRadial.RadialCellsAround(c, r + 2f, true))
                {
                    if (!cell.InBounds(map) || cell.GetEdifice(map) != null || cell.Roofed(map) || !cell.Standable(map)
                        || cell.GetTerrain(map).IsWater || cell.GetFirstItem(map) != null) { ok = false; break; }
                }
                if (!ok) continue;
                float lobe = Rand.Range(0f, 6.28f);
                foreach (IntVec3 cell in GenRadial.RadialCellsAround(c, r * 1.3f, true))
                {
                    Vector3 d = (cell - c).ToVector3();
                    float ang = Mathf.Atan2(d.z, d.x);
                    float edge = r * (1f + 0.25f * Mathf.Sin(ang * 3f + lobe));
                    float dist = d.magnitude;
                    if (dist > edge) continue;
                    Plant pl = cell.GetPlant(map);
                    if (pl != null) pl.Destroy();
                    map.terrainGrid.SetTerrain(cell, dist <= edge * 0.55f ? deep : shallow);
                }
                Thing_ReactionPool pool = (Thing_ReactionPool)ThingMaker.MakeThing(RM_PoolDefOf.RM_ReactionPool);
                pool.offsetTicks = Rand.Range(0, PoolPhase.CycleTicks);
                GenSpawn.Spawn(pool, c, map);
                centres.Add(c);
            }
        }
    }
}
