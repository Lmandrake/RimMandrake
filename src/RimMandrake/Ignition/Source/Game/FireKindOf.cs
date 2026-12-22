// Which kind of fire a thing burns as (0.2.0). First what a mod declares (RM_IgnitionBurnsAs on the def), then the thing's own
// properties: plant, tree, creature, machine, stuff, what it is made of. Nothing falls to an error: an unknown burnable joins
// the nearest kind by its material. Ignition names no other mod's def here.
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimWorld;
using Verse;

namespace RimMandrake.Ignition
{
    /// <summary>The public declaration: put it on a ThingDef (an item, a building, a plant, a filth, a race), a TerrainDef,
    /// a HediffDef (a creature with it burns as this kind until the hediff is gone) or a weapon's or projectile's ThingDef
    /// (its flame splashes the creatures it hits with this fuel).</summary>
    public class RM_IgnitionBurnsAs : DefModExtension
    {
        public RM_FireKind kind = RM_FireKind.None;
        /// <summary>On a filth or a terrain: a spill that carries a moving front over bare ground, as a puddle of fuel does.</summary>
        public bool spill = false;
        /// <summary>On a spill: a creature that catches fire standing in it is soaked with the fuel.</summary>
        public bool soaks = true;
    }

    public static class RM_FireKindOf
    {
        private static readonly Dictionary<(ushort def, ushort stuff), RM_FireKind> cache = new Dictionary<(ushort, ushort), RM_FireKind>();
        private static readonly Dictionary<ushort, RM_FireKind> terrainCache = new Dictionary<ushort, RM_FireKind>();

        public static void ClearCache() { cache.Clear(); terrainCache.Clear(); }

        /// <summary>The kind a thing burns as. A plant is judged as it stands (a dead crop is dry); a corpse as its creature;
        /// a packed building as the building.</summary>
        public static RM_FireKind Thing(Thing t)
        {
            if (t == null) return RM_FireKind.None;
            if (t is MinifiedThing m && m.InnerThing != null) t = m.InnerThing;
            if (t is Pawn p) return Race(p.def);
            if (t is Corpse c && c.InnerPawn != null) return Race(c.InnerPawn.def);
            if (t is Plant plant && !plant.def.HasModExtension<RM_IgnitionBurnsAs>() && IsCrop(plant.def) && (plant.LeaflessNow || plant.Dying))
                return RM_FireKind.Grass;
            return Def(t.def, t.Stuff);
        }

        public static RM_FireKind Def(ThingDef d, ThingDef stuff = null)
        {
            if (d == null) return RM_FireKind.None;
            var key = (d.shortHash, stuff != null ? stuff.shortHash : (ushort)0);
            if (cache.TryGetValue(key, out RM_FireKind k)) return k;
            k = Decide(d, stuff, 0);
            cache[key] = k;
            return k;
        }

        /// <summary>A creature: flesh, or a machine.</summary>
        private static RM_FireKind Race(ThingDef d)
        {
            var ext = d.GetModExtension<RM_IgnitionBurnsAs>();
            if (ext != null && ext.kind != RM_FireKind.None) return ext.kind;
            return d.race != null && !d.race.IsFlesh ? RM_FireKind.Electrical : RM_FireKind.Flesh;
        }

        private static bool IsCrop(ThingDef d) => d.plant != null && !d.plant.IsTree && d.plant.Sowable && d.plant.harvestTag == "Standard";

        /// <summary>A line laid through a wall or a floor (a conduit, a pipe) is no fuel worth naming a fire by: it speaks only
        /// when nothing else in the cell burns. So is a smear of dirt.</summary>
        public static bool IsMinor(ThingDef d) =>
            d.building != null && (d.building.isPowerConduit || d.altitudeLayer == AltitudeLayer.Conduits)
            || d.category == ThingCategory.Filth && !IsSpill(d);

        /// <summary>A puddle of fuel on the ground: it carries the front over bare ground.</summary>
        public static bool IsSpill(ThingDef d)
        {
            var ext = d.GetModExtension<RM_IgnitionBurnsAs>();
            if (ext != null) return ext.spill;
            return d.thingClass != null && typeof(LiquidFuel).IsAssignableFrom(d.thingClass);
        }

