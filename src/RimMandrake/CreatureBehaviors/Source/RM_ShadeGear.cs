using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.CreatureBehaviors
{
    // ════════════════════════════════════════════════════════════════════
    // SHADE_GEAR_FAMILY_1 — carried and pitched shade, cross-biome.
    //
    // Three pieces, one comp, and NO parallel system: each piece writes into
    // RM_MapComponent_ShadeGrid (the same grid every shade consumer reads)
    // and its shade reaches sun heat through RM_SunHeatMath.Exposure, the
    // same rule roofs and cast shadows go through.
    //
    //   wearer    — the parasol (utility-layer apparel). Shades its wearer
    //               (read live off the worn apparel, so it moves with the
    //               pawn) and, at adjacentFactor, the one cell its shadow
    //               falls on (the grid's parasol layer, refreshed often).
    //   footprint — the shade tent (a minifiable building). Shades every
    //               cell it occupies.
    //   lee       — a standing caster (the Long Shade mast, a giant's
    //               skeleton). Throws a shadow along the sun vector from
    //               each cell it occupies, of length leeHeight / tan E.
    //               The sun shield was removed as a shade item (owner,
    //               2026-10-19: "Keep only Parasols and Tents"; a wall
    //               casts the same lee).
    //
    // A piece's shade counts the same at every sun elevation and on every
    // map (DIRECT_SUN_UNIFY_GEOMETRY_ALONE_DECIDES). There is no heat kind.
    //
    // Depth = shadeDepth + the stuff's RM_ShadeClothExtension.shadeBonus
    // (mirrak hide carries the biggest), clamped to 1.
    //
    // Each mode has its own Mod Settings toggle (Creature Behaviors, entry
    // 40); off, that piece casts nothing and is ordinary gear.
    // ════════════════════════════════════════════════════════════════════
    public enum RM_ShadeGearMode
    {
        wearer,
        footprint,
        lee,
    }

    public class RM_CompProperties_ShadeGear : CompProperties
    {
        public RM_ShadeGearMode mode = RM_ShadeGearMode.footprint;

        /// <summary>Shade 0..1 before the stuff bonus.</summary>
        public float shadeDepth = 0.8f;

        /// <summary>wearer only: the adjacent cell gets this fraction of the
        /// wearer's shade.</summary>
        public float adjacentFactor = 0.4f;

        /// <summary>lee only: the panel's shadow height (a wall is 1.0).</summary>
        public float leeHeight = 1.5f;

        /// <summary>footprint only: how high the cover stands (a wall is 1.0): its shadow falls that far down-sun.</summary>
        public float coverHeight = 1f;

        /// <summary>The darkness behind the thing's own picture when its shade takes its shape (0 = shadeDepth). A thing of ribs
        /// sets 1: the gaps between the ribs are already in the picture.</summary>
        public float shapedDepth = 0f;

        /// <summary>lee only: shadow length, in cells, on a map with no sun
        /// direction at all (thrown away from the panel's face).</summary>
        public float fallbackLeeCells = 2f;

        public RM_CompProperties_ShadeGear()
        {
            compClass = typeof(RM_CompShadeGear);
        }

        public override IEnumerable<string> ConfigErrors(ThingDef parentDef)
        {
            foreach (string e in base.ConfigErrors(parentDef))
            {
                yield return e;
            }
            if (mode == RM_ShadeGearMode.wearer && parentDef.apparel == null)
            {
                yield return "RM_CompProperties_ShadeGear mode wearer on a non-apparel def";
            }
            if (mode != RM_ShadeGearMode.wearer && !typeof(Building).IsAssignableFrom(parentDef.thingClass))
            {
                yield return "RM_CompProperties_ShadeGear mode " + mode + " on a non-building def";
            }
        }
    }

    /// <summary>A pitched piece (tent, standing lee caster) asks the grid for a prompt
    /// recompute when it appears or goes, so its shade does not wait for the
    /// grid's coarse interval.</summary>
    public class RM_CompShadeGear : ThingComp
    {
        public RM_CompProperties_ShadeGear Props => (RM_CompProperties_ShadeGear)props;

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            if (Props.mode != RM_ShadeGearMode.wearer)
            {
                RM_MapComponent_ShadeGrid.For(parent.Map)?.RegisterGear(parent);
            }
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            RM_MapComponent_ShadeGrid.For(map)?.UnregisterGear(parent);
        }
    }

    /// <summary>Owner card 2026-12-23 (question 6): apparel that wards its wearer from direct sunlight, as a robe and hood do.
    /// sunWard is the share of Direct Sun's felt offset this piece takes off; the worn pieces add up, to at most
    /// RM_DirectSun.MaxSunWard. It is a property of the garment, read on every map Direct Sun heats: whoever wears it is
    /// eased, and whoever takes it off is not. Only sunlight: hot air, fire and steam reach the wearer as before (vanilla's
    /// Insulation_Heat is the garment's answer to those).</summary>
    public class RM_SunWardExtension : DefModExtension
    {
        public float sunWard = 0.5f;
    }

    public static class RM_SunWard
    {
        /// <summary>The sum of the worn pieces' sun-ward (unclamped; WardedOffsetC clamps).</summary>
        public static float WornWard(Pawn pawn)
        {
            List<Apparel> worn = pawn?.apparel?.WornApparel;
            if (worn == null || worn.Count == 0 || !RM_CreatureBehaviorsSettings.sunWardEnabled) return 0f;
            float w = 0f;
            for (int i = 0; i < worn.Count; i++)
            {
                RM_SunWardExtension e = worn[i].def.GetModExtension<RM_SunWardExtension>();
                if (e != null && e.sunWard > 0f) w += e.sunWard;
            }
            return w;
        }

        /// <summary>Stillsand review 005 SR5-6: the names of the worn pieces that ward off the sun ("robe, hood"), null if none.</summary>
        public static string WornWardNames(Pawn pawn)
        {
            List<Apparel> worn = pawn?.apparel?.WornApparel;
            if (worn == null || worn.Count == 0 || !RM_CreatureBehaviorsSettings.sunWardEnabled) return null;
            string names = null;
            for (int i = 0; i < worn.Count; i++)
            {
                RM_SunWardExtension e = worn[i].def.GetModExtension<RM_SunWardExtension>();
                if (e != null && e.sunWard > 0f) names = names == null ? worn[i].def.label : names + ", " + worn[i].def.label;
            }
            return names;
        }

        /// <summary>SR5-6: the garment's own card says what it does ("Wards off direct sun: 60 %"). Postfix on
        /// ThingDef.SpecialDisplayStats (RM_SunHeatPatches).</summary>
        public static IEnumerable<StatDrawEntry> WithWardLine(IEnumerable<StatDrawEntry> entries, ThingDef def)
        {
            if (entries != null)
            {
                foreach (StatDrawEntry e in entries) yield return e;
            }
            RM_SunWardExtension ext = def?.GetModExtension<RM_SunWardExtension>();
            if (ext != null && ext.sunWard > 0f && RM_CreatureBehaviorsSettings.sunWardEnabled)
            {
                yield return new StatDrawEntry(StatCategoryDefOf.Apparel, "Wards off direct sun", ext.sunWard.ToStringPercent(),
                    "Worn, it takes this share off the heat that direct sunlight adds to what the wearer feels. Worn pieces add up, to at most "
                    + RM_DirectSun.MaxSunWard.ToStringPercent() + ". It does nothing against hot air, fire or steam.", 2750);
            }
        }

        /// <summary>The Direct Sun offset this pawn feels, after its worn sun-ward.</summary>
        public static float Felt(Pawn pawn, float sunOffsetC)
        {
            return sunOffsetC <= 0f ? sunOffsetC : RM_DirectSun.WardedOffsetC(sunOffsetC, WornWard(pawn));
        }
    }

    public static class RM_ShadeGear
    {
        public static bool ModeEnabled(RM_ShadeGearMode mode)
        {
            switch (mode)
            {
                case RM_ShadeGearMode.wearer:
                    return RM_CreatureBehaviorsSettings.parasolShadeEnabled;
                case RM_ShadeGearMode.footprint:
                    return RM_CreatureBehaviorsSettings.shadeTentEnabled;
                default:
                    return RM_CreatureBehaviorsSettings.sunShieldEnabled;
            }
        }

        public static float StuffBonus(Thing t)
        {
            return t?.Stuff?.GetModExtension<RM_ShadeClothExtension>()?.shadeBonus ?? 0f;
        }

        /// <summary>This piece's shade depth, or 0 when its
        /// toggle is off.</summary>
        public static float DepthOf(Thing t, RM_CompProperties_ShadeGear p)
        {
            if (p == null || !ModeEnabled(p.mode))
            {
                return 0f;
            }
            return RM_SunHeatMath.GearDepth(p.shadeDepth, StuffBonus(t));
        }

        /// <summary>The deepest shade the pawn's worn parasol(s) give it,
        /// and the parasol that gives it.</summary>
        public static float WornCover(Pawn pawn, out Apparel best)
        {
            best = null;
            List<Apparel> worn = pawn?.apparel?.WornApparel;
            if (worn == null || worn.Count == 0 || !RM_CreatureBehaviorsSettings.parasolShadeEnabled)
            {
                return 0f;
            }
            float cover = 0f;
            for (int i = 0; i < worn.Count; i++)
            {
                RM_CompProperties_ShadeGear p = worn[i].def.GetCompProperties<RM_CompProperties_ShadeGear>();
                if (p == null || p.mode != RM_ShadeGearMode.wearer)
                {
                    continue;
                }
                float d = DepthOf(worn[i], p);
                if (d > cover)
                {
                    cover = d;
                    best = worn[i];
                }
            }
            return cover;
        }
    }
}
