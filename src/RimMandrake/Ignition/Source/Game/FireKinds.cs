// The ten kinds of fire on the map (0.2.0): every Fire thing carries its kind (CompRM_IgnitionFireKind, saved with it), read
// from what burns in its cell and changed only when that fuel really changes. The map keeps the kind of each burning cell.
// The numbers are Kernel/RM_FireKindKernel.cs, the choice of kind Game/FireKindOf.cs, the drawing Game/FireKindDraw.cs.
using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    public class CompProperties_RM_IgnitionFireKind : CompProperties
    {
        public CompProperties_RM_IgnitionFireKind() { compClass = typeof(CompRM_IgnitionFireKind); }
    }

    public class CompRM_IgnitionFireKind : ThingComp
    {
        private static readonly AccessTools.FieldRef<CompGlower, ColorInt?> GlowColorOf = AccessTools.FieldRefAccess<CompGlower, ColorInt?>("glowColorOverride");
        private static readonly AccessTools.FieldRef<CompGlower, float?> GlowRadiusOf = AccessTools.FieldRefAccess<CompGlower, float?>("glowRadiusOverride");

        public RM_FireKind kind;
        /// <summary>This one flame keeps the base game's look (the comparison station of a walk).</summary>
        public bool plainLook;
        /// <summary>The flame leans east (the wind blows that way): turned only by a wind that has clearly changed side.</summary>
        public bool leansWest;
        private IntVec3 lightAt = IntVec3.Invalid;
        private bool smallLight;
        private int gridIndex = -1;

        public Fire Fire => (Fire)parent;
        public RM_FireKindProfile Profile => RM_FireKindKernel.Of(kind);

        /// <summary>The comp of a fire: the first of its comps (RM_FireKindInjector), else a search.</summary>
        public static CompRM_IgnitionFireKind Of(Fire f)
        {
            List<ThingComp> all = f.AllComps;
            return (all.Count > 0 ? all[0] as CompRM_IgnitionFireKind : null) ?? f.GetComp<CompRM_IgnitionFireKind>();
        }

        public static RM_FireKind KindOf(Fire f) => Of(f)?.kind ?? RM_FireKind.None;

        public override void PostExposeData()
        {
            Scribe_Values.Look(ref kind, "rmFireKind", RM_FireKind.None);
            Scribe_Values.Look(ref plainLook, "rmFirePlainLook", false);
        }

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            // before the glower's own setup (this comp is first): the light goes on once, in the right colour
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.OfFast(parent.Map);
            if (kind == RM_FireKind.None || !respawningAfterLoad) kind = Read(m);
            TakeCell(m);
            SetLight(false);
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish) => LeaveCell(RM_IgnitionMapComponent.OfFast(map));

        /// <summary>The kind of what burns here now. Nothing left to burn (a front's flame on spent ground): what it was.</summary>
        private RM_FireKind Read(RM_IgnitionMapComponent m)
        {
            RM_FireKind now;
            if (Fire.parent is Pawn p) now = RM_FireKindOf.PawnBurning(p, out _);
            else if (Fire.parent != null) now = RM_FireKindOf.Thing(Fire.parent);
            else now = m != null ? m.BurningKindAt(parent.Position) : RM_FireKind.None;
            if (now != RM_FireKind.None) return now;
            return kind != RM_FireKind.None ? kind : RM_FireKind.Grass;
        }

        private void TakeCell(RM_IgnitionMapComponent m)
        {
            if (m == null || Fire.parent != null) return;
            gridIndex = m.Idx(parent.Position);
            m.NoteKind(gridIndex, kind, Fire.fireSize);
        }

        private void LeaveCell(RM_IgnitionMapComponent m)
        {
            if (gridIndex >= 0) m?.LeaveKind(gridIndex);
            gridIndex = -1;
        }

        /// <summary>After each of the fire's own tick intervals (15 ticks; Patch_Fire_TickInterval).</summary>
        public void Step(int delta)
        {
            if (!parent.Spawned) return;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.OfFast(parent.Map);
            bool full = parent.IsHashIntervalTick(150, delta);
            if (full || Fire.parent is Pawn)
            {
                RM_FireKind now = Read(m);
                if (now != kind) SetKind(now, m);
            }
            if (gridIndex >= 0)
            {
                m?.NoteKind(gridIndex, kind, Fire.fireSize);
                if (full && kind == RM_FireKind.Chemfuel && smallLight != !LeadsPool(m)) SetLight(true);
            }
            else if (Fire.parent != null && lightAt.IsValid && (lightAt - parent.Position).LengthHorizontalSquared >= 4)
                SetLight(true);   // the light goes with the burning creature
            if (full && m != null)
            {
                double vx = m.WeatherWindX;
                if (Math.Abs(vx) > 0.6) leansWest = vx < 0;
            }
        }

        private void SetKind(RM_FireKind k, RM_IgnitionMapComponent m)
        {
            kind = k;
            if (gridIndex >= 0) m?.NoteKind(gridIndex, kind, Fire.fireSize);
            SetLight(true);
            KindChanges++;
        }

        /// <summary>How often a standing fire changed its kind since the game started (a dev read: no flicker between kinds).</summary>
        public static int KindChanges;

        private bool LeadsPool(RM_IgnitionMapComponent m) => m == null || Fire.parent != null || m.LeadsPool(parent.Position);

        /// <summary>The colour and the reach of its light. One flame of a pool's block throws the great light, the others a
        /// small one (a hundred great lights on one pool would cost and show nothing more).</summary>
        public void SetLight(bool lit)
        {
            var glow = parent.GetComp<CompGlower>();
            if (glow == null) return;
            RM_FireKindProfile p = RM_IgnitionSettings.fireKindsLookEnabled && !plainLook ? Profile : null;
            if (p == null) { GlowColorOf(glow) = null; GlowRadiusOf(glow) = null; smallLight = false; }
            else
            {
                smallLight = kind == RM_FireKind.Chemfuel && !LeadsPool(RM_IgnitionMapComponent.OfFast(parent.Map));
                float reach = smallLight ? 3f : (float)p.LightRadius * (Fire.parent != null && kind == RM_FireKind.Chemfuel ? 0.75f : 1f);
                if (Fire.parent is Pawn) reach = Mathf.Max(reach, 4f);   // a burning creature is easy to see at night
                GlowColorOf(glow) = new ColorInt(p.LightR, p.LightG, p.LightB, 0);
                GlowRadiusOf(glow) = Mathf.Max(1.5f, reach * RM_IgnitionSettings.fireKindLightScale);
            }
            lightAt = parent.Position;
            if (lit && parent.Spawned && glow.Glows) glow.ForceRegister(parent.Map);
        }

        public override string CompInspectStringExtra() => null;
    }

    /// <summary>Fuel on a creature's skin and clothes: while any is left it burns as that fuel (RM_IgnitionBurnsAs on the
    /// hediff's def). Alight it burns off in seconds, unlit it dries off in about two hours.</summary>
    public class RM_HediffFuelSoak : HediffWithComps
    {
        public override void TickInterval(int delta)
        {
            base.TickInterval(delta);
            bool burning = pawn.Spawned && pawn.HasAttachment(ThingDefOf.Fire);
            Severity = (float)RM_FireKindKernel.SplashAfter(Severity, delta, burning, RM_IgnitionSettings.splashBurnScale);
        }

        public override bool ShouldRemove => Severity <= 0.0001f;
    }

    /// <summary>The public calls for other mods (all safe by reflection: a kind is given by its name).</summary>
    public static class RM_IgnitionFireKinds
    {
        public static bool On => RM_IgnitionSettings.fireKindsLookEnabled || RM_IgnitionSettings.fireKindsBehaviourEnabled;

        private static Dictionary<RM_FireKind, HediffDef> soaks;

        private static HediffDef SoakDef(RM_FireKind k)
        {
            if (soaks == null)
            {
                soaks = new Dictionary<RM_FireKind, HediffDef>();
                foreach (HediffDef h in DefDatabase<HediffDef>.AllDefsListForReading)
                {
                    var ext = h.GetModExtension<RM_IgnitionBurnsAs>();
                    if (ext != null && typeof(RM_HediffFuelSoak).IsAssignableFrom(h.hediffClass)) soaks[ext.kind] = h;
                }
            }
            return soaks.TryGetValue(k, out HediffDef d) ? d : null;
        }

        /// <summary>Splash a creature with a fuel ("Chemfuel", "Oil", "Strange"): alight it burns as that fuel until it has
        /// burnt off. amount 1 is a full soak. False when the kind has no soak, or the creature cannot burn.</summary>
        public static bool Splash(Pawn p, string kind, float amount) => Splash(p, RM_FireKindKernel.Parse(kind), amount);

        public static bool Splash(Pawn p, RM_FireKind kind, float amount = 1f)
        {
            if (!On || p?.health == null || p.Dead || amount <= 0f || p.GetStatValue(StatDefOf.Flammability) <= 0.01f) return false;
            HediffDef d = SoakDef(kind);
            if (d == null) return false;
            Hediff h = p.health.hediffSet.GetFirstHediffOfDef(d) ?? p.health.AddHediff(d);
            if (h == null) return false;
            h.Severity = Mathf.Max(h.Severity, Mathf.Min(1f, amount));
            return true;
        }

        /// <summary>Declare liquid fuel on a cell, by the name of its kind; on = false takes it away.</summary>
        public static void DeclareSpill(Map map, IntVec3 c, string kind, bool on)
        {
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(map);
            if (m != null && c.InBounds(map)) m.DeclareGroundFuel(c, on, RM_FireKindKernel.Parse(kind));
        }

        /// <summary>The kind burning in a cell now ("None" with no fire).</summary>
        public static string BurningKind(Map map, IntVec3 c)
        {
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(map);
            return (m != null && c.InBounds(map) ? m.StandingKind(m.Idx(c)) : RM_FireKind.None).ToString();
        }
    }

    public partial class RM_IgnitionMapComponent
    {
        private byte[] kindGrid;
        private float[] kindSize;
        private Dictionary<int, RM_FireKind> declaredKind = new Dictionary<int, RM_FireKind>();
        /// <summary>The chemfuel fires standing on the ground now.</summary>
        public int ChemfuelFires { get; private set; }
        /// <summary>Spent ground that is itself fuel (a tar pit) can burn again after a day.</summary>
        public const int SpillGroundRestTicks = 60000;

        public double WeatherWindX => WeatherWind.Vx;

        internal void NoteKind(int i, RM_FireKind k, float size)
        {
            if (i < 0 || i >= map.cellIndices.NumGridCells) return;
            if (kindGrid == null || kindGrid.Length != map.cellIndices.NumGridCells)
            {
                kindGrid = new byte[map.cellIndices.NumGridCells];
                kindSize = new float[map.cellIndices.NumGridCells];
            }
            if (kindGrid[i] != (byte)k)
            {
                if (kindGrid[i] == (byte)RM_FireKind.Chemfuel) ChemfuelFires--;
                if (k == RM_FireKind.Chemfuel) ChemfuelFires++;
                kindGrid[i] = (byte)k;
            }
            kindSize[i] = size;
        }

        // cells where a mod's own drawn flame stands: a Fire that ends there leaves the flame's kind in the grid
        private readonly Dictionary<int, RM_FireKind> drawnFlames = new Dictionary<int, RM_FireKind>();

        internal void NoteFlame(IntVec3 c, RM_FireKind k, bool on)
        {
            int i = map.cellIndices.CellToIndex(c);
            if (on) drawnFlames[i] = k; else drawnFlames.Remove(i);
            var f = c.GetFirstThing(map, ThingDefOf.Fire) as Fire;
            if (f == null || on && CompRM_IgnitionFireKind.KindOf(f) != RM_FireKind.Chemfuel) NoteKind(i, k, on ? 1.2f : 0f);
        }

        internal void LeaveKind(int i)
        {
            bool flame = drawnFlames.TryGetValue(i, out RM_FireKind k);
            NoteKind(i, flame ? k : RM_FireKind.None, flame ? 1.2f : 0f);
        }

        public RM_FireKind StandingKind(int i) => kindGrid != null && i >= 0 && i < kindGrid.Length ? (RM_FireKind)kindGrid[i] : RM_FireKind.None;
        internal float StandingSize(int i) => kindSize != null ? kindSize[i] : 0f;

        /// <summary>The first burning cell of a pool block: it draws the block's great flame and throws its light.</summary>
        internal bool LeadsPool(IntVec3 c)
        {
            RM_FireKindKernel.BlockOf(c.x, c.z, out int bx, out int bz);
            for (int k = 0; k < RM_FireKindKernel.BlockCells; k++)
            {
                int x = bx + k % RM_FireKindKernel.BlockWidth, z = bz + k / RM_FireKindKernel.BlockWidth;
                if (x == c.x && z == c.z) return true;
                if (x >= 0 && z >= 0 && x < map.Size.x && z < map.Size.z && StandingKind(z * map.Size.x + x) == RM_FireKind.Chemfuel) return false;
            }
            return true;
        }

        public void DeclareGroundFuel(IntVec3 c, bool on, RM_FireKind kind)
        {
            DeclareGroundFuel(c, on);
            if (on && kind != RM_FireKind.None) declaredKind[Idx(c)] = kind; else declaredKind.Remove(Idx(c));
        }

        /// <summary>Liquid fuel lying on the cell (declared by a mod, a puddle, a ground that is fuel itself), or None.</summary>
        public RM_FireKind SpillKindAt(IntVec3 c)
        {
            int i = map.cellIndices.CellToIndex(c);
            RM_FireKind k = RM_FireKind.None;
            if (declaredGroundFuel.Count > 0 && declaredGroundFuel.Contains(i))
                k = declaredKind.TryGetValue(i, out RM_FireKind dk) ? dk : RM_FireKind.Chemfuel;
            TerrainDef terr = map.terrainGrid.TerrainAt(i);
            if (terr.modExtensions != null && RM_FireKindOf.TerrainIsSpill(terr)) k = RM_FireKindKernel.Fiercer(k, RM_FireKindOf.Terrain(terr));
            List<Thing> things = map.thingGrid.ThingsListAtFast(i);
            for (int n = 0; n < things.Count; n++)
            {
                ThingDef d = things[n].def;
                if (d.category == ThingCategory.Filth && RM_FireKindOf.IsSpill(d)) k = RM_FireKindKernel.Fiercer(k, RM_FireKindOf.Def(d));
            }
            return k;
        }

        /// <summary>Fuel came to a spent cell after it burned: a new puddle, or a fuel ground that has rested.</summary>
        internal bool SpillSince(int i)
        {
            if (!RM_IgnitionSettings.fireKindsBehaviourEnabled) return false;
            IntVec3 c = CellOf(i);
            List<Thing> things = map.thingGrid.ThingsListAtFast(i);
            for (int n = 0; n < things.Count; n++)
                if (things[n].def.category == ThingCategory.Filth && things[n].spawnedTick > burnedTick[i] && RM_FireKindOf.IsSpill(things[n].def)) return true;
            return Now - burnedTick[i] > SpillGroundRestTicks && RM_FireKindOf.TerrainIsSpill(c.GetTerrain(map));
        }

        /// <summary>The puddle of a cell the front has spent burns away with it.</summary>
        internal void BurnSpill(IntVec3 c)
        {
            if (!RM_IgnitionSettings.fireKindsBehaviourEnabled) return;
            List<Thing> things = map.thingGrid.ThingsListAt(c);
            for (int n = things.Count - 1; n >= 0; n--)
                if (n < things.Count && things[n].def.category == ThingCategory.Filth && RM_FireKindOf.IsSpill(things[n].def)) things[n].Destroy();
        }

        /// <summary>The kind of a fire on this cell's ground: the fiercest of what can burn here. A creature standing in the
        /// fire does not make it another fire; a line through a wall speaks only when nothing else burns.</summary>
        public RM_FireKind BurningKindAt(IntVec3 c)
        {
            RM_FireKind best = SpillKindAt(c), minor = RM_FireKind.None, creature = RM_FireKind.None;
            int i = map.cellIndices.CellToIndex(c);
            if (violentSoak.Count > 0 && violentSoak.TryGetValue(i, out ViolentSoak soak)) best = RM_FireKindKernel.Fiercer(best, soak.Kind);
            best = RM_FireKindKernel.Fiercer(best, RM_FireKindOf.Terrain(map.terrainGrid.TerrainAt(i)));
            List<Thing> things = map.thingGrid.ThingsListAtFast(i);
            for (int n = 0; n < things.Count; n++)
            {
                Thing t = things[n];
                ThingDef d = t.def;
                if (d == ThingDefOf.Fire || d.category == ThingCategory.Mote || d.category == ThingCategory.Ethereal || d.category == ThingCategory.Projectile) continue;
                if (t is Pawn p) { creature = RM_FireKindKernel.Fiercer(creature, RM_FireKindOf.Def(p.def)); continue; }
                bool violentFlame = d.HasComp(typeof(CompRM_IgnitionViolentFlame));
                if (!violentFlame)
                {
                    if (d.BaseFlammability <= 0.01f && !d.MadeFromStuff && !(t is Corpse) && !(t is MinifiedThing)) continue;
                    if ((d.MadeFromStuff || t is Corpse) && t.GetStatValue(StatDefOf.Flammability) <= 0.01f) continue;
                }
                RM_FireKind k = RM_FireKindOf.Thing(t);
                if (RM_FireKindOf.IsMinor(d)) minor = RM_FireKindKernel.Fiercer(minor, k);
                else best = RM_FireKindKernel.Fiercer(best, k);
            }
            return best != RM_FireKind.None ? best : minor != RM_FireKind.None ? minor : creature;
        }

        /// <summary>The numbers a front cell burns by (IIgnitionKindMap).</summary>
        internal FuelProfile FrontProfile(IntVec3 c, FuelKind fuel, FuelProfile today)
        {
            if (!RM_IgnitionSettings.fireKindsBehaviourEnabled) return today;
            RM_FireKind k = SpillKindAt(c);
            if (fuel == FuelKind.Wood || fuel == FuelKind.Door)
            {
                Building ed = c.GetEdifice(map);
                Plant tree = ed == null ? c.GetPlant(map) : null;
                k = RM_FireKindKernel.Fiercer(k, ed != null ? RM_FireKindOf.Thing(ed) : tree != null ? RM_FireKindOf.Thing(tree) : RM_FireKind.Wood);
            }
            else
            {
                Plant p = c.GetPlant(map);
                if (p != null && p.def.BaseFlammability > 0f) k = RM_FireKindKernel.Fiercer(k, RM_FireKindOf.Thing(p));
                // a young or a withered crop: the front's own reading (dry) stands
                if (k == RM_FireKind.Flesh && fuel != FuelKind.Green) k = RM_FireKind.Grass;
            }
            return RM_FireKindKernel.GroundProfile(k, today, RM_IgnitionSettings.fireKindDurationScale);
        }

        /// <summary>The heat of the fire standing on a cell, as a factor on an ordinary one.</summary>
        internal double KindHeat(int i)
        {
            if (!RM_IgnitionSettings.fireKindsBehaviourEnabled) return 1.0;
            RM_FireKindProfile p = RM_FireKindKernel.Of(StandingKind(i));
            return p == null ? 1.0 : p.Heat * RM_IgnitionSettings.fireKindHeatScale;
        }

        /// <summary>Settings changed: every standing fire takes its light again.</summary>
        public void RefreshFireLights()
        {
            List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
            for (int k = 0; k < fires.Count; k++) CompRM_IgnitionFireKind.Of((Fire)fires[k])?.SetLight(true);
        }

        private void ExposeKinds()
        {
            Scribe_Collections.Look(ref declaredKind, "fireDeclaredKind", LookMode.Value, LookMode.Value);
            if (Scribe.mode == LoadSaveMode.PostLoadInit && declaredKind == null) declaredKind = new Dictionary<int, RM_FireKind>();
            // the soaked ground of a violent fuel keeps its soak over a load, so its fires keep their kind
            List<string> soak = null;
            if (Scribe.mode == LoadSaveMode.Saving && violentSoak.Count > 0)
            {
                soak = new List<string>();
                foreach (KeyValuePair<int, ViolentSoak> kv in violentSoak)
                    soak.Add(string.Join(";", kv.Key, kv.Value.Tick, RM_IgnitionSave.D(kv.Value.Heat), RM_IgnitionSave.D(kv.Value.Violence), (int)kv.Value.Kind));
            }
            Scribe_Collections.Look(ref soak, "fireViolentSoak", LookMode.Value);
            if (Scribe.mode == LoadSaveMode.LoadingVars && soak != null)
                foreach (string s in soak)
                {
                    string[] f = s.Split(';');
                    if (f.Length == 5) violentSoak[int.Parse(f[0])] = new ViolentSoak(int.Parse(f[1]), (float)RM_IgnitionSave.P(f[2]), (float)RM_IgnitionSave.P(f[3]), (RM_FireKind)int.Parse(f[4]));
                }
        }
    }

    /// <summary>Gives the base game's Fire its kind (first of its comps: it sets the light before the light goes on).</summary>
    [StaticConstructorOnStartup]
    public static class RM_FireKindInjector
    {
        static RM_FireKindInjector()
        {
            ThingDef fire = ThingDefOf.Fire;
            if (fire.comps == null) fire.comps = new List<CompProperties>();
            if (!fire.comps.Exists(c => c is CompProperties_RM_IgnitionFireKind)) fire.comps.Insert(0, new CompProperties_RM_IgnitionFireKind());
        }
    }

    // ---------------------------------------------------------------- how each kind burns
    /// <summary>Growth and the largest size, by kind: vanilla's own step runs, and its growth is scaled.</summary>
    [HarmonyPatch(typeof(Fire), "DoComplexCalcs")]
    public static class Patch_Fire_DoComplexCalcs_Kind
    {
        public static void Prefix(Fire __instance, out float __state) => __state = __instance.fireSize;

        public static void Postfix(Fire __instance, float __state)
        {
            if (!RM_IgnitionSettings.fireKindsBehaviourEnabled || !__instance.Spawned) return;
            RM_FireKindProfile p = CompRM_IgnitionFireKind.Of(__instance)?.Profile;
            if (p == null) return;
            float grown = __instance.fireSize - __state;
            if (grown > 0f) __instance.fireSize = __state + grown * (float)p.Growth;
            else if (grown == 0f && __state >= Fire.MaxFireSize) __instance.fireSize = __state;
            if (__instance.fireSize > p.MaxFireSize)
                // a fire whose fuel has changed to a lesser one sinks to its size, it does not drop
                __instance.fireSize = __state > p.MaxFireSize ? Mathf.Max((float)p.MaxFireSize, __state - 0.12f) : (float)p.MaxFireSize;
        }

        internal static float HeatOf(Fire f, float heat)
        {
            if (!RM_IgnitionSettings.fireKindsBehaviourEnabled) return heat;
            RM_FireKindProfile p = CompRM_IgnitionFireKind.Of(f)?.Profile;
            return p == null ? heat : heat * (float)p.Heat * RM_IgnitionSettings.fireKindHeatScale;
        }

        public static bool PushHeat(IntVec3 c, Map map, float heat, Fire f) => GenTemperature.PushHeat(c, map, HeatOf(f, heat));

        public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            var push = AccessTools.Method(typeof(GenTemperature), nameof(GenTemperature.PushHeat), new[] { typeof(IntVec3), typeof(Map), typeof(float) });
            var hook = AccessTools.Method(typeof(Patch_Fire_DoComplexCalcs_Kind), nameof(PushHeat));
            bool done = false;
            foreach (CodeInstruction ci in instructions)
            {
                if (!done && push != null && ci.Calls(push))
                {
                    done = true;
                    yield return new CodeInstruction(System.Reflection.Emit.OpCodes.Ldarg_0).WithLabels(ci.labels).WithBlocks(ci.blocks);
                    yield return new CodeInstruction(System.Reflection.Emit.OpCodes.Call, hook);
                    continue;
                }
                yield return ci;
            }
            if (!done) Log.Warning("[Ignition] Fire.DoComplexCalcs pushes no heat this version can scale; every kind of fire heats a room alike.");
        }
    }

    /// <summary>The damage of a flame, by kind (what makes a log burn long and a coat burn away).</summary>
    [HarmonyPatch(typeof(Fire), "DoFireDamage")]
    public static class Patch_Fire_DoFireDamage_Kind
    {
        public static int Rounded(float damage, Fire f)
        {
            RM_FireKindProfile p = RM_IgnitionSettings.fireKindsBehaviourEnabled ? CompRM_IgnitionFireKind.Of(f)?.Profile : null;
            if (p != null) damage *= (float)p.Damage / (f.parent is Pawn ? 1f : Mathf.Max(0.1f, RM_IgnitionSettings.fireKindDurationScale));
            return GenMath.RoundRandom(damage);
        }

        public static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            var round = AccessTools.Method(typeof(GenMath), nameof(GenMath.RoundRandom), new[] { typeof(float) });
            var hook = AccessTools.Method(typeof(Patch_Fire_DoFireDamage_Kind), nameof(Rounded));
            bool done = false;
            foreach (CodeInstruction ci in instructions)
            {
                if (!done && round != null && ci.Calls(round))
                {
                    done = true;
                    yield return new CodeInstruction(System.Reflection.Emit.OpCodes.Ldarg_0).WithLabels(ci.labels).WithBlocks(ci.blocks);
                    yield return new CodeInstruction(System.Reflection.Emit.OpCodes.Call, hook);
                    continue;
                }
                yield return ci;
            }
            if (!done) Log.Warning("[Ignition] Fire.DoFireDamage rounds no damage this version can scale; every kind of fire harms alike.");
        }
    }

    // ---------------------------------------------------------------- fuel splashed on creatures
    /// <summary>A burst of flame (a molotov, an incendiary shell, a burst chemfuel tank, a fire spew) splashes the creatures it
    /// hits with its fuel, before it sets them alight.</summary>
    [HarmonyPatch(typeof(DamageWorker), "ExplosionDamageThing")]
    public static class Patch_DamageWorker_ExplosionDamageThing_Splash
    {
        public static void Prefix(DamageWorker __instance, Explosion explosion, Thing t, List<Thing> damagedThings, List<Thing> ignoredThings)
        {
            if (!(t is Pawn p) || __instance.def != DamageDefOf.Flame || !RM_IgnitionFireKinds.On) return;
            if (damagedThings.Contains(t) || ignoredThings != null && ignoredThings.Contains(t)) return;
            RM_IgnitionFireKinds.Splash(p, FuelOf(explosion.projectile, explosion.weapon));
        }

        internal static RM_FireKind FuelOf(ThingDef projectile, ThingDef weapon)
        {
            RM_FireKind k = projectile?.GetModExtension<RM_IgnitionBurnsAs>()?.kind ?? RM_FireKind.None;
            if (k == RM_FireKind.None) k = weapon?.GetModExtension<RM_IgnitionBurnsAs>()?.kind ?? RM_FireKind.None;
            return k == RM_FireKind.None ? RM_FireKind.Chemfuel : k;
        }
    }

    /// <summary>A creature that catches fire standing in liquid fuel is soaked with it.</summary>
    [HarmonyPatch(typeof(FireUtility), nameof(FireUtility.TryAttachFire))]
    public static class Patch_FireUtility_TryAttachFire_Splash
    {
        public static void Prefix(Thing t)
        {
            if (!(t is Pawn p) || !p.Spawned || !RM_IgnitionFireKinds.On || p.HasAttachment(ThingDefOf.Fire)) return;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.OfFast(p.Map);
            RM_FireKind k = m?.SoakingKindAt(p.Position) ?? RM_FireKind.None;
            if (k != RM_FireKind.None) RM_IgnitionFireKinds.Splash(p, k, 0.8f);
        }
    }

    public partial class RM_IgnitionMapComponent
    {
        /// <summary>The liquid fuel a creature stands in: a puddle, a declared spill, ground a violent fuel burned on.</summary>
        internal RM_FireKind SoakingKindAt(IntVec3 c)
        {
            RM_FireKind k = SpillKindAt(c);
            if (violentSoak.Count > 0 && violentSoak.TryGetValue(Idx(c), out ViolentSoak soak)) k = RM_FireKindKernel.Fiercer(k, soak.Kind);
            TerrainDef terr = c.GetTerrain(map);
            var ext = terr?.GetModExtension<RM_IgnitionBurnsAs>();
            return ext != null && ext.spill && !ext.soaks && k == ext.kind ? RM_FireKind.None : k;
        }
    }
}