        private static RM_FireKind Decide(ThingDef d, ThingDef stuff, int depth)
        {
            var ext = d.GetModExtension<RM_IgnitionBurnsAs>();
            if (ext != null && ext.kind != RM_FireKind.None) return ext.kind;
            var violent = d.GetCompProperties<CompProperties_RM_IgnitionViolentFlame>();
            if (violent != null) return violent.Kind;
            if (d.race != null) return Race(d);
            if (d.IsCorpse) return d.ingestible?.sourceDef?.race != null ? Race(d.ingestible.sourceDef) : RM_FireKind.Flesh;
            if (d.plant != null) return PlantKind(d);
            if (d.category == ThingCategory.Filth) return IsSpill(d) ? RM_FireKind.Chemfuel : RM_FireKind.Flesh;

            // a powered turret or a battery is a machine first, whatever bursts in it
            if (d.HasComp(typeof(CompPowerBattery)) || d.building?.turretGunDef != null && d.HasComp(typeof(CompPowerTrader))) return RM_FireKind.Electrical;

            // what bursts: a fuel or a charge
            var boom = d.GetCompProperties<CompProperties_Explosive>();
            if (boom?.explosiveDamageType != null)
            {
                if (boom.explosiveDamageType == DamageDefOf.EMP) return RM_FireKind.Electrical;
                if (boom.explosiveDamageType == DamageDefOf.Flame || boom.explosiveDamageType.defName.StartsWith("Bomb")) return RM_FireKind.Chemfuel;
            }
            if (ThrowsFlame(d)) return RM_FireKind.Chemfuel;

            // technology beyond the colony's
            if (d.techLevel == TechLevel.Archotech || d.HasComp(typeof(CompBladelinkWeapon)) || InCategory(d, "Artifacts") || InCategory(d, "Neurotrainers"))
                return RM_FireKind.Exotic;

            // a powered machine, a turret, a battery, a machine part
            if (d.building != null && (d.HasComp(typeof(CompPowerTrader)) || d.HasComp(typeof(CompPowerBattery)) || d.HasComp(typeof(CompPowerPlant))
                || d.building.turretGunDef != null || d.building.isPowerConduit)) return RM_FireKind.Electrical;

            // the stuff it is made of
            if (stuff != null)
            {
                RM_FireKind s = Stuff(stuff);
                if (s != RM_FireKind.None) return s;
            }
            if (d.stuffProps != null)
            {
                RM_FireKind s = Stuff(d);
                if (s != RM_FireKind.None) return s;
            }
            if (d.IsApparel || d.thingClass != null && typeof(Book).IsAssignableFrom(d.thingClass)) return RM_FireKind.Cloth;
            if (InCategory(d, "Textiles") || InCategory(d, "Leathers") || InCategory(d, "Wools") || InCategory(d, "Books")) return RM_FireKind.Cloth;
            if (d.IsMedicine) return RM_FireKind.Cloth;
            if (d.ingestible != null)
                // hay is dried grass; food, meat and the rest are flesh and greens
                return (d.ingestible.foodType & ~FoodTypeFlags.Plant) == FoodTypeFlags.None && !d.IsDrug ? RM_FireKind.Grass : RM_FireKind.Flesh;
            if (InCategory(d, "BodyPartsNatural")) return RM_FireKind.Flesh;
            if (d.isTechHediff) return d.techLevel >= TechLevel.Industrial ? RM_FireKind.Electrical : RM_FireKind.Wood;

            // what it costs to make: the most of any burnable material in it
            if (depth < 3 && d.CostList != null)
            {
                RM_FireKind best = RM_FireKind.None;
                float most = 0f;
                foreach (ThingDefCountClass cost in d.CostList)
                {
                    if (cost.thingDef == null || cost.thingDef == d || cost.thingDef.BaseFlammability <= 0.01f) continue;
                    float w = cost.count * cost.thingDef.BaseFlammability;
                    if (w <= most) continue;
                    most = w;
                    best = Decide(cost.thingDef, null, depth + 1);
                }
                if (best != RM_FireKind.None) return best;
            }
            if (d.stuffCategories != null && d.stuffCategories.Count > 0)
            {
                if (d.stuffCategories.Contains(StuffCategoryDefOf.Woody)) return RM_FireKind.Wood;
                if (d.stuffCategories.Contains(StuffCategoryDefOf.Fabric) || d.stuffCategories.Contains(StuffCategoryDefOf.Leathery)) return RM_FireKind.Cloth;
            }
            if (d.techLevel >= TechLevel.Industrial || InCategory(d, "Manufactured") || d.IsWeapon && d.techLevel >= TechLevel.Industrial) return RM_FireKind.Electrical;
            return d.building != null || d.IsWeapon ? RM_FireKind.Wood : RM_FireKind.Cloth;
        }

        private static RM_FireKind PlantKind(ThingDef d)
        {
            if (d.HasComp(typeof(CompExplosive))) return RM_FireKind.Strange;   // a plant that bursts holds something odd
            if (d.plant.IsTree) return RM_FireKind.Wood;
            if (d.plant.cavePlant || IsCrop(d)) return RM_FireKind.Flesh;       // fungus and living crops
            return RM_FireKind.Grass;
        }

        private static RM_FireKind Stuff(ThingDef s)
        {
            var ext = s.GetModExtension<RM_IgnitionBurnsAs>();
            if (ext != null && ext.kind != RM_FireKind.None) return ext.kind;
            List<StuffCategoryDef> cats = s.stuffProps?.categories;
            if (cats == null) return RM_FireKind.None;
            if (cats.Contains(StuffCategoryDefOf.Woody)) return RM_FireKind.Wood;
            if (cats.Contains(StuffCategoryDefOf.Fabric) || cats.Contains(StuffCategoryDefOf.Leathery)) return RM_FireKind.Cloth;
            return RM_FireKind.None;   // a metal that burns: the thing's own properties say more
        }

