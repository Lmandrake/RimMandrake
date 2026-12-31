using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.PaintedClothes
{
    // On a head type: what a hat must know of this head. A head without it is one of the game's own (the chin of a man, eyes low in the face) when the game or an
    // expansion brings it, and a head of unknown shape when another mod does.
    public class HeadShape : DefModExtension
    {
        public bool highEyes;                                       // the eyes lie higher than on the game's own heads
        public bool highBrows;                                      // ... and right under the crown
        public bool manlikeChin;                                    // a strap or a chin bar has its place under this chin
        public bool noMasks;                                        // a snout, a trunk, tusks: no mask over the mouth fits
        public bool noHats;                                         // no hat sits on it: only a helmet that shuts the whole head in
        public float up;                                            // cells: a hat that nobody painted for high eyes goes up by so much
        public float bodyFront = 1f, bodySide = 1f;                 // the lean body under this head is drawn so much wider, with all that hangs on it: a great head on a thin neck
        public List<ThingDef> madeForIt = new List<ThingDef>();     // painted for this very head: stays where it is
        internal bool ownHelmet;                                    // one of them shuts the whole head in
    }

    // On a garment for the head: made for these head types (defNames; a name that is not in the game does nothing). It lies on them as it was painted, and they can wear
    // it. A head type with a closed helmet of its own puts on no closed helmet that was made for another shape.
    public class MadeForHeads : DefModExtension
    {
        public List<string> heads = new List<string>();
    }

    // The first name of HeadShape. Copies of our Star Wars races that are still in work name it.
    public class HatsSitHigher : HeadShape { }

    // On a garment for the head: it lies over the mouth of a man, or closes right before it, so a snout has no room.
    public class OverTheMouth : DefModExtension { }

    // One place decides how a hat sits. A hat comes in up to six pictures (Utils/clothes/hats.py makes them), each painted for one kind of head and laid one to one
    // on that head: then nothing moves it, not HigherHat here and not the mod Faces, which moves every hat on some of its heads. Two movers together let the hats
    // float a hand's breadth above a Gamorrean (the owner, Dec 28 2026). And a head on which no hat can sit well refuses it.
    public static class Heads
    {
        private static readonly Dictionary<HeadTypeDef, HeadShape> shapes = new Dictionary<HeadTypeDef, HeadShape>();
        private static readonly HashSet<ThingDef> hats = new HashSet<ThingDef>(), closed = new HashSet<ThingDef>(), overFace = new HashSet<ThingDef>(), ours = new HashSet<ThingDef>(), gamesOwn = new HashSet<ThingDef>();
        private static readonly Dictionary<ApparelProperties, ThingDef> worn = new Dictionary<ApparelProperties, ThingDef>();
        private static readonly ConcurrentDictionary<string, bool> there = new ConcurrentDictionary<string, bool>(), snouts = new ConcurrentDictionary<string, bool>();

        public static void Install()
        {
            foreach (HeadTypeDef head in DefDatabase<HeadTypeDef>.AllDefsListForReading) if (Mark(head) is HeadShape shape) shapes[head] = shape;
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.apparel == null) continue;
                if (!(d.apparel.LastLayer == ApparelLayerDefOf.Overhead || d.apparel.LastLayer == ApparelLayerDefOf.EyeCover))
                {
                    if (d.apparel.bodyPartGroups.Contains(BodyPartGroupDefOf.FullHead)) worn[d.apparel] = d;      // a robe with the head in it (burka) is no hat, but it must fit the head
                    continue;
                }
                hats.Add(d); worn[d.apparel] = d;
                if (d.HasModExtension<ClosedHelmet>()) closed.Add(d);
                if (d.GetModExtension<MadeForHeads>() is MadeForHeads made)
                    foreach (KeyValuePair<HeadTypeDef, HeadShape> e in shapes) if (made.heads.Contains(e.Key.defName)) e.Value.madeForIt.Add(d);
                if (d.apparel.bodyPartGroups.Contains(BodyPartGroupDefOf.FullHead) || d.apparel.bodyPartGroups.Contains(BodyPartGroupDefOf.Eyes)) overFace.Add(d);
                switch (Wardrobe.PaintedBy(!d.apparel.wornGraphicPath.NullOrEmpty() ? d.apparel.wornGraphicPath : d.apparel.wornGraphicPaths?.FirstOrDefault())) { case Wardrobe.Painter.Us: gamesOwn.Add(d); break; case Wardrobe.Painter.ItsMod: ours.Add(d); break; }
            }
            foreach (HeadShape s in shapes.Values) s.ownHelmet = s.madeForIt.Any(closed.Contains);
            var harmony = new Harmony(Wardrobe.HarmonyId + ".heads");
            harmony.CreateClassProcessor(typeof(HatFits)).Patch();
            harmony.CreateClassProcessor(typeof(HatFitsReason)).Patch();
            Type mover = AccessTools.TypeByName("RM_Faces.RM_HatSubWorker");
            if (mover == null) return;
            MethodInfo fit = AccessTools.Method(mover, "Fit");
            if (fit == null || fit.ReturnType != typeof(bool)) Log.Warning(Wardrobe.LogTag + " the mod Faces has no RM_HatSubWorker.Fit; it moves hats that are painted for its heads, and they stand too high.");
            else harmony.Patch(fit, prefix: new HarmonyMethod(typeof(Heads), nameof(BeforeFacesMoves)));
        }

        private static HeadShape Mark(HeadTypeDef head)
        {
            if (head.modExtensions != null) foreach (DefModExtension e in head.modExtensions) if (e is HeadShape shape) return shape;
            return null;
        }

        public static HeadShape Shape(Pawn p) => p?.story?.headType != null && shapes.TryGetValue(p.story.headType, out HeadShape shape) ? shape : null;

        private static bool ManlikeChin(Pawn p, HeadShape shape) => HeadRules.ManlikeChin(shape?.manlikeChin, p.story?.headType?.modContentPack?.IsOfficialMod == true, PaintedPeople.Head(p));

        // The picture of a hat for the head of `p`: the first set that fits this head and has the hat. `path`: where the pictures of the garment are.
        public static string Picture(Pawn p, string path)
        {
            HeadShape shape = Shape(p);
            if (ShutsInSnout(shape, path)) return Wardrobe.Ours + HeadRules.Snouts + path;
            foreach (string set in HeadRules.Sets(ManlikeChin(p, shape), shape?.highEyes == true || PaintedPeople.Head(p), shape?.highBrows == true))
                if (Has(set, path)) return Wardrobe.Ours + set + path;
            return null;
        }

        // A helmet of the game that shuts in every other head: a snout stood out of its opening. Such a head gets the picture with dark glass, and is not drawn under it.
        private static bool ShutsInSnout(HeadShape shape, string path) => shape != null && shape.noMasks && PaintedClothesSettings.painted && PaintedClothesSettings.closedHelmets &&
            !path.NullOrEmpty() && snouts.GetOrAdd(path, p => Wardrobe.Drawn(Wardrobe.Ours + HeadRules.Snouts + p));

        // The picture of a garment of the body as it is worn under a stiff collar or a cowl (TucksHair), or null: spikes on the shoulders and a high neck piece stood out past the collar.
        public static string CollarCut(Pawn p, string path) => Has(HeadRules.Collars, path) && Collared(p) ? Wardrobe.Ours + HeadRules.Collars + path : null;

        public static bool AnyCollarCut(string path) => Has(HeadRules.Collars, path);

        private static bool Collared(Pawn p)
        {
            List<Apparel> worn = p?.apparel?.WornApparel;
            if (worn != null) for (int i = 0; i < worn.Count; i++) if (worn[i].def.HasModExtension<TucksHair>()) return true;
            return false;
        }

        public static bool ShutsInSnout(Pawn p, Apparel worn) => hats.Contains(worn.def) && ShutsInSnout(Shape(p), worn.WornGraphicPath);

        public static bool AnySet(string path) => HeadRules.AllSets.Any(set => Has(set, path));

        private static bool Has(string set, string path) => there.GetOrAdd(set + path, p => Wardrobe.Drawn(Wardrobe.Ours + p));

        private static HeadRules.Worn On(Pawn p, HeadShape shape)
        {
            var on = new HeadRules.Worn();
            List<Apparel> worn = p?.apparel?.WornApparel;
            if (worn != null) for (int i = 0; i < worn.Count; i++)
            {
                ThingDef d = worn[i].def;
                if (hats.Contains(d)) on.Add(closed.Contains(d), overFace.Contains(d), Painted(d) || shape != null && shape.madeForIt.Contains(d));
            }
            return on;
        }

        // How far (cells) this mod lifts the hats of a person.
        public static float HatUp(PawnDrawParms parms)
        {
            HeadShape shape = Shape(parms.pawn);
            return shape == null || shape.up == 0f ? 0f : On(parms.pawn, shape).Lift(shape.up, parms.facing == Rot4.North);
        }

        public static bool LieAsPainted(Pawn p) => On(p, Shape(p)).LiesAsPainted;

        private static bool Painted(ThingDef d) => ours.Contains(d) || PaintedClothesSettings.painted && gamesOwn.Contains(d);

        private static bool BeforeFacesMoves(PawnDrawParms parms, ref bool __result)
        {
            if (!LieAsPainted(parms.pawn)) return true;
            __result = false;
            return false;
        }

        public static bool Fits(ApparelProperties garment, Pawn p)
        {
            if (!PaintedClothesSettings.hatsMustFit || !worn.TryGetValue(garment, out ThingDef d)) return true;
            HeadShape shape = Shape(p);
            return shape == null || HeadRules.Fits(shape.noHats, shape.noMasks, closed.Contains(d), d.HasModExtension<OverTheMouth>(), Covers(d),
                d.equippedStatOffsets.GetStatOffsetFromList(StatDefOf.VacuumResistance) > 0f, shape.madeForIt.Contains(d), shape.ownHelmet);
        }

        // A collar round the neck asks nothing of the head above it.
        private static bool Covers(ThingDef d) => d.apparel.bodyPartGroups.Any(g => g == BodyPartGroupDefOf.UpperHead || g == BodyPartGroupDefOf.FullHead || g == BodyPartGroupDefOf.Eyes);
    }

    // The game asks this before a person is dressed by the generator, by an outfit, by an order or by a rack.
    [HarmonyPatch(typeof(ApparelProperties), nameof(ApparelProperties.PawnCanWear), typeof(Pawn), typeof(bool))]
    internal static class HatFits
    {
        private static void Postfix(ApparelProperties __instance, Pawn pawn, ref bool __result) => __result = __result && Heads.Fits(__instance, pawn);
    }

    // And this for the menu of a right click, which shows the reason.
    [HarmonyPatch(typeof(EquipmentUtility), nameof(EquipmentUtility.CanEquip), new[] { typeof(Thing), typeof(Pawn), typeof(string), typeof(bool) },
        new[] { ArgumentType.Normal, ArgumentType.Normal, ArgumentType.Out, ArgumentType.Normal })]
    internal static class HatFitsReason
    {
        private static void Postfix(Thing thing, Pawn pawn, ref string cantReason, ref bool __result)
        {
            if (!__result || !thing.def.IsApparel || Heads.Fits(thing.def.apparel, pawn)) return;
            __result = false;
            cantReason = "RM_HatDoesNotFit".Translate(pawn.Named("PAWN"));
        }
    }
}
