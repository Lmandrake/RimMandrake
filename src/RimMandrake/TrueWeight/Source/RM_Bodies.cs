using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;

namespace RimMandrake.TrueWeight
{
    /// <summary>What a body is made of and how it is built, by its race; its mass, its pack and its pull.</summary>
    public static class RM_Bodies
    {
        public class Body { public string kind; public float density = 1f, pack = -1f; public RM_Build build; public bool named; }

        private static readonly Dictionary<ThingDef, Body> bodies = new Dictionary<ThingDef, Body>();
        private static RM_MassRules rules;
        private static RM_StrengthLaw law;

        public static IEnumerable<KeyValuePair<ThingDef, Body>> All => bodies;
        public static Body Of(ThingDef race) => race != null && bodies.TryGetValue(race, out Body b) ? b : null;

        public static void Load()
        {
            rules = RM_WeightDefOf.RM_MassRules.rules; law = RM_WeightDefOf.RM_StrengthLaw.law;
            bodies.Clear();
            var named = new Dictionary<string, RM_CreatureGroup>();
            foreach (RM_CreatureGroup g in RM_WeightDefOf.RM_CreatureBodies.groups) foreach (string n in g.creatures) named[n] = g;
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
                if (d.race != null && d.category == ThingCategory.Pawn && !IsVehicle(d)) bodies[d] = named.TryGetValue(d.defName, out RM_CreatureGroup g)
                    ? new Body { kind = g.kind, density = g.density, pack = g.pack, build = Build(g.build), named = true } : ByRule(d);
        }

        private static RM_Build Build(string name) => law.builds.First(b => b.name == name);
        /// <summary>A vehicle of Vehicle Framework holds its own mass and hold; its mod weighs it.</summary>
        public static bool IsVehicle(ThingDef d) => d.thingClass != null && d.thingClass.Name == rules.vehicleThingClass;

        private static Body ByRule(ThingDef d)
        {
            RaceProperties r = d.race;
            if (r.IsMechanoid || r.FleshType != null && rules.machineFlesh.Contains(r.FleshType.defName)) return new Body { kind = "droid", build = Build("droid and mech") };
            if (r.Humanlike) return new Body { kind = "people", build = Build("people") };
            bool flies = d.GetStatValueAbstract(StatDefOf.MaxFlightTime) > 0f;
            if (r.FleshType == FleshTypeDefOf.Insectoid) return new Body { kind = flies ? "flier" : "terrestrial", density = flies ? 0.5f : 1f, build = Build("insect and crab") };
            if (flies) return new Body { kind = "flier", density = 0.5f, build = Build("flyer") };
            return new Body { kind = "terrestrial", build = Build(r.packAnimal || r.body != null && r.body.defName.Contains("Hooves") ? "hooves" : "pads") };
        }

        /// <summary>The mass of the body alone: no gear, no pack.</summary>
        public static float Mass(Body b, float size) => RM_StrengthKernel.BodyMass(rules, b.kind, b.density, size);
        public static float Mass(Pawn p) { Body b = Of(p.def); return b == null ? p.def.GetStatValueAbstract(StatDefOf.Mass) : Mass(b, p.BodySize); }

        /// <summary>What he carries on his back all day. People and vehicles: nothing here, the game's own number stands.</summary>
        public static float? Pack(Pawn p)
        {
            Body b = Of(p.def);
            if (b == null || b.kind == "people") return null;
            return RM_StrengthKernel.PackDay(law, b.build, Mass(b, p.BodySize), p.RaceProps.packAnimal, b.pack);
        }
        /// <summary>How hard he pulls all day, kilograms of force. Beasts and droids go before a wagon; people do not.</summary>
        public static float Pull(Pawn p)
        {
            Body b = Of(p.def);
            if (b == null || b.kind == "people" || p.Dead || p.Downed || !MassUtility.CanEverCarryAnything(p)) return 0f;
            return RM_StrengthKernel.PullDay(law, b.build, Mass(b, p.BodySize));
        }
    }

    /// <summary>The part of the game's Mass that makes a body weigh what its size says, a built thing what its stuff says, and lets a generator of the
    /// game count goods at the old number. It stands right after the part of body size, before gear and pack are added.</summary>
    public class RM_StatPart_TrueWeight : StatPart
    {
        public override void TransformValue(StatRequest req, ref float val)
        {
            if (RM_WeightSettings.bodies && Body(req, out float size, out RM_Bodies.Body b)) { val = RM_Bodies.Mass(b, size); return; }
            if (!(req.Def is ThingDef d)) return;
            if (RM_Masses.countingOld > 0) { if (RM_Masses.TryOld(d, out float old)) val = old; return; }
            if (req.StuffDef != null && RM_Masses.TryBuilt(d, req.StuffDef, out float kg)) val = kg;
        }

        public override string ExplanationPart(StatRequest req)
        {
            if (RM_WeightSettings.bodies && Body(req, out float size, out RM_Bodies.Body b))
                return "RM_Weight_BodyLine".Translate(("RM_Weight_Kind_" + b.kind.Replace(" ", "")).Translate(), size.ToString("0.##"), RM_Bodies.Mass(b, size).ToString("#,0.##"));
            if (req.Def is ThingDef d && req.StuffDef != null && RM_Masses.TryBuilt(d, req.StuffDef, out float kg))
                return "RM_Weight_BuiltLine".Translate(RM_Masses.Stuff(d, req.StuffDef).ToString(), req.StuffDef.label, kg.ToString("#,0.#"));
            return null;
        }

        private static bool Body(StatRequest req, out float size, out RM_Bodies.Body body)
        {
            ThingDef race = null; size = 0f; body = null;
            if (req.HasThing) { Pawn p = req.Thing as Pawn ?? (req.Thing as Corpse)?.InnerPawn; if (p != null) { race = p.def; size = p.BodySize; } }
            else if (req.Def is ThingDef d)
            {
                race = d.category == ThingCategory.Pawn ? d : d.IsCorpse ? d.ingestible?.sourceDef : null;
                if (race?.race != null) size = race.race.baseBodySize;
            }
            if (race == null) return false;
            body = RM_Bodies.Of(race);
            return body != null;
        }
    }
}
