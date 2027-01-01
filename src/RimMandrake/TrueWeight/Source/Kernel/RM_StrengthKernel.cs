// The arithmetic of bodies, pull and wagons: no game, no Unity.
// Laws: HanSolo concepts/WholeGame/mass_and_strength/LAW_SPEC.md; numbers: Defs/RM_StrengthLaw.xml.
using System;
using System.Collections.Generic;
using System.Linq;

namespace RimMandrake.TrueWeight
{
    /// <summary>How a build carries and pulls, against the horse. packSmall: the pack of a body of 1 kg, falling to pack at 100 kg (insects).</summary>
    public class RM_Build { public string name; public float pack, packSmall = -1f, pull, pullCap = 0.5f; }

    public class RM_StrengthLaw
    {
        public float packShare = 0.29f, packLargeKg = 174f, pullKgf = 81.6f, anchorKg = 600f, packLargeExp = 2f / 3f, pullExp = 0.75f;
        public float packAnimalAtLeast = 0.5f, peoplePackPerSize = 35f;
        public List<RM_Build> builds = new List<RM_Build>();
    }

    public class RM_Beast { public int id; public float pull, pack; public int wagon = -1; }
    public class RM_Wagon { public int id; public float hold, tare; public float gross; public int team; }

    public static class RM_StrengthKernel
    {
        /// <summary>A body's mass. people: 60 s^1.3. droid: the same, of metal. Every other kind: 60 s^3 times how dense it is.</summary>
        public static float BodyMass(RM_MassRules r, string kind, float density, float size)
        {
            if (size <= 0f) return 0f;
            if (kind == "people") return r.peoplesKg * (float)Math.Pow(size, r.peoplesExp);
            if (kind == "droid") return r.machineBodyFactor * r.peoplesKg * (float)Math.Pow(size, r.peoplesExp);
            return r.animalKg * density * (float)Math.Pow(size, r.animalExp);
        }

        public static float PackFactor(RM_StrengthLaw law, RM_Build b, float mass, bool packAnimal, float own)
        {
            float f = own >= 0f ? own : b.pack;
            if (own < 0f && b.packSmall >= 0f) f = b.packSmall + (b.pack - b.packSmall) * Math.Min(1f, Math.Max(0f, (float)Math.Log10(Math.Max(mass, 1e-9f)) / 2f));
            return packAnimal ? Math.Max(f, law.packAnimalAtLeast) : f;
        }

        /// <summary>What a body carries on its back all day, kg. own: the creature's own factor, or below 0.</summary>
        public static float PackDay(RM_StrengthLaw law, RM_Build b, float mass, bool packAnimal, float own = -1f)
        {
            float m = mass <= law.anchorKg ? law.packShare * mass : law.packLargeKg * (float)Math.Pow(mass / law.anchorKg, law.packLargeExp);
            return m * PackFactor(law, b, mass, packAnimal, own);
        }

        /// <summary>How hard a body pulls all day, in kilograms of force.</summary>
        public static float PullDay(RM_StrengthLaw law, RM_Build b, float mass) =>
            Math.Min(law.pullKgf * (float)Math.Pow(mass / law.anchorKg, law.pullExp) * b.pull, b.pullCap * mass);

        /// <summary>Puts the beasts to the wagons, the strongest first and the largest wagon first, until each wagon can be full or no beast is left.
        /// draft: which part of the whole weight the pull must be (a road 0.085). A team that cannot move its empty wagon, or that carries more on
        /// its backs, is left free. Gives the whole capacity: what the free beasts carry, and for each team wagon and load together.</summary>
        public static float Hitch(List<RM_Beast> beasts, List<RM_Wagon> wagons, float draft)
        {
            foreach (RM_Beast b in beasts) b.wagon = -1;
            List<RM_Beast> free = beasts.Where(b => b.pull > 0f).OrderByDescending(b => b.pull).ThenBy(b => b.id).ToList();
            foreach (RM_Wagon w in wagons.OrderByDescending(x => x.hold).ThenBy(x => x.id))
            {
                float need = w.hold + w.tare, pull = 0f, packs = 0f;
                int n = 0;
                while (n < free.Count && pull / draft < need) { pull += free[n].pull; packs += free[n].pack; n++; }
                w.gross = Math.Min(need, pull / draft); w.team = n;
                if (n == 0 || w.gross - w.tare <= packs) { w.gross = 0f; w.team = 0; continue; }
                for (int i = 0; i < n; i++) free[i].wagon = w.id;
                free.RemoveRange(0, n);
            }
            return beasts.Where(b => b.wagon < 0).Sum(b => b.pack) + wagons.Sum(w => w.gross);
        }

        /// <summary>How many times longer a way takes when its ground is softer than the road that the load was measured for: the team takes the load over in
        /// parts. loaded: how full the whole caravan is, 0 to 1. Never below 1.</summary>
        public static float Slower(float grossOnWheels, float pullOfTeams, float loaded, float groundDraft)
        {
            if (grossOnWheels <= 0f || pullOfTeams <= 0f) return 1f;
            return Math.Max(1f, grossOnWheels * Math.Min(1f, Math.Max(0f, loaded)) * groundDraft / pullOfTeams);
        }
    }
}
