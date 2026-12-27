using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.PaintedClothes
{
    // For the live test and its pictures only: people on the stage put on named garments. Nothing in play calls it.
    public static class ClothesStage
    {
        // who: thing ids, comma between. wear: "Def:Stuff:r,g,b[:Style]" with + between; an empty part takes the default. "-" = bare.
        public static string Dress(string who, string wear)
        {
            string said = "";
            foreach (string id in who.Split(','))
            {
                Pawn p = Find.CurrentMap?.mapPawns.AllPawnsSpawned.FirstOrDefault(q => q.ThingID == id.Trim());
                if (p?.apparel == null) { said += id + " not here; "; continue; }
                p.apparel.DestroyAll();
                foreach (string w in wear.Split('+'))
                {
                    if (w == "-") continue;
                    string[] s = (w + ":::").Split(':');
                    ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(s[0]);
                    if (d == null || !d.IsApparel) { said += "no garment " + s[0] + "; "; continue; }
                    ThingDef stuff = !d.MadeFromStuff ? null : DefDatabase<ThingDef>.GetNamedSilentFail(s[1]) ?? GenStuff.DefaultStuffFor(d);
                    var a = (Apparel)ThingMaker.MakeThing(d, stuff);
                    if (s[2] != "")
                    {
                        float[] c = s[2].Split(',').Select(x => float.Parse(x, System.Globalization.CultureInfo.InvariantCulture) / 255f).ToArray();
                        a.TryGetComp<CompColorable>()?.SetColor(new Color(c[0], c[1], c[2]));
                    }
                    if (s[3] != "") a.StyleDef = DefDatabase<ThingStyleDef>.GetNamedSilentFail(s[3]);
                    if (!ApparelUtility.HasPartsToWear(p, d)) { said += p.LabelShort + " has no parts for " + s[0] + "; "; a.Destroy(); continue; }
                    p.apparel.Wear(a, false);
                }
                p.Drawer.renderer.SetAllGraphicsDirty();
            }
            return "dressed; " + said;
        }

        // A child of eight in place of the grown-up, for the clothes of children.
        public static string Child(string who)
        {
            foreach (string id in who.Split(','))
            {
                Pawn p = Find.CurrentMap?.mapPawns.AllPawnsSpawned.FirstOrDefault(q => q.ThingID == id.Trim());
                if (p == null) return id + " not here";
                p.ageTracker.AgeBiologicalTicks = 8L * GenDate.TicksPerYear; p.story.bodyType = BodyTypeDefOf.Child;
                p.Drawer.renderer.SetAllGraphicsDirty();
            }
            return "children";
        }
    }
}
