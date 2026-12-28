using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.PaintedClothes
{
    // For the live test and its pictures only: people on the stage put on named garments. Nothing in play calls it.
    public static class ClothesStage
    {
        // who: thing ids, comma between, one person three times in a row: the second and the third get the colours of the first. wear: "Def:Stuff:r,g,b[:Style]" with + between; an empty part takes the default. "-" = bare.
        public static string Dress(string who, string wear)
        {
            string said = ""; int n = -1; Pawn first = null;
            foreach (string id in who.Split(','))
            {
                n++;
                Pawn p = Find.CurrentMap?.mapPawns.AllPawnsSpawned.FirstOrDefault(q => q.ThingID == id.Trim());
                if (p?.apparel == null) { said += id + " not here; "; continue; }
                if (n % 3 == 0) first = p;
                p.apparel.DestroyAll();
                foreach (string w in wear.Split('+'))
                {
                    if (w == "-") continue;
                    string[] s = (w + ":::").Split(':');
                    ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(s[0]);
                    if (d == null || !d.IsApparel) { said += "no garment " + s[0] + "; "; continue; }
                    if (!d.apparel.PawnCanWear(p, true)) { said += p.LabelShort + " refuses " + s[0] + "; "; continue; }
                    ThingDef stuff = !d.MadeFromStuff ? null : DefDatabase<ThingDef>.GetNamedSilentFail(s[1]) ?? GenStuff.DefaultStuffFor(d);
                    Rand.PushState(Gen.HashCombineInt(d.shortHash, n / 3));          // a colour that chance gives is the same in every film of this person
                    var a = (Apparel)ThingMaker.MakeThing(d, stuff);
                    Rand.PopState();
                    if (s[2] != "")
                    {
                        float[] c = s[2].Split(',').Select(x => float.Parse(x, System.Globalization.CultureInfo.InvariantCulture) / 255f).ToArray();
                        a.TryGetComp<CompColorable>()?.SetColor(new Color(c[0], c[1], c[2]));
                    }
                    else if (p != first && first?.apparel?.WornApparel.FirstOrDefault(q => q.def == d) is Apparel same) a.TryGetComp<CompColorable>()?.SetColor(same.DrawColor);
                    if (s[3] != "") a.StyleDef = DefDatabase<ThingStyleDef>.GetNamedSilentFail(s[3]);
                    if (!ApparelUtility.HasPartsToWear(p, d)) { said += p.LabelShort + " has no parts for " + s[0] + "; "; a.Destroy(); continue; }
                    p.apparel.Wear(a, false);
                }
                p.Drawer.renderer.SetAllGraphicsDirty();
            }
            return "dressed; " + said;
        }

        // who|x|z|w|h: these people walk about in that field, so that a film shows the clothes on the move, from all sides. No name dialog of the colony stops them.
        public static string Walk(string who, int x, int z, int w, int h)
        {
            Map map = Find.CurrentMap; int n = 0;
            if (Faction.OfPlayer.Name == null || !Faction.OfPlayer.HasName) Faction.OfPlayer.Name = "Film";
            if (map.Parent is RimWorld.Planet.Settlement home) home.namedByPlayer = true;
            Find.WindowStack.TryRemove(typeof(Dialog_NamePlayerFactionAndSettlement), false);
            foreach (string id in who.Split(','))
            {
                Pawn p = map.mapPawns.AllPawnsSpawned.FirstOrDefault(q => q.ThingID == id.Trim());
                if (p?.jobs == null) continue;
                if (p.drafter != null) p.drafter.Drafted = false;
                p.debugRotLocked = false; p.jobs.StopAll(); p.Position = new IntVec3(x + Rand.Range(0, w), 0, z + Rand.Range(0, h)); p.Notify_Teleported();
                for (int i = 0; i < 24; i++)
                {
                    Job j = JobMaker.MakeJob(JobDefOf.Goto, new IntVec3(x + Rand.Range(0, w), 0, z + Rand.Range(0, h)));
                    j.locomotionUrgency = LocomotionUrgency.Walk; p.jobs.jobQueue.EnqueueLast(j);
                }
                n++;
            }
            return n + " walk";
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