        /// <summary>A weapon, a shell or a projectile that throws fire.</summary>
        public static bool ThrowsFlame(ThingDef d)
        {
            if (d.projectile?.damageDef != null) return d.projectile.damageDef == DamageDefOf.Flame;
            if (d.projectileWhenLoaded?.projectile?.damageDef == DamageDefOf.Flame) return true;
            if (d.Verbs != null)
                foreach (VerbProperties v in d.Verbs)
                    if (v.defaultProjectile?.projectile?.damageDef == DamageDefOf.Flame) return true;
            return false;
        }

        private static bool InCategory(ThingDef d, string category)
        {
            if (d.thingCategories == null) return false;
            foreach (ThingCategoryDef c in d.thingCategories)
                for (ThingCategoryDef x = c; x != null; x = x.parent)
                    if (x.defName == category) return true;
            return false;
        }

        /// <summary>A floor or a ground that burns: declared, or by what it is laid from (straw is grass, planks are wood, a
        /// carpet is cloth).</summary>
        public static RM_FireKind Terrain(TerrainDef t)
        {
            if (t == null) return RM_FireKind.None;
            if (terrainCache.TryGetValue(t.shortHash, out RM_FireKind k)) return k;
            var ext = t.GetModExtension<RM_IgnitionBurnsAs>();
            if (ext != null && ext.kind != RM_FireKind.None) k = ext.kind;
            else if (t.GetStatValueAbstract(StatDefOf.Flammability) <= 0.01f) k = RM_FireKind.None;
            else
            {
                k = RM_FireKind.None;
                if (t.CostList != null)
                    foreach (ThingDefCountClass cost in t.CostList)
                        if (cost.thingDef != null && cost.thingDef.BaseFlammability > 0.01f) k = RM_FireKindKernel.Fiercer(k, Def(cost.thingDef));
                if (k == RM_FireKind.None) k = IsGround(t) ? RM_FireKind.Grass : t.IsCarpet ? RM_FireKind.Cloth : RM_FireKind.Wood;
            }
            terrainCache[t.shortHash] = k;
            return k;
        }

        /// <summary>Ground a map is made of, not a floor someone laid: what burns on it is the growth in it.</summary>
        private static bool IsGround(TerrainDef t) =>
            t.natural || t.fertility > 0f && t.designationCategory == null && (t.CostList == null || t.CostList.Count == 0);

        public static bool TerrainIsSpill(TerrainDef t) => t?.GetModExtension<RM_IgnitionBurnsAs>()?.spill == true;

        /// <summary>The fuel a creature carries on itself (a hediff that declares its kind), or its own body.</summary>
        public static RM_FireKind PawnBurning(Pawn p, out Hediff soak)
        {
            soak = null;
            RM_FireKind k = RM_FireKind.None;
            List<Hediff> all = p.health?.hediffSet?.hediffs;
            if (all != null)
                for (int i = 0; i < all.Count; i++)
                {
                    var ext = all[i].def.GetModExtension<RM_IgnitionBurnsAs>();
                    if (ext == null || ext.kind == RM_FireKind.None || all[i].Severity <= 0f) continue;
                    RM_FireKind n = RM_FireKindKernel.Fiercer(k, ext.kind);
                    if (n != k || soak == null) { k = n; soak = all[i]; }
                }
            return soak != null ? k : Race(p.def);
        }

        /// <summary>Every burnable def and the kind it gets, by kind (a dev read: is each in its place?).</summary>
        public static string Census(string only)
        {
            var by = new SortedDictionary<RM_FireKind, List<string>>();
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.category != ThingCategory.Item && d.category != ThingCategory.Building && d.category != ThingCategory.Plant
                    && d.category != ThingCategory.Filth && d.category != ThingCategory.Pawn) continue;
                if (d.IsCorpse || d.IsBlueprint || d.IsFrame || d.BaseFlammability <= 0.01f && !d.MadeFromStuff) continue;
                RM_FireKind k = Def(d);
                if (!by.TryGetValue(k, out List<string> l)) by[k] = l = new List<string>();
                l.Add(d.defName);
            }
            foreach (TerrainDef t in DefDatabase<TerrainDef>.AllDefsListForReading)
            {
                RM_FireKind k = Terrain(t);
                if (k == RM_FireKind.None) continue;
                if (!by.TryGetValue(k, out List<string> l)) by[k] = l = new List<string>();
                l.Add("~" + t.defName);
            }
            var sb = new StringBuilder();
            foreach (KeyValuePair<RM_FireKind, List<string>> kv in by)
            {
                if (!string.IsNullOrWhiteSpace(only) && kv.Key.ToString() != only.Trim()) continue;
                sb.Append(kv.Key).Append(" (").Append(kv.Value.Count).Append("): ").Append(string.Join(" ", kv.Value.OrderBy(x => x))).Append('\n');
            }
            return sb.ToString();
        }
    }
}
