using RimWorld;
using Verse;

namespace RimMandrake.Scarlands
{
    // Live proof hook, called through jawa/static_call by validation.py (chain "chotrix"). Returns one line beginning PASS or FAIL.
    public static class RM_LacquerProof
    {
        /// <summary>The body of a wearer that died hidden is stripped: the game takes a dead pawn's mindState, which the reveal reads.</summary>
        public static string DeadWearer()
        {
            Pawn p = PawnGenerator.GeneratePawn(PawnKindDefOf.Colonist, null);
            p.apparel.DestroyAll();
            ThingDef def = DefDatabase<ThingDef>.GetNamed("RM_Apparel_LacquerCloak");
            Apparel cloak = (Apparel)ThingMaker.MakeThing(def, GenStuff.DefaultStuffFor(def));
            HediffDef still = cloak.GetComp<CompLacquerCloak>().Props.hediff;
            p.apparel.Wear(cloak, false);
            p.health.AddHediff(HediffMaker.MakeHediff(still, p));
            p.Kill(null);
            string threw = null;
            try { p.apparel.Remove(cloak); }
            catch (System.Exception e) { threw = e.GetType().Name; }
            bool hidden = p.health.hediffSet.GetFirstHediffOfDef(still) != null;
            bool worn = p.apparel.Contains(cloak);
            if (!p.Destroyed) p.Destroy();
            if (!cloak.Destroyed) cloak.Destroy();
            return (threw == null && !hidden && !worn ? "PASS" : "FAIL") + " threw=" + (threw ?? "nothing") + " still hidden=" + hidden + " still worn=" + worn;
        }
    }
}
