using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.StarWars.Garments
{
    // On a helmet that closes the whole head: which heads do not fit inside it. The names are genes that shape a head; a name that is not in the game does nothing.
    public class NeedsPlainHead : DefModExtension
    {
        public List<string> headsThatDoNotFit = new List<string>();
        public bool needsLivingMind;

        public bool Fits(Pawn pawn)
        {
            if (needsLivingMind && !pawn.RaceProps.IsFlesh) return false;
            if (pawn.genes == null) return true;
            List<Gene> genes = pawn.genes.GenesListForReading;
            for (int i = 0; i < genes.Count; i++)
                if (genes[i].Active && headsThatDoNotFit.Contains(genes[i].def.defName)) return false;
            return true;
        }
    }

    // On a garment cut for the Rakatan: a cone of a skull that leans back, eyes on stalks, and the lean body that carries it. There is no picture of it on another body.
    public class MadeForTheRakatan : DefModExtension
    {
        public const string Head = "RSW_RakatanHead";

        public static bool Fits(Pawn pawn)
        {
            if (pawn.genes == null || pawn.story?.bodyType != BodyTypeDefOf.Thin) return false;
            List<Gene> genes = pawn.genes.GenesListForReading;
            for (int i = 0; i < genes.Count; i++) if (genes[i].Active && genes[i].def.defName == Head) return true;
            return false;
        }
    }

    // On the work apron: a shirt worn under it takes no wear of the day.
    public class SparesClothesUnder : DefModExtension { }

    public class GarmentsSettings : ModSettings
    {
        public static bool strangersWear = true, apronSpares = true, helmetNeedsHead = true;

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref strangersWear, "strangersWear", true);
            Scribe_Values.Look(ref apronSpares, "apronSpares", true);
            Scribe_Values.Look(ref helmetNeedsHead, "helmetNeedsHead", true);
        }
    }

    public class GarmentsMod : Mod
    {
        public static ModContentPack Pack;

        public GarmentsMod(ModContentPack content) : base(content)
        {
            Pack = content;
            GetSettings<GarmentsSettings>();
        }

        public override string SettingsCategory() => "RimStarWars Garments";

        public override void DoSettingsWindowContents(Rect inRect)
        {
            var l = new Listing_Standard();
            l.Begin(inRect);
            bool before = GarmentsSettings.strangersWear;
            l.CheckboxLabeled("Strangers arrive in these clothes", ref GarmentsSettings.strangersWear,
                "Traders, raiders and settlers whose kind wears them can come in the garments of this mod. Off = nobody new wears them; you can still "
                + "make them, buy them and put them on. Takes effect for the next people who arrive.");
            l.CheckboxLabeled("A work apron spares the shirt under it", ref GarmentsSettings.apronSpares,
                "A garment worn on the skin under a work apron takes no wear from the day. Off = it wears out as it always did. Takes effect at once.");
            l.CheckboxLabeled("A closed helmet needs a head that fits", ref GarmentsSettings.helmetNeedsHead,
                "Nobody with horns, head tails, a snout, tall ears or a long skull can put on the brain-link helmet or the swoop rider's cowl. Off = "
                + "everybody can. Takes effect at once; nobody takes off a helmet that is already on.");
            l.End();
            if (before != GarmentsSettings.strangersWear) Garments.Dress();
        }
    }

    [StaticConstructorOnStartup]
    public static class Garments
    {
        private static readonly Dictionary<ApparelProperties, NeedsPlainHead> closed = new Dictionary<ApparelProperties, NeedsPlainHead>();
        private static readonly HashSet<ApparelProperties> rakatan = new HashSet<ApparelProperties>();
        private static readonly Dictionary<ThingDef, List<string>> tags = new Dictionary<ThingDef, List<string>>();

        static Garments()
        {
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.apparel == null) continue;
                if (d.GetModExtension<NeedsPlainHead>() is NeedsPlainHead rule) closed[d.apparel] = rule;
                if (d.HasModExtension<MadeForTheRakatan>()) rakatan.Add(d.apparel);
                if (d.modContentPack == GarmentsMod.Pack) tags[d] = d.apparel.tags;
            }
            HideEars();
            Dress();
            new Harmony("mandrake.rsw.garments").PatchAll();
        }

        // The ears of a gene get the flag that our closed helmets hide. On any other head nothing changes.
        private static void HideEars()
        {
            RenderSkipFlagDef ears = DefDatabase<RenderSkipFlagDef>.GetNamed("RSW_Ears");
            foreach (GeneDef gene in DefDatabase<GeneDef>.AllDefsListForReading)
            {
                if (gene.renderNodeProperties == null || !gene.exclusionTags.NotNullAndContains("Ears")) continue;
                foreach (PawnRenderNodeProperties part in gene.renderNodeProperties)
                    if (part.skipFlag == null || part.skipFlag == RenderSkipFlagDefOf.None) part.skipFlag = ears;
            }
        }

        // The generator of people matches the tags of a garment with those of a kind. No tag, no stranger in it.
        public static void Dress()
        {
            foreach (KeyValuePair<ThingDef, List<string>> e in tags)
                e.Key.apparel.tags = GarmentsSettings.strangersWear ? e.Value : new List<string>();
        }

        // No switch for the clothes of the Rakatan: on any other body they would be a red cross.
        public static bool Fits(ApparelProperties garment, Pawn pawn) => pawn == null || HeadGoesIn(garment, pawn) && (!rakatan.Contains(garment) || MadeForTheRakatan.Fits(pawn));

        private static bool HeadGoesIn(ApparelProperties garment, Pawn pawn) =>
            !GarmentsSettings.helmetNeedsHead || !closed.TryGetValue(garment, out NeedsPlainHead rule) || rule.Fits(pawn);

        public static bool Spared(Pawn pawn, Thing worn)
        {
            if (!GarmentsSettings.apronSpares || pawn?.apparel == null || worn.def.apparel.LastLayer != ApparelLayerDefOf.OnSkin) return false;
            return worn.def.apparel.bodyPartGroups.Contains(BodyPartGroupDefOf.Torso) && pawn.apparel.WornApparel.Any(a => a.def.HasModExtension<SparesClothesUnder>());
        }
    }

    // The game asks this before a person is dressed by the generator, by an outfit, by an order or by a rack.
    [HarmonyPatch(typeof(ApparelProperties), nameof(ApparelProperties.PawnCanWear), typeof(Pawn), typeof(bool))]
    internal static class HeadFits
    {
        private static void Postfix(ApparelProperties __instance, Pawn pawn, ref bool __result) => __result = __result && Garments.Fits(__instance, pawn);
    }

    // And this for the menu of a right click, which shows the reason.
    [HarmonyPatch(typeof(EquipmentUtility), nameof(EquipmentUtility.CanEquip), new[] { typeof(Thing), typeof(Pawn), typeof(string), typeof(bool) },
        new[] { ArgumentType.Normal, ArgumentType.Normal, ArgumentType.Out, ArgumentType.Normal })]
    internal static class HeadFitsReason
    {
        private static void Postfix(Thing thing, Pawn pawn, ref string cantReason, ref bool __result)
        {
            if (!__result || !thing.def.IsApparel || Garments.Fits(thing.def.apparel, pawn)) return;
            __result = false;
            cantReason = (thing.def.HasModExtension<MadeForTheRakatan>() ? "RSW_CutForTheForsaken" : "RSW_HeadDoesNotFit").Translate(pawn.Named("PAWN"));
        }
    }

    [HarmonyPatch(typeof(Pawn_ApparelTracker), "TakeWearoutDamageForDay")]
    internal static class ApronSpares
    {
        private static bool Prefix(Pawn_ApparelTracker __instance, Thing ap) => !Garments.Spared(__instance.pawn, ap);
    }
}
